from django.db import transaction
from django.core.exceptions import ValidationError
from django.db.models import Sum
from decimal import Decimal
from trips.models import MemberWallet, WalletTransaction
from .models import Expense, ExpenseDeduction, Settlement

def process_expense_deduction(expense):
    """
    Processes an expense by automatically deducting its amount from the trip wallets sequentially.
    Order is determined by the member's joined date.
    Ensures atomic operations and locks the wallets using select_for_update.
    """
    expense_amount = Decimal(str(expense.amount))
    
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
            # Notify admins/owner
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
        # Calculate total available balance across all wallets in this trip
        wallets_qs = MemberWallet.objects.filter(
            trip_member__trip=expense.trip
        ).select_related('trip_member').order_by('trip_member__joined_at')
        
        # Lock wallets for update to prevent concurrent modification race conditions
        wallets = list(wallets_qs.select_for_update())
        
        total_available = sum(w.balance for w in wallets)
        if total_available < expense_amount:
            raise ValidationError(
                f"Insufficient funds in trip wallets. Total available: {expense.trip.currency} {total_available}, "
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
        total_spent = trip.expenses.aggregate(total=Sum('amount'))['total'] or 0
        if total_spent > trip.budget:
            # Notify admins/owner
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
    Calculates who owes whom within a trip.
    Formula: Balance_i = wallet.money_used - (Total Expenses / N)
    Utilizes a greedy debt simplification algorithm to yield minimum transactions.
    """
    with transaction.atomic():
        # Delete pending settlements to compute fresh ones
        Settlement.objects.filter(trip=trip, status='PENDING').delete()
        
        members = trip.members.all().select_related('wallet')
        n = members.count()
        if n <= 1:
            return
            
        # Calculate total expenses of the trip
        total_expenses = trip.expenses.aggregate(total=Sum('amount'))['total'] or Decimal('0')
        equal_share = total_expenses / Decimal(str(n))
        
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
            net_bal = money_used + out_of_pocket_paid - equal_share
            balances.append({
                'member': m,
                'balance': net_bal
            })
            
        # Split into debtors and creditors
        debtors = []
        creditors = []
        
        for b in balances:
            # Clean floating point discrepancies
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
