"""
Management command to fix stale wallet money_used and recalculate all settlements.
Run: python manage.py fix_wallets
"""
from django.core.management.base import BaseCommand
from decimal import Decimal
from django.db.models import Sum
from trips.models import Trip, MemberWallet
from expenses.models import ExpenseDeduction
from expenses.services import calculate_settlements


class Command(BaseCommand):
    help = 'Fix stale wallet money_used values and recalculate all settlements'

    def handle(self, *args, **options):
        self.stdout.write('=== Fixing stale wallet data ===')
        for wallet in MemberWallet.objects.select_related('trip_member').all():
            # Recalculate money_used from actual deduction records still in DB
            actual_used = ExpenseDeduction.objects.filter(wallet=wallet).aggregate(
                total=Sum('amount')
            )['total'] or Decimal('0')

            old_used = wallet.money_used
            wallet.money_used = actual_used
            wallet.balance = wallet.money_added - actual_used
            wallet.save()

            if old_used != actual_used:
                self.stdout.write(
                    self.style.WARNING(
                        f'  FIXED {wallet.trip_member.name} ({wallet.trip_member.trip.name}): '
                        f'money_used {old_used} -> {actual_used}, balance -> {wallet.balance}'
                    )
                )
            else:
                self.stdout.write(
                    f'  OK  {wallet.trip_member.name}: money_used={actual_used}, balance={wallet.balance}'
                )

        self.stdout.write('')
        self.stdout.write('=== Recalculating settlements ===')
        for trip in Trip.objects.all():
            calculate_settlements(trip)
            self.stdout.write(f'  Recalculated: {trip.name}')

        self.stdout.write('')
        self.stdout.write('=== Settlement verification ===')
        for trip in Trip.objects.all():
            members = list(trip.members.all().select_related('wallet'))
            all_expenses = list(trip.expenses.all().prefetch_related('split_among'))

            # Compute per-member shares
            totals = {m.id: Decimal('0') for m in members}
            for exp in all_expenses:
                sm = list(exp.get_split_members())
                if not sm:
                    continue
                pp = Decimal(str(exp.amount)) / Decimal(str(len(sm)))
                for s in sm:
                    if s.id in totals:
                        totals[s.id] += pp

            total_owed = Decimal('0')
            total_recv = Decimal('0')
            self.stdout.write(f'  Trip: {trip.name}')
            for m in members:
                w = m.wallet
                oop = trip.expenses.filter(
                    paid_by=m, payment_source='OUT_OF_POCKET'
                ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
                net = w.money_used + oop - totals[m.id]
                direction = f'+{net:.2f} (to receive)' if net > 0 else f'{net:.2f} (owes)'
                self.stdout.write(
                    f'    {m.name}: share={totals[m.id]:.2f}, used={w.money_used}, oop={oop} -> {direction}'
                )
                if net > 0:
                    total_recv += net
                else:
                    total_owed -= net

            balanced = abs(total_owed - total_recv) < Decimal('0.10')
            status = self.style.SUCCESS('BALANCED') if balanced else self.style.ERROR('UNBALANCED')
            self.stdout.write(f'    Total owed={total_owed:.2f} | To receive={total_recv:.2f} | {status}')
            self.stdout.write('')

        self.stdout.write('')
        self.stdout.write('=== Final settlements ===')
        for trip in Trip.objects.all():
            setts = list(trip.settlements.all().select_related('from_member', 'to_member'))
            if setts:
                self.stdout.write(f'  {trip.name}:')
                for s in setts:
                    self.stdout.write(f'    {s.from_member.name} -> {s.to_member.name}: {s.amount}')

        self.stdout.write(self.style.SUCCESS('\nDone!'))
