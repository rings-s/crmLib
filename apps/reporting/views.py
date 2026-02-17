from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import render

from apps.catalog.models import Product


@login_required
def profit_report(request):
    """
    تقرير الأرباح للمنتجات
    Product profit report with automated daily/monthly/yearly projections
    """
    products = Product.objects.filter(is_active=True).select_related()

    # معالجة الفلاتر - Handle filters
    search_query = request.GET.get('search', '').strip()
    quantity = request.GET.get('quantity', '1')
    additional_expenses = request.GET.get('additional_expenses', '0')
    time_period = request.GET.get('period', 'daily')  # daily, monthly, yearly

    # تحويل المدخلات - Convert inputs
    try:
        quantity = Decimal(quantity) if quantity else Decimal("1")
        if quantity <= 0:
            quantity = Decimal("1")
    except:
        quantity = Decimal("1")

    try:
        additional_expenses = Decimal(additional_expenses) if additional_expenses else Decimal("0.00")
        if additional_expenses < 0:
            additional_expenses = Decimal("0.00")
    except:
        additional_expenses = Decimal("0.00")

    # البحث - Search
    if search_query:
        products = products.filter(
            Q(name__icontains=search_query) | Q(barcode__icontains=search_query)
        )

    # حساب الأرباح لكل منتج - Calculate profits for each product
    products_with_profit = []
    total_revenue = Decimal("0.00")
    total_profit = Decimal("0.00")
    total_cost = Decimal("0.00")

    for product in products:
        profit_data = product.calculate_profit(
            quantity=quantity,
            additional_expenses=additional_expenses
        )
        products_with_profit.append({
            'product': product,
            **profit_data
        })

        # إجماليات - Aggregate totals
        total_revenue += profit_data['total_revenue']
        total_profit += profit_data['net_profit']
        total_cost += profit_data['total_cost']

    # ترتيب حسب هامش الربح - Sort by profit margin
    sort_by = request.GET.get('sort', '-profit_margin')
    reverse = sort_by.startswith('-')
    sort_key = sort_by.lstrip('-')

    if sort_key in ['net_profit', 'profit_margin', 'profit_per_unit']:
        products_with_profit.sort(
            key=lambda x: x.get(sort_key, Decimal("0.00")),
            reverse=reverse
        )

    # حساب المتوسطات - Calculate averages
    product_count = len(products_with_profit)
    avg_profit_margin = (total_profit / total_revenue * Decimal("100")) if total_revenue > 0 else Decimal("0.00")

    # التوقعات الزمنية - Time-based projections
    projections = {
        'daily': {
            'revenue': total_revenue,
            'profit': total_profit,
            'cost': total_cost,
        },
        'monthly': {
            'revenue': total_revenue * Decimal("30"),
            'profit': total_profit * Decimal("30"),
            'cost': total_cost * Decimal("30"),
        },
        'yearly': {
            'revenue': total_revenue * Decimal("365"),
            'profit': total_profit * Decimal("365"),
            'cost': total_cost * Decimal("365"),
        }
    }

    # أفضل وأسوأ المنتجات - Best and worst performers
    best_product = max(products_with_profit, key=lambda x: x['net_profit']) if products_with_profit else None
    worst_product = min(products_with_profit, key=lambda x: x['net_profit']) if products_with_profit else None

    context = {
        'products_with_profit': products_with_profit,
        'search_query': search_query,
        'quantity': quantity,
        'additional_expenses': additional_expenses,
        'sort_by': sort_by,
        'time_period': time_period,

        # إجماليات - Totals
        'total_revenue': total_revenue,
        'total_profit': total_profit,
        'total_cost': total_cost,
        'product_count': product_count,
        'avg_profit_margin': avg_profit_margin,

        # التوقعات - Projections
        'projections': projections,
        'current_projection': projections.get(time_period, projections['daily']),

        # أداء - Performance
        'best_product': best_product,
        'worst_product': worst_product,
    }

    return render(request, 'reporting/profit_report.html', context)
