from django.contrib import admin
from crm.admin import admin_site

from .models import SaleInvoice, SaleLine


class SaleLineInline(admin.TabularInline):
    model = SaleLine
    extra = 0


@admin.register(SaleInvoice, site=admin_site)
class SaleInvoiceAdmin(admin.ModelAdmin):
    list_display = ("invoice_number", "invoice_date", "customer", "total", "balance")
    search_fields = ("invoice_number", "customer__name")
    list_filter = ("invoice_date", "payment_method")
    inlines = [SaleLineInline]


@admin.register(SaleLine, site=admin_site)
class SaleLineAdmin(admin.ModelAdmin):
    list_display = ("invoice", "product", "quantity", "unit", "line_total")
    list_filter = ("unit",)
