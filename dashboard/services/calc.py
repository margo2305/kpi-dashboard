from config import KPI_NAMES

STATUS = {
    "ok": ("Выполнено", "#2e7d32"),
    "risk": ("Есть риск", "#FB8C00"),
    "fail": ("Не выполнено", "#E53935"),
    "none": ("Нет плана", "#9e9e9e"),
}


def percent(fact, plan):
    if plan <= 0:
        return None
    return int(fact / plan * 100 + 0.5)


def get_status(pct):
    if pct is None:
        return "none"
    if pct >= 100:
        return "ok"
    if pct >= 80:
        return "risk"
    return "fail"


def years_word(count):
    if 11 <= count % 100 <= 14:
        return str(count) + " лет"
    last = count % 10
    if last == 1:
        return str(count) + " год"
    if 2 <= last <= 4:
        return str(count) + " года"
    return str(count) + " лет"


def fmt(value):
    if isinstance(value, float) and not value.is_integer():
        text = "{:,.1f}".format(value)
        return text.replace(",", "\u00a0").replace(".", ",")
    return "{:,}".format(int(value)).replace(",", "\u00a0")


def read_int(text, low, high):
    try:
        number = int(text)
    except (TypeError, ValueError):
        return None
    if low <= number <= high:
        return number
    return None


def read_float(text, low, high):
    try:
        number = float(str(text).replace(",", "."))
    except ValueError:
        return None
    if low <= number <= high:
        return round(number, 1)
    return None


def read_kpi_values(form):
    values = {}
    for name, title in KPI_NAMES.items():
        if name == "grants":
            number = read_float(form.get(name), 0, 10000)
            hint = "неотрицательное число"
        else:
            number = read_int(form.get(name), 0, 100000)
            hint = "целое неотрицательное число"
        if number is None:
            return None, "Поле «" + title + "»: введите " + hint
        values[name] = number
    return values, None
