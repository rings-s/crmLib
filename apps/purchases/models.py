from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.catalog.models import Product
from apps.core.choices import PaymentMethod, UnitType
from apps.partners.models import Supplier


class PurchaseInvoice(models.Model):
    invoice_number = models.CharField(
        max_length=50,
        unique=True,
        verbose_name="رقم الفاتورة",
        help_text="معرف الفاتورة الفريد"
    )
    invoice_date = models.DateTimeField(
        verbose_name="تاريخ الفاتورة",
        help_text="تاريخ ووقت الفاتورة"
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        verbose_name="المورد",
        help_text="مورد هذه المشتريات"
    )
    payment_method = models.CharField(
        max_length=20,
        choices=PaymentMethod.choices,
        verbose_name="طريقة الدفع",
        help_text="كيف دفعنا للمورد"
    )
    total = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="الإجمالي",
        help_text="إجمالي مبلغ الفاتورة"
    )
    discount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="الخصم",
        help_text="إجمالي الخصم المستلم"
    )
    paid_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="المبلغ المدفوع",
        help_text="المبلغ الذي دفعناه"
    )
    balance = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="الرصيد",
        help_text="الرصيد المتبقي"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="purchase_invoices",
        verbose_name="أنشأها",
        help_text="المستخدم الذي أنشأ هذه الفاتورة"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="تاريخ الإنشاء"
    )

    class Meta:
        ordering = ("-invoice_date", "-id")
        verbose_name = "فاتورة الشراء"
        verbose_name_plural = "فواتير الشراء"
        indexes = [
            models.Index(fields=['-invoice_date'], name='purch_inv_date_desc_idx'),
            models.Index(fields=['supplier', '-invoice_date'], name='purch_inv_supp_date_idx'),
            models.Index(fields=['payment_method'], name='purchases_invoice_payment_idx'),
        ]

    def __str__(self) -> str:
        return self.invoice_number


class PurchaseLine(models.Model):
    invoice = models.ForeignKey(
        PurchaseInvoice,
        related_name="lines",
        on_delete=models.CASCADE,
        verbose_name="الفاتورة"
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        verbose_name="المنتج"
    )
    quantity = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        verbose_name="الكمية",
        help_text="الكمية المشتراة"
    )
    unit = models.CharField(
        max_length=20,
        choices=UnitType.choices,
        verbose_name="الوحدة",
        help_text="وحدة القياس"
    )
    unit_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="تكلفة الوحدة",
        help_text="التكلفة لكل وحدة"
    )
    line_total = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="إجمالي السطر",
        help_text="الإجمالي لهذا السطر"
    )

    class Meta:
        verbose_name = "سطر الشراء"
        verbose_name_plural = "أسطر الشراء"

    def __str__(self) -> str:
        return f"{self.invoice.invoice_number} - {self.product.name}"
