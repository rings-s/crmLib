from django.contrib import admin
from crm.admin import admin_site

from .models import Product, ProductUnit


class ProductUnitInline(admin.TabularInline):
    model = ProductUnit
    extra = 0


@admin.register(Product, site=admin_site)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("barcode", "name", "sale_price", "cost_price", "is_active")
    search_fields = ("barcode", "name")
    list_filter = ("is_active",)
    inlines = [ProductUnitInline]


@admin.register(ProductUnit, site=admin_site)
class ProductUnitAdmin(admin.ModelAdmin):
    list_display = ("product", "unit", "factor")
    list_filter = ("unit",)
