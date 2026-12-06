# KuliahTrack — Sistem Manajemen Tugas & Jadwal Kuliah

**KuliahTrack** adalah aplikasi web berbasis **Python (Flask)** dan **MySQL** yang dirancang untuk membantu mahasiswa mengelola daftar mata kuliah, jadwal perkuliahan mingguan, serta tugas akademik menggunakan metode klasifikasi prioritas **Matriks Eisenhower** dan sistem pengingat tenggat waktu otomatis.

---

## Fitur Utama

### 1. Autentikasi & Keamanan Sesi
* **Registrasi & Login Mahasiswa:** Pendaftaran akun dengan data Nama Lengkap, NIM, Email, dan Password terenkripsi menggunakan algoritma *hashing* `Werkzeug` (`generate_password_hash`).
* **Proteksi Keamanan Lapis Ganda:** Perlindungan rute menggunakan dekorator `@login_required`, validasi token **CSRF** (*Cross-Site Request Forgery*) pada seluruh formulir `POST` maupun permintaan AJAX, serta konfigurasi cookie sesi yang aman (`HttpOnly`, `SameSite=Lax`).

### 2. Dashboard Ringkasan Akademik
* **Metrik & Progres Akademik:** Menampilkan jumlah mata kuliah aktif, total sesi perkuliahan per minggu, tugas yang sedang berjalan, serta rasio dan persentase penyelesaian tugas dalam bentuk bilah kemajuan (*progress bar*).
* **Pengingat Tenggat Otomatis:** Mendeteksi secara *real-time* tugas yang belum selesai apabila waktu pengingat kustom telah tiba, tenggat waktu berada dalam rentang **H-3**, atau tenggat waktu sudah terlewat.
* **Jadwal Perkuliahan Hari Ini:** Menampilkan daftar kelas yang berlangsung pada hari berjalan beserta informasi jam, ruangan/tautan kelas, jenis kelas (*Teori*/*Praktikum*), dan dosen pengampu.
* **Aksi Cepat (*Quick Actions*):** Pintasan langsung menuju formulir penambahan jadwal maupun tugas baru dengan *auto-focus* kursor.

### 3. Manajemen Mata Kuliah (CRUD)
* Pengelolaan daftar mata kuliah yang dilengkapi kode mata kuliah (validasi anti-duplikasi per pengguna), jumlah SKS, nama dosen pengampu, dan **kode warna khusus** sebagai penanda visual pada jadwal serta tugas.
* Penghapusan mata kuliah otomatis membersihkan jadwal dan tugas terkait secara aman melalui aturan relasional `ON DELETE CASCADE`.

### 4. Manajemen Jadwal Kuliah Mingguan (CRUD)
* Pencatatan jadwal perkuliahan dari hari **Senin hingga Sabtu** dengan detail jam mulai, jam selesai, ruangan/link kelas, serta kategori kelas (*Teori* atau *Praktikum*).
* **Deteksi Bentrok Jadwal (*Schedule Overlap Detection*):** Sistem otomatis memvalidasi rentang waktu di sisi klien dan server untuk mencegah penumpukan dua jadwal pada hari dan jam yang beririsan.
* **Filter Hari Instan:** Filter jadwal berdasarkan hari tanpa memuat ulang halaman (*zero-latency client-side filtering*).

### 5. Manajemen Tugas & Matriks Eisenhower (CRUD)
* Pencatatan tugas berdasarkan mata kuliah dengan judul, deskripsi, tenggat waktu, waktu pengingat opsional (tervalidasi agar tidak melebihi tenggat), serta status pengerjaan (*Belum Dikerjakan*, *Sedang Dikerjakan*, *Selesai*).
* **Dual-View (Mode Tabel & Matriks Eisenhower 2x2):** Pengalih tampilan instan antara daftar tabel terstruktur dan papan 4 kuadran Matriks Eisenhower (*Mendesak & Penting*, *Penting*, *Mendesak*, *Tidak Mendesak*).
* **Pembaruan Status Hibrida (AJAX/JSON):** Perubahan status pengerjaan tugas langsung diperbarui secara asinkron tanpa memuat ulang halaman.

### 6. Antarmuka Adaptif & Responsif
* Dukungan penuh **Mode Gelap (*Dark Mode*)** dan **Mode Terang (*Light Mode*)** yang tersimpan di `localStorage` dengan sinkronisasi `color-scheme` pada pemilih tanggal dan waktu bawaan peramban.
* Tata letak responsif untuk perangkat desktop maupun seluler (*mobile-friendly*).

---

## Teknologi yang Digunakan

| Lapisan | Teknologi / Pustaka |
| :--- | :--- |
| **Backend** | Python 3.10+, Flask 3.1.0, Werkzeug 3.1.3, python-dotenv |
| **Database** | MySQL / MariaDB, `mysql-connector-python` 9.1.0 |
| **Frontend** | HTML5, Jinja2 Template Engine, CSS3 (Custom Variables & Theme), Vanilla JavaScript (ES6+), Bootstrap 5.3 |

---

## Struktur Direktori Proyek

```text
kuliahtrack/
├── .env.example              # Contoh konfigurasi kredensial & environment variables
├── app.py                    # Logika utama aplikasi, routing, keamanan CSRF, & koneksi DB
├── requirements.txt          # Daftar dependensi pustaka Python
├── schema.sql                # Skrip DDL pembuatan database dan tabel MySQL
├── README.md                 # Dokumentasi proyek
├── static/
│   ├── css/
│   │   └── style.css         # Stylesheet kustom, tema gelap/terang, & responsivitas
│   └── js/
│       └── app.js            # Interaktivitas UI, filter instan, matriks, & AJAX status
└── templates/
    ├── base.html             # Kerangka tata letak induk, navbar, & modal konfirmasi
    ├── login.html            # Halaman masuk mahasiswa
    ├── register.html         # Halaman pendaftaran akun mahasiswa
    ├── dashboard.html        # Halaman ringkasan statistik, pengingat, & jadwal hari ini
    ├── matkul.html           # Halaman manajemen mata kuliah
    ├── jadwal.html           # Halaman manajemen jadwal kuliah mingguan
    ├── tugas.html            # Halaman manajemen tugas & Matriks Eisenhower
    └── error.html            # Halaman penanganan galat HTTP (404/500)
```

---

## Skema Basis Data (`db_manajemen_kuliah`)

Basis data menggunakan pengkodean karakter `utf8mb4` dan terdiri dari empat tabel relasional:

1. **`pengguna`**: Menyimpan profil dan kredensial akun mahasiswa (`id_pengguna`, `nama_lengkap`, `nim`, `email`, `password`, `created_at`).
2. **`mata_kuliah`**: Menyimpan daftar mata kuliah milik setiap pengguna (`id_matkul`, `id_pengguna`, `kode_matkul`, `nama_matkul`, `sks`, `dosen_pengampu`, `warna_label`).
3. **`jadwal_kuliah`**: Menyimpan sesi jadwal mingguan per mata kuliah (`id_jadwal`, `id_matkul`, `hari`, `jam_mulai`, `jam_selesai`, `ruangan`, `jenis_kelas`).
4. **`tugas`**: Menyimpan daftar tugas beserta prioritas dan statusnya (`id_tugas`, `id_matkul`, `judul_tugas`, `deskripsi`, `tenggat_waktu`, `tingkat_prioritas`, `status_pengerjaan`, `waktu_pengingat`).

---

## Panduan Instalasi & Menjalankan Aplikasi

### 1. Prasyarat
* **Python 3.10** atau versi lebih baru.
* **MySQL Server** atau **MariaDB** (dapat melalui XAMPP, Laragon, MySQL Workbench, atau layanan MySQL mandiri).

### 2. Persiapan Basis Data
Impor berkas `schema.sql` ke server MySQL Anda melalui phpMyAdmin atau perintah terminal berikut:

```bash
mysql -u root -p < schema.sql
```

### 3. Konfigurasi Virtual Environment & Dependensi
Buka terminal pada direktori root proyek, buat *virtual environment*, lalu instal seluruh dependensi dari `requirements.txt`:

```bash
# Membuat virtual environment
python -m venv venv

# Aktivasi di Linux / macOS
source venv/bin/activate

# Aktivasi di Windows (CMD / PowerShell)
venv\Scripts\activate

# Instalasi pustaka yang dibutuhkan
pip install -r requirements.txt
```

### 4. Pengaturan Environment Variables (`.env`)
Salin berkas `.env.example` menjadi `.env`, kemudian sesuaikan nilai `FLASK_SECRET_KEY` serta kredensial server MySQL lokal Anda:

```bash
cp .env.example .env
```

Isi konfigurasi di dalam `.env`:

```env
FLASK_SECRET_KEY=ganti_dengan_kunci_rahasia_acak_yang_panjang
FLASK_DEBUG=True
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=
DB_NAME=db_manajemen_kuliah
```

### 5. Menjalankan Server Aplikasi
Jalankan server pengembangan Flask dengan perintah:

```bash
python app.py
```

Akses aplikasi melalui peramban pada alamat **[http://127.0.0.1:5000](http://127.0.0.1:5000)**, lalu buat akun mahasiswa baru melalui halaman registrasi untuk mulai menggunakan seluruh fitur **KuliahTrack**.