"""Invoice text for the shop."""


def line_total(price, qty):
    return round(price * qty, 2)


def format_line(name, price, qty):
    return f"{name} x{qty}  {line_total(price, qty):.2f}"


def print_invoice(items):
    lines = [format_line(name, price, qty) for name, price, qty in items]
    total = sum(line_total(price, qty) for _, price, qty in items)
    lines.append(f"Total  {round(total, 2):.2f}")
    return "\n".join(lines)
