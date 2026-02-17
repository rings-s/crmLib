from django.urls import path

from . import views

app_name = 'partners'

urlpatterns = [
    path('customers/', views.customer_list, name='customer-list'),
    path('customers/<int:pk>/', views.customer_detail, name='customer-detail'),
    path('suppliers/', views.supplier_list, name='supplier-list'),
    path('suppliers/<int:pk>/', views.supplier_detail, name='supplier-detail'),
]
