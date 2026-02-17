import pytest
from decimal import Decimal
from django.contrib.auth.models import User, Group
from apps.catalog.models import Product, ProductUnit
from apps.inventory.models import StockItem
from apps.core.choices import UnitType, ROLE_OWNER, ROLE_CASHIER, ROLE_STOCK_MANAGER


@pytest.fixture
def owner_group(db):
    """Create Owner group"""
    return Group.objects.create(name=ROLE_OWNER)


@pytest.fixture
def cashier_group(db):
    return Group.objects.create(name=ROLE_CASHIER)


@pytest.fixture
def owner_user(db, owner_group):
    """Create user with Owner role"""
    user = User.objects.create_user(
        username='owner',
        password='testpass123',
        email='owner@test.com'
    )
    user.groups.add(owner_group)
    return user


@pytest.fixture
def cashier_user(db, cashier_group):
    """Create user with Cashier role"""
    user = User.objects.create_user(
        username='cashier',
        password='testpass123',
        email='cashier@test.com'
    )
    user.groups.add(cashier_group)
    return user


@pytest.fixture
def stock_manager_group(db):
    return Group.objects.create(name=ROLE_STOCK_MANAGER)


@pytest.fixture
def stock_manager_user(db, stock_manager_group):
    """Create user with Stock Manager role"""
    user = User.objects.create_user(
        username='stock_manager',
        password='testpass123',
        email='stockmanager@test.com'
    )
    user.groups.add(stock_manager_group)
    return user


@pytest.fixture
def regular_user(db):
    """Create user with no role"""
    return User.objects.create_user(
        username='regular',
        password='testpass123',
        email='regular@test.com'
    )


@pytest.fixture
def sample_product(db):
    """Create a sample product with unit conversions"""
    product = Product.objects.create(
        barcode='TEST123',
        name='Test Product',
        cost_price=Decimal('10.00'),
        sale_price=Decimal('15.00'),
        base_unit=UnitType.PIECE,
        reorder_level=Decimal('50.00')
    )
    # Create unit conversions (PIECE is base unit, auto-created by signal)
    # Only create additional conversion units (BOX = 12 pieces)
    ProductUnit.objects.create(
        product=product,
        unit=UnitType.BOX,
        factor=Decimal('12.0')
    )
    return product


@pytest.fixture
def stocked_product(sample_product):
    """Create product with stock"""
    StockItem.objects.create(
        product=sample_product,
        quantity_base=Decimal('100.0')
    )
    return sample_product
