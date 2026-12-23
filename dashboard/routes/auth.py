import secrets
import time

from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash

from config import LOCK_SECONDS, MAX_FAILED_LOGINS, SERVER_START
from db import queries
from routes.common import get_db

auth_bp = Blueprint("auth", __name__)

failed_logins = {}


@auth_bp.before_app_request
def prepare_request():
    g.user = None
    if request.endpoint == "static":
        return

    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)

    if request.method == "POST" and request.form.get("csrf") != session["csrf"]:
        abort(400)

    user_id = session.get("user_id")
    if user_id is None:
        return
    if session.get("start") != SERVER_START:
        session.pop("user_id")
        return
    g.user = queries.get_user_by_id(get_db(), user_id)
    if g.user is None:
        session.pop("user_id")


@auth_bp.app_context_processor
def add_to_templates():
    return {"user": g.get("user"), "csrf_token": session.get("csrf", "")}


def seconds_to_wait(ip):
    info = failed_logins.get(ip)
    if info is None or info["until"] <= time.time():
        return 0
    return int(info["until"] - time.time()) + 1


def add_failed_login(ip):
    info = failed_logins.get(ip, {"count": 0, "until": 0})
    if info["until"] and info["until"] <= time.time():
        info = {"count": 0, "until": 0}
    info["count"] += 1
    if info["count"] >= MAX_FAILED_LOGINS:
        info["until"] = time.time() + LOCK_SECONDS
    failed_logins[ip] = info


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user is not None:
        return redirect(url_for("dashboard.show_dashboard"))
    if request.method == "GET":
        return render_template("login.html", login_name="")

    ip = request.remote_addr
    wait = seconds_to_wait(ip)
    if wait > 0:
        flash("Слишком много попыток. Подождите " + str(wait) + " с и повторите", "danger")
        return render_template("login.html", login_name=""), 429

    login_name = request.form.get("login", "").strip()[:100]
    password = request.form.get("password", "")[:200]
    user = queries.get_user_by_login(get_db(), login_name)

    if user is not None and check_password_hash(user.password_hash, password):
        failed_logins.pop(ip, None)
        session.clear()
        session["user_id"] = user.id
        session["start"] = SERVER_START
        flash("Вы вошли как администратор", "success")
        return redirect(url_for("dashboard.show_dashboard"))

    add_failed_login(ip)
    flash("Неверный логин или пароль", "danger")
    return render_template("login.html", login_name=login_name), 401


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Вы вышли из системы", "success")
    return redirect(url_for("dashboard.show_dashboard"))
