CREATE DATABASE IF NOT EXISTS db_manajemen_kuliah
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE db_manajemen_kuliah;

CREATE TABLE pengguna (
    id_pengguna INT AUTO_INCREMENT PRIMARY KEY,
    nama_lengkap VARCHAR(100) NOT NULL,
    nim VARCHAR(20) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE mata_kuliah (
    id_matkul INT AUTO_INCREMENT PRIMARY KEY,
    id_pengguna INT NOT NULL,
    kode_matkul VARCHAR(20) NOT NULL,
    nama_matkul VARCHAR(100) NOT NULL,
    sks INT NOT NULL,
    dosen_pengampu VARCHAR(100),
    warna_label VARCHAR(10) DEFAULT '#0d6efd',
    CONSTRAINT fk_matkul_pengguna
        FOREIGN KEY (id_pengguna) REFERENCES pengguna(id_pengguna)
        ON DELETE CASCADE
);

CREATE TABLE jadwal_kuliah (
    id_jadwal INT AUTO_INCREMENT PRIMARY KEY,
    id_matkul INT NOT NULL,
    hari ENUM('Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu') NOT NULL,
    jam_mulai TIME NOT NULL,
    jam_selesai TIME NOT NULL,
    ruangan VARCHAR(50),
    jenis_kelas ENUM('Teori', 'Praktikum') NOT NULL DEFAULT 'Teori',
    CONSTRAINT fk_jadwal_matkul
        FOREIGN KEY (id_matkul) REFERENCES mata_kuliah(id_matkul)
        ON DELETE CASCADE
);

CREATE TABLE tugas (
    id_tugas INT AUTO_INCREMENT PRIMARY KEY,
    id_matkul INT NOT NULL,
    judul_tugas VARCHAR(150) NOT NULL,
    deskripsi TEXT,
    tenggat_waktu DATETIME NOT NULL,
    tingkat_prioritas ENUM(
        'Mendesak & Penting',
        'Penting',
        'Mendesak',
        'Tidak Mendesak'
    ) NOT NULL DEFAULT 'Penting',
    status_pengerjaan ENUM(
        'Belum Dikerjakan',
        'Sedang Dikerjakan',
        'Selesai'
    ) NOT NULL DEFAULT 'Belum Dikerjakan',
    waktu_pengingat DATETIME NULL,
    CONSTRAINT fk_tugas_matkul
        FOREIGN KEY (id_matkul) REFERENCES mata_kuliah(id_matkul)
        ON DELETE CASCADE
);