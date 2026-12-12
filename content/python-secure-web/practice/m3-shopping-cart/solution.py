"""A shopping cart as a list of dicts."""


def add_item(cart, name, price, qty=1):
    for item in cart:
        if item["name"] == name:
            item["qty"] += qty
            return
    cart.append({"name": name, "price": price, "qty": qty})


def cart_total(cart):
    total = 0
    for item in cart:
        total += item["price"] * item["qty"]
    return round(total, 2)


def most_expensive(cart):
    if not cart:
        return None
    return max(cart, key=lambda item: item["price"])["name"]
