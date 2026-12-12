"""Checks for new products and shipping."""


def validate_product(name, price, stock):
    name = name.strip()
    if not name or len(name) > 60:
        raise ValueError("name must be 1-60 characters")
    if price <= 0:
        raise ValueError("price must be above 0")
    if stock < 0:
        raise ValueError("stock cannot be negative")
    return {"name": name, "price": price, "stock": stock}


def shipping_cost(total):
    if total >= 50:
        return 0.0
    return 4.9
