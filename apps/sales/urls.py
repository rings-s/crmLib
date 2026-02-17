from django.urls import path
from django.shortcuts import redirect

from . import views


urlpatterns = [
    path("", lambda request: redirect("pos/"), name="home"),
    path("pos/", views.pos_view, name="pos"),
    path("pos/add/", views.pos_add_item, name="pos-add"),
    path("pos/remove/<int:index>/", views.pos_remove_item, name="pos-remove"),
    path("pos/update/<int:index>/", views.pos_update_item, name="pos-update"),
    path("pos/clear/", views.pos_clear, name="pos-clear"),
    path("pos/checkout/", views.pos_checkout, name="pos-checkout"),
    path("invoices/", views.invoice_list, name="invoice-list"),
    path("invoices/<int:invoice_id>/", views.invoice_detail, name="invoice-detail"),
    path("receipts/<int:invoice_id>/", views.sale_receipt, name="sale-receipt"),
]