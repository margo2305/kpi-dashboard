import csv
import hmac
import io
import os
import secrets
import time
from functools import wraps
from pathlib import Path

from flask import (Flask, Response, abort, flash, g, jsonify, redirect,
                   render_template, request, send_from_directory, session, url_for)
from markupsafe import Markup

import db as store
from charts import (BAR_BLUE, GRAY, GREEN, MUTED_BAR, ORANGE, PALETTE, RED,
                    doughnut, fmt, hbar_chart, line_chart)
from db import FIELDS, LABELS

app = Flask(__name__)


def load_secret_key():
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    path = Path(__file__).parent / "secret.key"
    if not path.is_file():
        path.write_text(secrets.token_hex(32), encoding="utf-8")
    return path.read_text(encoding="utf-8").strip()


app.secret_key = load_secret_key()
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
app.jinja_env.filters["fmt"] = fmt

ICON_DIR = Path(__file__).parent / "icon"
ICON_EXTENSIONS = ["svg", "png", "webp"]
LOGO_NAMES = ["logo.png", "logo.svg", "logo.jpg", "logo.jpeg", "logo.webp"]

STATUS = {"ok": ("Выполнено", GREEN), "risk": ("Есть риск", ORANGE),
          "fail": ("Не выполнено", RED), "none": ("Нет плана", GRAY)}
SORT_KEYS = ["name", "dept", "pub", "cit", "grants", "def", "pat"]
COLUMNS = [("name", "Сотрудник"), ("dept", "Подразделение"), ("pub", "Публикации"),
           ("cit", "Цитирования"), ("grants", "Гранты, млн ₽"), ("def", "Защиты"), ("pat", "Патенты")]


def find_logo():
    return next((name for name in LOGO_NAMES if (ICON_DIR / name).is_file()), None)


def icon_tag(name):
    if not name.isalnum():
        return Markup("")
    for ext in ICON_EXTENSIONS:
        if (ICON_DIR / f"{name}.{ext}").is_file():
            return Markup(f'<img class="icon" src="{url_for("icon_file", filename=f"{name}.{ext}")}" alt="">')
    return Markup("")


app.jinja_env.globals["icon"] = icon_tag


def get_db():
    if "db" not in g:
        g.db = store.connect()
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@app.before_request
def load_user():
    g.user = None
    if request.endpoint in ("static", "icon_file") or "uid" not in session:
        return
    g.user = store.user_by_id(get_db(), session["uid"])
    if g.user is None:
        session.pop("uid", None)


@app.context_processor
def inject_csrf():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    user = g.get("user")
    return {"csrf_token": session["csrf"], "user": user,
            "is_admin": user is not None and user["role"] == "admin"}


def admin_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if g.user is None or g.user["role"] != "admin":
            flash("Войдите как администратор, чтобы изменять данные", "err")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapper


FAILS = {}
MAX_FAILS, LOCK_SECONDS = 5, 60


def lock_left(ip):
    until = FAILS.get(ip, (0, 0))[1]
    return int(until - time.time()) + 1 if until > time.time() else 0


def register_fail(ip):
    count, until = FAILS.get(ip, (0, 0))
    if until and until <= time.time():
        count = 0
    count += 1
    FAILS[ip] = (count, time.time() + LOCK_SECONDS if count >= MAX_FAILS else 0)


def check_csrf():
    token = session.get("csrf", "")
    if not token or not hmac.compare_digest(token.encode(), request.form.get("csrf", "").encode()):
        abort(400)


def percent(fact, plan):
    return int(fact / plan * 100 + 0.5) if plan > 0 else None


def status_of(pct):
    if pct is None:
        return "none"
    return "ok" if pct >= 100 else "risk" if pct >= 80 else "fail"


def parse_number(value, low, high, integer=True):
    if isinstance(value, bool):
        raise ValueError
    try:
        number = float(str(value).strip().replace(",", "."))
        if integer and number != int(number):
            raise ValueError
    except (TypeError, ValueError, OverflowError):
        raise ValueError
    if not low <= number <= high:
        raise ValueError
    return int(number) if integer else round(number, 1)


def read_filters(db):
    years = store.years_list(db)
    depts = store.departments(db)
    raw_year = request.args.get("year", "")
    if raw_year == "all":
        year = "all"
    elif raw_year.isdigit() and int(raw_year) in years:
        year = int(raw_year)
    else:
        year = years[-1] if years else "all"
    raw_dept = request.args.get("dept", "")
    dept_id = int(raw_dept) if raw_dept.isdigit() and int(raw_dept) in [d["id"] for d in depts] else None
    sort = request.args.get("sort", "pub")
    if sort not in SORT_KEYS:
        sort = "pub"
    return {"years": years, "depts": depts, "year": year, "dept_id": dept_id,
            "dept_arg": "all" if dept_id is None else dept_id, "sort": sort,
            "desc": request.args.get("dir", "desc") != "asc",
            "selected": years if year == "all" else [year]}


def delta_info(db, f, key, fact):
    if f["year"] == "all":
        return "за весь период", "none"
    index = f["years"].index(f["year"])
    if index == 0:
        return "первый год наблюдений", "none"
    prev_year = f["years"][index - 1]
    diff = round(fact - store.fact_totals(db, [prev_year], f["dept_id"])[key], 1)
    if diff > 0:
        return f"+{fmt(diff)} к {prev_year}", "up"
    if diff < 0:
        return f"{fmt(diff)} к {prev_year}", "down"
    return f"без изменений к {prev_year}", "flat"


def years_word(n):
    if 11 <= n % 100 <= 14:
        return f"{n} лет"
    return f"{n} " + {1: "год", 2: "года", 3: "года", 4: "года"}.get(n % 10, "лет")


@app.route("/")
def root():
    return redirect(url_for("dashboard"))


@app.route("/dashboard")
def dashboard():
    db = get_db()
    f = read_filters(db)
    fact = store.fact_totals(db, f["selected"], f["dept_id"])
    plan = store.plan_totals(db, f["selected"], f["dept_id"])

    cards, pcts = [], []
    for key in FIELDS:
        pct = percent(fact[key], plan[key])
        label, color = STATUS[status_of(pct)]
        text, kind = delta_info(db, f, key, fact[key])
        pcts.append(pct)
        cards.append({"label": LABELS[key], "fact": fact[key], "plan": plan[key], "pct": pct,
                      "status": label, "color": color, "width": min(100, pct or 0),
                      "delta": text, "delta_kind": kind})

    series = store.year_series(db, "pub", f["dept_id"])
    line = line_chart(f["years"], [series.get(y, 0) for y in f["years"]])
    cit = store.dept_series(db, "cit", f["selected"])
    bars = hbar_chart([n for _, n, _ in cit], [v for _, _, v in cit],
                      [BAR_BLUE if f["dept_id"] in (None, i) else MUTED_BAR for i, _, _ in cit])
    grants = store.dept_series(db, "grants", f["selected"])
    ring = doughnut([n for _, n, _ in grants], [v for _, _, v in grants], PALETTE)
    plan_rows = [{"label": LABELS[k], "pct": p, "color": STATUS[status_of(p)][1],
                  "width": round(min(p or 0, 110) / 110 * 100, 1)} for k, p in zip(FIELDS, pcts)]
    dept_name = next((d["name"] for d in f["depts"] if d["id"] == f["dept_id"]), "Все подразделения")
    period = f"Отчётный год {f['year']}" if f["year"] != "all" else "Все годы"

    def link(key):
        if f["sort"] == key:
            direction = "asc" if f["desc"] else "desc"
        else:
            direction = "asc" if key in ("name", "dept") else "desc"
        return url_for("dashboard", year=f["year"], dept=f["dept_arg"], sort=key, dir=direction, _anchor="employees")

    columns = [{"key": k, "title": t, "url": link(k), "num": k not in ("name", "dept"),
                "arrow": ("↓" if f["desc"] else "↑") if f["sort"] == k else ""} for k, t in COLUMNS]
    rows = store.employee_rows(db, f["selected"], f["dept_id"], f["sort"], f["desc"])
    for r in rows:
        r["edit"] = url_for("dashboard", year=f["year"], dept=f["dept_arg"], sort=f["sort"],
                            dir="desc" if f["desc"] else "asc", edit=r["id"], _anchor="entry")

    form_year = f["year"] if f["year"] != "all" else (f["years"][-1] if f["years"] else 2026)
    employees = store.employees_list(db)
    edit_id = request.args.get("edit", type=int)
    if edit_id is None or not 0 < edit_id <= 10 ** 9 or not store.employee_exists(db, edit_id):
        edit_id = employees[0]["id"] if employees else None
    saved = store.metric_row(db, edit_id, form_year) if edit_id else None
    nums = {key: (saved[col] if saved else 0) for key, col in FIELDS.items()}

    plan_dept = request.args.get("plan", type=int)
    if plan_dept is None or not 0 < plan_dept <= 10 ** 9 or not store.department_exists(db, plan_dept):
        plan_dept = f["dept_id"] or (f["depts"][0]["id"] if f["depts"] else None)
    plan_saved = store.plan_row(db, plan_dept, form_year) if plan_dept else None
    plan_nums = {key: (plan_saved[col] if plan_saved else 0) for key, col in FIELDS.items()}
    plan_table = store.plans_for_year(db, form_year)
    for r in plan_table:
        r["edit"] = url_for("dashboard", year=f["year"], dept=f["dept_arg"], sort=f["sort"],
                            dir="desc" if f["desc"] else "asc", plan=r["id"], _anchor="plan")

    return render_template(
        "dashboard.html", f=f, cards=cards, line=Markup(line), bars=Markup(bars), ring=Markup(ring),
        plan_rows=plan_rows, columns=columns, rows=rows, employees=employees,
        form={"employee": edit_id, "year": form_year, "nums": nums},
        plan_form={"dept": plan_dept, "year": form_year, "nums": plan_nums}, plan_table=plan_table,
        logo=find_logo(), subtitle=f"{period} · {dept_name}", line_note=f"Динамика за {years_word(len(f['years']))}",
        grants_total=fmt(round(sum(v for _, _, v in grants), 1)))


@app.route("/icon/<path:filename>")
def icon_file(filename):
    if Path(filename).suffix.lower() not in {".png", ".svg", ".webp", ".jpg", ".jpeg"}:
        abort(404)
    return send_from_directory(ICON_DIR, filename)


def back(**params):
    return redirect(url_for("dashboard", _anchor="entry", **params))


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user is not None:
        return redirect(url_for("dashboard"))
    if request.method == "GET":
        return render_template("login.html", login="", logo=find_logo())
    check_csrf()
    ip = request.remote_addr or "?"
    wait = lock_left(ip)
    if wait:
        flash(f"Слишком много попыток. Подождите {wait} с и повторите", "err")
        return render_template("login.html", login="", logo=find_logo()), 429
    login_name = request.form.get("login", "").strip()[:100]
    user = store.user_by_login(get_db(), login_name)
    if store.check_password(user, request.form.get("password", "")[:200]):
        FAILS.pop(ip, None)
        session.clear()
        session["uid"] = user["id"]
        flash("Вы вошли как администратор", "ok")
        return redirect(url_for("dashboard"))
    register_fail(ip)
    flash("Неверный логин или пароль", "err")
    return render_template("login.html", login=login_name, logo=find_logo()), 401


@app.post("/logout")
def logout():
    check_csrf()
    session.clear()
    flash("Вы вышли из системы", "ok")
    return redirect(url_for("dashboard"))


@app.post("/metrics")
@admin_required
def post_metrics():
    check_csrf()
    db = get_db()
    form = request.form
    try:
        emp_id = parse_number(form.get("employee"), 1, 10 ** 9)
        if not store.employee_exists(db, emp_id):
            raise ValueError
    except ValueError:
        flash("Выберите сотрудника", "err")
        return back()
    try:
        year = parse_number(form.get("year"), 2000, 2100)
    except ValueError:
        flash("Год: целое число от 2000 до 2100", "err")
        return back(edit=emp_id)
    values = {}
    for key in FIELDS:
        money = key == "grants"
        try:
            values[key] = parse_number(form.get(key), 0, 10000 if money else 100000, not money)
        except ValueError:
            kind = "неотрицательное число" if money else "целое неотрицательное число"
            flash(f"Поле «{LABELS[key]}»: введите {kind}", "err")
            return back(year=year, edit=emp_id)
    store.save_metrics(db, emp_id, year, values)
    flash("Сохранено. Панель обновлена.", "ok")
    return back(year=year, edit=emp_id)


@app.post("/targets")
@admin_required
def post_targets():
    check_csrf()
    db = get_db()
    try:
        dept_id = parse_number(request.form.get("dept"), 1, 10 ** 9)
        if not store.department_exists(db, dept_id):
            raise ValueError
    except ValueError:
        flash("Выберите подразделение", "err")
        return redirect(url_for("dashboard", _anchor="plan"))
    try:
        year = parse_number(request.form.get("year"), 2000, 2100)
    except ValueError:
        flash("Год: целое число от 2000 до 2100", "err")
        return redirect(url_for("dashboard", plan=dept_id, _anchor="plan"))
    values = {}
    for key in FIELDS:
        money = key == "grants"
        try:
            values[key] = parse_number(request.form.get(key), 0, 10000 if money else 100000, not money)
        except ValueError:
            kind = "неотрицательное число" if money else "целое неотрицательное число"
            flash(f"План, поле «{LABELS[key]}»: введите {kind}", "err")
            return redirect(url_for("dashboard", year=year, plan=dept_id, _anchor="plan"))
    store.save_plan(db, dept_id, year, values)
    flash("План сохранён. Процент выполнения пересчитан.", "ok")
    return redirect(url_for("dashboard", year=year, plan=dept_id, _anchor="plan"))


@app.post("/employees")
@admin_required
def post_employee():
    check_csrf()
    db = get_db()
    name = " ".join(request.form.get("name", "").split())
    if not 2 <= len(name) <= 100:
        flash("Имя сотрудника: от 2 до 100 символов", "err")
        return back()
    try:
        dept_id = parse_number(request.form.get("dept"), 1, 10 ** 9)
        if not store.department_exists(db, dept_id):
            raise ValueError
    except ValueError:
        flash("Выберите подразделение", "err")
        return back()
    if store.employee_name_taken(db, name):
        flash("Такой сотрудник уже есть", "err")
        return back()
    new_id = store.add_employee(db, name, dept_id)
    flash("Сотрудник добавлен. Теперь введите его показатели.", "ok")
    return back(edit=new_id)


def employee_or_none(db, emp_id):
    return store.employee_by_id(db, emp_id) if 0 < emp_id <= 10 ** 9 else None


@app.get("/employees/<int:emp_id>/delete")
@admin_required
def confirm_delete(emp_id):
    db = get_db()
    emp = employee_or_none(db, emp_id)
    if emp is None:
        flash("Сотрудник не найден", "err")
        return redirect(url_for("dashboard"))
    return render_template("confirm_delete.html", emp=emp, years=store.metric_years_count(db, emp_id),
                           logo=find_logo())


@app.post("/employees/<int:emp_id>/delete")
@admin_required
def delete_employee(emp_id):
    check_csrf()
    db = get_db()
    emp = employee_or_none(db, emp_id)
    if emp is None:
        flash("Сотрудник не найден", "err")
        return redirect(url_for("dashboard"))
    store.delete_employee(db, emp_id)
    flash(f"Сотрудник «{emp['name']}» удалён вместе с его показателями", "ok")
    return redirect(url_for("dashboard"))


def csv_number(value):
    return str(int(value)) if float(value).is_integer() else str(round(value, 1)).replace(".", ",")


def csv_text(value):
    value = str(value)
    return "'" + value if value[:1] in ("=", "+", "-", "@", "\t", "\r") else value


@app.route("/export.csv")
def export_csv():
    db = get_db()
    f = read_filters(db)
    fact = store.fact_totals(db, f["selected"], f["dept_id"])
    plan = store.plan_totals(db, f["selected"], f["dept_id"])
    dept_name = next((d["name"] for d in f["depts"] if d["id"] == f["dept_id"]), "Все подразделения")
    lines = [["Отчёт KPI научно-исследовательского отдела"],
             ["Период", "Все годы" if f["year"] == "all" else f["year"]],
             ["Подразделение", dept_name], [],
             ["Показатель", "Факт", "План", "Выполнение, %", "Статус"]]
    for key in FIELDS:
        pct = percent(fact[key], plan[key])
        lines.append([LABELS[key], csv_number(fact[key]), csv_number(plan[key]),
                      "" if pct is None else pct, STATUS[status_of(pct)][0]])
    lines += [[], ["Сотрудник", "Подразделение", "Публикации", "Цитирования", "Гранты, млн ₽", "Защиты", "Патенты"]]
    for r in store.employee_rows(db, f["selected"], f["dept_id"], f["sort"], f["desc"]):
        lines.append([r["name"], r["dept"], r["pub"], r["cit"], csv_number(r["grants"]), r["def"], r["pat"]])

    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    for line in lines:
        writer.writerow([csv_text(c) if isinstance(c, str) else c for c in line])
    name = f"kpi_{f['year']}_{'all' if f['dept_id'] is None else 'dept' + str(f['dept_id'])}.csv"
    return Response("\ufeff" + buffer.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.route("/api/kpi")
def api_kpi():
    return jsonify(store.export_all(get_db()))


if __name__ == "__main__":
    store.init_db()
    app.run(debug=True)
