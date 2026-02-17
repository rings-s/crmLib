import pytest
from django.urls import reverse
from apps.core.choices import ROLE_OWNER, ROLE_STOCK_MANAGER


@pytest.mark.django_db
class TestInventoryListPermissions:

    def test_owner_can_access_stock_list(self, client, owner_user):
        """Owner can access stock list"""
        client.force_login(owner_user)
        response = client.get(reverse('stock-list'))
        assert response.status_code == 200

    def test_stock_manager_can_access_stock_list(self, client, stock_manager_user):
        """Stock Manager can access stock list"""
        client.force_login(stock_manager_user)
        response = client.get(reverse('stock-list'))
        assert response.status_code == 200

    def test_cashier_cannot_access_stock_list(self, client, cashier_user):
        """Cashier cannot access stock list"""
        client.force_login(cashier_user)
        response = client.get(reverse('stock-list'))
        assert response.status_code == 403

    def test_regular_user_cannot_access_stock_list(self, client, regular_user):
        """User without role cannot access stock list"""
        client.force_login(regular_user)
        response = client.get(reverse('stock-list'))
        assert response.status_code == 403

    def test_anonymous_redirected_to_login(self, client):
        """Anonymous user redirected to login"""
        response = client.get(reverse('stock-list'))
        assert response.status_code == 302
        assert '/accounts/login/' in response.url


@pytest.mark.django_db
class TestInventoryDetailPermissions:

    def test_owner_can_access_stock_detail(self, client, owner_user, sample_product):
        """Owner can access stock detail"""
        client.force_login(owner_user)
        response = client.get(reverse('stock-detail', kwargs={'pk': sample_product.pk}))
        assert response.status_code == 200

    def test_stock_manager_can_access_stock_detail(self, client, stock_manager_user, sample_product):
        """Stock Manager can access stock detail"""
        client.force_login(stock_manager_user)
        response = client.get(reverse('stock-detail', kwargs={'pk': sample_product.pk}))
        assert response.status_code == 200

    def test_cashier_cannot_access_stock_detail(self, client, cashier_user, sample_product):
        """Cashier cannot access stock detail"""
        client.force_login(cashier_user)
        response = client.get(reverse('stock-detail', kwargs={'pk': sample_product.pk}))
        assert response.status_code == 403

    def test_regular_user_cannot_access_stock_detail(self, client, regular_user, sample_product):
        """User without role cannot access stock detail"""
        client.force_login(regular_user)
        response = client.get(reverse('stock-detail', kwargs={'pk': sample_product.pk}))
        assert response.status_code == 403


@pytest.mark.django_db
class TestInventoryAdjustPermissions:

    def test_owner_can_access_stock_adjust(self, client, owner_user, sample_product):
        """Owner can access stock adjustment form"""
        client.force_login(owner_user)
        response = client.get(reverse('stock-adjust', kwargs={'pk': sample_product.pk}))
        assert response.status_code == 200

    def test_stock_manager_can_access_stock_adjust(self, client, stock_manager_user, sample_product):
        """Stock Manager can access stock adjustment form"""
        client.force_login(stock_manager_user)
        response = client.get(reverse('stock-adjust', kwargs={'pk': sample_product.pk}))
        assert response.status_code == 200

    def test_cashier_cannot_access_stock_adjust(self, client, cashier_user, sample_product):
        """Cashier cannot access stock adjustment"""
        client.force_login(cashier_user)
        response = client.get(reverse('stock-adjust', kwargs={'pk': sample_product.pk}))
        assert response.status_code == 403

    def test_regular_user_cannot_access_stock_adjust(self, client, regular_user, sample_product):
        """User without role cannot access stock adjustment"""
        client.force_login(regular_user)
        response = client.get(reverse('stock-adjust', kwargs={'pk': sample_product.pk}))
        assert response.status_code == 403
