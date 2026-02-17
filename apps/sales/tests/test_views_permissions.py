import pytest
from django.urls import reverse
from apps.core.choices import ROLE_OWNER, ROLE_CASHIER, ROLE_STOCK_MANAGER


@pytest.mark.django_db
class TestPOSPermissions:

    def test_owner_can_access_pos(self, client, owner_user):
        """Owner can access POS"""
        client.force_login(owner_user)
        response = client.get(reverse('pos'))
        assert response.status_code == 200

    def test_cashier_can_access_pos(self, client, cashier_user):
        """Cashier can access POS"""
        client.force_login(cashier_user)
        response = client.get(reverse('pos'))
        assert response.status_code == 200

    def test_regular_user_cannot_access_pos(self, client, regular_user):
        """User without role cannot access POS"""
        client.force_login(regular_user)
        response = client.get(reverse('pos'))
        assert response.status_code == 403

    def test_anonymous_redirected_to_login(self, client):
        """Anonymous user redirected to login"""
        response = client.get(reverse('pos'))
        assert response.status_code == 302
        assert '/accounts/login/' in response.url


@pytest.mark.django_db
class TestCheckoutPermissions:

    def test_owner_can_checkout(self, client, owner_user, stocked_product):
        """Owner can complete checkout"""
        client.force_login(owner_user)

        # Add item to cart
        session = client.session
        session['pos_cart'] = [{
            'product_id': stocked_product.id,
            'barcode': stocked_product.barcode,
            'name': stocked_product.name,
            'quantity': '1',
            'unit': 'piece',  # Must match UnitType.PIECE value (lowercase)
            'unit_price': '15.00',
            'line_total': '15.00'
        }]
        session.save()

        response = client.post(reverse('pos-checkout'), {
            'discount': '0',
            'paid_amount': '15',
            'payment_method': 'CASH'
        })

        assert response.status_code == 302  # Redirect to receipt

    def test_regular_user_cannot_checkout(self, client, regular_user):
        """User without role cannot checkout"""
        client.force_login(regular_user)
        response = client.post(reverse('pos-checkout'), {})
        assert response.status_code == 403
