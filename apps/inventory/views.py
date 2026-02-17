from decimal import Decimal

from django.contrib import messages
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render


from apps.catalog.models import Product, ProductUnit
from apps.core.choices import MovementType, UnitType, ROLE_OWNER, ROLE_STOCK_MANAGER
from apps.core.decorators import require_role
from apps.inventory.models import StockItem, StockMove
from apps.inventory.services import InsufficientStock, InvalidUnit, adjust_stock, to_base_units


@require_role(ROLE_OWNER, ROLE_STOCK_MANAGER)
def stock_list(request):
    """List all stock items with search/filter"""
    search_query = request.GET.get("q", "")
    status_filter = request.GET.get("status", "all")

    # Get all products with their stock information
    products = Product.objects.select_related("stock").prefetch_related("units").filter(is_active=True)

    # Apply search filter
    if search_query:
        products = products.filter(name__icontains=search_query) | products.filter(
            barcode__icontains=search_query
        )

    # Calculate stock status for each product
    stock_data = []
    for product in products:
        try:
            stock_item = product.stock
            quantity = stock_item.quantity_base
        except StockItem.DoesNotExist:
            quantity = Decimal("0.0000")

        # Determine stock status
        if quantity <= 0:
            status = "out"
        elif quantity <= product.reorder_level:
            status = "low"
        else:
            status = "ok"

        # Apply status filter
        if status_filter != "all" and status != status_filter:
            continue

        # Get unit conversions
        units_info = []
        for unit in product.units.all():
            if unit.factor > 0:
                unit_quantity = quantity / unit.factor
                units_info.append(
                    {
                        "unit": unit.unit,
                        "quantity": unit_quantity,
                        "factor": unit.factor,
                    }
                )

        stock_data.append(
            {
                "product": product,
                "quantity_base": quantity,
                "status": status,
                "units_info": units_info,
            }
        )

    # Configurable page size: default 50, max 200
    page_size = min(int(request.GET.get('per_page', 50)), 200)
    paginator = Paginator(stock_data, page_size)
    page = request.GET.get('page')

    try:
        page_obj = paginator.page(page)
    except PageNotAnInteger:
        page_obj = paginator.page(1)
    except EmptyPage:
        page_obj = paginator.page(paginator.num_pages)

    context = {
        "stock_data": page_obj,
        "page_obj": page_obj,
        "search_query": search_query,
        "status_filter": status_filter,
        "total_count": paginator.count,
        "page_size": page_size,
    }
    return render(request, "inventory/stock_list.html", context)


@require_role(ROLE_OWNER, ROLE_STOCK_MANAGER)
def stock_detail(request, pk):
    """Detailed view of single stock item"""
    product = get_object_or_404(Product, pk=pk)

    # Get or create stock item
    try:
        stock_item = product.stock
        quantity_base = stock_item.quantity_base
    except StockItem.DoesNotExist:
        quantity_base = Decimal("0.0000")

    # Determine stock status
    if quantity_base <= 0:
        status = "out"
    elif quantity_base <= product.reorder_level:
        status = "low"
    else:
        status = "ok"

    # Get unit conversions
    units_info = []
    for unit in product.units.all():
        if unit.factor > 0:
            unit_quantity = quantity_base / unit.factor
            units_info.append(
                {
                    "unit": unit.unit,
                    "quantity": unit_quantity,
                    "factor": unit.factor,
                }
            )

    # Get recent movements (last 20)
    recent_movements = product.moves.all()[:20]

    context = {
        "product": product,
        "quantity_base": quantity_base,
        "status": status,
        "units_info": units_info,
        "recent_movements": recent_movements,
        "reorder_level": product.reorder_level,
    }
    return render(request, "inventory/stock_detail.html", context)


@require_role(ROLE_OWNER, ROLE_STOCK_MANAGER)
def stock_adjust(request, pk):
    """Stock adjustment form"""
    product = get_object_or_404(Product, pk=pk)

    # Get or create stock item
    try:
        stock_item = product.stock
        current_quantity = stock_item.quantity_base
    except StockItem.DoesNotExist:
        current_quantity = Decimal("0.0000")

    # Get available units for this product
    available_units = list(product.units.values_list("unit", flat=True))
    if not available_units:
        available_units = [product.base_unit]

    if request.method == "POST":
        unit = request.POST.get("unit")
        quantity_str = request.POST.get("quantity", "0")
        adjustment_type = request.POST.get("adjustment_type")
        reason = request.POST.get("reason", "")
        notes = request.POST.get("notes", "")

        try:
            quantity = Decimal(quantity_str)
        except (ValueError, TypeError):
            messages.error(request, "كمية غير صالحة")
            return redirect("stock-adjust", pk=pk)

        if quantity <= 0:
            messages.error(request, "الكمية يجب أن تكون أكبر من الصفر")
            return redirect("stock-adjust", pk=pk)

        # Determine movement type based on adjustment type
        if adjustment_type == "add":
            movement_type = MovementType.PURCHASE
        elif adjustment_type == "remove":
            movement_type = MovementType.ADJUSTMENT
            quantity = -quantity  # Make it negative for removal
        elif adjustment_type == "count":
            try:
                counted_base = to_base_units(product, unit, quantity)
                difference = counted_base - current_quantity

                if difference == Decimal("0"):
                    messages.info(request, "جرد المخزون يطابق الكمية الحالية. لا يلزم تعديل.")
                    return redirect("stock-detail", pk=pk)

                movement_type = MovementType.ADJUSTMENT
                quantity = abs(difference)
                unit = product.base_unit

                if difference < 0:
                    quantity = -quantity
            except InvalidUnit as e:
                messages.error(request, str(e))
                return redirect("stock-adjust", pk=pk)
        else:
            messages.error(request, "نوع تعديل غير صالح")
            return redirect("stock-adjust", pk=pk)

        # Build reference string
        reference = f"{reason}"
        if notes:
            reference += f": {notes}"

        try:
            with transaction.atomic():
                adjust_stock(
                    product=product,
                    unit=unit,
                    quantity=quantity,
                    movement_type=movement_type,
                    unit_price=None,
                    reference=reference,
                )
            messages.success(request, "تم تعديل المخزون بنجاح")
            return redirect("stock-detail", pk=pk)
        except InsufficientStock as e:
            messages.error(request, str(e))
        except Exception as e:
            messages.error(request, f"خطأ في تعديل المخزون: {e}")

    # Calculate preview data for GET request
    units_preview = []
    for unit in product.units.all():
        if unit.factor > 0:
            unit_quantity = current_quantity / unit.factor
            units_preview.append(
                {
                    "unit": unit.unit,
                    "quantity": unit_quantity,
                    "factor": unit.factor,
                }
            )

    context = {
        "product": product,
        "current_quantity": current_quantity,
        "available_units": available_units,
        "unit_choices": UnitType.choices,
        "units_preview": units_preview,
        "reorder_level": product.reorder_level,
    }
    return render(request, "inventory/stock_adjust.html", context)
