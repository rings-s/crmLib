from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db.models import Q

from .models import Customer, Supplier


@login_required
def customer_list(request):
    """
    Customer list view with search functionality
    """
    customers = Customer.objects.all().order_by('name')

    # Search functionality
    search_query = request.GET.get('q', '')
    if search_query:
        customers = customers.filter(
            Q(name__icontains=search_query) |
            Q(phone__icontains=search_query)
        )

    # Configurable page size: default 50, max 200
    page_size = min(int(request.GET.get('per_page', 50)), 200)
    paginator = Paginator(customers, page_size)
    page = request.GET.get('page')

    try:
        page_obj = paginator.page(page)
    except PageNotAnInteger:
        page_obj = paginator.page(1)
    except EmptyPage:
        page_obj = paginator.page(paginator.num_pages)

    context = {
        'customers': page_obj,
        'page_obj': page_obj,
        'search_query': search_query,
        'total_count': paginator.count,
        'page_size': page_size,
    }

    return render(request, 'partners/customer_list.html', context)


@login_required
def customer_detail(request, pk):
    """
    Customer detail view
    """
    customer = get_object_or_404(Customer, pk=pk)

    # Determine balance status
    if customer.balance > 0:
        balance_status = 'credit'  # Customer owes us
    elif customer.balance < 0:
        balance_status = 'debit'  # We owe customer
    else:
        balance_status = 'balanced'

    context = {
        'customer': customer,
        'balance_status': balance_status,
    }

    return render(request, 'partners/customer_detail.html', context)


@login_required
def supplier_list(request):
    """
    Supplier list view with search functionality
    """
    suppliers = Supplier.objects.all().order_by('name')

    # Search functionality
    search_query = request.GET.get('q', '')
    if search_query:
        suppliers = suppliers.filter(
            Q(name__icontains=search_query) |
            Q(phone__icontains=search_query)
        )

    # Configurable page size: default 50, max 200
    page_size = min(int(request.GET.get('per_page', 50)), 200)
    paginator = Paginator(suppliers, page_size)
    page = request.GET.get('page')

    try:
        page_obj = paginator.page(page)
    except PageNotAnInteger:
        page_obj = paginator.page(1)
    except EmptyPage:
        page_obj = paginator.page(paginator.num_pages)

    context = {
        'suppliers': page_obj,
        'page_obj': page_obj,
        'search_query': search_query,
        'total_count': paginator.count,
        'page_size': page_size,
    }

    return render(request, 'partners/supplier_list.html', context)


@login_required
def supplier_detail(request, pk):
    """
    Supplier detail view
    """
    supplier = get_object_or_404(Supplier, pk=pk)

    # Determine balance status
    if supplier.balance > 0:
        balance_status = 'credit'  # We owe supplier
    elif supplier.balance < 0:
        balance_status = 'debit'  # Supplier owes us
    else:
        balance_status = 'balanced'

    context = {
        'supplier': supplier,
        'balance_status': balance_status,
    }

    return render(request, 'partners/supplier_detail.html', context)
