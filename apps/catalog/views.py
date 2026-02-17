from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db.models import Q
from django.utils import timezone

from .models import Product, ProductUnit
from apps.inventory.models import StockItem
from apps.core.utils import export_to_csv, export_to_excel


@login_required
def product_list(request):
    """
    Product list view with advanced search and filtering
    Optimized to prevent N+1 queries using select_related
    """
    # Use select_related to fetch stock in a single query
    products = Product.objects.select_related('stock').order_by('name')

    # Search functionality
    search_query = request.GET.get('q', '')
    if search_query:
        products = products.filter(
            Q(name__icontains=search_query) |
            Q(barcode__icontains=search_query)
        )

    # Filter by active status (single-select dropdown)
    status_filter = request.GET.get('status', 'all')
    if status_filter == 'active':
        products = products.filter(is_active=True)
    elif status_filter == 'inactive':
        products = products.filter(is_active=False)

    # Price range filters
    price_min = request.GET.get('price_min', '')
    price_max = request.GET.get('price_max', '')

    if price_min:
        try:
            products = products.filter(sale_price__gte=float(price_min))
        except ValueError:
            pass  # Ignore invalid input

    if price_max:
        try:
            products = products.filter(sale_price__lte=float(price_max))
        except ValueError:
            pass  # Ignore invalid input

    # Get stock information for each product (no additional queries)
    products_with_stock = []
    for product in products:
        try:
            stock_quantity = product.stock.quantity_base
        except StockItem.DoesNotExist:
            stock_quantity = 0

        # Determine stock status
        if stock_quantity == 0:
            stock_status = 'out'
        elif stock_quantity <= product.reorder_level:
            stock_status = 'low'
        else:
            stock_status = 'in'

        products_with_stock.append({
            'product': product,
            'stock_quantity': stock_quantity,
            'stock_status': stock_status,
        })

    # Multi-select status filter (applied after stock status calculation)
    status_multi = request.GET.getlist('status_multi')
    if status_multi:
        filtered_products = []
        for item in products_with_stock:
            if 'in_stock' in status_multi and item['stock_status'] == 'in':
                filtered_products.append(item)
            elif 'low_stock' in status_multi and item['stock_status'] == 'low':
                filtered_products.append(item)
            elif 'out_of_stock' in status_multi and item['stock_status'] == 'out':
                filtered_products.append(item)
        products_with_stock = filtered_products

    # Configurable page size: default 50, max 200
    page_size = min(int(request.GET.get('per_page', 50)), 200)
    paginator = Paginator(products_with_stock, page_size)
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
        'products_with_stock': page_obj,
        'page_obj': page_obj,
        'search_query': search_query,
        'status_filter': status_filter,
        'price_min': price_min,
        'price_max': price_max,
        'status_multi': status_multi,
        'total_count': paginator.count,
        'page_size': page_size,
    }

    return render(request, 'catalog/product_list.html', context)


@login_required
def product_detail(request, pk):
    """
    Product detail view with units and stock information
    Optimized with select_related and prefetch_related
    """
    product = get_object_or_404(
        Product.objects.select_related('stock').prefetch_related('units'),
        pk=pk
    )

    # Get all units for this product (already prefetched)
    units = product.units.order_by('factor')

    # Get stock information (already fetched via select_related)
    try:
        stock_item = product.stock
        stock_quantity = stock_item.quantity_base
    except StockItem.DoesNotExist:
        stock_item = None
        stock_quantity = 0

    # Calculate unit conversions
    unit_conversions = []
    for unit in units:
        if unit.factor > 0:
            converted_qty = stock_quantity / unit.factor
            unit_conversions.append({
                'unit': unit,
                'quantity': converted_qty,
            })

    # Determine stock status
    if stock_quantity == 0:
        stock_status = 'out'
    elif stock_quantity <= product.reorder_level:
        stock_status = 'low'
    else:
        stock_status = 'in'

    context = {
        'product': product,
        'stock_item': stock_item,
        'stock_quantity': stock_quantity,
        'stock_status': stock_status,
        'units': units,
        'unit_conversions': unit_conversions,
    }

    return render(request, 'catalog/product_detail.html', context)

@login_required
def product_list_export(request):
    """
    Export product list to CSV or Excel format
    Respects current search and filter parameters
    """
    export_format = request.GET.get('format', 'csv')

    # Get products with same filters as product_list view
    products = Product.objects.select_related('stock').order_by('name')

    # Apply search filter
    search_query = request.GET.get('q', '')
    if search_query:
        products = products.filter(
            Q(name__icontains=search_query) |
            Q(barcode__icontains=search_query)
        )

    # Apply status filter
    status_filter = request.GET.get('status', 'all')
    if status_filter == 'active':
        products = products.filter(is_active=True)
    elif status_filter == 'inactive':
        products = products.filter(is_active=False)

    # Apply price range filters
    price_min = request.GET.get('price_min', '')
    price_max = request.GET.get('price_max', '')

    if price_min:
        try:
            products = products.filter(sale_price__gte=float(price_min))
        except ValueError:
            pass

    if price_max:
        try:
            products = products.filter(sale_price__lte=float(price_max))
        except ValueError:
            pass

    # Apply multi-select status filter
    status_multi = request.GET.getlist('status_multi')

    # Prepare data for export
    headers = [
        'الباركود',
        'الاسم',
        'سعر البيع',
        'سعر التكلفة',
        'الكمية المتوفرة',
        'الوحدة الأساسية',
        'مستوى إعادة الطلب',
        'الحالة',
    ]

    data = []
    for product in products:
        try:
            stock_quantity = product.stock.quantity_base
        except StockItem.DoesNotExist:
            stock_quantity = 0

        # Determine status
        if stock_quantity == 0:
            stock_status = 'out'
            status_label = 'نفذ'
        elif stock_quantity <= product.reorder_level:
            stock_status = 'low'
            status_label = 'منخفض'
        else:
            stock_status = 'in'
            status_label = 'متوفر'

        # Apply multi-select status filter
        if status_multi:
            if not (
                ('in_stock' in status_multi and stock_status == 'in') or
                ('low_stock' in status_multi and stock_status == 'low') or
                ('out_of_stock' in status_multi and stock_status == 'out')
            ):
                continue  # Skip this product

        data.append([
            product.barcode,
            product.name,
            float(product.sale_price),
            float(product.cost_price),
            float(stock_quantity),
            product.get_base_unit_display(),
            float(product.reorder_level),
            status_label,
        ])

    # Generate filename with timestamp
    timestamp = timezone.now().strftime('%Y%m%d_%H%M%S')
    filename = f'products_{timestamp}'

    # Export based on format
    if export_format == 'excel':
        try:
            return export_to_excel(filename, headers, data, sheet_name="المنتجات")
        except ImportError:
            # Fallback to CSV if openpyxl is not installed
            return export_to_csv(filename, headers, data)
    else:
        return export_to_csv(filename, headers, data)
