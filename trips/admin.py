from django.contrib import admin
from .models import Trip, TripMember, MemberWallet, WalletTransaction, Destination

admin.site.register(Trip)
admin.site.register(TripMember)
admin.site.register(MemberWallet)
admin.site.register(WalletTransaction)
admin.site.register(Destination)
