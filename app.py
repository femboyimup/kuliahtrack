from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
import mysql.connector
from mysql.connector import Error
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "ganti_dengan_secret_key_acak_yang_kuat"

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "",
    "database": "db_manajemen_kuliah",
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


def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "id_pengguna" not in session:
            flash("Silakan login terlebih dahulu.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)

    return decorated_function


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

        if not all([nama_lengkap, nim, email, password]):
            flash("Semua kolom registrasi wajib diisi.", "danger")
            return render_template("register.html")

        hashed_pw = generate_password_hash(password)
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                """
                INSERT INTO pengguna (nama_lengkap, nim, email, password)
                VALUES (%s, %s, %s, %s)
                """,
                (nama_lengkap, nim, email, hashed_pw),
            )
            conn.commit()
            flash("Registrasi berhasil! Silakan login.", "success")
            return redirect(url_for("login"))
        except mysql.connector.IntegrityError:
            flash("Email sudah terdaftar. Gunakan email lain atau login.", "danger")
        finally:
            cursor.close()
            conn.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if "id_pengguna" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM pengguna WHERE email = %s", (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session["id_pengguna"] = user["id_pengguna"]
            session["nama_lengkap"] = user["nama_lengkap"]
            flash(f"Selamat datang kembali, {user['nama_lengkap']}!", "success")
            return redirect(url_for("dashboard"))

        flash("Email atau password tidak valid.", "danger")

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    session.clear()
    flash("Anda telah keluar dari sistem.", "info")
    return redirect(url_for("login"))


# ==================== DASHBOARD & PENGINGAT ====================

@app.route("/")
@app.route("/dashboard")
@login_required
def dashboard():
    user_id = session["id_pengguna"]
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Ringkasan jumlah data
    cursor.execute(
        "SELECT COUNT(*) AS total FROM mata_kuliah WHERE id_pengguna = %s", (user_id,)
    )
    total_matkul = cursor.fetchone()["total"]

    cursor.execute(
        """
        SELECT COUNT(*) AS total FROM jadwal_kuliah j
        JOIN mata_kuliah m ON j.id_matkul = m.id_matkul
        WHERE m.id_pengguna = %s
        """,
        (user_id,),
    )
    total_jadwal = cursor.fetchone()["total"]

    cursor.execute(
        """
        SELECT
            SUM(CASE WHEN t.status_pengerjaan != 'Selesai' THEN 1 ELSE 0 END) AS aktif,
            SUM(CASE WHEN t.status_pengerjaan = 'Selesai' THEN 1 ELSE 0 END) AS selesai
        FROM tugas t
        JOIN mata_kuliah m ON t.id_matkul = m.id_matkul
        WHERE m.id_pengguna = %s
        """,
        (user_id,),
    )
    tugas_stats = cursor.fetchone()

    # Pengingat tenggat: tugas belum selesai yang waktu pengingatnya sudah tiba
    # atau tenggat waktunya dalam 3 hari ke depan / sudah terlewat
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
        """,
        (user_id,),
    )
    pengingat_tugas = cursor.fetchall()

    # Jadwal kuliah hari ini
    hari_map = {
        0: "Senin",
        1: "Selasa",
        2: "Rabu",
        3: "Kamis",
        4: "Jumat",
        5: "Sabtu",
        6: "Minggu",
    }
    hari_ini = hari_map[datetime.now().weekday()]
    cursor.execute(
        """
        SELECT j.id_jadwal, j.hari,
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

    cursor.close()
    conn.close()

    return render_template(
        "dashboard.html",
        total_matkul=total_matkul,
        total_jadwal=total_jadwal,
        tugas_aktif=tugas_stats["aktif"] or 0,
        tugas_selesai=tugas_stats["selesai"] or 0,
        pengingat_tugas=pengingat_tugas,
        jadwal_hari_ini=jadwal_hari_ini,
        hari_ini=hari_ini,
        now=datetime.now(),
    )


# ==================== KELOLA MATA KULIAH ====================

@app.route("/matkul", methods=["GET", "POST"])
@login_required
def matkul():
    user_id = session["id_pengguna"]
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == "POST":
        kode_matkul = request.form.get("kode_matkul", "").strip().upper()
        nama_matkul = request.form.get("nama_matkul", "").strip()
        sks = request.form.get("sks", type=int)
        dosen_pengampu = request.form.get("dosen_pengampu", "").strip()
        warna_label = request.form.get("warna_label", "#0d6efd").strip()

        if not kode_matkul or not nama_matkul or not sks or sks < 1:
            flash("Kode mata kuliah, nama, dan SKS (> 0) wajib diisi.", "danger")
        else:
            cursor.execute(
                """
                INSERT INTO mata_kuliah
                    (id_pengguna, kode_matkul, nama_matkul, sks, dosen_pengampu, warna_label)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (user_id, kode_matkul, nama_matkul, sks, dosen_pengampu, warna_label),
            )
            conn.commit()
            flash("Mata kuliah berhasil ditambahkan.", "success")
            cursor.close()
            conn.close()
            return redirect(url_for("matkul"))

    cursor.execute(
        "SELECT * FROM mata_kuliah WHERE id_pengguna = %s ORDER BY kode_matkul ASC",
        (user_id,),
    )
    daftar_matkul = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template("matkul.html", daftar_matkul=daftar_matkul)


@app.route("/matkul/edit/<int:id_matkul>", methods=["POST"])
@login_required
def edit_matkul(id_matkul):
    user_id = session["id_pengguna"]
    kode_matkul = request.form.get("kode_matkul", "").strip().upper()
    nama_matkul = request.form.get("nama_matkul", "").strip()
    sks = request.form.get("sks", type=int)
    dosen_pengampu = request.form.get("dosen_pengampu", "").strip()
    warna_label = request.form.get("warna_label", "#0d6efd").strip()

    if not kode_matkul or not nama_matkul or not sks or sks < 1:
        flash("Data pembaruan mata kuliah tidak valid.", "danger")
        return redirect(url_for("matkul"))

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        UPDATE mata_kuliah
        SET kode_matkul = %s, nama_matkul = %s, sks = %s,
            dosen_pengampu = %s, warna_label = %s
        WHERE id_matkul = %s AND id_pengguna = %s
        """,
        (kode_matkul, nama_matkul, sks, dosen_pengampu, warna_label, id_matkul, user_id),
    )
    conn.commit()
    cursor.close()
    conn.close()
    flash("Mata kuliah berhasil diperbarui.", "success")
    return redirect(url_for("matkul"))


@app.route("/matkul/delete/<int:id_matkul>", methods=["POST"])
@login_required
def delete_matkul(id_matkul):
    user_id = session["id_pengguna"]
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM mata_kuliah WHERE id_matkul = %s AND id_pengguna = %s",
        (id_matkul, user_id),
    )
    conn.commit()
    cursor.close()
    conn.close()
    flash("Mata kuliah beserta jadwal dan tugas terkait telah dihapus.", "info")
    return redirect(url_for("matkul"))


# ==================== KELOLA JADWAL KULIAH ====================

@app.route("/jadwal", methods=["GET", "POST"])
@login_required
def jadwal():
    user_id = session["id_pengguna"]
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == "POST":
        id_matkul = request.form.get("id_matkul", type=int)
        hari = request.form.get("hari")
        jam_mulai = request.form.get("jam_mulai")
        jam_selesai = request.form.get("jam_selesai")
        ruangan = request.form.get("ruangan", "").strip()
        jenis_kelas = request.form.get("jenis_kelas")

        # Pastikan id_matkul milik pengguna yang sedang login
        cursor.execute(
            "SELECT id_matkul FROM mata_kuliah WHERE id_matkul = %s AND id_pengguna = %s",
            (id_matkul, user_id),
        )
        valid_matkul = cursor.fetchone()

        if (
            not valid_matkul
            or hari not in HARI_LIST
            or jenis_kelas not in JENIS_KELAS_LIST
            or not jam_mulai
            or not jam_selesai
            or jam_mulai >= jam_selesai
        ):
            flash("Input jadwal tidak valid. Pastikan jam selesai lebih besar dari jam mulai.", "danger")
        else:
            cursor.execute(
                """
                INSERT INTO jadwal_kuliah
                    (id_matkul, hari, jam_mulai, jam_selesai, ruangan, jenis_kelas)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (id_matkul, hari, jam_mulai, jam_selesai, ruangan, jenis_kelas),
            )
            conn.commit()
            flash("Jadwal kuliah berhasil ditambahkan.", "success")
            cursor.close()
            conn.close()
            return redirect(url_for("jadwal"))

    cursor.execute(
        "SELECT id_matkul, kode_matkul, nama_matkul FROM mata_kuliah WHERE id_pengguna = %s ORDER BY nama_matkul ASC",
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

    cursor.close()
    conn.close()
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
    hari = request.form.get("hari")
    jam_mulai = request.form.get("jam_mulai")
    jam_selesai = request.form.get("jam_selesai")
    ruangan = request.form.get("ruangan", "").strip()
    jenis_kelas = request.form.get("jenis_kelas")

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT id_matkul FROM mata_kuliah WHERE id_matkul = %s AND id_pengguna = %s",
        (id_matkul, user_id),
    )
    valid_matkul = cursor.fetchone()

    if (
        not valid_matkul
        or hari not in HARI_LIST
        or jenis_kelas not in JENIS_KELAS_LIST
        or not jam_mulai
        or not jam_selesai
        or jam_mulai >= jam_selesai
    ):
        flash("Pembaruan jadwal tidak valid.", "danger")
    else:
        cursor.execute(
            """
            UPDATE jadwal_kuliah j
            JOIN mata_kuliah m ON j.id_matkul = m.id_matkul
            SET j.id_matkul = %s, j.hari = %s, j.jam_mulai = %s,
                j.jam_selesai = %s, j.ruangan = %s, j.jenis_kelas = %s
            WHERE j.id_jadwal = %s AND m.id_pengguna = %s
            """,
            (id_matkul, hari, jam_mulai, jam_selesai, ruangan, jenis_kelas, id_jadwal, user_id),
        )
        conn.commit()
        flash("Jadwal kuliah berhasil diperbarui.", "success")

    cursor.close()
    conn.close()
    return redirect(url_for("jadwal"))


@app.route("/jadwal/delete/<int:id_jadwal>", methods=["POST"])
@login_required
def delete_jadwal(id_jadwal):
    user_id = session["id_pengguna"]
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        DELETE j FROM jadwal_kuliah j
        JOIN mata_kuliah m ON j.id_matkul = m.id_matkul
        WHERE j.id_jadwal = %s AND m.id_pengguna = %s
        """,
        (id_jadwal, user_id),
    )
    conn.commit()
    cursor.close()
    conn.close()
    flash("Jadwal kuliah berhasil dihapus.", "info")
    return redirect(url_for("jadwal"))


# ==================== KELOLA TUGAS ====================

@app.route("/tugas", methods=["GET", "POST"])
@login_required
def tugas():
    user_id = session["id_pengguna"]
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == "POST":
        id_matkul = request.form.get("id_matkul", type=int)
        judul_tugas = request.form.get("judul_tugas", "").strip()
        deskripsi = request.form.get("deskripsi", "").strip()
        tenggat_waktu = request.form.get("tenggat_waktu")
        tingkat_prioritas = request.form.get("tingkat_prioritas")
        status_pengerjaan = request.form.get("status_pengerjaan")
        waktu_pengingat = request.form.get("waktu_pengingat") or None

        cursor.execute(
            "SELECT id_matkul FROM mata_kuliah WHERE id_matkul = %s AND id_pengguna = %s",
            (id_matkul, user_id),
        )
        valid_matkul = cursor.fetchone()

        if (
            not valid_matkul
            or not judul_tugas
            or not tenggat_waktu
            or tingkat_prioritas not in PRIORITAS_LIST
            or status_pengerjaan not in STATUS_LIST
        ):
            flash("Input tugas tidak valid. Lengkapi mata kuliah, judul, dan tenggat waktu.", "danger")
        else:
            cursor.execute(
                """
                INSERT INTO tugas
                    (id_matkul, judul_tugas, deskripsi, tenggat_waktu,
                     tingkat_prioritas, status_pengerjaan, waktu_pengingat)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    id_matkul,
                    judul_tugas,
                    deskripsi,
                    tenggat_waktu,
                    tingkat_prioritas,
                    status_pengerjaan,
                    waktu_pengingat,
                ),
            )
            conn.commit()
            flash("Tugas berhasil ditambahkan.", "success")
            cursor.close()
            conn.close()
            return redirect(url_for("tugas"))

    filter_status = request.args.get("status", "")
    filter_prioritas = request.args.get("prioritas", "")

    query = """
        SELECT t.*, m.kode_matkul, m.nama_matkul, m.warna_label
        FROM tugas t
        JOIN mata_kuliah m ON t.id_matkul = m.id_matkul
        WHERE m.id_pengguna = %s
    """
    params = [user_id]

    if filter_status in STATUS_LIST:
        query += " AND t.status_pengerjaan = %s"
        params.append(filter_status)
    if filter_prioritas in PRIORITAS_LIST:
        query += " AND t.tingkat_prioritas = %s"
        params.append(filter_prioritas)

    query += """
        ORDER BY
            CASE WHEN t.status_pengerjaan = 'Selesai' THEN 1 ELSE 0 END ASC,
            FIELD(t.tingkat_prioritas, 'Mendesak & Penting', 'Penting', 'Mendesak', 'Tidak Mendesak'),
            t.tenggat_waktu ASC
    """

    cursor.execute(query, tuple(params))
    daftar_tugas = cursor.fetchall()

    cursor.execute(
        "SELECT id_matkul, kode_matkul, nama_matkul FROM mata_kuliah WHERE id_pengguna = %s ORDER BY nama_matkul ASC",
        (user_id,),
    )
    daftar_matkul = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "tugas.html",
        daftar_tugas=daftar_tugas,
        daftar_matkul=daftar_matkul,
        prioritas_list=PRIORITAS_LIST,
        status_list=STATUS_LIST,
        filter_status=filter_status,
        filter_prioritas=filter_prioritas,
        now=datetime.now(),
    )


@app.route("/tugas/edit/<int:id_tugas>", methods=["POST"])
@login_required
def edit_tugas(id_tugas):
    user_id = session["id_pengguna"]
    id_matkul = request.form.get("id_matkul", type=int)
    judul_tugas = request.form.get("judul_tugas", "").strip()
    deskripsi = request.form.get("deskripsi", "").strip()
    tenggat_waktu = request.form.get("tenggat_waktu")
    tingkat_prioritas = request.form.get("tingkat_prioritas")
    status_pengerjaan = request.form.get("status_pengerjaan")
    waktu_pengingat = request.form.get("waktu_pengingat") or None

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT id_matkul FROM mata_kuliah WHERE id_matkul = %s AND id_pengguna = %s",
        (id_matkul, user_id),
    )
    valid_matkul = cursor.fetchone()

    if (
        not valid_matkul
        or not judul_tugas
        or not tenggat_waktu
        or tingkat_prioritas not in PRIORITAS_LIST
        or status_pengerjaan not in STATUS_LIST
    ):
        flash("Pembaruan tugas tidak valid.", "danger")
    else:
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
                deskripsi,
                tenggat_waktu,
                tingkat_prioritas,
                status_pengerjaan,
                waktu_pengingat,
                id_tugas,
                user_id,
            ),
        )
        conn.commit()
        flash("Tugas berhasil diperbarui.", "success")

    cursor.close()
    conn.close()
    return redirect(url_for("tugas"))


@app.route("/tugas/status/<int:id_tugas>", methods=["POST"])
@login_required
def update_status_tugas(id_tugas):
    user_id = session["id_pengguna"]
    status_baru = request.form.get("status_pengerjaan")

    if status_baru in STATUS_LIST:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE tugas t
            JOIN mata_kuliah m ON t.id_matkul = m.id_matkul
            SET t.status_pengerjaan = %s
            WHERE t.id_tugas = %s AND m.id_pengguna = %s
            """,
            (status_baru, id_tugas, user_id),
        )
        conn.commit()
        cursor.close()
        conn.close()
        flash("Status pengerjaan tugas diperbarui.", "success")

    return redirect(request.referrer or url_for("tugas"))


@app.route("/tugas/delete/<int:id_tugas>", methods=["POST"])
@login_required
def delete_tugas(id_tugas):
    user_id = session["id_pengguna"]
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        DELETE t FROM tugas t
        JOIN mata_kuliah m ON t.id_matkul = m.id_matkul
        WHERE t.id_tugas = %s AND m.id_pengguna = %s
        """,
        (id_tugas, user_id),
    )
    conn.commit()
    cursor.close()
    conn.close()
    flash("Tugas berhasil dihapus.", "info")
    return redirect(url_for("tugas"))


if __name__ == "__main__":
    app.run(debug=True)