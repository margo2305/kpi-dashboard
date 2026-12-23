import csv
import io

from flask import Blueprint, Response, jsonify

from config import KPI_NAMES
from db import queries
from routes.common import get_db, get_filters
from services.calc import STATUS, get_status, percent

reports_bp = Blueprint("reports", __name__)


def csv_number(value):
    if float(value).is_integer():
        return str(int(value))
    return str(round(value, 1)).replace(".", ",")


def csv_text(value):
    value = str(value)
    if value[:1] in ("=", "+", "-", "@"):
        return "'" + value
    return value


@reports_bp.route("/export.csv")
def export_csv():
    db = get_db()
    f = get_filters(db)
    facts = queries.get_totals(db, f["selected_years"], f["department_id"])
    plans = queries.get_plan_totals(db, f["selected_years"], f["department_id"])

    if f["department_id"] is None:
        department_name = "Все подразделения"
    else:
        department_name = queries.get_department(db, f["department_id"]).name

    lines = [
        ["Отчёт KPI научно-исследовательского отдела"],
        ["Период", "Все годы" if f["year"] == "all" else f["year"]],
        ["Подразделение", department_name],
        [],
        ["Показатель", "Факт", "План", "Выполнение, %", "Статус"],
    ]
    for name, title in KPI_NAMES.items():
        pct = percent(facts[name], plans[name])
        lines.append([title, csv_number(facts[name]), csv_number(plans[name]),
                      "" if pct is None else pct, STATUS[get_status(pct)][0]])

    lines.append([])
    lines.append(["Сотрудник", "Подразделение", "Публикации", "Цитирования",
                  "Гранты, млн ₽", "Защиты", "Патенты"])
    rows = queries.get_employee_rows(db, f["selected_years"], f["department_id"], f["sort"], f["descending"])
    for row in rows:
        lines.append([row["full_name"], row["department"], row["publications"], row["citations"],
                      csv_number(row["grants"]), row["defenses"], row["patents"]])

    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    for line in lines:
        cells = []
        for cell in line:
            cells.append(csv_text(cell) if isinstance(cell, str) else cell)
        writer.writerow(cells)

    dept_part = "all" if f["department_id"] is None else "dept" + str(f["department_id"])
    file_name = "kpi_" + str(f["year"]) + "_" + dept_part + ".csv"
    return Response("\ufeff" + buffer.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="' + file_name + '"'})


@reports_bp.route("/api/kpi")
def api_kpi():
    return jsonify(queries.get_all_data(get_db()))
