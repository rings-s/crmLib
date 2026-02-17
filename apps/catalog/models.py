from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models

from apps.core.choices import UnitType


class Product(models.Model):
    barcode = models.CharField(
        max_length=64,
        unique=True,
        verbose_name="الباركود",
        help_text="باركود المنتج الفريد"
    )
    name = models.CharField(
        max_length=255,
        verbose_name="الاسم",
        help_text="اسم المنتج"
    )
    cost_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="سعر التكلفة",
        help_text="تكلفة الشراء للوحدة الأساسية"
    )
    sale_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="سعر البيع",
        help_text="سعر البيع للوحدة الأساسية"
    )
    base_unit = models.CharField(
        max_length=20,
        choices=UnitType.choices,
        default=UnitType.PIECE,
        verbose_name="الوحدة الأساسية",
        help_text="أصغر وحدة لتتبع المخزون"
    )
    reorder_level = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="مستوى إعادة الطلب",
        help_text="حد المخزون المنخفض بالوحدات الأساسية",
    )
    discount_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="نسبة الخصم",
        help_text="نسبة الخصم على سعر البيع (0-100)",
    )
    tax_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("15.00"),
        verbose_name="نسبة الضريبة (VAT)",
        help_text="نسبة ضريبة القيمة المضافة (0-100)",
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name="نشط",
        help_text="هل هذا المنتج نشط؟"
    )

    class Meta:
        verbose_name = "المنتج"
        verbose_name_plural = "المنتجات"
        indexes = [
            models.Index(fields=['is_active', 'name'], name='cat_prod_act_name_idx'),
            models.Index(fields=['is_active', 'barcode'], name='cat_prod_act_barcode_idx'),
            models.Index(fields=['name'], name='catalog_product_name_idx'),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.barcode})"

    def calculate_profit(self, quantity: Decimal = Decimal("1"), additional_expenses: Decimal = Decimal("0.00")) -> dict:
        """
        حساب الربح بناءً على المدخلات
        Calculate profit based on inputs

        Returns dict with:
        - final_selling_price: السعر النهائي بعد الخصم
        - discount_amount: مبلغ الخصم
        - tax_amount: مبلغ الضريبة
        - total_revenue: إجمالي الإيرادات
        - total_cost: إجمالي التكلفة
        - net_profit: صافي الربح
        - profit_per_unit: الربح لكل وحدة
        - profit_margin: هامش الربح %
        """
        # حساب مبلغ الخصم - Calculate discount amount
        discount_amount = (self.sale_price * self.discount_percentage / Decimal("100"))

        # السعر النهائي بعد الخصم - Final price after discount
        final_selling_price = self.sale_price - discount_amount

        # حساب الضريبة - Calculate tax
        tax_amount = final_selling_price * self.tax_percentage / Decimal("100")

        # إجمالي الإيرادات - Total revenue
        total_revenue = (final_selling_price + tax_amount) * quantity

        # إجمالي التكلفة - Total cost
        total_cost = (self.cost_price * quantity) + additional_expenses

        # صافي الربح - Net profit
        net_profit = total_revenue - total_cost

        # الربح لكل وحدة - Profit per unit
        profit_per_unit = net_profit / quantity if quantity > 0 else Decimal("0.00")

        # هامش الربح % - Profit margin %
        profit_margin = (net_profit / total_revenue * Decimal("100")) if total_revenue > 0 else Decimal("0.00")

        return {
            "final_selling_price": final_selling_price,
            "discount_amount": discount_amount,
            "tax_amount": tax_amount,
            "total_revenue": total_revenue,
            "total_cost": total_cost,
            "net_profit": net_profit,
            "profit_per_unit": profit_per_unit,
            "profit_margin": profit_margin,
        }


class ProductUnit(models.Model):
    product = models.ForeignKey(
        Product,
        related_name="units",
        on_delete=models.CASCADE,
        verbose_name="المنتج"
    )
    unit = models.CharField(
        max_length=20,
        choices=UnitType.choices,
        verbose_name="الوحدة",
        help_text="نوع الوحدة للتحويل"
    )
    factor = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        verbose_name="معامل التحويل",
        help_text="عدد الوحدات الأساسية في وحدة واحدة",
    )

    class Meta:
        unique_together = ("product", "unit")
        verbose_name = "وحدة المنتج"
        verbose_name_plural = "وحدات المنتج"

    def clean(self) -> None:
        if self.factor <= 0:
            raise ValidationError({"factor": "يجب أن يكون المعامل أكبر من الصفر."})
        if self.unit == self.product.base_unit and self.factor != Decimal("1"):
            raise ValidationError({"factor": "يجب أن يكون معامل الوحدة الأساسية 1."})

    def __str__(self) -> str:
        return f"{self.product.name} - {self.get_unit_display()}"
