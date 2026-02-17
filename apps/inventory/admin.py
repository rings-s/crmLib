from django.contrib import admin
from django.utils.html import format_html

from crm.admin import admin_site

from .models import StockItem, StockMove


@admin.register(StockItem, site=admin_site)
class StockItemAdmin(admin.ModelAdmin):
    list_display = ("product", "quantity_base")
    search_fields = ("product__name", "product__barcode")

    def changeform_view(self, request, object_id=None, form_url='', extra_context=None):
        """
        Add recent movements to the change form context
        """
        extra_context = extra_context or {}
        if object_id:
            stock_item = self.get_object(request, object_id)
            if stock_item and stock_item.product:
                # Get last 10 movements for this product
                extra_context['recent_movements'] = stock_item.product.moves.all()[:10]
        return super().changeform_view(request, object_id, form_url, extra_context)


@admin.register(StockMove, site=admin_site)
class StockMoveAdmin(admin.ModelAdmin):
    list_display = (
        "product_name",
        "movement_type_badge",
        "quantity_display",
        "unit_price",
        "reference_display",
        "created_at_formatted",
    )
    list_filter = (
        "movement_type",
        "unit",
        ("created_at", admin.DateFieldListFilter),
    )
    search_fields = ("product__name", "product__barcode", "reference")
    date_hierarchy = "created_at"
    ordering = ("-created_at",)

    # Make all fields read-only (stock moves are immutable audit records)
    readonly_fields = (
        "product",
        "movement_type",
        "quantity_base",
        "unit",
        "unit_quantity",
        "unit_price",
        "reference",
        "created_at",
    )

    def has_add_permission(self, request):
        """Disable manual creation of stock moves"""
        return False

    def has_delete_permission(self, request, obj=None):
        """Disable deletion of stock moves"""
        return False

    def product_name(self, obj):
        """Display product name with barcode"""
        return format_html(
            '<div style="line-height: 1.6;">'
            '<div style="font-weight: 600; color: #0f172a;" class="dark:text-slate-100">{}</div>'
            '<div style="font-family: monospace; font-size: 0.875rem; color: #64748b;" class="dark:text-slate-400">{}</div>'
            '</div>',
            obj.product.name,
            obj.product.barcode
        )
    product_name.short_description = "المنتج"
    product_name.admin_order_field = "product__name"

    def movement_type_badge(self, obj):
        """Display movement type with color badge"""
        badge_styles = {
            "purchase": {
                "bg": "#d1fae5",
                "color": "#065f46",
                "dark_bg": "rgba(16, 185, 129, 0.2)",
                "dark_color": "#34d399",
                "icon": "↑"
            },
            "sale": {
                "bg": "#dbeafe",
                "color": "#1e40af",
                "dark_bg": "rgba(59, 130, 246, 0.2)",
                "dark_color": "#60a5fa",
                "icon": "↓"
            },
            "adjustment": {
                "bg": "#fef3c7",
                "color": "#92400e",
                "dark_bg": "rgba(245, 158, 11, 0.2)",
                "dark_color": "#fbbf24",
                "icon": "⚙"
            },
            "return_in": {
                "bg": "#e0e7ff",
                "color": "#4338ca",
                "dark_bg": "rgba(139, 92, 246, 0.2)",
                "dark_color": "#a78bfa",
                "icon": "⮌"
            },
            "return_out": {
                "bg": "#fee2e2",
                "color": "#991b1b",
                "dark_bg": "rgba(239, 68, 68, 0.2)",
                "dark_color": "#f87171",
                "icon": "⮎"
            },
        }

        style = badge_styles.get(obj.movement_type, {
            "bg": "#e2e8f0",
            "color": "#475569",
            "dark_bg": "rgba(148, 163, 184, 0.2)",
            "dark_color": "#94a3b8",
            "icon": "•"
        })

        return format_html(
            '<span class="movement-type-badge" style="'
            'display: inline-flex; align-items: center; gap: 0.375rem; '
            'padding: 0.375rem 0.75rem; border-radius: 6px; '
            'font-size: 0.75rem; font-weight: 600; text-transform: uppercase; '
            'letter-spacing: 0.05em; background: {}; color: {};">'
            '<span style="font-size: 1rem;">{}</span> {}'
            '</span>'
            '<style>'
            '.dark .movement-type-badge {{ background: {} !important; color: {} !important; }}'
            '</style>',
            style["bg"],
            style["color"],
            style["icon"],
            obj.get_movement_type_display(),
            style["dark_bg"],
            style["dark_color"]
        )
    movement_type_badge.short_description = "نوع الحركة"
    movement_type_badge.admin_order_field = "movement_type"

    def quantity_display(self, obj):
        """Display quantity with unit and visual indicator"""
        if obj.quantity_base > 0:
            sign = "+"
            color = "#059669"
            dark_color = "#34d399"
            bg = "#d1fae5"
            dark_bg = "rgba(16, 185, 129, 0.1)"
            icon = "⬆"
        else:
            sign = ""
            color = "#dc2626"
            dark_color = "#f87171"
            bg = "#fee2e2"
            dark_bg = "rgba(239, 68, 68, 0.1)"
            icon = "⬇"

        return format_html(
            '<div style="display: inline-flex; align-items: center; gap: 0.5rem;">'
            '<span class="quantity-badge" style="'
            'display: inline-flex; align-items: center; gap: 0.25rem; '
            'padding: 0.25rem 0.625rem; border-radius: 6px; '
            'background: {}; color: {}; font-weight: 700; font-family: monospace; font-size: 0.875rem;">'
            '<span style="font-size: 1rem;">{}</span> '
            '<span>{}{}</span>'
            '</span>'
            '<span style="font-size: 0.75rem; color: #64748b; text-transform: uppercase;" class="dark:text-slate-400">{}</span>'
            '</div>'
            '<style>'
            '.dark .quantity-badge {{ background: {} !important; color: {} !important; }}'
            '</style>',
            bg,
            color,
            icon,
            sign,
            obj.unit_quantity,
            obj.get_unit_display(),
            dark_bg,
            dark_color
        )
    quantity_display.short_description = "الكمية"
    quantity_display.admin_order_field = "quantity_base"

    def unit_price(self, obj):
        """Display unit price with currency formatting"""
        if obj.unit_price:
            return format_html(
                '<div style="font-family: monospace; font-weight: 600; color: #0f172a;" class="dark:text-slate-100">'
                '{}'
                '<span style="font-size: 0.75rem; color: #64748b; margin-right: 0.25rem;" class="dark:text-slate-400"> ر.س</span>'
                '</div>',
                f"{obj.unit_price:,.2f}"
            )
        return format_html(
            '<span style="color: #94a3b8; font-style: italic; font-size: 0.875rem;">—</span>'
        )
    unit_price.short_description = "سعر الوحدة"
    unit_price.admin_order_field = "unit_price"

    def reference_display(self, obj):
        """Display reference with proper styling"""
        if obj.reference:
            return format_html(
                '<div style="max-width: 200px;">'
                '<div style="font-size: 0.875rem; color: #475569; padding: 0.25rem 0.5rem; '
                'background: #f8fafc; border-radius: 4px; border-left: 3px solid #3b82f6;" '
                'class="dark:bg-slate-800 dark:text-slate-300">'
                '{}'
                '</div>'
                '</div>',
                obj.reference
            )
        return format_html(
            '<span style="color: #94a3b8; font-style: italic; font-size: 0.875rem;">{}</span>',
            "بدون مرجع"
        )
    reference_display.short_description = "المرجع"
    reference_display.admin_order_field = "reference"

    def created_at_formatted(self, obj):
        """Format created_at datetime with icon"""
        from django.utils import timezone
        now = timezone.now()
        time_diff = now - obj.created_at

        # Determine if recent (within 24 hours)
        is_recent = time_diff.days == 0

        date_str = obj.created_at.strftime("%Y-%m-%d")
        time_str = obj.created_at.strftime("%H:%M:%S")

        if is_recent:
            return format_html(
                '<div style="line-height: 1.6;">'
                '<div style="display: flex; align-items: center; gap: 0.375rem;">'
                '<span style="display: inline-block; width: 8px; height: 8px; '
                'background: #10b981; border-radius: 50%; animation: pulse 2s infinite;"></span>'
                '<span style="font-weight: 600; color: #0f172a;" class="dark:text-slate-100">{}</span>'
                '</div>'
                '<div style="font-size: 0.75rem; color: #64748b; margin-left: 1rem;" class="dark:text-slate-400">{}</div>'
                '</div>'
                '<style>'
                '@keyframes pulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.5; }} }}'
                '</style>',
                date_str,
                time_str
            )
        else:
            return format_html(
                '<div style="line-height: 1.6;">'
                '<div style="font-weight: 600; color: #0f172a;" class="dark:text-slate-100">{}</div>'
                '<div style="font-size: 0.75rem; color: #64748b;" class="dark:text-slate-400">{}</div>'
                '</div>',
                date_str,
                time_str
            )
    created_at_formatted.short_description = "تاريخ الإنشاء"
    created_at_formatted.admin_order_field = "created_at"

    def changelist_view(self, request, extra_context=None):
        """Add statistics to the changelist context"""
        extra_context = extra_context or {}

        # Get movement type counts
        from apps.core.choices import MovementType
        extra_context['purchase_count'] = StockMove.objects.filter(movement_type=MovementType.PURCHASE).count()
        extra_context['sale_count'] = StockMove.objects.filter(movement_type=MovementType.SALE).count()
        extra_context['adjustment_count'] = StockMove.objects.filter(movement_type=MovementType.ADJUSTMENT).count()
        extra_context['return_count'] = StockMove.objects.filter(
            movement_type__in=[MovementType.RETURN_IN, MovementType.RETURN_OUT]
        ).count()

        return super().changelist_view(request, extra_context)
