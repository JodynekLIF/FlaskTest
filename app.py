"""
Archiver — Flask backend (s autentizací)
=========================================

Spuštění:
    cd backend
    pip install -r requirements.txt
    python seed.py          # vytvoří DB + uživatele jodynek/jodynek
    python app.py

Auth:
    GET    /login                  — přihlašovací stránka
    POST   /login                  — odeslání formuláře (form-data)
    POST   /api/login              — JSON přihlášení (vrací uživatele)
    POST   /api/logout             — odhlášení
    GET    /api/me                 — info o aktuálně přihlášeném uživateli

API (vše vyžaduje přihlášení):
    GET    /                       — hlavní stránka
    GET    /api/sections           — sekce
    GET    /api/items              — položky (filtry: ?section=1&status=open&q=...)
    GET    /api/items/<id>
    POST   /api/items
    PATCH  /api/items/<id>
    DELETE /api/items/<id>
    GET    /api/stats
    GET    /api/health             — health check (nevyžaduje login)
"""

from __future__ import annotations

import os
from datetime import datetime
from functools import wraps

from flask import (
    Flask, jsonify, render_template, request, redirect, url_for, abort, flash,
)
from flask_login import (
    LoginManager, login_user, logout_user, login_required, current_user,
)

from db import init_db, SessionLocal
from models import Store, User


# ───────────────────────────── app ─────────────────────────────
app = Flask(__name__, static_folder="static", template_folder="templates")
app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY",
    "dev-only-change-me-in-production-please",
)

init_db()
store = Store()

# ─────────────────────── Flask-Login ───────────────────────────
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Přihlaste se prosím."
login_manager.login_message_category = "info"


@login_manager.user_loader
def load_user(user_id: str):
    with SessionLocal() as s:
        return s.get(User, int(user_id))


@login_manager.unauthorized_handler
def unauthorized():
    """Pro API vrátí 401 JSON, pro stránky redirect na /login."""
    if request.path.startswith("/api/"):
        return jsonify({"error": "unauthorized"}), 401
    return redirect(url_for("login", next=request.path))


def api_login_required(fn):
    """API verze @login_required — vrací 401 místo redirectu."""
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify({"error": "unauthorized"}), 401
        return fn(*args, **kwargs)
    return wrapped


# ───────────────────────── auth views ──────────────────────────
@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    error = None
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        user = _authenticate(username, password)
        if user:
            login_user(user, remember=True)
            nxt = request.args.get("next") or url_for("index")
            return redirect(nxt)
        error = "Neplatné přihlašovací údaje."

    return render_template("login.html", error=error)


@app.post("/logout")
@app.get("/logout")
def logout():
    logout_user()
    return redirect(url_for("login"))


@app.post("/api/login")
def api_login():
    data = request.get_json(silent=True) or {}
    user = _authenticate(data.get("username", ""), data.get("password", ""))
    if not user:
        return jsonify({"error": "Neplatné údaje"}), 401
    login_user(user, remember=True)
    return jsonify({"user": user.to_dict()})


@app.post("/api/logout")
def api_logout():
    logout_user()
    return jsonify({"ok": True})


@app.get("/api/me")
@api_login_required
def api_me():
    # current_user je proxy; abychom mohli volat to_dict, musíme načíst znovu
    with SessionLocal() as s:
        u = s.get(User, current_user.id)
        return jsonify(u.to_dict() if u else None)


def _authenticate(username: str, password: str) -> User | None:
    username = (username or "").strip().lower()
    if not username or not password:
        return None
    with SessionLocal() as s:
        user = s.query(User).filter(User.username == username).first()
        if user and user.check_password(password):
            return user
    return None


# ───────────────────────── main view ───────────────────────────
@app.route("/")
@login_required
def index():
    sections = store.sections()
    counts = {s["id"]: store.count_in_section(s["id"]) for s in sections}
    return render_template(
        "index.html",
        sections=sections,
        counts=counts,
        user=current_user,
    )


# ─────────────────────────── API ───────────────────────────────
@app.get("/api/health")
def health():
    return jsonify({"ok": True, "time": datetime.utcnow().isoformat() + "Z"})


@app.get("/api/sections")
@api_login_required
def api_sections():
    sections = store.sections()
    for s in sections:
        s["count"] = store.count_in_section(s["id"])
    return jsonify(sections)


@app.get("/api/items")
@api_login_required
def api_items_list():
    section = request.args.get("section", type=int)
    status = request.args.get("status")
    q = request.args.get("q", "").strip()
    items = store.items_filtered(section=section, status=status, q=q or None)
    return jsonify(items)


@app.get("/api/items/<int:item_id>")
@api_login_required
def api_item_detail(item_id: int):
    item = store.get(item_id)
    if not item:
        abort(404, description="Položka nenalezena")
    return jsonify(item)


@app.post("/api/items")
@api_login_required
def api_item_create():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "title je povinný"}), 400

    # autora odvodíme z aktuálně přihlášeného uživatele
    who = data.get("who")
    if not who and current_user.is_authenticated:
        who = [current_user.initials or current_user.username[:2].upper()]

    item = store.create({
        "title":   title,
        "sub":     (data.get("sub") or "").strip(),
        "section": int(data.get("section", 1)),
        "status":  data.get("status", "open"),
        "tag":     data.get("tag", "Návrh"),
        "tagN":    int(data.get("tagN", 1)),
        "who":     who or [],
    })
    return jsonify(item), 201


@app.patch("/api/items/<int:item_id>")
@api_login_required
def api_item_update(item_id: int):
    data = request.get_json(silent=True) or {}
    item = store.update(item_id, data)
    if not item:
        abort(404, description="Položka nenalezena")
    return jsonify(item)


@app.delete("/api/items/<int:item_id>")
@api_login_required
def api_item_delete(item_id: int):
    ok = store.delete(item_id)
    if not ok:
        abort(404, description="Položka nenalezena")
    return ("", 204)


@app.get("/api/stats")
@api_login_required
def api_stats():
    items = store.items()
    return jsonify({
        "total":  len(items),
        "open":   sum(1 for i in items if i["status"] == "open"),
        "review": sum(1 for i in items if i["status"] == "review"),
        "done":   sum(1 for i in items if i["status"] == "done"),
        "by_section": {
            s["id"]: store.count_in_section(s["id"]) for s in store.sections()
        },
    })


# ───────────────────────── errors ──────────────────────────────
@app.errorhandler(404)
def not_found(e):
    if request.path.startswith("/api/"):
        return jsonify({"error": str(e.description)}), 404
    return ("Stránka nenalezena", 404)


@app.errorhandler(400)
def bad_request(e):
    return jsonify({"error": str(e.description)}), 400


# ───────────────────────────── run ─────────────────────────────
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
