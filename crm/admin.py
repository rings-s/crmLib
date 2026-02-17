"""
Custom Admin Site Configuration
Provides enhanced admin dashboard with statistics and analytics
"""

from django.contrib import admin
from django.contrib.admin import AdminSite
from django.db.models import Sum, Count, Q
from django.utils import timezone

from datetime import datetime, timedelta


class CustomAdminSite(AdminSite):
    """
    Custom admin site with enhanced dashboard
    """
    site_header = "الغرس الطيب"
    site_title = "لوحة التحكم"
    index_title = "الرئيسية"

    def index(self, request, extra_context=None):
        """
        Custom admin index view with statistics
        """
        # Import models here to avoid circular imports
        from apps.catalog.models import Product
        from apps.inventory.models import StockItem
        from apps.sales.models import SaleInvoice, SaleLine

        # Calculate statistics
        today = timezone.now().date()
        month_start = datetime(today.year, today.month, 1).date()

        # Today's sales
        today_sales = SaleInvoice.objects.filter(
            invoice_date__date=today
        )
        today_sales_count = today_sales.count()
        today_sales_revenue = today_sales.aggregate(
            total=Sum('total')
        )['total'] or 0

        # This month's revenue
        month_revenue = SaleInvoice.objects.filter(
            invoice_date__date__gte=month_start
        ).aggregate(
            total=Sum('total')
        )['total'] or 0

        # Low stock items (products with stock below reorder level)
        # Get products that have a stock item with low quantity
        low_stock_count = 0
        try:
            products_with_stock = Product.objects.filter(stock_item__isnull=False)
            for product in products_with_stock:
                if hasattr(product, 'stock_item') and product.stock_item.quantity_base <= product.reorder_level:
                    low_stock_count += 1
        except Exception:
            low_stock_count = 0

        # Total products
        total_products = Product.objects.count()

        # Top selling products (last 30 days)
        thirty_days_ago = today - timedelta(days=30)
        top_products = Product.objects.filter(
            saleline__invoice__invoice_date__date__gte=thirty_days_ago
        ).annotate(
            total_sold=Sum('saleline__quantity'),
            revenue=Sum('saleline__line_total')
        ).order_by('-total_sold')[:5]

        # Recent activities (last 10 invoices)
        recent_activities = []
        recent_invoices = SaleInvoice.objects.select_related('customer').order_by('-invoice_date')[:10]

        for invoice in recent_invoices:
            customer_name = invoice.customer.name if invoice.customer else "عميل نقدي"
            recent_activities.append({
                'timestamp': invoice.invoice_date,
                'description': f'بيع #{invoice.invoice_number} - {customer_name} - {invoice.total:.2f} ر.س',
            })

        # Add custom context
        dashboard_context = {
            'today_sales_count': today_sales_count,
            'today_sales_revenue': f'{today_sales_revenue:.2f}',
            'month_revenue': f'{month_revenue:.2f}',
            'low_stock_count': low_stock_count,
            'total_products': total_products,
            'top_products': top_products,
            'recent_activities': recent_activities,
        }

        # Merge with extra_context
        if extra_context:
            dashboard_context.update(extra_context)

        # Call parent index with our context
        return super().index(request, extra_context=dashboard_context)


# Create custom admin site instance
admin_site = CustomAdminSite(name='admin')
