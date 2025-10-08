from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def currency_vnd(value: Decimal | str | int | float | None) -> str:
    """Format number as Vietnamese Dong."""
    if value in (None, ""):
        amount = Decimal("0")
    else:
        try:
            amount = Decimal(
                str(value).replace(",", "").replace(".", "").replace(" ", "")
            )
        except (InvalidOperation, ValueError):
            return str(value)
    return f"{amount:,.0f} ₫"
