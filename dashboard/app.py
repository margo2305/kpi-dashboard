import json
import sqlite3
from pathlib import Path

from flask import Flask, abort, g, jsonify, send_from_directory

BASE = Path(__file__).parent
SITE = BASE.parent / "web"
DB_PATH = BASE / "kpi.db"

FIELDS = {"pub": "publications", "cit": "citations", "grants": "grants",
          "def": "defenses", "pat": "patents"}

app = Flask(__name__, static_folder=None)


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DB_PATH)
    db.executescript("""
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
    """)
    if db.execute("SELECT COUNT(*) FROM departments").fetchone()[0] == 0:
        seed = json.loads((BASE / "seed.json").read_text(encoding="utf-8"))
        for i, name in enumerate(seed["departments"], start=1):
            db.execute("INSERT INTO departments (id, name) VALUES (?, ?)", (i, name))
        for emp_id, e in enumerate(seed["employees"], start=1):
            db.execute("INSERT INTO employees (id, name, department_id) VALUES (?, ?, ?)",
                       (emp_id, e["name"], e["dept"] + 1))
            for n, year in enumerate(seed["years"]):
                db.execute(
                    "INSERT INTO metrics VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (emp_id, year, e["pub"][n], e["cit"][n], e["grants"][n], e["def"][n], e["pat"][n]))
    db.commit()
    db.close()


@app.route("/api/kpi")
def api_kpi():
    db = get_db()
    years = [r["year"] for r in db.execute("SELECT DISTINCT year FROM metrics ORDER BY year")]
    departments = db.execute("SELECT id, name FROM departments ORDER BY id").fetchall()
    dept_index = {d["id"]: i for i, d in enumerate(departments)}

    employees = []
    for e in db.execute("SELECT id, name, department_id FROM employees ORDER BY id"):
        rows = {r["year"]: r for r in db.execute(
            "SELECT * FROM metrics WHERE employee_id = ?", (e["id"],))}
        item = {"name": e["name"], "dept": dept_index[e["department_id"]]}
        for key, column in FIELDS.items():
            item[key] = [rows[y][column] if y in rows else 0 for y in years]
        employees.append(item)

    return jsonify(years=years, departments=[d["name"] for d in departments],
                   employees=employees)


@app.route("/")
def index():
    return send_from_directory(BASE, "index.html")


@app.route("/<path:filename>")
def panel_files(filename):
    if Path(filename).suffix not in {".css", ".js"}:
        abort(404)
    return send_from_directory(BASE, filename)


@app.route("/web/<path:filename>")
def site_files(filename):
    if Path(filename).suffix not in {".html", ".css", ".js", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".ico"}:
        abort(404)
    return send_from_directory(SITE, filename)


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
