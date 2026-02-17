from decimal import Decimal

from django.db import models


class Supplier(models.Model):
    name = models.CharField(
        max_length=255,
        verbose_name="الاسم",
        help_text="اسم المورد"
    )
    phone = models.CharField(
        max_length=50,
        blank=True,
        verbose_name="الهاتف",
        help_text="رقم هاتف الاتصال"
    )
    balance = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="الرصيد",
        help_text="الرصيد المستحق"
    )

    class Meta:
        verbose_name = "المورد"
        verbose_name_plural = "الموردون"

    def __str__(self) -> str:
        return self.name


class Customer(models.Model):
    name = models.CharField(
        max_length=255,
        verbose_name="الاسم",
        help_text="اسم العميل"
    )
    phone = models.CharField(
        max_length=50,
        blank=True,
        verbose_name="الهاتف",
        help_text="رقم هاتف الاتصال"
    )
    balance = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="الرصيد",
        help_text="الرصيد المستحق"
    )

    class Meta:
        verbose_name = "العميل"
        verbose_name_plural = "العملاء"

    def __str__(self) -> str:
        return self.name
