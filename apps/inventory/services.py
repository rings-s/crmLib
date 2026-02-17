from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.catalog.models import ProductUnit
from apps.core.choices import MovementType
from apps.inventory.models import StockItem, StockMove


class InsufficientStock(Exception):
    """Raised when attempting to reduce stock below zero"""
    pass


class InvalidUnit(Exception):
    """Raised when a unit is not defined for a product"""
    pass


def to_base_units(product, unit: str, quantity: Decimal) -> Decimal:
    """
    Convert quantity from specified unit to base units.

    Args:
        product: Product instance
        unit: Unit type (piece, box, dozen, carton)
        quantity: Quantity in the specified unit

    Returns:
        Decimal: Quantity converted to base units

    Raises:
        InvalidUnit: If the unit is not defined for this product
    """
    try:
        unit_obj = ProductUnit.objects.get(product=product, unit=unit)
    except ProductUnit.DoesNotExist:
        raise InvalidUnit(f"الوحدة '{unit}' غير معرفة للمنتج {product.name}")

    if unit_obj.factor <= 0:
        raise InvalidUnit(f"معامل التحويل للوحدة '{unit}' غير صالح")

    return quantity * unit_obj.factor


def adjust_stock(product, unit: str, quantity: Decimal, movement_type: str, unit_price=None, reference="") -> StockMove:
    """
    Adjust stock levels and create audit trail.

    Args:
        product: Product instance to adjust
        unit: Unit type for the quantity
        quantity: Quantity to adjust (in specified unit)
        movement_type: Type of movement (purchase, sale, adjustment, etc.)
        unit_price: Optional price per unit
        reference: Optional reference string for audit trail

    Returns:
        StockMove: The created stock movement record

    Raises:
        InsufficientStock: If attempting to reduce stock below zero
        InvalidUnit: If the unit is not defined for this product
        ValidationError: If quantity or other parameters are invalid
    """
    # Validate inputs
    if quantity == 0:
        raise ValidationError("الكمية يجب أن تكون أكبر من الصفر")

    if not product.is_active:
        raise ValidationError(f"المنتج '{product.name}' غير نشط")

    # Convert to base units (may raise InvalidUnit)
    quantity_base = to_base_units(product, unit, quantity)

    with transaction.atomic():
        # Lock stock item for update to prevent race conditions
        stock_item, _ = StockItem.objects.select_for_update().get_or_create(product=product)
        new_qty = stock_item.quantity_base

        # Calculate new quantity based on movement type
        if movement_type in {MovementType.PURCHASE, MovementType.RETURN_IN}:
            new_qty = new_qty + quantity_base
        elif movement_type in {MovementType.SALE, MovementType.RETURN_OUT}:
            if new_qty < quantity_base:
                raise InsufficientStock(
                    f"الصنف '{product.name}' غير متوفر بالكمية المطلوبة. "
                    f"المتوفر: {new_qty:.4f} {product.base_unit}, "
                    f"المطلوب: {quantity_base:.4f} {product.base_unit}"
                )
            new_qty = new_qty - quantity_base
        else:
            # ADJUSTMENT or other types can go positive or negative
            new_qty = new_qty + quantity_base

        # Ensure new quantity is not negative (database constraint)
        if new_qty < 0:
            raise InsufficientStock(
                f"لا يمكن تقليل المخزون إلى قيمة سالبة. "
                f"الكمية الحالية: {stock_item.quantity_base:.4f}, "
                f"التعديل المطلوب: {quantity_base:.4f}"
            )

        # Update stock item
        StockItem.objects.filter(pk=stock_item.pk).update(quantity_base=new_qty)

        # Create immutable audit record
        stock_move = StockMove.objects.create(
            product=product,
            movement_type=movement_type,
            quantity_base=quantity_base,
            unit=unit,
            unit_quantity=quantity,
            unit_price=unit_price,
            reference=reference,
        )

    return stock_move
