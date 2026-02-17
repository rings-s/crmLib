from decimal import Decimal

from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Product, ProductUnit


@receiver(post_save, sender=Product)
def ensure_base_unit(sender, instance: Product, created: bool, **kwargs):
    ProductUnit.objects.get_or_create(
        product=instance,
        unit=instance.base_unit,
        defaults={"factor": Decimal("1")},
    )
