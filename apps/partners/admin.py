from django.contrib import admin
from crm.admin import admin_site

from .models import Customer, Supplier


@admin.register(Supplier, site=admin_site)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "balance")
    search_fields = ("name", "phone")


@admin.register(Customer, site=admin_site)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "balance")
    search_fields = ("name", "phone")
