from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView, TemplateView
from django.urls import reverse_lazy, reverse
from decimal import Decimal
from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from django.db import transaction
from django.db.models import Q, Sum, Count, Avg
from .models import Trip, TripMember, MemberWallet, WalletTransaction
from .forms import TripForm, TripMemberForm, WalletTransactionForm
from .services import add_advance_money
from accounts.models import User
from expenses.models import Expense, Settlement, ExpenseCategory

class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = 'trips/dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        
        # Trips queryset for the user
        user_trips = Trip.objects.filter(members__user=user).distinct()
        
        context['total_trips'] = user_trips.count()
        context['upcoming_trips'] = user_trips.filter(status='UPCOMING').count()
        context['ongoing_trips'] = user_trips.filter(status='ONGOING').count()
        context['completed_trips'] = user_trips.filter(status='COMPLETED').count()
        
        # Money Given (deposits in wallets in user's trips)
        money_given = WalletTransaction.objects.filter(
            wallet__trip_member__user=user, 
            transaction_type='DEPOSIT'
        ).aggregate(total=Sum('amount'))['total'] or 0
        context['money_given'] = money_given
        
        # Money to Receive (pending settlements where user is creditor)
        money_to_receive = Settlement.objects.filter(
            to_member__user=user,
            status='PENDING'
        ).aggregate(total=Sum('amount'))['total'] or 0
        context['money_to_receive'] = money_to_receive
        
        # Money to Pay (pending settlements where user is debtor)
        money_to_pay = Settlement.objects.filter(
            from_member__user=user,
            status='PENDING'
        ).aggregate(total=Sum('amount'))['total'] or 0
        context['money_to_pay'] = money_to_pay
        
        # Calculate user's share of total expenses
        personal_expenses_total = Decimal('0')
        for trip in user_trips:
            trip_total = trip.expenses.aggregate(total=Sum('amount'))['total'] or Decimal('0')
            member_count = trip.members.count()
            if member_count > 0:
                personal_expenses_total += Decimal(str(trip_total)) / Decimal(str(member_count))
        context['total_expenses'] = round(personal_expenses_total, 2)
        
        # Recent activity (mix of recent wallet transactions and expenses)
        recent_txs = WalletTransaction.objects.filter(
            wallet__trip_member__user=user
        ).select_related('wallet__trip_member__trip').order_by('-created_at')[:5]
        
        recent_expenses = Expense.objects.filter(
            trip__members__user=user
        ).distinct().select_related('trip', 'paid_by').order_by('-created_at')[:5]
        
        activities = []
        for tx in recent_txs:
            activities.append({
                'type': 'wallet',
                'date': tx.created_at,
                'title': f"Added advance of {tx.wallet.trip_member.trip.currency} {tx.amount}" if tx.transaction_type == 'DEPOSIT' else f"Wallet deducted {tx.wallet.trip_member.trip.currency} {tx.amount}",
                'trip': tx.wallet.trip_member.trip.name,
                'icon': 'bi-wallet-fill',
                'color': 'text-success' if tx.transaction_type == 'DEPOSIT' else 'text-danger'
            })
        for exp in recent_expenses:
            activities.append({
                'type': 'expense',
                'date': exp.created_at,
                'title': f"Expense recorded: {exp.title} ({exp.trip.currency} {exp.amount})",
                'trip': exp.trip.name,
                'icon': 'bi-cart-fill',
                'color': 'text-primary'
            })
            
        activities.sort(key=lambda x: x['date'], reverse=True)
        context['activities'] = activities[:8]
        
        # --- Charts Data ---
        # 1. Trip Spending (Total expenses per trip)
        trip_spending = []
        for trip in user_trips:
            total = trip.expenses.aggregate(total=Sum('amount'))['total'] or 0
            trip_spending.append({
                'label': trip.name,
                'value': float(total)
            })
        context['chart_trip_spending'] = trip_spending
        
        # 2. Category Wise Expenses (Aggregated by category across all user's trips)
        category_spending = Expense.objects.filter(
            trip__in=user_trips
        ).values('category__name').annotate(total=Sum('amount')).order_by('-total')
        
        context['chart_category_spending'] = [
            {'label': item['category__name'], 'value': float(item['total'] or 0)} 
            for item in category_spending
        ]
        
        # 3. Monthly Expenses (Total trip expenses by month)
        all_expenses = Expense.objects.filter(trip__in=user_trips).order_by('date')
        monthly_data = {}
        for exp in all_expenses:
            m_key = exp.date.strftime('%B %Y')
            monthly_data[m_key] = monthly_data.get(m_key, 0) + float(exp.amount)
            
        context['chart_monthly_spending'] = [
            {'label': k, 'value': v} for k, v in monthly_data.items()
        ][-6:]
        
        return context


class TripAccessMixin(UserPassesTestMixin):
    """
    Ensures that only users who are members of a trip or have unlocked it via passcode can view it.
    """
    def test_func(self):
        trip_id = self.kwargs.get('trip_id') or self.kwargs.get('pk')
        trip = get_object_or_404(Trip, pk=trip_id)
        
        # Check passcode unlock session flag
        if trip.passcode and self.request.session.get(f'trip_unlocked_{trip.pk}'):
            return True
            
        # Otherwise, normal check: must be authenticated and a trip member
        if self.request.user.is_authenticated:
            return TripMember.objects.filter(trip=trip, user=self.request.user).exists()
            
        return False

    def handle_no_permission(self):
        trip_id = self.kwargs.get('trip_id') or self.kwargs.get('pk')
        trip = get_object_or_404(Trip, pk=trip_id)
        
        # If the trip has a passcode, redirect to passcode unlock form
        if trip.passcode:
            return redirect('trip_unlock', trip_id=trip.pk)
            
        # If they aren't authenticated, redirect to login
        if not self.request.user.is_authenticated:
            return redirect('login')
            
        messages.error(self.request, "You do not have access to this trip.")
        return redirect('dashboard')

class TripAdminMixin(UserPassesTestMixin):
    """
    Ensures that only trip owners or admins can perform the action.
    """
    def test_func(self):
        trip_id = self.kwargs.get('trip_id') or self.kwargs.get('pk')
        trip = get_object_or_404(Trip, pk=trip_id)
        member = TripMember.objects.filter(trip=trip, user=self.request.user).first()
        return member and member.role in ['OWNER', 'ADMIN']

    def handle_no_permission(self):
        messages.error(self.request, "You do not have permission to manage this trip.")
        return redirect('dashboard')

class TripListView(LoginRequiredMixin, ListView):
    model = Trip
    template_name = 'trips/trip_list.html'
    context_object_name = 'trips'

    def get_queryset(self):
        # Fetch trips where the user is a member
        return Trip.objects.filter(members__user=self.request.user).distinct().order_by('-start_date')

class TripCreateView(LoginRequiredMixin, CreateView):
    model = Trip
    form_class = TripForm
    template_name = 'trips/trip_form.html'
    success_url = reverse_lazy('trip_list')

    def form_valid(self, form):
        with transaction.atomic():
            # Set the creator
            form.instance.created_by = self.request.user
            response = super().form_valid(form)
            trip = self.object
            
            # Create a TripMember for the owner
            member = TripMember.objects.create(
                trip=trip,
                user=self.request.user,
                name=self.request.user.get_full_name() or self.request.user.username,
                email=self.request.user.email,
                phone=self.request.user.phone,
                role='OWNER'
            )
            # Initialize owner's wallet
            MemberWallet.objects.create(trip_member=member)
            
            messages.success(self.request, f"Trip '{trip.name}' created successfully!")
            return response

class TripDetailView(TripAccessMixin, DetailView):
    model = Trip
    template_name = 'trips/trip_detail.html'
    context_object_name = 'trip'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        trip = self.object
        
        # Get active tab from GET params, default to 'overview'
        context['active_tab'] = self.request.GET.get('tab', 'overview')
        
        # Retrieve members, expenses, and settlements
        # Optimize queries using select_related/prefetch_related
        members = list(trip.members.all().select_related('user', 'wallet'))
        for m in members:
            m.advance_given = m.wallet.money_added if hasattr(m, 'wallet') else Decimal('0')
            m.out_of_pocket_spent = trip.expenses.filter(
                paid_by=m,
                payment_source='OUT_OF_POCKET'
            ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
        context['members'] = members
        
        # Calculate aggregates on ALL trip expenses (unfiltered)
        unfiltered_expenses = trip.expenses.all().select_related('paid_by', 'category')
        total_expenses = sum((exp.amount for exp in unfiltered_expenses), Decimal('0'))
        context['total_expenses'] = total_expenses
        
        # Apply search and filters to expenses list
        expenses = unfiltered_expenses
        
        search_q = self.request.GET.get('search_q')
        if search_q:
            expenses = expenses.filter(
                Q(title__icontains=search_q) |
                Q(location__icontains=search_q) |
                Q(notes__icontains=search_q)
            )
            
        cat_id = self.request.GET.get('filter_category')
        if cat_id:
            expenses = expenses.filter(category_id=cat_id)
            
        member_id = self.request.GET.get('filter_member')
        if member_id:
            expenses = expenses.filter(paid_by_id=member_id)
            
        date_start = self.request.GET.get('date_start')
        if date_start:
            expenses = expenses.filter(date__gte=date_start)
            
        date_end = self.request.GET.get('date_end')
        if date_end:
            expenses = expenses.filter(date__lte=date_end)
            
        min_amt = self.request.GET.get('min_amount')
        if min_amt:
            expenses = expenses.filter(amount__gte=min_amt)
            
        max_amt = self.request.GET.get('max_amount')
        if max_amt:
            expenses = expenses.filter(amount__lte=max_amt)
            
        context['expenses'] = expenses.order_by('-date', '-created_at')
        
        context['settlements'] = trip.settlements.all().select_related('from_member', 'to_member')
        context['attachments'] = trip.attachments.all().select_related('expense', 'uploaded_by')
        
        # Current user's member details in this trip
        if self.request.user.is_authenticated:
            context['my_member'] = trip.members.filter(user=self.request.user).first()
        else:
            context['my_member'] = None
        
        # Aggregate stats
        context['advance_collected'] = sum((m.wallet.money_added for m in context['members'] if hasattr(m, 'wallet')), Decimal('0'))
        context['wallet_balance'] = sum((m.wallet.balance for m in context['members'] if hasattr(m, 'wallet')), Decimal('0'))
        context['remaining_budget'] = trip.budget - total_expenses
        
        # Categories list
        context['categories'] = trip.categories.all()
        
        # --- TRAVEL ANALYTICS ---
        duration = (trip.end_date - trip.start_date).days + 1
        context['trip_duration_days'] = duration
        
        n_members = len(context['members'])
        avg_per_day = total_expenses / Decimal(str(duration)) if duration > 0 else Decimal('0')
        avg_per_person = total_expenses / Decimal(str(n_members)) if n_members > 0 else Decimal('0')
        highest_expense = max((exp.amount for exp in context['expenses']), default=Decimal('0'))
        
        # Daily totals for cheapest/most expensive day
        daily_totals = {}
        for exp in context['expenses']:
            daily_totals[exp.date] = daily_totals.get(exp.date, Decimal('0')) + exp.amount
            
        if daily_totals:
            most_expensive_day = max(daily_totals, key=daily_totals.get)
            cheapest_day = min(daily_totals, key=daily_totals.get)
            context['most_expensive_day'] = f"{most_expensive_day.strftime('%b %d, %Y')} ({trip.currency} {daily_totals[most_expensive_day]})"
            context['cheapest_day'] = f"{cheapest_day.strftime('%b %d, %Y')} ({trip.currency} {daily_totals[cheapest_day]})"
        else:
            context['most_expensive_day'] = "-"
            context['cheapest_day'] = "-"
            
        context['avg_per_day'] = round(avg_per_day, 2)
        context['avg_per_person'] = round(avg_per_person, 2)
        context['highest_expense'] = highest_expense
        
        # Per person budget calculations
        budget_per_person = trip.budget / Decimal(str(n_members)) if n_members > 0 else Decimal('0')
        remaining_budget_per_person = (trip.budget - total_expenses) / Decimal(str(n_members)) if n_members > 0 else Decimal('0')
        context['budget_per_person'] = round(budget_per_person, 2)
        context['remaining_budget_per_person'] = round(remaining_budget_per_person, 2)
        context['abs_remaining_budget_per_person'] = round(abs(remaining_budget_per_person), 2)
        
        # --- MEMBER ANALYTICS ---
        member_analytics = []
        equal_share = total_expenses / Decimal(str(n_members)) if n_members > 0 else Decimal('0')
        for m in context['members']:
            money_added = m.wallet.money_added if hasattr(m, 'wallet') else Decimal('0')
            balance = m.wallet.balance if hasattr(m, 'wallet') else Decimal('0')
            money_used = m.wallet.money_used if hasattr(m, 'wallet') else Decimal('0')
            out_of_pocket_spent = m.out_of_pocket_spent if hasattr(m, 'out_of_pocket_spent') else Decimal('0')
            
            # balance sheet: include money used + out of pocket spending
            net_val = money_used + out_of_pocket_spent - equal_share
            to_receive = round(net_val, 2) if net_val > 0 else Decimal('0')
            to_pay = round(-net_val, 2) if net_val < 0 else Decimal('0')
            
            member_analytics.append({
                'member': m,
                'money_added': money_added,
                'balance': balance,
                'money_used': money_used,
                'out_of_pocket_spent': out_of_pocket_spent,
                'equal_share': round(equal_share, 2),
                'to_receive': to_receive,
                'to_pay': to_pay
            })
        context['member_analytics'] = member_analytics
        
        # --- CATEGORY ANALYTICS ---
        category_analytics = []
        for cat in trip.categories.all():
            amt = sum(e.amount for e in context['expenses'] if e.category == cat)
            count = sum(1 for e in context['expenses'] if e.category == cat)
            category_analytics.append({
                'label': cat.name,
                'value': float(amt),
                'count': count
            })
        context['chart_trip_categories'] = category_analytics
        
        # --- DAILY SPENDING CHART DATA ---
        sorted_daily = sorted(daily_totals.items())
        context['chart_trip_daily'] = [
            {'label': k.strftime('%b %d'), 'value': float(v)} for k, v in sorted_daily
        ]
        
        return context

class TripUpdateView(LoginRequiredMixin, TripAdminMixin, UpdateView):
    model = Trip
    form_class = TripForm
    template_name = 'trips/trip_form.html'

    def get_success_url(self):
        return reverse('trip_detail', kwargs={'pk': self.object.pk})

    def form_valid(self, form):
        old_trip = Trip.objects.get(pk=self.object.pk)
        response = super().form_valid(form)
        if old_trip.status != 'COMPLETED' and self.object.status == 'COMPLETED':
            from notifications.services import create_notification
            for m in self.object.members.all():
                if m.user:
                    create_notification(
                        user=m.user,
                        title="Settlements Ready",
                        message=f"Trip '{self.object.name}' has been marked as COMPLETED. Settlements are now ready.",
                        notification_type='SETTLEMENT_READY'
                    )
        messages.success(self.request, "Trip details updated successfully!")
        return response

class TripDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Trip
    template_name = 'trips/trip_confirm_delete.html'
    success_url = reverse_lazy('trip_list')

    def test_func(self):
        # Only Owner can delete the trip
        trip = self.get_object()
        member = TripMember.objects.filter(trip=trip, user=self.request.user).first()
        return member and member.role == 'OWNER'

    def handle_no_permission(self):
        messages.error(self.request, "Only the trip owner can delete it.")
        return redirect('trip_detail', pk=self.get_object().pk)

    def form_valid(self, form):
        messages.success(self.request, f"Trip '{self.get_object().name}' deleted successfully.")
        return super().form_valid(form)

class MemberAddView(LoginRequiredMixin, TripAdminMixin, CreateView):
    model = TripMember
    form_class = TripMemberForm
    template_name = 'trips/member_form.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['trip'] = get_object_or_404(Trip, pk=self.kwargs['trip_id'])
        return context

    def get_success_url(self):
        return reverse('trip_detail', kwargs={'pk': self.kwargs['trip_id']}) + "?tab=overview"

    def form_valid(self, form):
        trip = get_object_or_404(Trip, pk=self.kwargs['trip_id'])
        form.instance.trip = trip
        
        email = form.cleaned_data.get('email')
        
        # Check if already a member
        if TripMember.objects.filter(trip=trip, email=email).exists():
            form.add_error('email', "A member with this email is already in the trip.")
            return self.form_invalid(form)
            
        with transaction.atomic():
            # Check if there is a registered user with this email
            user = User.objects.filter(email=email).first()
            if user:
                form.instance.user = user
                
            response = super().form_valid(form)
            
            # Initialize wallet
            MemberWallet.objects.create(trip_member=self.object)
            
            # Recalculate settlements to include the new member
            from expenses.services import calculate_settlements
            calculate_settlements(trip)
            
            messages.success(self.request, f"Added {self.object.name} to the trip!")
            return response

class MemberRemoveView(LoginRequiredMixin, TripAdminMixin, DeleteView):
    model = TripMember
    template_name = 'trips/member_confirm_delete.html'

    def get_success_url(self):
        return reverse('trip_detail', kwargs={'pk': self.object.trip.pk}) + "?tab=overview"

    def delete(self, request, *args, **kwargs):
        self.object = self.get_object()
        
        # Prevent removing owner
        if self.object.role == 'OWNER':
            messages.error(request, "The owner cannot be removed from the trip.")
            return redirect('trip_detail', pk=self.object.trip.pk)
            
        # Prevent removing if they have active transaction logs or wallet deductions
        has_transactions = WalletTransaction.objects.filter(wallet=self.object.wallet).exists()
        has_deductions = self.object.wallet.deductions.exists()
        has_paid_expenses = self.object.expenses_paid.exists()
        
        if has_transactions or has_deductions or has_paid_expenses:
            messages.error(
                request, 
                f"Cannot remove {self.object.name} because they have existing wallet transactions, expenses paid, or wallet deductions. To maintain accounting integrity, they must remain in the trip."
            )
            return redirect('trip_detail', pk=self.object.trip.pk)
            
        messages.success(request, f"Member '{self.object.name}' removed from the trip.")
        trip = self.object.trip
        response = super().delete(request, *args, **kwargs)
        from expenses.services import calculate_settlements
        calculate_settlements(trip)
        return response

class AdvanceAddView(LoginRequiredMixin, TripAccessMixin, CreateView):
    model = WalletTransaction
    form_class = WalletTransactionForm
    template_name = 'trips/advance_form.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['trip'] = get_object_or_404(Trip, pk=self.kwargs['trip_id'])
        context['members'] = context['trip'].members.all().select_related('user')
        return context

    def get_success_url(self):
        return reverse('trip_detail', kwargs={'pk': self.kwargs['trip_id']}) + "?tab=settlements"

    def form_valid(self, form):
        trip = get_object_or_404(Trip, pk=self.kwargs['trip_id'])
        member_id = self.request.POST.get('member')
        
        # Validate that the member exists and belongs to this trip
        trip_member = get_object_or_404(TripMember, pk=member_id, trip=trip)
        
        amount = form.cleaned_data.get('amount')
        payment_method = form.cleaned_data.get('payment_method')
        remark = form.cleaned_data.get('remark')
        
        # Call the service layer to add advance money inside transaction
        add_advance_money(
            trip_member=trip_member,
            amount=amount,
            payment_method=payment_method,
            remark=remark
        )
        
        messages.success(self.request, f"Successfully added {trip.currency} {amount} as advance for {trip_member.name}!")
        return redirect(self.get_success_url())

class WalletHistoryView(LoginRequiredMixin, TripAccessMixin, ListView):
    model = WalletTransaction
    template_name = 'trips/wallet_history.html'
    context_object_name = 'transactions'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['trip'] = get_object_or_404(Trip, pk=self.kwargs['trip_id'])
        return context

    def get_queryset(self):
        trip = get_object_or_404(Trip, pk=self.kwargs['trip_id'])
        return WalletTransaction.objects.filter(wallet__trip_member__trip=trip).select_related('wallet__trip_member').order_by('-created_at')

from django.views import View
from django.shortcuts import render

class TripUnlockView(View):
    def get(self, request, trip_id):
        trip = get_object_or_404(Trip, pk=trip_id)
        return render(request, 'trips/trip_unlock.html', {'trip': trip})

    def post(self, request, trip_id):
        trip = get_object_or_404(Trip, pk=trip_id)
        entered_passcode = request.POST.get('passcode')
        
        if entered_passcode == trip.passcode:
            request.session[f'trip_unlocked_{trip.pk}'] = True
            messages.success(request, f"Trip '{trip.name}' unlocked successfully!")
            return redirect('trip_detail', pk=trip.pk)
            
        messages.error(request, "Incorrect passcode. Please try again.")
        return render(request, 'trips/trip_unlock.html', {'trip': trip})
