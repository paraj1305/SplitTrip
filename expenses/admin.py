from django.contrib import admin
from .models import ExpenseCategory, Expense, ExpenseDeduction, Settlement, Attachment

admin.site.register(ExpenseCategory)
admin.site.register(Expense)
admin.site.register(ExpenseDeduction)
admin.site.register(Settlement)
admin.site.register(Attachment)
