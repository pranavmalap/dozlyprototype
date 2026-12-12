"""Price helpers for the shop."""


def gross_price(net, vat_rate=0.19):
    return round(net * (1 + vat_rate), 2)


def discounted(price, percent):
    return round(price * (1 - percent / 100), 2)
