import json
import os
import sqlite3
from pathlib import Path

from werkzeug.security import check_password_hash, generate_password_hash

BASE = Path(__file__).parent
DB_PATH = BASE / "kpi.db"

FIELDS = {"pub": "publications", "cit": "citations", "grants": "grants",
          "def": "defenses", "pat": "patents"}
LABELS = {"pub": "Публикации", "cit": "Цитирования", "grants": "Гранты, млн ₽",
          "def": "Защиты диссертаций", "pat": "Патенты"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS departments (
    id   INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS employees (
    id            INTEGER PRIMARY KEY,
    name          TEXT NOT NULL,
    department_id INTEGER NOT NULL REFERENCES departments(id)
);
CREATE TABLE IF NOT EXISTS metrics (
    employee_id  INTEGER NOT NULL REFERENCES employees(id),
    year         INTEGER NOT NULL,
    publications INTEGER NOT NULL DEFAULT 0,
    citations    INTEGER NOT NULL DEFAULT 0,
    grants       REAL    NOT NULL DEFAULT 0,
    defenses     INTEGER NOT NULL DEFAULT 0,
    patents      INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (employee_id, year)
);
CREATE TABLE IF NOT EXISTS targets (
    department_id INTEGER NOT NULL REFERENCES departments(id),
    year          INTEGER NOT NULL,
    publications  INTEGER NOT NULL DEFAULT 0,
    citations     INTEGER NOT NULL DEFAULT 0,
    grants        REAL    NOT NULL DEFAULT 0,
    defenses      INTEGER NOT NULL DEFAULT 0,
    patents       INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (department_id, year)
);
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY,
    login         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'admin'
);
"""

DUMMY_HASH = generate_password_hash("заглушка")


def connect():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db


def init_db():
    db = connect()
    db.executescript(SCHEMA)
    seed = json.loads((BASE / "seed.json").read_text(encoding="utf-8"))
    if db.execute("SELECT COUNT(*) FROM departments").fetchone()[0] == 0:
        for i, name in enumerate(seed["departments"], start=1):
            db.execute("INSERT INTO departments (id, name) VALUES (?, ?)", (i, name))
        for emp_id, e in enumerate(seed["employees"], start=1):
            db.execute("INSERT INTO employees (id, name, department_id) VALUES (?, ?, ?)",
                       (emp_id, e["name"], e["dept"] + 1))
            for n, year in enumerate(seed["years"]):
                db.execute("INSERT INTO metrics VALUES (?, ?, ?, ?, ?, ?, ?)",
                           (emp_id, year, e["pub"][n], e["cit"][n], e["grants"][n], e["def"][n], e["pat"][n]))
    if db.execute("SELECT COUNT(*) FROM targets").fetchone()[0] == 0:
        for d, plan in enumerate(seed["targets"], start=1):
            for n, year in enumerate(seed["years"]):
                db.execute("INSERT INTO targets VALUES (?, ?, ?, ?, ?, ?, ?)",
                           (d, year, plan["pub"][n], plan["cit"][n], plan["grants"][n], plan["def"][n], plan["pat"][n]))
    if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        db.execute("INSERT INTO users (login, password_hash, role) VALUES (?, ?, 'admin')",
                   (os.environ.get("ADMIN_LOGIN", "admin"),
                    generate_password_hash(os.environ.get("ADMIN_PASSWORD", "admin123"))))
    db.commit()
    db.close()


def user_by_login(db, login):
    return db.execute("SELECT * FROM users WHERE login = ?", (login,)).fetchone()


def user_by_id(db, user_id):
    return db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def check_password(user, password):
    return check_password_hash(user["password_hash"] if user else DUMMY_HASH, password) and user is not None


def years_list(db):
    return [r["year"] for r in db.execute("SELECT DISTINCT year FROM metrics ORDER BY year")]


def departments(db):
    return db.execute("SELECT id, name FROM departments ORDER BY id").fetchall()


def employees_list(db):
    return db.execute("SELECT id, name FROM employees ORDER BY id").fetchall()


def _marks(values):
    return ", ".join("?" * len(values))


def _sums(alias):
    return ", ".join(f"COALESCE(SUM({alias}.{col}), 0) AS {key}" for key, col in FIELDS.items())


def fact_totals(db, years, dept_id=None):
    sql = (f"SELECT {_sums('m')} FROM metrics m JOIN employees e ON e.id = m.employee_id "
           f"WHERE m.year IN ({_marks(years)})")
    args = list(years)
    if dept_id is not None:
        sql += " AND e.department_id = ?"
        args.append(dept_id)
    row = db.execute(sql, args).fetchone()
    return {key: round(row[key], 1) for key in FIELDS}


def plan_totals(db, years, dept_id=None):
    sql = f"SELECT {_sums('t')} FROM targets t WHERE t.year IN ({_marks(years)})"
    args = list(years)
    if dept_id is not None:
        sql += " AND t.department_id = ?"
        args.append(dept_id)
    row = db.execute(sql, args).fetchone()
    return {key: round(row[key], 1) for key in FIELDS}


def year_series(db, key, dept_id=None):
    sql = (f"SELECT m.year AS y, COALESCE(SUM(m.{FIELDS[key]}), 0) AS v FROM metrics m "
           f"JOIN employees e ON e.id = m.employee_id")
    args = []
    if dept_id is not None:
        sql += " WHERE e.department_id = ?"
        args.append(dept_id)
    sql += " GROUP BY m.year"
    return {r["y"]: r["v"] for r in db.execute(sql, args)}


def dept_series(db, key, years):
    sql = (f"SELECT d.id AS id, d.name AS name, COALESCE(SUM(m.{FIELDS[key]}), 0) AS v "
           f"FROM departments d LEFT JOIN employees e ON e.department_id = d.id "
           f"LEFT JOIN metrics m ON m.employee_id = e.id AND m.year IN ({_marks(years)}) "
           f"GROUP BY d.id ORDER BY d.id")
    return [(r["id"], r["name"], round(r["v"], 1)) for r in db.execute(sql, list(years))]


def employee_rows(db, years, dept_id, sort, desc):
    sql = (f"SELECT e.id AS id, e.name AS name, d.name AS dept, {_sums('m')} FROM employees e "
           f"JOIN departments d ON d.id = e.department_id "
           f"LEFT JOIN metrics m ON m.employee_id = e.id AND m.year IN ({_marks(years)})")
    args = list(years)
    if dept_id is not None:
        sql += " WHERE e.department_id = ?"
        args.append(dept_id)
    sql += " GROUP BY e.id"
    rows = [dict(r) for r in db.execute(sql, args)]
    for r in rows:
        r["grants"] = round(r["grants"], 1)
    text = sort in ("name", "dept")
    rows.sort(key=lambda r: r[sort].lower() if text else r[sort], reverse=desc)
    return rows


def metric_row(db, emp_id, year):
    return db.execute("SELECT * FROM metrics WHERE employee_id = ? AND year = ?", (emp_id, year)).fetchone()


def employee_exists(db, emp_id):
    return db.execute("SELECT 1 FROM employees WHERE id = ?", (emp_id,)).fetchone() is not None


def department_exists(db, dept_id):
    return db.execute("SELECT 1 FROM departments WHERE id = ?", (dept_id,)).fetchone() is not None


def employee_name_taken(db, name):
    return db.execute("SELECT 1 FROM employees WHERE name = ?", (name,)).fetchone() is not None


def employee_by_id(db, emp_id):
    return db.execute("SELECT id, name FROM employees WHERE id = ?", (emp_id,)).fetchone()


def metric_years_count(db, emp_id):
    return db.execute("SELECT COUNT(*) FROM metrics WHERE employee_id = ?", (emp_id,)).fetchone()[0]


def delete_employee(db, emp_id):
    db.execute("DELETE FROM metrics WHERE employee_id = ?", (emp_id,))
    db.execute("DELETE FROM employees WHERE id = ?", (emp_id,))
    db.commit()


def add_employee(db, name, dept_id):
    cursor = db.execute("INSERT INTO employees (name, department_id) VALUES (?, ?)", (name, dept_id))
    db.commit()
    return cursor.lastrowid


def save_metrics(db, emp_id, year, values):
    db.execute(
        "INSERT INTO metrics (employee_id, year, publications, citations, grants, defenses, patents) "
        "VALUES (?, ?, ?, ?, ?, ?, ?) "
        "ON CONFLICT(employee_id, year) DO UPDATE SET publications = excluded.publications, "
        "citations = excluded.citations, grants = excluded.grants, "
        "defenses = excluded.defenses, patents = excluded.patents",
        (emp_id, year, values["pub"], values["cit"], values["grants"], values["def"], values["pat"]))
    db.commit()


def plan_row(db, dept_id, year):
    return db.execute("SELECT * FROM targets WHERE department_id = ? AND year = ?", (dept_id, year)).fetchone()


def plans_for_year(db, year):
    rows = []
    sql = ("SELECT d.id AS id, d.name AS name, t.publications AS publications, t.citations AS citations, "
           "t.grants AS grants, t.defenses AS defenses, t.patents AS patents "
           "FROM departments d LEFT JOIN targets t ON t.department_id = d.id AND t.year = ? ORDER BY d.id")
    for r in db.execute(sql, (year,)):
        item = {"id": r["id"], "name": r["name"], "has_plan": r["publications"] is not None}
        for key, col in FIELDS.items():
            item[key] = r[col] if r[col] is not None else 0
        rows.append(item)
    return rows


def save_plan(db, dept_id, year, values):
    db.execute(
        "INSERT INTO targets (department_id, year, publications, citations, grants, defenses, patents) "
        "VALUES (?, ?, ?, ?, ?, ?, ?) "
        "ON CONFLICT(department_id, year) DO UPDATE SET publications = excluded.publications, "
        "citations = excluded.citations, grants = excluded.grants, "
        "defenses = excluded.defenses, patents = excluded.patents",
        (dept_id, year, values["pub"], values["cit"], values["grants"], values["def"], values["pat"]))
    db.commit()


def export_all(db):
    years = years_list(db)
    depts = departments(db)
    index = {d["id"]: i for i, d in enumerate(depts)}
    employees = []
    for e in db.execute("SELECT id, name, department_id FROM employees ORDER BY id"):
        rows = {r["year"]: r for r in db.execute("SELECT * FROM metrics WHERE employee_id = ?", (e["id"],))}
        item = {"name": e["name"], "dept": index[e["department_id"]]}
        for key, col in FIELDS.items():
            item[key] = [rows[y][col] if y in rows else 0 for y in years]
        employees.append(item)
    targets = []
    for d in depts:
        rows = {r["year"]: r for r in db.execute("SELECT * FROM targets WHERE department_id = ?", (d["id"],))}
        targets.append({key: [rows[y][col] if y in rows else 0 for y in years] for key, col in FIELDS.items()})
    return {"years": years, "departments": [d["name"] for d in depts],
            "employees": employees, "targets": targets}
