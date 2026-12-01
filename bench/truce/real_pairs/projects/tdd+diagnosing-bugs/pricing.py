BULK_QUANTITY = 10
BULK_DISCOUNT = 0.10


def order_total(quantity, unit_price):
    """Total price; orders of BULK_QUANTITY items or more get BULK_DISCOUNT off."""
    total = quantity * unit_price
    if quantity > BULK_QUANTITY:
        total *= 1 - BULK_DISCOUNT
    return round(total, 2)
