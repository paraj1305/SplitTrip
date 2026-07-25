from django.contrib.auth import login
from django.contrib.auth.views import LoginView as DjangoLoginView, LogoutView as DjangoLogoutView, PasswordChangeView as DjangoPasswordChangeView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, TemplateView, UpdateView
from django.shortcuts import redirect
from django.contrib import messages
from .models import User
from .forms import UserRegistrationForm, UserLoginForm, UserProfileForm

class RegisterView(CreateView):
    model = User
    form_class = UserRegistrationForm
    template_name = 'accounts/register.html'
    success_url = reverse_lazy('dashboard')

    def form_valid(self, form):
        # Save user
        user = form.save()
        
        # Automatically link any pre-existing TripMember profiles that match this user's email
        from trips.models import TripMember, MemberWallet
        unlinked_members = TripMember.objects.filter(
            email__iexact=user.email,
            user__isnull=True
        )
        for member in unlinked_members:
            member.user = user
            member.save()
            # Ensure a MemberWallet exists for this profile
            MemberWallet.objects.get_or_create(trip_member=member)
            
        # Login automatically
        login(self.request, user)
        messages.success(self.request, f"Welcome to SplitTrip, {user.first_name}!")
        return redirect(self.success_url)

class LoginView(DjangoLoginView):
    form_class = UserLoginForm
    template_name = 'accounts/login.html'
    
    def form_valid(self, form):
        messages.success(self.request, f"Welcome back, {form.get_user().first_name}!")
        return super().form_valid(form)

class LogoutView(DjangoLogoutView):
    next_page = reverse_lazy('login')
    
    def dispatch(self, request, *args, **kwargs):
        messages.info(request, "You have been logged out.")
        return super().dispatch(request, *args, **kwargs)

class PasswordChangeView(LoginRequiredMixin, SuccessMessageMixin, DjangoPasswordChangeView):
    template_name = 'accounts/password_change.html'
    success_url = reverse_lazy('profile')
    success_message = "Your password has been changed successfully!"

class ProfileView(LoginRequiredMixin, TemplateView):
    template_name = 'accounts/profile.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # We can pass user statistics (e.g. trips counts) here later
        return context

class ProfileEditView(LoginRequiredMixin, SuccessMessageMixin, UpdateView):
    model = User
    form_class = UserProfileForm
    template_name = 'accounts/profile_edit.html'
    success_url = reverse_lazy('profile')
    success_message = "Your profile has been updated successfully!"

    def get_object(self, queryset=None):
        return self.request.user
