from django.db import models
from django.conf import settings

class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=100)
    message = models.TextField()
    notification_type = models.CharField(max_length=50) # e.g. BUDGET_LIMIT, LOW_BALANCE, SETTLEMENT_READY, NEW_EXPENSE, ADVANCE_ADDED
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} for {self.user.username} ({'Read' if self.is_read else 'Unread'})"
