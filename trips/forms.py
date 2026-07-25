from django import forms
from .models import Trip, TripMember, WalletTransaction

class TripForm(forms.ModelForm):
    class Meta:
        model = Trip
        fields = ['name', 'destination', 'cover_image', 'description', 'budget', 'currency', 'start_date', 'end_date', 'status', 'notes', 'passcode']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Trip Name'}),
            'destination': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Destination'}),
            'cover_image': forms.FileInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'placeholder': 'Description', 'rows': 3}),
            'budget': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Budget Amount'}),
            'currency': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '₹, $, etc.'}),
            'start_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'end_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'placeholder': 'General Notes', 'rows': 3}),
            'passcode': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Optional Access Passcode / Pattern (e.g. 1234)'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')

        if start_date and end_date and start_date > end_date:
            raise forms.ValidationError("Start date must be before or equal to the end date.")
        return cleaned_data

class TripMemberForm(forms.ModelForm):
    class Meta:
        model = TripMember
        fields = ['email', 'name', 'phone', 'role']
        widgets = {
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Member Email'}),
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Member Name'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Phone Number'}),
            'role': forms.Select(attrs={'class': 'form-select'}),
        }

class WalletTransactionForm(forms.ModelForm):
    class Meta:
        model = WalletTransaction
        fields = ['amount', 'payment_method', 'remark']
        widgets = {
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Amount', 'min': '1'}),
            'payment_method': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Cash, UPI, Card'}),
            'remark': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Initial contribution, Pool fee'}),
        }

