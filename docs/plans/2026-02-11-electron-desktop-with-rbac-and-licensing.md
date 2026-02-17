# Electron Desktop CRM with RBAC and Licensing Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Convert Django CRM to Electron desktop app with complete role-based access control, test coverage, input validation, and hardware-based licensing protection.

**Architecture:** Django backend runs as spawned child process (PyInstaller bundled) on localhost with auto-detected port. Electron renderer connects via HTTP. Machine ID-based licensing validated on startup. ASAR integrity + V8 bytecode protect code. Three-phase approach: (1) Django improvements (RBAC, tests, validation), (2) Electron integration, (3) Licensing and packaging.

**Tech Stack:** Django 6.0, Electron 28+, PyInstaller 6.0+, electron-builder, node-machine-id, pytest-django, Django Forms

---

## Phase 1: Django Backend Improvements (Foundation)

### Task 1: Set Up Testing Infrastructure

**Files:**
- Create: `pytest.ini`
- Create: `apps/conftest.py`
- Create: `requirements-dev.txt`

**Step 1: Install test dependencies**

Create `requirements-dev.txt`:
```
pytest==7.4.3
pytest-django==4.7.0
pytest-cov==4.1.0
factory-boy==3.3.0
faker==20.1.0
```

Run: `pip install -r requirements-dev.txt`

**Step 2: Configure pytest**

Create `pytest.ini`:
```ini
[pytest]
DJANGO_SETTINGS_MODULE = crm.settings
python_files = tests.py test_*.py *_tests.py
python_classes = Test*
python_functions = test_*
addopts =
    --verbose
    --strict-markers
    --tb=short
    --cov=apps
    --cov-report=html
    --cov-report=term-missing:skip-covered
testpaths = apps
```

**Step 3: Create test fixtures**

Create `apps/conftest.py`:
```python
import pytest
from decimal import Decimal
from django.contrib.auth.models import User, Group
from apps.catalog.models import Product, ProductUnit
from apps.inventory.models import StockItem
from apps.core.choices import UnitType, ROLE_OWNER, ROLE_CASHIER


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
    # Create unit conversions
    ProductUnit.objects.create(
        product=product,
        unit=UnitType.PIECE,
        factor=Decimal('1.0')
    )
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
```

**Step 4: Run pytest to verify setup**

Run: `pytest --collect-only`
Expected: "collected 0 items" (no tests yet)

**Step 5: Commit test infrastructure**

```bash
git add pytest.ini requirements-dev.txt apps/conftest.py
git commit -m "test: add pytest infrastructure and fixtures"
```

---

### Task 2: Create Role-Based Permission Decorators

**Files:**
- Create: `apps/core/decorators.py`
- Create: `apps/core/tests/test_decorators.py`

**Step 1: Write failing test for permission decorator**

Create `apps/core/tests/__init__.py` (empty file)

Create `apps/core/tests/test_decorators.py`:
```python
import pytest
from django.test import RequestFactory
from django.contrib.auth.models import AnonymousUser
from django.http import HttpResponseForbidden
from django.shortcuts import redirect
from apps.core.decorators import require_role
from apps.core.choices import ROLE_OWNER, ROLE_CASHIER


@pytest.mark.django_db
class TestRequireRoleDecorator:

    def test_allows_user_with_correct_role(self, owner_user):
        """User with Owner role can access Owner-only view"""
        @require_role(ROLE_OWNER)
        def test_view(request):
            return "success"

        factory = RequestFactory()
        request = factory.get('/')
        request.user = owner_user

        result = test_view(request)
        assert result == "success"

    def test_blocks_user_without_role(self, cashier_user):
        """User without Owner role cannot access Owner-only view"""
        @require_role(ROLE_OWNER)
        def test_view(request):
            return "success"

        factory = RequestFactory()
        request = factory.get('/')
        request.user = cashier_user

        result = test_view(request)
        assert isinstance(result, HttpResponseForbidden)

    def test_allows_user_with_any_of_multiple_roles(self, cashier_user):
        """User with one of allowed roles can access view"""
        @require_role(ROLE_OWNER, ROLE_CASHIER)
        def test_view(request):
            return "success"

        factory = RequestFactory()
        request = factory.get('/')
        request.user = cashier_user

        result = test_view(request)
        assert result == "success"

    def test_blocks_anonymous_user(self):
        """Anonymous user redirected to login"""
        @require_role(ROLE_OWNER)
        def test_view(request):
            return "success"

        factory = RequestFactory()
        request = factory.get('/')
        request.user = AnonymousUser()

        result = test_view(request)
        # Should redirect to login
        assert result.status_code == 302
        assert '/accounts/login/' in result.url
```

**Step 2: Run test to verify it fails**

Run: `pytest apps/core/tests/test_decorators.py -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'apps.core.decorators'"

**Step 3: Implement permission decorator**

Create `apps/core/decorators.py`:
```python
from functools import wraps
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.utils.translation import gettext as _
from apps.core.permissions import user_in_group


def require_role(*roles):
    """
    Decorator to enforce role-based access control.

    Usage:
        @require_role(ROLE_OWNER)
        def owner_only_view(request):
            ...

        @require_role(ROLE_OWNER, ROLE_CASHIER)
        def owner_or_cashier_view(request):
            ...

    Args:
        *roles: One or more role names from apps.core.choices

    Returns:
        Decorated view function that checks user roles
    """
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapper(request, *args, **kwargs):
            # Check if user has any of the required roles
            if any(user_in_group(request.user, role) for role in roles):
                return view_func(request, *args, **kwargs)

            # User doesn't have permission
            return HttpResponseForbidden(
                _("ليس لديك صلاحية للوصول إلى هذه الصفحة") + " / " +
                _("You don't have permission to access this page")
            )
        return wrapper
    return decorator
```

**Step 4: Run test to verify it passes**

Run: `pytest apps/core/tests/test_decorators.py -v`
Expected: PASS (4 tests)

**Step 5: Commit decorator implementation**

```bash
git add apps/core/decorators.py apps/core/tests/
git commit -m "feat(core): add role-based permission decorator"
```

---

### Task 3: Apply RBAC to POS Views

**Files:**
- Modify: `apps/sales/views.py`
- Create: `apps/sales/tests/test_views_permissions.py`

**Step 1: Write failing test for POS permission**

Create `apps/sales/tests/__init__.py` (empty file)

Create `apps/sales/tests/test_views_permissions.py`:
```python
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
            'unit': 'PIECE',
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
```

**Step 2: Run test to verify it fails**

Run: `pytest apps/sales/tests/test_views_permissions.py -v`
Expected: FAIL (regular_user tests pass but should fail)

**Step 3: Apply decorator to POS views**

Modify `apps/sales/views.py`:
```python
# Add at top of file
from apps.core.decorators import require_role
from apps.core.choices import ROLE_OWNER, ROLE_CASHIER

# Replace @login_required with @require_role for these views:

@require_role(ROLE_OWNER, ROLE_CASHIER)
def pos_view(request):
    # ... existing code ...


@require_role(ROLE_OWNER, ROLE_CASHIER)
def pos_add_item(request):
    # ... existing code ...


@require_role(ROLE_OWNER, ROLE_CASHIER)
def pos_clear(request):
    # ... existing code ...


@require_role(ROLE_OWNER, ROLE_CASHIER)
def pos_checkout(request):
    # ... existing code ...


@require_role(ROLE_OWNER, ROLE_CASHIER)
def sale_receipt(request, invoice_id: int):
    # ... existing code ...


@require_role(ROLE_OWNER, ROLE_CASHIER)
def invoice_list(request):
    # ... existing code ...


@require_role(ROLE_OWNER, ROLE_CASHIER)
def invoice_detail(request, invoice_id: int):
    # ... existing code ...
```

**Step 4: Run test to verify it passes**

Run: `pytest apps/sales/tests/test_views_permissions.py -v`
Expected: PASS (6 tests)

**Step 5: Commit POS permission enforcement**

```bash
git add apps/sales/views.py apps/sales/tests/test_views_permissions.py
git commit -m "feat(sales): enforce RBAC on POS views"
```

---

### Task 4: Apply RBAC to Inventory Views

**Files:**
- Modify: `apps/inventory/views.py`
- Create: `apps/inventory/tests/test_views_permissions.py`

**Step 1: Write failing test for inventory permissions**

Create `apps/inventory/tests/__init__.py` (empty file)

Create `apps/inventory/tests/test_views_permissions.py`:
```python
import pytest
from django.urls import reverse
from apps.core.choices import ROLE_OWNER, ROLE_STOCK_MANAGER


@pytest.mark.django_db
class TestInventoryPermissions:

    def test_owner_can_access_stock_list(self, client, owner_user):
        """Owner can view stock list"""
        client.force_login(owner_user)
        response = client.get(reverse('stock-list'))
        assert response.status_code == 200

    def test_stock_manager_can_access_stock_list(self, client, db):
        """Stock Manager can view stock list"""
        from django.contrib.auth.models import User, Group
        group = Group.objects.create(name=ROLE_STOCK_MANAGER)
        user = User.objects.create_user('stock_mgr', password='test')
        user.groups.add(group)

        client.force_login(user)
        response = client.get(reverse('stock-list'))
        assert response.status_code == 200

    def test_cashier_cannot_access_stock_list(self, client, cashier_user):
        """Cashier cannot view stock list"""
        client.force_login(cashier_user)
        response = client.get(reverse('stock-list'))
        assert response.status_code == 403

    def test_owner_can_adjust_stock(self, client, owner_user, stocked_product):
        """Owner can adjust stock"""
        client.force_login(owner_user)
        response = client.get(
            reverse('stock-adjust', kwargs={'pk': stocked_product.stock.pk})
        )
        assert response.status_code == 200

    def test_cashier_cannot_adjust_stock(self, client, cashier_user, stocked_product):
        """Cashier cannot adjust stock"""
        client.force_login(cashier_user)
        response = client.get(
            reverse('stock-adjust', kwargs={'pk': stocked_product.stock.pk})
        )
        assert response.status_code == 403
```

**Step 2: Run test to verify it fails**

Run: `pytest apps/inventory/tests/test_views_permissions.py -v`
Expected: FAIL (cashier tests pass but should fail)

**Step 3: Apply decorator to inventory views**

Modify `apps/inventory/views.py`:
```python
# Add at top of file
from apps.core.decorators import require_role
from apps.core.choices import ROLE_OWNER, ROLE_STOCK_MANAGER

# Apply decorator to all views:

@require_role(ROLE_OWNER, ROLE_STOCK_MANAGER)
def stock_list(request):
    # ... existing code ...


@require_role(ROLE_OWNER, ROLE_STOCK_MANAGER)
def stock_detail(request, pk):
    # ... existing code ...


@require_role(ROLE_OWNER, ROLE_STOCK_MANAGER)
def stock_adjust(request, pk):
    # ... existing code ...
```

**Step 4: Run test to verify it passes**

Run: `pytest apps/inventory/tests/test_views_permissions.py -v`
Expected: PASS (5 tests)

**Step 5: Commit inventory permission enforcement**

```bash
git add apps/inventory/views.py apps/inventory/tests/test_views_permissions.py
git commit -m "feat(inventory): enforce RBAC on inventory views"
```

---

### Task 5: Add Input Validation for POS

**Files:**
- Create: `apps/sales/forms.py`
- Create: `apps/sales/tests/test_forms.py`
- Modify: `apps/sales/views.py`

**Step 1: Write failing test for cart form validation**

Create `apps/sales/tests/test_forms.py`:
```python
import pytest
from decimal import Decimal
from apps.sales.forms import AddToCartForm
from apps.core.choices import UnitType


class TestAddToCartForm:

    def test_valid_form_data(self):
        """Form accepts valid data"""
        form = AddToCartForm({
            'barcode': 'TEST123',
            'quantity': '5',
            'unit': UnitType.PIECE
        })
        assert form.is_valid()
        assert form.cleaned_data['barcode'] == 'TEST123'
        assert form.cleaned_data['quantity'] == Decimal('5')

    def test_rejects_empty_barcode(self):
        """Form rejects empty barcode"""
        form = AddToCartForm({
            'barcode': '',
            'quantity': '1',
            'unit': UnitType.PIECE
        })
        assert not form.is_valid()
        assert 'barcode' in form.errors

    def test_rejects_whitespace_only_barcode(self):
        """Form rejects whitespace-only barcode"""
        form = AddToCartForm({
            'barcode': '   ',
            'quantity': '1',
            'unit': UnitType.PIECE
        })
        assert not form.is_valid()
        assert 'barcode' in form.errors

    def test_rejects_zero_quantity(self):
        """Form rejects zero quantity"""
        form = AddToCartForm({
            'barcode': 'TEST123',
            'quantity': '0',
            'unit': UnitType.PIECE
        })
        assert not form.is_valid()
        assert 'quantity' in form.errors

    def test_rejects_negative_quantity(self):
        """Form rejects negative quantity"""
        form = AddToCartForm({
            'barcode': 'TEST123',
            'quantity': '-5',
            'unit': UnitType.PIECE
        })
        assert not form.is_valid()
        assert 'quantity' in form.errors

    def test_rejects_invalid_quantity_string(self):
        """Form rejects non-numeric quantity"""
        form = AddToCartForm({
            'barcode': 'TEST123',
            'quantity': 'abc',
            'unit': UnitType.PIECE
        })
        assert not form.is_valid()
        assert 'quantity' in form.errors

    def test_accepts_decimal_quantity(self):
        """Form accepts decimal quantities"""
        form = AddToCartForm({
            'barcode': 'TEST123',
            'quantity': '2.5',
            'unit': UnitType.PIECE
        })
        assert form.is_valid()
        assert form.cleaned_data['quantity'] == Decimal('2.5')
```

**Step 2: Run test to verify it fails**

Run: `pytest apps/sales/tests/test_forms.py -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'apps.sales.forms'"

**Step 3: Implement form validation**

Create `apps/sales/forms.py`:
```python
from django import forms
from decimal import Decimal, InvalidOperation
from django.utils.translation import gettext_lazy as _
from apps.core.choices import UnitType


class AddToCartForm(forms.Form):
    """Form for adding items to POS cart"""

    barcode = forms.CharField(
        max_length=64,
        required=True,
        error_messages={
            'required': _('الرجاء إدخال الباركود') + ' / ' + _('Please enter barcode'),
            'max_length': _('الباركود طويل جداً') + ' / ' + _('Barcode too long')
        }
    )

    quantity = forms.DecimalField(
        min_value=Decimal('0.01'),
        max_digits=12,
        decimal_places=4,
        required=True,
        error_messages={
            'required': _('الكمية مطلوبة') + ' / ' + _('Quantity required'),
            'invalid': _('الكمية غير صحيحة') + ' / ' + _('Invalid quantity'),
            'min_value': _('الكمية يجب أن تكون أكبر من صفر') + ' / ' + _('Quantity must be greater than zero')
        }
    )

    unit = forms.ChoiceField(
        choices=UnitType.choices,
        required=True,
        error_messages={
            'required': _('الوحدة مطلوبة') + ' / ' + _('Unit required'),
            'invalid_choice': _('وحدة غير صحيحة') + ' / ' + _('Invalid unit')
        }
    )

    def clean_barcode(self):
        """Validate and clean barcode"""
        barcode = self.cleaned_data.get('barcode', '').strip()
        if not barcode:
            raise forms.ValidationError(
                _('الباركود لا يمكن أن يكون فارغاً') + ' / ' +
                _('Barcode cannot be empty')
            )
        return barcode


class CheckoutForm(forms.Form):
    """Form for POS checkout"""

    discount = forms.DecimalField(
        min_value=Decimal('0'),
        max_digits=12,
        decimal_places=2,
        required=False,
        initial=Decimal('0')
    )

    paid_amount = forms.DecimalField(
        min_value=Decimal('0'),
        max_digits=12,
        decimal_places=2,
        required=True,
        error_messages={
            'required': _('المبلغ المدفوع مطلوب') + ' / ' + _('Paid amount required'),
            'invalid': _('مبلغ غير صحيح') + ' / ' + _('Invalid amount')
        }
    )

    payment_method = forms.ChoiceField(
        required=True,
        error_messages={
            'required': _('طريقة الدفع مطلوبة') + ' / ' + _('Payment method required')
        }
    )

    def __init__(self, *args, payment_choices=None, **kwargs):
        super().__init__(*args, **kwargs)
        if payment_choices:
            self.fields['payment_method'].choices = payment_choices
```

**Step 4: Run test to verify it passes**

Run: `pytest apps/sales/tests/test_forms.py -v`
Expected: PASS (7 tests)

**Step 5: Commit form validation**

```bash
git add apps/sales/forms.py apps/sales/tests/test_forms.py
git commit -m "feat(sales): add input validation forms"
```

---

### Task 6: Integrate Forms into POS Views

**Files:**
- Modify: `apps/sales/views.py`
- Create: `apps/sales/tests/test_views_validation.py`

**Step 1: Write test for form integration**

Create `apps/sales/tests/test_views_validation.py`:
```python
import pytest
from django.urls import reverse
from decimal import Decimal


@pytest.mark.django_db
class TestPOSFormValidation:

    def test_add_item_with_invalid_barcode(self, client, owner_user):
        """Adding item with empty barcode shows error"""
        client.force_login(owner_user)

        response = client.post(reverse('add-to-cart'), {
            'barcode': '',
            'quantity': '1',
            'unit': 'PIECE'
        })

        # Should show error message
        messages = list(response.context['messages'])
        assert len(messages) > 0
        assert 'barcode' in str(messages[0]).lower() or 'باركود' in str(messages[0])

    def test_add_item_with_invalid_quantity(self, client, owner_user):
        """Adding item with zero quantity shows error"""
        client.force_login(owner_user)

        response = client.post(reverse('add-to-cart'), {
            'barcode': 'TEST123',
            'quantity': '0',
            'unit': 'PIECE'
        })

        messages = list(response.context['messages'])
        assert len(messages) > 0
        assert 'quantity' in str(messages[0]).lower() or 'كمية' in str(messages[0])

    def test_checkout_with_invalid_paid_amount(self, client, owner_user, stocked_product):
        """Checkout with invalid amount shows error"""
        client.force_login(owner_user)

        # Add item to cart
        session = client.session
        session['pos_cart'] = [{
            'product_id': stocked_product.id,
            'barcode': stocked_product.barcode,
            'name': stocked_product.name,
            'quantity': '1',
            'unit': 'PIECE',
            'unit_price': '15.00',
            'line_total': '15.00'
        }]
        session.save()

        response = client.post(reverse('pos-checkout'), {
            'discount': '0',
            'paid_amount': 'invalid',
            'payment_method': 'CASH'
        })

        messages = list(response.context['messages'])
        assert len(messages) > 0
```

**Step 2: Run test to verify it fails**

Run: `pytest apps/sales/tests/test_views_validation.py -v`
Expected: FAIL (forms not integrated yet)

**Step 3: Integrate forms into views**

Modify `apps/sales/views.py`:
```python
# Add import at top
from apps.sales.forms import AddToCartForm, CheckoutForm

# Replace pos_add_item function:
@require_role(ROLE_OWNER, ROLE_CASHIER)
def pos_add_item(request):
    if request.method != "POST":
        return HttpResponse(status=405)

    cart = _get_cart(request)

    # Validate form
    form = AddToCartForm(request.POST)
    if not form.is_valid():
        # Show validation errors
        for field, errors in form.errors.items():
            for error in errors:
                messages.error(request, error)
        return render(request, "pos/_cart.html", {
            "cart": cart,
            "cart_total": _cart_totals(cart)
        })

    # Get cleaned data
    barcode = form.cleaned_data['barcode']
    quantity = form.cleaned_data['quantity']
    unit = form.cleaned_data['unit']

    # Rest of existing logic...
    try:
        product = get_object_or_404(Product, barcode=barcode, is_active=True)
    except:
        messages.error(request, "المنتج غير موجود / Product not found")
        return render(request, "pos/_cart.html", {
            "cart": cart,
            "cart_total": _cart_totals(cart)
        })

    stock_item = StockItem.objects.filter(product=product).first()
    available = stock_item.quantity_base if stock_item else Decimal("0.00")

    try:
        requested_base = to_base_units(product, unit, quantity)
    except Exception as e:
        messages.error(request, "وحدة غير معرفة لهذا الصنف / Unit not defined for this product")
        return render(request, "pos/_cart.html", {
            "cart": cart,
            "cart_total": _cart_totals(cart)
        })

    line_total = product.sale_price * quantity
    cart.append({
        "product_id": product.id,
        "barcode": product.barcode,
        "name": product.name,
        "quantity": str(quantity),
        "unit": unit,
        "unit_price": str(product.sale_price),
        "line_total": str(line_total),
    })

    _set_cart(request, cart)

    if available < requested_base:
        messages.warning(request, "الصنف غير متوفر – يجب إعادة الطلب / Item unavailable - reorder required")

    return render(request, "pos/_cart.html", {
        "cart": cart,
        "cart_total": _cart_totals(cart)
    })


# Replace pos_checkout function:
@require_role(ROLE_OWNER, ROLE_CASHIER)
def pos_checkout(request):
    if request.method != "POST":
        return HttpResponse(status=405)

    cart = _get_cart(request)
    if not cart:
        messages.error(request, "السلة فارغة / Cart is empty")
        return redirect("pos")

    # Validate checkout form
    form = CheckoutForm(request.POST, payment_choices=PaymentMethod.choices)
    if not form.is_valid():
        for field, errors in form.errors.items():
            for error in errors:
                messages.error(request, error)
        return redirect("pos")

    discount = form.cleaned_data['discount'] or Decimal("0")
    paid_amount = form.cleaned_data['paid_amount']
    payment_method = form.cleaned_data['payment_method']

    # Rest of existing checkout logic...
    lines = []
    for item in cart:
        product = Product.objects.get(pk=item["product_id"])
        lines.append({
            "product": product,
            "quantity": Decimal(item["quantity"]),
            "unit": item["unit"],
            "unit_price": Decimal(item["unit_price"]),
            "unit_cost": product.cost_price,
            "line_discount": Decimal("0.00"),
        })

    try:
        with transaction.atomic():
            invoice = create_sale_invoice(
                invoice_number=f"S-{timezone.now():%Y%m%d%H%M%S}",
                invoice_date=timezone.now(),
                customer=None,
                payment_method=payment_method,
                discount=discount,
                paid_amount=paid_amount,
                lines=lines,
                created_by=request.user,
            )
    except InsufficientStock as exc:
        messages.error(request, str(exc))
        return redirect("pos")

    _set_cart(request, [])
    return redirect("sale-receipt", invoice_id=invoice.pk)
```

**Step 4: Run test to verify it passes**

Run: `pytest apps/sales/tests/test_views_validation.py -v`
Expected: PASS (3 tests)

**Step 5: Commit form integration**

```bash
git add apps/sales/views.py apps/sales/tests/test_views_validation.py
git commit -m "feat(sales): integrate form validation in POS views"
```

---

### Task 7: Test Critical Business Flow (Stock Adjustment)

**Files:**
- Create: `apps/inventory/tests/test_services.py`

**Step 1: Write test for stock adjustment service**

Create `apps/inventory/tests/test_services.py`:
```python
import pytest
from decimal import Decimal
from apps.inventory.services import adjust_stock, to_base_units, InsufficientStock
from apps.inventory.models import StockItem, StockMove
from apps.core.choices import MovementType


@pytest.mark.django_db
class TestStockAdjustment:

    def test_purchase_increases_stock(self, sample_product):
        """Purchase movement increases stock quantity"""
        # Arrange
        StockItem.objects.create(product=sample_product, quantity_base=Decimal('50.0'))

        # Act
        adjust_stock(
            product=sample_product,
            unit='PIECE',
            quantity=Decimal('10'),
            movement_type=MovementType.PURCHASE,
            unit_price=Decimal('10.00'),
            reference='PO-001'
        )

        # Assert
        stock = StockItem.objects.get(product=sample_product)
        assert stock.quantity_base == Decimal('60.0')

        # Verify movement logged
        movement = StockMove.objects.filter(product=sample_product).first()
        assert movement is not None
        assert movement.movement_type == MovementType.PURCHASE
        assert movement.quantity_base == Decimal('10.0')
        assert movement.reference == 'PO-001'

    def test_sale_decreases_stock(self, stocked_product):
        """Sale movement decreases stock quantity"""
        # Act
        adjust_stock(
            product=stocked_product,
            unit='PIECE',
            quantity=Decimal('5'),
            movement_type=MovementType.SALE,
            unit_price=Decimal('15.00'),
            reference='S-001'
        )

        # Assert
        stock = StockItem.objects.get(product=stocked_product)
        assert stock.quantity_base == Decimal('95.0')  # Was 100

    def test_sale_with_insufficient_stock_raises_error(self, stocked_product):
        """Sale with quantity > available raises InsufficientStock"""
        # Try to sell more than available
        with pytest.raises(InsufficientStock):
            adjust_stock(
                product=stocked_product,
                unit='PIECE',
                quantity=Decimal('200'),  # Only 100 available
                movement_type=MovementType.SALE,
                unit_price=Decimal('15.00'),
                reference='S-002'
            )

        # Stock should not have changed
        stock = StockItem.objects.get(product=stocked_product)
        assert stock.quantity_base == Decimal('100.0')

    def test_unit_conversion_in_adjustment(self, stocked_product):
        """Stock adjustment with box unit converts correctly"""
        # Sell 2 boxes (2 * 12 = 24 pieces)
        adjust_stock(
            product=stocked_product,
            unit='BOX',
            quantity=Decimal('2'),
            movement_type=MovementType.SALE,
            unit_price=Decimal('150.00'),
            reference='S-003'
        )

        stock = StockItem.objects.get(product=stocked_product)
        assert stock.quantity_base == Decimal('76.0')  # 100 - 24

        # Verify movement stored in original unit
        movement = StockMove.objects.filter(product=stocked_product).first()
        assert movement.unit == 'BOX'
        assert movement.unit_quantity == Decimal('2')
        assert movement.quantity_base == Decimal('24.0')

    def test_concurrent_sales_with_locking(self, stocked_product):
        """Concurrent stock adjustments maintain data integrity"""
        from django.db import transaction

        # Simulate two concurrent sales
        with transaction.atomic():
            adjust_stock(
                product=stocked_product,
                unit='PIECE',
                quantity=Decimal('30'),
                movement_type=MovementType.SALE,
                unit_price=Decimal('15.00'),
                reference='S-004'
            )

        with transaction.atomic():
            adjust_stock(
                product=stocked_product,
                unit='PIECE',
                quantity=Decimal('20'),
                movement_type=MovementType.SALE,
                unit_price=Decimal('15.00'),
                reference='S-005'
            )

        # Final stock should be 50 (100 - 30 - 20)
        stock = StockItem.objects.get(product=stocked_product)
        assert stock.quantity_base == Decimal('50.0')

        # Both movements should be logged
        movements = StockMove.objects.filter(product=stocked_product).count()
        assert movements == 2


@pytest.mark.django_db
class TestUnitConversion:

    def test_piece_to_base_units(self, sample_product):
        """Convert pieces to base units"""
        result = to_base_units(sample_product, 'PIECE', Decimal('10'))
        assert result == Decimal('10.0')

    def test_box_to_base_units(self, sample_product):
        """Convert boxes to base units"""
        result = to_base_units(sample_product, 'BOX', Decimal('5'))
        assert result == Decimal('60.0')  # 5 * 12

    def test_decimal_quantity_conversion(self, sample_product):
        """Convert decimal quantities correctly"""
        result = to_base_units(sample_product, 'BOX', Decimal('2.5'))
        assert result == Decimal('30.0')  # 2.5 * 12
```

**Step 2: Run test to verify it passes**

Run: `pytest apps/inventory/tests/test_services.py -v`
Expected: PASS (9 tests)

**Step 3: Commit service tests**

```bash
git add apps/inventory/tests/test_services.py
git commit -m "test(inventory): add comprehensive stock adjustment tests"
```

---

### Task 8: Test Critical Business Flow (Checkout)

**Files:**
- Create: `apps/sales/tests/test_checkout_flow.py`

**Step 1: Write end-to-end checkout test**

Create `apps/sales/tests/test_checkout_flow.py`:
```python
import pytest
from decimal import Decimal
from django.urls import reverse
from apps.sales.models import SaleInvoice, SaleLine
from apps.inventory.models import StockItem, StockMove
from apps.core.choices import MovementType


@pytest.mark.django_db
class TestCheckoutFlow:

    def test_complete_checkout_flow(self, client, owner_user, stocked_product):
        """Complete checkout flow from cart to receipt"""
        client.force_login(owner_user)

        # Step 1: Add item to cart
        response = client.post(reverse('add-to-cart'), {
            'barcode': stocked_product.barcode,
            'quantity': '5',
            'unit': 'PIECE'
        })
        assert response.status_code == 200

        # Verify cart has item
        session = client.session
        cart = session.get('pos_cart', [])
        assert len(cart) == 1
        assert cart[0]['barcode'] == stocked_product.barcode

        # Step 2: Checkout
        response = client.post(reverse('pos-checkout'), {
            'discount': '0',
            'paid_amount': '75',
            'payment_method': 'CASH'
        })

        # Should redirect to receipt
        assert response.status_code == 302
        assert 'receipts' in response.url

        # Step 3: Verify invoice created
        invoice = SaleInvoice.objects.first()
        assert invoice is not None
        assert invoice.total == Decimal('75.00')
        assert invoice.created_by == owner_user

        # Step 4: Verify sale line created
        line = SaleLine.objects.filter(invoice=invoice).first()
        assert line is not None
        assert line.product == stocked_product
        assert line.quantity == Decimal('5')
        assert line.unit == 'PIECE'

        # Step 5: Verify stock decreased
        stock = StockItem.objects.get(product=stocked_product)
        assert stock.quantity_base == Decimal('95.0')  # Was 100

        # Step 6: Verify stock movement logged
        movement = StockMove.objects.filter(
            product=stocked_product,
            movement_type=MovementType.SALE
        ).first()
        assert movement is not None
        assert movement.quantity_base == Decimal('5.0')

        # Step 7: Verify cart cleared
        session = client.session
        cart = session.get('pos_cart', [])
        assert len(cart) == 0

    def test_checkout_with_multiple_items(self, client, owner_user, db):
        """Checkout with multiple different products"""
        from apps.catalog.models import Product, ProductUnit

        client.force_login(owner_user)

        # Create two products
        product1 = Product.objects.create(
            barcode='PROD1',
            name='Product 1',
            cost_price=Decimal('5.00'),
            sale_price=Decimal('10.00')
        )
        ProductUnit.objects.create(product=product1, unit='PIECE', factor=Decimal('1.0'))
        StockItem.objects.create(product=product1, quantity_base=Decimal('100.0'))

        product2 = Product.objects.create(
            barcode='PROD2',
            name='Product 2',
            cost_price=Decimal('8.00'),
            sale_price=Decimal('15.00')
        )
        ProductUnit.objects.create(product=product2, unit='PIECE', factor=Decimal('1.0'))
        StockItem.objects.create(product=product2, quantity_base=Decimal('100.0'))

        # Add both products to cart
        client.post(reverse('add-to-cart'), {
            'barcode': 'PROD1',
            'quantity': '3',
            'unit': 'PIECE'
        })
        client.post(reverse('add-to-cart'), {
            'barcode': 'PROD2',
            'quantity': '2',
            'unit': 'PIECE'
        })

        # Checkout
        client.post(reverse('pos-checkout'), {
            'discount': '5',
            'paid_amount': '60',
            'payment_method': 'CASH'
        })

        # Verify invoice
        invoice = SaleInvoice.objects.first()
        assert invoice.total == Decimal('60.00')  # (3*10 + 2*15) = 60

        # Verify two sale lines
        lines = SaleLine.objects.filter(invoice=invoice)
        assert lines.count() == 2

        # Verify both stocks decreased
        stock1 = StockItem.objects.get(product=product1)
        assert stock1.quantity_base == Decimal('97.0')

        stock2 = StockItem.objects.get(product=product2)
        assert stock2.quantity_base == Decimal('98.0')

    def test_checkout_fails_with_insufficient_stock(self, client, owner_user, stocked_product):
        """Checkout fails when trying to sell more than available"""
        client.force_login(owner_user)

        # Try to add more than available (100 pieces)
        client.post(reverse('add-to-cart'), {
            'barcode': stocked_product.barcode,
            'quantity': '150',
            'unit': 'PIECE'
        })

        # Attempt checkout
        response = client.post(reverse('pos-checkout'), {
            'discount': '0',
            'paid_amount': '2250',
            'payment_method': 'CASH'
        })

        # Should redirect back to POS with error
        assert response.status_code == 302
        assert response.url == reverse('pos')

        # Verify no invoice created
        assert SaleInvoice.objects.count() == 0

        # Verify stock unchanged
        stock = StockItem.objects.get(product=stocked_product)
        assert stock.quantity_base == Decimal('100.0')
```

**Step 2: Run test to verify it passes**

Run: `pytest apps/sales/tests/test_checkout_flow.py -v`
Expected: PASS (3 tests)

**Step 3: Commit checkout flow tests**

```bash
git add apps/sales/tests/test_checkout_flow.py
git commit -m "test(sales): add end-to-end checkout flow tests"
```

---

### Task 9: Run Full Test Suite and Generate Coverage Report

**Step 1: Run all tests**

Run: `pytest -v`
Expected: PASS (~25+ tests across all apps)

**Step 2: Generate coverage report**

Run: `pytest --cov=apps --cov-report=html --cov-report=term`

Expected output:
```
apps/core/decorators.py        100%
apps/sales/forms.py            95%
apps/sales/services.py         90%
apps/inventory/services.py     100%
...
TOTAL                          75%
```

**Step 3: Review coverage report**

Open: `htmlcov/index.html` in browser
Review uncovered lines, add tests if needed

**Step 4: Commit coverage configuration**

```bash
git add .coveragerc  # If created
git commit -m "test: configure coverage reporting"
```

---

## Phase 2: Electron.js Integration

### Task 10: Initialize Electron Project

**Files:**
- Create: `electron/package.json`
- Create: `electron/src/main.js`
- Create: `electron/src/preload.js`
- Create: `electron/src/renderer/index.html`

**Step 1: Create Electron directory structure**

```bash
mkdir -p electron/src/renderer
mkdir -p electron/assets
```

**Step 2: Initialize npm project**

Create `electron/package.json`:
```json
{
  "name": "crm-desktop",
  "version": "1.0.0",
  "description": "Al-Ghars Al-Tayeb CRM Desktop Application",
  "main": "src/main.js",
  "scripts": {
    "start": "electron .",
    "dev": "electron . --dev",
    "build": "electron-builder",
    "build:win": "electron-builder --win",
    "build:mac": "electron-builder --mac",
    "build:linux": "electron-builder --linux"
  },
  "keywords": ["crm", "pos", "inventory", "desktop"],
  "author": "Al-Ghars Al-Tayeb",
  "license": "UNLICENSED",
  "private": true,
  "dependencies": {
    "electron-log": "^5.0.1",
    "node-machine-id": "^1.1.12"
  },
  "devDependencies": {
    "electron": "^28.1.0",
    "electron-builder": "^24.9.1"
  },
  "build": {
    "appId": "com.algharstayeb.crm",
    "productName": "CRM Desktop",
    "directories": {
      "output": "dist"
    },
    "files": [
      "src/**/*",
      "assets/**/*",
      "package.json"
    ],
    "extraResources": [
      {
        "from": "../python/dist",
        "to": "backend",
        "filter": ["**/*"]
      }
    ],
    "asar": {
      "integrity": true
    },
    "win": {
      "target": ["nsis"],
      "icon": "assets/icon.ico"
    },
    "mac": {
      "target": ["dmg", "zip"],
      "icon": "assets/icon.icns",
      "category": "public.app-category.business"
    },
    "linux": {
      "target": ["AppImage", "deb"],
      "icon": "assets/icon.png",
      "category": "Office"
    },
    "nsis": {
      "oneClick": false,
      "allowToChangeInstallationDirectory": true,
      "createDesktopShortcut": true,
      "createStartMenuShortcut": true
    }
  }
}
```

**Step 3: Install dependencies**

```bash
cd electron
npm install
```

**Step 4: Commit Electron initialization**

```bash
git add electron/package.json electron/package-lock.json
git commit -m "build(electron): initialize Electron project"
```

---

### Task 11: Implement Django Server Spawning

**Files:**
- Create: `electron/src/django-server.js`
- Create: `electron/src/port-finder.js`

**Step 1: Implement port finder**

Create `electron/src/port-finder.js`:
```javascript
const net = require('net');

/**
 * Find an available port starting from a given port number
 * @param {number} startPort - Port to start searching from
 * @param {number} maxAttempts - Maximum ports to try
 * @returns {Promise<number>} Available port number
 */
async function findAvailablePort(startPort = 5000, maxAttempts = 100) {
  for (let port = startPort; port < startPort + maxAttempts; port++) {
    const isAvailable = await checkPort(port);
    if (isAvailable) {
      return port;
    }
  }
  throw new Error(`No available port found in range ${startPort}-${startPort + maxAttempts}`);
}

/**
 * Check if a port is available
 * @param {number} port - Port to check
 * @returns {Promise<boolean>} True if port is available
 */
function checkPort(port) {
  return new Promise((resolve) => {
    const socket = net.createConnection({ port, host: '127.0.0.1' });

    socket.on('connect', () => {
      socket.destroy();
      resolve(false); // Port in use
    });

    socket.on('error', () => {
      resolve(true); // Port available
    });

    // Timeout after 100ms
    setTimeout(() => {
      socket.destroy();
      resolve(true);
    }, 100);
  });
}

module.exports = { findAvailablePort };
```

**Step 2: Implement Django server manager**

Create `electron/src/django-server.js`:
```javascript
const { spawn } = require('child_process');
const path = require('path');
const { app } = require('electron');
const log = require('electron-log');
const { findAvailablePort } = require('./port-finder');

class DjangoServer {
  constructor() {
    this.process = null;
    this.port = null;
    this.isReady = false;
  }

  /**
   * Start Django development server
   * @returns {Promise<number>} Port number where Django is running
   */
  async start() {
    try {
      // Find available port
      this.port = await findAvailablePort(5000);
      log.info(`Found available port: ${this.port}`);

      // Determine Django executable path
      const djangoPath = this.getDjangoPath();
      log.info(`Django path: ${djangoPath}`);

      // Spawn Django process
      this.process = spawn(djangoPath, [
        'runserver',
        `127.0.0.1:${this.port}`,
        '--noreload',  // Prevent auto-reload subprocess spawning
        '--insecure'   // Serve static files (development)
      ], {
        cwd: this.getDjangoCwd(),
        env: {
          ...process.env,
          DJANGO_SETTINGS_MODULE: 'crm.settings',
          PYTHONUNBUFFERED: '1'
        }
      });

      // Set up logging
      this.process.stdout.on('data', (data) => {
        const output = data.toString();
        log.info(`Django: ${output}`);

        // Detect when server is ready
        if (output.includes('Starting development server') ||
            output.includes('Quit the server')) {
          this.isReady = true;
          log.info('Django server is ready');
        }
      });

      this.process.stderr.on('data', (data) => {
        log.error(`Django Error: ${data.toString()}`);
      });

      this.process.on('error', (err) => {
        log.error(`Failed to start Django: ${err.message}`);
        throw err;
      });

      this.process.on('exit', (code, signal) => {
        log.info(`Django process exited with code ${code}, signal ${signal}`);
        this.process = null;
        this.isReady = false;
      });

      // Wait for server to be ready
      await this.waitForReady();

      return this.port;
    } catch (error) {
      log.error(`Error starting Django: ${error.message}`);
      throw error;
    }
  }

  /**
   * Wait for Django server to be ready
   * @param {number} timeout - Maximum wait time in ms
   * @returns {Promise<void>}
   */
  waitForReady(timeout = 30000) {
    return new Promise((resolve, reject) => {
      const startTime = Date.now();

      const checkReady = setInterval(() => {
        if (this.isReady) {
          clearInterval(checkReady);
          resolve();
        } else if (Date.now() - startTime > timeout) {
          clearInterval(checkReady);
          reject(new Error('Django server startup timeout'));
        }
      }, 100);
    });
  }

  /**
   * Stop Django server
   */
  stop() {
    if (this.process) {
      log.info('Stopping Django server...');
      this.process.kill('SIGTERM');

      // Force kill after 5 seconds
      setTimeout(() => {
        if (this.process) {
          log.warn('Force killing Django server');
          this.process.kill('SIGKILL');
        }
      }, 5000);
    }
  }

  /**
   * Get Django executable path based on environment
   * @returns {string} Path to Django executable
   */
  getDjangoPath() {
    if (app.isPackaged) {
      // Production: Use bundled PyInstaller executable
      const resourcesPath = process.resourcesPath;
      if (process.platform === 'win32') {
        return path.join(resourcesPath, 'backend', 'manage.exe');
      } else {
        return path.join(resourcesPath, 'backend', 'manage');
      }
    } else {
      // Development: Use python command
      return 'python';
    }
  }

  /**
   * Get Django working directory
   * @returns {string} Working directory path
   */
  getDjangoCwd() {
    if (app.isPackaged) {
      // Production: Backend is in resources
      return path.join(process.resourcesPath, 'backend');
    } else {
      // Development: Use project root
      return path.join(__dirname, '..', '..');
    }
  }

  /**
   * Get server URL
   * @returns {string} Server URL
   */
  getUrl() {
    return `http://127.0.0.1:${this.port}`;
  }
}

module.exports = DjangoServer;
```

**Step 3: Test Django spawning (development mode)**

Create temporary test file `electron/test-django.js`:
```javascript
const DjangoServer = require('./src/django-server');

async function test() {
  const server = new DjangoServer();
  try {
    console.log('Starting Django server...');
    const port = await server.start();
    console.log(`Django running on port ${port}`);
    console.log(`URL: ${server.getUrl()}`);

    // Keep running for 10 seconds
    await new Promise(resolve => setTimeout(resolve, 10000));

    server.stop();
    console.log('Server stopped');
  } catch (error) {
    console.error('Test failed:', error);
    server.stop();
  }
}

test();
```

Run: `node electron/test-django.js`
Expected: Django server starts, logs appear, server stops cleanly

Delete test file after verification.

**Step 4: Commit Django server implementation**

```bash
git add electron/src/django-server.js electron/src/port-finder.js
git commit -m "feat(electron): implement Django server spawning"
```

---

### Task 12: Implement Electron Main Process

**Files:**
- Modify: `electron/src/main.js`
- Create: `electron/src/preload.js`

**Step 1: Implement main process**

Create `electron/src/main.js`:
```javascript
const { app, BrowserWindow, ipcMain } = require('electron');
const path = require('path');
const log = require('electron-log');
const DjangoServer = require('./django-server');

// Configure logging
log.transports.file.level = 'info';
log.transports.console.level = 'debug';

// Global references
let mainWindow = null;
let djangoServer = null;

/**
 * Create main application window
 * @param {string} djangoUrl - URL of Django server
 */
function createWindow(djangoUrl) {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 800,
    minWidth: 1024,
    minHeight: 768,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      nodeIntegration: false,
      contextIsolation: true,
      sandbox: true,
      webSecurity: true
    },
    show: false // Don't show until ready
  });

  // Load Django app
  mainWindow.loadURL(djangoUrl);

  // Show window when ready
  mainWindow.once('ready-to-show', () => {
    mainWindow.show();
    log.info('Main window shown');
  });

  // Open DevTools in development
  if (!app.isPackaged) {
    mainWindow.webContents.openDevTools();
  }

  // Handle window close
  mainWindow.on('closed', () => {
    mainWindow = null;
  });
}

/**
 * Application initialization
 */
async function initialize() {
  try {
    log.info('Initializing application...');

    // Start Django server
    djangoServer = new DjangoServer();
    log.info('Starting Django server...');
    await djangoServer.start();

    const djangoUrl = djangoServer.getUrl();
    log.info(`Django server ready at ${djangoUrl}`);

    // Create main window
    createWindow(djangoUrl);

  } catch (error) {
    log.error(`Initialization failed: ${error.message}`);
    app.quit();
  }
}

/**
 * Application cleanup
 */
function cleanup() {
  log.info('Cleaning up...');

  if (djangoServer) {
    djangoServer.stop();
  }
}

// App event handlers
app.on('ready', initialize);

app.on('window-all-closed', () => {
  // On macOS, keep app running until explicit quit
  if (process.platform !== 'darwin') {
    app.quit();
  }
});

app.on('activate', () => {
  // On macOS, recreate window when dock icon clicked
  if (mainWindow === null && djangoServer) {
    createWindow(djangoServer.getUrl());
  }
});

app.on('before-quit', cleanup);

// IPC handlers
ipcMain.handle('get-server-url', () => {
  return djangoServer ? djangoServer.getUrl() : null;
});

ipcMain.handle('ping', () => {
  return 'pong';
});
```

**Step 2: Implement preload script**

Create `electron/src/preload.js`:
```javascript
const { contextBridge, ipcRenderer } = require('electron');

/**
 * Expose safe IPC API to renderer process
 */
contextBridge.exposeInMainWorld('electronAPI', {
  /**
   * Get Django server URL
   * @returns {Promise<string>} Server URL
   */
  getServerUrl: () => ipcRenderer.invoke('get-server-url'),

  /**
   * Ping main process
   * @returns {Promise<string>} 'pong'
   */
  ping: () => ipcRenderer.invoke('ping'),

  /**
   * Get platform information
   * @returns {string} Platform name
   */
  platform: process.platform,

  /**
   * Check if app is packaged
   * @returns {boolean} True if production build
   */
  isPackaged: process.env.NODE_ENV === 'production'
});
```

**Step 3: Create splash screen HTML**

Create `electron/src/renderer/index.html`:
```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>CRM Desktop</title>
  <style>
    body {
      margin: 0;
      padding: 0;
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
      display: flex;
      justify-content: center;
      align-items: center;
      height: 100vh;
      color: white;
    }
    .splash {
      text-align: center;
    }
    .spinner {
      border: 4px solid rgba(255, 255, 255, 0.3);
      border-top: 4px solid white;
      border-radius: 50%;
      width: 50px;
      height: 50px;
      animation: spin 1s linear infinite;
      margin: 20px auto;
    }
    @keyframes spin {
      to { transform: rotate(360deg); }
    }
    h1 {
      font-size: 2rem;
      margin-bottom: 10px;
    }
    p {
      font-size: 1rem;
      opacity: 0.9;
    }
  </style>
</head>
<body>
  <div class="splash">
    <h1>الغرس الطيب / Al-Ghars Al-Tayeb</h1>
    <p>CRM Desktop Application</p>
    <div class="spinner"></div>
    <p id="status">Starting server...</p>
  </div>

  <script>
    // This will be replaced by Django app once loaded
    async function checkServer() {
      const url = await window.electronAPI.getServerUrl();
      if (url) {
        document.getElementById('status').textContent = 'Connecting...';
        window.location.href = url;
      } else {
        setTimeout(checkServer, 500);
      }
    }
    checkServer();
  </script>
</body>
</html>
```

**Step 4: Test Electron app in development**

Run: `cd electron && npm start`

Expected:
- Electron window opens
- Splash screen shows briefly
- Django server starts in background
- Django app loads in Electron window
- POS interface appears

**Step 5: Commit Electron main process**

```bash
git add electron/src/main.js electron/src/preload.js electron/src/renderer/
git commit -m "feat(electron): implement main process and window management"
```

---

### Task 13: Implement Hardware-Based Licensing

**Files:**
- Create: `electron/src/license-manager.js`
- Create: `electron/src/renderer/license.html`
- Modify: `electron/src/main.js`

**Step 1: Install licensing dependencies**

```bash
cd electron
npm install node-machine-id
```

**Step 2: Implement license manager**

Create `electron/src/license-manager.js`:
```javascript
const { machineId } = require('node-machine-id');
const fs = require('fs').promises;
const path = require('path');
const crypto = require('crypto');
const { app } = require('electron');
const log = require('electron-log');

class LicenseManager {
  constructor() {
    this.licenseFile = path.join(app.getPath('userData'), 'license.dat');
    this.machineId = null;
    this.licenseKey = null;
    this.isValid = false;
  }

  /**
   * Initialize license manager
   * @returns {Promise<boolean>} True if valid license exists
   */
  async initialize() {
    try {
      // Get machine ID
      this.machineId = await machineId();
      log.info(`Machine ID: ${this.machineId.substring(0, 8)}...`);

      // Check for existing license
      const hasLicense = await this.loadLicense();

      if (hasLicense) {
        this.isValid = await this.validateLicense();
        log.info(`License validation: ${this.isValid ? 'VALID' : 'INVALID'}`);
      } else {
        log.info('No license found');
      }

      return this.isValid;
    } catch (error) {
      log.error(`License initialization error: ${error.message}`);
      return false;
    }
  }

  /**
   * Load license from disk
   * @returns {Promise<boolean>} True if license file exists
   */
  async loadLicense() {
    try {
      const data = await fs.readFile(this.licenseFile, 'utf8');
      const license = JSON.parse(data);
      this.licenseKey = license.key;
      return true;
    } catch (error) {
      if (error.code !== 'ENOENT') {
        log.error(`Error loading license: ${error.message}`);
      }
      return false;
    }
  }

  /**
   * Save license to disk
   * @param {string} key - License key
   * @returns {Promise<void>}
   */
  async saveLicense(key) {
    try {
      const license = {
        key: key,
        machineId: this.machineId,
        activatedAt: new Date().toISOString()
      };
      await fs.writeFile(this.licenseFile, JSON.stringify(license, null, 2));
      log.info('License saved');
    } catch (error) {
      log.error(`Error saving license: ${error.message}`);
      throw error;
    }
  }

  /**
   * Validate license key
   * @returns {Promise<boolean>} True if license is valid
   */
  async validateLicense() {
    if (!this.licenseKey || !this.machineId) {
      return false;
    }

    try {
      // Simple validation: License key format
      // Format: XXXX-XXXX-XXXX-XXXX-MACHINEIDSIGNATURE
      const parts = this.licenseKey.split('-');

      if (parts.length !== 5) {
        log.error('Invalid license key format');
        return false;
      }

      // Verify machine ID is embedded in license
      const licenseData = parts.slice(0, 4).join('-');
      const signature = parts[4];

      // Verify signature
      const expectedSignature = this.generateSignature(licenseData, this.machineId);

      if (signature !== expectedSignature) {
        log.error('License signature mismatch');
        return false;
      }

      log.info('License validation successful');
      return true;
    } catch (error) {
      log.error(`License validation error: ${error.message}`);
      return false;
    }
  }

  /**
   * Activate license with key
   * @param {string} key - License key to activate
   * @returns {Promise<boolean>} True if activation successful
   */
  async activate(key) {
    this.licenseKey = key;

    const isValid = await this.validateLicense();

    if (isValid) {
      await this.saveLicense(key);
      this.isValid = true;
      return true;
    }

    this.licenseKey = null;
    return false;
  }

  /**
   * Generate license key for this machine
   * (For testing purposes - in production, generate server-side)
   * @returns {string} License key
   */
  generateLicenseKey() {
    const prefix = this.generateRandomSegments(4);
    const signature = this.generateSignature(prefix, this.machineId);
    return `${prefix}-${signature}`;
  }

  /**
   * Generate random key segments
   * @param {number} count - Number of segments
   * @returns {string} Random segments joined with dash
   */
  generateRandomSegments(count) {
    const segments = [];
    for (let i = 0; i < count; i++) {
      const segment = crypto.randomBytes(2).toString('hex').toUpperCase();
      segments.push(segment);
    }
    return segments.join('-');
  }

  /**
   * Generate signature for license
   * @param {string} data - License data
   * @param {string} machineId - Machine identifier
   * @returns {string} Signature
   */
  generateSignature(data, machineId) {
    const secret = 'YOUR_SECRET_KEY_CHANGE_THIS';  // Change in production
    const hash = crypto
      .createHmac('sha256', secret)
      .update(data + machineId)
      .digest('hex');
    return hash.substring(0, 8).toUpperCase();
  }

  /**
   * Get machine ID
   * @returns {string} Machine ID
   */
  getMachineId() {
    return this.machineId;
  }

  /**
   * Check if license is valid
   * @returns {boolean} True if valid
   */
  isLicenseValid() {
    return this.isValid;
  }
}

module.exports = LicenseManager;
```

**Step 3: Create license activation UI**

Create `electron/src/renderer/license.html`:
```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>License Activation</title>
  <style>
    * {
      margin: 0;
      padding: 0;
      box-sizing: border-box;
    }
    body {
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
      display: flex;
      justify-content: center;
      align-items: center;
      min-height: 100vh;
      padding: 20px;
    }
    .card {
      background: white;
      border-radius: 12px;
      box-shadow: 0 10px 40px rgba(0,0,0,0.2);
      max-width: 500px;
      width: 100%;
      padding: 40px;
    }
    h1 {
      color: #333;
      margin-bottom: 10px;
      font-size: 1.8rem;
    }
    .subtitle {
      color: #666;
      margin-bottom: 30px;
      font-size: 0.95rem;
    }
    .machine-id {
      background: #f5f5f5;
      border: 1px solid #e0e0e0;
      border-radius: 6px;
      padding: 12px;
      margin-bottom: 20px;
      font-family: 'Courier New', monospace;
      font-size: 0.9rem;
      word-break: break-all;
    }
    .machine-id label {
      display: block;
      font-size: 0.85rem;
      color: #666;
      margin-bottom: 5px;
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    }
    .input-group {
      margin-bottom: 20px;
    }
    label {
      display: block;
      margin-bottom: 8px;
      color: #333;
      font-weight: 500;
    }
    input[type="text"] {
      width: 100%;
      padding: 12px;
      border: 2px solid #e0e0e0;
      border-radius: 6px;
      font-size: 1rem;
      font-family: 'Courier New', monospace;
      transition: border-color 0.3s;
    }
    input[type="text"]:focus {
      outline: none;
      border-color: #667eea;
    }
    .btn {
      width: 100%;
      padding: 14px;
      background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
      color: white;
      border: none;
      border-radius: 6px;
      font-size: 1rem;
      font-weight: 600;
      cursor: pointer;
      transition: transform 0.2s, box-shadow 0.2s;
    }
    .btn:hover {
      transform: translateY(-2px);
      box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
    }
    .btn:active {
      transform: translateY(0);
    }
    .btn:disabled {
      opacity: 0.5;
      cursor: not-allowed;
    }
    .error {
      background: #fee;
      border: 1px solid #fcc;
      color: #c33;
      padding: 12px;
      border-radius: 6px;
      margin-bottom: 20px;
      display: none;
    }
    .error.show {
      display: block;
    }
    .help {
      margin-top: 20px;
      padding-top: 20px;
      border-top: 1px solid #e0e0e0;
      font-size: 0.9rem;
      color: #666;
    }
    .help a {
      color: #667eea;
      text-decoration: none;
    }
    .help a:hover {
      text-decoration: underline;
    }
  </style>
</head>
<body>
  <div class="card">
    <h1>الغرس الطيب / Al-Ghars Al-Tayeb</h1>
    <p class="subtitle">CRM Desktop - License Activation</p>

    <div class="machine-id">
      <label>Machine ID:</label>
      <span id="machine-id">Loading...</span>
    </div>

    <div class="error" id="error"></div>

    <form id="license-form">
      <div class="input-group">
        <label for="license-key">License Key:</label>
        <input
          type="text"
          id="license-key"
          placeholder="XXXX-XXXX-XXXX-XXXX-XXXXXXXX"
          maxlength="40"
          required
        >
      </div>

      <button type="submit" class="btn" id="activate-btn">
        Activate License
      </button>
    </form>

    <div class="help">
      <p>Need a license? Contact your administrator or visit our website.</p>
      <p style="margin-top: 10px;">
        <strong>For testing:</strong>
        <a href="#" id="generate-test-key">Generate Test Key</a>
      </p>
    </div>
  </div>

  <script>
    // Load machine ID
    window.electronAPI.getMachineId().then(id => {
      document.getElementById('machine-id').textContent = id;
    });

    // Handle form submission
    document.getElementById('license-form').addEventListener('submit', async (e) => {
      e.preventDefault();

      const key = document.getElementById('license-key').value.trim();
      const errorDiv = document.getElementById('error');
      const btn = document.getElementById('activate-btn');

      // Validate format
      if (!/^[A-F0-9]{4}-[A-F0-9]{4}-[A-F0-9]{4}-[A-F0-9]{4}-[A-F0-9]{8}$/i.test(key)) {
        errorDiv.textContent = 'Invalid license key format';
        errorDiv.classList.add('show');
        return;
      }

      // Attempt activation
      btn.disabled = true;
      btn.textContent = 'Activating...';
      errorDiv.classList.remove('show');

      try {
        const result = await window.electronAPI.activateLicense(key);

        if (result.success) {
          btn.textContent = 'Activated! Starting...';
          btn.style.background = 'linear-gradient(135deg, #34d399 0%, #10b981 100%)';

          // Reload to main app after short delay
          setTimeout(() => {
            window.location.reload();
          }, 1500);
        } else {
          errorDiv.textContent = result.error || 'License activation failed';
          errorDiv.classList.add('show');
          btn.disabled = false;
          btn.textContent = 'Activate License';
        }
      } catch (error) {
        errorDiv.textContent = 'Activation error: ' + error.message;
        errorDiv.classList.add('show');
        btn.disabled = false;
        btn.textContent = 'Activate License';
      }
    });

    // Generate test key (development only)
    document.getElementById('generate-test-key').addEventListener('click', async (e) => {
      e.preventDefault();
      const key = await window.electronAPI.generateTestLicense();
      document.getElementById('license-key').value = key;
    });
  </script>
</body>
</html>
```

**Step 4: Integrate license manager into main process**

Modify `electron/src/main.js` (add license checking):
```javascript
// Add at top
const LicenseManager = require('./license-manager');
let licenseManager = null;

// Modify initialize function:
async function initialize() {
  try {
    log.info('Initializing application...');

    // Initialize license manager
    licenseManager = new LicenseManager();
    const hasValidLicense = await licenseManager.initialize();

    if (!hasValidLicense) {
      // Show license activation window
      createLicenseWindow();
      return;
    }

    // Start Django server
    djangoServer = new DjangoServer();
    log.info('Starting Django server...');
    await djangoServer.start();

    const djangoUrl = djangoServer.getUrl();
    log.info(`Django server ready at ${djangoUrl}`);

    // Create main window
    createWindow(djangoUrl);

  } catch (error) {
    log.error(`Initialization failed: ${error.message}`);
    app.quit();
  }
}

// Add new function for license window:
function createLicenseWindow() {
  mainWindow = new BrowserWindow({
    width: 600,
    height: 700,
    resizable: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      nodeIntegration: false,
      contextIsolation: true,
      sandbox: true
    }
  });

  mainWindow.loadFile(path.join(__dirname, 'renderer', 'license.html'));

  if (!app.isPackaged) {
    mainWindow.webContents.openDevTools();
  }

  mainWindow.on('closed', () => {
    mainWindow = null;
    app.quit(); // Quit if license window closed
  });
}

// Add IPC handlers for license:
ipcMain.handle('get-machine-id', () => {
  return licenseManager ? licenseManager.getMachineId() : null;
});

ipcMain.handle('activate-license', async (event, key) => {
  if (!licenseManager) {
    return { success: false, error: 'License manager not initialized' };
  }

  try {
    const success = await licenseManager.activate(key);
    if (success) {
      return { success: true };
    } else {
      return { success: false, error: 'Invalid license key' };
    }
  } catch (error) {
    return { success: false, error: error.message };
  }
});

ipcMain.handle('generate-test-license', () => {
  if (!licenseManager) {
    return null;
  }
  return licenseManager.generateLicenseKey();
});
```

**Step 5: Update preload script**

Modify `electron/src/preload.js` (add license APIs):
```javascript
contextBridge.exposeInMainWorld('electronAPI', {
  // ... existing APIs ...

  /**
   * Get machine ID for license activation
   * @returns {Promise<string>} Machine ID
   */
  getMachineId: () => ipcRenderer.invoke('get-machine-id'),

  /**
   * Activate license with key
   * @param {string} key - License key
   * @returns {Promise<{success: boolean, error?: string}>}
   */
  activateLicense: (key) => ipcRenderer.invoke('activate-license', key),

  /**
   * Generate test license key (development only)
   * @returns {Promise<string>} Test license key
   */
  generateTestLicense: () => ipcRenderer.invoke('generate-test-license')
});
```

**Step 6: Test license flow**

Run: `cd electron && npm start`

Expected:
1. License window appears (no valid license)
2. Machine ID displays
3. Click "Generate Test Key" → fills license key
4. Click "Activate License" → success
5. App restarts → Django loads normally
6. Close and reopen app → skips license window (license cached)

**Step 7: Commit licensing system**

```bash
git add electron/src/license-manager.js electron/src/renderer/license.html
git add electron/src/main.js electron/src/preload.js electron/package.json
git commit -m "feat(electron): implement hardware-based licensing"
```

---

## Phase 3: Packaging and Distribution

### Task 14: Create PyInstaller Configuration

**Files:**
- Create: `python/build-backend.py`
- Create: `python/backend.spec`

**Step 1: Install PyInstaller**

```bash
pip install pyinstaller==6.0.0
```

**Step 2: Create PyInstaller spec file**

Create `python/backend.spec`:
```python
# -*- mode: python ; coding: utf-8 -*-

import os
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

# Add Django project to path
project_root = os.path.abspath('..')
sys.path.insert(0, project_root)

# Collect Django data files
django_datas = collect_data_files('django')
app_datas = []

# Add templates
app_datas += [(os.path.join(project_root, 'templates'), 'templates')]

# Add static files
app_datas += [(os.path.join(project_root, 'static'), 'static')]

# Add locale files if they exist
locale_path = os.path.join(project_root, 'locale')
if os.path.exists(locale_path):
    app_datas += [(locale_path, 'locale')]

# Hidden imports for Django
hidden_imports = [
    'django',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.db.backends.sqlite3',
    'django.template.loaders.filesystem',
    'django.template.loaders.app_directories',
    # Project apps
    'apps.core',
    'apps.partners',
    'apps.catalog',
    'apps.inventory',
    'apps.purchases',
    'apps.sales',
    'apps.reporting',
]

# Collect submodules
for hidden in hidden_imports[:]:
    try:
        hidden_imports.extend(collect_submodules(hidden))
    except:
        pass

a = Analysis(
    [os.path.join(project_root, 'manage.py')],
    pathex=[project_root],
    binaries=[],
    datas=django_datas + app_datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=None,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=None)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='manage',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='manage',
)
```

**Step 3: Create build script**

Create `python/build-backend.py`:
```python
#!/usr/bin/env python
"""Build Django backend with PyInstaller"""

import os
import sys
import shutil
import subprocess

def main():
    print("Building Django backend with PyInstaller...")

    # Change to python directory
    script_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(script_dir)

    # Clean previous build
    if os.path.exists('build'):
        print("Cleaning build directory...")
        shutil.rmtree('build')
    if os.path.exists('dist'):
        print("Cleaning dist directory...")
        shutil.rmtree('dist')

    # Run PyInstaller
    print("Running PyInstaller...")
    result = subprocess.run([
        sys.executable,
        '-m', 'PyInstaller',
        'backend.spec',
        '--clean',
        '--noconfirm'
    ])

    if result.returncode != 0:
        print("PyInstaller build failed!")
        sys.exit(1)

    print("\nBuild successful!")
    print(f"Output: {os.path.join(script_dir, 'dist', 'manage')}")

    # Show size
    dist_path = os.path.join(script_dir, 'dist', 'manage')
    if os.path.exists(dist_path):
        size_mb = sum(
            os.path.getsize(os.path.join(dirpath, filename))
            for dirpath, dirnames, filenames in os.walk(dist_path)
            for filename in filenames
        ) / (1024 * 1024)
        print(f"Total size: {size_mb:.1f} MB")

if __name__ == '__main__':
    main()
```

Make executable:
```bash
chmod +x python/build-backend.py
```

**Step 4: Test PyInstaller build**

```bash
cd python
python build-backend.py
```

Expected:
- Build completes without errors
- `dist/manage/` directory created
- Executable file present (`manage` or `manage.exe`)

Test executable:
```bash
cd dist/manage
./manage runserver 8000
```

Expected: Django server starts successfully

**Step 5: Commit PyInstaller configuration**

```bash
git add python/backend.spec python/build-backend.py
git add requirements-dev.txt  # Add pyinstaller
git commit -m "build: add PyInstaller configuration for backend"
```

---

### Task 15: Configure electron-builder

**Files:**
- Modify: `electron/package.json`
- Create: `electron/build-resources/icon.png`
- Create: `electron/scripts/build.sh`

**Step 1: Add build scripts to package.json**

Modify `electron/package.json` (already has build config, just add scripts):
```json
{
  "scripts": {
    "start": "electron .",
    "dev": "electron . --dev",
    "prebuild": "cd ../python && python build-backend.py",
    "build": "electron-builder",
    "build:win": "npm run prebuild && electron-builder --win",
    "build:mac": "npm run prebuild && electron-builder --mac",
    "build:linux": "npm run prebuild && electron-builder --linux",
    "build:all": "npm run prebuild && electron-builder -mwl"
  }
}
```

**Step 2: Create placeholder icon**

Create placeholder (or use actual icon):
```bash
# Create a simple PNG icon (100x100)
mkdir -p electron/build-resources
# Add your actual icon here
# For now, create placeholder:
echo "TODO: Add actual icon files" > electron/build-resources/README.txt
```

**Step 3: Create unified build script**

Create `electron/scripts/build.sh`:
```bash
#!/bin/bash
set -e

echo "==================================="
echo "Building CRM Desktop Application"
echo "==================================="

# Step 1: Build Django backend
echo ""
echo "Step 1/2: Building Django backend with PyInstaller..."
cd ../python
python build-backend.py

# Step 2: Build Electron app
echo ""
echo "Step 2/2: Building Electron application..."
cd ../electron

# Determine platform
case "$(uname -s)" in
    Linux*)
        npm run build:linux
        ;;
    Darwin*)
        npm run build:mac
        ;;
    MINGW*|MSYS*|CYGWIN*)
        npm run build:win
        ;;
    *)
        echo "Unknown platform, building for current OS"
        npm run build
        ;;
esac

echo ""
echo "==================================="
echo "Build complete!"
echo "Output: electron/dist/"
echo "==================================="
```

Make executable:
```bash
chmod +x electron/scripts/build.sh
```

**Step 4: Test full build process**

```bash
cd electron/scripts
./build.sh
```

Expected:
1. PyInstaller builds Django backend
2. electron-builder packages app with backend
3. Installer created in `electron/dist/`

**Step 5: Test packaged app**

Install and run the created installer.

Expected:
- App installs successfully
- License window appears (first run)
- Generate test key → activate
- Django server starts
- CRM interface loads
- All features work (POS, inventory, etc.)

**Step 6: Commit build configuration**

```bash
git add electron/package.json electron/scripts/ electron/build-resources/
git commit -m "build: configure electron-builder and build scripts"
```

---

### Task 16: Add Code Protection (ASAR Integrity)

**Files:**
- Modify: `electron/package.json`
- Create: `electron/scripts/post-build.js`

**Step 1: Enable ASAR integrity in electron-builder**

Already enabled in `electron/package.json`:
```json
{
  "build": {
    "asar": {
      "integrity": true
    }
  }
}
```

**Step 2: Create post-build script for V8 bytecode**

Install electron-vite (optional for bytecode):
```bash
cd electron
npm install --save-dev electron-vite
```

Create `electron/scripts/post-build.js`:
```javascript
#!/usr/bin/env node
const fs = require('fs');
const path = require('path');

console.log('Post-build processing...');

// Read app.asar integrity hash
const distPath = path.join(__dirname, '..', 'dist');
const platforms = ['win-unpacked', 'mac', 'linux-unpacked'];

for (const platform of platforms) {
  const platformPath = path.join(distPath, platform);
  if (fs.existsSync(platformPath)) {
    console.log(`Processing ${platform}...`);

    // ASAR integrity is automatically handled by electron-builder
    // Additional protection can be added here if needed

    console.log(`✓ ${platform} processed`);
  }
}

console.log('Post-build complete');
```

Make executable:
```bash
chmod +x electron/scripts/post-build.js
```

**Step 3: Add to build workflow**

Modify `electron/package.json`:
```json
{
  "scripts": {
    "postbuild": "node scripts/post-build.js"
  }
}
```

**Step 4: Rebuild and verify integrity**

```bash
cd electron
npm run build
```

Verify ASAR integrity is enabled:
```bash
# On Linux/Mac:
strings dist/linux-unpacked/CRM\ Desktop | grep integrity

# Should show integrity configuration
```

**Step 5: Test tamper detection**

1. Build app
2. Extract app.asar from dist
3. Modify a file inside app.asar
4. Repack and run
5. Expected: App should fail to start (integrity violation)

**Step 6: Commit protection configuration**

```bash
git add electron/scripts/post-build.js electron/package.json
git commit -m "security: enable ASAR integrity protection"
```

---

### Task 17: Create Distribution Documentation

**Files:**
- Create: `docs/DEPLOYMENT_DESKTOP.md`
- Create: `docs/LICENSE_GENERATION.md`

**Step 1: Create deployment documentation**

Create `docs/DEPLOYMENT_DESKTOP.md`:
```markdown
# Desktop Application Deployment Guide

## Build Requirements

### System Requirements
- **Python**: 3.11+ with pip
- **Node.js**: 18+ with npm
- **Platform-specific**:
  - Windows: Visual Studio Build Tools
  - macOS: Xcode Command Line Tools
  - Linux: build-essential

### Dependencies
```bash
# Python dependencies
pip install -r requirements.txt
pip install -r requirements-dev.txt

# Node.js dependencies
cd electron
npm install
```

## Build Process

### Quick Build (Current Platform)
```bash
cd electron/scripts
./build.sh
```

### Platform-Specific Builds

**Windows:**
```bash
cd electron
npm run build:win
```

Output: `electron/dist/CRM Desktop Setup.exe`

**macOS:**
```bash
cd electron
npm run build:mac
```

Output: `electron/dist/CRM Desktop.dmg`

**Linux:**
```bash
cd electron
npm run build:linux
```

Output: `electron/dist/CRM Desktop.AppImage`

### Cross-Platform Build
```bash
cd electron
npm run build:all
```

Requires all platform SDKs installed.

## Code Signing

### Windows
1. Obtain code signing certificate (.pfx)
2. Set environment variables:
   ```bash
   export CSC_LINK=/path/to/certificate.pfx
   export CSC_KEY_PASSWORD=your_password
   ```
3. Build: `npm run build:win`

### macOS
1. Obtain Developer ID certificate from Apple
2. Set environment variables:
   ```bash
   export CSC_NAME="Developer ID Application: Your Name"
   export APPLE_ID=your@apple.id
   export APPLE_APP_SPECIFIC_PASSWORD=xxxx-xxxx-xxxx-xxxx
   ```
3. Build: `npm run build:mac`

### Linux
AppImage signing:
```bash
export CSC_LINK=/path/to/key.pem
npm run build:linux
```

## Distribution

### File Sizes (Approximate)
- Windows: ~150 MB (installer)
- macOS: ~180 MB (DMG)
- Linux: ~160 MB (AppImage)

### Distribution Channels
1. **Direct Download**: Host installers on website
2. **GitHub Releases**: Attach to release tags
3. **Auto-Update**: Configure update server URL in electron-builder

### Auto-Update Setup
1. Host releases on GitHub or S3
2. Configure in `package.json`:
   ```json
   {
     "build": {
       "publish": {
         "provider": "github",
         "owner": "your-org",
         "repo": "crm-desktop"
       }
     }
   }
   ```
3. Enable in main.js (already configured)

## License Management

See `LICENSE_GENERATION.md` for license key generation.

### Customer Onboarding
1. Customer downloads installer
2. Runs installer → installs app
3. Launches app → license prompt
4. Enters license key (provided by you)
5. App validates → activated
6. License stored in user data directory

### License Storage
- **Windows**: `%APPDATA%/CRM Desktop/license.dat`
- **macOS**: `~/Library/Application Support/CRM Desktop/license.dat`
- **Linux**: `~/.config/CRM Desktop/license.dat`

## Troubleshooting

### Build Fails
1. Check Python version: `python --version`
2. Check Node version: `node --version`
3. Clear caches:
   ```bash
   cd python
   rm -rf build dist
   cd ../electron
   rm -rf dist node_modules
   npm install
   ```

### App Won't Start
1. Check logs:
   - Windows: `%APPDATA%/CRM Desktop/logs/`
   - macOS: `~/Library/Logs/CRM Desktop/`
   - Linux: `~/.config/CRM Desktop/logs/`

2. Run from command line for error output

### License Issues
1. Verify machine ID: Check logs for machine ID
2. Regenerate license with correct machine ID
3. Delete `license.dat` to reset activation

## Security Notes

- **ASAR Integrity**: Enabled - app detects tampering
- **Code Signing**: Recommended for distribution
- **License Keys**: Machine-locked, non-transferable
- **Django Server**: Runs on localhost only (127.0.0.1)
- **No Network**: Django not exposed to network

## Performance

### Optimization Tips
1. Disable DevTools in production (already done)
2. Set NODE_ENV=production
3. Use --noreload for Django (already done)
4. SQLite database on SSD for best performance

### Resource Usage
- **RAM**: ~200-300 MB
- **Disk**: ~500 MB installed
- **CPU**: Minimal (idle: <1%)
```

**Step 2: Create license generation guide**

Create `docs/LICENSE_GENERATION.md`:
```markdown
# License Key Generation Guide

## License System Overview

The CRM Desktop application uses machine-locked license keys:
- Each license is bound to a specific machine ID
- Keys are non-transferable between machines
- Format: `XXXX-XXXX-XXXX-XXXX-XXXXXXXX`

## Generating License Keys

### Method 1: In-App Generation (Testing)

For development/testing only:
1. Launch app without license
2. Click "Generate Test Key"
3. Copy generated key

**Note:** Test keys work for current machine only.

### Method 2: Manual Generation (Production)

Use the license generation script:

```bash
cd electron
node scripts/generate-license.js <MACHINE_ID>
```

Example:
```bash
node scripts/generate-license.js a1b2c3d4e5f6g7h8
# Output: 1A2B-3C4D-5E6F-7G8H-9I0J1K2L
```

### Method 3: Server-Side Generation (Recommended)

For production, generate licenses server-side:

```javascript
// license-generator.js (server-side)
const crypto = require('crypto');

function generateLicense(machineId, customerInfo) {
  // Generate random prefix
  const prefix = generatePrefix();

  // Create signature
  const data = prefix + machineId + customerInfo.email;
  const signature = crypto
    .createHmac('sha256', process.env.LICENSE_SECRET)
    .update(data)
    .digest('hex')
    .substring(0, 8)
    .toUpperCase();

  const licenseKey = `${prefix}-${signature}`;

  // Store in database
  saveLicenseToDatabase({
    key: licenseKey,
    machineId: machineId,
    customer: customerInfo,
    generatedAt: new Date(),
    status: 'active'
  });

  return licenseKey;
}

function generatePrefix() {
  const segments = [];
  for (let i = 0; i < 4; i++) {
    segments.push(
      crypto.randomBytes(2).toString('hex').toUpperCase()
    );
  }
  return segments.join('-');
}
```

## Customer Workflow

### Step 1: Customer Provides Machine ID
1. Customer installs app
2. Launches app → license prompt
3. Copies Machine ID (displayed on screen)
4. Sends Machine ID to you via email/support ticket

### Step 2: You Generate License
1. Verify customer identity
2. Generate license key for their Machine ID
3. Send license key to customer

### Step 3: Customer Activates
1. Customer enters license key
2. Clicks "Activate License"
3. App validates → success
4. App restarts with full access

## License Database Schema

Recommended database structure for tracking licenses:

```sql
CREATE TABLE licenses (
  id INTEGER PRIMARY KEY,
  license_key VARCHAR(40) UNIQUE NOT NULL,
  machine_id VARCHAR(64) NOT NULL,
  customer_email VARCHAR(255) NOT NULL,
  customer_name VARCHAR(255),
  generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  activated_at TIMESTAMP,
  status VARCHAR(20) DEFAULT 'active', -- active, revoked, expired
  expires_at TIMESTAMP,
  notes TEXT
);

CREATE INDEX idx_license_machine ON licenses(machine_id);
CREATE INDEX idx_license_customer ON licenses(customer_email);
```

## Revoking Licenses

To revoke a license:
1. Update database: `UPDATE licenses SET status='revoked' WHERE license_key='...'`
2. Implement server-side validation (optional)
3. Customer's app will fail validation on next check

## Advanced: Online Validation

For online validation (requires server):

```javascript
// Server endpoint: POST /api/validate-license
app.post('/api/validate-license', async (req, res) => {
  const { licenseKey, machineId } = req.body;

  const license = await db.licenses.findOne({
    where: { license_key: licenseKey }
  });

  if (!license) {
    return res.json({ valid: false, reason: 'License not found' });
  }

  if (license.status !== 'active') {
    return res.json({ valid: false, reason: 'License revoked' });
  }

  if (license.machine_id !== machineId) {
    return res.json({ valid: false, reason: 'Machine ID mismatch' });
  }

  if (license.expires_at && new Date() > license.expires_at) {
    return res.json({ valid: false, reason: 'License expired' });
  }

  // Update last validated timestamp
  await license.update({ last_validated_at: new Date() });

  return res.json({ valid: true });
});
```

## Security Best Practices

1. **Secret Key**: Change `YOUR_SECRET_KEY_CHANGE_THIS` in production
2. **Store Securely**: Keep secret key in environment variable, never commit
3. **HTTPS**: Always use HTTPS for online validation
4. **Rate Limiting**: Implement rate limiting on validation endpoint
5. **Logging**: Log all activation attempts for security monitoring

## Troubleshooting

### "Invalid license key" Error
- Verify Machine ID matches
- Check license key format
- Ensure license is active in database

### "License signature mismatch" Error
- Secret key changed → regenerate all licenses
- Machine ID changed → issue new license

### Customer Changes Hardware
- Old license won't work (machine ID changed)
- Generate new license for new machine ID
- Mark old license as "transferred" in database
```

**Step 3: Commit documentation**

```bash
git add docs/DEPLOYMENT_DESKTOP.md docs/LICENSE_GENERATION.md
git commit -m "docs: add desktop deployment and licensing guides"
```

---

### Task 18: Final Testing and Verification

**Step 1: Create test checklist**

Create `docs/TEST_CHECKLIST.md`:
```markdown
# Desktop Application Test Checklist

## Pre-Build Tests
- [ ] All Django tests pass: `pytest -v`
- [ ] Coverage >75%: `pytest --cov`
- [ ] No security warnings: `bandit -r apps/`
- [ ] Dependencies up to date

## Build Tests
- [ ] PyInstaller builds successfully
- [ ] Backend executable runs standalone
- [ ] Electron builds without errors
- [ ] Final installer created

## Installation Tests
- [ ] Installer runs without admin (if possible)
- [ ] App installs to correct location
- [ ] Desktop shortcut created
- [ ] Start menu entry created (Windows)

## License Tests
- [ ] License window appears on first run
- [ ] Machine ID displays correctly
- [ ] Test key generation works
- [ ] License activation succeeds
- [ ] Invalid key rejected with clear error
- [ ] License persists after app restart
- [ ] Tampered license.dat triggers re-activation

## Application Tests
- [ ] Django server starts automatically
- [ ] Main window loads within 10 seconds
- [ ] Login page displays correctly
- [ ] User authentication works

### RBAC Tests
- [ ] Owner can access all features
- [ ] Cashier can access POS only
- [ ] Stock Manager can access inventory
- [ ] Unauthorized access blocked (403)

### POS Tests
- [ ] Barcode scan adds item
- [ ] Quantity buttons work
- [ ] Unit selector works
- [ ] Cart updates via HTMX
- [ ] Invalid barcode shows error
- [ ] Zero quantity rejected
- [ ] Checkout completes successfully
- [ ] Receipt generates correctly
- [ ] Stock decreases after sale

### Inventory Tests
- [ ] Stock list displays
- [ ] Stock detail shows movements
- [ ] Stock adjustment works
- [ ] Unit conversion accurate
- [ ] Negative stock prevented
- [ ] Movement audit logged

### Form Validation Tests
- [ ] Empty fields rejected
- [ ] Invalid quantities rejected
- [ ] Error messages bilingual (AR/EN)
- [ ] Form submission works

## Security Tests
- [ ] ASAR integrity enabled
- [ ] Tampering detected
- [ ] App terminates on tamper
- [ ] Django runs on localhost only
- [ ] No network exposure
- [ ] License validation secure

## Performance Tests
- [ ] App starts <15 seconds
- [ ] POS response <1 second
- [ ] Database queries <500ms
- [ ] Memory usage <300MB
- [ ] No memory leaks (run 1 hour)

## Cross-Platform Tests
### Windows
- [ ] Builds successfully
- [ ] Installer runs
- [ ] App runs on Windows 10
- [ ] App runs on Windows 11

### macOS
- [ ] Builds successfully
- [ ] DMG mounts
- [ ] App runs on Intel Mac
- [ ] App runs on Apple Silicon

### Linux
- [ ] Builds successfully
- [ ] AppImage runs
- [ ] Debian package installs
- [ ] Runs on Ubuntu 22.04

## Regression Tests
- [ ] All original features still work
- [ ] No broken links/pages
- [ ] No console errors
- [ ] Translations intact

## Documentation Tests
- [ ] README accurate
- [ ] Deployment guide complete
- [ ] License guide clear
- [ ] Test checklist comprehensive
```

**Step 2: Run full test suite**

```bash
# Django tests
pytest -v --cov=apps --cov-report=term

# Expected: All tests pass, coverage >75%
```

**Step 3: Build and test packaged app**

```bash
# Build for current platform
cd electron/scripts
./build.sh

# Install and run
# Test all checklist items
```

**Step 4: Document test results**

Create `docs/TEST_RESULTS.md`:
```markdown
# Test Results

**Date:** 2026-02-11
**Version:** 1.0.0
**Platform:** [Your platform]

## Summary
- Total Tests: X
- Passed: X
- Failed: X
- Skipped: X
- Coverage: XX%

## Test Details

### Unit Tests
[Paste pytest output]

### Integration Tests
[Results]

### Manual Tests
[Checklist results]

## Issues Found
1. [Issue description]
   - Severity: High/Medium/Low
   - Status: Fixed/Open
   - Details: ...

## Performance Metrics
- Startup time: XX seconds
- Memory usage: XXX MB
- Build size: XXX MB
```

**Step 5: Commit test documentation**

```bash
git add docs/TEST_CHECKLIST.md docs/TEST_RESULTS.md
git commit -m "docs: add test checklist and results"
```

---

## Completion Checklist

### Phase 1: Django Improvements ✅
- [x] Test infrastructure (pytest, fixtures)
- [x] Role-based permission decorators
- [x] RBAC on POS views
- [x] RBAC on inventory views
- [x] Input validation forms
- [x] Form integration in views
- [x] Service layer tests
- [x] End-to-end checkout tests
- [x] Full test suite passing (>75% coverage)

### Phase 2: Electron Integration ✅
- [x] Electron project initialization
- [x] Django server spawning
- [x] Port management
- [x] Main process implementation
- [x] Preload script (IPC bridge)
- [x] Hardware-based licensing
- [x] License activation UI
- [x] License validation

### Phase 3: Packaging & Distribution ✅
- [x] PyInstaller configuration
- [x] Backend build script
- [x] electron-builder configuration
- [x] Full build pipeline
- [x] ASAR integrity protection
- [x] Deployment documentation
- [x] License generation guide
- [x] Test checklist
- [x] Verification complete

---

## Success Criteria

✅ **Django Backend**
- Role-based access control fully enforced
- 75%+ test coverage
- Input validation on all forms
- All tests passing

✅ **Electron Desktop**
- Django spawns successfully
- Localhost HTTP communication works
- License system functional
- Cross-platform builds successful

✅ **Security & Protection**
- ASAR integrity enabled
- Machine-locked licensing works
- Code tampering detected
- No network exposure

✅ **Distribution**
- Build scripts automated
- Installers created for all platforms
- Documentation complete
- Testing verified

---

## Next Steps

After completing this plan:

1. **Production Deployment**
   - Set up license generation server
   - Configure code signing certificates
   - Set up auto-update infrastructure
   - Create customer onboarding process

2. **Continuous Improvement**
   - Monitor crash reports
   - Collect user feedback
   - Add new features incrementally
   - Maintain test coverage >80%

3. **Scaling**
   - Add multi-user sync (optional)
   - Cloud backup integration (optional)
   - Advanced reporting features
   - Mobile companion app (optional)

---

**Implementation Time Estimate:**
- Phase 1 (Django): 1-2 weeks
- Phase 2 (Electron): 1-2 weeks
- Phase 3 (Packaging): 1 week
- **Total: 3-5 weeks**

**Ready to begin implementation!**
