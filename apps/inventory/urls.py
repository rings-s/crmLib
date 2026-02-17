from django.urls import path

from . import views

urlpatterns = [
    path("stock/", views.stock_list, name="stock-list"),
    path("stock/<int:pk>/", views.stock_detail, name="stock-detail"),
    path("stock/<int:pk>/adjust/", views.stock_adjust, name="stock-adjust"),
]
