from django.db import models
from django.conf import settings
from trips.models import Trip, TripMember, MemberWallet

class ExpenseCategory(models.Model):
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, null=True, blank=True, related_name='categories')
    name = models.CharField(max_length=50)

    class Meta:
        unique_together = ('trip', 'name')

    def __str__(self):
        if self.trip:
            return f"{self.name} (Trip: {self.trip.name})"
        return f"{self.name} (Global)"

class Expense(models.Model):
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name='expenses')
    title = models.CharField(max_length=150)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    date = models.DateField()
    paid_by = models.ForeignKey(TripMember, on_delete=models.PROTECT, related_name='expenses_paid')
    category = models.ForeignKey(ExpenseCategory, on_delete=models.PROTECT, related_name='expenses')
    notes = models.TextField(blank=True)
    location = models.CharField(max_length=150, blank=True)
    bill_image = models.ImageField(upload_to='expenses/', blank=True, null=True)
    PAYMENT_SOURCE_CHOICES = [
        ('WALLET', 'Wallet Pool (Sequential Deduction)'),
        ('OUT_OF_POCKET', 'Out of Pocket (Direct Credit)'),
    ]
    payment_source = models.CharField(
        max_length=20,
        choices=PAYMENT_SOURCE_CHOICES,
        default='WALLET'
    )
    # Members this expense is split among. If empty → split among all trip members.
    split_among = models.ManyToManyField(
        TripMember,
        related_name='split_expenses',
        blank=True,
        help_text='Leave empty to split equally among all trip members.'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def get_split_members(self):
        """Returns members this expense is split among. Falls back to all trip members."""
        members = self.split_among.all()
        if members.exists():
            return members
        return self.trip.members.all()

    def __str__(self):
        return f"{self.title} - {self.amount} in {self.trip.name}"

class ExpenseDeduction(models.Model):
    expense = models.ForeignKey(Expense, on_delete=models.CASCADE, related_name='deductions')
    wallet = models.ForeignKey(MemberWallet, on_delete=models.CASCADE, related_name='deductions')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    remaining_wallet_balance = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Deduction of {self.amount} from {self.wallet.trip_member.name} for {self.expense.title}"

class Settlement(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('PAID', 'Paid'),
    ]
    
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name='settlements')
    from_member = models.ForeignKey(TripMember, on_delete=models.CASCADE, related_name='settlements_to_pay')
    to_member = models.ForeignKey(TripMember, on_delete=models.CASCADE, related_name='settlements_to_receive')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.from_member.name} pays {self.to_member.name} {self.amount} ({self.status})"

class Attachment(models.Model):
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name='attachments')
    expense = models.ForeignKey(Expense, on_delete=models.CASCADE, null=True, blank=True, related_name='attachments')
    file = models.FileField(upload_to='attachments/')
    title = models.CharField(max_length=100, blank=True)
    uploaded_by = models.ForeignKey(TripMember, on_delete=models.CASCADE, related_name='attachments_uploaded')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title or 'Doc'} uploaded by {self.uploaded_by.name}"
