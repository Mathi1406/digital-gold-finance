from datetime import date, datetime
from decimal import Decimal


def format_inr(amount: Decimal | float | int) -> str:
    val = Decimal(str(amount or 0)).quantize(Decimal("0.01"))
    sign = "-" if val < 0 else ""
    val = abs(val)
    integer_part, dec_part = f"{val:.2f}".split(".")
    if len(integer_part) > 3:
        last3 = integer_part[-3:]
        rest = integer_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        formatted_int = ",".join(groups) + "," + last3
    else:
        formatted_int = integer_part
    return f"{sign}INR {formatted_int}.{dec_part}"


def format_grams(grams: Decimal | float | int) -> str:
    val = Decimal(str(grams or 0)).quantize(Decimal("0.0001"))
    return f"{val:.4f} g"


def format_date_in(d: date | datetime | None) -> str:
    if not d:
        return "-"
    return d.strftime("%d-%m-%Y")


def next_code(prefix: str, max_id: int | None, width: int = 5) -> str:
    seq = (max_id or 0) + 1
    return f"{prefix}-{seq:0{width}d}"
