from flask import Blueprint, redirect, render_template, request, url_for

from config import KPI_NAMES
from db import queries
from routes.common import get_db, get_filters
from services.calc import STATUS, fmt, get_status, percent, years_word
from services.charts import LIGHT_BLUE, BLUE, PIE_COLORS, bar_list, doughnut, line_chart

dashboard_bp = Blueprint("dashboard", __name__)

TABLE_COLUMNS = [
    ("full_name", "Сотрудник"),
    ("department", "Подразделение"),
    ("publications", "Публикации"),
    ("citations", "Цитирования"),
    ("grants", "Гранты, млн ₽"),
    ("defenses", "Защиты"),
    ("patents", "Патенты"),
]


@dashboard_bp.route("/")
def home():
    return redirect(url_for("dashboard.show_dashboard"))


def get_delta(f, name, fact, previous):
    if f["year"] == "all":
        return "за весь период", "text-muted"
    if previous is None:
        return "первый год наблюдений", "text-muted"
    prev_year, prev_totals = previous
    diff = round(fact - prev_totals[name], 1)
    if diff > 0:
        return "↑ +" + fmt(diff) + " к " + str(prev_year), "text-success"
    if diff < 0:
        return "↓ " + fmt(diff) + " к " + str(prev_year), "text-danger"
    return "без изменений к " + str(prev_year), "text-muted"


def make_cards(db, f, facts, plans):
    previous = None
    if f["year"] != "all" and f["years"].index(f["year"]) > 0:
        prev_year = f["years"][f["years"].index(f["year"]) - 1]
        previous = (prev_year, queries.get_totals(db, [prev_year], f["department_id"]))

    cards = []
    for name, title in KPI_NAMES.items():
        pct = percent(facts[name], plans[name])
        status_text, color = STATUS[get_status(pct)]
        delta_text, delta_class = get_delta(f, name, facts[name], previous)
        cards.append({
            "title": title,
            "fact": facts[name],
            "plan": plans[name],
            "percent": pct,
            "status": status_text,
            "color": color,
            "width": min(100, pct or 0),
            "delta": delta_text,
            "delta_class": delta_class,
        })
    return cards


def sort_url(f, key):
    if f["sort"] == key:
        direction = "asc" if f["descending"] else "desc"
    elif key in ("full_name", "department"):
        direction = "asc"
    else:
        direction = "desc"
    return url_for("dashboard.show_dashboard", year=f["year"], dept=f["dept_param"],
                   sort=key, dir=direction, _anchor="employees")


def make_columns(f):
    columns = []
    for key, title in TABLE_COLUMNS:
        arrow = ""
        if f["sort"] == key:
            arrow = "↓" if f["descending"] else "↑"
        columns.append({"key": key, "title": title, "url": sort_url(f, key),
                        "arrow": arrow, "is_text": key in ("full_name", "department")})
    return columns


def get_number_form(row):
    numbers = {}
    for name in KPI_NAMES:
        numbers[name] = getattr(row, name) if row is not None else 0
    return numbers


def read_id(text, exists):
    try:
        number = int(text)
    except (TypeError, ValueError):
        return None
    if 0 < number < 10 ** 9 and exists(number):
        return number
    return None


@dashboard_bp.route("/dashboard")
def show_dashboard():
    db = get_db()
    f = get_filters(db)
    facts = queries.get_totals(db, f["selected_years"], f["department_id"])
    plans = queries.get_plan_totals(db, f["selected_years"], f["department_id"])
    cards = make_cards(db, f, facts, plans)

    percents = [card["percent"] for card in cards]
    plan_rows = []
    for card in cards:
        plan_rows.append({"title": card["title"], "percent": card["percent"],
                          "color": card["color"], "width": card["width"]})

    series = queries.get_year_series(db, "publications", f["department_id"])
    line_values = [series.get(year, 0) for year in f["years"]]
    line_svg = line_chart(f["years"], line_values)

    citations = queries.get_department_series(db, "citations", f["selected_years"])
    colors = []
    for department_id, name, value in citations:
        if f["department_id"] in (None, department_id):
            colors.append(BLUE)
        else:
            colors.append(LIGHT_BLUE)
    bars_html = bar_list([item[1] for item in citations], [item[2] for item in citations], colors)

    grants = queries.get_department_series(db, "grants", f["selected_years"])
    ring_html = doughnut([item[1] for item in grants], [item[2] for item in grants], PIE_COLORS)
    grants_total = round(sum(item[2] for item in grants), 1)

    form_year = f["year"]
    if form_year == "all":
        form_year = f["years"][-1] if f["years"] else 2026

    employees = queries.get_employees(db)
    employee_id = read_id(request.args.get("edit"), lambda number: queries.get_employee(db, number) is not None)
    if employee_id is None and employees:
        employee_id = employees[0].id
    metric = queries.find_metric(db, employee_id, form_year) if employee_id else None

    department_id = read_id(request.args.get("plan"), lambda number: queries.get_department(db, number) is not None)
    if department_id is None:
        department_id = f["department_id"] or (f["departments"][0].id if f["departments"] else None)
    plan = queries.find_plan(db, department_id, form_year) if department_id else None

    plan_table = queries.get_plans_table(db, form_year)
    for row in plan_table:
        row["edit_url"] = url_for("dashboard.show_dashboard", year=f["year"], dept=f["dept_param"],
                                  sort=f["sort"], dir=f["dir_param"], plan=row["id"], _anchor="plan")

    rows = queries.get_employee_rows(db, f["selected_years"], f["department_id"], f["sort"], f["descending"])
    for row in rows:
        row["edit_url"] = url_for("dashboard.show_dashboard", year=f["year"], dept=f["dept_param"],
                                  sort=f["sort"], dir=f["dir_param"], edit=row["id"], _anchor="entry")

    if f["department_id"] is None:
        department_name = "Все подразделения"
    else:
        department_name = queries.get_department(db, f["department_id"]).name
    if f["year"] == "all":
        subtitle = "Все годы · " + department_name
    else:
        subtitle = "Отчётный год " + str(f["year"]) + " · " + department_name

    return render_template(
        "dashboard.html", f=f, cards=cards, plan_rows=plan_rows, line_svg=line_svg,
        bars_html=bars_html, ring_html=ring_html, grants_total=grants_total,
        line_note="Динамика за " + years_word(len(f["years"])), subtitle=subtitle,
        columns=make_columns(f), rows=rows, employees=employees, kpi_names=KPI_NAMES,
        metric_form={"employee_id": employee_id, "year": form_year, "numbers": get_number_form(metric)},
        plan_form={"department_id": department_id, "year": form_year, "numbers": get_number_form(plan)},
        plan_table=plan_table)
