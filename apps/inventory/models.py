from decimal import Decimal

from django.db import models
from django.db.models import Q

from apps.catalog.models import Product
from apps.core.choices import MovementType, UnitType


class StockItem(models.Model):
    product = models.OneToOneField(
        Product,
        related_name="stock",
        on_delete=models.CASCADE,
        verbose_name="المنتج"
    )
    quantity_base = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("0.0000"),
        verbose_name="الكمية",
        help_text="كمية المخزون بالوحدات الأساسية"
    )

    class Meta:
        verbose_name = "عنصر المخزون"
        verbose_name_plural = "عناصر المخزون"
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity_base__gte=0),
                name="inventory_stock_non_negative",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.product.name} - {self.quantity_base}"


class StockMove(models.Model):
    product = models.ForeignKey(
        Product,
        related_name="moves",
        on_delete=models.PROTECT,
        verbose_name="المنتج"
    )
    movement_type = models.CharField(
        max_length=20,
        choices=MovementType.choices,
        verbose_name="نوع الحركة",
        help_text="نوع حركة المخزون"
    )
    quantity_base = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        verbose_name="الكمية (الأساسية)",
        help_text="الكمية بالوحدات الأساسية"
    )
    unit = models.CharField(
        max_length=20,
        choices=UnitType.choices,
        verbose_name="الوحدة",
        help_text="الوحدة المستخدمة في المعاملة"
    )
    unit_quantity = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        verbose_name="كمية الوحدة",
        help_text="الكمية بالوحدة المحددة"
    )
    unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="سعر الوحدة",
        help_text="السعر لكل وحدة"
    )
    reference = models.CharField(
        max_length=64,
        blank=True,
        verbose_name="المرجع",
        help_text="رقم المرجع أو الملاحظة"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="تاريخ الإنشاء"
    )

    class Meta:
        verbose_name = "حركة المخزون"
        verbose_name_plural = "حركات المخزون"
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"{self.product.name} {self.movement_type} {self.quantity_base}"
