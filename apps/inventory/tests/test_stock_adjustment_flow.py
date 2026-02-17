import pytest
from decimal import Decimal
from django.urls import reverse
from apps.inventory.models import StockItem, StockMove
from apps.core.choices import MovementType


@pytest.mark.django_db
class TestStockAdjustmentFlow:
    """End-to-end tests for complete stock adjustment business flow"""

    def test_add_stock_flow(self, client, owner_user, sample_product):
        """Test complete flow of adding stock to a product"""
        client.force_login(owner_user)

        # Initial state: no stock
        stock_items_before = StockItem.objects.filter(product=sample_product).count()
        moves_before = StockMove.objects.filter(product=sample_product).count()

        # Add 120 pieces (10 boxes, factor=12)
        response = client.post(
            reverse('stock-adjust', kwargs={'pk': sample_product.pk}),
            {
                'unit': 'box',
                'quantity': '10',
                'adjustment_type': 'add',
                'reason': 'Purchase',
                'notes': 'New shipment arrived'
            }
        )

        # Should redirect to detail page
        assert response.status_code == 302
        assert response.url == reverse('stock-detail', kwargs={'pk': sample_product.pk})

        # Verify stock item created/updated
        stock_item = StockItem.objects.get(product=sample_product)
        assert stock_item.quantity_base == Decimal('120.0000')  # 10 boxes * 12 pieces

        # Verify stock movement recorded
        moves = StockMove.objects.filter(product=sample_product)
        assert moves.count() == moves_before + 1

        latest_move = moves.latest('created_at')
        assert latest_move.movement_type == MovementType.PURCHASE
        assert latest_move.quantity_base == Decimal('120.0000')
        assert latest_move.unit == 'box'
        assert latest_move.unit_quantity == Decimal('10.0000')
        assert 'Purchase' in latest_move.reference
        assert 'New shipment arrived' in latest_move.reference

    def test_remove_stock_flow(self, client, owner_user, stocked_product):
        """Test complete flow of removing stock from a product"""
        client.force_login(owner_user)

        # Initial stock: 100 pieces (from fixture)
        initial_quantity = Decimal('100.0000')
        stock_item_before = StockItem.objects.get(product=stocked_product)
        assert stock_item_before.quantity_base == initial_quantity

        moves_before = StockMove.objects.filter(product=stocked_product).count()

        # Remove 24 pieces (2 boxes, factor=12)
        response = client.post(
            reverse('stock-adjust', kwargs={'pk': stocked_product.pk}),
            {
                'unit': 'box',
                'quantity': '2',
                'adjustment_type': 'remove',
                'reason': 'Damage',
                'notes': 'Water damaged items'
            }
        )

        # Should redirect to detail page
        assert response.status_code == 302

        # Verify stock decreased
        stock_item = StockItem.objects.get(product=stocked_product)
        assert stock_item.quantity_base == Decimal('76.0000')  # 100 - (2 * 12)

        # Verify stock movement recorded (negative)
        moves = StockMove.objects.filter(product=stocked_product)
        assert moves.count() == moves_before + 1

        latest_move = moves.latest('created_at')
        assert latest_move.movement_type == MovementType.ADJUSTMENT
        assert latest_move.quantity_base == Decimal('-24.0000')
        assert 'Damage' in latest_move.reference

    def test_physical_count_increase_flow(self, client, owner_user, stocked_product):
        """Test physical count adjustment when counted > current"""
        client.force_login(owner_user)

        # Initial stock: 100 pieces
        initial_quantity = Decimal('100.0000')

        # Physical count shows 132 pieces (11 boxes)
        response = client.post(
            reverse('stock-adjust', kwargs={'pk': stocked_product.pk}),
            {
                'unit': 'box',
                'quantity': '11',  # 11 boxes = 132 pieces
                'adjustment_type': 'count',
                'reason': 'Count',
                'notes': 'Monthly physical inventory'
            }
        )

        # Should redirect to detail page
        assert response.status_code == 302

        # Verify stock adjusted to counted amount
        stock_item = StockItem.objects.get(product=stocked_product)
        assert stock_item.quantity_base == Decimal('132.0000')

        # Verify positive adjustment movement recorded
        latest_move = StockMove.objects.filter(product=stocked_product).latest('created_at')
        assert latest_move.movement_type == MovementType.ADJUSTMENT
        # Should be +32 pieces (difference between counted 132 and current 100)
        assert latest_move.quantity_base == Decimal('32.0000')

    def test_physical_count_decrease_flow(self, client, owner_user, stocked_product):
        """Test physical count adjustment when counted < current"""
        client.force_login(owner_user)

        # Initial stock: 100 pieces
        initial_quantity = Decimal('100.0000')

        # Physical count shows 72 pieces (6 boxes)
        response = client.post(
            reverse('stock-adjust', kwargs={'pk': stocked_product.pk}),
            {
                'unit': 'box',
                'quantity': '6',  # 6 boxes = 72 pieces
                'adjustment_type': 'count',
                'reason': 'Count',
                'notes': 'Found discrepancy'
            }
        )

        # Should redirect to detail page
        assert response.status_code == 302

        # Verify stock adjusted to counted amount
        stock_item = StockItem.objects.get(product=stocked_product)
        assert stock_item.quantity_base == Decimal('72.0000')

        # Verify negative adjustment movement recorded
        latest_move = StockMove.objects.filter(product=stocked_product).latest('created_at')
        assert latest_move.movement_type == MovementType.ADJUSTMENT
        # Should be -28 pieces (difference between current 100 and counted 72)
        assert latest_move.quantity_base == Decimal('-28.0000')

    def test_physical_count_no_change_flow(self, client, owner_user, stocked_product):
        """Test physical count when counted equals current stock"""
        client.force_login(owner_user)

        # Initial stock: 100 pieces
        moves_before = StockMove.objects.filter(product=stocked_product).count()

        # Physical count shows 100 pieces (matches current)
        response = client.post(
            reverse('stock-adjust', kwargs={'pk': stocked_product.pk}),
            {
                'unit': 'piece',
                'quantity': '100',  # Same as current
                'adjustment_type': 'count',
                'reason': 'Count',
                'notes': 'Routine check'
            }
        )

        # Should redirect to detail page
        assert response.status_code == 302

        # Verify stock unchanged
        stock_item = StockItem.objects.get(product=stocked_product)
        assert stock_item.quantity_base == Decimal('100.0000')

        # Verify NO new movement created (no change)
        moves_after = StockMove.objects.filter(product=stocked_product).count()
        assert moves_after == moves_before

    def test_insufficient_stock_error(self, client, owner_user, stocked_product):
        """Test error when trying to remove more stock than available"""
        client.force_login(owner_user)

        # Initial stock: 100 pieces
        initial_quantity = Decimal('100.0000')

        # Try to remove 120 pieces (more than available)
        response = client.post(
            reverse('stock-adjust', kwargs={'pk': stocked_product.pk}),
            {
                'unit': 'piece',
                'quantity': '120',
                'adjustment_type': 'remove',
                'reason': 'Adjustment',
                'notes': 'Testing insufficient stock'
            }
        )

        # Should fail but still return 200 (renders form with error)
        # OR redirect with error message
        assert response.status_code in [200, 302]

        # Verify stock unchanged
        stock_item = StockItem.objects.get(product=stocked_product)
        assert stock_item.quantity_base == initial_quantity

    def test_invalid_unit_error(self, client, owner_user, sample_product):
        """Test error when using unit not configured for product"""
        client.force_login(owner_user)

        # Try to use 'dozen' unit (not configured for this product)
        response = client.post(
            reverse('stock-adjust', kwargs={'pk': sample_product.pk}),
            {
                'unit': 'dozen',
                'quantity': '5',
                'adjustment_type': 'add',
                'reason': 'Purchase',
                'notes': 'Testing invalid unit'
            }
        )

        # Should fail
        assert response.status_code in [200, 302]

        # Verify no stock movement created
        moves = StockMove.objects.filter(product=sample_product)
        assert moves.count() == 0

    def test_zero_quantity_error(self, client, owner_user, sample_product):
        """Test error when trying to adjust by zero quantity"""
        client.force_login(owner_user)

        response = client.post(
            reverse('stock-adjust', kwargs={'pk': sample_product.pk}),
            {
                'unit': 'piece',
                'quantity': '0',
                'adjustment_type': 'add',
                'reason': 'Purchase',
                'notes': 'Testing zero quantity'
            }
        )

        # Should fail
        assert response.status_code in [200, 302]

        # Verify no stock created
        stock_items = StockItem.objects.filter(product=sample_product)
        assert stock_items.count() == 0

    def test_negative_quantity_error(self, client, owner_user, sample_product):
        """Test error when trying to use negative quantity"""
        client.force_login(owner_user)

        response = client.post(
            reverse('stock-adjust', kwargs={'pk': sample_product.pk}),
            {
                'unit': 'piece',
                'quantity': '-10',
                'adjustment_type': 'add',
                'reason': 'Purchase',
                'notes': 'Testing negative quantity'
            }
        )

        # Should fail
        assert response.status_code in [200, 302]

        # Verify no stock created
        stock_items = StockItem.objects.filter(product=sample_product)
        assert stock_items.count() == 0

    def test_multiple_adjustments_cumulative(self, client, owner_user, sample_product):
        """Test that multiple stock adjustments accumulate correctly"""
        client.force_login(owner_user)

        # Add 60 pieces (5 boxes)
        client.post(
            reverse('stock-adjust', kwargs={'pk': sample_product.pk}),
            {
                'unit': 'box',
                'quantity': '5',
                'adjustment_type': 'add',
                'reason': 'Purchase',
                'notes': 'First shipment'
            }
        )

        # Verify first addition
        stock_item = StockItem.objects.get(product=sample_product)
        assert stock_item.quantity_base == Decimal('60.0000')

        # Add another 48 pieces (4 boxes)
        client.post(
            reverse('stock-adjust', kwargs={'pk': sample_product.pk}),
            {
                'unit': 'box',
                'quantity': '4',
                'adjustment_type': 'add',
                'reason': 'Purchase',
                'notes': 'Second shipment'
            }
        )

        # Verify cumulative total
        stock_item.refresh_from_db()
        assert stock_item.quantity_base == Decimal('108.0000')  # 60 + 48

        # Remove 36 pieces (3 boxes)
        client.post(
            reverse('stock-adjust', kwargs={'pk': sample_product.pk}),
            {
                'unit': 'box',
                'quantity': '3',
                'adjustment_type': 'remove',
                'reason': 'Sale',
                'notes': 'Customer order'
            }
        )

        # Verify final total
        stock_item.refresh_from_db()
        assert stock_item.quantity_base == Decimal('72.0000')  # 108 - 36

        # Verify 3 movements recorded
        moves = StockMove.objects.filter(product=sample_product)
        assert moves.count() == 3
