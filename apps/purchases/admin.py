from django.contrib import admin
from crm.admin import admin_site

from .models import PurchaseInvoice, PurchaseLine


class PurchaseLineInline(admin.TabularInline):
    model = PurchaseLine
    extra = 0


@admin.register(PurchaseInvoice, site=admin_site)
class PurchaseInvoiceAdmin(admin.ModelAdmin):
    list_display = ("invoice_number", "invoice_date", "supplier", "total", "balance")
    search_fields = ("invoice_number", "supplier__name")
    list_filter = ("invoice_date", "payment_method")
    inlines = [PurchaseLineInline]


@admin.register(PurchaseLine, site=admin_site)
class PurchaseLineAdmin(admin.ModelAdmin):
    list_display = ("invoice", "product", "quantity", "unit", "line_total")
    list_filter = ("unit",)
