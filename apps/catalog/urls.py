from django.urls import path

from . import views

app_name = 'catalog'

urlpatterns = [
    path('products/', views.product_list, name='product-list'),
    path('products/export/', views.product_list_export, name='product-list-export'),
    path('products/<int:pk>/', views.product_detail, name='product-detail'),
]
