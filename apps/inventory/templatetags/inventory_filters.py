"""Custom template filters for inventory app"""
from django import template

register = template.Library()


@register.filter(name='split')
def split(value, separator=','):
    """
    Split a string by separator
    Usage: {{ "1,2,3"|split:"," }}
    """
    if not value:
        return []
    return str(value).split(separator)
