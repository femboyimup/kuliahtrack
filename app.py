import os
import re
import secrets
from contextlib import contextmanager
from datetime import datetime
from functools import wraps

import mysql.connector
from dotenv import load_dotenv
from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from mysql.connector import Error
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()

app = Flask(__name__)

# [Backend #21] Environment-based configuration & hardened session cookies
app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY", "dev_fallback_secret_key_ubah_di_production_2026"
)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("FLASK_COOKIE_SECURE", "False").lower() == "true",
)

DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "port": int(os.environ.get("DB_PORT", 3306)),
    "user": os.environ.get("DB_USER", "root"),
    "password": os.environ.get("DB_PASSWORD", ""),
    "database": os.environ.get("DB_NAME", "db_manajemen_kuliah"),
}

HARI_LIST = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu"]
JENIS_KELAS_LIST = ["Teori", "Praktikum"]
PRIORITAS_LIST = [
    "Mendesak & Penting",
    "Penting",
    "Mendesak",
    "Tidak Mendesak",
]
STATUS_LIST = ["Belum Dikerjakan", "Sedang Dikerjakan", "Selesai"]

EMAIL_REGEX = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
HEX_COLOR_REGEX = re.compile(r"^#[0-9a-fA-F]{6}$")


# [Backend #23] Context manager for automatic commit, rollback, and connection cleanup
def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


@contextmanager
def get_db_cursor(dictionary=True):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=dictionary)
    try:
        yield conn, cursor
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


# [Backend #20] Built-in CSRF protection for all state-changing POST requests
def generate_csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


@app.context_processor
def inject_globals():
    return {
        "csrf_token": generate_csrf_token,
    }


@app.before_request
def verify_csrf():
    if request.method == "POST":
        session_token = session.get("csrf_token")
        form_token = request.form.get("csrf_token") or request.headers.get("X-CSRFToken")
        if not session_token or not form_token or not secrets.compare_digest(session_token, form_token):
            if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
                return jsonify({"success": False, "message": "Token keamanan (CSRF) tidak valid. Muat ulang halaman."}), 403
            flash("Sesi formulir kedaluwarsa atau tidak valid. Silakan coba lagi.", "danger")
            return redirect(request.referrer or url_for("login"))


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "id_pengguna" not in session:
            flash("Silakan login terlebih dahulu.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)

    return decorated_function


# [Backend #24] Reusable ownership verification helper
def is_matkul_owned(cursor, id_matkul, user_id):
    if not id_matkul:
        return False
    cursor.execute(
        "SELECT id_matkul FROM mata_kuliah WHERE id_matkul = %s AND id_pengguna = %s",
        (id_matkul, user_id),
    )
    return cursor.fetchone() is not None


# [Backend #22] Safe date/time parsing helpers
def parse_time_str(time_str):
    if not time_str:
        return None
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(time_str.strip(), fmt).time()
        except ValueError:
            continue
    return None


def parse_datetime_str(dt_str):
    if not dt_str:
        return None
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(dt_str.strip(), fmt)
        except ValueError:
            continue
    return None


# [Backend #25] Global error handlers
@app.errorhandler(mysql.connector.Error)
def handle_db_error(err):
    app.logger.error(f"Database error: {err}")
    if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
        return jsonify({"success": False, "message": "Gangguan koneksi basis data. Silakan coba beberapa saat lagi."}), 500
    return (
        render_template(
            "error.html",
            code=500,
            title="Gangguan Koneksi Basis Data",
            message="Sistem tidak dapat terhubung ke server MySQL saat ini. Pastikan layanan database aktif lalu muat ulang halaman.",
        ),
        500,
    )


@app.errorhandler(404)
def handle_not_found(err):
    return (
        render_template(
            "error.html",
            code=404,
            title="Halaman Tidak Ditemukan",
            message="Tautan atau halaman yang Anda tuju tidak tersedia di KuliahTrack.",
        ),
        404,
    )


@app.errorhandler(500)
def handle_internal_error(err):
    return (
        render_template(
            "error.html",
            code=500,
            title="Terjadi Kesalahan Sistem",
            message="Terjadi kesalahan internal pada server. Silakan kembali ke halaman utama dan coba lagi.",
        ),
        500,
    )


# ==================== AUTENTIKASI ====================


@app.route("/register", methods=["GET", "POST"])
def register():
    if "id_pengguna" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        nama_lengkap = request.form.get("nama_lengkap", "").strip()
        nim = request.form.get("nim", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # [Backend #22] Server-side field, email format, and min-6 password validation
        if not nama_lengkap or not nim or not email or not password:
            flash("Semua kolom registrasi wajib diisi.", "danger")
            return render_template("register.html")

        if not EMAIL_REGEX.match(email):
            flash("Format alamat email tidak valid.", "danger")
            return render_template("register.html")

        if len(password) < 6:
            flash("Password minimal harus terdiri dari 6 karakter.", "danger")
            return render_template("register.html")

        hashed_pw = generate_password_hash(password)
        try:
            with get_db_cursor() as (_, cursor):
                cursor.execute(
                    """
                    INSERT INTO pengguna (nama_lengkap, nim, email, password)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (nama_lengkap, nim, email, hashed_pw),
                )
            flash("Registrasi berhasil! Silakan masuk dengan akun Anda.", "success")
            return redirect(url_for("login"))
        except mysql.connector.IntegrityError:
            flash("Email sudah terdaftar. Silakan gunakan email lain atau masuk.", "danger")
            return render_template("register.html")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if "id_pengguna" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Masukkan email dan password Anda.", "danger")
            return render_template("login.html")

        with get_db_cursor(dictionary=True) as (_, cursor):
            cursor.execute("SELECT * FROM pengguna WHERE email = %s", (email,))
            user = cursor.fetchone()

        if user and check_password_hash(user["password"], password):
            session["id_pengguna"] = user["id_pengguna"]
            session["nama_lengkap"] = user["nama_lengkap"]
            session["nim"] = user["nim"]
            flash(f"Selamat datang kembali, {user['nama_lengkap']}!", "success")
            return redirect(url_for("dashboard"))

        flash("Email atau password tidak valid.", "danger")

    return render_template("login.html")


@app.route("/logout", methods=["POST", "GET"])
@login_required
def logout():
    session.clear()
    flash("Anda telah keluar dari sistem.", "info")
    return redirect(url_for("login"))


# ==================== DASHBOARD ====================


@app.route("/")
@app.route("/dashboard")
@login_required
def dashboard():
    user_id = session["id_pengguna"]
    now = datetime.now()  # [Backend #14] Explicitly passed to template

    hari_map = {
        0: "Senin",
        1: "Selasa",
        2: "Rabu",
        3: "Kamis",
        4: "Jumat",
        5: "Sabtu",
        6: "Minggu",
    }
    hari_ini = hari_map[now.weekday()]
    is_libur = hari_ini == "Minggu"  # [Backend #27] Sunday context flag

    with get_db_cursor(dictionary=True) as (_, cursor):
        cursor.execute(
            "SELECT COUNT(*) AS total FROM mata_kuliah WHERE id_pengguna = %s",
            (user_id,),
        )
        total_matkul = cursor.fetchone()["total"]

        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM jadwal_kuliah j
            JOIN mata_kuliah m ON j.id_matkul = m.id_matkul
            WHERE m.id_pengguna = %s
            """,
            (user_id,),
        )
        total_jadwal = cursor.fetchone()["total"]

        cursor.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN t.status_pengerjaan != 'Selesai' THEN 1 ELSE 0 END), 0) AS aktif,
                COALESCE(SUM(CASE WHEN t.status_pengerjaan = 'Selesai' THEN 1 ELSE 0 END), 0) AS selesai
            FROM tugas t
            JOIN mata_kuliah m ON t.id_matkul = m.id_matkul
            WHERE m.id_pengguna = %s
            """,
            (user_id,),
        )
        tugas_stats = cursor.fetchone()
        tugas_aktif = int(tugas_stats["aktif"] or 0)
        tugas_selesai = int(tugas_stats["selesai"] or 0)

        # [Backend #15] Safe completion percentage calculation
        total_tugas = tugas_aktif + tugas_selesai
        persentase_selesai = round((tugas_selesai / total_tugas) * 100) if total_tugas > 0 else 0

        cursor.execute(
            """
            SELECT t.*, m.kode_matkul, m.nama_matkul, m.warna_label
            FROM tugas t
            JOIN mata_kuliah m ON t.id_matkul = m.id_matkul
            WHERE m.id_pengguna = %s
              AND t.status_pengerjaan != 'Selesai'
              AND (
                  (t.waktu_pengingat IS NOT NULL AND t.waktu_pengingat <= NOW())
                  OR t.tenggat_waktu <= DATE_ADD(NOW(), INTERVAL 3 DAY)
              )
            ORDER BY t.tenggat_waktu ASC
            LIMIT 6
            """,
            (user_id,),
        )
        pengingat_tugas = cursor.fetchall()

        jadwal_hari_ini = []
        if not is_libur:
            cursor.execute(
                """
                SELECT j.id_jadwal,
                       TIME_FORMAT(j.jam_mulai, '%H:%i') AS jam_mulai,
                       TIME_FORMAT(j.jam_selesai, '%H:%i') AS jam_selesai,
                       j.ruangan, j.jenis_kelas,
                       m.kode_matkul, m.nama_matkul, m.dosen_pengampu, m.warna_label
                FROM jadwal_kuliah j
                JOIN mata_kuliah m ON j.id_matkul = m.id_matkul
                WHERE m.id_pengguna = %s AND j.hari = %s
                ORDER BY j.jam_mulai ASC
                """,
                (user_id, hari_ini),
            )
            jadwal_hari_ini = cursor.fetchall()

    return render_template(
        "dashboard.html",
        now=now,
        hari_ini=hari_ini,
        is_libur=is_libur,
        total_matkul=total_matkul,
        total_jadwal=total_jadwal,
        tugas_aktif=tugas_aktif,
        tugas_selesai=tugas_selesai,
        total_tugas=total_tugas,
        persentase_selesai=persentase_selesai,
        pengingat_tugas=pengingat_tugas,
        jadwal_hari_ini=jadwal_hari_ini,
    )


# ==================== MATA KULIAH ====================


@app.route("/matkul", methods=["GET", "POST"])
@login_required
def matkul():
    user_id = session["id_pengguna"]

    if request.method == "POST":
        kode_matkul = request.form.get("kode_matkul", "").strip().upper()
        nama_matkul = request.form.get("nama_matkul", "").strip()
        sks = request.form.get("sks", type=int)
        dosen_pengampu = request.form.get("dosen_pengampu", "").strip()
        warna_label = request.form.get("warna_label", "#4f46e5").strip()

        if not HEX_COLOR_REGEX.match(warna_label):
            warna_label = "#4f46e5"

        if not kode_matkul or not nama_matkul or not sks or sks < 1 or sks > 12:
            flash("Kode mata kuliah, nama, dan SKS (1–12) wajib diisi dengan benar.", "danger")
            return redirect(url_for("matkul", focus=1))

        with get_db_cursor(dictionary=True) as (_, cursor):
            # [Backend #18] Prevent duplicate kode_matkul per user
            cursor.execute(
                "SELECT id_matkul FROM mata_kuliah WHERE id_pengguna = %s AND kode_matkul = %s",
                (user_id, kode_matkul),
            )
            if cursor.fetchone():
                flash(f"Kode mata kuliah '{kode_matkul}' sudah terdaftar pada akun Anda.", "warning")
                return redirect(url_for("matkul", focus=1))

            cursor.execute(
                """
                INSERT INTO mata_kuliah (id_pengguna, kode_matkul, nama_matkul, sks, dosen_pengampu, warna_label)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (user_id, kode_matkul, nama_matkul, sks, dosen_pengampu or None, warna_label),
            )

        flash("Mata kuliah berhasil ditambahkan.", "success")
        return redirect(url_for("matkul"))

    with get_db_cursor(dictionary=True) as (_, cursor):
        cursor.execute(
            "SELECT * FROM mata_kuliah WHERE id_pengguna = %s ORDER BY kode_matkul ASC",
            (user_id,),
        )
        daftar_matkul = cursor.fetchall()

    return render_template("matkul.html", daftar_matkul=daftar_matkul)


@app.route("/matkul/edit/<int:id_matkul>", methods=["POST"])
@login_required
def edit_matkul(id_matkul):
    user_id = session["id_pengguna"]
    kode_matkul = request.form.get("kode_matkul", "").strip().upper()
    nama_matkul = request.form.get("nama_matkul", "").strip()
    sks = request.form.get("sks", type=int)
    dosen_pengampu = request.form.get("dosen_pengampu", "").strip()
    warna_label = request.form.get("warna_label", "#4f46e5").strip()

    if not HEX_COLOR_REGEX.match(warna_label):
        warna_label = "#4f46e5"

    if not kode_matkul or not nama_matkul or not sks or sks < 1 or sks > 12:
        flash("Data pembaruan mata kuliah tidak valid.", "danger")
        return redirect(url_for("matkul"))

    with get_db_cursor(dictionary=True) as (_, cursor):
        # [Backend #18] Check duplicate kode_matkul excluding current record
        cursor.execute(
            """
            SELECT id_matkul FROM mata_kuliah
            WHERE id_pengguna = %s AND kode_matkul = %s AND id_matkul != %s
            """,
            (user_id, kode_matkul, id_matkul),
        )
        if cursor.fetchone():
            flash(f"Kode mata kuliah '{kode_matkul}' sudah digunakan mata kuliah lain.", "warning")
            return redirect(url_for("matkul"))

        cursor.execute(
            """
            UPDATE mata_kuliah
            SET kode_matkul = %s, nama_matkul = %s, sks = %s, dosen_pengampu = %s, warna_label = %s
            WHERE id_matkul = %s AND id_pengguna = %s
            """,
            (kode_matkul, nama_matkul, sks, dosen_pengampu or None, warna_label, id_matkul, user_id),
        )
        # [Backend #19] Verify rowcount
        if cursor.rowcount == 0:
            flash("Mata kuliah tidak ditemukan atau tidak ada perubahan data.", "warning")
        else:
            flash("Mata kuliah berhasil diperbarui.", "success")

    return redirect(url_for("matkul"))


@app.route("/matkul/delete/<int:id_matkul>", methods=["POST"])
@login_required
def delete_matkul(id_matkul):
    user_id = session["id_pengguna"]
    with get_db_cursor() as (_, cursor):
        cursor.execute(
            "DELETE FROM mata_kuliah WHERE id_matkul = %s AND id_pengguna = %s",
            (id_matkul, user_id),
        )
        # [Backend #19] Verify rowcount
        if cursor.rowcount == 0:
            flash("Mata kuliah tidak ditemukan atau sudah dihapus.", "warning")
        else:
            flash("Mata kuliah beserta jadwal dan tugas terkait telah dihapus.", "info")

    return redirect(url_for("matkul"))


# ==================== JADWAL KULIAH ====================


def has_schedule_conflict(cursor, user_id, hari, jam_mulai, jam_selesai, exclude_id_jadwal=None):
    """[Backend #16] Detect overlapping time intervals on the same day for a user."""
    query = """
        SELECT j.id_jadwal, m.kode_matkul, m.nama_matkul,
               TIME_FORMAT(j.jam_mulai, '%H:%i') AS jam_mulai,
               TIME_FORMAT(j.jam_selesai, '%H:%i') AS jam_selesai
        FROM jadwal_kuliah j
        JOIN mata_kuliah m ON j.id_matkul = m.id_matkul
        WHERE m.id_pengguna = %s
          AND j.hari = %s
          AND %s < j.jam_selesai
          AND %s > j.jam_mulai
    """
    params = [user_id, hari, jam_mulai.strftime("%H:%M:%S"), jam_selesai.strftime("%H:%M:%S")]
    if exclude_id_jadwal is not None:
        query += " AND j.id_jadwal != %s"
        params.append(exclude_id_jadwal)

    cursor.execute(query, tuple(params))
    return cursor.fetchone()


@app.route("/jadwal", methods=["GET", "POST"])
@login_required
def jadwal():
    user_id = session["id_pengguna"]

    if request.method == "POST":
        id_matkul = request.form.get("id_matkul", type=int)
        hari = request.form.get("hari", "").strip()
        jam_mulai_raw = request.form.get("jam_mulai", "")
        jam_selesai_raw = request.form.get("jam_selesai", "")
        ruangan = request.form.get("ruangan", "").strip()
        jenis_kelas = request.form.get("jenis_kelas", "").strip()

        jam_mulai = parse_time_str(jam_mulai_raw)
        jam_selesai = parse_time_str(jam_selesai_raw)

        if (
            hari not in HARI_LIST
            or jenis_kelas not in JENIS_KELAS_LIST
            or not jam_mulai
            or not jam_selesai
            or jam_mulai >= jam_selesai
        ):
            flash("Input jadwal tidak valid. Pastikan jam selesai lebih akhir dari jam mulai.", "danger")
            return redirect(url_for("jadwal", focus=1))

        with get_db_cursor(dictionary=True) as (_, cursor):
            if not is_matkul_owned(cursor, id_matkul, user_id):
                flash("Mata kuliah tidak valid.", "danger")
                return redirect(url_for("jadwal", focus=1))

            # [Backend #16] Check overlapping schedule
            conflict = has_schedule_conflict(cursor, user_id, hari, jam_mulai, jam_selesai)
            if conflict:
                flash(
                    f"Jadwal bentrok pada hari {hari} dengan {conflict['kode_matkul']} - {conflict['nama_matkul']} ({conflict['jam_mulai']}–{conflict['jam_selesai']}).",
                    "danger",
                )
                return redirect(url_for("jadwal", focus=1))

            cursor.execute(
                """
                INSERT INTO jadwal_kuliah (id_matkul, hari, jam_mulai, jam_selesai, ruangan, jenis_kelas)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    id_matkul,
                    hari,
                    jam_mulai.strftime("%H:%M:%S"),
                    jam_selesai.strftime("%H:%M:%S"),
                    ruangan or None,
                    jenis_kelas,
                ),
            )

        flash("Jadwal kuliah berhasil ditambahkan.", "success")
        return redirect(url_for("jadwal"))

    with get_db_cursor(dictionary=True) as (_, cursor):
        cursor.execute(
            "SELECT id_matkul, kode_matkul, nama_matkul FROM mata_kuliah WHERE id_pengguna = %s ORDER BY kode_matkul ASC",
            (user_id,),
        )
        daftar_matkul = cursor.fetchall()

        cursor.execute(
            """
            SELECT j.id_jadwal, j.id_matkul, j.hari,
                   TIME_FORMAT(j.jam_mulai, '%H:%i') AS jam_mulai,
                   TIME_FORMAT(j.jam_selesai, '%H:%i') AS jam_selesai,
                   j.ruangan, j.jenis_kelas,
                   m.kode_matkul, m.nama_matkul, m.dosen_pengampu, m.warna_label
            FROM jadwal_kuliah j
            JOIN mata_kuliah m ON j.id_matkul = m.id_matkul
            WHERE m.id_pengguna = %s
            ORDER BY FIELD(j.hari, 'Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu'), j.jam_mulai ASC
            """,
            (user_id,),
        )
        daftar_jadwal = cursor.fetchall()

    return render_template(
        "jadwal.html",
        daftar_matkul=daftar_matkul,
        daftar_jadwal=daftar_jadwal,
        hari_list=HARI_LIST,
        jenis_kelas_list=JENIS_KELAS_LIST,
    )


@app.route("/jadwal/edit/<int:id_jadwal>", methods=["POST"])
@login_required
def edit_jadwal(id_jadwal):
    user_id = session["id_pengguna"]
    id_matkul = request.form.get("id_matkul", type=int)
    hari = request.form.get("hari", "").strip()
    jam_mulai = parse_time_str(request.form.get("jam_mulai", ""))
    jam_selesai = parse_time_str(request.form.get("jam_selesai", ""))
    ruangan = request.form.get("ruangan", "").strip()
    jenis_kelas = request.form.get("jenis_kelas", "").strip()

    if (
        hari not in HARI_LIST
        or jenis_kelas not in JENIS_KELAS_LIST
        or not jam_mulai
        or not jam_selesai
        or jam_mulai >= jam_selesai
    ):
        flash("Perubahan jadwal tidak valid. Pastikan jam selesai lebih akhir dari jam mulai.", "danger")
        return redirect(url_for("jadwal"))

    with get_db_cursor(dictionary=True) as (_, cursor):
        if not is_matkul_owned(cursor, id_matkul, user_id):
            flash("Mata kuliah tidak valid.", "danger")
            return redirect(url_for("jadwal"))

        # [Backend #16] Conflict detection excluding current schedule
        conflict = has_schedule_conflict(
            cursor, user_id, hari, jam_mulai, jam_selesai, exclude_id_jadwal=id_jadwal
        )
        if conflict:
            flash(
                f"Jadwal bentrok pada hari {hari} dengan {conflict['kode_matkul']} - {conflict['nama_matkul']} ({conflict['jam_mulai']}–{conflict['jam_selesai']}).",
                "danger",
            )
            return redirect(url_for("jadwal"))

        cursor.execute(
            """
            UPDATE jadwal_kuliah j
            JOIN mata_kuliah m ON j.id_matkul = m.id_matkul
            SET j.id_matkul = %s, j.hari = %s, j.jam_mulai = %s, j.jam_selesai = %s,
                j.ruangan = %s, j.jenis_kelas = %s
            WHERE j.id_jadwal = %s AND m.id_pengguna = %s
            """,
            (
                id_matkul,
                hari,
                jam_mulai.strftime("%H:%M:%S"),
                jam_selesai.strftime("%H:%M:%S"),
                ruangan or None,
                jenis_kelas,
                id_jadwal,
                user_id,
            ),
        )
        # [Backend #19] Verify rowcount
        if cursor.rowcount == 0:
            flash("Jadwal kuliah tidak ditemukan atau tidak ada perubahan data.", "warning")
        else:
            flash("Jadwal kuliah berhasil diperbarui.", "success")

    return redirect(url_for("jadwal"))


@app.route("/jadwal/delete/<int:id_jadwal>", methods=["POST"])
@login_required
def delete_jadwal(id_jadwal):
    user_id = session["id_pengguna"]
    with get_db_cursor() as (_, cursor):
        cursor.execute(
            """
            DELETE j FROM jadwal_kuliah j
            JOIN mata_kuliah m ON j.id_matkul = m.id_matkul
            WHERE j.id_jadwal = %s AND m.id_pengguna = %s
            """,
            (id_jadwal, user_id),
        )
        # [Backend #19] Verify rowcount
        if cursor.rowcount == 0:
            flash("Jadwal kuliah tidak ditemukan atau sudah dihapus.", "warning")
        else:
            flash("Jadwal kuliah berhasil dihapus.", "info")

    return redirect(url_for("jadwal"))


# ==================== DAFTAR TUGAS ====================


@app.route("/tugas", methods=["GET", "POST"])
@login_required
def tugas():
    user_id = session["id_pengguna"]

    if request.method == "POST":
        id_matkul = request.form.get("id_matkul", type=int)
        judul_tugas = request.form.get("judul_tugas", "").strip()
        deskripsi = request.form.get("deskripsi", "").strip()
        tenggat_raw = request.form.get("tenggat_waktu", "")
        tingkat_prioritas = request.form.get("tingkat_prioritas", "").strip()
        status_pengerjaan = request.form.get("status_pengerjaan", "").strip()
        pengingat_raw = request.form.get("waktu_pengingat", "").strip()

        tenggat_dt = parse_datetime_str(tenggat_raw)
        pengingat_dt = parse_datetime_str(pengingat_raw) if pengingat_raw else None

        if (
            not judul_tugas
            or not tenggat_dt
            or (pengingat_raw and not pengingat_dt)
            or tingkat_prioritas not in PRIORITAS_LIST
            or status_pengerjaan not in STATUS_LIST
        ):
            flash("Input tugas tidak valid. Lengkapi mata kuliah, judul, dan tenggat waktu.", "danger")
            return redirect(url_for("tugas", focus=1))

        # [Backend #17] Reminder must not exceed deadline
        if pengingat_dt and pengingat_dt > tenggat_dt:
            flash("Waktu pengingat tidak boleh melewati tenggat waktu pengumpulan tugas.", "danger")
            return redirect(url_for("tugas", focus=1))

        with get_db_cursor(dictionary=True) as (_, cursor):
            if not is_matkul_owned(cursor, id_matkul, user_id):
                flash("Mata kuliah tidak valid.", "danger")
                return redirect(url_for("tugas", focus=1))

            cursor.execute(
                """
                INSERT INTO tugas (id_matkul, judul_tugas, deskripsi, tenggat_waktu, tingkat_prioritas, status_pengerjaan, waktu_pengingat)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    id_matkul,
                    judul_tugas,
                    deskripsi or None,
                    tenggat_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    tingkat_prioritas,
                    status_pengerjaan,
                    pengingat_dt.strftime("%Y-%m-%d %H:%M:%S") if pengingat_dt else None,
                ),
            )

        flash("Tugas berhasil ditambahkan.", "success")
        return redirect(url_for("tugas"))

    filter_prioritas = request.args.get("prioritas", "").strip()
    filter_status = request.args.get("status", "").strip()

    query = """
        SELECT t.*, m.kode_matkul, m.nama_matkul, m.warna_label
        FROM tugas t
        JOIN mata_kuliah m ON t.id_matkul = m.id_matkul
        WHERE m.id_pengguna = %s
    """
    params = [user_id]

    if filter_prioritas in PRIORITAS_LIST:
        query += " AND t.tingkat_prioritas = %s"
        params.append(filter_prioritas)
    else:
        filter_prioritas = ""

    if filter_status in STATUS_LIST:
        query += " AND t.status_pengerjaan = %s"
        params.append(filter_status)
    else:
        filter_status = ""

    query += """
        ORDER BY
            CASE WHEN t.status_pengerjaan = 'Selesai' THEN 1 ELSE 0 END ASC,
            FIELD(t.tingkat_prioritas, 'Mendesak & Penting', 'Penting', 'Mendesak', 'Tidak Mendesak'),
            t.tenggat_waktu ASC
    """

    with get_db_cursor(dictionary=True) as (_, cursor):
        cursor.execute(query, tuple(params))
        daftar_tugas = cursor.fetchall()

        cursor.execute(
            "SELECT id_matkul, kode_matkul, nama_matkul FROM mata_kuliah WHERE id_pengguna = %s ORDER BY kode_matkul ASC",
            (user_id,),
        )
        daftar_matkul = cursor.fetchall()

    return render_template(
        "tugas.html",
        now=datetime.now(),
        daftar_tugas=daftar_tugas,
        daftar_matkul=daftar_matkul,
        prioritas_list=PRIORITAS_LIST,
        status_list=STATUS_LIST,
        filter_prioritas=filter_prioritas,
        filter_status=filter_status,
    )


@app.route("/tugas/edit/<int:id_tugas>", methods=["POST"])
@login_required
def edit_tugas(id_tugas):
    user_id = session["id_pengguna"]
    id_matkul = request.form.get("id_matkul", type=int)
    judul_tugas = request.form.get("judul_tugas", "").strip()
    deskripsi = request.form.get("deskripsi", "").strip()
    tenggat_raw = request.form.get("tenggat_waktu", "")
    tingkat_prioritas = request.form.get("tingkat_prioritas", "").strip()
    status_pengerjaan = request.form.get("status_pengerjaan", "").strip()
    pengingat_raw = request.form.get("waktu_pengingat", "").strip()

    tenggat_dt = parse_datetime_str(tenggat_raw)
    pengingat_dt = parse_datetime_str(pengingat_raw) if pengingat_raw else None

    if (
        not judul_tugas
        or not tenggat_dt
        or (pengingat_raw and not pengingat_dt)
        or tingkat_prioritas not in PRIORITAS_LIST
        or status_pengerjaan not in STATUS_LIST
    ):
        flash("Pembaruan tugas tidak valid.", "danger")
        return redirect(url_for("tugas"))

    # [Backend #17] Reminder must not exceed deadline
    if pengingat_dt and pengingat_dt > tenggat_dt:
        flash("Waktu pengingat tidak boleh melewati tenggat waktu pengumpulan tugas.", "danger")
        return redirect(url_for("tugas"))

    with get_db_cursor(dictionary=True) as (_, cursor):
        if not is_matkul_owned(cursor, id_matkul, user_id):
            flash("Mata kuliah tidak valid.", "danger")
            return redirect(url_for("tugas"))

        cursor.execute(
            """
            UPDATE tugas t
            JOIN mata_kuliah m ON t.id_matkul = m.id_matkul
            SET t.id_matkul = %s, t.judul_tugas = %s, t.deskripsi = %s,
                t.tenggat_waktu = %s, t.tingkat_prioritas = %s,
                t.status_pengerjaan = %s, t.waktu_pengingat = %s
            WHERE t.id_tugas = %s AND m.id_pengguna = %s
            """,
            (
                id_matkul,
                judul_tugas,
                deskripsi or None,
                tenggat_dt.strftime("%Y-%m-%d %H:%M:%S"),
                tingkat_prioritas,
                status_pengerjaan,
                pengingat_dt.strftime("%Y-%m-%d %H:%M:%S") if pengingat_dt else None,
                id_tugas,
                user_id,
            ),
        )
        # [Backend #19] Verify rowcount
        if cursor.rowcount == 0:
            flash("Tugas tidak ditemukan atau tidak ada perubahan data.", "warning")
        else:
            flash("Tugas berhasil diperbarui.", "success")

    return redirect(url_for("tugas"))


# [Backend #26] Hybrid endpoint supporting both AJAX JSON & standard form POST
@app.route("/tugas/status/<int:id_tugas>", methods=["POST"])
@login_required
def update_status_tugas(id_tugas):
    user_id = session["id_pengguna"]
    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json

    if request.is_json:
        data = request.get_json(silent=True) or {}
        status_baru = str(data.get("status_pengerjaan", "")).strip()
    else:
        status_baru = request.form.get("status_pengerjaan", "").strip()

    if status_baru not in STATUS_LIST:
        if is_ajax:
            return jsonify({"success": False, "message": "Status pengerjaan tidak valid."}), 400
        flash("Status pengerjaan tidak valid.", "danger")
        return redirect(url_for("tugas"))

    with get_db_cursor() as (_, cursor):
        cursor.execute(
            """
            UPDATE tugas t
            JOIN mata_kuliah m ON t.id_matkul = m.id_matkul
            SET t.status_pengerjaan = %s
            WHERE t.id_tugas = %s AND m.id_pengguna = %s
            """,
            (status_baru, id_tugas, user_id),
        )
        updated = cursor.rowcount > 0

    if is_ajax:
        if not updated:
            return jsonify({"success": False, "message": "Tugas tidak ditemukan atau status tidak berubah."}), 404
        return jsonify({"success": True, "status": status_baru, "message": "Status tugas diperbarui."})

    if not updated:
        flash("Tugas tidak ditemukan.", "warning")
    else:
        flash("Status pengerjaan tugas diperbarui.", "success")
    return redirect(url_for("tugas"))


@app.route("/tugas/delete/<int:id_tugas>", methods=["POST"])
@login_required
def delete_tugas(id_tugas):
    user_id = session["id_pengguna"]
    with get_db_cursor() as (_, cursor):
        cursor.execute(
            """
            DELETE t FROM tugas t
            JOIN mata_kuliah m ON t.id_matkul = m.id_matkul
            WHERE t.id_tugas = %s AND m.id_pengguna = %s
            """,
            (id_tugas, user_id),
        )
        # [Backend #19] Verify rowcount
        if cursor.rowcount == 0:
            flash("Tugas tidak ditemukan atau sudah dihapus.", "warning")
        else:
            flash("Tugas berhasil dihapus.", "info")

    return redirect(url_for("tugas"))


if __name__ == "__main__":
    debug_mode = os.environ.get("FLASK_DEBUG", "False").lower() == "true"
    app.run(debug=debug_mode)
