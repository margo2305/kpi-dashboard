from config import KPI_NAMES
from db.models import Department, Employee, Metric, Plan, User


def get_years(db):
    rows = db.query(Metric.year).distinct().order_by(Metric.year).all()
    return [row[0] for row in rows]


def get_departments(db):
    return db.query(Department).order_by(Department.id).all()


def get_department(db, department_id):
    return db.get(Department, department_id)


def get_employees(db):
    return db.query(Employee).order_by(Employee.id).all()


def get_employee(db, employee_id):
    return db.get(Employee, employee_id)


def employee_name_exists(db, full_name):
    return db.query(Employee).filter_by(full_name=full_name).first() is not None


def sum_rows(rows):
    totals = {}
    for name in KPI_NAMES:
        totals[name] = 0
    for row in rows:
        for name in KPI_NAMES:
            totals[name] += getattr(row, name)
    for name in KPI_NAMES:
        totals[name] = round(totals[name], 1)
    return totals


def get_totals(db, years, department_id=None):
    query = db.query(Metric).join(Employee).filter(Metric.year.in_(years))
    if department_id is not None:
        query = query.filter(Employee.department_id == department_id)
    return sum_rows(query.all())


def get_plan_totals(db, years, department_id=None):
    query = db.query(Plan).filter(Plan.year.in_(years))
    if department_id is not None:
        query = query.filter(Plan.department_id == department_id)
    return sum_rows(query.all())


def get_year_series(db, name, department_id=None):
    query = db.query(Metric).join(Employee)
    if department_id is not None:
        query = query.filter(Employee.department_id == department_id)
    series = {}
    for metric in query.all():
        series[metric.year] = series.get(metric.year, 0) + getattr(metric, name)
    return series


def get_department_series(db, name, years):
    result = []
    for department in get_departments(db):
        total = 0
        for employee in department.employees:
            for metric in employee.metrics:
                if metric.year in years:
                    total += getattr(metric, name)
        result.append((department.id, department.name, round(total, 1)))
    return result


def get_employee_rows(db, years, department_id, sort_key, descending):
    rows = []
    for employee in get_employees(db):
        if department_id is not None and employee.department_id != department_id:
            continue
        row = {"id": employee.id, "full_name": employee.full_name,
               "department": employee.department.name}
        for name in KPI_NAMES:
            row[name] = 0
        for metric in employee.metrics:
            if metric.year in years:
                for name in KPI_NAMES:
                    row[name] += getattr(metric, name)
        for name in KPI_NAMES:
            row[name] = round(row[name], 1)
        rows.append(row)
    if sort_key in ("full_name", "department"):
        rows.sort(key=lambda row: row[sort_key].lower(), reverse=descending)
    else:
        rows.sort(key=lambda row: row[sort_key], reverse=descending)
    return rows


def find_metric(db, employee_id, year):
    return db.query(Metric).filter_by(employee_id=employee_id, year=year).first()


def find_plan(db, department_id, year):
    return db.query(Plan).filter_by(department_id=department_id, year=year).first()


def count_metric_years(db, employee_id):
    return db.query(Metric).filter_by(employee_id=employee_id).count()


def get_plans_table(db, year):
    table = []
    for department in get_departments(db):
        plan = find_plan(db, department.id, year)
        row = {"id": department.id, "name": department.name, "has_plan": plan is not None}
        for name in KPI_NAMES:
            row[name] = getattr(plan, name) if plan is not None else 0
        table.append(row)
    return table


def add_employee(db, full_name, department_id):
    employee = Employee(full_name=full_name, department_id=department_id)
    db.add(employee)
    db.commit()
    return employee.id


def save_metric(db, employee_id, year, values):
    metric = find_metric(db, employee_id, year)
    if metric is None:
        metric = Metric(employee_id=employee_id, year=year)
        db.add(metric)
    for name in KPI_NAMES:
        setattr(metric, name, values[name])
    db.commit()


def save_plan(db, department_id, year, values):
    plan = find_plan(db, department_id, year)
    if plan is None:
        plan = Plan(department_id=department_id, year=year)
        db.add(plan)
    for name in KPI_NAMES:
        setattr(plan, name, values[name])
    db.commit()


def delete_employee(db, employee):
    db.delete(employee)
    db.commit()


def get_user_by_login(db, login):
    return db.query(User).filter_by(login=login).first()


def get_user_by_id(db, user_id):
    return db.get(User, user_id)


def get_all_data(db):
    data = {"years": get_years(db), "employees": []}
    for employee in get_employees(db):
        item = {"full_name": employee.full_name,
                "department": employee.department.name, "metrics": []}
        for metric in employee.metrics:
            metric_item = {"year": metric.year}
            for name in KPI_NAMES:
                metric_item[name] = getattr(metric, name)
            item["metrics"].append(metric_item)
        data["employees"].append(item)
    return data
