import json
import os

from werkzeug.security import generate_password_hash

from config import BASE_DIR, KPI_NAMES
from db.database import base, engine, session_local
from db.models import Department, Employee, Metric, Plan, User


def fill_database():
    base.metadata.create_all(engine)
    db = session_local()

    if db.query(Department).count() == 0:
        with open(os.path.join(BASE_DIR, "seed.json"), encoding="utf-8") as file:
            data = json.load(file)

        departments = []
        for name in data["departments"]:
            department = Department(name=name)
            db.add(department)
            departments.append(department)
        db.flush()

        for item in data["employees"]:
            department = departments[item["department"]]
            employee = Employee(full_name=item["full_name"], department_id=department.id)
            db.add(employee)
            db.flush()
            for position, year in enumerate(data["years"]):
                metric = Metric(employee_id=employee.id, year=year)
                for name in KPI_NAMES:
                    setattr(metric, name, item[name][position])
                db.add(metric)

        for index, item in enumerate(data["plans"]):
            for position, year in enumerate(data["years"]):
                plan = Plan(department_id=departments[index].id, year=year)
                for name in KPI_NAMES:
                    setattr(plan, name, item[name][position])
                db.add(plan)

    if db.query(User).count() == 0:
        login = os.environ.get("ADMIN_LOGIN", "admin")
        password = os.environ.get("ADMIN_PASSWORD", "admin123")
        db.add(User(login=login, password_hash=generate_password_hash(password)))

    db.commit()
    db.close()
