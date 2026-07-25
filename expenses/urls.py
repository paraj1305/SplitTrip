from django.urls import path
from . import views

urlpatterns = [
    # Expenses CRUD
    path('add/', views.ExpenseCreateView.as_view(), name='expense_add'),
    path('<int:pk>/', views.ExpenseDetailView.as_view(), name='expense_detail'),
    path('<int:pk>/edit/', views.ExpenseUpdateView.as_view(), name='expense_edit'),
    path('<int:pk>/delete/', views.ExpenseDeleteView.as_view(), name='expense_delete'),
    
    # Categories & Settlements
    path('categories/', views.CategoryListView.as_view(), name='category_list'),
    path('settlements/<int:pk>/mark-paid/', views.SettlementMarkPaidView.as_view(), name='settlement_mark_paid'),
    
    # Attachments
    path('attachments/add/', views.AttachmentAddView.as_view(), name='attachment_add'),
    path('attachments/<int:pk>/delete/', views.AttachmentDeleteView.as_view(), name='attachment_delete'),
    
    # Exporters
    path('export/pdf/', views.ExportPDFView.as_view(), name='export_pdf'),
    path('export/excel/', views.ExportExcelView.as_view(), name='export_excel'),
]
