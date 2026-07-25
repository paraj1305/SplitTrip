from django.db import transaction
from decimal import Decimal
from .models import Trip, TripMember, MemberWallet, WalletTransaction
from notifications.services import create_notification

def add_advance_money(trip_member, amount, payment_method, remark):
    """
    Adds advance money to a trip member's wallet.
    Increases the wallet's balance and money_added, and records a WalletTransaction.
    Runs inside a transaction block to ensure atomic consistency.
    """
    amount = Decimal(str(amount))
    with transaction.atomic():
        # Get or create wallet
        wallet, created = MemberWallet.objects.get_or_create(trip_member=trip_member)
        
        # Update wallet fields
        wallet.balance += amount
        wallet.money_added += amount
        wallet.save()
        
        # Create transaction record
        tx = WalletTransaction.objects.create(
            wallet=wallet,
            amount=amount,
            transaction_type='DEPOSIT',
            payment_method=payment_method,
            remark=remark
        )
        
        # Notify all registered trip members
        trip = trip_member.trip
        for m in trip.members.all():
            if m.user:
                create_notification(
                    user=m.user,
                    title="Advance Money Added",
                    message=f"{trip_member.name} added {trip.currency} {amount} to their wallet.",
                    notification_type='ADVANCE_ADDED'
                )
                
        return tx
