"""Invoice text for the shop."""


def print_invoice(items):
    lines = []
    total = 0
    for name, price, qty in items:
        t = round(price * qty, 2)
        total += t
        lines.append(name + " x" + str(qty) + "  " + "%.2f" % t)
    lines.append("Total  " + "%.2f" % round(total, 2))
    return "\n".join(lines)
