from functools import wraps
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from apps.core.permissions import user_in_group


def require_role(*roles):
    """
    Decorator to enforce role-based access control.

    Superusers and staff members bypass all role checks and have unrestricted access.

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
            # Superusers and staff have unrestricted access
            if request.user.is_superuser or request.user.is_staff:
                return view_func(request, *args, **kwargs)

            # Check if user has any of the required roles
            if any(user_in_group(request.user, role) for role in roles):
                return view_func(request, *args, **kwargs)

            # User doesn't have permission
            return HttpResponseForbidden("ليس لديك صلاحية للوصول إلى هذه الصفحة")
        return wrapper
    return decorator
