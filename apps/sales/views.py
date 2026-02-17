import decimal
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db import transaction
from django.db.models import F
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.catalog.models import Product
from apps.core.choices import PaymentMethod, UnitType, ROLE_OWNER, ROLE_CASHIER
from apps.core.decorators import require_role
from apps.inventory.models import StockItem
from apps.inventory.services import InsufficientStock, to_base_units
from apps.sales.services import create_sale_invoice
from apps.sales.models import SaleInvoice
from apps.sales.forms import POSAddItemForm, POSCheckoutForm


SESSION_KEY = "pos_cart"


def _get_cart(request):
    return request.session.get(SESSION_KEY, [])


def _set_cart(request, cart):
    request.session[SESSION_KEY] = cart
    request.session.modified = True


def _cart_totals(cart):
    total = Decimal("0.00")
    for item in cart:
        total += Decimal(item["line_total"])
    return total


@require_role(ROLE_OWNER, ROLE_CASHIER)
def pos_view(request):
    cart = _get_cart(request)
    context = {
        "cart": cart,
        "cart_total": _cart_totals(cart),
        "payment_methods": PaymentMethod.choices,
        "unit_choices": UnitType.choices,
    }
    return render(request, "pos/pos.html", context)


@require_role(ROLE_OWNER, ROLE_CASHIER)
def pos_add_item(request):
    if request.method != "POST":
        return HttpResponse(status=405)

    form = POSAddItemForm(request.POST)
    cart = _get_cart(request)

    if not form.is_valid():
        # Display form errors as messages
        for field, errors in form.errors.items():
            for error in errors:
                messages.error(request, error)
        return render(request, "pos/_cart.html", {"cart": cart, "cart_total": _cart_totals(cart)})

    # Get validated data
    barcode = form.cleaned_data['barcode']
    quantity = form.cleaned_data['quantity']
    unit = form.cleaned_data['unit']

    product = get_object_or_404(Product, barcode=barcode, is_active=True)
    cart = _get_cart(request)
    stock_item = StockItem.objects.filter(product=product).first()
    available = stock_item.quantity_base if stock_item else Decimal("0.00")
    try:
        requested_base = to_base_units(product, unit, quantity)
    except Exception:
        messages.error(request, "وحدة غير معرفة لهذا الصنف")
        return render(request, "pos/_cart.html", {"cart": cart, "cart_total": _cart_totals(cart)})

    line_total = product.sale_price * quantity
    cart.append(
        {
            "product_id": product.id,
            "barcode": product.barcode,
            "name": product.name,
            "quantity": str(quantity),
            "unit": unit,
            "unit_price": str(product.sale_price),
            "line_total": str(line_total),
        }
    )

    _set_cart(request, cart)

    if available < requested_base:
        messages.warning(request, "الصنف غير متوفر – يجب إعادة الطلب")

    context = {"cart": cart, "cart_total": _cart_totals(cart)}
    return render(request, "pos/_cart.html", context)


@require_role(ROLE_OWNER, ROLE_CASHIER)
def pos_clear(request):
    _set_cart(request, [])
    from django.http import HttpResponseBadRequest
    if request.headers.get('HX-Request'):
        return render(request, "pos/_cart.html", {"cart": [], "cart_total": Decimal("0.00")})
    return redirect("pos")


@require_role(ROLE_OWNER, ROLE_CASHIER)
def pos_remove_item(request, index: int):
    cart = _get_cart(request)
    if 0 <= index < len(cart):
        cart.pop(index)
        _set_cart(request, cart)
    
    if request.headers.get('HX-Request'):
        return render(request, "pos/_cart.html", {"cart": cart, "cart_total": _cart_totals(cart)})
    return redirect("pos")


@require_role(ROLE_OWNER, ROLE_CASHIER)
def pos_update_item(request, index: int):
    from django.http import JsonResponse
    
    if request.method != "POST":
        return JsonResponse({"error": "الطريقة غير مسموحة"}, status=405)
    
    cart = _get_cart(request)
    if not (0 <= index < len(cart)):
        return JsonResponse({"error": "العنصر غير موجود"}, status=404)
    
    try:
        quantity = Decimal(request.POST.get("quantity", "0"))
        if quantity <= 0:
            cart.pop(index)
        else:
            unit = cart[index]["unit"]
            product = Product.objects.get(pk=cart[index]["product_id"])
            
            line_total = product.sale_price * quantity
            cart[index]["quantity"] = str(quantity)
            cart[index]["line_total"] = str(line_total)
        
        _set_cart(request, cart)
        
        if request.headers.get('HX-Request'):
            return render(request, "pos/_cart.html", {"cart": cart, "cart_total": _cart_totals(cart)})
        
        return JsonResponse({"success": True, "cart_total": str(_cart_totals(cart))})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)


@require_role(ROLE_OWNER, ROLE_CASHIER)
def pos_checkout(request):
    if request.method != "POST":
        return HttpResponse(status=405)

    cart = _get_cart(request)
    if not cart:
        messages.error(request, "السلة فارغة")
        return redirect("pos")

    cart_total = _cart_totals(cart)
    form = POSCheckoutForm(request.POST, cart_total=cart_total)

    if not form.is_valid():
        # Display form errors as messages
        for field, errors in form.errors.items():
            for error in errors:
                messages.error(request, error)
        return redirect("pos")

    # Get validated data
    discount = form.cleaned_data['discount'] or Decimal('0.00')
    paid_amount = form.cleaned_data['paid_amount']
    payment_method = form.cleaned_data['payment_method']

    lines = []
    for item in cart:
        product = Product.objects.get(pk=item["product_id"])
        lines.append(
            {
                "product": product,
                "quantity": Decimal(item["quantity"]),
                "unit": item["unit"],
                "unit_price": Decimal(item["unit_price"]),
                "unit_cost": product.cost_price,
                "line_discount": Decimal("0.00"),
            }
        )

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


@require_role(ROLE_OWNER, ROLE_CASHIER)
def sale_receipt(request, invoice_id: int):
    invoice = get_object_or_404(SaleInvoice, pk=invoice_id)
    template_name = request.GET.get("paper", "80mm")
    if template_name == "58mm":
        template = "receipts/receipt_58mm.html"
    else:
        template = "receipts/receipt_80mm.html"

    context = {
        "invoice": invoice,
        "store_name": "الغرس الطيب",
    }
    return render(request, template, context)


@require_role(ROLE_OWNER, ROLE_CASHIER)
def invoice_list(request):
    """
    Sales invoice list view with advanced search and filtering
    Optimized with select_related to prevent N+1 queries
    """
    invoices = SaleInvoice.objects.select_related(
        'customer',
        'created_by'
    ).order_by('-invoice_date')

    # Search functionality
    search_query = request.GET.get('q', '')
    if search_query:
        invoices = invoices.filter(invoice_number__icontains=search_query)

    # Date filtering
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')
    if date_from:
        invoices = invoices.filter(invoice_date__gte=date_from)
    if date_to:
        invoices = invoices.filter(invoice_date__lte=date_to)

    # Payment method filter
    payment_method = request.GET.get('payment_method', '')
    if payment_method:
        invoices = invoices.filter(payment_method=payment_method)

    # Amount range filters
    amount_min = request.GET.get('amount_min', '')
    amount_max = request.GET.get('amount_max', '')

    if amount_min:
        try:
            invoices = invoices.filter(total__gte=Decimal(amount_min))
        except (ValueError, decimal.InvalidOperation):
            pass  # Ignore invalid input

    if amount_max:
        try:
            invoices = invoices.filter(total__lte=Decimal(amount_max))
        except (ValueError, decimal.InvalidOperation):
            pass  # Ignore invalid input

    # Payment status filter (paid/unpaid/partial)
    payment_status = request.GET.get('payment_status', '')
    if payment_status == 'paid':
        invoices = invoices.filter(balance=0)
    elif payment_status == 'unpaid':
        invoices = invoices.filter(balance__gt=0, balance=F('total'))
    elif payment_status == 'partial':
        invoices = invoices.filter(balance__gt=0, balance__lt=F('total'))

    # Configurable page size: default 50, max 200
    page_size = min(int(request.GET.get('per_page', 50)), 200)
    paginator = Paginator(invoices, page_size)
    page = request.GET.get('page')

    try:
        page_obj = paginator.page(page)
    except PageNotAnInteger:
        # If page is not an integer, deliver first page
        page_obj = paginator.page(1)
    except EmptyPage:
        # If page is out of range, deliver last page
        page_obj = paginator.page(paginator.num_pages)

    context = {
        'invoices': page_obj,
        'page_obj': page_obj,
        'search_query': search_query,
        'date_from': date_from,
        'date_to': date_to,
        'payment_method': payment_method,
        'amount_min': amount_min,
        'amount_max': amount_max,
        'payment_status': payment_status,
        'payment_methods': PaymentMethod.choices,
        'total_count': paginator.count,
        'page_size': page_size,
    }

    return render(request, 'sales/invoice_list.html', context)


@require_role(ROLE_OWNER, ROLE_CASHIER)
def invoice_detail(request, invoice_id: int):
    """
    Sales invoice detail view
    """
    invoice = get_object_or_404(
        SaleInvoice.objects.select_related('customer', 'created_by').prefetch_related('lines__product'),
        pk=invoice_id
    )

    context = {
        'invoice': invoice,
    }

    return render(request, 'sales/invoice_detail.html', context)
