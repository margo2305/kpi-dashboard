from flask import g, request

from db import queries
from db.database import session_local

SORT_KEYS = ["full_name", "department", "publications", "citations", "grants", "defenses", "patents"]


def get_db():
    if "db" not in g:
        g.db = session_local()
    return g.db


def close_db(error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def get_filters(db):
    years = queries.get_years(db)
    departments = queries.get_departments(db)

    year_text = request.args.get("year", "")
    if year_text == "all":
        year = "all"
    elif year_text.isdigit() and int(year_text) in years:
        year = int(year_text)
    elif years:
        year = years[-1]
    else:
        year = "all"

    department_id = None
    department_text = request.args.get("dept", "")
    if department_text.isdigit():
        for department in departments:
            if department.id == int(department_text):
                department_id = department.id

    sort_key = request.args.get("sort", "publications")
    if sort_key not in SORT_KEYS:
        sort_key = "publications"

    filters = {
        "years": years,
        "departments": departments,
        "year": year,
        "department_id": department_id,
        "dept_param": "all" if department_id is None else department_id,
        "sort": sort_key,
        "descending": request.args.get("dir", "desc") != "asc",
        "selected_years": years if year == "all" else [year],
    }
    filters["dir_param"] = "desc" if filters["descending"] else "asc"
    return filters
