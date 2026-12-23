from flask import (Blueprint, flash, g, redirect, render_template,
                   request, url_for)

from db import queries
from routes.common import get_db
from services.calc import read_int, read_kpi_values

editing_bp = Blueprint("editing", __name__)


@editing_bp.before_request
def only_for_admin():
    if g.user is None:
        flash("Войдите как администратор, чтобы изменять данные", "danger")
        return redirect(url_for("auth.login"))


def back_to_form(**params):
    return redirect(url_for("dashboard.show_dashboard", _anchor="entry", **params))


@editing_bp.route("/employees", methods=["POST"])
def add_employee():
    db = get_db()
    full_name = " ".join(request.form.get("full_name", "").split())
    if len(full_name) < 2 or len(full_name) > 100:
        flash("Имя сотрудника: от 2 до 100 символов", "danger")
        return back_to_form()

    department_id = read_int(request.form.get("department"), 1, 10 ** 9)
    if department_id is None or queries.get_department(db, department_id) is None:
        flash("Выберите подразделение", "danger")
        return back_to_form()

    if queries.employee_name_exists(db, full_name):
        flash("Такой сотрудник уже есть", "danger")
        return back_to_form()

    employee_id = queries.add_employee(db, full_name, department_id)
    flash("Сотрудник добавлен. Теперь введите его показатели.", "success")
    return back_to_form(edit=employee_id)


@editing_bp.route("/metrics", methods=["POST"])
def save_metrics():
    db = get_db()
    employee_id = read_int(request.form.get("employee"), 1, 10 ** 9)
    if employee_id is None or queries.get_employee(db, employee_id) is None:
        flash("Выберите сотрудника", "danger")
        return back_to_form()

    year = read_int(request.form.get("year"), 2000, 2100)
    if year is None:
        flash("Год: целое число от 2000 до 2100", "danger")
        return back_to_form(edit=employee_id)

    values, error = read_kpi_values(request.form)
    if error:
        flash(error, "danger")
        return back_to_form(year=year, edit=employee_id)

    queries.save_metric(db, employee_id, year, values)
    flash("Сохранено. Панель обновлена.", "success")
    return back_to_form(year=year, edit=employee_id)


@editing_bp.route("/plans", methods=["POST"])
def save_plans():
    db = get_db()
    department_id = read_int(request.form.get("department"), 1, 10 ** 9)
    if department_id is None or queries.get_department(db, department_id) is None:
        flash("Выберите подразделение", "danger")
        return redirect(url_for("dashboard.show_dashboard", _anchor="plan"))

    year = read_int(request.form.get("year"), 2000, 2100)
    if year is None:
        flash("Год: целое число от 2000 до 2100", "danger")
        return redirect(url_for("dashboard.show_dashboard", plan=department_id, _anchor="plan"))

    values, error = read_kpi_values(request.form)
    if error:
        flash("План. " + error, "danger")
        return redirect(url_for("dashboard.show_dashboard", year=year, plan=department_id, _anchor="plan"))

    queries.save_plan(db, department_id, year, values)
    flash("План сохранён. Процент выполнения пересчитан.", "success")
    return redirect(url_for("dashboard.show_dashboard", year=year, plan=department_id, _anchor="plan"))


@editing_bp.route("/employees/<int:employee_id>/delete", methods=["GET", "POST"])
def delete_employee(employee_id):
    db = get_db()
    employee = None
    if employee_id < 10 ** 9:
        employee = queries.get_employee(db, employee_id)
    if employee is None:
        flash("Сотрудник не найден", "danger")
        return redirect(url_for("dashboard.show_dashboard"))

    if request.method == "GET":
        years = queries.count_metric_years(db, employee_id)
        return render_template("confirm_delete.html", employee=employee, years=years)

    full_name = employee.full_name
    queries.delete_employee(db, employee)
    flash("Сотрудник «" + full_name + "» удалён вместе с его показателями", "success")
    return redirect(url_for("dashboard.show_dashboard"))
