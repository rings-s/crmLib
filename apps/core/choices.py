from django.db import models


class UnitType(models.TextChoices):
    PIECE = "piece", "قطعة"
    BOX = "box", "صندوق"
    DOZEN = "dozen", "دزينة"
    CARTON = "carton", "كرتون"


class PaymentMethod(models.TextChoices):
    CASH = "cash", "نقدي"
    CHEQUE = "cheque", "شيك"
    NETWORK = "network", "شبكة"
    CREDIT = "credit", "آجل"


class MovementType(models.TextChoices):
    PURCHASE = "purchase", "شراء"
    SALE = "sale", "بيع"
    ADJUSTMENT = "adjustment", "تعديل"
    RETURN_IN = "return_in", "مرتجع وارد"
    RETURN_OUT = "return_out", "مرتجع صادر"


ROLE_OWNER = "Owner"
ROLE_CASHIER = "Cashier"
ROLE_STOCK_MANAGER = "Stock Manager"
ROLE_ACCOUNTANT = "Accountant"

ROLE_CHOICES = [ROLE_OWNER, ROLE_CASHIER, ROLE_STOCK_MANAGER, ROLE_ACCOUNTANT]
