import pytest
import time
from decimal import Decimal
from django.urls import reverse
from apps.sales.models import SaleInvoice, SaleLine
from apps.inventory.models import StockItem, StockMove
from apps.core.choices import PaymentMethod, MovementType


@pytest.mark.django_db
class TestCheckoutFlow:
    """End-to-end tests for complete POS checkout business flow"""

    def test_simple_cash_checkout_flow(self, client, owner_user, stocked_product):
        """Test complete checkout flow with single item and cash payment"""
        client.force_login(owner_user)

        # Verify initial state
        initial_stock = StockItem.objects.get(product=stocked_product).quantity_base
        assert initial_stock == Decimal('100.0000')

        invoices_before = SaleInvoice.objects.count()
        moves_before = StockMove.objects.filter(product=stocked_product).count()

        # Add item to cart
        session = client.session
        session['pos_cart'] = [{
            'product_id': stocked_product.id,
            'barcode': stocked_product.barcode,
            'name': stocked_product.name,
            'quantity': '2',  # 2 pieces
            'unit': 'piece',
            'unit_price': '15.00',
            'line_total': '30.00'
        }]
        session.save()

        # Checkout with cash
        response = client.post(reverse('pos-checkout'), {
            'discount': '0',
            'paid_amount': '30',
            'payment_method': 'cash'
        })

        # Should redirect to receipt
        assert response.status_code == 302
        assert 'receipts' in response.url

        # Verify invoice created
        assert SaleInvoice.objects.count() == invoices_before + 1
        invoice = SaleInvoice.objects.latest('created_at')
        assert invoice.payment_method == PaymentMethod.CASH
        # Subtotal would be total + discount (30 + 0 = 30)
        assert invoice.total == Decimal('30.00')
        assert invoice.discount == Decimal('0.00')
        assert invoice.paid_amount == Decimal('30.00')
        assert invoice.balance == Decimal('0.00')

        # Verify sale line created
        assert invoice.lines.count() == 1
        line = invoice.lines.first()
        assert line.product == stocked_product
        assert line.quantity == Decimal('2.0000')
        assert line.unit == 'piece'
        assert line.unit_price == Decimal('15.00')
        assert line.line_total == Decimal('30.00')

        # Verify stock decreased
        stock_item = StockItem.objects.get(product=stocked_product)
        assert stock_item.quantity_base == Decimal('98.0000')  # 100 - 2

        # Verify stock movement recorded (positive quantity, service makes it negative)
        moves = StockMove.objects.filter(product=stocked_product)
        assert moves.count() == moves_before + 1
        latest_move = moves.latest('created_at')
        assert latest_move.movement_type == MovementType.SALE
        # Quantity is stored as positive in move, service handles the negation
        assert abs(latest_move.quantity_base) == Decimal('2.0000')

        # Verify cart cleared
        session = client.session
        cart = session.get('pos_cart', [])
        assert len(cart) == 0

    def test_checkout_with_discount(self, client, owner_user, stocked_product):
        """Test checkout with discount applied"""
        client.force_login(owner_user)

        # Add item to cart (total: 30.00)
        session = client.session
        session['pos_cart'] = [{
            'product_id': stocked_product.id,
            'barcode': stocked_product.barcode,
            'name': stocked_product.name,
            'quantity': '2',
            'unit': 'piece',
            'unit_price': '15.00',
            'line_total': '30.00'
        }]
        session.save()

        # Checkout with 5.00 discount
        response = client.post(reverse('pos-checkout'), {
            'discount': '5.00',
            'paid_amount': '25.00',
            'payment_method': 'cash'
        })

        assert response.status_code == 302

        # Verify invoice totals
        invoice = SaleInvoice.objects.latest('created_at')
        # Total is stored as pre-discount amount (30.00), discount stored separately
        assert invoice.total == Decimal('30.00')
        assert invoice.discount == Decimal('5.00')
        assert invoice.paid_amount == Decimal('25.00')
        assert invoice.balance == Decimal('0.00')

    def test_checkout_with_change(self, client, owner_user, stocked_product):
        """Test checkout with paid amount greater than total (customer gets change)"""
        client.force_login(owner_user)

        # Add item to cart (total: 30.00)
        session = client.session
        session['pos_cart'] = [{
            'product_id': stocked_product.id,
            'barcode': stocked_product.barcode,
            'name': stocked_product.name,
            'quantity': '2',
            'unit': 'piece',
            'unit_price': '15.00',
            'line_total': '30.00'
        }]
        session.save()

        # Customer pays 50.00 (change: 20.00)
        response = client.post(reverse('pos-checkout'), {
            'discount': '0',
            'paid_amount': '50.00',
            'payment_method': 'cash'
        })

        assert response.status_code == 302

        invoice = SaleInvoice.objects.latest('created_at')
        assert invoice.total == Decimal('30.00')
        assert invoice.paid_amount == Decimal('50.00')
        # Balance is clamped at 0 (change is calculated externally)
        assert invoice.balance == Decimal('0.00')
        # Change owed to customer = paid_amount - total = 50 - 30 = 20

    def test_checkout_with_credit_payment(self, client, owner_user, stocked_product):
        """Test checkout with credit payment (deferred payment)"""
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

        # Checkout with credit (no payment)
        response = client.post(reverse('pos-checkout'), {
            'discount': '0',
            'paid_amount': '0',  # Credit allows 0 payment
            'payment_method': 'credit'
        })

        assert response.status_code == 302

        invoice = SaleInvoice.objects.latest('created_at')
        assert invoice.payment_method == PaymentMethod.CREDIT
        assert invoice.total == Decimal('15.00')
        assert invoice.paid_amount == Decimal('0.00')
        assert invoice.balance == Decimal('15.00')  # Unpaid balance

    def test_checkout_multiple_items(self, client, owner_user, stocked_product):
        """Test checkout with multiple different items"""
        client.force_login(owner_user)

        # Small delay to avoid invoice number collision
        time.sleep(1)

        # Get initial stock for first product
        initial_stock1 = StockItem.objects.get(product=stocked_product).quantity_base

        # Create a separate second product with stock
        from apps.catalog.models import Product
        product2 = Product.objects.create(
            barcode='TEST456',
            name='Second Product',
            cost_price=Decimal('12.00'),
            sale_price=Decimal('18.00'),
        )
        stock2 = StockItem.objects.create(product=product2, quantity_base=Decimal('50.0000'))
        initial_stock2 = stock2.quantity_base

        # Add multiple items to cart
        session = client.session
        session['pos_cart'] = [
            {
                'product_id': stocked_product.id,
                'barcode': stocked_product.barcode,
                'name': stocked_product.name,
                'quantity': '2',
                'unit': 'piece',
                'unit_price': '15.00',
                'line_total': '30.00'
            },
            {
                'product_id': product2.id,
                'barcode': product2.barcode,
                'name': product2.name,
                'quantity': '1',
                'unit': 'piece',
                'unit_price': '18.00',
                'line_total': '18.00'
            }
        ]
        session.save()

        # Checkout
        response = client.post(reverse('pos-checkout'), {
            'discount': '0',
            'paid_amount': '48.00',  # Total: 30 + 18
            'payment_method': 'cash'
        })

        assert response.status_code == 302

        invoice = SaleInvoice.objects.latest('created_at')
        assert invoice.total == Decimal('48.00')

        # Verify 2 sale lines created
        assert invoice.lines.count() == 2

        # Verify both products' stock decreased by correct amounts
        stock1 = StockItem.objects.get(product=stocked_product)
        assert stock1.quantity_base == initial_stock1 - Decimal('2.0000')  # Decreased by 2 pieces

        stock2_final = StockItem.objects.get(product=product2)
        assert stock2_final.quantity_base == initial_stock2 - Decimal('1.0000')  # Decreased by 1 piece

    def test_checkout_with_box_unit(self, client, owner_user, stocked_product):
        """Test checkout using box unit (unit conversion)"""
        client.force_login(owner_user)

        # Add 1 box (12 pieces) to cart
        session = client.session
        session['pos_cart'] = [{
            'product_id': stocked_product.id,
            'barcode': stocked_product.barcode,
            'name': stocked_product.name,
            'quantity': '1',
            'unit': 'box',
            'unit_price': '15.00',
            'line_total': '15.00'
        }]
        session.save()

        # Checkout
        response = client.post(reverse('pos-checkout'), {
            'discount': '0',
            'paid_amount': '15.00',
            'payment_method': 'cash'
        })

        assert response.status_code == 302

        invoice = SaleInvoice.objects.latest('created_at')
        line = invoice.lines.first()
        assert line.quantity == Decimal('1.0000')
        assert line.unit == 'box'

        # Verify stock decreased by 12 pieces (1 box)
        stock_item = StockItem.objects.get(product=stocked_product)
        assert stock_item.quantity_base == Decimal('88.0000')  # 100 - 12

    def test_checkout_insufficient_stock_error(self, client, owner_user, stocked_product):
        """Test error when trying to checkout with insufficient stock"""
        client.force_login(owner_user)

        # Current stock: 100 pieces
        # Try to sell 120 pieces (more than available)
        session = client.session
        session['pos_cart'] = [{
            'product_id': stocked_product.id,
            'barcode': stocked_product.barcode,
            'name': stocked_product.name,
            'quantity': '120',
            'unit': 'piece',
            'unit_price': '15.00',
            'line_total': '1800.00'
        }]
        session.save()

        invoices_before = SaleInvoice.objects.count()

        # Checkout should fail
        response = client.post(reverse('pos-checkout'), {
            'discount': '0',
            'paid_amount': '1800.00',
            'payment_method': 'cash'
        })

        # Should redirect back to POS with error
        assert response.status_code == 302
        assert response.url == reverse('pos')

        # Verify no invoice created
        assert SaleInvoice.objects.count() == invoices_before

        # Verify stock unchanged
        stock_item = StockItem.objects.get(product=stocked_product)
        assert stock_item.quantity_base == Decimal('100.0000')

    def test_checkout_network_payment(self, client, owner_user, stocked_product):
        """Test checkout with network (card) payment"""
        client.force_login(owner_user)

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
            'paid_amount': '15.00',
            'payment_method': 'network'
        })

        assert response.status_code == 302

        invoice = SaleInvoice.objects.latest('created_at')
        assert invoice.payment_method == PaymentMethod.NETWORK
        assert invoice.paid_amount == Decimal('15.00')

    def test_checkout_cheque_payment(self, client, owner_user, stocked_product):
        """Test checkout with cheque payment"""
        client.force_login(owner_user)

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
            'paid_amount': '15.00',
            'payment_method': 'cheque'
        })

        assert response.status_code == 302

        invoice = SaleInvoice.objects.latest('created_at')
        assert invoice.payment_method == PaymentMethod.CHEQUE

    def test_checkout_creates_audit_trail(self, client, owner_user, stocked_product):
        """Test that checkout creates complete audit trail"""
        client.force_login(owner_user)

        session = client.session
        session['pos_cart'] = [{
            'product_id': stocked_product.id,
            'barcode': stocked_product.barcode,
            'name': stocked_product.name,
            'quantity': '3',
            'unit': 'piece',
            'unit_price': '15.00',
            'line_total': '45.00'
        }]
        session.save()

        response = client.post(reverse('pos-checkout'), {
            'discount': '5.00',
            'paid_amount': '40.00',
            'payment_method': 'cash'
        })

        assert response.status_code == 302

        invoice = SaleInvoice.objects.latest('created_at')

        # Verify invoice has created_by set
        assert invoice.created_by == owner_user

        # Verify invoice has timestamp
        assert invoice.created_at is not None

        # Verify invoice number generated
        assert invoice.invoice_number is not None
        assert invoice.invoice_number.startswith('S-')

        # Verify stock move has reference to invoice
        latest_move = StockMove.objects.filter(product=stocked_product).latest('created_at')
        assert invoice.invoice_number in latest_move.reference

    def test_sequential_checkouts(self, client, owner_user, stocked_product):
        """Test multiple sequential checkouts decrease stock correctly"""
        client.force_login(owner_user)

        initial_stock = Decimal('100.0000')

        # First checkout: sell 10 pieces
        session = client.session
        session['pos_cart'] = [{
            'product_id': stocked_product.id,
            'barcode': stocked_product.barcode,
            'name': stocked_product.name,
            'quantity': '10',
            'unit': 'piece',
            'unit_price': '15.00',
            'line_total': '150.00'
        }]
        session.save()

        client.post(reverse('pos-checkout'), {
            'discount': '0',
            'paid_amount': '150.00',
            'payment_method': 'cash'
        })

        stock_item = StockItem.objects.get(product=stocked_product)
        assert stock_item.quantity_base == Decimal('90.0000')

        # Small delay to avoid invoice number collision
        time.sleep(1)

        # Second checkout: sell 15 more pieces
        session['pos_cart'] = [{
            'product_id': stocked_product.id,
            'barcode': stocked_product.barcode,
            'name': stocked_product.name,
            'quantity': '15',
            'unit': 'piece',
            'unit_price': '15.00',
            'line_total': '225.00'
        }]
        session.save()

        client.post(reverse('pos-checkout'), {
            'discount': '0',
            'paid_amount': '225.00',
            'payment_method': 'cash'
        })

        stock_item.refresh_from_db()
        assert stock_item.quantity_base == Decimal('75.0000')  # 100 - 10 - 15

        # Verify 2 invoices created
        invoices = SaleInvoice.objects.filter(created_by=owner_user).order_by('created_at')
        assert invoices.count() >= 2
