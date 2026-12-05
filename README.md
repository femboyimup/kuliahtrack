# KuliahTrack - Website Manajemen Tugas & Jadwal Kuliah

Aplikasi web manajemen tugas dan jadwal perkuliahan berbasis **Python (Flask)** dan **MySQL** untuk membantu mahasiswa mengelola mata kuliah, jadwal mingguan, serta daftar tugas dengan prioritas Matriks Eisenhower.

## Fitur Utama

* **Autentikasi Pengguna**: Registrasi akun mahasiswa (Nama Lengkap, NIM, Email, dan Password terenkripsi dengan `Werkzeug`) serta login/logout berbasis sesi.
* **Dashboard Ringkasan**:
  * Statistik ringkas jumlah mata kuliah, total sesi kuliah per minggu, tugas aktif, dan tugas selesai.
  * Panel **Pengingat Tenggat Tugas** otomatis untuk tugas yang belum selesai dan mendekati waktu pengingat atau tenggat waktu dalam 3 hari ke depan.
  * Daftar jadwal kuliah yang berlangsung pada hari ini.
* **Manajemen Mata Kuliah (CRUD)**: Menambah, mengubah, dan menghapus mata kuliah lengkap dengan kode mata kuliah, nama mata kuliah, jumlah SKS, dosen pengampu, serta warna label.
* **Manajemen Jadwal Kuliah Mingguan (CRUD)**: Mengatur jadwal perkuliahan berdasarkan hari (`Senin`–`Sabtu`), jam mulai, jam selesai, ruangan, dan jenis kelas (`Teori` / `Praktikum`).
* **Manajemen Daftar Tugas & Matriks Eisenhower (CRUD)**:
  * Mencatat tugas per mata kuliah dengan tenggat waktu, waktu pengingat opsional, dan filter berdasarkan prioritas maupun status.
  * Klasifikasi prioritas berdasarkan Matriks Eisenhower (`Mendesak & Penting`, `Penting`, `Mendesak`, `Tidak Mendesak`).
  * Pembaruan status pengerjaan tugas (`Belum Dikerjakan`, `Sedang Dikerjakan`, `Selesai`).

## Teknologi yang Digunakan

* **Backend:** Python 3, Flask 3.1.0, Werkzeug 3.1.3
* **Database:** MySQL / MariaDB, `mysql-connector-python` 9.1.0
* **Frontend:** HTML5, Jinja2 Template Engine, Bootstrap 5.3

## Struktur Proyek

```text
db_manajemen_kuliah/
├── app.py              # Logika utama aplikasi, routing, dan koneksi MySQL
├── schema.sql          # Skrip DDL pembuatan database & tabel
├── requirements.txt    # Daftar dependensi Python
├── README.md           # Dokumentasi proyek
└── templates/          # Antarmuka pengguna (Jinja2 + Bootstrap 5)
    ├── base.html       # Template induk (navbar & flash message)
    ├── login.html      # Halaman masuk mahasiswa
    ├── register.html   # Halaman pendaftaran akun mahasiswa
    ├── dashboard.html  # Halaman utama (ringkasan, jadwal hari ini & pengingat)
    ├── matkul.html     # Halaman CRUD mata kuliah
    ├── jadwal.html     # Halaman CRUD jadwal mingguan
    └── tugas.html      # Halaman CRUD daftar tugas
```

## Struktur Basis Data

* **`pengguna`** — Menyimpan data akun mahasiswa (`id_pengguna`, `nama_lengkap`, `nim`, `email`, `password`, `created_at`).
* **`mata_kuliah`** — Menyimpan daftar mata kuliah milik pengguna (`id_matkul`, `id_pengguna`, `kode_matkul`, `nama_matkul`, `sks`, `dosen_pengampu`, `warna_label`).
* **`jadwal_kuliah`** — Menyimpan jadwal mingguan per mata kuliah (`id_jadwal`, `id_matkul`, `hari`, `jam_mulai`, `jam_selesai`, `ruangan`, `jenis_kelas`).
* **`tugas`** — Menyimpan daftar tugas per mata kuliah (`id_tugas`, `id_matkul`, `judul_tugas`, `deskripsi`, `tenggat_waktu`, `tingkat_prioritas`, `status_pengerjaan`, `waktu_pengingat`).

## Cara Instalasi dan Menjalankan Proyek

### 1. Prasyarat
* Python 3.10 atau lebih baru
* MySQL Server (XAMPP, Laragon, MySQL Workbench, atau instalasi MySQL mandiri)

### 2. Persiapan Database
Impor berkas `schema.sql` ke server MySQL Anda melalui phpMyAdmin atau terminal MySQL:

```bash
mysql -u root -p < schema.sql
```

### 3. Setup Virtual Environment & Dependensi
Buat dan aktifkan virtual environment di direktori proyek, lalu instal pustaka yang dibutuhkan:

```bash
# Membuat virtual environment
python -m venv venv

# Aktivasi (Linux/macOS)
source venv/bin/activate

# Aktivasi (Windows)
venv\Scripts\activate

# Instal dependensi
pip install -r requirements.txt
```

### 4. Konfigurasi Koneksi Database
Buka berkas `app.py` dan sesuaikan pengaturan `DB_CONFIG` serta `app.secret_key` dengan lingkungan lokal Anda:

```python
app.secret_key = "ganti_dengan_secret_key_acak_yang_kuat"

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "",
    "database": "db_manajemen_kuliah",
}
```

### 5. Menjalankan Aplikasi
Jalankan server pengembangan Flask:

```bash
python app.py
```

Buka peramban (browser) dan akses `http://127.0.0.1:5000`. Lakukan registrasi akun baru terlebih dahulu sebelum masuk ke dashboard.