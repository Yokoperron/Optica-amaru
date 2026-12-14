from django import template

register = template.Library()


@register.filter
def miles(valor):
    """Número con punto de miles, como se escribe en Chile: 35000 -> 35.000"""
    try:
        return f'{int(round(float(valor))):,}'.replace(',', '.')
    except (TypeError, ValueError):
        return valor
