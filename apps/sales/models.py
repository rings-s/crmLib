from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.catalog.models import Product
from apps.core.choices import PaymentMethod, UnitType
from apps.partners.models import Customer


class SaleInvoice(models.Model):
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
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name="العميل",
        help_text="عميل هذا البيع"
    )
    payment_method = models.CharField(
        max_length=20,
        choices=PaymentMethod.choices,
        verbose_name="طريقة الدفع",
        help_text="كيف دفع العميل"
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
        help_text="إجمالي الخصم المطبق"
    )
    paid_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="المبلغ المدفوع",
        help_text="المبلغ المدفوع من العميل"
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
        related_name="sale_invoices",
        verbose_name="أنشأها",
        help_text="المستخدم الذي أنشأ هذه الفاتورة"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="تاريخ الإنشاء"
    )

    class Meta:
        ordering = ("-invoice_date", "-id")
        verbose_name = "فاتورة البيع"
        verbose_name_plural = "فواتير البيع"
        indexes = [
            models.Index(fields=['-invoice_date'], name='sale_inv_date_desc_idx'),
            models.Index(fields=['customer', '-invoice_date'], name='sale_inv_cust_date_idx'),
            models.Index(fields=['payment_method'], name='sales_invoice_payment_idx'),
            models.Index(fields=['created_by', '-invoice_date'], name='sales_invoice_creator_date_idx'),
        ]

    def __str__(self) -> str:
        return self.invoice_number


class SaleLine(models.Model):
    invoice = models.ForeignKey(
        SaleInvoice,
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
        help_text="الكمية المباعة"
    )
    unit = models.CharField(
        max_length=20,
        choices=UnitType.choices,
        verbose_name="الوحدة",
        help_text="وحدة القياس"
    )
    unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="سعر الوحدة",
        help_text="السعر لكل وحدة"
    )
    unit_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="تكلفة الوحدة",
        help_text="التكلفة لكل وحدة"
    )
    line_discount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="خصم السطر",
        help_text="الخصم لهذا السطر"
    )
    line_total = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="إجمالي السطر",
        help_text="الإجمالي لهذا السطر"
    )

    class Meta:
        verbose_name = "سطر البيع"
        verbose_name_plural = "أسطر البيع"

    def __str__(self) -> str:
        return f"{self.invoice.invoice_number} - {self.product.name}"
