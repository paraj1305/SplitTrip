from django import forms
from .models import Expense, Attachment
from trips.models import TripMember

class ExpenseForm(forms.ModelForm):
    payment_source = forms.ChoiceField(
        choices=Expense.PAYMENT_SOURCE_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    category_select = forms.ChoiceField(
        choices=[],
        required=True,
        widget=forms.Select(attrs={'class': 'form-select', 'id': 'id_category_select'})
    )
    new_category_name = forms.CharField(
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control mt-2',
            'id': 'id_new_category_name',
            'placeholder': 'Type new category name...',
            'style': 'display: none;'
        })
    )
    # Split among: multi-select checkboxes, default all selected
    split_among = forms.ModelMultipleChoiceField(
        queryset=TripMember.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple(),
        label='Split Among Members',
        help_text='Select which members share this expense. Leave all checked to split equally among everyone.'
    )

    class Meta:
        model = Expense
        fields = ['title', 'amount', 'date', 'paid_by', 'payment_source', 'notes', 'bill_image']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Expense Description'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Amount', 'min': '0.01'}),
            'date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'paid_by': forms.Select(attrs={'class': 'form-select'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'placeholder': 'Optional notes', 'rows': 3}),
            'bill_image': forms.FileInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        self.trip = kwargs.pop('trip', None)
        self.current_member = kwargs.pop('current_member', None)
        super().__init__(*args, **kwargs)
        if self.trip:
            if self.current_member and self.current_member.role == 'MEMBER':
                self.fields['paid_by'].queryset = self.trip.members.filter(pk=self.current_member.pk)
                self.fields['paid_by'].initial = self.current_member.pk
                self.fields['paid_by'].disabled = True
            else:
                self.fields['paid_by'].queryset = self.trip.members.all()
                
            self.fields['split_among'].queryset = self.trip.members.all()
            
            # Populate category selection
            cats = self.trip.categories.all()
            choices = [('', '-- Select Category --')]
            for cat in cats:
                choices.append((str(cat.pk), cat.name))
            choices.append(('__new__', '+ Add New Category...'))
            self.fields['category_select'].choices = choices
            
            # If editing, select correct initial value
            if self.instance and self.instance.pk and self.instance.category:
                self.fields['category_select'].initial = str(self.instance.category.pk)

            # Default split_among: all members pre-selected (for new expenses)
            if not self.instance or not self.instance.pk:
                import datetime
                self.fields['split_among'].initial = self.trip.members.all()
                self.fields['date'].initial = datetime.date.today()
            else:
                # Editing: show existing selection (if empty → means "all")
                existing = self.instance.split_among.all()
                if existing.exists():
                    self.fields['split_among'].initial = existing
                else:
                    self.fields['split_among'].initial = self.trip.members.all()

    def clean(self):
        cleaned_data = super().clean()
        category_select = cleaned_data.get('category_select')
        new_category_name = cleaned_data.get('new_category_name')
        
        if not category_select:
            self.add_error('category_select', 'Please select a category.')
            
        if category_select == '__new__':
            if not new_category_name or not new_category_name.strip():
                self.add_error('new_category_name', 'Please type a name for your new category.')
            else:
                cleaned_data['category_name'] = new_category_name.strip()
        elif category_select:
            try:
                from .models import ExpenseCategory
                cat = ExpenseCategory.objects.get(pk=category_select)
                cleaned_data['category_name'] = cat.name
            except ExpenseCategory.DoesNotExist:
                self.add_error('category_select', 'Selected category does not exist.')
                
        return cleaned_data

class AttachmentForm(forms.ModelForm):
    class Meta:
        model = Attachment
        fields = ['title', 'file', 'expense']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Document Title (e.g. Boarding Pass)'}),
            'file': forms.FileInput(attrs={'class': 'form-control'}),
            'expense': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        self.trip = kwargs.pop('trip', None)
        super().__init__(*args, **kwargs)
        if self.trip:
            self.fields['expense'].queryset = self.trip.expenses.all()
            self.fields['expense'].required = False
            self.fields['expense'].empty_label = "General Trip Document (Not linked to any expense)"
