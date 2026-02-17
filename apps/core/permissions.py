from django.contrib.auth.models import Group

from .choices import ROLE_ACCOUNTANT, ROLE_CASHIER, ROLE_OWNER, ROLE_STOCK_MANAGER


ROLE_GROUPS = [ROLE_OWNER, ROLE_CASHIER, ROLE_STOCK_MANAGER, ROLE_ACCOUNTANT]


def ensure_roles():
    for name in ROLE_GROUPS:
        Group.objects.get_or_create(name=name)


def user_in_group(user, group_name: str) -> bool:
    return user.groups.filter(name=group_name).exists()
