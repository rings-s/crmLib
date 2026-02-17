import re
from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError

from apps.core.choices import UnitType, PaymentMethod
from apps.catalog.models import Product


class POSAddItemForm(forms.Form):
    """Form for adding items to POS cart"""
    barcode = forms.CharField(
        max_length=64,
        required=True,
        error_messages={
            'required': 'الباركود مطلوب',
            'max_length': 'الباركود طويل جداً (الحد الأقصى 64 حرف)',
        }
    )
    quantity = forms.DecimalField(
        max_digits=12,
        decimal_places=4,
        min_value=Decimal('0.0001'),
        required=True,
        error_messages={
            'required': 'الكمية مطلوبة',
            'invalid': 'كمية غير صالحة',
            'min_value': 'الكمية يجب أن تكون أكبر من الصفر',
        }
    )
    unit = forms.ChoiceField(
        choices=UnitType.choices,
        required=True,
        error_messages={
            'required': 'الوحدة مطلوبة',
            'invalid_choice': 'وحدة غير صالحة',
        }
    )

    def clean_barcode(self):
        """Validate and sanitize barcode input"""
        barcode = self.cleaned_data.get('barcode', '').strip()

        # Check if empty
        if not barcode:
            raise ValidationError('الباركود مطلوب')

        # Sanitize: only allow alphanumeric, hyphens, and underscores
        if not re.match(r'^[A-Za-z0-9\-_]+$', barcode):
            raise ValidationError('الباركود يحتوي على أحرف غير مسموح بها. استخدم أحرف وأرقام فقط')

        # Check if product exists
        if not Product.objects.filter(barcode=barcode, is_active=True).exists():
            raise ValidationError(f'المنتج بالباركود "{barcode}" غير موجود أو غير نشط')

        return barcode

    def clean_quantity(self):
        """Ensure quantity is positive and reasonable"""
        quantity = self.cleaned_data.get('quantity')
        if quantity is not None and quantity <= 0:
            raise ValidationError('الكمية يجب أن تكون أكبر من الصفر')

        # Prevent unreasonably large quantities (e.g., >10000)
        if quantity is not None and quantity > Decimal('10000'):
            raise ValidationError('الكمية كبيرة جداً. الحد الأقصى هو 10,000')

        return quantity


class POSCheckoutForm(forms.Form):
    """Form for POS checkout"""
    discount = forms.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal('0.00'),
        initial=Decimal('0.00'),
        required=False,
        error_messages={
            'invalid': 'خصم غير صالح',
            'min_value': 'الخصم لا يمكن أن يكون سالباً',
        }
    )
    paid_amount = forms.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal('0.00'),
        required=True,
        error_messages={
            'required': 'المبلغ المدفوع مطلوب',
            'invalid': 'مبلغ غير صالح',
            'min_value': 'المبلغ المدفوع لا يمكن أن يكون سالباً',
        }
    )
    payment_method = forms.ChoiceField(
        choices=PaymentMethod.choices,
        initial=PaymentMethod.CASH,
        required=True,
        error_messages={
            'required': 'طريقة الدفع مطلوبة',
            'invalid_choice': 'طريقة دفع غير صالحة',
        }
    )

    def __init__(self, *args, cart_total=None, **kwargs):
        """Initialize with cart total for validation"""
        super().__init__(*args, **kwargs)
        self.cart_total = cart_total

    def clean_discount(self):
        """Validate discount doesn't exceed cart total"""
        discount = self.cleaned_data.get('discount') or Decimal('0.00')

        if self.cart_total is not None and discount > self.cart_total:
            raise ValidationError('الخصم لا يمكن أن يكون أكبر من الإجمالي')

        # Prevent unreasonably large discounts
        if discount > Decimal('1000000.00'):
            raise ValidationError('الخصم كبير جداً. تحقق من القيمة المدخلة')

        return discount

    def clean_paid_amount(self):
        """Validate paid amount is reasonable"""
        paid_amount = self.cleaned_data.get('paid_amount')

        if paid_amount is not None and paid_amount > Decimal('10000000.00'):
            raise ValidationError('المبلغ المدفوع كبير جداً. تحقق من القيمة المدخلة')

        return paid_amount

    def clean(self):
        """Cross-field validation for payment amount"""
        cleaned_data = super().clean()
        paid_amount = cleaned_data.get('paid_amount')
        discount = cleaned_data.get('discount') or Decimal('0.00')
        payment_method = cleaned_data.get('payment_method')

        if self.cart_total is not None and paid_amount is not None:
            final_total = self.cart_total - discount

            # For cash and network payments, validate sufficient payment
            if payment_method in [PaymentMethod.CASH, PaymentMethod.NETWORK]:
                if paid_amount < final_total:
                    raise ValidationError('المبلغ المدفوع أقل من المطلوب')

        return cleaned_data
