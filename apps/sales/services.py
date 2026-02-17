from decimal import Decimal

from django.db import models, transaction

from apps.core.choices import MovementType, PaymentMethod
from apps.inventory.services import adjust_stock
from apps.partners.models import Customer
from apps.sales.models import SaleInvoice, SaleLine


def create_sale_invoice(
    *,
    invoice_number: str,
    invoice_date,
    customer: Customer | None,
    payment_method: str,
    discount: Decimal,
    paid_amount: Decimal,
    lines: list[dict],
    created_by,
) -> SaleInvoice:
    with transaction.atomic():
        # Calculate total before creating invoice to avoid race condition
        total = Decimal("0.00")
        for line in lines:
            line_total = (line["quantity"] * line["unit_price"]) - line.get("line_discount", Decimal("0.00"))
            total += line_total

        total_after_discount = total - discount
        balance = max(Decimal("0.00"), total_after_discount - paid_amount)

        # Create invoice with calculated totals
        invoice = SaleInvoice.objects.create(
            invoice_number=invoice_number,
            invoice_date=invoice_date,
            customer=customer,
            payment_method=payment_method,
            discount=discount,
            paid_amount=paid_amount,
            total=total,
            balance=balance,
            created_by=created_by,
        )

        # Create sale lines and adjust stock
        for line in lines:
            line_total = (line["quantity"] * line["unit_price"]) - line.get("line_discount", Decimal("0.00"))
            SaleLine.objects.create(
                invoice=invoice,
                product=line["product"],
                quantity=line["quantity"],
                unit=line["unit"],
                unit_price=line["unit_price"],
                unit_cost=line.get("unit_cost", line["product"].cost_price),
                line_discount=line.get("line_discount", Decimal("0.00")),
                line_total=line_total,
            )
            adjust_stock(
                line["product"],
                line["unit"],
                line["quantity"],
                MovementType.SALE,
                unit_price=line["unit_price"],
                reference=invoice_number,
            )

        # Update customer balance atomically within the same transaction
        if payment_method == PaymentMethod.CREDIT and customer and balance > 0:
            with transaction.atomic():
                Customer.objects.select_for_update().filter(pk=customer.pk).update(
                    balance=models.F("balance") + balance
                )

    return invoice
