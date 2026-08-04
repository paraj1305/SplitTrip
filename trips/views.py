from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView, TemplateView, View
from django.urls import reverse_lazy, reverse
from decimal import Decimal
from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from django.db import transaction
from django.db.models import Q, Sum, Count, Avg
from .models import Trip, TripMember, MemberWallet, WalletTransaction, Destination
from .forms import TripForm, TripMemberForm, WalletTransactionForm
from . import ai_service
from .services import add_advance_money
from accounts.models import User
from expenses.models import Expense, Settlement, ExpenseCategory


# ─── Curated destination data (no API key needed) ──────────────────────────────
DESTINATIONS = [
        {
        "id": "dubai",
        "name": "Dubai",
        "country": "UAE",
        "region": "Middle East",
        "emoji": "🌆",
        "tagline": "Where luxury meets the desert",
        "description": "Futuristic skylines, world records, and the most extravagant shopping & dining experiences on the planet.",
        "image": "https://images.unsplash.com/photo-1512453979798-5ea266f8880c?w=800&h=500&fit=crop",
        "avg_daily_cost": 10000,
        "currency": "₹",
        "best_time": "Nov – Mar",
        "highlights": ["Burj Khalifa", "Desert Safari", "Palm Jumeirah", "Dubai Mall"],
        "tags": ["luxury", "shopping", "modern"],
    },
    {
        "id": "goa",
        "name": "Goa",
        "country": "India",
        "region": "Asia",
        "emoji": "🏖️",
        "tagline": "Sun, sand & vibes",
        "description": "India's beach paradise with shimmering shores, vibrant nightlife, Portuguese heritage, and the freshest seafood you'll ever taste.",
        "image": "https://images.unsplash.com/photo-1512343879784-a960bf40e7f2?w=800&h=500&fit=crop",
        "avg_daily_cost": 1000,
        "currency": "₹",
        "best_time": "Nov – Feb",
        "highlights": ["Baga Beach", "Dudhsagar Falls", "Old Goa Churches", "Night Markets"],
        "tags": ["beach", "nightlife", "heritage"],
    },
    {
        "id": "manali",
        "name": "Manali",
        "country": "India",
        "region": "Asia",
        "emoji": "🏔️",
        "tagline": "Where mountains touch the sky",
        "description": "Snow-capped peaks, adventure sports, and cozy cafés in the Himalayas. Perfect for trekkers, bikers, and couples alike.",
        "image": "https://images.unsplash.com/photo-1626621341517-bbf3d9990a23?w=800&h=500&fit=crop",
        "avg_daily_cost": 1000,
        "currency": "₹",
        "best_time": "Oct – Jun",
        "highlights": ["Rohtang Pass", "Solang Valley", "Old Manali", "Hadimba Temple"],
        "tags": ["mountains", "adventure", "snow"],
    },
    {
        "id": "bali",
        "name": "Bali",
        "country": "Indonesia",
        "region": "Asia",
        "emoji": "🌴",
        "tagline": "Island of the Gods",
        "description": "Tropical paradise with ancient temples, emerald rice terraces, luxury resorts, and a spiritual energy unlike anywhere else.",
        "image": "https://images.unsplash.com/photo-1537996194471-e657df975ab4?w=800&h=500&fit=crop",
        "avg_daily_cost": 3500,
        "currency": "₹",
        "best_time": "Apr – Oct",
        "highlights": ["Uluwatu Temple", "Tegallalang Rice Terraces", "Seminyak Beach", "Mount Batur"],
        "tags": ["tropical", "temples", "luxury"],
    },
    {
        "id": "paris",
        "name": "Paris",
        "country": "France",
        "region": "Europe",
        "emoji": "🗼",
        "tagline": "The city of light & love",
        "description": "Iconic boulevards, world-class art, fine cuisine, and the most romantic ambience in the world. Every corner is a postcard.",
        "image": "https://images.unsplash.com/photo-1499856871958-5b9627545d1a?w=800&h=500&fit=crop",
        "avg_daily_cost": 12000,
        "currency": "₹",
        "best_time": "Apr – Jun, Sep – Oct",
        "highlights": ["Eiffel Tower", "Louvre Museum", "Seine River Cruise", "Montmartre"],
        "tags": ["romance", "art", "culture"],
    },
    {
        "id": "dubai",
        "name": "Dubai",
        "country": "UAE",
        "region": "Middle East",
        "emoji": "🌆",
        "tagline": "Where luxury meets the desert",
        "description": "Futuristic skylines, world records, and the most extravagant shopping & dining experiences on the planet.",
        "image": "https://images.unsplash.com/photo-1512453979798-5ea266f8880c?w=800&h=500&fit=crop",
        "avg_daily_cost": 15000,
        "currency": "₹",
        "best_time": "Nov – Mar",
        "highlights": ["Burj Khalifa", "Desert Safari", "Palm Jumeirah", "Dubai Mall"],
        "tags": ["luxury", "shopping", "modern"],
    },
    {
        "id": "thailand",
        "name": "Bangkok",
        "country": "Thailand",
        "region": "Asia",
        "emoji": "🛕",
        "tagline": "Land of smiles & street food",
        "description": "A whirlwind of golden temples, bustling street markets, legendary nightlife, and mouthwatering cuisine at every corner.",
        "image": "https://images.unsplash.com/photo-1508009603885-50cf7c579365?w=800&h=500&fit=crop",
        "avg_daily_cost": 3000,
        "currency": "₹",
        "best_time": "Nov – Feb",
        "highlights": ["Grand Palace", "Chatuchak Market", "Wat Arun", "Khao San Road"],
        "tags": ["temples", "food", "nightlife"],
    },
    {
        "id": "santorini",
        "name": "Santorini",
        "country": "Greece",
        "region": "Europe",
        "emoji": "🏛️",
        "tagline": "Sunsets that stop time",
        "description": "Iconic white-washed houses, volcanic black sand beaches, and caldera sunsets that make every photo look like a painting.",
        "image": "https://images.unsplash.com/photo-1570077188670-e3a8d69ac5ff?w=800&h=500&fit=crop",
        "avg_daily_cost": 14000,
        "currency": "₹",
        "best_time": "Apr – Oct",
        "highlights": ["Oia Sunset", "Caldera Views", "Red Beach", "Wine Tours"],
        "tags": ["romance", "islands", "luxury"],
    },
    {
        "id": "tokyo",
        "name": "Tokyo",
        "country": "Japan",
        "region": "Asia",
        "emoji": "🗾",
        "tagline": "Future meets tradition",
        "description": "Neon-lit streets, ancient shrines, world's best ramen, cherry blossoms, and a culture that surprises you at every turn.",
        "image": "https://images.unsplash.com/photo-1540959733332-eab4deabeeaf?w=800&h=500&fit=crop",
        "avg_daily_cost": 10000,
        "currency": "₹",
        "best_time": "Mar – May, Sep – Nov",
        "highlights": ["Shibuya Crossing", "Senso-ji Temple", "Akihabara", "Mount Fuji Day Trip"],
        "tags": ["culture", "food", "technology"],
    },
    {
        "id": "kerala",
        "name": "Kerala",
        "country": "India",
        "region": "Asia",
        "emoji": "🌿",
        "tagline": "God's own country",
        "description": "Lush backwaters, spice-scented hills, Ayurvedic retreats, and the most serene houseboat rides through emerald waterways.",
        "image": "https://images.unsplash.com/photo-1602216056096-3b40cc0c9944?w=800&h=500&fit=crop",
        "avg_daily_cost": 2200,
        "currency": "₹",
        "best_time": "Sep – Mar",
        "highlights": ["Alleppey Backwaters", "Munnar Tea Gardens", "Kovalam Beach", "Wayanad Wildlife"],
        "tags": ["nature", "wellness", "backwaters"],
    },
    {
        "id": "maldives",
        "name": "Maldives",
        "country": "Maldives",
        "region": "Asia",
        "emoji": "🏝️",
        "tagline": "Paradise on water",
        "description": "Crystal-clear lagoons, overwater bungalows, vibrant coral reefs, and the most Instagrammable sunrises on the planet.",
        "image": "https://images.unsplash.com/photo-1514282401047-d79a71a590e8?w=800&h=500&fit=crop",
        "avg_daily_cost": 25000,
        "currency": "₹",
        "best_time": "Nov – Apr",
        "highlights": ["Overwater Villas", "Snorkeling", "Sunset Cruises", "Whale Shark Diving"],
        "tags": ["luxury", "beach", "diving"],
    },
    {
        "id": "rajasthan",
        "name": "Jaipur",
        "country": "India",
        "region": "Asia",
        "emoji": "🏰",
        "tagline": "Land of maharajas",
        "description": "The Pink City dazzles with forts, palaces, colorful bazaars, and a culture so rich it feels like stepping into a royal era.",
        "image": "https://images.unsplash.com/photo-1477587458883-47145ed94b50?w=800&h=500&fit=crop",
        "avg_daily_cost": 2000,
        "currency": "₹",
        "best_time": "Oct – Mar",
        "highlights": ["Amber Fort", "Hawa Mahal", "Johari Bazaar", "City Palace"],
        "tags": ["heritage", "culture", "royalty"],
    },
    {
        "id": "new-york",
        "name": "New York",
        "country": "USA",
        "region": "Americas",
        "emoji": "🗽",
        "tagline": "The city that never sleeps",
        "description": "Times Square chaos, Central Park calm, Broadway magic, and a skyline that has inspired dreamers for over a century.",
        "image": "https://images.unsplash.com/photo-1496442226666-8d4d0e62e6e9?w=800&h=500&fit=crop",
        "avg_daily_cost": 18000,
        "currency": "₹",
        "best_time": "Apr – Jun, Sep – Nov",
        "highlights": ["Times Square", "Central Park", "Brooklyn Bridge", "Statue of Liberty"],
        "tags": ["city", "culture", "entertainment"],
    },
    {
        "id": "singapore",
        "name": "Singapore",
        "country": "Singapore",
        "region": "Asia",
        "emoji": "🦁",
        "tagline": "Clean, green & dazzling",
        "description": "A futuristic city-state where Gardens by the Bay meets hawker street food, world-class malls, and spotless streets.",
        "image": "https://images.unsplash.com/photo-1525625293386-3f8f99389edd?w=800&h=500&fit=crop",
        "avg_daily_cost": 8000,
        "currency": "₹",
        "best_time": "Feb – Apr",
        "highlights": ["Marina Bay Sands", "Gardens by the Bay", "Sentosa Island", "Hawker Centres"],
        "tags": ["modern", "food", "family"],
    },
    {
        "id": "london",
        "name": "London",
        "country": "UK",
        "region": "Europe",
        "emoji": "🎡",
        "tagline": "Where history breathes",
        "description": "Royal palaces, world-class museums, diverse food scenes, iconic red buses, and a pub culture you'll want to stay forever for.",
        "image": "https://images.unsplash.com/photo-1513635269975-59663e0ac1ad?w=800&h=500&fit=crop",
        "avg_daily_cost": 16000,
        "currency": "₹",
        "best_time": "Jun – Sep",
        "highlights": ["Tower Bridge", "British Museum", "Covent Garden", "Notting Hill"],
        "tags": ["heritage", "culture", "royalty"],
    },
    {
        "id": "ladakh",
        "name": "Ladakh",
        "country": "India",
        "region": "Asia",
        "emoji": "🧘",
        "tagline": "The last frontier",
        "description": "Barren lunar landscapes, turquoise high-altitude lakes, ancient Buddhist monasteries and the most thrilling roads on Earth.",
        "image": "https://images.unsplash.com/photo-1587474260584-136574528ed5?w=800&h=500&fit=crop",
        "avg_daily_cost": 2800,
        "currency": "₹",
        "best_time": "Jun – Sep",
        "highlights": ["Pangong Lake", "Nubra Valley", "Thiksey Monastery", "Magnetic Hill"],
        "tags": ["adventure", "mountains", "spiritual"],
    },
]

REGIONS = ["All", "Asia", "Europe", "Middle East", "Americas"]


class LandingView(TemplateView):
    """Public landing page redirects authenticated users to dashboard."""
    template_name = 'landing.html'

    def get(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect('dashboard')
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['featured_destinations'] = DESTINATIONS[:5]

        # Marquee reviews row 1 (scrolls left → right)
        context['marquee_row1'] = [
            {'name': 'Rahul M.', 'initial': 'R', 'color': 'linear-gradient(135deg,#6366f1,#8b5cf6)',
             'trip': '🏔️ Manali · 6 people', 'text': 'Used Splitly for our 10-day Manali road trip. No fight about money, ever. The settlement screen was pure magic!'},
            {'name': 'Priya S.', 'initial': 'P', 'color': 'linear-gradient(135deg,#ec4899,#f43f5e)',
             'trip': '🌴 Bali · 4 people', 'text': 'Finally an app that handles advance money properly! Splitly tracked every rupee perfectly through Bali.'},
            {'name': 'Arjun K.', 'initial': 'A', 'color': 'linear-gradient(135deg,#f59e0b,#f97316)',
             'trip': '🗼 Europe · 5 people', 'text': 'The PDF export saved us during our Europe trip. Showed it to our bank for currency reimbursement. So professional!'},
            {'name': 'Sneha R.', 'initial': 'S', 'color': 'linear-gradient(135deg,#14b8a6,#06b6d4)',
             'trip': '🏖️ Goa · 8 people', 'text': 'We had 8 people with different budgets. Splitly handled the wallet contributions perfectly. Zero drama the whole trip!'},
            {'name': 'Dev T.', 'initial': 'D', 'color': 'linear-gradient(135deg,#10b981,#14b8a6)',
             'trip': '🗻 Leh-Ladakh · 4 people', 'text': 'The category tracking is amazing. Could see exactly how much we spent on food vs transport. Total game changer.'},
        ]

        # Marquee reviews row 2 (scrolls right → left, different reviews)
        context['marquee_row2'] = [
            {'name': 'Kavya N.', 'initial': 'K', 'color': 'linear-gradient(135deg,#8b5cf6,#6366f1)',
             'trip': '🌸 Thailand · 6 people', 'text': 'Group wallets are brilliant! Everyone put in their share upfront and Splitly handled all the deductions automatically. Love it!'},
            {'name': 'Rohan P.', 'initial': 'R', 'color': 'linear-gradient(135deg,#f43f5e,#ec4899)',
             'trip': '🏝️ Andaman · 5 people', 'text': 'Best trip app ever. The settlement calculation is so smart it figured out the minimum payments needed in seconds.'},
            {'name': 'Ananya B.', 'initial': 'A', 'color': 'linear-gradient(135deg,#06b6d4,#14b8a6)',
             'trip': '🌊 Maldives · 3 people', 'text': 'We used Splitly for a Maldives honeymoon trip with another couple. Perfect for tracking shared vs personal expenses!'},
            {'name': 'Vikram S.', 'initial': 'V', 'color': 'linear-gradient(135deg,#f97316,#f59e0b)',
             'trip': '🏜️ Rajasthan · 7 people', 'text': 'Splitly made our 7-person Rajasthan road trip completely stress-free. Mark as settled feature is chef\'s kiss 🤌'},
            {'name': 'Meera J.', 'initial': 'M', 'color': 'linear-gradient(135deg,#a855f7,#8b5cf6)',
             'trip': '🗺️ Kashmir · 4 people', 'text': 'The notification system kept everyone in the loop. No one could say "I didn\'t know" about any expense. Brilliant!'},
        ]
        return context


class DestinationsView(TemplateView):
    """Explore destinations page with search."""
    template_name = 'trips/destinations.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        query = self.request.GET.get('q', '').strip()
        region = self.request.GET.get('region', 'All')

        # Seed initial destinations if empty
        if not Destination.objects.exists():
            for d in DESTINATIONS:
                Destination.objects.create(
                    name=d['name'], country=d['country'], region=d['region'], emoji=d['emoji'],
                    tagline=d['tagline'], description=d['description'], image_url=d['image'],
                    avg_daily_cost=d['avg_daily_cost'], currency=d['currency'], best_time=d['best_time'],
                    highlights=d['highlights'], tags=d['tags']
                )

        destinations = Destination.objects.all()
        
        if region and region != 'All':
            destinations = destinations.filter(region=region)
            
        if query:
            # Search existing destinations
            filtered_dest = destinations.filter(
                Q(name__icontains=query) | 
                Q(country__icontains=query)
            )
            
            # If not found, ask Gemini AI to generate it
            if not filtered_dest.exists():
                ai_data = ai_service.generate_destination_data(query)
                if ai_data:
                    new_dest = Destination.objects.create(
                        name=ai_data.get('name', query.title()),
                        country=ai_data.get('country', ''),
                        region=ai_data.get('region', 'All'),
                        emoji=ai_data.get('emoji', '✈️'),
                        tagline=ai_data.get('tagline', ''),
                        description=ai_data.get('description', ''),
                        image_url=ai_data.get('image_url', 'https://images.unsplash.com/photo-1476514525535-07fb3b4ae5f1?w=800&h=500&fit=crop'),
                        avg_daily_cost=ai_data.get('avg_daily_cost', 0),
                        currency=ai_data.get('currency', '₹'),
                        best_time=ai_data.get('best_time', ''),
                        highlights=ai_data.get('highlights', []),
                        tags=ai_data.get('tags', []),
                        itinerary=ai_data.get('itinerary', [])
                    )
                    # Show the newly created destination
                    destinations = [new_dest]
                else:
                    destinations = []
            else:
                destinations = list(filtered_dest)
        else:
            destinations = list(destinations)

        # To keep the template working which expects dest.image (not image_url)
        for d in destinations:
            if hasattr(d, 'image_url'):
                d.image = d.image_url

        context['destinations'] = destinations
        context['regions'] = REGIONS
        context['query'] = query
        context['active_region'] = region
        context['total_count'] = Destination.objects.count()
        return context


class DestinationDetailView(DetailView):
    """View to display detailed itinerary for a destination."""
    model = Destination
    template_name = 'trips/destination_detail.html'
    context_object_name = 'destination'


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

        net_settlement = money_to_receive - money_to_pay
        context['net_settlement'] = net_settlement
        context['abs_net_settlement'] = abs(net_settlement)
        
        # Calculate user's actual share of total expenses (respects split_among)
        personal_expenses_total = Decimal('0')
        for trip in user_trips:
            trip_member = trip.members.filter(user=user).first()
            if not trip_member:
                continue
            for exp in trip.expenses.prefetch_related('split_among').all():
                split_members = list(exp.get_split_members())
                split_count = len(split_members)
                if split_count > 0 and any(sm.id == trip_member.id for sm in split_members):
                    personal_expenses_total += Decimal(str(exp.amount)) / Decimal(str(split_count))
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
        if not self.request.user.is_authenticated:
            return False
        member = TripMember.objects.filter(trip=trip, user=self.request.user).first()
        return member and member.role in ['OWNER', 'ADMIN']

    def handle_no_permission(self):
        messages.error(self.request, "You do not have permission to manage this trip (Owner/Admin access required).")
        return redirect('dashboard')

class TripMemberMixin(UserPassesTestMixin):
    """
    Ensures that only authenticated members of the trip can perform the action.
    Passcode-only users are denied edit/create access.
    """
    def test_func(self):
        if not self.request.user.is_authenticated:
            return False
        trip_id = self.kwargs.get('trip_id') or self.kwargs.get('pk')
        trip = get_object_or_404(Trip, pk=trip_id)
        return TripMember.objects.filter(trip=trip, user=self.request.user).exists()

    def handle_no_permission(self):
        messages.error(self.request, "You must be logged in as a trip member to perform this action.")
        return redirect('trip_detail', pk=self.kwargs.get('trip_id') or self.kwargs.get('pk'))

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
        
        if self.request.user.is_authenticated:
            context['current_member'] = trip.members.filter(user=self.request.user).first()
        else:
            context['current_member'] = None

        # Get active tab from GET params, default to 'expenses'
        context['active_tab'] = self.request.GET.get('tab', 'expenses')

        # --- Wallet reconciliation ---
        # Silently fix any stale money_used caused by a failed expense deletion.
        # money_used should always equal the sum of existing ExpenseDeduction records.
        from expenses.models import ExpenseDeduction
        for wallet in trip.members.values_list('wallet', flat=True):
            pass  # just ensure we call per-wallet below
        for m_wallet in MemberWallet.objects.filter(trip_member__trip=trip).select_related('trip_member'):
            actual_used = ExpenseDeduction.objects.filter(
                wallet=m_wallet
            ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
            if m_wallet.money_used != actual_used:
                m_wallet.money_used = actual_used
                m_wallet.balance = m_wallet.money_added - actual_used
                m_wallet.save()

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
        
        context['settlements'] = trip.settlements.all().select_related('from_member', 'to_member').order_by('-created_at')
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

        # Per-person average: compute per-member share across all expenses
        # respecting split_among (only expenses where ALL members are included count for this average)
        all_trip_expenses = list(trip.expenses.all().prefetch_related('split_among'))
        member_share_totals = {m.id: Decimal('0') for m in context['members']}
        for exp in all_trip_expenses:
            split_members = list(exp.get_split_members())
            split_count = len(split_members)
            if split_count == 0:
                continue
            per_person = Decimal(str(exp.amount)) / Decimal(str(split_count))
            for sm in split_members:
                if sm.id in member_share_totals:
                    member_share_totals[sm.id] += per_person

        # avg_per_person = average of each member's total share
        if n_members > 0:
            avg_per_person = sum(member_share_totals.values()) / Decimal(str(n_members))
        else:
            avg_per_person = Decimal('0')

        highest_expense = max((exp.amount for exp in all_trip_expenses), default=Decimal('0'))

        # Daily totals for cheapest/most expensive day
        daily_totals = {}
        for exp in all_trip_expenses:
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
        # Recalculate settlements fresh to ensure accuracy after any expense deletion/edits
        from expenses.services import calculate_settlements
        calculate_settlements(trip)
        context['settlements'] = trip.settlements.all().select_related('from_member', 'to_member').order_by('-created_at')

        member_analytics = []
        for m in context['members']:
            money_added = m.wallet.money_added if hasattr(m, 'wallet') else Decimal('0')
            balance = m.wallet.balance if hasattr(m, 'wallet') else Decimal('0')
            money_used = m.wallet.money_used if hasattr(m, 'wallet') else Decimal('0')
            out_of_pocket_spent = m.out_of_pocket_spent if hasattr(m, 'out_of_pocket_spent') else Decimal('0')

            # Use the per-member share computed above (same formula as calculate_settlements)
            this_member_share = round(member_share_totals.get(m.id, Decimal('0')), 2)
            net_val = money_used + out_of_pocket_spent - this_member_share
            to_receive = round(net_val, 2) if net_val > 0 else Decimal('0')
            to_pay = round(-net_val, 2) if net_val < 0 else Decimal('0')

            member_analytics.append({
                'member': m,
                'money_added': money_added,
                'balance': balance,
                'money_used': money_used,
                'out_of_pocket_spent': out_of_pocket_spent,
                'equal_share': this_member_share,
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

class MemberUpdateView(LoginRequiredMixin, TripAdminMixin, UpdateView):
    model = TripMember
    template_name = 'trips/member_form.html'
    fields = ['name', 'phone', 'role']
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['trip'] = get_object_or_404(Trip, pk=self.kwargs['trip_id'])
        return context

    def get_success_url(self):
        messages.success(self.request, f"Updated {self.object.name}'s details successfully.")
        return reverse('trip_detail', kwargs={'pk': self.kwargs['trip_id']}) + "?tab=overview"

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
        
        try:
            response = super().delete(request, *args, **kwargs)
        except Exception as e:
            if 'ProtectedError' in type(e).__name__:
                messages.error(request, f"Cannot remove {self.object.name} because they are strictly tied to existing trip records (like expenses paid).")
                return redirect('trip_detail', pk=trip.pk)
            raise e
            
        from expenses.services import calculate_settlements
        calculate_settlements(trip)
        return response

class AdvanceAddView(LoginRequiredMixin, TripMemberMixin, CreateView):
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

from django.http import FileResponse, Http404
from django.conf import settings
import os

def serve_pwa_file(request, filename):
    """Serve PWA files (like sw.js or manifest.json) from the root URL to ensure correct scope."""
    file_path = os.path.join(settings.BASE_DIR, 'static', 'pwa', filename)
    if os.path.exists(file_path):
        content_type = 'application/javascript' if filename.endswith('.js') else 'application/json'
        return FileResponse(open(file_path, 'rb'), content_type=content_type)
    raise Http404("PWA file not found")
