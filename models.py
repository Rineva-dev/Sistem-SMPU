from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import UniqueConstraint, CheckConstraint
from datetime import datetime, date, time, timedelta, timezone
from zoneinfo import ZoneInfo
from sqlalchemy import String
from werkzeug.security import generate_password_hash, check_password_hash
import random
import uuid

# ✅ Inisialisasi database
db = SQLAlchemy()

class Guru(db.Model):
    __tablename__ = 'guru'

    nip = db.Column(db.String(50), nullable=True)

    nik = db.Column(db.String(20), nullable=True)
    gelar_depan = db.Column(db.String(30), nullable=True)
    gelar_belakang = db.Column(db.String(50), nullable=True)
    pendidikan_terakhir = db.Column(db.String(10), nullable=True)
    status_pernikahan = db.Column(db.String(20), nullable=True)
    
    id = db.Column(db.String(6), primary_key=True, unique=True, nullable=False)
    nama = db.Column(db.String(100), nullable=False)

    jenis_kelamin = db.Column(db.String(20), nullable=False)
    tempat_lahir = db.Column(db.String(100))
    tanggal_lahir = db.Column(db.Date)
    jabatan = db.Column(db.String(50), nullable=False)
    tugas_tambahan = db.Column(db.Text)
    sertifikasi = db.Column(db.Boolean, default=False)
    status = db.Column(db.String(20), default='Aktif')

    no_hp = db.Column(db.String(20))
    email = db.Column(db.String(100), unique=True, nullable=True)
    
    alamat = db.Column(db.Text)
    dibuat_pada = db.Column(db.DateTime, default=datetime.utcnow)
    foto_profil = db.Column(db.String(255), nullable=True)

    @staticmethod
    def buat_id_unik():
        while True:
            angka = random.randint(100000, 999999)
            id_calon = str(angka)
            if not Guru.query.get(id_calon):
                return id_calon

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not self.id:
            self.id = Guru.buat_id_unik()

    # Relasi ke akun pengguna
    akun = db.relationship('User', backref='guru', uselist=False)

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    guru_id = db.Column(db.String(6), db.ForeignKey('guru.id'), nullable=True, unique=True)
    siswa_id = db.Column(db.Integer, db.ForeignKey('siswa.id'), nullable=True, unique=True)
    jabatan = db.Column(db.String(50))
    tugas_tambahan = db.Column(db.Text)
    aktif = db.Column(db.Boolean, default=True)

    __table_args__ = (
        CheckConstraint(
            "(guru_id IS NOT NULL AND siswa_id IS NULL) OR (guru_id IS NULL AND siswa_id IS NOT NULL) OR (guru_id IS NULL AND siswa_id IS NULL)",
            name='_satu_saja_guru_atau_siswa'
        ),
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class HakAksesPengguna(db.Model):
    __tablename__ = 'hak_akses_pengguna'

    id = db.Column(db.Integer, primary_key=True)

    # Akun yang menerima hak akses
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )

    # Kode izin fitur
    kode_akses = db.Column(
        db.String(80),
        nullable=False,
        default='kelola_indikator_peminatan'
    )

    # Status izin
    aktif = db.Column(
        db.Boolean,
        nullable=False,
        default=True
    )

    # Admin Sistem yang memberikan izin
    diberikan_oleh_id = db.Column(
        db.Integer,
        db.ForeignKey('users.id', ondelete='SET NULL'),
        nullable=True
    )

    dibuat_pada = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    diperbarui_pada = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )

    pengguna = db.relationship(
        'User',
        foreign_keys=[user_id]
    )

    pemberi = db.relationship(
        'User',
        foreign_keys=[diberikan_oleh_id]
    )

    __table_args__ = (
        db.UniqueConstraint(
            'user_id',
            'kode_akses',
            name='uq_hak_akses_pengguna_kode'
        ),
    )

# --- TABEL SURAT KELUAR ---
class SuratKeluar(db.Model):
    __tablename__ = 'surat_keluar'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    nomor_surat = db.Column(db.String(100), unique=True, nullable=False)
    tanggal_surat = db.Column(db.Date, nullable=False)
    lampiran = db.Column(db.String(200), default='-')
    perihal = db.Column(db.String(255), nullable=False)
    tujuan = db.Column(db.Text, nullable=False)
    tujuan_mentah = db.Column(db.Text, default='', nullable=True)
    tujuan_lokasi = db.Column(db.String(100), default='Tempat', nullable=True)
    isi_surat = db.Column(db.Text, nullable=True)
    status = db.Column(
        db.String(50),
        default='Tersimpan',
        comment='Nilai: Tersimpan, Diajukan, Disetujui, Perlu Perbaikan, Ditolak'
    )
    file_path = db.Column(db.String(255), nullable=True)
    dibuat_pada = db.Column(db.DateTime, default=datetime.utcnow)
    dibuat_oleh = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    qr_code_path = db.Column(db.String(255), nullable=True)

    daftar_penandatangan = db.relationship(
        'PenandatanganSurat',
        back_populates='surat',
        lazy=True,
        cascade='all, delete-orphan'
    )

    pembuat = db.relationship('User', foreign_keys=[dibuat_oleh], backref='surat_keluar_dibuat', lazy=True)

class PenandatanganSurat(db.Model):
    __tablename__ = 'penandatangan_surat'

    id = db.Column(db.Integer, primary_key=True)
    surat_id = db.Column(db.Integer, db.ForeignKey('surat_keluar.id'), nullable=False)
    jenis = db.Column(db.String(50))
    id_guru = db.Column(db.String(6), db.ForeignKey('guru.id'), nullable=True)
    nama = db.Column(db.String(150), nullable=False)
    jabatan = db.Column(db.String(150), nullable=False)
    
    ttd_selesai = db.Column(db.Boolean, default=False)
    qr_code = db.Column(db.String(255), nullable=True)
    tanggal_ttd = db.Column(db.DateTime, nullable=True)

    surat = db.relationship('SuratKeluar', back_populates='daftar_penandatangan')
    guru = db.relationship('Guru', backref='daftar_tanda_tangan')

class AgendaKegiatan(db.Model):
    __tablename__ = 'agenda_kegiatan'

    id = db.Column(db.Integer, primary_key=True)
    judul = db.Column(db.String(200), nullable=False)
    deskripsi = db.Column(db.Text)
    tanggal_mulai = db.Column(db.DateTime, nullable=False)
    tanggal_selesai = db.Column(db.DateTime)
    lokasi = db.Column(db.String(150))
    penanggung_jawab = db.Column(db.String(100))
    status = db.Column(db.String(20), default='Terjadwal')
    dibuat_oleh = db.Column(db.String(100))
    dibuat_pada = db.Column(db.DateTime, default=datetime.utcnow)
    tahun_pelajaran = db.Column(db.String(20), nullable=False)

    def __repr__(self):
        return f"<Agenda {self.judul}>"

class TahunPelajaran(db.Model):
    __tablename__ = 'tahun_pelajaran'

    id = db.Column(db.Integer, primary_key=True)
    kode = db.Column(db.String(20), unique=True, nullable=False)
    nama = db.Column(db.String(80), nullable=False)
    tahun_mulai = db.Column(db.Integer, nullable=False)
    tahun_selesai = db.Column(db.Integer, nullable=False)
    semester = db.Column(db.Integer, nullable=False)
    aktif = db.Column(db.Boolean, default=False)

    status_siklus = db.Column(
        db.String(30),
        nullable=False,
        default="persiapan",
        server_default="persiapan"
    )
    
    tanggal_mulai = db.Column(db.Date, nullable=False)
    tanggal_selesai = db.Column(db.Date, nullable=False)

    @property
    def status_periode(self):
        hari_ini = datetime.now(
            ZoneInfo("Asia/Makassar")
        ).date()

        if hari_ini < self.tanggal_mulai:
            return "persiapan"

        if hari_ini > self.tanggal_selesai:
            return "selesai"

        return "berlangsung"

    
    @staticmethod
    def set_aktif(id):
        tp = db.session.get(TahunPelajaran, id)

        if not tp:
            raise ValueError("Tahun pelajaran tidak ditemukan.")

        if tp.status_periode == "selesai":
            raise ValueError(
                "Tahun pelajaran yang sudah selesai tidak dapat diaktifkan."
            )

        try:
            # Nonaktifkan periode operasional sebelumnya
            TahunPelajaran.query.filter(
                TahunPelajaran.id != tp.id
            ).update(
                {"aktif": False},
                synchronize_session=False
            )

            # Aktifkan periode yang dipilih
            tp.aktif = True

            # Pastikan perubahan aktif sudah terlihat oleh query sinkronisasi
            db.session.flush()

            # Import lokal untuk menghindari circular import models.py
            from utils.sinkronisasi_tugas import sinkronisasi_tugas_tambahan

            # Sinkronkan seluruh tugas tambahan berdasarkan periode baru
            sinkronisasi_tugas_tambahan()

            # Simpan pergantian periode dan hasil sinkronisasi sekaligus
            db.session.commit()

            return tp

        except Exception:
            db.session.rollback()
            raise


    
    @staticmethod
    def ubah_status_siklus(id, status_baru, user_id=None, catatan=None):
        alur_status = {
            "persiapan": "berlangsung",
            "berlangsung": "pengisian_nilai",
            "pengisian_nilai": "pemeriksaan_rapor",
            "pemeriksaan_rapor": "menunggu_persetujuan",
            "menunggu_persetujuan": "selesai",
        }

        tp = db.session.get(TahunPelajaran, id)

        if not tp:
            raise ValueError("Tahun pelajaran tidak ditemukan.")

        status_lama = tp.status_siklus

        if status_lama == "selesai":
            raise ValueError(
                "Siklus akademik sudah selesai dan tidak dapat diubah kembali."
            )

        if alur_status.get(status_lama) != status_baru:
            raise ValueError(
                f"Perubahan status dari {status_lama} ke {status_baru} tidak diizinkan."
            )

        try:
            tp.status_siklus = status_baru

            log = LogSiklusAkademik(
                tahun_pelajaran_id=tp.id,
                user_id=str(user_id) if user_id is not None else None,
                status_sebelum=status_lama,
                status_sesudah=status_baru,
                catatan=catatan
            )

            db.session.add(log)
            db.session.commit()

            return tp

        except Exception:
            db.session.rollback()
            raise


    def __repr__(self):
        return f"<TahunPelajaran {self.kode}>"

# =========================================================
# PENILAIAN KARAKTER
# =========================================================

class PenugasanPenilaiKarakter(db.Model):
    __tablename__ = 'penugasan_penilai_karakter'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    kelas_id = db.Column(
        db.Integer,
        db.ForeignKey('kelas.id'),
        nullable=False,
        index=True
    )

    guru_id = db.Column(
        db.String(6),
        db.ForeignKey('guru.id'),
        nullable=False,
        index=True
    )

    # Kode semester, contoh: 2026/2027-1
    tahun_pelajaran = db.Column(
        db.String(20),
        nullable=False,
        index=True
    )

    aktif = db.Column(
        db.Boolean,
        nullable=False,
        default=True
    )

    dibuat_pada = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    diperbarui_pada = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    kelas = db.relationship('Kelas')
    guru = db.relationship('Guru')

    __table_args__ = (
        db.UniqueConstraint(
            'kelas_id',
            'tahun_pelajaran',
            name='_penilai_karakter_kelas_semester_uc'
        ),
    )

    def __repr__(self):
        return (
            f"<PenugasanPenilaiKarakter "
            f"Kelas:{self.kelas_id} "
            f"Guru:{self.guru_id} "
            f"Semester:{self.tahun_pelajaran}>"
        )

class PenilaianKarakter(db.Model):
    __tablename__ = 'penilaian_karakter'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    siswa_id = db.Column(
        db.Integer,
        db.ForeignKey('siswa.id'),
        nullable=False,
        index=True
    )

    kelas_id = db.Column(
        db.Integer,
        db.ForeignKey('kelas.id'),
        nullable=False,
        index=True
    )

    # Guru yang melakukan penilaian.
    # Disimpan agar riwayat penilai tetap terjaga.
    guru_id = db.Column(
        db.String(6),
        db.ForeignKey('guru.id'),
        nullable=False,
        index=True
    )

    # Kode semester, contoh: 2026/2027-1
    tahun_pelajaran = db.Column(
        db.String(20),
        nullable=False,
        index=True
    )

    # Menyimpan kode predikat setiap indikator.
    # Contoh: {"A1": "M", "A2": "B", "C6": "MM"}
    nilai_aspek = db.Column(
        db.JSON,
        nullable=False,
        default=dict
    )

    # Catatan perkembangan peserta didik selama semester.
    catatan_perkembangan = db.Column(
        db.Text,
        nullable=True
    )

    # Ringkasan penilaian.
    kekuatan = db.Column(
        db.Text,
        nullable=True
    )

    perlu_dikembangkan = db.Column(
        db.Text,
        nullable=True
    )

    rencana_tindak_lanjut = db.Column(
        db.Text,
        nullable=True
    )

    # Diisi jika sudah ada tanggapan orang tua.
    tanggapan_orang_tua = db.Column(
        db.Text,
        nullable=True
    )

    # draft / disahkan
    status = db.Column(
        db.String(20),
        nullable=False,
        default='draft',
        index=True
    )

    dibuat_pada = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    diperbarui_pada = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    ditetapkan_pada = db.Column(
        db.DateTime,
        nullable=True
    )

    siswa = db.relationship('Siswa')
    kelas = db.relationship('Kelas')
    guru = db.relationship('Guru')

    __table_args__ = (
        db.UniqueConstraint(
            'siswa_id',
            'tahun_pelajaran',
            name='_penilaian_karakter_siswa_semester_uc'
        ),
    )

    def __repr__(self):
        return (
            f"<PenilaianKarakter "
            f"Siswa:{self.siswa_id} "
            f"Semester:{self.tahun_pelajaran} "
            f"Status:{self.status}>"
        )

# ==========================================
# REKAP KEHADIRAN RAPOR — KOREKSI WALI KELAS
# ==========================================
class RekapAbsensiRapor(db.Model):
    __tablename__ = 'rekap_absensi_rapor'

    id = db.Column(
        db.Integer,
        primary_key=True,
        autoincrement=True
    )

    siswa_id = db.Column(
        db.Integer,
        db.ForeignKey('siswa.id'),
        nullable=False,
        index=True
    )

    kelas_id = db.Column(
        db.Integer,
        db.ForeignKey('kelas.id'),
        nullable=False,
        index=True
    )

    # Contoh: 2026/2027-1
    tahun_pelajaran = db.Column(
        db.String(20),
        nullable=False,
        index=True
    )

    # Angka final hasil koreksi Wali Kelas
    hadir = db.Column(db.Integer, nullable=False, default=0)
    sakit = db.Column(db.Integer, nullable=False, default=0)
    izin = db.Column(db.Integer, nullable=False, default=0)
    alpha = db.Column(db.Integer, nullable=False, default=0)

    catatan = db.Column(db.Text, nullable=True)

    diperbarui_oleh = db.Column(
        db.Integer,
        db.ForeignKey('users.id'),
        nullable=True
    )

    dibuat_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )

    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    __table_args__ = (
        db.UniqueConstraint(
            'siswa_id',
            'kelas_id',
            'tahun_pelajaran',
            name='uq_rekap_absensi_siswa_kelas_tahun'
        ),
        CheckConstraint(
            'hadir >= 0 AND sakit >= 0 AND izin >= 0 AND alpha >= 0',
            name='ck_rekap_absensi_non_negatif'
        ),
    )

    siswa = db.relationship('Siswa')
    kelas = db.relationship('Kelas')
    editor = db.relationship('User')

    def __repr__(self):
        return (
            f"<RekapAbsensiRapor "
            f"siswa={self.siswa_id} "
            f"kelas={self.kelas_id} "
            f"tahun={self.tahun_pelajaran}>"
        )

class LogSiklusAkademik(db.Model):
    __tablename__ = "log_siklus_akademik"

    id = db.Column(db.Integer, primary_key=True)

    tahun_pelajaran_id = db.Column(
        db.Integer,
        db.ForeignKey("tahun_pelajaran.id"),
        nullable=False
    )

    user_id = db.Column(db.String(50), nullable=True)

    status_sebelum = db.Column(db.String(30), nullable=True)
    status_sesudah = db.Column(db.String(30), nullable=False)

    catatan = db.Column(db.Text, nullable=True)

    dibuat_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )

class KalenderPendidikan(db.Model):
    __tablename__ = 'kalender_pendidikan'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    nama_kegiatan = db.Column(db.String(200), nullable=False)
    tanggal_mulai = db.Column(db.Date, nullable=False)
    tanggal_selesai = db.Column(db.Date, nullable=False)
    semester = db.Column(db.String(10), nullable=False)
    jenis = db.Column(db.String(30), nullable=False)
    tahun_pelajaran_id = db.Column(db.Integer, db.ForeignKey('tahun_pelajaran.id'), nullable=False)
    disetujui = db.Column(db.Boolean, default=False)

    tahun_pelajaran = db.relationship('TahunPelajaran', backref=db.backref('daftar_kegiatan', lazy=True))

    def __repr__(self):
        return f"<KalenderPendidikan {self.nama_kegiatan}>"


class PenerimaSuratDiajukan(db.Model):
    __tablename__ = 'penerima_surat_diajukan'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    surat_id = db.Column(db.Integer, db.ForeignKey('surat_keluar.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    nama = db.Column(db.String(100), nullable=False)
    jabatan = db.Column(db.String(100), nullable=False)
    sudah_dibaca = db.Column(db.Boolean, default=False)
    status_tinjau = db.Column(db.String(20), default='Menunggu')

    surat = db.relationship('SuratKeluar', backref=db.backref('daftar_penerima_diajukan', lazy=True, cascade='all, delete-orphan'))
    pengguna = db.relationship('User', backref='surat_diajukan_kepadaku', lazy=True)

# ==========================================
# ✅ TABEL KELAS / ROMBEL
# ==========================================
class Kelas(db.Model):
    __tablename__ = 'kelas'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    nama_kelas = db.Column(db.String(50), nullable=False)
    jenjang = db.Column(db.String(1), nullable=False)
    
    # ✅ KUNCI: Hanya simpan format dasar seperti "2025/2026"
    tahun_pelajaran = db.Column(
        db.String(20), 
        nullable=False, 
        index=True
    )
    
    wali_kelas_id = db.Column(db.String(6), db.ForeignKey('guru.id'), nullable=True)

    wali_kelas = db.relationship('Guru', backref=db.backref('kelas_diampu', lazy=True))
    daftar_siswa = db.relationship('Siswa', back_populates='kelas_sekarang', foreign_keys='Siswa.kelas_id', lazy=True)

    # ✅ HITUNG AMAN: TIDAK mengubah data apa pun
    def hitung_jumlah_siswa(self, kode_semester=None):
        """Hitung siswa sesuai semester yang dipilih"""
        if kode_semester:
            return RiwayatKelas.query.filter(
                RiwayatKelas.kelas_id == self.id,
                RiwayatKelas.tahun_pelajaran == kode_semester
            ).count()
        dasar = self.tahun_pelajaran
        return RiwayatKelas.query.filter(
            RiwayatKelas.kelas_id == self.id,
            RiwayatKelas.tahun_pelajaran.like(f"{dasar}%")
        ).count()

    __table_args__ = (
        db.UniqueConstraint('nama_kelas', 'tahun_pelajaran', name='_kelas_tahun_uc'),
    )

    def __repr__(self):
        return f"<Kelas {self.jenjang} {self.nama_kelas} - {self.tahun_pelajaran}>"

class PengaturanMapelKelas(db.Model):
    __tablename__ = 'pengaturan_mapel_kelas'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    kelas_id = db.Column(db.Integer, db.ForeignKey('kelas.id'), nullable=False)
    mata_pelajaran_id = db.Column(db.Integer, db.ForeignKey('mata_pelajaran.id'), nullable=False)
    guru_id = db.Column(db.String(6), db.ForeignKey('guru.id'), nullable=True)
    daftar_rentang_ketercapaian = db.relationship(
        'RentangKetercapaianTP',
        backref='pengaturan_mapel_kelas',
        lazy=True,
        order_by='RentangKetercapaianTP.urutan'
    )
    jumlah_jp = db.Column(db.Integer, nullable=False, default=0)
    kkm = db.Column(
        db.Numeric(5, 2),
        nullable=False,
        default=70.00
    )
    tahun_pelajaran = db.Column(db.String(30), nullable=False)

    kelas = db.relationship('Kelas', backref='pengaturan_mapel')
    mata_pelajaran = db.relationship('MataPelajaran')
    guru = db.relationship('Guru')

# ==========================================
# ✅ TAMBAHKAN FUNGSI posisi_di_tahun() KE CLASS SISWA
# ==========================================
class Siswa(db.Model):
    __tablename__ = 'siswa'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    nis = db.Column(db.String(20), unique=True, nullable=False)
    nisn = db.Column(db.String(20), unique=True, nullable=True)
    nik = db.Column(db.String(20), nullable=True)
    nama = db.Column(db.String(100), nullable=False)
    jenis_kelamin = db.Column(db.String(20), nullable=False)
    agama = db.Column(db.String(30), nullable=True)
    tempat_lahir = db.Column(db.String(100))
    tanggal_lahir = db.Column(db.Date)
    
    tingkat = db.Column(db.String(1), nullable=True, index=True)
    kelas_id = db.Column(db.Integer, db.ForeignKey('kelas.id'), nullable=True, index=True)
    
    alamat = db.Column(db.Text)
    no_hp = db.Column(db.String(20), nullable=True)
    email = db.Column(db.String(100), unique=True, nullable=True)
    tahun_masuk = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(20), default='Aktif')
    nama_ayah = db.Column(db.String(100), nullable=True)
    nama_ibu = db.Column(db.String(100), nullable=True)
    no_hp_ortu = db.Column(db.String(20), nullable=True)
    pekerjaan_ayah = db.Column(db.String(50), nullable=True)
    pekerjaan_ibu = db.Column(db.String(50), nullable=True)

    # ==========================================
    # DATA ORANG TUA DAN WALI
    # ==========================================
    alamat_ortu = db.Column(db.Text, nullable=True)

    nama_wali = db.Column(db.String(100), nullable=True)
    pekerjaan_wali = db.Column(db.String(100), nullable=True)
    alamat_wali = db.Column(db.Text, nullable=True)
    no_hp_wali = db.Column(db.String(20), nullable=True)
    
    jenis_pendaftaran = db.Column(db.String(20), nullable=True)
    tanggal_diterima = db.Column(db.Date, nullable=True)
    tahun_diterima = db.Column(db.Integer, nullable=True)
    diterima_di_kelas = db.Column(db.Integer, db.ForeignKey('kelas.id'), nullable=True)
    
    sekolah_sd = db.Column(db.String(255), nullable=True)
    tahun_lulus_sd = db.Column(db.Integer, nullable=True)
    alamat_sekolah_sd = db.Column(db.Text, nullable=True)
    
    sekolah_asal_pindah = db.Column(db.String(255), nullable=True)
    tahun_pindah = db.Column(db.Integer, nullable=True)
    alamat_sekolah_pindah = db.Column(db.Text, nullable=True)
    dibuat_pada = db.Column(db.DateTime, default=datetime.utcnow)
    
    tanggal_non_aktif = db.Column(db.Date, nullable=True)
    alasan_non_aktif = db.Column(db.String(255), nullable=True)
    jenis_non_aktif = db.Column(db.String(20), nullable=True)
    sekolah_tujuan = db.Column(db.String(100), nullable=True)
    
    # ✅ TULIS SATU KALI SAJA
    akun = db.relationship('User', backref='siswa', uselist=False)
    kelas_sekarang = db.relationship('Kelas', back_populates='daftar_siswa', foreign_keys=[kelas_id])
    kelas_awal = db.relationship('Kelas', foreign_keys=[diterima_di_kelas])
    
    riwayat_semester = db.relationship(
        'RiwayatSemester',
        back_populates='siswa',
        lazy=True,
        cascade='all, delete-orphan',
        order_by='RiwayatSemester.tahun_pelajaran'
    )
    
    def posisi_di_tahun(self, kode_tahun):
        if not kode_tahun:
            return None
        return RiwayatKelas.query.filter_by(
            siswa_id=self.id,
            tahun_pelajaran=kode_tahun
        ).first()
    
    def __repr__(self):
        return f"<Siswa {self.nama} - Tingkat {self.tingkat}>"

    public_id = db.Column(
        db.String(36),
        unique=True,
        nullable=False,
        default=lambda: str(uuid.uuid4()),
        index=True
    )

class PrestasiSiswa(db.Model):
    __tablename__ = 'prestasi_siswa'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    siswa_id = db.Column(
        db.Integer,
        db.ForeignKey('siswa.id'),
        nullable=False,
        index=True
    )

    tahun_pelajaran = db.Column(
        db.String(20),
        db.ForeignKey('tahun_pelajaran.kode'),
        nullable=False,
        index=True
    )

    judul = db.Column(db.String(200), nullable=False)
    jenis = db.Column(db.String(30), nullable=False)
    tingkat_prestasi = db.Column(db.String(30), nullable=False)
    peringkat = db.Column(db.String(50), nullable=True)

    tahun = db.Column(db.Integer, nullable=False)
    tanggal = db.Column(db.Date, nullable=True)

    penyelenggara = db.Column(db.String(200), nullable=True)
    keterangan = db.Column(db.Text, nullable=True)

    dibuat_oleh = db.Column(
        db.Integer,
        db.ForeignKey('users.id'),
        nullable=True
    )

    dibuat_pada = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    diperbarui_pada = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )

    siswa = db.relationship(
        'Siswa',
        backref=db.backref('daftar_prestasi', lazy=True)
    )

    periode = db.relationship('TahunPelajaran')

    pembuat = db.relationship(
        'User',
        foreign_keys=[dibuat_oleh]
    )
    
# ==========================================
# ✅ TABEL RIWAYAT KELAS
# ==========================================
class RiwayatKelas(db.Model):
    __tablename__ = 'riwayat_kelas'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    siswa_id = db.Column(db.Integer, db.ForeignKey('siswa.id'), nullable=False)
    tahun_pelajaran = db.Column(db.String(20), nullable=False)
    tingkat = db.Column(db.String(1), nullable=False)  # 7, 8, 9
    kelas_id = db.Column(db.Integer, db.ForeignKey('kelas.id'), nullable=True)
    __table_args__ = (
        db.UniqueConstraint('siswa_id', 'tahun_pelajaran', name='_siswa_tahun_unik'),
    )

    siswa = db.relationship('Siswa', backref=db.backref('riwayat_kelas', lazy=True, cascade='all, delete-orphan'))
    kelas = db.relationship('Kelas', backref=db.backref('anggota_riwayat', lazy=True))

    def __repr__(self):
        return f"<RiwayatKelas {self.siswa_id} - {self.tahun_pelajaran} - Tingkat {self.tingkat}>"
    

# ==========================================
# CATATAN PERKEMBANGAN SISWA - WALI KELAS
# ==========================================
class CatatanPerkembanganSiswa(db.Model):
    __tablename__ = 'catatan_perkembangan_siswa'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    siswa_id = db.Column(
        db.Integer,
        db.ForeignKey('siswa.id'),
        nullable=False,
        index=True
    )

    kelas_id = db.Column(
        db.Integer,
        db.ForeignKey('kelas.id'),
        nullable=False,
        index=True
    )

    guru_id = db.Column(
        db.String(6),
        db.ForeignKey('guru.id'),
        nullable=False,
        index=True
    )

    tahun_pelajaran = db.Column(
        db.String(20),
        nullable=False,
        index=True
    )

    tanggal = db.Column(
        db.Date,
        nullable=False,
        default=date.today,
        index=True
    )

    kategori = db.Column(
        db.String(50),
        nullable=False
    )

    judul = db.Column(
        db.String(150),
        nullable=False
    )

    deskripsi = db.Column(
        db.Text,
        nullable=False
    )

    tindak_lanjut = db.Column(
        db.Text,
        nullable=True
    )

    status_tindak_lanjut = db.Column(
        db.String(30),
        nullable=False,
        default='belum_ditindaklanjuti'
    )

    dibuat_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )

    diperbarui_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    # Relasi ke siswa
    siswa = db.relationship(
        'Siswa',
        backref=db.backref(
            'catatan_perkembangan',
            lazy=True
        )
    )

    # Relasi ke kelas
    kelas = db.relationship(
        'Kelas',
        backref=db.backref(
            'catatan_perkembangan',
            lazy=True
        )
    )

    # Relasi ke guru pencatat
    guru = db.relationship(
        'Guru',
        backref=db.backref(
            'catatan_perkembangan_dibuat',
            lazy=True
        )
    )

    def __repr__(self):
        return (
            f"<CatatanPerkembanganSiswa "
            f"Siswa:{self.siswa_id} "
            f"Kategori:{self.kategori} "
            f"Tahun:{self.tahun_pelajaran}>"
        )

# ==========================================
# RIWAYAT PEMBINAAN SISWA - WALI KELAS
# ==========================================
class RiwayatPembinaanSiswa(db.Model):
    __tablename__ = 'riwayat_pembinaan_siswa'

    id = db.Column(
        db.Integer,
        primary_key=True,
        autoincrement=True
    )

    siswa_id = db.Column(
        db.Integer,
        db.ForeignKey('siswa.id'),
        nullable=False,
        index=True
    )

    kelas_id = db.Column(
        db.Integer,
        db.ForeignKey('kelas.id'),
        nullable=False,
        index=True
    )

    guru_id = db.Column(
        db.String(6),
        db.ForeignKey('guru.id'),
        nullable=False,
        index=True
    )

    tahun_pelajaran = db.Column(
        db.String(20),
        nullable=False,
        index=True
    )

    tanggal_kejadian = db.Column(
        db.Date,
        nullable=False,
        default=date.today,
        index=True
    )

    kategori = db.Column(
        db.String(50),
        nullable=False
    )

    tingkat_pembinaan = db.Column(
        db.String(30),
        nullable=False,
        default='pembinaan_awal'
    )

    judul = db.Column(
        db.String(150),
        nullable=False
    )

    kronologi = db.Column(
        db.Text,
        nullable=False
    )

    tindakan_pembinaan = db.Column(
        db.Text,
        nullable=False
    )

    hasil_pembinaan = db.Column(
        db.Text,
        nullable=True
    )

    perlu_pemantauan = db.Column(
        db.Boolean,
        nullable=False,
        default=True
    )

    tanggal_pemantauan = db.Column(
        db.Date,
        nullable=True
    )

    status = db.Column(
        db.String(30),
        nullable=False,
        default='dalam_pemantauan',
        index=True
    )

    komunikasi_orang_tua = db.Column(
        db.Boolean,
        nullable=False,
        default=False
    )

    catatan_orang_tua = db.Column(
        db.Text,
        nullable=True
    )

    dibuat_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )

    diperbarui_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    # Relasi siswa
    siswa = db.relationship(
        'Siswa',
        backref=db.backref(
            'riwayat_pembinaan',
            lazy=True
        )
    )

    # Relasi kelas
    kelas = db.relationship(
        'Kelas',
        backref=db.backref(
            'riwayat_pembinaan',
            lazy=True
        )
    )

    # Relasi guru pembina
    guru = db.relationship(
        'Guru',
        backref=db.backref(
            'riwayat_pembinaan_dibuat',
            lazy=True
        )
    )

    def __repr__(self):
        return (
            f"<RiwayatPembinaanSiswa "
            f"Siswa:{self.siswa_id} "
            f"Kategori:{self.kategori} "
            f"Tahun:{self.tahun_pelajaran}>"
        )

# ==========================================
# ✅ TABEL MATA PELAJARAN
# ==========================================
class MataPelajaran(db.Model):
    __tablename__ = 'mata_pelajaran'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    kode = db.Column(db.String(20), nullable=False)
    nama_pelajaran = db.Column(db.String(100), nullable=False)
    kelompok = db.Column(db.String(50))
    keterangan = db.Column(db.Text)

    __table_args__ = (
        db.UniqueConstraint('kode', name='_kode_mapel_unik'),
    )

    def __repr__(self):
        return f"<MataPelajaran {self.kode} - {self.nama_pelajaran}>"

class JadwalPelajaran(db.Model):
    __tablename__ = 'jadwal_pelajaran'
    id = db.Column(db.Integer, primary_key=True)
    kelas_id = db.Column(db.Integer, db.ForeignKey('kelas.id'), nullable=False)
    tahun_pelajaran = db.Column(db.String(50), nullable=False)
    hari = db.Column(db.String(20), nullable=False)
    jam_mulai = db.Column(db.String(10), nullable=False)
    jam_selesai = db.Column(db.String(10), nullable=False)
    mata_pelajaran_id = db.Column(db.Integer, db.ForeignKey('mata_pelajaran.id'))
    guru_id = db.Column(db.String(6), db.ForeignKey('guru.id'), nullable=False)

    __table_args__ = (
        db.UniqueConstraint('kelas_id', 'tahun_pelajaran', 'hari', 'jam_mulai', name='_jadwal_unik'),
    )

    kelas = db.relationship('Kelas', backref=db.backref('jadwal', lazy=True))
    mapel = db.relationship('MataPelajaran', backref=db.backref('jadwal', lazy=True))
    guru = db.relationship('Guru', backref=db.backref('jadwal', lazy=True))
    jenis_khusus = db.Column(db.String(20), nullable=True)

# ==========================================
# ✅ TABEL KEUANGAN UNTUK BENDAHARA
# ==========================================
class TransaksiKeuangan(db.Model):
    __tablename__ = 'transaksi_keuangan'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    jenis = db.Column(db.String(20), nullable=False) # 'masuk' atau 'keluar'
    keterangan = db.Column(db.String(200), nullable=False)
    nominal = db.Column(db.BigInteger, nullable=False)
    tanggal = db.Column(db.Date, nullable=False)
    bulan = db.Column(db.Integer, nullable=False)
    tahun = db.Column(db.Integer, nullable=False)
    tahun_pelajaran = db.Column(db.String(20), nullable=True)
    dibuat_pada = db.Column(db.DateTime, default=datetime.utcnow)

class PembayaranSiswa(db.Model):
    __tablename__ = 'pembayaran_siswa'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    siswa_id = db.Column(db.Integer, db.ForeignKey('siswa.id'), nullable=False)
    tahun_pelajaran = db.Column(db.String(20), nullable=False)
    bulan = db.Column(db.String(20), nullable=False)
    jumlah = db.Column(db.BigInteger, nullable=False)
    status = db.Column(db.String(20), default='Belum Lunas') # 'Lunas' / 'Belum Lunas'
    dibuat_pada = db.Column(db.DateTime, default=datetime.utcnow)

    siswa = db.relationship('Siswa', backref=db.backref('pembayaran', lazy=True))

# ==========================================
# ✅ TABEL PENGATURAN JENIS & NOMINAL PEMBAYARAN
# Pondasi utama: SPP, Pembangunan, Kelas Unggulan, Media, Peminatan, Ekskul, dll
# ==========================================
class JenisPembayaran(db.Model):
    __tablename__ = 'jenis_pembayaran'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    nama = db.Column(db.String(100), nullable=False)
    # ✅ SUDAH BENAR: tidak ada unique=True di sini
    kode = db.Column(db.String(50), nullable=False, index=True)
    pola_waktu = db.Column(db.String(50), nullable=False) 
    nominal = db.Column(db.BigInteger, nullable=False, default=0)
    keterangan = db.Column(db.Text, nullable=True)
    tahun_pelajaran = db.Column(db.String(20), nullable=False, index=True)
    aktif = db.Column(db.Boolean, default=True)
    dibuat_pada = db.Column(db.DateTime, default=datetime.utcnow)

    tgl_berlaku_mulai = db.Column(db.Date, default=date.today)
    tgl_berlaku_sampai = db.Column(db.Date, nullable=True)

    # ✅ SUDAH BENAR: Kunci unik gabungan
    __table_args__ = (
        db.UniqueConstraint('kode', 'tahun_pelajaran', name='_kode_tahun_pembayaran_uc'),
    )

    def __repr__(self):
        return f"<JenisPembayaran {self.nama} - {self.tahun_pelajaran}>"
    
# ==========================================
# ✅ TABEL TAGIHAN PER SISWA
# Menghubungkan jenis bayaran dengan siswa yang bersangkutan
# ==========================================
class TagihanSiswa(db.Model):
    __tablename__ = 'tagihan_siswa'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    siswa_id = db.Column(db.Integer, db.ForeignKey('siswa.id'), nullable=False)
    jenis_pembayaran_id = db.Column(db.Integer, db.ForeignKey('jenis_pembayaran.id'), nullable=False)
    bulan = db.Column(db.String(20), nullable=True)
    semester = db.Column(db.Integer, nullable=True)
    tahun_pelajaran = db.Column(db.String(20), nullable=False)
    nominal_tagihan = db.Column(db.BigInteger, nullable=False)
    sudah_dibayar = db.Column(db.BigInteger, default=0)
    status = db.Column(db.String(20), default='Belum Lunas', index=True)
    tanggal_jatuh_tempo = db.Column(db.Date, nullable=True)
    tanggal_lunas = db.Column(db.Date, nullable=True)
    dibuat_pada = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def sisa_tagihan(self):
        return (self.nominal_tagihan or 0) - (self.sudah_dibayar or 0)

    @property
    def jumlah_kali_bayar(self):
        return len(self.riwayat)

    @property
    def is_lunas(self):
        return self.sisa_tagihan <= 0

    @property
    def daftar_tanggal_bayar(self):
        return [r.tanggal_bayar for r in self.riwayat if r.tanggal_bayar]

    siswa = db.relationship('Siswa', backref=db.backref('daftar_tagihan', lazy=True, cascade='all, delete-orphan'))
    jenis = db.relationship('JenisPembayaran', backref=db.backref('tagihan', lazy=True))

    # ✅ DI PERBAIKI: pakai back_populates
    riwayat = db.relationship(
        'RiwayatPembayaran',
        back_populates='tagihan',
        lazy=True,
        cascade='all, delete-orphan',
        order_by='desc(RiwayatPembayaran.tanggal_bayar)'
    )

    def __repr__(self):
        return f"<TagihanSiswa {self.id} — Rp {self.nominal_tagihan:,} — {self.status}>"
    
# ==========================================
# ✅ TABEL RIWAYAT PEMBAYARAN
# Bukti saat bendahara mencatat uang masuk
# ==========================================
class RiwayatPembayaran(db.Model):
    __tablename__ = 'riwayat_pembayaran'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    tagihan_id = db.Column(db.Integer, db.ForeignKey('tagihan_siswa.id'), nullable=False)
    jumlah_bayar = db.Column(db.BigInteger, nullable=False)
    metode = db.Column(db.String(50), default='Tunai')
    tanggal_bayar = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    dicatat_oleh = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    keterangan = db.Column(db.Text, nullable=True)
    nomor_bukti = db.Column(db.String(50), unique=True, nullable=True)
    dibuat_pada = db.Column(db.DateTime, default=datetime.utcnow)

    # ✅ DI PERBAIKI: saling merujuk dengan back_populates
    tagihan = db.relationship(
        'TagihanSiswa',
        back_populates='riwayat',
        lazy=True
    )
    pencatat = db.relationship('User', backref=db.backref('pembayaran_dicatat', lazy=True))

    def __repr__(self):
        return f"<RiwayatBayar {self.id} - Rp {self.jumlah_bayar:,}>"

# ==========================================
# ✅ TABEL PENGHUBUNG: EKSKUL <-> SISWA (MANY-TO-MANY)
# ==========================================
ekskul_anggota = db.Table(
    'ekskul_anggota',
    db.Column('ekskul_id', db.Integer, db.ForeignKey('ekstrakurikuler.id'), primary_key=True),
    db.Column('siswa_id', db.Integer, db.ForeignKey('siswa.id'), primary_key=True)
)

class Ekstrakurikuler(db.Model):
    __tablename__ = 'ekstrakurikuler'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    nama = db.Column(db.String(100), nullable=False)
    pembina_id = db.Column(db.String(6), db.ForeignKey('guru.id'), nullable=True)
    keterangan = db.Column(db.Text, nullable=True)
    dibuat_pada = db.Column(db.DateTime, default=datetime.utcnow)
    tgl_mulai = db.Column(db.Date, nullable=False)
    tgl_selesai = db.Column(db.Date, nullable=False)
    tahun_pelajaran = db.Column(db.String(20), nullable=False, index=True)
    anggota = db.relationship('Siswa', secondary=ekskul_anggota, backref='ekstrakurikuler')
    pembina = db.relationship('Guru', backref='ekstrakurikuler_dibina')

    __table_args__ = (
        db.UniqueConstraint('nama', 'tahun_pelajaran', name='_nama_ekskul_tahun_uc'),
    )

    def __repr__(self):
        return f"<Ekstrakurikuler {self.nama} - {self.tahun_pelajaran}>"

# ==========================================
# ✅ TABEL JURNAL KEGIATAN EKSKUL
# ==========================================
class JurnalEkskul(db.Model):
    __tablename__ = 'jurnal_ekskul'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    ekskul_id = db.Column(db.Integer, db.ForeignKey('ekstrakurikuler.id'), nullable=False)
    tanggal_kegiatan = db.Column(db.Date, nullable=False)
    waktu_mulai = db.Column(db.String(10))
    waktu_selesai = db.Column(db.String(10))
    uraian_kegiatan = db.Column(db.Text, nullable=False)
    hasil_kegiatan = db.Column(db.Text, nullable=True)
    kendala = db.Column(db.Text, nullable=True)
    catatan_pembina = db.Column(db.Text, nullable=True)
    jumlah_hadir = db.Column(db.Integer, nullable=True)
    terlambat = db.Column(db.Integer, nullable=True)
    izin = db.Column(db.Integer, nullable=True)
    sakit = db.Column(db.Integer, nullable=True)
    alpha = db.Column(db.Integer, nullable=True)
    dibuat_oleh = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    dibuat_pada = db.Column(db.DateTime, default=datetime.utcnow)
    diperbarui_pada = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relasi
    ekskul = db.relationship('Ekstrakurikuler', backref=db.backref('jurnal', lazy=True, cascade='all, delete-orphan'))
    pencatat = db.relationship('User', backref='jurnal_ekskul_dicatat', lazy=True)

    def __repr__(self):
        return f"<Jurnal {self.tanggal_kegiatan} - {self.ekskul.nama}>"

peminatan_anggota = db.Table(
    'peminatan_anggota',
    db.Column('peminatan_id', db.Integer, db.ForeignKey('peminatan.id'), primary_key=True),
    db.Column('siswa_id', db.Integer, db.ForeignKey('siswa.id'), primary_key=True)
)

class Peminatan(db.Model):
    __tablename__ = 'peminatan' # Tambahkan nama tabel secara eksplisit

    id = db.Column(db.Integer, primary_key=True)
    nama = db.Column(db.String(100), nullable=False)
    tahun_pelajaran = db.Column(db.String(20), nullable=False, index=True)
    
    pembina_id = db.Column(db.String(6), db.ForeignKey('guru.id'), nullable=True)
    
    tgl_mulai = db.Column(db.Date, nullable=False)
    tgl_selesai = db.Column(db.Date, nullable=False)
    keterangan = db.Column(db.Text, nullable=True)

    pembina = db.relationship('Guru', backref='peminatan_dibina', foreign_keys=[pembina_id])
    anggota = db.relationship('Siswa', secondary=peminatan_anggota, backref='peminatan_diikuti')

    __table_args__ = (
        db.UniqueConstraint('nama', 'tahun_pelajaran', name='_nama_peminatan_tahun_uc'),
    )

# ==========================================
# ✅ TABEL BULAN LIBUR EKSTRAKURIKULER
# ==========================================
class BulanLiburEkskul(db.Model):
    __tablename__ = 'bulan_libur_ekskul'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    ekskul_id = db.Column(db.Integer, db.ForeignKey('ekstrakurikuler.id'), nullable=False)
    bulan = db.Column(db.Integer, nullable=False)   # 1 s.d. 12
    tahun = db.Column(db.Integer, nullable=False)    # misal 2025
    keterangan = db.Column(db.Text, nullable=True)
    dibuat_pada = db.Column(db.DateTime, default=datetime.utcnow)

    # Relasi balik ke Ekstrakurikuler
    ekskul = db.relationship('Ekstrakurikuler', backref=db.backref('bulan_libur', lazy=True, cascade='all, delete-orphan'))

    # Cegah bulan & tahun sama terdaftar ganda untuk satu ekskul
    __table_args__ = (
        db.UniqueConstraint('ekskul_id', 'bulan', 'tahun', name='_ekskul_bulan_tahun_unik'),
    )

    def __repr__(self):
        return f"<BulanLibur {self.bulan}/{self.tahun} - Ekskul {self.ekskul_id}>"

# ==========================================
# ✅ TABEL ABSENSI SISWA PER JURNAL
# ==========================================
class AbsensiJurnalEkskul(db.Model):
    __tablename__ = 'absensi_jurnal_ekskul'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    jurnal_id = db.Column(db.Integer, db.ForeignKey('jurnal_ekskul.id'), nullable=False)
    siswa_id = db.Column(db.Integer, db.ForeignKey('siswa.id'), nullable=False)
    status = db.Column(db.String(20), nullable=False, default='hadir') 
    # Isi: hadir / sakit / izin / alpha

    # Relasi
    jurnal = db.relationship('JurnalEkskul', backref=db.backref('daftar_absensi', lazy=True, cascade='all, delete-orphan'))
    siswa = db.relationship('Siswa', backref='absensi_ekskul')

    # Cegah siswa tercatat ganda di jurnal yang sama
    __table_args__ = (
        db.UniqueConstraint('jurnal_id', 'siswa_id', name='_jurnal_siswa_unik'),
    )

    def __repr__(self):
        return f"<Absensi Jurnal {self.jurnal_id} - Siswa {self.siswa_id}: {self.status}>"

# ==========================================
# ✅ TABEL JURNAL KEGIATAN PEMINATAN
# ==========================================
class JurnalPeminatan(db.Model):
    __tablename__ = 'jurnal_peminatan'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    peminatan_id = db.Column(db.Integer, db.ForeignKey('peminatan.id'), nullable=False)
    tanggal_kegiatan = db.Column(db.Date, nullable=False)
    waktu_mulai = db.Column(db.String(10))
    waktu_selesai = db.Column(db.String(10))
    uraian_kegiatan = db.Column(db.Text, nullable=False)
    hasil_kegiatan = db.Column(db.Text, nullable=True)
    kendala = db.Column(db.Text, nullable=True)
    catatan_pembina = db.Column(db.Text, nullable=True)
    jumlah_hadir = db.Column(db.Integer, nullable=True)
    terlambat = db.Column(db.Integer, nullable=True)
    izin = db.Column(db.Integer, nullable=True)
    sakit = db.Column(db.Integer, nullable=True)
    alpha = db.Column(db.Integer, nullable=True)
    dibuat_oleh = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    dibuat_pada = db.Column(db.DateTime, default=datetime.utcnow)
    diperbarui_pada = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relasi
    peminatan = db.relationship('Peminatan', backref=db.backref('jurnal', lazy=True, cascade='all, delete-orphan'))
    pencatat = db.relationship('User', backref='jurnal_peminatan_dicatat', lazy=True)

    def __repr__(self):
        return f"<JurnalPeminatan {self.tanggal_kegiatan} - {self.peminatan.nama}>"


# ==========================================
# ✅ TABEL BULAN LIBUR PEMINATAN
# ==========================================
class BulanLiburPeminatan(db.Model):
    __tablename__ = 'bulan_libur_peminatan'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    peminatan_id = db.Column(db.Integer, db.ForeignKey('peminatan.id'), nullable=False)
    bulan = db.Column(db.Integer, nullable=False)   # 1 s.d. 12
    tahun = db.Column(db.Integer, nullable=False)    # misal 2025
    keterangan = db.Column(db.Text, nullable=True)
    dibuat_pada = db.Column(db.DateTime, default=datetime.utcnow)

    # Relasi balik ke Peminatan
    peminatan = db.relationship('Peminatan', backref=db.backref('bulan_libur', lazy=True, cascade='all, delete-orphan'))

    # Cegah bulan & tahun sama terdaftar ganda untuk satu peminatan
    __table_args__ = (
        db.UniqueConstraint('peminatan_id', 'bulan', 'tahun', name='_peminatan_bulan_tahun_unik'),
    )

    def __repr__(self):
        return f"<BulanLiburPeminatan {self.bulan}/{self.tahun} - Peminatan {self.peminatan_id}>"


# ==========================================
# ✅ TABEL ABSENSI SISWA PER JURNAL PEMINATAN
# ==========================================
class AbsensiJurnalPeminatan(db.Model):
    __tablename__ = 'absensi_jurnal_peminatan'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    jurnal_id = db.Column(db.Integer, db.ForeignKey('jurnal_peminatan.id'), nullable=False)
    siswa_id = db.Column(db.Integer, db.ForeignKey('siswa.id'), nullable=False)
    status = db.Column(db.String(20), nullable=False, default='hadir') 
    # Isi: hadir / sakit / izin / alpha

    # Relasi
    jurnal = db.relationship('JurnalPeminatan', backref=db.backref('daftar_absensi', lazy=True, cascade='all, delete-orphan'))
    siswa = db.relationship('Siswa', backref='absensi_peminatan')

    # Cegah siswa tercatat ganda di jurnal yang sama
    __table_args__ = (
        db.UniqueConstraint('jurnal_id', 'siswa_id', name='_jurnal_peminatan_siswa_unik'),
    )

    def __repr__(self):
        return f"<AbsensiJurnalPeminatan {self.jurnal_id} - Siswa {self.siswa_id}: {self.status}>"

# ============================================================
# MODEL INDIKATOR PENILAIAN EKSTRAKURIKULER & PEMINATAN
# ============================================================
class IndikatorPenilaianKegiatan(db.Model):
    __tablename__ = 'indikator_penilaian_kegiatan'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    # Salah satu saja yang boleh diisi
    ekskul_id = db.Column(
        db.Integer,
        db.ForeignKey('ekstrakurikuler.id'),
        nullable=True,
        index=True
    )

    peminatan_id = db.Column(
        db.Integer,
        db.ForeignKey('peminatan.id'),
        nullable=True,
        index=True
    )

    nama_indikator = db.Column(db.String(150), nullable=False)
    bobot = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    urutan = db.Column(db.Integer, nullable=False, default=1)
    aktif = db.Column(db.Boolean, nullable=False, default=True)

    dibuat_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )

    diperbarui_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    __table_args__ = (
        db.CheckConstraint(
            """
            (
                ekskul_id IS NOT NULL
                AND peminatan_id IS NULL
            )
            OR
            (
                ekskul_id IS NULL
                AND peminatan_id IS NOT NULL
            )
            """,
            name='ck_indikator_satu_jenis_kegiatan'
        ),

        db.CheckConstraint(
            'bobot >= 0 AND bobot <= 100',
            name='ck_indikator_bobot_valid'
        ),

        db.UniqueConstraint(
            'ekskul_id',
            'nama_indikator',
            name='uq_indikator_ekskul'
        ),

        db.UniqueConstraint(
            'peminatan_id',
            'nama_indikator',
            name='uq_indikator_peminatan'
        ),

        db.Index(
            'ix_indikator_ekskul_urutan',
            'ekskul_id',
            'urutan'
        ),

        db.Index(
            'ix_indikator_peminatan_urutan',
            'peminatan_id',
            'urutan'
        )
    )

    ekskul = db.relationship(
        'Ekstrakurikuler',
        backref=db.backref('indikator_penilaian', lazy=True)
    )

    peminatan = db.relationship(
        'Peminatan',
        backref=db.backref('indikator_penilaian', lazy=True)
    )

    def __repr__(self):
        return f'<IndikatorPenilaianKegiatan {self.nama_indikator}>'

# ============================================================
# MODEL PENILAIAN KEGIATAN
# ============================================================

class PenilaianKegiatan(db.Model):
    __tablename__ = 'penilaian_kegiatan'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    siswa_id = db.Column(
        db.Integer,
        db.ForeignKey('siswa.id'),
        nullable=False,
        index=True
    )

    # Salah satu saja yang boleh diisi
    ekskul_id = db.Column(
        db.Integer,
        db.ForeignKey('ekstrakurikuler.id'),
        nullable=True,
        index=True
    )

    peminatan_id = db.Column(
        db.Integer,
        db.ForeignKey('peminatan.id'),
        nullable=True,
        index=True
    )

    # Contoh: 2026/2027-1
    tahun_pelajaran = db.Column(
        db.String(20),
        nullable=False,
        index=True
    )

    nilai_akhir = db.Column(
        db.Numeric(5, 2),
        nullable=True
    )

    predikat = db.Column(db.String(50), nullable=True)

    deskripsi = db.Column(
        db.Text,
        nullable=True
    )

    deskripsi_template = db.Column(
        db.Text,
        nullable=True
    )

    # draft / disahkan
    status = db.Column(
        db.String(20),
        nullable=False,
        default='draft',
        index=True
    )

    dibuat_oleh = db.Column(
        db.Integer,
        db.ForeignKey('users.id'),
        nullable=True
    )

    disahkan_oleh = db.Column(
        db.Integer,
        db.ForeignKey('users.id'),
        nullable=True
    )

    dibuat_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )

    diperbarui_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    disahkan_pada = db.Column(
        db.DateTime,
        nullable=True
    )

    __table_args__ = (
        db.CheckConstraint(
            """
            (
                ekskul_id IS NOT NULL
                AND peminatan_id IS NULL
            )
            OR
            (
                ekskul_id IS NULL
                AND peminatan_id IS NOT NULL
            )
            """,
            name='ck_penilaian_satu_jenis_kegiatan'
        ),

        db.CheckConstraint(
            """
            nilai_akhir IS NULL
            OR (
                nilai_akhir >= 0
                AND nilai_akhir <= 100
            )
            """,
            name='ck_penilaian_nilai_valid'
        ),

        db.UniqueConstraint(
            'siswa_id',
            'ekskul_id',
            'tahun_pelajaran',
            name='uq_penilaian_siswa_ekskul_periode'
        ),

        db.UniqueConstraint(
            'siswa_id',
            'peminatan_id',
            'tahun_pelajaran',
            name='uq_penilaian_siswa_peminatan_periode'
        )
    )

    siswa = db.relationship(
        'Siswa',
        backref=db.backref('penilaian_kegiatan', lazy=True)
    )

    ekskul = db.relationship(
        'Ekstrakurikuler',
        backref=db.backref('penilaian_siswa', lazy=True)
    )

    peminatan = db.relationship(
        'Peminatan',
        backref=db.backref('penilaian_siswa', lazy=True)
    )

    pembuat = db.relationship(
        'User',
        foreign_keys=[dibuat_oleh]
    )

    pengesah = db.relationship(
        'User',
        foreign_keys=[disahkan_oleh]
    )

    detail_nilai = db.relationship(
        'DetailPenilaianKegiatan',
        back_populates='penilaian',
        cascade='all, delete-orphan',
        order_by='DetailPenilaianKegiatan.urutan'
    )

    def __repr__(self):
        return f'<PenilaianKegiatan {self.id}>'

# ============================================================
# MODEL DETAIL NILAI INDIKATOR
# ============================================================

class DetailPenilaianKegiatan(db.Model):
    __tablename__ = 'detail_penilaian_kegiatan'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    penilaian_id = db.Column(
        db.Integer,
        db.ForeignKey('penilaian_kegiatan.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )

    indikator_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'indikator_penilaian_kegiatan.id',
            ondelete='SET NULL'
        ),
        nullable=True,
        index=True
    )

    # Snapshot indikator ketika nilai dimasukkan
    nama_indikator = db.Column(
        db.String(150),
        nullable=False
    )

    bobot = db.Column(
        db.Numeric(5, 2),
        nullable=False
    )

    nilai = db.Column(
        db.Numeric(5, 2),
        nullable=True
    )

    predikat = db.Column(
        db.String(50),
        nullable=True
    )

    urutan = db.Column(
        db.Integer,
        nullable=False,
        default=1
    )

    dibuat_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )

    __table_args__ = (
        db.CheckConstraint(
            'bobot >= 0 AND bobot <= 100',
            name='ck_detail_bobot_valid'
        ),

        db.CheckConstraint(
            """
            nilai IS NULL
            OR (
                nilai >= 0
                AND nilai <= 100
            )
            """,
            name='ck_detail_nilai_valid'
        ),

        db.Index(
            'ix_detail_penilaian_urutan',
            'penilaian_id',
            'urutan'
        )
    )

    penilaian = db.relationship(
        'PenilaianKegiatan',
        back_populates='detail_nilai'
    )

    indikator = db.relationship(
        'IndikatorPenilaianKegiatan'
    )

    def __repr__(self):
        return f'<DetailPenilaianKegiatan {self.nama_indikator}>'
    
# ==========================================
# ✅ TABEL ABSENSI GURU
# ==========================================
class AbsensiGuru(db.Model):
    __tablename__ = 'absensi_guru'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    guru_id = db.Column(db.String(6), db.ForeignKey('guru.id'), nullable=False)
    tanggal = db.Column(db.Date, nullable=False)
    jam_masuk = db.Column(db.String(10), nullable=True)
    jam_pulang = db.Column(db.String(10), nullable=True) 
    status = db.Column(db.String(20), nullable=False, default='hadir')
    keterangan = db.Column(db.Text, nullable=True)
    dibuat_pada = db.Column(db.DateTime, default=datetime.utcnow)
    diperbarui_pada = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    guru = db.relationship('Guru', backref=db.backref('daftar_absensi', lazy=True))

    __table_args__ = (
        db.UniqueConstraint('guru_id', 'tanggal', name='_guru_tanggal_unik'),
    )
    jam_izin = db.Column(db.String(5), nullable=True)
    def __repr__(self):
        return f"<AbsensiGuru {self.tanggal} - {self.guru.nama}: {self.status}>"

# ==========================================
# ✅ TABEL GAJI GURU
# ==========================================
class GajiGuru(db.Model):
    __tablename__ = 'gaji_guru'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    guru_id = db.Column(db.String(6), db.ForeignKey('guru.id'), nullable=False)
    bulan = db.Column(db.Integer, nullable=False)   # 1-12
    tahun = db.Column(db.Integer, nullable=False)
    
    # Komponen Penerimaan
    gaji_pokok = db.Column(db.Numeric(12,2), default=0)
    tunjangan_jabatan = db.Column(db.Numeric(12,2), default=0)
    tunjangan_fungsional = db.Column(db.Numeric(12,2), default=0)
    tunjangan_lain = db.Column(db.Numeric(12,2), default=0)
    bonus = db.Column(db.Numeric(12,2), default=0)
    
    # Komponen Potongan
    potongan_wajib = db.Column(db.Numeric(12,2), default=0)
    pph = db.Column(db.Numeric(12,2), default=0)
    potongan_terlambat = db.Column(db.Numeric(12,2), default=0)
    pinjaman = db.Column(db.Numeric(12,2), default=0)
    
    # Hasil Perhitungan (bisa disimpan atau dihitung otomatis)
    total_penerimaan = db.Column(db.Numeric(12,2), default=0)
    total_potongan = db.Column(db.Numeric(12,2), default=0)
    gaji_bersih = db.Column(db.Numeric(12,2), default=0)
    
    # Status & Bukti
    # Status Pembayaran
    status = db.Column(db.String(20), default='dibayar')

    # Status Penerbitan Slip Gaji
    status_penerbitan = db.Column(
        db.String(20),
        nullable=False,
        default='draft',
        server_default='draft'
    )

    # Bukti Pembayaran
    tanggal_dibayar = db.Column(db.Date)
    kode_verifikasi = db.Column(db.String(20))

    # Relasi ke Guru
    guru = db.relationship('Guru', backref=db.backref('daftar_gaji', lazy=True, cascade='all, delete-orphan'))

    # Cegah gaji ganda di bulan yang sama
    __table_args__ = (
        db.UniqueConstraint('guru_id', 'bulan', 'tahun', name='_gaji_bulan_tahun_unik'),
    )

    detail_komponen = db.relationship(
        'DetailGajiGuru',
        back_populates='gaji',
        cascade='all, delete-orphan',
        lazy='selectin',
        order_by='DetailGajiGuru.urutan'
    )

    def __repr__(self):
        return f"<GajiGuru {self.guru.nama} - {self.bulan}/{self.tahun}: Rp {self.gaji_bersih:,}>"

# ==========================================
# DETAIL KOMPONEN GAJI GURU (DINAMIS)
# ==========================================
class DetailGajiGuru(db.Model):
    __tablename__ = 'detail_gaji_guru'

    id = db.Column(
        db.Integer,
        primary_key=True,
        autoincrement=True
    )

    gaji_id = db.Column(
        db.Integer,
        db.ForeignKey('gaji_guru.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )

    jenis = db.Column(
        db.String(20),
        nullable=False
    )

    nama_item = db.Column(
        db.String(120),
        nullable=False
    )

    nominal = db.Column(
        db.Numeric(14, 2),
        nullable=False,
        default=0
    )

    urutan = db.Column(
        db.Integer,
        nullable=False,
        default=0
    )

    gaji = db.relationship(
        'GajiGuru',
        back_populates='detail_komponen'
    )

    __table_args__ = (
        db.CheckConstraint(
            "jenis IN ('penerimaan', 'potongan')",
            name='check_jenis_detail_gaji'
        ),
    )

# ==========================================
# ✅ TABEL 1: PENGATURAN JAM KERJA ABSENSI
# Menyimpan jam masuk, terlambat, pulang standar & khusus Jumat
# ==========================================
class PengaturanJamKerja(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    jam_masuk = db.Column(db.Time, nullable=True)
    batas_terlambat = db.Column(db.Time, nullable=True)
    jam_tutup_absensi = db.Column(db.Time, nullable=True)
    jam_pulang = db.Column(db.Time, nullable=True)
    jam_masuk_jumat = db.Column(db.Time, nullable=True)
    batas_terlambat_jumat = db.Column(db.Time, nullable=True)
    jam_tutup_absensi_jumat = db.Column(db.Time, nullable=True)
    jam_pulang_jumat = db.Column(db.Time, nullable=True)
    diperbarui_pada = db.Column(db.DateTime, default=datetime.utcnow)
    diperbarui_oleh = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    
    @staticmethod
    def ambil_atau_buat():
        obj = PengaturanJamKerja.query.order_by(PengaturanJamKerja.id.desc()).first()
        if not obj:
            from datetime import time
            obj = PengaturanJamKerja(
                jam_masuk=time(7, 0),
                batas_terlambat=time(7, 15),
                jam_tutup_absensi=time(9, 0),
                jam_pulang=time(15, 0),
                jam_masuk_jumat=time(7, 0),
                batas_terlambat_jumat = time(7, 15),
                jam_tutup_absensi_jumat = time(9, 0),
                jam_pulang_jumat=time(11, 30)
            )
            db.session.add(obj)
            db.session.commit()
        return obj
    
# ==========================================
# ✅ TABEL 2: TANGGAL PENGECUALIAN
# Untuk hari tertentu pulang lebih awal karena kegiatan
# ==========================================
class TanggalPengecualian(db.Model):
    __tablename__ = 'tanggal_pengecualian'
    
    id = db.Column(db.Integer, primary_key=True)
    tanggal = db.Column(db.Date, nullable=False, unique=True)
    
    jam_masuk = db.Column(db.Time, nullable=False)
    jam_pulang = db.Column(db.Time, nullable=False)
    
    keterangan = db.Column(db.String(200), nullable=True)  # misal: "Upacara", "Kegiatan Sekolah"
    dibuat_pada = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        db.UniqueConstraint('tanggal', name='_tanggal_pengecualian_unik'),
    )
    
    def __repr__(self):
        return f"<Pengecualian {self.tanggal} Pulang={self.jam_pulang} — {self.keterangan}>"

# ==========================================
# ✅ TABEL RATA-RATA KEHADIRAN GURU (DIPERBAIKI: Senin-Jumat = Hari Kerja)
# ==========================================
class RataKehadiranGuru(db.Model):
    __tablename__ = 'rata_kehadiran_guru'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    guru_id = db.Column(db.String(6), db.ForeignKey('guru.id'), nullable=False)
    tahun_pelajaran = db.Column(db.String(20), nullable=False)
    bulan = db.Column(db.Integer, nullable=False)  # 1-12
    tahun = db.Column(db.Integer, nullable=False)
    
    hari_kerja_aktif = db.Column(db.Integer, default=0)  # Hanya Senin-Jumat
    hadir = db.Column(db.Integer, default=0)
    terlambat = db.Column(db.Integer, default=0)
    sakit = db.Column(db.Integer, default=0)
    izin = db.Column(db.Integer, default=0)
    alpha = db.Column(db.Integer, default=0)
    
    persen_kehadiran = db.Column(db.Numeric(5, 2), default=0.00)
    keterangan = db.Column(db.Text, nullable=True)
    dibuat_pada = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        db.UniqueConstraint('guru_id', 'tahun_pelajaran', 'bulan', 'tahun', 
                            name='_ratahadir_guru_periode_unik'),
    )
    
    guru = db.relationship('Guru', backref=db.backref('daftar_rata_kehadiran', 
                                                        lazy=True, 
                                                        cascade='all, delete-orphan'))
    
    def hitung_persen(self):
        """Hitung ulang persentase kehadiran"""
        if self.hari_kerja_aktif and self.hari_kerja_aktif > 0:
            self.persen_kehadiran = round((self.hadir / self.hari_kerja_aktif) * 100, 2)
        else:
            self.persen_kehadiran = 0.00

    @staticmethod
    def daftar_hari_kerja_di_bulan(bulan, tahun):
        """
        Menghasilkan daftar tanggal hari kerja (Senin-Jumat) dalam bulan & tahun tertentu
        — Sabtu & Minggu DIKECUALIKAN
        """
        from datetime import date, timedelta
        hari_kerja = []
        hari = date(tahun, bulan, 1)
        # Maju ke bulan berikutnya, lalu mundur 1 hari
        if bulan == 12:
            bulan_berikut, tahun_berikut = 1, tahun + 1
        else:
            bulan_berikut, tahun_berikut = bulan + 1, tahun
        hari_terakhir = (date(tahun_berikut, bulan_berikut, 1) - timedelta(days=1))
        
        while hari <= hari_terakhir:
            # weekday(): 0=Senin, 4=Jumat, 5=Sabtu, 6=Minggu
            if hari.weekday() < 5:  # Hanya Senin s.d. Jumat
                hari_kerja.append(hari)
            hari += timedelta(days=1)
        return hari_kerja

    @staticmethod
    def buat_atau_perbarui(guru_id, tahun_pelajaran, bulan, tahun):
        """
        Buat/perbarui ringkasan kehadiran — hari kerja = Senin-Jumat
        """
        from datetime import date
        from sqlalchemy import extract
        
        # 1. Daftar hari kerja resmi bulan ini
        daftar_hk = RataKehadiranGuru.daftar_hari_kerja_di_bulan(bulan, tahun)
        total_hari_kerja = len(daftar_hk)
        
        # 2. Ambil absensi yang sudah tercatat (Senin-Jumat saja)
        daftar_absensi = AbsensiGuru.query.filter(
            AbsensiGuru.guru_id == guru_id,
            extract('year', AbsensiGuru.tanggal) == tahun,
            extract('month', AbsensiGuru.tanggal) == bulan
        ).all()
        
        # 3. Susun absensi per tanggal untuk dicek
        absensi_map = {a.tanggal: a for a in daftar_absensi}
        
        hadir = terlambat = sakit = izin = alpha = 0
        
        pengaturan = PengaturanJamKerja.ambil_atau_buat()
        
        for tgl in daftar_hk:
            absen = absensi_map.get(tgl)
            
            if not absen:
                # Belum ada catatan — dihitung belum diisi / alpha
                alpha += 1
                continue
            
            status = (absen.status or '').lower()
            
            if status == 'hadir':
                hari_ke = tgl.weekday()  # 0=Senin, 4=Jumat
                batas = pengaturan.batas_terlambat_jumat if hari_ke == 4 else pengaturan.batas_terlambat
                
                terlambat_flag = False
                if batas and absen.jam_masuk:
                    try:
                        jm = datetime.strptime(absen.jam_masuk, "%H:%M").time()
                        if jm > batas:
                            terlambat_flag = True
                    except (ValueError, TypeError):
                        pass
                
                if terlambat_flag:
                    terlambat += 1
                else:
                    hadir += 1
            elif status == 'sakit':
                sakit += 1
            elif status == 'izin':
                izin += 1
            elif status == 'alpha':
                alpha += 1
        
        # 4. Simpan / perbarui
        rata = RataKehadiranGuru.query.filter_by(
            guru_id=guru_id,
            tahun_pelajaran=tahun_pelajaran,
            bulan=bulan,
            tahun=tahun
        ).first()
        
        if not rata:
            rata = RataKehadiranGuru(
                guru_id=guru_id,
                tahun_pelajaran=tahun_pelajaran,
                bulan=bulan,
                tahun=tahun
            )
            db.session.add(rata)
        
        rata.hari_kerja_aktif = total_hari_kerja
        rata.hadir = hadir
        rata.terlambat = terlambat
        rata.sakit = sakit
        rata.izin = izin
        rata.alpha = alpha
        rata.hitung_persen()
        
        db.session.commit()
        return rata
    
    @staticmethod
    def hitung_semua_periode(tahun_pelajaran, bulan, tahun):
        daftar_guru = Guru.query.filter_by(status='Aktif').all()
        hasil = []
        for guru in daftar_guru:
            hasil.append(RataKehadiranGuru.buat_atau_perbarui(
                guru.id, tahun_pelajaran, bulan, tahun
            ))
        return hasil
    
    def __repr__(self):
        return f"<RataKehadiran {self.guru.nama} {self.bulan}/{self.tahun}: {self.persen_kehadiran}%>"

# ==========================================
# JURNAL MENGAJAR GURU
# Terhubung langsung dengan jadwal pelajaran
# ==========================================
class JurnalMengajar(db.Model):
    __tablename__ = 'jurnal_mengajar'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    # Relasi utama ke jadwal
    jadwal_id = db.Column(
        db.Integer,
        db.ForeignKey('jadwal_pelajaran.id'),
        nullable=False,
        index=True
    )

    guru_id = db.Column(
        db.String(6),
        db.ForeignKey('guru.id'),
        nullable=False,
        index=True
    )

    mata_pelajaran_id = db.Column(
        db.Integer,
        db.ForeignKey('mata_pelajaran.id'),
        nullable=False
    )

    kelas_id = db.Column(
        db.Integer,
        db.ForeignKey('kelas.id'),
        nullable=False
    )

    tahun_pelajaran = db.Column(
        db.String(50),
        nullable=False,
        index=True
    )

    tanggal = db.Column(
        db.Date,
        nullable=False,
        index=True
    )

    # Waktu disimpan sebagai snapshot jadwal ketika jurnal dibuat
    jam_mulai = db.Column(db.String(10), nullable=False)
    jam_selesai = db.Column(db.String(10), nullable=False)

    # Isi jurnal
    materi = db.Column(db.Text, nullable=False)
    kegiatan = db.Column(db.Text, nullable=True)
    metode = db.Column(db.String(100), nullable=True)
    catatan = db.Column(db.Text, nullable=True)

    # Status jurnal
    status = db.Column(
        db.String(30),
        nullable=False,
        default='jurnal_tersimpan'
    )

    dibuat_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )

    diperbarui_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    # Relasi
    jadwal = db.relationship(
        'JadwalPelajaran',
        backref=db.backref('daftar_jurnal', lazy=True)
    )

    guru = db.relationship(
        'Guru',
        backref=db.backref('jurnal_mengajar', lazy=True)
    )

    mata_pelajaran = db.relationship('MataPelajaran')
    kelas = db.relationship('Kelas')

    daftar_absensi = db.relationship(
        'AbsensiJurnalMengajar',
        back_populates='jurnal',
        lazy='selectin',
        cascade='all, delete-orphan',
        order_by='AbsensiJurnalMengajar.siswa_id'
    )

    # Satu jadwal hanya boleh memiliki satu jurnal per tanggal
    __table_args__ = (
        db.UniqueConstraint(
            'jadwal_id',
            'tanggal',
            name='_jurnal_jadwal_tanggal_unik'
        ),
    )

    @property
    def jumlah_hadir(self):
        return sum(
            1 for a in self.daftar_absensi
            if a.status == 'hadir'
        )

    @property
    def jumlah_sakit(self):
        return sum(
            1 for a in self.daftar_absensi
            if a.status == 'sakit'
        )

    @property
    def jumlah_izin(self):
        return sum(
            1 for a in self.daftar_absensi
            if a.status == 'izin'
        )

    @property
    def jumlah_alpha(self):
        return sum(
            1 for a in self.daftar_absensi
            if a.status == 'alpha'
        )

    def __repr__(self):
        return (
            f"<JurnalMengajar {self.tanggal} - "
            f"{self.mata_pelajaran.nama_pelajaran} - "
            f"{self.kelas.nama_kelas}>"
        )

# ==========================================
# ABSENSI SISWA PER JURNAL MENGAJAR
# ==========================================
class AbsensiJurnalMengajar(db.Model):
    __tablename__ = 'absensi_jurnal_mengajar'

    id = db.Column(
        db.Integer,
        primary_key=True,
        autoincrement=True
    )

    jurnal_id = db.Column(
        db.Integer,
        db.ForeignKey('jurnal_mengajar.id'),
        nullable=False,
        index=True
    )

    siswa_id = db.Column(
        db.Integer,
        db.ForeignKey('siswa.id'),
        nullable=False,
        index=True
    )

    # hadir / sakit / izin / alpha
    status = db.Column(
        db.String(20),
        nullable=False,
        default='hadir'
    )

    keterangan = db.Column(
        db.String(255),
        nullable=True
    )

    nilai_partisipasi = db.Column(
        db.Numeric(5, 2),
        nullable=True
    )

    catatan_partisipasi = db.Column(
        db.Text,
        nullable=True
    )

    dibuat_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )

    diperbarui_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    jurnal = db.relationship(
        'JurnalMengajar',
        back_populates='daftar_absensi'
    )

    siswa = db.relationship(
        'Siswa',
        backref=db.backref(
            'absensi_jurnal_mengajar',
            lazy=True
        )
    )

    __table_args__ = (
        db.UniqueConstraint(
            'jurnal_id',
            'siswa_id',
            name='_jurnal_mengajar_siswa_unik'
        ),
        db.CheckConstraint(
            "status IN ('hadir', 'sakit', 'izin', 'alpha')",
            name='_absensi_jurnal_mengajar_status_valid'
        ),
    )

    def __repr__(self):
        return (
            f"<AbsensiJurnalMengajar "
            f"Jurnal:{self.jurnal_id} "
            f"Siswa:{self.siswa_id} "
            f"Status:{self.status}>"
        )

# ==========================================
# ✅ TABEL RIWAYAT SEMESTER
# ==========================================
class RiwayatSemester(db.Model):
    __tablename__ = 'riwayat_semester'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    siswa_id = db.Column(db.Integer, db.ForeignKey('siswa.id'), nullable=False)
    tahun_pelajaran = db.Column(db.String(20), nullable=False)
    semester = db.Column(db.Integer, nullable=False)  # 1 = Ganjil, 2 = Genap
    status_awal = db.Column(db.String(50), nullable=True)
    status_akhir = db.Column(db.String(50), nullable=True)
    keaktifan = db.Column(db.String(20), nullable=False)
    tingkat_saat_itu = db.Column(db.String(10), nullable=True)
    kelas_nama = db.Column(db.String(100), nullable=True)
    dibuat_pada = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        db.UniqueConstraint('siswa_id', 'tahun_pelajaran', 'semester', 
                            name='_riwayat_semester_unik'),
    )
    
    siswa = db.relationship('Siswa', back_populates='riwayat_semester', 
                                lazy=True )
    
    # Fungsi simpan() yang dipakai di naik_kelas.py
    def simpan(self):
        db.session.add(self)
        db.session.commit()
    
    def __repr__(self):
        return f"<RiwayatSemester Siswa:{self.siswa_id} {self.tahun_pelajaran}-{self.semester}>"
    

# ==========================================
# SISTEM PENILAIAN AKADEMIK
# ==========================================

class Penilaian(db.Model):
    __tablename__ = 'penilaian'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    jurnal_id = db.Column(
        db.Integer,
        db.ForeignKey('jurnal_mengajar.id'),
        nullable=True,
        unique=True,
        index=True
    )

    jurnal = db.relationship(
        'JurnalMengajar',
        backref=db.backref('penilaian_terkait', uselist=False)
    )

    bentuk_tugas = db.Column(
        db.String(20),
        nullable=True
    )

    pengaturan_mapel_kelas_id = db.Column(
        db.Integer,
        db.ForeignKey('pengaturan_mapel_kelas.id'),
        nullable=False,
        index=True
    )

    guru_id = db.Column(
        db.String(6),
        db.ForeignKey('guru.id'),
        nullable=False,
        index=True
    )

    tahun_pelajaran = db.Column(
        db.String(30),
        nullable=False,
        index=True
    )

    # tugas, formatif, sumatif, pts, pas, praktik, proyek, dll.
    jenis = db.Column(
        db.String(30),
        nullable=False
    )

    judul = db.Column(
        db.String(150),
        nullable=False
    )

    deskripsi = db.Column(db.Text, nullable=True)

    tanggal = db.Column(
        db.Date,
        nullable=False,
        default=date.today
    )

    nilai_maksimal = db.Column(
        db.Numeric(7, 2),
        nullable=False,
        default=100
    )

    # Bobot penilaian terhadap nilai akhir (persentase)
    bobot = db.Column(
        db.Numeric(5, 2),
        nullable=False,
        default=0
    )

    # draft / aktif / ditutup
    status = db.Column(
        db.String(20),
        nullable=False,
        default='draft',
        index=True
    )

    dibuat_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )

    diperbarui_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    pengaturan_mapel_kelas = db.relationship(
        'PengaturanMapelKelas',
        backref=db.backref('daftar_penilaian', lazy=True)
    )

    guru = db.relationship(
        'Guru',
        backref=db.backref('penilaian_dibuat', lazy=True)
    )

    daftar_nilai = db.relationship(
        'NilaiSiswa',
        back_populates='penilaian',
        cascade='all, delete-orphan',
        lazy='selectin'
    )

    __table_args__ = (
        db.CheckConstraint(
            'nilai_maksimal > 0',
            name='ck_penilaian_nilai_maksimal'
        ),
        db.CheckConstraint(
            'bobot >= 0 AND bobot <= 100',
            name='ck_penilaian_bobot'
        ),
        db.CheckConstraint(
            "status IN ('draft', 'aktif', 'ditutup')",
            name='ck_penilaian_status'
        ),
    )

    def __repr__(self):
        return f"<Penilaian {self.judul} - {self.tahun_pelajaran}>"

class PenilaianSikapRapor(db.Model):
    __tablename__ = 'penilaian_sikap_rapor'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    siswa_id = db.Column(
        db.Integer,
        db.ForeignKey('siswa.id'),
        nullable=False
    )

    kelas_id = db.Column(
        db.Integer,
        db.ForeignKey('kelas.id'),
        nullable=False
    )

    tahun_pelajaran = db.Column(
        db.String(30),
        nullable=False,
        index=True
    )

    # Hasil setiap indikator dalam format JSON
    spiritual = db.Column(db.Text, nullable=False, default='{}')
    sosial = db.Column(db.Text, nullable=False, default='{}')

    # Kesimpulan akhir
    kesimpulan_spiritual = db.Column(
        db.String(5),
        nullable=True
    )

    kesimpulan_sosial = db.Column(
        db.String(5),
        nullable=True
    )

    # Catatan pengamatan
    catatan_spiritual = db.Column(db.Text, nullable=True)
    catatan_sosial = db.Column(db.Text, nullable=True)

    # Deskripsi akhir yang dapat diedit
    deskripsi_spiritual = db.Column(db.Text, nullable=True)
    deskripsi_sosial = db.Column(db.Text, nullable=True)

    # Status penetapan masing-masing aspek
    status_spiritual = db.Column(
        db.String(20),
        nullable=False,
        default='belum'
    )

    status_sosial = db.Column(
        db.String(20),
        nullable=False,
        default='belum'
    )

    # Riwayat penetapan Spiritual
    ditetapkan_oleh_spiritual = db.Column(
        db.Integer,
        db.ForeignKey('users.id'),
        nullable=True
    )

    ditetapkan_pada_spiritual = db.Column(
        db.DateTime,
        nullable=True
    )

    # Riwayat penetapan Sosial
    ditetapkan_oleh_sosial = db.Column(
        db.Integer,
        db.ForeignKey('users.id'),
        nullable=True
    )

    ditetapkan_pada_sosial = db.Column(
        db.DateTime,
        nullable=True
    )

    dibuat_oleh = db.Column(
        db.Integer,
        db.ForeignKey('users.id'),
        nullable=False
    )

    ditetapkan_oleh = db.Column(
        db.Integer,
        db.ForeignKey('users.id'),
        nullable=True
    )

    dibuat_pada = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    diperbarui_pada = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )

    ditetapkan_pada = db.Column(db.DateTime, nullable=True)

    siswa = db.relationship('Siswa')
    kelas = db.relationship('Kelas')

    __table_args__ = (
        db.UniqueConstraint(
            'siswa_id',
            'kelas_id',
            'tahun_pelajaran',
            name='uq_penilaian_sikap_siswa_kelas_semester'
        ),
    )

# ==========================================
# CATATAN WALI KELAS - RAPOR SEMESTER
# ==========================================
class CatatanWaliKelas(db.Model):
    __tablename__ = 'catatan_wali_kelas'

    id = db.Column(
        db.Integer,
        primary_key=True,
        autoincrement=True
    )

    siswa_id = db.Column(
        db.Integer,
        db.ForeignKey('siswa.id'),
        nullable=False,
        index=True
    )

    kelas_id = db.Column(
        db.Integer,
        db.ForeignKey('kelas.id'),
        nullable=False,
        index=True
    )

    guru_id = db.Column(
        db.String(6),
        db.ForeignKey('guru.id'),
        nullable=False,
        index=True
    )

    # Contoh: 2026/2027-1
    tahun_pelajaran = db.Column(
        db.String(20),
        nullable=False,
        index=True
    )

    catatan = db.Column(
        db.Text,
        nullable=False
    )

    dibuat_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )

    diperbarui_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    siswa = db.relationship(
        'Siswa',
        backref=db.backref(
            'catatan_wali_rapor',
            lazy=True
        )
    )

    kelas = db.relationship(
        'Kelas',
        backref=db.backref(
            'catatan_wali_rapor',
            lazy=True
        )
    )

    guru = db.relationship(
        'Guru',
        backref=db.backref(
            'catatan_wali_rapor_dibuat',
            lazy=True
        )
    )

    __table_args__ = (
        db.UniqueConstraint(
            'siswa_id',
            'kelas_id',
            'tahun_pelajaran',
            name='uq_catatan_wali_siswa_kelas_semester'
        ),
    )

    def __repr__(self):
        return (
            f"<CatatanWaliKelas "
            f"Siswa:{self.siswa_id} "
            f"Kelas:{self.kelas_id} "
            f"Semester:{self.tahun_pelajaran}>"
        )
    
class NilaiSiswa(db.Model):
    __tablename__ = 'nilai_siswa'

    id = db.Column(
        db.Integer,
        primary_key=True,
        autoincrement=True
    )

    penilaian_id = db.Column(
        db.Integer,
        db.ForeignKey('penilaian.id'),
        nullable=False,
        index=True
    )

    siswa_id = db.Column(
        db.Integer,
        db.ForeignKey('siswa.id'),
        nullable=False,
        index=True
    )

    nilai = db.Column(
        db.Numeric(7, 2),
        nullable=True
    )

    keterangan = db.Column(
        db.Text,
        nullable=True
    )

    dibuat_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )

    diperbarui_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    penilaian = db.relationship(
        'Penilaian',
        back_populates='daftar_nilai'
    )

    siswa = db.relationship(
        'Siswa',
        backref=db.backref(
            'daftar_nilai_akademik',
            lazy=True
        )
    )

    __table_args__ = (
        db.UniqueConstraint(
            'penilaian_id',
            'siswa_id',
            name='uq_nilai_penilaian_siswa'
        ),
    )

    def __repr__(self):
        return f"<NilaiSiswa {self.siswa_id} - Penilaian {self.penilaian_id}>"


# ==========================================================
# PERENCANAAN PEMBELAJARAN - TP DAN KKTP
# KURIKULUM MERDEKA
# ==========================================================

class TujuanPembelajaran(db.Model):
    __tablename__ = 'tujuan_pembelajaran'

    id = db.Column(db.Integer, primary_key=True)

    pengaturan_mapel_kelas_id = db.Column(
        db.Integer,
        db.ForeignKey('pengaturan_mapel_kelas.id'),
        nullable=False,
        index=True
    )

    kode = db.Column(db.String(30), nullable=True)
    urutan = db.Column(db.Integer, nullable=False, default=1)

    tujuan = db.Column(db.Text, nullable=False)
    deskripsi = db.Column(db.Text, nullable=True)

    status = db.Column(
        db.String(20),
        nullable=False,
        default='aktif'
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    __table_args__ = (
        db.UniqueConstraint(
            'pengaturan_mapel_kelas_id',
            'kode',
            name='uq_tp_pengaturan_kode'
        ),
        db.CheckConstraint(
            "status IN ('aktif', 'nonaktif')",
            name='ck_tp_status'
        ),
    )

    pengaturan_mapel_kelas = db.relationship(
        'PengaturanMapelKelas',
        backref=db.backref(
            'daftar_tp',
            cascade='all, delete-orphan'
        )
    )

    daftar_kriteria = db.relationship(
        'KriteriaKetercapaianTP',
        back_populates='tujuan_pembelajaran',
        cascade='all, delete-orphan',
        order_by='KriteriaKetercapaianTP.urutan'
    )

    daftar_penilaian_tp = db.relationship(
        'PenilaianTP',
        back_populates='tujuan_pembelajaran',
        cascade='all, delete-orphan'
    )

    daftar_capaian = db.relationship(
        'CapaianTP',
        back_populates='tujuan_pembelajaran',
        cascade='all, delete-orphan'
    )

class KriteriaKetercapaianTP(db.Model):
    __tablename__ = 'kriteria_ketercapaian_tp'

    id = db.Column(db.Integer, primary_key=True)

    tujuan_pembelajaran_id = db.Column(
        db.Integer,
        db.ForeignKey('tujuan_pembelajaran.id'),
        nullable=False,
        index=True
    )

    urutan = db.Column(db.Integer, nullable=False, default=1)

    indikator = db.Column(db.String(200), nullable=False)

    deskripsi_ketercapaian = db.Column(
        db.Text,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    tujuan_pembelajaran = db.relationship(
        'TujuanPembelajaran',
        back_populates='daftar_kriteria'
    )


class CapaianKriteriaTP(db.Model):
    __tablename__ = 'capaian_kriteria_tp'

    id = db.Column(
        db.Integer,
        primary_key=True,
        autoincrement=True
    )

    kriteria_id = db.Column(
        db.Integer,
        db.ForeignKey('kriteria_ketercapaian_tp.id'),
        nullable=False,
        index=True
    )

    siswa_id = db.Column(
        db.Integer,
        db.ForeignKey('siswa.id'),
        nullable=False,
        index=True
    )

    status_capaian = db.Column(
        db.String(30),
        nullable=False,
        default='belum_dinilai'
    )

    catatan = db.Column(
        db.Text,
        nullable=True
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    __table_args__ = (
        db.UniqueConstraint(
            'kriteria_id',
            'siswa_id',
            name='uq_capaian_kriteria_siswa'
        ),

        db.CheckConstraint(
            "status_capaian IN "
            "('belum_dinilai', 'tercapai', "
            "'perlu_penguatan', 'belum_tercapai')",
            name='ck_capaian_kriteria_status'
        ),
    )

    kriteria = db.relationship(
        'KriteriaKetercapaianTP',
        backref=db.backref(
            'daftar_capaian_siswa',
            cascade='all, delete-orphan'
        )
    )

    siswa = db.relationship(
        'Siswa',
        backref=db.backref(
            'daftar_capaian_kriteria_tp'
        )
    )


class PenilaianTP(db.Model):
    __tablename__ = 'penilaian_tp'

    id = db.Column(db.Integer, primary_key=True)

    penilaian_id = db.Column(
        db.Integer,
        db.ForeignKey('penilaian.id'),
        nullable=False,
        index=True
    )

    tujuan_pembelajaran_id = db.Column(
        db.Integer,
        db.ForeignKey('tujuan_pembelajaran.id'),
        nullable=False,
        index=True
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    __table_args__ = (
        db.UniqueConstraint(
            'penilaian_id',
            'tujuan_pembelajaran_id',
            name='uq_penilaian_tp'
        ),
    )

    penilaian = db.relationship(
        'Penilaian',
        backref=db.backref(
            'daftar_tp',
            cascade='all, delete-orphan'
        )
    )

    tujuan_pembelajaran = db.relationship(
        'TujuanPembelajaran',
        back_populates='daftar_penilaian_tp'
    )

    daftar_nilai_tp = db.relationship(
        'NilaiTP',
        back_populates='penilaian_tp',
        cascade='all, delete-orphan'
    )


class NilaiTP(db.Model):
    __tablename__ = 'nilai_tp'

    id = db.Column(db.Integer, primary_key=True)

    penilaian_tp_id = db.Column(
        db.Integer,
        db.ForeignKey('penilaian_tp.id'),
        nullable=False,
        index=True
    )

    siswa_id = db.Column(
        db.Integer,
        db.ForeignKey('siswa.id'),
        nullable=False,
        index=True
    )

    nilai = db.Column(db.Numeric(7, 2), nullable=True)

    catatan = db.Column(db.Text, nullable=True)

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    __table_args__ = (
        db.UniqueConstraint(
            'penilaian_tp_id',
            'siswa_id',
            name='uq_nilai_tp_siswa'
        ),
        db.CheckConstraint(
            'nilai IS NULL OR (nilai >= 0 AND nilai <= 100)',
            name='ck_nilai_tp_range'
        ),
    )

    penilaian_tp = db.relationship(
        'PenilaianTP',
        back_populates='daftar_nilai_tp'
    )

    siswa = db.relationship(
        'Siswa',
        backref=db.backref('daftar_nilai_tp')
    )

class CapaianTP(db.Model):
    __tablename__ = 'capaian_tp'

    id = db.Column(db.Integer, primary_key=True)

    tujuan_pembelajaran_id = db.Column(
        db.Integer,
        db.ForeignKey('tujuan_pembelajaran.id'),
        nullable=False,
        index=True
    )

    siswa_id = db.Column(
        db.Integer,
        db.ForeignKey('siswa.id'),
        nullable=False,
        index=True
    )

    nilai_rata_rata = db.Column(
        db.Numeric(7, 2),
        nullable=True
    )

    jumlah_penilaian = db.Column(
        db.Integer,
        nullable=False,
        default=0
    )

    # Kategori utama yang diambil dari RentangKetercapaianTP
    kategori_capaian = db.Column(
        db.String(100),
        nullable=True
    )

    # Dipertahankan sementara untuk kompatibilitas kode lama.
    # Nilainya akan disamakan dengan kategori_capaian.
    status_capaian = db.Column(
        db.String(100),
        nullable=False,
        default='belum_dinilai'
    )

    deskripsi = db.Column(db.Text, nullable=True)

    status_verifikasi = db.Column(
        db.String(20),
        nullable=False,
        default='draft'
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    __table_args__ = (
        db.UniqueConstraint(
            'tujuan_pembelajaran_id',
            'siswa_id',
            name='uq_capaian_tp_siswa'
        ),
        db.CheckConstraint(
            "status_verifikasi IN ('draft', 'disetujui')",
            name='ck_capaian_tp_verifikasi'
        ),
    )

    tujuan_pembelajaran = db.relationship(
        'TujuanPembelajaran',
        back_populates='daftar_capaian'
    )

    siswa = db.relationship(
        'Siswa',
        backref=db.backref('daftar_capaian_tp')
    )


class RentangKetercapaianTP(db.Model):
    __tablename__ = 'rentang_ketercapaian_tp'

    id = db.Column(
        db.Integer,
        primary_key=True,
        autoincrement=True
    )

    pengaturan_mapel_kelas_id = db.Column(
        db.Integer,
        db.ForeignKey('pengaturan_mapel_kelas.id'),
        nullable=False,
        index=True
    )

    nama_kategori = db.Column(
        db.String(100),
        nullable=False
    )

    nilai_min = db.Column(
        db.Numeric(5, 2),
        nullable=False
    )

    nilai_max = db.Column(
        db.Numeric(5, 2),
        nullable=False
    )

    urutan = db.Column(
        db.Integer,
        nullable=False,
        default=1
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    __table_args__ = (
        db.UniqueConstraint(
            'pengaturan_mapel_kelas_id',
            'urutan',
            name='uq_rentang_tp_urutan'
        ),

        db.CheckConstraint(
            'nilai_min >= 0 AND nilai_max <= 100',
            name='ck_rentang_tp_nilai'
        ),

        db.CheckConstraint(
            'nilai_min <= nilai_max',
            name='ck_rentang_tp_min_max'
        ),
    )

# ==========================================
# DESKRIPSI RAPOR PER MATA PELAJARAN
# ==========================================

class DeskripsiRaporMapel(db.Model):
    __tablename__ = 'deskripsi_rapor_mapel'

    id = db.Column(
        db.Integer,
        primary_key=True,
        autoincrement=True
    )

    pengaturan_mapel_kelas_id = db.Column(
        db.Integer,
        db.ForeignKey('pengaturan_mapel_kelas.id'),
        nullable=False,
        index=True
    )

    siswa_id = db.Column(
        db.Integer,
        db.ForeignKey('siswa.id'),
        nullable=False,
        index=True
    )

    deskripsi = db.Column(
        db.Text,
        nullable=False
    )

    # Hash untuk mendeteksi perubahan data nilai sumber
    sumber_data_hash = db.Column(
        db.String(64),
        nullable=True
    )

    # ai = dibuat AI
    # diedit_guru = hasil AI yang sudah diedit guru
    # manual = dibuat sepenuhnya oleh guru
    status_deskripsi = db.Column(
        db.String(20),
        nullable=False,
        default='ai',
        server_default='ai'
    )

    dibuat_oleh = db.Column(
        db.Integer,
        db.ForeignKey('users.id'),
        nullable=True
    )

    diperbarui_oleh = db.Column(
        db.Integer,
        db.ForeignKey('users.id'),
        nullable=True
    )

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )

    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    # Relasi
    penugasan = db.relationship(
        'PengaturanMapelKelas',
        backref=db.backref(
            'daftar_deskripsi_rapor',
            lazy=True
        )
    )

    siswa = db.relationship(
        'Siswa',
        backref=db.backref(
            'daftar_deskripsi_rapor_mapel',
            lazy=True
        )
    )

    pembuat = db.relationship(
        'User',
        foreign_keys=[dibuat_oleh]
    )

    pengubah = db.relationship(
        'User',
        foreign_keys=[diperbarui_oleh]
    )

    __table_args__ = (
        db.UniqueConstraint(
            'pengaturan_mapel_kelas_id',
            'siswa_id',
            name='uq_deskripsi_rapor_mapel_siswa'
        ),

        db.CheckConstraint(
            "status_deskripsi IN ('ai', 'diedit_guru', 'manual')",
            name='ck_deskripsi_rapor_status'
        ),
    )

    def __repr__(self):
        return (
            f"<DeskripsiRaporMapel "
            f"Siswa:{self.siswa_id} "
            f"Penugasan:{self.pengaturan_mapel_kelas_id}>"
        )


class PengajuanPembayaran(db.Model):
    __tablename__ = 'pengajuan_pembayaran'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    kode_transaksi = db.Column(db.String(50), unique=True, nullable=False)

    siswa_id = db.Column(
        db.Integer,
        db.ForeignKey('siswa.id'),
        nullable=False,
        index=True
    )

    metode = db.Column(db.String(30), nullable=False)
    total_diajukan = db.Column(db.BigInteger, nullable=False)

    # menunggu_verifikasi, disetujui, ditolak, dibatalkan
    status = db.Column(
        db.String(30),
        nullable=False,
        default='menunggu_verifikasi',
        index=True
    )

    bukti_pembayaran = db.Column(db.String(255), nullable=True)
    catatan_orangtua = db.Column(db.Text, nullable=True)
    catatan_admin = db.Column(db.Text, nullable=True)

    diajukan_pada = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )

    diverifikasi_oleh = db.Column(
        db.Integer,
        db.ForeignKey('users.id'),
        nullable=True
    )

    diverifikasi_pada = db.Column(db.DateTime, nullable=True)

    siswa = db.relationship('Siswa')
    pemeriksa = db.relationship('User')

    detail_tagihan = db.relationship(
        'DetailPengajuanPembayaran',
        back_populates='pengajuan',
        cascade='all, delete-orphan'
    )


class DetailPengajuanPembayaran(db.Model):
    __tablename__ = 'detail_pengajuan_pembayaran'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    pengajuan_id = db.Column(
        db.Integer,
        db.ForeignKey('pengajuan_pembayaran.id'),
        nullable=False,
        index=True
    )

    tagihan_id = db.Column(
        db.Integer,
        db.ForeignKey('tagihan_siswa.id'),
        nullable=False,
        index=True
    )

    nominal_dibayar = db.Column(db.BigInteger, nullable=False)

    pengajuan = db.relationship(
        'PengajuanPembayaran',
        back_populates='detail_tagihan'
    )

    tagihan = db.relationship('TagihanSiswa')

class ProfilSekolah(db.Model):
    __tablename__ = 'profil_sekolah'

    id = db.Column(db.Integer, primary_key=True)

    # ==========================================
    # IDENTITAS SEKOLAH
    # ==========================================
    nama_sekolah = db.Column(db.String(200), nullable=False)
    nama_singkat = db.Column(db.String(100))
    npsn = db.Column(db.String(30))
    nss = db.Column(db.String(50))
    nis = db.Column(db.String(50))

    jenjang = db.Column(db.String(50), default='SMP')
    status_sekolah = db.Column(db.String(50), default='Swasta')
    akreditasi = db.Column(db.String(20))

    # ==========================================
    # ALAMAT SEKOLAH
    # ==========================================
    alamat = db.Column(db.Text)
    desa_kelurahan = db.Column(db.String(100))
    kecamatan = db.Column(db.String(100))
    kabupaten = db.Column(db.String(100))
    provinsi = db.Column(db.String(100))
    kode_pos = db.Column(db.String(10))

    # ==========================================
    # KONTAK SEKOLAH
    # ==========================================
    telepon = db.Column(db.String(30))
    email = db.Column(db.String(150))
    website = db.Column(db.String(200))

    # ==========================================
    # IDENTITAS YAYASAN
    # ==========================================
    nama_yayasan = db.Column(db.String(200))
    alamat_yayasan = db.Column(db.Text)

    # ==========================================
    # KEPALA SEKOLAH
    # Mengacu ke tabel Guru, bukan teks manual
    # ==========================================
    kepala_sekolah_id = db.Column(
        db.String(6),
        db.ForeignKey('guru.id'),
        nullable=True
    )

    kepala_sekolah = db.relationship(
        'Guru',
        foreign_keys=[kepala_sekolah_id]
    )

    # ==========================================
    # IDENTITAS VISUAL
    # ==========================================
    logo_sekolah = db.Column(db.String(255))
    logo_yayasan = db.Column(db.String(255))

    # ==========================================
    # PENGATURAN DOKUMEN DAN RAPOR
    # ==========================================
    kota_tanda_tangan = db.Column(db.String(100))
    tanggal_rapor = db.Column(db.Date, nullable=True)

    # ==========================================
    # VERIFIKASI PROFIL
    # ==========================================
    status_verifikasi = db.Column(
        db.String(30),
        nullable=False,
        default='Belum Diverifikasi'
    )

    diverifikasi_oleh = db.Column(
        db.Integer,
        db.ForeignKey('users.id'),
        nullable=True
    )

    tanggal_verifikasi = db.Column(db.DateTime, nullable=True)
    catatan_verifikasi = db.Column(db.Text)

    # ==========================================
    # INFORMASI PEMBUAT DAN PERUBAHAN
    # ==========================================
    dibuat_oleh = db.Column(
        db.Integer,
        db.ForeignKey('users.id'),
        nullable=True
    )

    diperbarui_oleh = db.Column(
        db.Integer,
        db.ForeignKey('users.id'),
        nullable=True
    )

    dibuat_pada = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    diperbarui_pada = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )


class RiwayatProfilSekolah(db.Model):
    __tablename__ = 'riwayat_profil_sekolah'

    id = db.Column(db.Integer, primary_key=True)

    profil_id = db.Column(
        db.Integer,
        db.ForeignKey('profil_sekolah.id'),
        nullable=False
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey('users.id'),
        nullable=True
    )

    aksi = db.Column(db.String(50), nullable=False)

    data_sebelum = db.Column(db.JSON)
    data_sesudah = db.Column(db.JSON)

    catatan = db.Column(db.Text)

    dibuat_pada = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    profil = db.relationship(
        'ProfilSekolah',
        backref=db.backref(
            'riwayat_perubahan',
            lazy=True,
            cascade='all, delete-orphan'
        )
    )

    user = db.relationship('User', foreign_keys=[user_id])
