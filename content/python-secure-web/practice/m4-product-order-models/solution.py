"""Product and order classes."""


class Product:
    def __init__(self, name, price):
        self.name = name
        self.price = price

    def __str__(self):
        return f"{self.name} ({self.price:.2f} EUR)"


class Order:
    def __init__(self):
        self.lines = []

    def add(self, product, qty=1):
        self.lines.append((product, qty))

    def total(self):
        return round(sum(p.price * qty for p, qty in self.lines), 2)

    def __len__(self):
        return sum(qty for _, qty in self.lines)
