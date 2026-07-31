from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.views import View
from django.views.generic import CreateView, UpdateView, DeleteView, DetailView, ListView
from django.urls import reverse
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from django.db import transaction
from django.db.models import Q, Sum, Count
from django.core.exceptions import ValidationError
from trips.models import Trip, TripMember, WalletTransaction
from trips.views import TripAccessMixin, TripAdminMixin, TripMemberMixin
from .models import Expense, ExpenseCategory, ExpenseDeduction, Settlement, Attachment
from .forms import ExpenseForm, AttachmentForm
from .services import process_expense_deduction, revert_expense_deduction, calculate_settlements
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter
from xhtml2pdf import pisa
from django.template.loader import get_template
from django.http import HttpResponse

class ExpenseCreateView(TripMemberMixin, CreateView):
    model = Expense
    form_class = ExpenseForm
    template_name = 'expenses/expense_form.html'

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        trip = get_object_or_404(Trip, pk=self.kwargs['trip_id'])
        kwargs['trip'] = trip
        kwargs['current_member'] = trip.members.filter(user=self.request.user).first()
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        trip = get_object_or_404(Trip, pk=self.kwargs['trip_id'])
        context['trip'] = trip
        context['members'] = trip.members.all()
        # Pre-select the current logged-in user's member
        context['current_member'] = trip.members.filter(user=self.request.user).first()
        # Provide categories for datalist autocomplete
        context['existing_categories'] = ExpenseCategory.objects.filter(
            Q(trip=trip) | Q(trip__isnull=True)
        ).values_list('name', flat=True).distinct()
        return context

    def get_success_url(self):
        return reverse('trip_detail', kwargs={'pk': self.kwargs['trip_id']}) + "?tab=expenses"

    def form_valid(self, form):
        trip = get_object_or_404(Trip, pk=self.kwargs['trip_id'])
        form.instance.trip = trip

        category_name = form.cleaned_data.get('category_name').strip()

        try:
            with transaction.atomic():
                # Smart Categories: check global first, then trip specific
                category = ExpenseCategory.objects.filter(
                    Q(trip=trip) | Q(trip__isnull=True),
                    name__iexact=category_name
                ).first()

                if not category:
                    category = ExpenseCategory.objects.create(trip=trip, name=category_name)

                form.instance.category = category

                # Save expense
                expense = form.save()

                # Set split_among members (M2M must be set after save)
                split_ids = self.request.POST.getlist('split_member_ids')
                if split_ids:
                    expense.split_among.set(split_ids)
                else:
                    expense.split_among.clear()

                # Run deduction logic (may raise ValidationError)
                process_expense_deduction(expense)

        except ValidationError as e:
            # atomic() auto-rolls back; form_invalid is called in a clean transaction
            form.add_error(None, e.message)
            return self.form_invalid(form)

        messages.success(self.request, f"Expense '{expense.title}' recorded and deducted from wallets!")
        return redirect(self.get_success_url())

class ExpenseUpdateView(TripAdminMixin, UpdateView):
    model = Expense
    form_class = ExpenseForm
    template_name = 'expenses/expense_form.html'

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['trip'] = self.object.trip
        kwargs['current_member'] = self.object.trip.members.filter(user=self.request.user).first()
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['trip'] = self.object.trip
        context['members'] = self.object.trip.members.all()
        context['existing_categories'] = ExpenseCategory.objects.filter(
            Q(trip=self.object.trip) | Q(trip__isnull=True)
        ).values_list('name', flat=True).distinct()
        return context

    def get_success_url(self):
        return reverse('trip_detail', kwargs={'pk': self.object.trip.pk}) + "?tab=expenses"

    def form_valid(self, form):
        trip = self.object.trip
        category_name = form.cleaned_data.get('category_name').strip()

        try:
            with transaction.atomic():
                # Revert old wallet deductions before re-applying
                revert_expense_deduction(self.object)

                # Find/create category
                category = ExpenseCategory.objects.filter(
                    Q(trip=trip) | Q(trip__isnull=True),
                    name__iexact=category_name
                ).first()
                if not category:
                    category = ExpenseCategory.objects.create(trip=trip, name=category_name)

                form.instance.category = category

                expense = form.save()

                # Update split_among members
                split_ids = self.request.POST.getlist('split_member_ids')
                if split_ids:
                    expense.split_among.set(split_ids)
                else:
                    expense.split_among.clear()

                # Apply new wallet deductions (may raise ValidationError)
                process_expense_deduction(expense)

        except ValidationError as e:
            # atomic() auto-rolls back; form_invalid is called in a clean transaction
            form.add_error(None, e.message)
            return self.form_invalid(form)

        messages.success(self.request, "Expense updated successfully!")
        return redirect(self.get_success_url())

class ExpenseDeleteView(TripAdminMixin, DeleteView):
    model = Expense
    template_name = 'expenses/expense_confirm_delete.html'

    def get_success_url(self):
        return reverse('trip_detail', kwargs={'pk': self.object.trip.pk}) + "?tab=expenses"

    def delete(self, request, *args, **kwargs):
        self.object = self.get_object()
        with transaction.atomic():
            # Revert wallet balances
            revert_expense_deduction(self.object)
            # Delete expense
            self.object.delete()
        messages.success(request, "Expense deleted and wallet balances restored.")
        return redirect(self.get_success_url())

class ExpenseDetailView(TripAccessMixin, DetailView):
    model = Expense
    template_name = 'expenses/expense_detail.html'
    context_object_name = 'expense'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['trip'] = self.object.trip
        context['deductions'] = self.object.deductions.all().select_related('wallet__trip_member')
        context['attachments'] = self.object.attachments.all()
        # Split members: explicit selection or all trip members
        context['split_members'] = self.object.get_split_members()
        context['is_split_all'] = not self.object.split_among.exists()
        
        if self.request.user.is_authenticated:
            context['current_member'] = self.object.trip.members.filter(user=self.request.user).first()
        else:
            context['current_member'] = None
            
        return context

class CategoryListView(TripAccessMixin, ListView):
    model = ExpenseCategory
    template_name = 'expenses/category_list.html'
    context_object_name = 'categories'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        trip = get_object_or_404(Trip, pk=self.kwargs['trip_id'])
        context['trip'] = trip
        
        # Calculate stats for categories
        # Total trip expenses
        total_expenses = trip.expenses.aggregate(total=Sum('amount'))['total'] or 1 # Avoid division by zero
        
        category_stats = ExpenseCategory.objects.filter(
            Q(trip=trip) | Q(trip__isnull=True)
        ).annotate(
            expense_count=Count('expenses', filter=Q(expenses__trip=trip)),
            total_amount=Sum('expenses__amount', filter=Q(expenses__trip=trip))
        ).order_by('-total_amount')
        
        # Calculate percentages
        stats_list = []
        for cat in category_stats:
            amt = cat.total_amount or 0
            pct = (amt / total_expenses) * 100
            stats_list.append({
                'category': cat,
                'count': cat.expense_count,
                'amount': amt,
                'percentage': round(pct, 2)
            })
            
        context['category_stats'] = stats_list
        return context

class SettlementMarkPaidView(LoginRequiredMixin, TripAdminMixin, View):
    def post(self, request, trip_id, pk):
        settlement = get_object_or_404(Settlement, pk=pk, trip_id=trip_id)
        settlement.status = 'PAID'
        settlement.save()
        messages.success(request, f"Settlement of {settlement.trip.currency} {settlement.amount} marked as paid.")
        return redirect(reverse('trip_detail', kwargs={'pk': trip_id}) + "?tab=settlements")

class AttachmentAddView(LoginRequiredMixin, TripMemberMixin, CreateView):
    model = Attachment
    form_class = AttachmentForm
    template_name = 'expenses/attachment_form.html'

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['trip'] = get_object_or_404(Trip, pk=self.kwargs['trip_id'])
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['trip'] = get_object_or_404(Trip, pk=self.kwargs['trip_id'])
        return context

    def get_success_url(self):
        return reverse('trip_detail', kwargs={'pk': self.kwargs['trip_id']}) + "?tab=overview"

    def form_valid(self, form):
        trip = get_object_or_404(Trip, pk=self.kwargs['trip_id'])
        form.instance.trip = trip
        
        # Link current user as uploader member
        member = trip.members.filter(user=self.request.user).first()
        if not member:
            messages.error(self.request, "You are not a member of this trip.")
            return redirect('dashboard')
            
        form.instance.uploaded_by = member
        response = super().form_valid(form)
        messages.success(self.request, "Document uploaded successfully!")
        return response

class AttachmentDeleteView(LoginRequiredMixin, TripAdminMixin, DeleteView):
    model = Attachment
    template_name = 'expenses/attachment_confirm_delete.html'

    def get_success_url(self):
        return reverse('trip_detail', kwargs={'pk': self.object.trip.pk}) + "?tab=overview"

    def delete(self, request, *args, **kwargs):
        self.object = self.get_object()
        # Verify uploader or admin/owner
        member = self.object.trip.members.filter(user=request.user).first()
        is_uploader = self.object.uploaded_by == member
        is_admin_or_owner = member and member.role in ['OWNER', 'ADMIN']
        
        if not (is_uploader or is_admin_or_owner):
            messages.error(request, "You do not have permission to delete this attachment.")
            return redirect('trip_detail', pk=self.object.trip.pk)
            
        messages.success(request, "Attachment deleted successfully.")
        return super().delete(request, *args, **kwargs)

class ExportPDFView(TripAccessMixin, View):
    def get(self, request, trip_id):
        trip = get_object_or_404(Trip, pk=trip_id)
        template = get_template('expenses/report_pdf.html')
        
        members = trip.members.all().select_related('user', 'wallet')
        expenses = trip.expenses.all().select_related('paid_by', 'category').order_by('date')
        settlements = trip.settlements.all().select_related('from_member', 'to_member')
        wallet_transactions = WalletTransaction.objects.filter(
            wallet__trip_member__trip=trip
        ).select_related('wallet__trip_member').order_by('created_at')
        
        # Calculate categories total
        categories = []
        for cat in trip.categories.all():
            amt = sum(e.amount for e in expenses if e.category == cat)
            categories.append({
                'name': cat.name,
                'amount': amt
            })
            
        context = {
            'trip': trip,
            'members': members,
            'expenses': expenses,
            'settlements': settlements,
            'wallet_transactions': wallet_transactions,
            'categories': categories,
            'total_expenses': sum(e.amount for e in expenses),
            'advance_collected': sum(m.wallet.money_added for m in members if hasattr(m, 'wallet')),
            'wallet_balance': sum(m.wallet.balance for m in members if hasattr(m, 'wallet')),
        }
        
        html = template.render(context)
        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="SplitTrip_Report_{trip.name.replace(" ", "_")}.pdf"'
        
        pisa_status = pisa.CreatePDF(html, dest=response)
        if pisa_status.err:
            return HttpResponse('Error generating PDF report', status=500)
        return response

class ExportExcelView(TripAccessMixin, View):
    def get(self, request, trip_id):
        trip = get_object_or_404(Trip, pk=trip_id)
        wb = openpyxl.Workbook()
        
        # Styling Setup
        title_font = Font(name='Segoe UI', size=14, bold=True, color='FFFFFF')
        header_font = Font(name='Segoe UI', size=11, bold=True, color='FFFFFF')
        normal_font = Font(name='Segoe UI', size=10)
        bold_font = Font(name='Segoe UI', size=10, bold=True)
        
        primary_fill = PatternFill(start_color='4F46E5', end_color='4F46E5', fill_type='solid')
        gray_fill = PatternFill(start_color='475569', end_color='475569', fill_type='solid')
        
        # Sheet 1: Overview
        ws = wb.active
        ws.title = "Overview"
        ws.merge_cells('A1:D1')
        ws['A1'] = f"SplitTrip Report - {trip.name}"
        ws['A1'].font = title_font
        ws['A1'].fill = primary_fill
        ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 40
        
        ws['A3'] = "Destination"
        ws['B3'] = trip.destination
        ws['A4'] = "Start Date"
        ws['B4'] = trip.start_date.strftime('%Y-%m-%d')
        ws['A5'] = "End Date"
        ws['B5'] = trip.end_date.strftime('%Y-%m-%d')
        ws['A6'] = "Budget"
        ws['B6'] = f"{trip.currency} {trip.budget}"
        ws['A7'] = "Status"
        ws['B7'] = trip.get_status_display()
        
        for r in range(3, 8):
            ws.cell(row=r, column=1).font = bold_font
            ws.cell(row=r, column=2).font = normal_font
            
        # Sheet 2: Members & Wallets
        ws2 = wb.create_sheet(title="Members & Wallets")
        ws2.append(["Member Name", "Email", "Role", "Money Added", "Money Used", "Remaining Balance"])
        for col in range(1, 7):
            cell = ws2.cell(row=1, column=col)
            cell.font = header_font
            cell.fill = gray_fill
            cell.alignment = Alignment(horizontal='center')
            
        members = trip.members.all().select_related('wallet')
        for m in members:
            ws2.append([
                m.name,
                m.email,
                m.get_role_display(),
                float(m.wallet.money_added) if hasattr(m, 'wallet') else 0.0,
                float(m.wallet.money_used) if hasattr(m, 'wallet') else 0.0,
                float(m.wallet.balance) if hasattr(m, 'wallet') else 0.0
            ])
            
        # Sheet 3: Expenses
        ws3 = wb.create_sheet(title="Expenses")
        ws3.append(["Date", "Title", "Category", "Paid By", "Paid Via", "Amount", "Location", "Notes"])
        for col in range(1, 9):
            cell = ws3.cell(row=1, column=col)
            cell.font = header_font
            cell.fill = gray_fill
            cell.alignment = Alignment(horizontal='center')
            
        expenses = trip.expenses.all().select_related('paid_by', 'category')
        for e in expenses:
            ws3.append([
                e.date.strftime('%Y-%m-%d'),
                e.title,
                e.category.name,
                e.paid_by.name,
                e.get_payment_source_display(),
                float(e.amount),
                e.location,
                e.notes
            ])
            
        # Sheet 4: Wallet Transaction History
        ws4 = wb.create_sheet(title="Wallet History")
        ws4.append(["Timestamp", "Member Name", "Transaction Type", "Amount", "Payment Method", "Remark", "Transaction ID"])
        for col in range(1, 8):
            cell = ws4.cell(row=1, column=col)
            cell.font = header_font
            cell.fill = gray_fill
            cell.alignment = Alignment(horizontal='center')
            
        txs = WalletTransaction.objects.filter(wallet__trip_member__trip=trip).select_related('wallet__trip_member')
        for tx in txs:
            ws4.append([
                tx.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                tx.wallet.trip_member.name,
                tx.get_transaction_type_display(),
                float(tx.amount),
                tx.payment_method,
                tx.remark,
                tx.transaction_id
            ])
            
        # Sheet 5: Settlements
        ws5 = wb.create_sheet(title="Settlements")
        ws5.append(["From Member", "To Member", "Amount", "Status"])
        for col in range(1, 5):
            cell = ws5.cell(row=1, column=col)
            cell.font = header_font
            cell.fill = gray_fill
            cell.alignment = Alignment(horizontal='center')
            
        sets = trip.settlements.all().select_related('from_member', 'to_member')
        for s in sets:
            ws5.append([
                s.from_member.name,
                s.to_member.name,
                float(s.amount),
                s.get_status_display()
            ])
            
        # Auto-adjust column width
        for ws_sheet in wb.worksheets:
            for col in ws_sheet.columns:
                max_len = 0
                for cell in col:
                    if cell.value:
                        max_len = max(max_len, len(str(cell.value)))
                col_letter = get_column_letter(col[0].column)
                ws_sheet.column_dimensions[col_letter].width = max(max_len + 3, 10)
                
        response = HttpResponse(content_type='application/vnd.openpyxl-sheet')
        response['Content-Disposition'] = f'attachment; filename="SplitTrip_Report_{trip.name.replace(" ", "_")}.xlsx"'
        wb.save(response)
        return response
