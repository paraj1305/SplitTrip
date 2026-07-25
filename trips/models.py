from django.db import models
from django.conf import settings
import uuid

class Trip(models.Model):
    STATUS_CHOICES = [
        ('UPCOMING', 'Upcoming'),
        ('ONGOING', 'Ongoing'),
        ('COMPLETED', 'Completed'),
    ]
    
    name = models.CharField(max_length=100)
    destination = models.CharField(max_length=100)
    cover_image = models.ImageField(upload_to='trip_covers/', blank=True, null=True)
    description = models.TextField(blank=True)
    budget = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=10, default='₹')
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='UPCOMING')
    notes = models.TextField(blank=True)
    passcode = models.CharField(max_length=50, blank=True, null=True, help_text="Set passcode to allow non-logged-in users to view and add expenses to this trip.")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='trips_created')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

class TripMember(models.Model):
    ROLE_CHOICES = [
        ('OWNER', 'Owner'),
        ('ADMIN', 'Admin'),
        ('MEMBER', 'Member'),
    ]
    
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name='members')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='trip_memberships')
    name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=15, blank=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='MEMBER')
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('trip', 'email')

    def __str__(self):
        return f"{self.name} ({self.role}) in {self.trip.name}"

class MemberWallet(models.Model):
    trip_member = models.OneToOneField(TripMember, on_delete=models.CASCADE, related_name='wallet')
    balance = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    money_added = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    money_used = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)

    def __str__(self):
        return f"Wallet of {self.trip_member.name} in {self.trip_member.trip.name} (Bal: {self.balance})"

class WalletTransaction(models.Model):
    TRANSACTION_TYPE_CHOICES = [
        ('DEPOSIT', 'Deposit'),
        ('DEDUCTION', 'Deduction'),
        ('REFUND', 'Refund'),
    ]
    
    wallet = models.ForeignKey(MemberWallet, on_delete=models.CASCADE, related_name='transactions')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPE_CHOICES)
    payment_method = models.CharField(max_length=50, blank=True)
    remark = models.CharField(max_length=255, blank=True)
    transaction_id = models.CharField(max_length=100, unique=True, default=uuid.uuid4)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.transaction_type} of {self.amount} - {self.wallet.trip_member.name}"
