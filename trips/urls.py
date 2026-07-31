from django.urls import path
from . import views

urlpatterns = [
    path('', views.TripListView.as_view(), name='trip_list'),
    path('explore/', views.DestinationsView.as_view(), name='destinations'),
    path('explore/<int:pk>/', views.DestinationDetailView.as_view(), name='destination_detail'),
    path('create/', views.TripCreateView.as_view(), name='trip_create'),
    path('<int:pk>/', views.TripDetailView.as_view(), name='trip_detail'),
    path('<int:pk>/edit/', views.TripUpdateView.as_view(), name='trip_edit'),
    path('<int:pk>/delete/', views.TripDeleteView.as_view(), name='trip_delete'),
    path('<int:trip_id>/members/add/', views.MemberAddView.as_view(), name='member_add'),
    path('<int:trip_id>/members/<int:pk>/edit/', views.MemberUpdateView.as_view(), name='member_edit'),
    path('<int:trip_id>/members/<int:pk>/remove/', views.MemberRemoveView.as_view(), name='member_remove'),
    path('<int:trip_id>/advance/add/', views.AdvanceAddView.as_view(), name='advance_add'),
    path('<int:trip_id>/wallet/history/', views.WalletHistoryView.as_view(), name='wallet_history'),
    path('<int:trip_id>/unlock/', views.TripUnlockView.as_view(), name='trip_unlock'),
]
