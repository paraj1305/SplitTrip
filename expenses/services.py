from django.db import transaction
from django.core.exceptions import ValidationError
from django.db.models import Sum
from decimal import Decimal
from trips.models import MemberWallet, WalletTransaction
from .models import Expense, ExpenseDeduction, Settlement

def process_expense_deduction(expense):
    """
    Processes an expense by automatically deducting its amount from the trip wallets sequentially.
    Deductions are only drawn from wallets of members in expense.get_split_members().
    Order is determined by the member's joined date.
    Ensures atomic operations and locks the wallets using select_for_update.
    """
    expense_amount = Decimal(str(expense.amount))
    split_member_ids = list(expense.get_split_members().values_list('id', flat=True))

    if expense.payment_source == 'OUT_OF_POCKET':
        # Just recalculate settlements and send notifications (bypass wallet deduction)
        calculate_settlements(expense.trip)

        # Notify all registered trip members about new expense
        from notifications.services import create_notification
        trip = expense.trip
        for m in trip.members.all():
            if m.user:
                create_notification(
                    user=m.user,
                    title="New Expense Logged",
                    message=f"New out-of-pocket expense '{expense.title}' of {trip.currency} {expense.amount} was logged by {expense.paid_by.name}.",
                    notification_type='NEW_EXPENSE'
                )

        # Check budget alert
        total_spent = trip.expenses.aggregate(total=Sum('amount'))['total'] or Decimal('0')
        if total_spent > trip.budget:
            for m in trip.members.filter(role__in=['OWNER', 'ADMIN']):
                if m.user:
                    create_notification(
                        user=m.user,
                        title="Budget Limit Reached",
                        message=f"Trip '{trip.name}' has exceeded its budget! Total Spent: {trip.currency} {total_spent} (Budget: {trip.currency} {trip.budget}).",
                        notification_type='BUDGET_LIMIT'
                    )
        return

    with transaction.atomic():
        # Only include wallets of members this expense is split among
        wallets_qs = MemberWallet.objects.filter(
            trip_member__trip=expense.trip,
            trip_member__id__in=split_member_ids
        ).select_related('trip_member').order_by('trip_member__joined_at')

        # Lock wallets for update to prevent concurrent modification race conditions
        wallets = list(wallets_qs.select_for_update())

        total_available = sum(w.balance for w in wallets)
        if total_available < expense_amount:
            raise ValidationError(
                f"Insufficient funds in wallets of split members. Total available: {expense.trip.currency} {total_available}, "
                f"Expense amount: {expense.trip.currency} {expense_amount}. Please add advance money first."
            )

        remaining_amount = expense_amount

        for wallet in wallets:
            if remaining_amount <= 0:
                break

            available = wallet.balance
            if available > 0:
                deducted = min(available, remaining_amount)

                # Update wallet balances
                wallet.balance -= deducted
                wallet.money_used += deducted
                wallet.save()

                # Create deduction record
                ExpenseDeduction.objects.create(
                    expense=expense,
                    wallet=wallet,
                    amount=deducted,
                    remaining_wallet_balance=wallet.balance
                )

                # Record transaction in wallet history
                WalletTransaction.objects.create(
                    wallet=wallet,
                    amount=deducted,
                    transaction_type='DEDUCTION',
                    remark=f"Deduction for Expense #{expense.id}: {expense.title}",
                    payment_method='Wallet Pool'
                )

                remaining_amount -= deducted

                # Check low balance notification (threshold: < 500 or < 10% of total contributions)
                if wallet.trip_member.user and (wallet.balance < 500 or wallet.balance < (wallet.money_added * Decimal('0.10'))):
                    from notifications.services import create_notification
                    create_notification(
                        user=wallet.trip_member.user,
                        title="Wallet Balance Low",
                        message=f"Your wallet balance in '{expense.trip.name}' is low: {expense.trip.currency} {wallet.balance} remaining.",
                        notification_type='LOW_BALANCE'
                    )

        # Recalculate settlements for the trip
        calculate_settlements(expense.trip)

        # Notify all registered trip members about new expense
        from notifications.services import create_notification
        trip = expense.trip
        for m in trip.members.all():
            if m.user:
                create_notification(
                    user=m.user,
                    title="New Expense Logged",
                    message=f"New expense '{expense.title}' of {trip.currency} {expense.amount} was logged by {expense.paid_by.name}.",
                    notification_type='NEW_EXPENSE'
                )

        # Check budget alert
        total_spent = trip.expenses.aggregate(total=Sum('amount'))['total'] or Decimal('0')
        if total_spent > trip.budget:
            for m in trip.members.filter(role__in=['OWNER', 'ADMIN']):
                if m.user:
                    create_notification(
                        user=m.user,
                        title="Budget Limit Reached",
                        message=f"Trip '{trip.name}' has exceeded its budget! Total Spent: {trip.currency} {total_spent} (Budget: {trip.currency} {trip.budget}).",
                        notification_type='BUDGET_LIMIT'
                    )

def revert_expense_deduction(expense):
    """
    Reverts deductions and wallet transactions linked to an expense.
    """
    with transaction.atomic():
        deductions = ExpenseDeduction.objects.filter(expense=expense).select_related('wallet')

        for deduction in deductions:
            wallet = deduction.wallet
            # Lock wallet for update
            wallet = MemberWallet.objects.select_for_update().get(pk=wallet.pk)

            # Revert wallet balances
            wallet.balance += deduction.amount
            wallet.money_used -= deduction.amount
            wallet.save()

            # Delete corresponding deduction transaction from wallet history
            WalletTransaction.objects.filter(
                wallet=wallet,
                transaction_type='DEDUCTION',
                remark=f"Deduction for Expense #{expense.id}: {expense.title}"
            ).delete()

        # Delete deduction logs
        deductions.delete()

        # Recalculate settlements for the trip
        calculate_settlements(expense.trip)

def calculate_settlements(trip):
    """
    Calculates who owes whom within a trip using per-member per-expense shares.

    For each expense, only the members in expense.get_split_members() share its cost.
    Formula for member M:
        their_share = sum over all expenses of (expense.amount / len(split_members))
                      where M is in expense.split_members
        money_contributed = wallet.money_used + out_of_pocket_paid
        net_balance = money_contributed - their_share

    Positive net_balance → creditor (should receive money).
    Negative net_balance → debtor (should pay money).
    Uses greedy debt simplification to yield minimum number of transactions.
    """
    with transaction.atomic():
        # Delete pending settlements to compute fresh ones
        Settlement.objects.filter(trip=trip, status='PENDING').delete()

        members = list(trip.members.all().select_related('wallet'))
        n = len(members)
        if n <= 1:
            return

        # Pre-load all expenses with their split_among members
        expenses = list(trip.expenses.all().prefetch_related('split_among'))

        # Compute per-member share across all expenses
        member_shares = {m.id: Decimal('0') for m in members}
        for expense in expenses:
            split_members = list(expense.get_split_members())
            split_count = len(split_members)
            if split_count == 0:
                continue
            per_person = Decimal(str(expense.amount)) / Decimal(str(split_count))
            for m in split_members:
                if m.id in member_shares:
                    member_shares[m.id] += per_person

        # Compute balances
        # positive = creditor (paid more than share, should receive money)
        # negative = debtor (paid less than share, should pay money)
        balances = []
        for m in members:
            money_used = m.wallet.money_used if hasattr(m, 'wallet') else Decimal('0')
            out_of_pocket_paid = trip.expenses.filter(
                paid_by=m,
                payment_source='OUT_OF_POCKET'
            ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
            their_share = member_shares.get(m.id, Decimal('0'))
            
            # Money paid TO someone else increases net_balance (treated like out_of_pocket_paid)
            paid_to_others = Settlement.objects.filter(
                trip=trip, from_member=m, status='PAID'
            ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
            
            # Money received FROM someone else decreases net_balance
            received_from_others = Settlement.objects.filter(
                trip=trip, to_member=m, status='PAID'
            ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
            
            net_bal = money_used + out_of_pocket_paid + paid_to_others - received_from_others - their_share
            balances.append({
                'member': m,
                'balance': net_bal
            })

        # Split into debtors and creditors
        debtors = []
        creditors = []

        for b in balances:
            val = round(b['balance'], 2)
            if val < 0:
                debtors.append({'member': b['member'], 'amount': -val})
            elif val > 0:
                creditors.append({'member': b['member'], 'amount': val})

        # Sort debtors and creditors descending by amounts
        debtors.sort(key=lambda x: x['amount'], reverse=True)
        creditors.sort(key=lambda x: x['amount'], reverse=True)

        # Greedy matching
        d_idx = 0
        c_idx = 0

        while d_idx < len(debtors) and c_idx < len(creditors):
            debtor = debtors[d_idx]
            creditor = creditors[c_idx]

            d_amt = debtor['amount']
            c_amt = creditor['amount']

            settle_amt = min(d_amt, c_amt)

            # Create a settlement record
            Settlement.objects.create(
                trip=trip,
                from_member=debtor['member'],
                to_member=creditor['member'],
                amount=settle_amt,
                status='PENDING'
            )

            # Update remaining amounts
            debtor['amount'] -= settle_amt
            creditor['amount'] -= settle_amt

            if round(debtor['amount'], 2) <= 0:
                d_idx += 1
            if round(creditor['amount'], 2) <= 0:
                c_idx += 1
