from decimal import Decimal

from django.db.models import DecimalField, ExpressionWrapper, F, Sum
from django.db.models.functions import Coalesce

from apps.purchases.models import PurchaseInvoice, PurchaseLine
from apps.sales.models import SaleInvoice, SaleLine
from apps.partners.models import Customer, Supplier


def monthly_summary(year: int, month: int) -> dict:
    sales_qs = SaleInvoice.objects.filter(invoice_date__year=year, invoice_date__month=month)
    purchase_qs = PurchaseInvoice.objects.filter(invoice_date__year=year, invoice_date__month=month)

    sales_total = sales_qs.aggregate(total=Coalesce(Sum("total"), Decimal("0.00")))
    purchase_total = purchase_qs.aggregate(total=Coalesce(Sum("total"), Decimal("0.00")))
    discounts = sales_qs.aggregate(total=Coalesce(Sum("discount"), Decimal("0.00")))

    cost_expr = ExpressionWrapper(F("unit_cost") * F("quantity"), output_field=DecimalField())
    sales_cost = (
        SaleLine.objects.filter(invoice__in=sales_qs)
        .aggregate(total=Coalesce(Sum(cost_expr), Decimal("0.00")))
    )

    profit = sales_total["total"] - sales_cost["total"]

    top_products = (
        SaleLine.objects.filter(invoice__in=sales_qs)
        .values("product__name")
        .annotate(qty=Coalesce(Sum("quantity"), Decimal("0.00")))
        .order_by("-qty")[:10]
    )

    supplier_summary = (
        PurchaseLine.objects.filter(invoice__in=purchase_qs)
        .values("invoice__supplier__name")
        .annotate(total=Coalesce(Sum("line_total"), Decimal("0.00")))
        .order_by("-total")
    )

    outstanding_credit = (
        Supplier.objects.aggregate(total=Coalesce(Sum("balance"), Decimal("0.00")))[\"total\"]
        + Customer.objects.aggregate(total=Coalesce(Sum("balance"), Decimal("0.00")))[\"total\"]
    )

    return {
        "sales_total": sales_total["total"],
        "purchase_total": purchase_total["total"],
        "profit": profit,
        "discounts": discounts["total"],
        "outstanding_credit": outstanding_credit,
        "top_products": list(top_products),
        "supplier_summary": list(supplier_summary),
    }


def yearly_summary(year: int) -> dict:
    sales_qs = SaleInvoice.objects.filter(invoice_date__year=year)
    purchase_qs = PurchaseInvoice.objects.filter(invoice_date__year=year)

    sales_total = sales_qs.aggregate(total=Coalesce(Sum("total"), Decimal("0.00")))
    purchase_total = purchase_qs.aggregate(total=Coalesce(Sum("total"), Decimal("0.00")))

    cost_expr = ExpressionWrapper(F("unit_cost") * F("quantity"), output_field=DecimalField())
    sales_cost = (
        SaleLine.objects.filter(invoice__in=sales_qs)
        .aggregate(total=Coalesce(Sum(cost_expr), Decimal("0.00")))
    )

    monthly_sales = (
        sales_qs.values("invoice_date__month")
        .annotate(total=Coalesce(Sum("total"), Decimal("0.00")))
        .order_by("invoice_date__month")
    )

    monthly_purchases = (
        purchase_qs.values("invoice_date__month")
        .annotate(total=Coalesce(Sum("total"), Decimal("0.00")))
        .order_by("invoice_date__month")
    )

    product_performance = (
        SaleLine.objects.filter(invoice__in=sales_qs)
        .values("product__name")
        .annotate(
            qty=Coalesce(Sum("quantity"), Decimal("0.00")),
            revenue=Coalesce(Sum("line_total"), Decimal("0.00")),
        )
        .order_by("-revenue")
    )

    supplier_performance = (
        PurchaseLine.objects.filter(invoice__in=purchase_qs)
        .values("invoice__supplier__name")
        .annotate(total=Coalesce(Sum("line_total"), Decimal("0.00")))
        .order_by("-total")
    )

    return {
        "sales_total": sales_total["total"],
        "purchase_total": purchase_total["total"],
        "profit": sales_total["total"] - sales_cost["total"],
        "monthly_sales": list(monthly_sales),
        "monthly_purchases": list(monthly_purchases),
        "product_performance": list(product_performance),
        "supplier_performance": list(supplier_performance),
    }
