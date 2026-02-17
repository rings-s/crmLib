# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**Al-Ghars Al-Tayeb CRM** - An **Arabic-only** Django 6.0 retail management system for Saudi Arabia with Point of Sale, inventory management, purchasing, and sales tracking. Built for speed with HTMX, modern Tailwind CSS v4 UI, and transactional data integrity.

**Store Name**: الغرس الطيب (Al-Ghars Al-Tayeb)
**Tech Stack**: Django 6.0, Tailwind CSS v4 (CDN), HTMX 1.9.12, SQLite/PostgreSQL
**Language**: Arabic (RTL) only - No English content
**Client**: Saudi Arabia market

## System Architecture

### Core Design Principles

1. **Arabic-Only**: All UI, models, and content hardcoded in Arabic (no translation system)
2. **Transactional Inventory**: All stock movements are atomic with database transactions
3. **Base Unit Storage**: Stock stored in smallest unit (pieces), converted on display via ProductUnit
4. **Immutable Audit Trail**: StockMove records are append-only for complete history
5. **HTMX-Powered POS**: Real-time cart updates without page reloads for fast cashier workflow
6. **Professional UI**: Modern design system with component library, dark mode, and thermal receipt printing

### Application Structure

```
apps/
├── core/           # Shared utilities, choices, permissions
├── catalog/        # Products, barcodes, unit conversions (ProductUnit)
├── inventory/      # Stock balances (StockItem), movements (StockMove), services
├── purchases/      # Supplier invoices, purchase lines, stock inflow
├── sales/          # POS, customer invoices, sale lines, receipts, stock outflow
├── partners/       # Suppliers and Customers with credit balances
└── reporting/      # Monthly/yearly aggregation and analytics
```

**App Responsibilities**:

- **catalog**: Product master data, barcode management, unit conversion factors (1 box = 12 pieces)
- **inventory**: Stock balance truth source, transactional adjustment services
- **purchases**: Supplier purchasing workflow, increases inventory
- **sales**: Point of Sale session cart, invoice generation, decreases inventory
- **partners**: Customer/Supplier records with credit balances
- **reporting**: Read-only analytics and aggregations
- **core**: Payment methods, unit types, movement types, role management

### Database Schema (Key Models)

**Product → ProductUnit (1:many)**
- Product: barcode, name, sale_price, cost_price, reorder_level
- ProductUnit: unit (piece/box/dozen/carton), factor (conversion multiplier)

**Product → StockItem (1:1)**
- StockItem: quantity_base (stored in smallest unit)

**Product → StockMove (1:many)**
- StockMove: movement_type, quantity_base, unit, unit_quantity, unit_price, reference
- Immutable audit log of all inventory changes

**SaleInvoice → SaleLine (1:many)**
- SaleInvoice: invoice_number, invoice_date, customer, payment_method, total, balance
- SaleLine: product, quantity, unit, unit_price, line_total

**PurchaseInvoice → PurchaseLine (1:many)**
- Similar structure to sales, for supplier purchases

### Critical Services

**`apps.inventory.services.adjust_stock()`**
```python
def adjust_stock(product, unit: str, quantity: Decimal, movement_type: str,
                 unit_price=None, reference="")
```
- Converts to base units via ProductUnit.factor
- Validates sufficient stock for sales/returns
- Updates StockItem.quantity_base atomically
- Creates immutable StockMove audit record
- Raises `InsufficientStock` if negative stock would occur

**`apps.inventory.services.to_base_units()`**
```python
def to_base_units(product, unit: str, quantity: Decimal) -> Decimal
```
- Looks up conversion factor from ProductUnit
- Returns quantity in base units (pieces)

## Development Commands

### Setup & Migration

```bash
# Initial setup
python manage.py migrate
python manage.py seed_roles              # Create permission groups

# Create superuser
python manage.py createsuperuser
```

### Running the Development Server

```bash
# SQLite (default)
python manage.py runserver

# PostgreSQL (set environment variables)
USE_POSTGRES=1 POSTGRES_DB=crm POSTGRES_USER=crm POSTGRES_PASSWORD=secret python manage.py runserver
```

### Common Operations

```bash
# Make migrations after model changes
python manage.py makemigrations
python manage.py migrate

# Create new app
python manage.py startapp apps/newapp

# Django shell with ORM access
python manage.py shell

# Collect static files (for production)
python manage.py collectstatic
```

## Arabic-Only Implementation

### Model Fields (No Translation System)

**All models use hardcoded Arabic strings:**
```python
# CORRECT - Direct Arabic strings
class Product(models.Model):
    name = models.CharField(
        verbose_name="الاسم",
        help_text="اسم المنتج"
    )

# WRONG - Do not use translation system
from django.utils.translation import gettext_lazy as _
verbose_name=_("Name")  # Don't do this!
```

### Templates (Arabic-Only)

**All templates are Arabic-only with no conditionals:**
```django
{# CORRECT - Direct Arabic content #}
<html lang="ar" dir="rtl">
<h1>نقطة البيع</h1>
<button>إضافة للسلة</button>

{# WRONG - Don't use language conditionals #}
{% if LANGUAGE_CODE == 'ar' %}  {# Don't do this! #}
```

### Settings Configuration

```python
LANGUAGE_CODE = 'ar'
TIME_ZONE = 'Asia/Riyadh'
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "pos"
LOGOUT_REDIRECT_URL = "login"

# Cache control for development (prevents browser caching)
# Added to base.html meta tags
```

## UI Architecture & Design System

### Component Library (`templates/components/`)

**Reusable Arabic components:**
- `buttons.html`: 6 variants (primary, secondary, success, danger, ghost, link), 5 sizes
- `cards.html`: 4 variants (default, elevated, bordered, stat)
- `forms.html`: All input types with validation states, help text, required indicators
- `badges.html`: Status badges with color coding and dot indicators
- `alerts.html`: 4 types (success, warning, error, info) with dismissible functionality
- `tables.html`: Sortable headers, hover states, empty states, loading skeletons
- `filters.html`: Advanced filter panel with search, status, date range, price filters
- `navigation.html`: Main navigation with dropdowns and mobile menu

### Design System

**Color Palette** (Tailwind CSS):
- **POS**: Amber/Orange (`amber-500`, `orange-600`) - warm, transactional
- **Inventory**: Blue/Indigo (`blue-600`, `indigo-700`) - cool, analytical
- **Admin**: Green (`emerald-600`) for actions, Blue (`blue-600`) for selections
- **Status**: Green (in stock), Yellow (low stock), Red (out of stock/errors)
- **Neutral**: Slate (`slate-50` to `slate-900`) for backgrounds and text

**Typography**:
- **UI Font**: Fira Sans (professional, readable Arabic support)
- **Monospace**: Fira Code (for barcodes, prices, quantities, data fields)
- **Hierarchy**: `text-2xl` (headings), `text-lg` (subheadings), `text-base` (body)

**Dark Mode**:
- Full support via Tailwind's `dark:` variant
- Custom CSS custom variant: `@custom-variant dark (&:where(.dark, .dark *))`
- Toggle stored in localStorage
- Theme initialization script prevents FOUC (Flash of Unstyled Content)

### JavaScript Patterns (HTMX Integration)

**IMPORTANT: Wrap all inline scripts to prevent re-execution:**
```javascript
// CORRECT - Wrapped in IIFE with guard
<script>
(function() {
  if (window.myFeatureInitialized) return;
  window.myFeatureInitialized = true;

  // Your code here
})();
</script>

// WRONG - Global scope causes "already declared" errors
<script>
const toggle = document.getElementById('...');  // Don't do this!
</script>
```

**Functions called from HTML must be exposed to window:**
```javascript
// Expose functions for onclick handlers
window.handleSearchInput = function(value) { ... };
window.clearAllFilters = function() { ... };
```

### Static Files Structure

```
static/
└── css/
    └── admin/
        ├── base.css                 # Admin toolbar, search, filters, pagination
        ├── tables.css               # Data tables with sorting
        ├── forms.css                # Form inputs and validation
        └── dashboard.css            # Dashboard stat cards and timeline
```

## Key Workflows

### Point of Sale (POS) Flow

1. User accesses `/` (redirects to POS if authenticated)
2. Session cart stored in `request.session['cart']`
3. Barcode scan triggers HTMX `hx-post` to add item
4. Cart updates dynamically via `_cart.html` partial
5. Checkout creates SaleInvoice + SaleLines
6. `adjust_stock()` decreases inventory transactionally
7. Receipt rendered at `/receipts/<id>/` (80mm or 58mm)
8. Auto-print via JavaScript `window.print()`

**POS Keyboard Shortcuts:**
- **F9**: Quick checkout
- **ESC**: Focus barcode input and clear value

### Inventory Adjustment

1. Navigate to `/inventory/stock/<id>/adjust/`
2. Select adjustment type: Add Stock, Remove Stock, or Physical Count
3. Enter quantity with unit (piece/box/dozen/carton)
4. Quick buttons: [1] [5] [10] [25] [50] [100]
5. Select reason (Purchase, Sale, Damage, Loss, Transfer, Count)
6. Preview shows before/after quantities
7. Submit creates StockMove and updates StockItem atomically
8. Low stock warning if below reorder_level

## Code Patterns & Conventions

### Transaction Safety

```python
from django.db import transaction

with transaction.atomic():
    stock_item, _ = StockItem.objects.select_for_update().get_or_create(product=product)
    # Perform calculations
    StockItem.objects.filter(pk=stock_item.pk).update(quantity_base=new_qty)
    StockMove.objects.create(...)
```

**Always use**:
- `select_for_update()` for row-level locking on StockItem
- `transaction.atomic()` for multi-step operations
- Explicit `filter().update()` instead of `save()` to avoid race conditions

### Unit Conversion Pattern

```python
# Convert user input to base units before storage
quantity_base = to_base_units(product, unit="box", quantity=5)  # Returns 60 if factor=12

# Convert base units to display unit
display_quantity = stock_item.quantity_base / product_unit.factor
```

### HTMX Cart Updates

```django
{# POS template #}
<form hx-post="{% url 'add_to_cart' %}"
      hx-target="#cart-container"
      hx-swap="innerHTML">
    <input name="barcode" autofocus>
    <button type="submit">إضافة</button>
</form>

<div id="cart-container">
    {% include 'pos/_cart.html' %}
</div>
```

### Component Usage

```django
{# Load components #}
{% include 'components/buttons.html' %}
{% include 'components/cards.html' %}

{# Use button component #}
<button class="btn btn-primary btn-md">
    حفظ التغييرات
</button>

{# Use stat card #}
<div class="stat-card primary">
    <div class="stat-card-icon">
        <svg>...</svg>
    </div>
    <div class="stat-card-label">مبيعات اليوم</div>
    <div class="stat-card-value">{{ today_sales_count }}</div>
</div>
```

### Filter Component Usage

```django
{# Include filters with Arabic placeholders #}
{% include 'components/filters.html' with
   search_placeholder="ابحث عن منتج أو باركود..."
   show_status_filter=True
   show_date_filter=False
   show_category_filter=True
%}
```

## File Organization

### Templates Structure

```
templates/
├── base/
│   └── base.html                    # Root template with navbar, dark mode, FOUC prevention
├── admin/
│   ├── base.html                    # Admin base with preloaded CSS
│   ├── index.html                   # Custom dashboard (Arabic)
│   ├── change_list.html             # Enhanced table list view
│   ├── change_form.html             # Enhanced edit/add form
│   └── inventory/stockitem/
│       └── change_form.html         # Stock item with movements timeline
├── components/
│   ├── buttons.html                 # Reusable button variants
│   ├── cards.html                   # Card layouts
│   ├── forms.html                   # Form input components
│   ├── badges.html                  # Status badges
│   ├── alerts.html                  # Alert messages
│   ├── tables.html                  # Table styling guide
│   ├── filters.html                 # Advanced filter panel (Arabic)
│   └── navigation.html              # Main navigation (Arabic)
├── pos/
│   ├── pos.html                     # Split-screen POS interface
│   └── _cart.html                   # HTMX partial for cart updates
├── receipts/
│   ├── receipt_80mm.html            # Thermal receipt (wide)
│   └── receipt_58mm.html            # Thermal receipt (narrow)
├── inventory/
│   ├── stock_list.html              # Product stock list with filters
│   ├── stock_detail.html            # Stock details with conversions
│   └── stock_adjust.html            # Stock adjustment form
└── registration/
    └── login.html                   # Login page (Arabic)
```

## User Roles & Permissions

Created via `python manage.py seed_roles`:

- **Owner**: Full access to all features
- **Cashier**: POS and sales operations only
- **Stock Manager**: Product and inventory management
- **Accountant**: Read-only reports and analytics

## Important Configuration

**Settings** (`crm/settings.py`):
- `LANGUAGE_CODE = 'ar'` - Arabic only
- `TIME_ZONE = 'Asia/Riyadh'` - Saudi Arabia timezone
- `LOGIN_URL = "login"`
- `LOGIN_REDIRECT_URL = "pos"` - Redirect to POS after login
- `LOGOUT_REDIRECT_URL = "login"` - Redirect to login after logout
- Database: SQLite by default, PostgreSQL via `USE_POSTGRES=1`

**URL Structure** (`crm/urls.py`):
```python
urlpatterns = [
    path('admin/', admin_site.urls),           # Custom admin site
    path('accounts/', include('django.contrib.auth.urls')),
    path('inventory/', include('apps.inventory.urls')),
    path('', include('apps.sales.urls')),      # POS at root
]
```

## Common Issues & Solutions

### JavaScript Errors (HTMX)

**Problem**: "Identifier has already been declared" errors
**Solution**: Wrap scripts in IIFE with initialization guard (see JavaScript Patterns above)

### CSS Not Loading (FOUC)

**Problem**: Page shows unstyled content briefly
**Solution**: Base template includes FOUC prevention (already implemented):
- Critical CSS hides content until Tailwind loads
- Tailwind detection script with 1-second fallback
- Cache control headers prevent stale cached scripts

### Browser Caching Issues

**Problem**: Changes not appearing after server restart
**Solution**: Hard refresh browser
- Windows/Linux: `Ctrl + Shift + R` or `Ctrl + F5`
- Mac: `Cmd + Shift + R`
- Or: Open DevTools → Right-click refresh → "Empty Cache and Hard Reload"

### StockMove Not Creating

**Problem**: Inventory not updating after transaction
**Solutions**:
- Check transaction is committed (use `transaction.atomic()`)
- Verify `adjust_stock()` is called, not manual StockItem update
- Ensure ProductUnit exists for the specified unit

### HTMX Not Updating Cart

**Problem**: Cart doesn't update after adding item
**Solutions**:
- Verify `hx-target` and `hx-swap` attributes are correct
- Check CSRF token is included in form
- Inspect browser console for errors
- Ensure `_cart.html` partial renders correctly

## Production Deployment

Key points for production:

1. Set `DEBUG = False` in production
2. Configure `ALLOWED_HOSTS`
3. Use PostgreSQL instead of SQLite (`USE_POSTGRES=1`)
4. Set strong `SECRET_KEY` environment variable
5. Run `python manage.py collectstatic`
6. Use gunicorn or similar WSGI server
7. Configure nginx for static files and reverse proxy
8. Set up automated backups for database
9. Remove cache control meta tags from base.html (development only)
