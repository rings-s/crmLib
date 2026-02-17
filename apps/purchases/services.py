from decimal import Decimal

from django.db import models, transaction

from apps.core.choices import MovementType, PaymentMethod
from apps.inventory.services import adjust_stock
from apps.partners.models import Supplier
from apps.purchases.models import PurchaseInvoice, PurchaseLine


def create_purchase_invoice(
    *,
    invoice_number: str,
    invoice_date,
    supplier: Supplier,
    payment_method: str,
    discount: Decimal,
    paid_amount: Decimal,
    lines: list[dict],
    created_by,
) -> PurchaseInvoice:
    with transaction.atomic():
        invoice = PurchaseInvoice.objects.create(
            invoice_number=invoice_number,
            invoice_date=invoice_date,
            supplier=supplier,
            payment_method=payment_method,
            discount=discount,
            paid_amount=paid_amount,
            created_by=created_by,
        )

        total = Decimal("0.00")
        for line in lines:
            line_total = line["quantity"] * line["unit_cost"]
            PurchaseLine.objects.create(
                invoice=invoice,
                product=line["product"],
                quantity=line["quantity"],
                unit=line["unit"],
                unit_cost=line["unit_cost"],
                line_total=line_total,
            )
            adjust_stock(
                line["product"],
                line["unit"],
                line["quantity"],
                MovementType.PURCHASE,
                unit_price=line["unit_cost"],
                reference=invoice_number,
            )
            total += line_total

        total_after_discount = total - discount
        balance = max(Decimal("0.00"), total_after_discount - paid_amount)

        PurchaseInvoice.objects.filter(pk=invoice.pk).update(
            total=total,
            balance=balance,
        )

        if payment_method == PaymentMethod.CREDIT and balance > 0:
            Supplier.objects.filter(pk=supplier.pk).update(balance=models.F("balance") + balance)

    return invoice
