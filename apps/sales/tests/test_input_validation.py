import pytest
from decimal import Decimal
from django.urls import reverse
from django.contrib.messages import get_messages
from apps.core.choices import UnitType, PaymentMethod


@pytest.mark.django_db
class TestPOSAddItemValidation:

    def test_empty_barcode_rejected(self, client, owner_user):
        """Empty barcode should be rejected"""
        client.force_login(owner_user)
        response = client.post(reverse('pos-add'), {
            'barcode': '',
            'quantity': '1',
            'unit': 'piece'
        })
        assert response.status_code == 200
        messages = list(get_messages(response.wsgi_request))
        assert len(messages) == 1
        assert 'Barcode is required' in str(messages[0]) or 'الباركود مطلوب' in str(messages[0])

    def test_invalid_barcode_returns_404(self, client, owner_user):
        """Non-existent barcode should return 404"""
        client.force_login(owner_user)
        response = client.post(reverse('pos-add'), {
            'barcode': 'NONEXISTENT123',
            'quantity': '1',
            'unit': 'piece'
        })
        assert response.status_code == 404

    def test_zero_quantity_rejected(self, client, owner_user, sample_product):
        """Zero quantity should be rejected"""
        client.force_login(owner_user)
        response = client.post(reverse('pos-add'), {
            'barcode': sample_product.barcode,
            'quantity': '0',
            'unit': 'piece'
        })
        assert response.status_code == 200
        messages = list(get_messages(response.wsgi_request))
        assert len(messages) == 1
        assert 'Quantity must be greater than zero' in str(messages[0]) or 'الكمية يجب' in str(messages[0])

    def test_negative_quantity_rejected(self, client, owner_user, sample_product):
        """Negative quantity should be rejected"""
        client.force_login(owner_user)
        response = client.post(reverse('pos-add'), {
            'barcode': sample_product.barcode,
            'quantity': '-5',
            'unit': 'piece'
        })
        assert response.status_code == 200
        messages = list(get_messages(response.wsgi_request))
        assert len(messages) == 1
        assert 'Quantity must be greater than zero' in str(messages[0]) or 'الكمية يجب' in str(messages[0])

    def test_invalid_quantity_format_rejected(self, client, owner_user, sample_product):
        """Non-numeric quantity should be rejected"""
        client.force_login(owner_user)
        response = client.post(reverse('pos-add'), {
            'barcode': sample_product.barcode,
            'quantity': 'abc',
            'unit': 'piece'
        })
        assert response.status_code == 200
        messages = list(get_messages(response.wsgi_request))
        assert len(messages) == 1
        assert 'Invalid quantity' in str(messages[0]) or 'كمية غير صالحة' in str(messages[0])

    def test_invalid_unit_rejected(self, client, owner_user, sample_product):
        """Invalid unit type should be rejected"""
        client.force_login(owner_user)
        response = client.post(reverse('pos-add'), {
            'barcode': sample_product.barcode,
            'quantity': '1',
            'unit': 'invalid_unit'
        })
        assert response.status_code == 200
        messages = list(get_messages(response.wsgi_request))
        assert len(messages) == 1
        assert 'Invalid unit' in str(messages[0]) or 'وحدة غير صالحة' in str(messages[0])

    def test_valid_item_added_successfully(self, client, owner_user, sample_product):
        """Valid item should be added to cart"""
        client.force_login(owner_user)
        response = client.post(reverse('pos-add'), {
            'barcode': sample_product.barcode,
            'quantity': '2',
            'unit': 'piece'
        })
        assert response.status_code == 200
        # Check cart session
        session = client.session
        cart = session.get('pos_cart', [])
        assert len(cart) == 1
        assert cart[0]['barcode'] == sample_product.barcode
        assert cart[0]['quantity'] == '2'


@pytest.mark.django_db
class TestPOSCheckoutValidation:

    def test_empty_cart_rejected(self, client, owner_user):
        """Cannot checkout with empty cart"""
        client.force_login(owner_user)
        response = client.post(reverse('pos-checkout'), {
            'discount': '0',
            'paid_amount': '100',
            'payment_method': 'cash'
        })
        assert response.status_code == 302  # Redirect
        # Check for error message in follow-up request
        response = client.get(reverse('pos'))
        assert 'Cart is empty' in response.content.decode() or 'السلة فارغة' in response.content.decode()

    def test_negative_discount_rejected(self, client, owner_user, stocked_product):
        """Negative discount should be rejected"""
        client.force_login(owner_user)

        # Add item to cart
        session = client.session
        session['pos_cart'] = [{
            'product_id': stocked_product.id,
            'barcode': stocked_product.barcode,
            'name': stocked_product.name,
            'quantity': '1',
            'unit': 'piece',
            'unit_price': '15.00',
            'line_total': '15.00'
        }]
        session.save()

        response = client.post(reverse('pos-checkout'), {
            'discount': '-10',
            'paid_amount': '20',
            'payment_method': 'cash'
        })
        assert response.status_code == 302
        response = client.get(reverse('pos'))
        assert 'Discount cannot be negative' in response.content.decode() or 'الخصم لا يمكن' in response.content.decode()

    def test_discount_greater_than_total_rejected(self, client, owner_user, stocked_product):
        """Discount greater than cart total should be rejected"""
        client.force_login(owner_user)

        # Add item to cart
        session = client.session
        session['pos_cart'] = [{
            'product_id': stocked_product.id,
            'barcode': stocked_product.barcode,
            'name': stocked_product.name,
            'quantity': '1',
            'unit': 'piece',
            'unit_price': '15.00',
            'line_total': '15.00'
        }]
        session.save()

        response = client.post(reverse('pos-checkout'), {
            'discount': '20',  # Greater than 15
            'paid_amount': '0',
            'payment_method': 'cash'
        })
        assert response.status_code == 302
        response = client.get(reverse('pos'))
        assert 'Discount cannot be greater than total' in response.content.decode() or 'الخصم لا يمكن أن يكون أكبر' in response.content.decode()

    def test_invalid_discount_format_rejected(self, client, owner_user, stocked_product):
        """Non-numeric discount should be rejected"""
        client.force_login(owner_user)

        # Add item to cart
        session = client.session
        session['pos_cart'] = [{
            'product_id': stocked_product.id,
            'barcode': stocked_product.barcode,
            'name': stocked_product.name,
            'quantity': '1',
            'unit': 'piece',
            'unit_price': '15.00',
            'line_total': '15.00'
        }]
        session.save()

        response = client.post(reverse('pos-checkout'), {
            'discount': 'abc',
            'paid_amount': '15',
            'payment_method': 'cash'
        })
        assert response.status_code == 302
        response = client.get(reverse('pos'))
        assert 'Invalid discount' in response.content.decode() or 'خصم غير صالح' in response.content.decode()

    def test_negative_paid_amount_rejected(self, client, owner_user, stocked_product):
        """Negative paid amount should be rejected"""
        client.force_login(owner_user)

        # Add item to cart
        session = client.session
        session['pos_cart'] = [{
            'product_id': stocked_product.id,
            'barcode': stocked_product.barcode,
            'name': stocked_product.name,
            'quantity': '1',
            'unit': 'piece',
            'unit_price': '15.00',
            'line_total': '15.00'
        }]
        session.save()

        response = client.post(reverse('pos-checkout'), {
            'discount': '0',
            'paid_amount': '-10',
            'payment_method': 'cash'
        })
        assert response.status_code == 302
        response = client.get(reverse('pos'))
        assert 'Paid amount cannot be negative' in response.content.decode() or 'المبلغ المدفوع لا يمكن' in response.content.decode()

    def test_insufficient_payment_rejected(self, client, owner_user, stocked_product):
        """Insufficient paid amount should be rejected for cash"""
        client.force_login(owner_user)

        # Add item to cart
        session = client.session
        session['pos_cart'] = [{
            'product_id': stocked_product.id,
            'barcode': stocked_product.barcode,
            'name': stocked_product.name,
            'quantity': '1',
            'unit': 'piece',
            'unit_price': '15.00',
            'line_total': '15.00'
        }]
        session.save()

        response = client.post(reverse('pos-checkout'), {
            'discount': '0',
            'paid_amount': '10',  # Less than 15
            'payment_method': 'cash'
        })
        assert response.status_code == 302
        response = client.get(reverse('pos'))
        assert 'Paid amount is less than required' in response.content.decode() or 'المبلغ المدفوع أقل' in response.content.decode()

    def test_invalid_payment_method_rejected(self, client, owner_user, stocked_product):
        """Invalid payment method should be rejected"""
        client.force_login(owner_user)

        # Add item to cart
        session = client.session
        session['pos_cart'] = [{
            'product_id': stocked_product.id,
            'barcode': stocked_product.barcode,
            'name': stocked_product.name,
            'quantity': '1',
            'unit': 'piece',
            'unit_price': '15.00',
            'line_total': '15.00'
        }]
        session.save()

        response = client.post(reverse('pos-checkout'), {
            'discount': '0',
            'paid_amount': '15',
            'payment_method': 'invalid_method'
        })
        assert response.status_code == 302
        response = client.get(reverse('pos'))
        assert 'Invalid payment method' in response.content.decode() or 'طريقة دفع غير صالحة' in response.content.decode()
