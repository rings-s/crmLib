from django import template

from apps.core.choices import PaymentMethod, UnitType

register = template.Library()

UNIT_LABELS: dict[str, str] = {
    UnitType.PIECE: "قطعة",
    UnitType.BOX: "علبة",
    UnitType.DOZEN: "دستة",
    UnitType.CARTON: "كرتون",
}

PAYMENT_LABELS: dict[str, str] = {
    PaymentMethod.CASH: "نقداً",
    PaymentMethod.CHEQUE: "شيك",
    PaymentMethod.NETWORK: "شبكة",
    PaymentMethod.CREDIT: "آجل",
}


@register.filter
def unit_label(value: str) -> str:
    return UNIT_LABELS.get(value, value)


@register.filter
def payment_label(value: str) -> str:
    return PAYMENT_LABELS.get(value, value)
