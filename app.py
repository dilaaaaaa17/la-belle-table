
import os
import sqlite3
import secrets
from functools import wraps
from datetime import datetime

from dotenv import load_dotenv
load_dotenv()

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, abort, g
)
from werkzeug.security import generate_password_hash, check_password_hash


app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY")

if not app.config["SECRET_KEY"]:
    raise RuntimeError("SECRET_KEY wajib diatur melalui environment variable.")

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "false").lower() == "true",
    PERMANENT_SESSION_LIFETIME=1800,
    MAX_CONTENT_LENGTH=2 * 1024 * 1024,
)


DATABASE = os.environ.get("DATABASE_PATH", "./data/labelletable.db")

database_dir = os.path.dirname(DATABASE)

if database_dir:
    os.makedirs(database_dir, exist_ok=True)


# =========================
# DATA MENU
# =========================

MENU_SEED = [
    ("Escargots de Bourgogne", "Starter", "Siput khas Burgundy dengan mentega bawang putih dan peterseli.", 85000, "https://images.unsplash.com/photo-1547592180-85f173990554?w=900"),
    ("Soupe à l'Oignon", "Starter", "Sup bawang Prancis dengan roti panggang dan keju leleh.", 65000, "https://images.unsplash.com/photo-1547592166-23ac45744acd?w=900"),
    ("Salade Niçoise", "Starter", "Salad segar dengan tuna, telur, tomat, zaitun, dan sayuran.", 78000, "https://images.unsplash.com/photo-1512621776951-a57141f2e?w=900"),
    ("Gougères", "Starter", "Pastry keju Prancis yang ringan dan gurih.", 55000, "https://images.unsplash.com/photo-1509440159596-0249088772ff?w=900"),
    ("Bœuf Bourguignon", "Main Course", "Daging sapi yang dimasak perlahan dengan saus Burgundy dan sayuran.", 185000, "https://images.unsplash.com/photo-1544025162-d76694265947?w=900"),
    ("Coq au Vin", "Main Course", "Ayam dengan saus wine, jamur, dan bawang mutiara.", 165000, "https://images.unsplash.com/photo-1532550907401-a500c9a57435?w=900"),
    ("Confit de Canard", "Main Course", "Paha bebek yang dimasak perlahan hingga lembut dengan kulit renyah.", 195000, "https://images.unsplash.com/photo-1558030006-450675393462?w=900"),
    ("Ratatouille", "Main Course", "Hidangan sayuran Provence dengan tomat, terong, dan zucchini.", 125000, "https://images.unsplash.com/photo-1476124369491-e7addf5db371?w=900"),
    ("Crème Brûlée", "Dessert", "Custard vanila lembut dengan lapisan gula karamel.", 65000, "https://images.unsplash.com/photo-1470324161839-ce2bb6fa6bc3?w=900"),
    ("Tarte Tatin", "Dessert", "Tart apel karamel khas Prancis.", 70000, "https://images.unsplash.com/photo-1519915028121-7d3463d20b13?w=900"),
    ("Fondant au Chocolat", "Dessert", "Kue cokelat dengan bagian tengah yang meleleh.", 75000, "https://images.unsplash.com/photo-1606313564200-e75d5e30476c?w=900"),
    ("Mille-Feuille", "Dessert", "Pastry renyah berlapis krim vanila.", 68000, "https://images.unsplash.com/photo-1488477181946-6428a0291777?w=900"),
]


MENU_IMAGES = {
    name.lower(): image_url
    for name, category, description, price, image_url in MENU_SEED
}


CATEGORY_IMAGES = {
    "Starter": "https://images.unsplash.com/photo-1547592180-85f173990554?w=900",
    "Main Course": "https://images.unsplash.com/photo-1544025162-d76694265947?w=900",
    "Dessert": "https://images.unsplash.com/photo-1470324161839-ce2bb6fa6bc3?w=900",
}


def get_menu_image(name, category):
    return MENU_IMAGES.get(
        name.strip().lower(),
        CATEGORY_IMAGES.get(category, CATEGORY_IMAGES["Dessert"])
    )


# =========================
# DATABASE
# =========================

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE, timeout=10)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")

    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)

    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)

    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('admin','user'))
    );

    CREATE TABLE IF NOT EXISTS menus (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        description TEXT NOT NULL,
        price INTEGER NOT NULL CHECK(price >= 0),
        image_url TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_name TEXT NOT NULL,
        menu_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL CHECK(quantity > 0),
        notes TEXT,
        status TEXT NOT NULL DEFAULT 'Pending',
        created_at TEXT NOT NULL,
        FOREIGN KEY(menu_id) REFERENCES menus(id)
    );

    CREATE TABLE IF NOT EXISTS reservations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_name TEXT NOT NULL,
        email TEXT NOT NULL,
        reservation_date TEXT NOT NULL,
        reservation_time TEXT NOT NULL,
        guests INTEGER NOT NULL CHECK(guests > 0),
        notes TEXT,
        status TEXT NOT NULL DEFAULT 'Pending',
        created_at TEXT NOT NULL
    );
    """)

    for username, env_name, role in [
        (os.environ.get("ADMIN_USERNAME", "admin"), "ADMIN_PASSWORD", "admin"),
        (os.environ.get("USER_USERNAME", "customer"), "USER_PASSWORD", "user")
    ]:
        password = os.environ.get(env_name)

        if not password:
            db.close()
            raise RuntimeError(
                f"{env_name} wajib diatur melalui environment variable."
            )

        exists = db.execute(
            "SELECT id FROM users WHERE username=?", (username,)
        ).fetchone()

        if not exists:
            db.execute(
                "INSERT INTO users(username,password_hash,role) VALUES(?,?,?)",
                (username, generate_password_hash(password), role)
            )

    count = db.execute(
        "SELECT COUNT(*) FROM menus"
    ).fetchone()[0]

    if count == 0:
        db.executemany(
            "INSERT INTO menus(name,category,description,price,image_url) VALUES(?,?,?,?,?)",
            MENU_SEED
        )

    db.commit()
    db.close()


# =========================
# CSRF PROTECTION
# =========================

@app.before_request
def csrf_setup():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)


@app.context_processor
def inject_globals():
    return {"csrf_token": session.get("csrf_token", "")}


def csrf_protect():
    if request.method == "POST":
        token = request.form.get("csrf_token", "")

        if not token or not secrets.compare_digest(
            token, session.get("csrf_token", "")
        ):
            abort(400, "CSRF token tidak valid.")


@app.before_request
def check_csrf():
    csrf_protect()


# =========================
# AUTHENTICATION & ROLE
# =========================

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Silakan login terlebih dahulu.", "warning")
            return redirect(url_for("login"))

        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))

        if session.get("role") != "admin":
            abort(403)

        return view(*args, **kwargs)

    return wrapped


# =========================
# HALAMAN UTAMA
# =========================

@app.route("/")
def index():
    db = get_db()

    menus = db.execute(
        "SELECT * FROM menus ORDER BY category, name"
    ).fetchall()

    featured = db.execute(
        "SELECT * FROM menus ORDER BY id LIMIT 3"
    ).fetchall()

    return render_template(
        "index.html",
        menus=menus,
        featured=featured
    )


@app.route("/menu")
def menu():
    menus = get_db().execute(
        "SELECT * FROM menus ORDER BY category, name"
    ).fetchall()

    return render_template("menu.html", menus=menus)


# =========================
# LOGIN
# =========================

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = get_db().execute(
            "SELECT * FROM users WHERE username=?",
            (username,)
        ).fetchone()

        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session.permanent = True
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            session["csrf_token"] = secrets.token_hex(32)

            flash("Login berhasil. Selamat datang!", "success")

            return redirect(
                url_for("admin_dashboard")
                if user["role"] == "admin"
                else url_for("menu")
            )

        flash("Username atau password salah.", "danger")

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    flash("Kamu sudah logout.", "success")

    return redirect(url_for("index"))


# =========================
# ADMIN DASHBOARD
# =========================

@app.route("/admin")
@admin_required
def admin_dashboard():
    db = get_db()

    stats = {
        "menus": db.execute(
            "SELECT COUNT(*) FROM menus"
        ).fetchone()[0],

        "orders": db.execute(
            "SELECT COUNT(*) FROM orders"
        ).fetchone()[0],

        "reservations": db.execute(
            "SELECT COUNT(*) FROM reservations"
        ).fetchone()[0],
    }

    orders = db.execute("""
        SELECT orders.*, menus.name AS menu_name
        FROM orders
        JOIN menus ON menus.id=orders.menu_id
        ORDER BY orders.id DESC
        LIMIT 8
    """).fetchall()

    reservations = db.execute(
        "SELECT * FROM reservations ORDER BY id DESC LIMIT 8"
    ).fetchall()

    return render_template(
        "admin.html",
        stats=stats,
        orders=orders,
        reservations=reservations
    )


# =========================
# KELOLA MENU
# =========================

@app.route("/admin/menus", methods=["GET", "POST"])
@admin_required
def manage_menus():
    db = get_db()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "")
        description = request.form.get("description", "").strip()

        try:
            price = int(request.form.get("price", "0"))
        except ValueError:
            price = -1

        if (
            not name
            or category not in ["Starter", "Main Course", "Dessert"]
            or not description
            or price < 0
        ):
            flash("Periksa kembali data menu.", "danger")

        else:
            image_url = get_menu_image(name, category)

            db.execute(
                "INSERT INTO menus(name,category,description,price,image_url) VALUES(?,?,?,?,?)",
                (name, category, description, price, image_url)
            )

            db.commit()

            flash("Menu berhasil ditambahkan.", "success")

            return redirect(url_for("manage_menus"))

    menus = db.execute(
        "SELECT * FROM menus ORDER BY id DESC"
    ).fetchall()

    return render_template("manage_menus.html", menus=menus)


@app.route("/admin/menus/<int:menu_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_menu(menu_id):
    db = get_db()

    item = db.execute(
        "SELECT * FROM menus WHERE id=?", (menu_id,)
    ).fetchone()

    if not item:
        abort(404)

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "")
        description = request.form.get("description", "").strip()

        try:
            price = int(request.form.get("price", "0"))
        except ValueError:
            price = -1

        if (
            not name
            or category not in ["Starter", "Main Course", "Dessert"]
            or not description
            or price < 0
        ):
            flash("Data menu tidak valid.", "danger")

        else:
            image_url = get_menu_image(name, category)

            db.execute(
                """UPDATE menus
                SET name=?, category=?, description=?, price=?, image_url=?
                WHERE id=?""",
                (name, category, description, price, image_url, menu_id)
            )

            db.commit()

            flash("Menu berhasil diperbarui.", "success")

            return redirect(url_for("manage_menus"))

    return render_template("edit_menu.html", item=item)


@app.route("/admin/menus/<int:menu_id>/delete", methods=["POST"])
@admin_required
def delete_menu(menu_id):
    db = get_db()

    used = db.execute(
        "SELECT id FROM orders WHERE menu_id=?", (menu_id,)
    ).fetchone()

    if used:
        flash(
            "Menu tidak dapat dihapus karena sudah memiliki riwayat pesanan.",
            "warning"
        )

    else:
        db.execute(
            "DELETE FROM menus WHERE id=?", (menu_id,)
        )

        db.commit()

        flash("Menu berhasil dihapus.", "success")

    return redirect(url_for("manage_menus"))


# =========================
# PEMESANAN MAKANAN
# =========================

@app.route("/order", methods=["GET", "POST"])
@login_required
def order():
    db = get_db()

    menus = db.execute(
        "SELECT * FROM menus ORDER BY name"
    ).fetchall()

    if request.method == "POST":
        customer = request.form.get("customer_name", "").strip()
        notes = request.form.get("notes", "").strip()

        try:
            menu_id = int(request.form.get("menu_id", "0"))
            quantity = int(request.form.get("quantity", "0"))
        except ValueError:
            menu_id, quantity = 0, 0

        exists = db.execute(
            "SELECT id FROM menus WHERE id=?", (menu_id,)
        ).fetchone()

        if not customer or not exists or not 1 <= quantity <= 50:
            flash("Data pesanan tidak valid.", "danger")

        else:
            db.execute("""
                INSERT INTO orders
                (customer_name, menu_id, quantity, notes, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (
                customer,
                menu_id,
                quantity,
                notes,
                datetime.now().isoformat(timespec="minutes")
            ))

            db.commit()

            flash("Pesanan berhasil dicatat.", "success")

            return redirect(url_for("orders"))

    return render_template("order.html", menus=menus)


# =========================
# DAFTAR PESANAN
# =========================

@app.route("/orders")
@login_required
def orders():
    db = get_db()

    order_list = db.execute("""
        SELECT orders.*, menus.name AS menu_name,
               menus.price AS menu_price
        FROM orders
        JOIN menus ON orders.menu_id = menus.id
        ORDER BY orders.id DESC
    """).fetchall()

    return render_template(
        "orders.html",
        orders=order_list
    )


# =========================
# EDIT PESANAN
# =========================

@app.route("/orders/<int:order_id>/edit", methods=["GET", "POST"])
@login_required
def edit_order(order_id):
    db = get_db()

    order = db.execute(
        "SELECT * FROM orders WHERE id=?",
        (order_id,)
    ).fetchone()

    if not order:
        flash("Pesanan tidak ditemukan.", "danger")
        return redirect(url_for("orders"))

    menus = db.execute(
        "SELECT * FROM menus ORDER BY name"
    ).fetchall()

    if request.method == "POST":
        customer = request.form.get("customer_name", "").strip()
        notes = request.form.get("notes", "").strip()

        try:
            menu_id = int(request.form.get("menu_id", "0"))
            quantity = int(request.form.get("quantity", "0"))
        except ValueError:
            menu_id, quantity = 0, 0

        exists = db.execute(
            "SELECT id FROM menus WHERE id=?",
            (menu_id,)
        ).fetchone()

        if not customer or not exists or not 1 <= quantity <= 50:
            flash("Data pesanan tidak valid.", "danger")

        else:
            db.execute("""
                UPDATE orders
                SET customer_name=?, menu_id=?, quantity=?, notes=?
                WHERE id=?
            """, (
                customer,
                menu_id,
                quantity,
                notes,
                order_id
            ))

            db.commit()

            flash("Pesanan berhasil diperbarui.", "success")

            return redirect(url_for("orders"))

    return render_template(
        "edit_order.html",
        order=order,
        menus=menus
    )


# =========================
# HAPUS PESANAN
# =========================

@app.route("/orders/<int:order_id>/delete", methods=["POST"])
@login_required
def delete_order(order_id):
    db = get_db()

    order = db.execute(
        "SELECT id FROM orders WHERE id=?",
        (order_id,)
    ).fetchone()

    if order:
        db.execute(
            "DELETE FROM orders WHERE id=?",
            (order_id,)
        )

        db.commit()

        flash("Pesanan berhasil dihapus.", "success")

    else:
        flash("Pesanan tidak ditemukan.", "danger")

    return redirect(url_for("orders"))


# =========================
# RESERVASI
# =========================

@app.route("/reservation", methods=["GET", "POST"])
def reservation():
    if request.method == "POST":
        customer = request.form.get("customer_name", "").strip()
        email = request.form.get("email", "").strip()
        date = request.form.get("reservation_date", "")
        time = request.form.get("reservation_time", "")
        notes = request.form.get("notes", "").strip()

        try:
            guests = int(request.form.get("guests", "0"))
        except ValueError:
            guests = 0

        if (
            not customer
            or "@" not in email
            or not date
            or not time
            or not 1 <= guests <= 20
        ):
            flash("Mohon periksa kembali data reservasi.", "danger")

        else:
            get_db().execute("""
                INSERT INTO reservations
                (customer_name, email, reservation_date,
                 reservation_time, guests, notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                customer,
                email,
                date,
                time,
                guests,
                notes,
                datetime.now().isoformat(timespec="minutes")
            ))

            get_db().commit()

            flash("Permintaan reservasi berhasil dikirim.", "success")

            return redirect(url_for("index"))

    return render_template("reservation.html")


# =========================
# ERROR HANDLER
# =========================

@app.errorhandler(403)
def forbidden(error):
    return render_template(
        "error.html",
        code=403,
        message="Access denied. Akun kamu tidak memiliki izin untuk halaman ini."
    ), 403


@app.errorhandler(404)
def not_found(error):
    return render_template(
        "error.html",
        code=404,
        message="Halaman yang kamu cari tidak ditemukan."
    ), 404


# =========================
# SECURITY HEADERS
# =========================

@app.after_request
def security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

    response.headers["Content-Security-Policy"] = (
        "default-src 'self' https://images.unsplash.com; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; "
        "img-src 'self' https://images.unsplash.com data:; "
        "script-src 'self' 'unsafe-inline';"
    )

    return response


# =========================
# MENJALANKAN APLIKASI
# =========================

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=False)