
from flask import (
    Blueprint,
    render_template,
    session,
    redirect,
    url_for,
    flash,
    request
)

from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from sqlalchemy.orm import joinedload

from models import (
    db,
    User,
    Guru,
    TahunPelajaran,
    PengaturanMapelKelas,
    MataPelajaran,
    JadwalPelajaran,
    RiwayatKelas,
    Siswa,
    Penilaian,
    NilaiSiswa,
    JurnalMengajar,
    AbsensiJurnalMengajar,
    PenilaianTP,
    NilaiTP,
    RentangKetercapaianTP,
    TujuanPembelajaran,
    CapaianTP,
)

import os, json, hashlib
from openai import OpenAI

input_nilai_guru_bp = Blueprint(
    'input_nilai_guru',
    __name__,
    url_prefix='/nilai'
)

# =========================================================
# KONTEKS GURU DAN TAHUN PELAJARAN
# =========================================================

def get_guru_penilaian_context():

    if not session.get('logged_in'):
        return None, None, None, redirect(
            url_for('login.halaman_login')
        )

    if session.get('sistem_mode') != 'sekolah':
        flash(
            'Akses hanya tersedia pada sistem sekolah.',
            'warning'
        )
        return None, None, None, redirect(
            url_for('login.halaman_login')
        )

    user_id = session.get('user_id')

    user = db.session.get(User, user_id) if user_id else None

    if not user:
        session.clear()
        flash(
            'Sesi pengguna tidak ditemukan. Silakan login kembali.',
            'warning'
        )
        return None, None, None, redirect(
            url_for('login.halaman_login')
        )

    if not user.guru_id:
        flash(
            'Akun ini belum terhubung dengan data Guru.',
            'warning'
        )
        return user, None, None, redirect(
            url_for('dashboard.index')
        )

    guru = db.session.get(Guru, user.guru_id)

    if not guru:
        flash('Data guru tidak ditemukan.', 'warning')
        return user, None, None, redirect(
            url_for('dashboard.index')
        )

    tahun_aktif = TahunPelajaran.query.filter_by(
        aktif=True
    ).first()

    if not tahun_aktif:
        flash(
            'Belum ada tahun pelajaran yang diaktifkan.',
            'warning'
        )
        return user, guru, None, None

    return user, guru, tahun_aktif, None


# =========================================================
# VALIDASI PENUGASAN DAN JADWAL
# =========================================================

def query_penugasan_valid(guru, tahun_aktif):

    """
    Penugasan hanya valid jika:
    1. Guru sesuai.
    2. Kelas sesuai.
    3. Mata pelajaran sesuai.
    4. Tahun pelajaran sesuai.
    5. Memiliki jadwal pelajaran yang cocok.
    """

    return (
        PengaturanMapelKelas.query
        .join(
            MataPelajaran,
            PengaturanMapelKelas.mata_pelajaran_id
            == MataPelajaran.id
        )
        .join(
            JadwalPelajaran,
            (JadwalPelajaran.guru_id == PengaturanMapelKelas.guru_id)
            & (JadwalPelajaran.kelas_id == PengaturanMapelKelas.kelas_id)
            & (
                JadwalPelajaran.mata_pelajaran_id
                == PengaturanMapelKelas.mata_pelajaran_id
            )
            & (
                JadwalPelajaran.tahun_pelajaran
                == PengaturanMapelKelas.tahun_pelajaran
            )
        )
        .options(
            joinedload(PengaturanMapelKelas.kelas),
            joinedload(PengaturanMapelKelas.mata_pelajaran)
        )
        .filter(
            PengaturanMapelKelas.guru_id == guru.id,
            PengaturanMapelKelas.tahun_pelajaran == tahun_aktif.kode
        )
        .distinct()
    )


def get_penugasan_valid(penugasan_id, guru, tahun_aktif):

    return (
        query_penugasan_valid(guru, tahun_aktif)
        .filter(
            PengaturanMapelKelas.id == penugasan_id
        )
        .first()
    )


# =========================================================
# KONFIGURASI KOMPONEN NILAI
# =========================================================

BOBOT_KOMPONEN = {
    'kehadiran': Decimal('0.05'),
    'keaktifan': Decimal('0.10'),
    'tugas': Decimal('0.25'),
    'uts': Decimal('0.30'),
    'uas': Decimal('0.30')
}

NILAI_MAKSIMAL_TUGAS = Decimal('100')

NILAI_KEHADIRAN = {
    'hadir': Decimal('100'),
    'sakit': Decimal('90'),
    'izin': Decimal('85'),
    'alpha': Decimal('0'),
    'alfa': Decimal('0')
}


def decimal_value(value):

    if value is None:
        return None

    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None


# =========================================================
# FORMAT NILAI UNTUK TAMPILAN
# =========================================================

def format_nilai(value):

    nilai = decimal_value(value)

    if nilai is None:
        return None

    return float(
        nilai.quantize(
            Decimal('0.01'),
            rounding=ROUND_HALF_UP
        )
    )


# =========================================================
# KOMPONEN UTS DAN UAS OTOMATIS
# =========================================================

def get_or_create_ujian(penugasan, guru, tahun_aktif, jenis):

    konfigurasi = {
        'uts': 'Ujian Tengah Semester',
        'uas': 'Ujian Akhir Semester'
    }

    penilaian = Penilaian.query.filter_by(
        pengaturan_mapel_kelas_id=penugasan.id,
        guru_id=guru.id,
        tahun_pelajaran=tahun_aktif.kode,
        jenis=jenis,
        jurnal_id=None
    ).first()

    if penilaian:
        return penilaian

    penilaian = Penilaian(
        jurnal_id=None,
        pengaturan_mapel_kelas_id=penugasan.id,
        guru_id=guru.id,
        tahun_pelajaran=tahun_aktif.kode,
        jenis=jenis,
        judul=konfigurasi[jenis],
        deskripsi=None,
        tanggal=date.today(),
        nilai_maksimal=100,
        bobot=0,
        status='aktif'
    )

    db.session.add(penilaian)
    db.session.flush()

    return penilaian


# =========================================================
# HITUNG KEHADIRAN
# =========================================================

def hitung_kehadiran(daftar_jurnal, absensi_siswa):

    if not daftar_jurnal:
        return None

    total = Decimal('0')

    for jurnal in daftar_jurnal:

        absensi = absensi_siswa.get(jurnal.id)

        if not absensi:
            return None

        status = (absensi.status or '').strip().lower()

        nilai = NILAI_KEHADIRAN.get(status)

        if nilai is None:
            return None

        total += nilai

    return total / Decimal(len(daftar_jurnal))


# =========================================================
# HITUNG KEAKTIFAN
# =========================================================

def hitung_keaktifan(daftar_jurnal, absensi_siswa):

    if not daftar_jurnal:
        return None

    daftar_nilai = []

    for jurnal in daftar_jurnal:

        absensi = absensi_siswa.get(jurnal.id)

        if not absensi:
            return None

        status = (absensi.status or '').strip().lower()

        # Keaktifan hanya dihitung untuk siswa yang hadir.
        if status != 'hadir':
            continue

        nilai = decimal_value(absensi.nilai_partisipasi)

        # Siswa hadir tetapi nilai partisipasinya belum diisi.
        if nilai is None:
            return None

        daftar_nilai.append(nilai)

    if not daftar_nilai:
        return None

    return (
        sum(daftar_nilai, Decimal('0'))
        / Decimal(len(daftar_nilai))
    )


# =========================================================
# HITUNG RATA-RATA KEGIATAN BERDASARKAN NILAI TP
# =========================================================

def hitung_rata_rata_pemetaan_tp(
    daftar_pemetaan,
    siswa_id,
    nilai_tp_map
):
    """
    Menghitung nilai satu kegiatan berdasarkan seluruh TP
    yang dipetakan pada kegiatan tersebut.

    Jika belum ada pemetaan atau ada nilai TP yang kosong,
    hasilnya None.
    """

    if not daftar_pemetaan:
        return None

    daftar_nilai = []

    for pemetaan in daftar_pemetaan:

        nilai_tp = nilai_tp_map.get(
            (pemetaan.id, siswa_id)
        )

        if nilai_tp is None:
            return None

        nilai = decimal_value(nilai_tp)

        if nilai is None:
            return None

        daftar_nilai.append(nilai)

    if not daftar_nilai:
        return None

    return (
        sum(daftar_nilai, Decimal('0'))
        / Decimal(len(daftar_nilai))
    ).quantize(
        Decimal('0.01'),
        rounding=ROUND_HALF_UP
    )


# =========================================================
# HITUNG KOMPONEN TUGAS, KUIS, DAN PRAKTIK
# =========================================================

def hitung_tugas(
    daftar_tugas,
    pemetaan_tugas_map,
    siswa_id,
    nilai_tp_map
):
    """
    Setiap kegiatan dihitung dari rata-rata TP yang dipetakan.
    Komponen Tugas merupakan rata-rata seluruh kegiatan.

    Semua kegiatan harus lengkap agar komponen Tugas dihitung.
    """

    if not daftar_tugas:
        return None

    daftar_nilai_kegiatan = []

    for tugas in daftar_tugas:

        daftar_pemetaan = pemetaan_tugas_map.get(
            tugas.id,
            []
        )

        nilai_kegiatan = hitung_rata_rata_pemetaan_tp(
            daftar_pemetaan,
            siswa_id,
            nilai_tp_map
        )

        if nilai_kegiatan is None:
            return None

        daftar_nilai_kegiatan.append(nilai_kegiatan)

    if not daftar_nilai_kegiatan:
        return None

    return (
        sum(
            daftar_nilai_kegiatan,
            Decimal('0')
        ) / Decimal(len(daftar_nilai_kegiatan))
    ).quantize(
        Decimal('0.01'),
        rounding=ROUND_HALF_UP
    )

# =========================================================
# HITUNG NILAI AKHIR
# =========================================================

def hitung_nilai_akhir(komponen):
    """
    Menghitung nilai akhir berdasarkan bobot komponen.

    Nilai akhir hanya dihitung jika seluruh komponen lengkap.
    Hasil dibulatkan menjadi 2 angka desimal.
    """

    for jenis in BOBOT_KOMPONEN:

        nilai = decimal_value(
            komponen.get(jenis)
        )

        if nilai is None:
            return None

        if nilai < 0 or nilai > 100:
            return None

    hasil = Decimal('0')

    for jenis, bobot in BOBOT_KOMPONEN.items():

        nilai = decimal_value(
            komponen[jenis]
        )

        hasil += nilai * bobot

    return hasil.quantize(
        Decimal('0.01'),
        rounding=ROUND_HALF_UP
    )

# =========================================================
# CARI KATEGORI NILAI BERDASARKAN RENTANG PENUGASAN
# =========================================================

def cari_kategori_nilai(nilai, daftar_rentang):

    nilai = decimal_value(nilai)

    if nilai is None:
        return None

    for rentang in daftar_rentang:

        nilai_min = decimal_value(rentang.nilai_min)
        nilai_max = decimal_value(rentang.nilai_max)

        if (
            nilai_min is not None
            and nilai_max is not None
            and nilai_min <= nilai <= nilai_max
        ):
            return rentang.nama_kategori

    return None


# =========================================================
# PENGUMPUL DATA DESKRIPSI RAPOR PER SISWA PER MAPEL
# =========================================================

def kumpulkan_data_rapor_mapel(penugasan_id, siswa_id):
    """
    Mengumpulkan seluruh data akademik satu siswa
    untuk satu penugasan mata pelajaran.

    Fungsi ini hanya membaca data dan menghitung komponen.
    Tidak membuat, mengubah, atau menyimpan data database.
    """

    # -----------------------------------------------------
    # 1. AMBIL PENUGASAN DAN SISWA
    # -----------------------------------------------------

    penugasan = db.session.get(
        PengaturanMapelKelas,
        penugasan_id
    )

    if not penugasan:
        raise ValueError('Penugasan mata pelajaran tidak ditemukan.')

    siswa = db.session.get(Siswa, siswa_id)

    if not siswa:
        raise ValueError('Data siswa tidak ditemukan.')

    tahun_pelajaran = penugasan.tahun_pelajaran

    # Pastikan siswa memang terdaftar pada kelas dan
    # semester/tahun pelajaran penugasan tersebut.
    terdaftar = RiwayatKelas.query.filter_by(
        siswa_id=siswa.id,
        kelas_id=penugasan.kelas_id,
        tahun_pelajaran=tahun_pelajaran
    ).first()

    if not terdaftar:
        raise ValueError(
            'Siswa tidak terdaftar pada kelas dan tahun pelajaran ini.'
        )

    # -----------------------------------------------------
    # 2. AMBIL SELURUH TUJUAN PEMBELAJARAN
    # -----------------------------------------------------

    daftar_tp = (
        TujuanPembelajaran.query
        .filter_by(
            pengaturan_mapel_kelas_id=penugasan.id
        )
        .order_by(
            TujuanPembelajaran.urutan.asc(),
            TujuanPembelajaran.id.asc()
        )
        .all()
    )

    tp_ids = [tp.id for tp in daftar_tp]

    # -----------------------------------------------------
    # 3. AMBIL REKAP CAPAIAN TP
    # -----------------------------------------------------

    capaian_map = {}

    if tp_ids:
        daftar_capaian = (
            CapaianTP.query
            .filter(
                CapaianTP.tujuan_pembelajaran_id.in_(tp_ids),
                CapaianTP.siswa_id == siswa.id
            )
            .all()
        )

        capaian_map = {
            item.tujuan_pembelajaran_id: item
            for item in daftar_capaian
        }

    # -----------------------------------------------------
    # 4. AMBIL BUKTI PENILAIAN UNTUK SETIAP TP
    # -----------------------------------------------------

    bukti_map = {
        tp_id: []
        for tp_id in tp_ids
    }

    if tp_ids:

        hasil_bukti = (
            db.session.query(
                NilaiTP,
                PenilaianTP,
                Penilaian
            )
            .join(
                PenilaianTP,
                NilaiTP.penilaian_tp_id == PenilaianTP.id
            )
            .join(
                Penilaian,
                PenilaianTP.penilaian_id == Penilaian.id
            )
            .filter(
                PenilaianTP.tujuan_pembelajaran_id.in_(tp_ids),
                Penilaian.pengaturan_mapel_kelas_id == penugasan.id,
                Penilaian.tahun_pelajaran == tahun_pelajaran,
                Penilaian.status.in_(['aktif', 'ditutup']),
                Penilaian.jenis.notin_(['uts', 'uas']),
                NilaiTP.siswa_id == siswa.id,
                NilaiTP.nilai.isnot(None)
            )
            .order_by(
                Penilaian.tanggal.asc(),
                Penilaian.id.asc()
            )
            .all()
        )

        for nilai_tp, pemetaan, penilaian in hasil_bukti:

            bukti_map.setdefault(
                pemetaan.tujuan_pembelajaran_id,
                []
            ).append({
                'judul': penilaian.judul,
                'jenis': penilaian.jenis,
                'tanggal': (
                    penilaian.tanggal.isoformat()
                    if penilaian.tanggal else None
                ),
                'nilai': format_nilai(nilai_tp.nilai),
                'catatan': nilai_tp.catatan
            })

    # -----------------------------------------------------
    # 5. SUSUN DATA SETIAP TP
    # -----------------------------------------------------

    daftar_capaian_tp = []

    for tp in daftar_tp:

        capaian = capaian_map.get(tp.id)

        nilai_rata_rata = (
            decimal_value(capaian.nilai_rata_rata)
            if capaian else None
        )

        kategori = (
            capaian.kategori_capaian
            if capaian else None
        )

        daftar_capaian_tp.append({
            'tp_id': tp.id,
            'kode': tp.kode,
            'urutan': tp.urutan,
            'tujuan': tp.tujuan,
            'deskripsi': tp.deskripsi,
            'nilai_rata_rata': format_nilai(nilai_rata_rata),
            'kategori': kategori,
            'status': (
                capaian.status_capaian
                if capaian else 'belum_dinilai'
            ),
            'jumlah_penilaian': (
                capaian.jumlah_penilaian
                if capaian else 0
            ),
            'bukti_penilaian': bukti_map.get(tp.id, [])
        })

    
    # -----------------------------------------------------
    # 6. KELOMPOKKAN TP BERDASARKAN KATEGORI
    # -----------------------------------------------------

    tp_bernilai = [
        item for item in daftar_capaian_tp
        if item['nilai_rata_rata'] is not None
        and item['kategori'] is not None
    ]

    # Ambil urutan kategori sesuai konfigurasi penugasan.
    daftar_rentang_urut = (
        RentangKetercapaianTP.query
        .filter_by(
            pengaturan_mapel_kelas_id=penugasan.id
        )
        .order_by(
            RentangKetercapaianTP.urutan.asc()
        )
        .all()
    )

    # Semakin besar urutan, semakin tinggi kategorinya.
    urutan_kategori = {
        rentang.nama_kategori: index
        for index, rentang in enumerate(daftar_rentang_urut)
    }

    # Urutkan TP berdasarkan kategori tertinggi,
    # kemudian nilai tertinggi.
    tp_bernilai.sort(
        key=lambda item: (
            -urutan_kategori.get(item['kategori'], -1),
            -Decimal(str(item['nilai_rata_rata'])),
            item['urutan'],
            item['tp_id']
        )
    )

    # Maksimal 3 TP dengan kategori tertinggi.
    tp_tertinggi = tp_bernilai[:3]

    tp_perlu_penguatan = []

    if tp_bernilai:

        urutan_kategori_tertinggi = max(
            urutan_kategori.get(item['kategori'], -1)
            for item in tp_bernilai
        )

        # Hanya TP yang kategorinya lebih rendah
        # dari kategori tertinggi yang masuk kandidat.
        kandidat_penguatan = [
            item for item in tp_bernilai
            if urutan_kategori.get(
                item['kategori'], -1
            ) < urutan_kategori_tertinggi
        ]

        # Prioritaskan kategori terendah,
        # kemudian nilai terendah.
        kandidat_penguatan.sort(
            key=lambda item: (
                urutan_kategori.get(item['kategori'], -1),
                Decimal(str(item['nilai_rata_rata'])),
                item['urutan'],
                item['tp_id']
            )
        )

        # Maksimal 2 TP perlu penguatan.
        tp_perlu_penguatan = kandidat_penguatan[:2]


    # -----------------------------------------------------
    # 7. AMBIL JURNAL PERTEMUAN
    # -----------------------------------------------------

    daftar_jurnal = (
        JurnalMengajar.query
        .filter(
            JurnalMengajar.guru_id == penugasan.guru_id,
            JurnalMengajar.kelas_id == penugasan.kelas_id,
            JurnalMengajar.mata_pelajaran_id
            == penugasan.mata_pelajaran_id,
            JurnalMengajar.tahun_pelajaran == tahun_pelajaran
        )
        .order_by(
            JurnalMengajar.tanggal.asc(),
            JurnalMengajar.jam_mulai.asc(),
            JurnalMengajar.id.asc()
        )
        .all()
    )

    jurnal_ids = [
        jurnal.id for jurnal in daftar_jurnal
    ]

    # -----------------------------------------------------
    # 8. AMBIL ABSENSI DAN KEAKTIFAN SISWA
    # -----------------------------------------------------

    absensi_siswa = {}

    if jurnal_ids:

        daftar_absensi = (
            AbsensiJurnalMengajar.query
            .filter(
                AbsensiJurnalMengajar.jurnal_id.in_(jurnal_ids),
                AbsensiJurnalMengajar.siswa_id == siswa.id
            )
            .all()
        )

        absensi_siswa = {
            item.jurnal_id: item
            for item in daftar_absensi
        }

    nilai_kehadiran = hitung_kehadiran(
        daftar_jurnal,
        absensi_siswa
    )

    nilai_keaktifan = hitung_keaktifan(
        daftar_jurnal,
        absensi_siswa
    )

    # Rekap jumlah status kehadiran.
    rekap_kehadiran = {
        'hadir': 0,
        'sakit': 0,
        'izin': 0,
        'alpha': 0,
        'belum_diisi': 0
    }

    for jurnal in daftar_jurnal:

        absensi = absensi_siswa.get(jurnal.id)

        if not absensi:
            rekap_kehadiran['belum_diisi'] += 1
            continue

        status = (absensi.status or '').strip().lower()

        if status == 'alfa':
            status = 'alpha'

        if status in rekap_kehadiran:
            rekap_kehadiran[status] += 1

    # -----------------------------------------------------
    # 9. AMBIL TUGAS, KUIS, DAN PRAKTIK RESMI
    # -----------------------------------------------------

    daftar_tugas = []

    if jurnal_ids:

        daftar_tugas = (
            Penilaian.query
            .filter(
                Penilaian.jurnal_id.in_(jurnal_ids),
                Penilaian.pengaturan_mapel_kelas_id == penugasan.id,
                Penilaian.guru_id == penugasan.guru_id,
                Penilaian.tahun_pelajaran == tahun_pelajaran,
                Penilaian.jenis.in_([
                    'tugas',
                    'kuis',
                    'praktik'
                ]),
                Penilaian.status.in_(['aktif', 'ditutup'])
            )
            .order_by(
                Penilaian.tanggal.asc(),
                Penilaian.id.asc()
            )
            .all()
        )

    # -----------------------------------------------------
    # 10. AMBIL UTS DAN UAS YANG SUDAH ADA
    # -----------------------------------------------------

    penilaian_uts = (
        Penilaian.query
        .filter(
            Penilaian.pengaturan_mapel_kelas_id == penugasan.id,
            Penilaian.guru_id == penugasan.guru_id,
            Penilaian.tahun_pelajaran == tahun_pelajaran,
            Penilaian.jenis == 'uts',
            Penilaian.jurnal_id.is_(None),
            Penilaian.status.in_(['aktif', 'ditutup'])
        )
        .order_by(Penilaian.id.asc())
        .first()
    )

    penilaian_uas = (
        Penilaian.query
        .filter(
            Penilaian.pengaturan_mapel_kelas_id == penugasan.id,
            Penilaian.guru_id == penugasan.guru_id,
            Penilaian.tahun_pelajaran == tahun_pelajaran,
            Penilaian.jenis == 'uas',
            Penilaian.jurnal_id.is_(None),
            Penilaian.status.in_(['aktif', 'ditutup'])
        )
        .order_by(Penilaian.id.asc())
        .first()
    )

    
    # -----------------------------------------------------
    # 11. AMBIL PEMETAAN TUGAS SAJA
    # -----------------------------------------------------

    seluruh_penilaian = list(daftar_tugas)

    seluruh_penilaian_ids = [
        item.id for item in seluruh_penilaian
    ]

    daftar_pemetaan = []

    if seluruh_penilaian_ids:
        daftar_pemetaan = (
            PenilaianTP.query
            .filter(
                PenilaianTP.penilaian_id.in_(
                    seluruh_penilaian_ids
                )
            )
            .all()
        )

    pemetaan_tugas_map = {}

    for pemetaan in daftar_pemetaan:
        pemetaan_tugas_map.setdefault(
            pemetaan.penilaian_id, []
        ).append(pemetaan)

    # -----------------------------------------------------
    # 12. AMBIL NILAI TP TUGAS
    # -----------------------------------------------------

    pemetaan_ids = [
        item.id for item in daftar_pemetaan
    ]

    nilai_tp_map = {}

    if pemetaan_ids:
        daftar_nilai_tp = (
            NilaiTP.query
            .filter(
                NilaiTP.penilaian_tp_id.in_(pemetaan_ids),
                NilaiTP.siswa_id == siswa.id
            )
            .all()
        )

        for item in daftar_nilai_tp:
            nilai_tp_map[
                (item.penilaian_tp_id, siswa.id)
            ] = item.nilai

    # -----------------------------------------------------
    # 13. AMBIL NILAI UTS DAN UAS LANGSUNG
    # -----------------------------------------------------

    nilai_siswa_uts = None
    nilai_siswa_uas = None

    if penilaian_uts:
        nilai_siswa_uts = (
            NilaiSiswa.query
            .filter_by(
                penilaian_id=penilaian_uts.id,
                siswa_id=siswa.id
            )
            .first()
        )

    if penilaian_uas:
        nilai_siswa_uas = (
            NilaiSiswa.query
            .filter_by(
                penilaian_id=penilaian_uas.id,
                siswa_id=siswa.id
            )
            .first()
        )

    nilai_uts = (
        decimal_value(nilai_siswa_uts.nilai)
        if (
            nilai_siswa_uts
            and nilai_siswa_uts.nilai is not None
        )
        else None
    )

    nilai_uas = (
        decimal_value(nilai_siswa_uas.nilai)
        if (
            nilai_siswa_uas
            and nilai_siswa_uas.nilai is not None
        )
        else None
    )

    # -----------------------------------------------------
    # 14. HITUNG NILAI KOMPONEN TUGAS
    # -----------------------------------------------------

    nilai_tugas = hitung_tugas(
        daftar_tugas,
        pemetaan_tugas_map,
        siswa.id,
        nilai_tp_map
    )


    # -----------------------------------------------------
    # 14. HITUNG NILAI AKHIR DAN KATEGORI
    # -----------------------------------------------------

    komponen = {
        'kehadiran': nilai_kehadiran,
        'keaktifan': nilai_keaktifan,
        'tugas': nilai_tugas,
        'uts': nilai_uts,
        'uas': nilai_uas
    }

    nilai_akhir = hitung_nilai_akhir(komponen)

    daftar_rentang = (
        RentangKetercapaianTP.query
        .filter_by(
            pengaturan_mapel_kelas_id=penugasan.id
        )
        .order_by(
            RentangKetercapaianTP.urutan.asc()
        )
        .all()
    )

    kategori_akhir = cari_kategori_nilai(
        nilai_akhir,
        daftar_rentang
    )

    # Ambil urutan kategori berdasarkan konfigurasi rentang.
    # Urutan dimulai dari 1 sampai 5.
    urutan_kategori_akhir = next(
        (
            index
            for index, rentang in enumerate(
                daftar_rentang,
                start=1
            )
            if rentang.nama_kategori == kategori_akhir
        ),
        None
    )

    # -----------------------------------------------------
    # 15. SUSUN KONTEKS PEMBELAJARAN
    # -----------------------------------------------------

    daftar_konteks_jurnal = []

    for jurnal in daftar_jurnal:

        absensi = absensi_siswa.get(jurnal.id)

        daftar_konteks_jurnal.append({
            'tanggal': (
                jurnal.tanggal.isoformat()
                if jurnal.tanggal else None
            ),
            'materi': jurnal.materi,
            'kegiatan': jurnal.kegiatan,
            'status_kehadiran': (
                absensi.status if absensi else None
            ),
            'nilai_partisipasi': (
                format_nilai(absensi.nilai_partisipasi)
                if absensi else None
            ),
            'catatan_partisipasi': (
                absensi.catatan_partisipasi
                if absensi else None
            )
        })

    # -----------------------------------------------------
    # 16. HASIL AKHIR DATA RAPOR
    # -----------------------------------------------------

    return {
        'identitas': {
            'siswa_id': siswa.id,
            'nama_siswa': siswa.nama,
            'kelas_id': penugasan.kelas_id,
            'mata_pelajaran_id': penugasan.mata_pelajaran_id,
            'nama_mata_pelajaran': (
                penugasan.mata_pelajaran.nama_pelajaran
                if penugasan.mata_pelajaran else None
            ),
            'tahun_pelajaran': tahun_pelajaran
        },

        'capaian_tp': {
            'seluruh_tp': daftar_capaian_tp,
            'tp_tertinggi': tp_tertinggi,
            'tp_perlu_penguatan': tp_perlu_penguatan,
            'jumlah_tp': len(daftar_tp),
            'jumlah_tp_dinilai': len(tp_bernilai),
            'jumlah_tp_belum_dinilai': (
                len(daftar_tp) - len(tp_bernilai)
            )
        },

        'proses_pembelajaran': {
            'jumlah_pertemuan': len(daftar_jurnal),
            'kehadiran': {
                'nilai': format_nilai(nilai_kehadiran),
                'rekap': rekap_kehadiran
            },
            'keaktifan': {
                'nilai': format_nilai(nilai_keaktifan)
            },
            'daftar_pertemuan': daftar_konteks_jurnal
        },

        'komponen_nilai': {
            'kehadiran': format_nilai(nilai_kehadiran),
            'keaktifan': format_nilai(nilai_keaktifan),
            'tugas': format_nilai(nilai_tugas),
            'uts': format_nilai(nilai_uts),
            'uas': format_nilai(nilai_uas)
        },

        'hasil_akhir': {
            'nilai': format_nilai(nilai_akhir),
            'kategori': kategori_akhir,
            'urutan_kategori': urutan_kategori_akhir,
            'lengkap': nilai_akhir is not None
        }
    }

def buat_konteks_deskripsi_rapor(data_rapor):

    identitas = data_rapor.get('identitas', {})
    capaian = data_rapor.get('capaian_tp', {})
    hasil_akhir = data_rapor.get('hasil_akhir', {})

    # -------------------------------------------------
    # 1. IDENTITAS MATA PELAJARAN
    # -------------------------------------------------

    konteks = {
        'identitas': {
            'mata_pelajaran': identitas.get(
                'nama_mata_pelajaran'
            ),
            'tahun_pelajaran': identitas.get(
                'tahun_pelajaran'
            )
        },

        # -------------------------------------------------
        # 2. RINGKASAN CAPAIAN TP
        # -------------------------------------------------

        'ringkasan_capaian': {
            'jumlah_tp': capaian.get('jumlah_tp', 0),
            'jumlah_tp_dinilai': capaian.get(
                'jumlah_tp_dinilai', 0
            ),
            'jumlah_tp_belum_dinilai': capaian.get(
                'jumlah_tp_belum_dinilai', 0
            )
        },

        # -------------------------------------------------
        # 3. CAPAIAN TP TERTINGGI
        # -------------------------------------------------

        'capaian_tertinggi': [
            {
                'tujuan_pembelajaran': item.get('tujuan'),
                'nilai': item.get('nilai_rata_rata'),
                'kategori': item.get('kategori')
            }
            for item in capaian.get('tp_tertinggi', [])
        ],

        # -------------------------------------------------
        # 4. TP YANG PERLU PENGUATAN
        # -------------------------------------------------

        'perlu_penguatan': [
            {
                'tujuan_pembelajaran': item.get('tujuan'),
                'nilai': item.get('nilai_rata_rata'),
                'kategori': item.get('kategori')
            }
            for item in capaian.get('tp_perlu_penguatan', [])
        ],

        # -------------------------------------------------
        # 5. HASIL AKHIR MATA PELAJARAN
        # -------------------------------------------------

        'hasil_akhir': {
            'nilai': hasil_akhir.get('nilai'),
            'kategori': hasil_akhir.get('kategori'),
            'urutan_kategori': hasil_akhir.get(
                'urutan_kategori'
            ),
            'lengkap': hasil_akhir.get('lengkap')
        }
    }

    return konteks

def buat_prompt_deskripsi_rapor(data_rapor):

    konteks = buat_konteks_deskripsi_rapor(
        data_rapor
    )

    system_prompt = """
Anda adalah asisten profesional penyusun deskripsi
rapor mata pelajaran di lingkungan sekolah.

Tugas Anda adalah menyusun SATU paragraf deskripsi
hasil belajar peserta didik berdasarkan data yang
diberikan oleh sistem.

KETENTUAN WAJIB:

1. Gunakan bahasa Indonesia yang baku, alami,
   profesional, positif, dan mudah dipahami orang tua.

2. Jelaskan capaian pembelajaran berdasarkan tujuan
   pembelajaran yang benar-benar terdapat dalam data.

3. Prioritaskan maksimal tiga capaian tertinggi yang
   sudah dipilih oleh sistem.

4. Jika terdapat TP yang perlu penguatan, jelaskan
   secara konstruktif berdasarkan tujuan pembelajaran
   dan kategorinya.

5. Jika tidak ada TP yang perlu penguatan, jangan
   mengarang kelemahan atau menyatakan ada materi
   yang belum dikuasai.

6. Sertakan gambaran kehadiran dan keaktifan apabila
   datanya tersedia dan bermakna.

7. Gambarkan hasil pengerjaan tugas, UTS, dan UAS
   secara proporsional jika datanya tersedia.

8. Gunakan nilai akhir dan kategori sebagai gambaran
   umum pencapaian mata pelajaran.

9. Jangan menghitung ulang nilai, mengubah kategori,
   atau membuat kategori baru. Semua perhitungan
   telah dilakukan oleh sistem.

10. Jangan mengarang materi, kemampuan, perilaku,
    kebiasaan, atau pencapaian yang tidak didukung
    data.

11. Jangan menyebutkan kode TP, ID, maupun angka
    nilai secara berlebihan dalam narasi.

11a. Jangan menuliskan seluruh angka nilai tugas,
     UTS, dan UAS secara terpisah. Gunakan data
     tersebut untuk menggambarkan konsistensi dan
     kualitas hasil belajar secara naratif.

11b. Jangan menyimpulkan siswa rajin, disiplin,
     mandiri, atau memiliki sikap tertentu hanya
     berdasarkan nilai akademik dan kehadiran.

11c. Jangan menyebutkan nama siswa berulang kali
     dalam deskripsi. Gunakan sebutan peserta didik
     secara wajar.

12. Jika suatu komponen tidak memiliki data,
    jangan membuat pernyataan tentang komponen itu.

13. Jangan memaksakan semua aspek harus disebutkan
    apabila datanya tidak cukup.

14. Susun narasi secara mengalir, tidak seperti daftar
    hasil penilaian.

15. Hindari kalimat yang berulang dan pujian
    berlebihan.

FORMAT JAWABAN:

- Hanya satu paragraf.
- Tidak menggunakan judul.
- Tidak menggunakan bullet atau penomoran.
- Tidak menggunakan tanda kutip pembuka dan penutup.
- Panjang ideal sekitar 70 sampai 120 kata.
- Hanya berikan deskripsi rapor, tanpa penjelasan lain.
"""

    user_prompt = (
        "Susun deskripsi rapor berdasarkan data berikut. "
        "Gunakan seluruh ketentuan yang telah diberikan.\n\n"
        + json.dumps(
            konteks,
            ensure_ascii=False,
            indent=2
        )
    )

    return system_prompt, user_prompt

def normalisasi_kalimat_tp(teks):

    if not teks:
        return ''

    teks = ' '.join(str(teks).strip().split())
    teks = teks.rstrip(' .;')

    # Hilangkan subjek dan kata kemampuan
    awalan_dihapus = [
        'peserta didik mampu ',
        'peserta didik dapat ',
        'peserta didik bisa ',
        'siswa mampu ',
        'siswa dapat ',
        'siswa bisa ',
    ]

    for awalan in awalan_dihapus:
        if teks.lower().startswith(awalan):
            teks = teks[len(awalan):]
            break

    for awalan in ['mampu ', 'dapat ', 'bisa ']:
        if teks.lower().startswith(awalan):
            teks = teks[len(awalan):]
            break

    teks = teks.strip()

    if not teks:
        return ''

    # Kata kerja yang sudah memiliki bentuk operasional
    kata_kerja = [
        'memahami ', 'menjelaskan ', 'mengidentifikasi ',
        'menganalisis ', 'menghitung ', 'menjumlahkan ',
        'mengurangkan ', 'mengalikan ', 'membagi ',
        'menyelesaikan ', 'menentukan ', 'menerapkan ',
        'menyebutkan ', 'mendeskripsikan ', 'membandingkan ',
        'menggunakan ', 'menunjukkan ', 'mempraktikkan ',
        'melakukan ', 'menulis ', 'membaca ', 'menguraikan ',
        'mengklasifikasikan ', 'menyimpulkan ',
        'mengoperasikan ', 'merancang ', 'membuat ',
        'menyusun ', 'menafsirkan ', 'mengembangkan ',
        'memilih ', 'mengamati ', 'mengukur ',
        'menggambar ', 'menyajikan ', 'mempresentasikan ',
        'mengevaluasi ', 'menciptakan ', 'memecahkan ',
        'berkomunikasi ', 'bekerja sama ',
    ]

    sudah_kata_kerja = any(
        teks.lower().startswith(kata)
        for kata in kata_kerja
    )

    if not sudah_kata_kerja:
        teks = 'memahami ' + teks[0].lower() + teks[1:]

    return teks[0].lower() + teks[1:]

def pilih_variasi_deskripsi(daftar_variasi, data_rapor, bagian):

    identitas = data_rapor.get('identitas', {})

    seed = '|'.join([
        str(identitas.get('pengaturan_mapel_kelas_id', '')),
        str(identitas.get('siswa_id', '')),
        str(identitas.get('kelas_id', '')),
        str(identitas.get('mata_pelajaran_id', '')),
        str(identitas.get('tahun_pelajaran', '')),
        str(bagian)
    ])

    nilai_hash = hashlib.sha256(
        seed.encode('utf-8')
    ).hexdigest()

    indeks = int(nilai_hash, 16) % len(daftar_variasi)

    return daftar_variasi[indeks]

def generate_deskripsi_otomatis(data_rapor):

    hasil_akhir = data_rapor.get('hasil_akhir', {})
    kategori_akhir = hasil_akhir.get('kategori')
    urutan_kategori = hasil_akhir.get('urutan_kategori')
    capaian = data_rapor.get('capaian_tp', {})
    identitas = data_rapor.get('identitas', {})

    # --------------------------------------------------
    # 1. VALIDASI HASIL AKHIR
    # --------------------------------------------------

    if not hasil_akhir.get('lengkap'):
        raise ValueError(
            'Komponen nilai akhir belum lengkap.'
        )

    if not kategori_akhir:
        raise ValueError(
            'Kategori hasil akhir belum tersedia.'
        )

    if urutan_kategori not in (1, 2, 3, 4, 5):
        raise ValueError(
            'Urutan kategori hasil akhir tidak valid.'
        )

    nama_mapel = (
        identitas.get('nama_mata_pelajaran')
        or 'mata pelajaran ini'
    )

    # --------------------------------------------------
    # 2. AMBIL TP TERTINGGI
    # --------------------------------------------------

    daftar_tp_tertinggi = capaian.get(
        'tp_tertinggi', []
    )

    daftar_tp_penguatan = capaian.get(
        'tp_perlu_penguatan', []
    )

    tp_tertinggi = []

    for item in daftar_tp_tertinggi:

        tujuan = normalisasi_kalimat_tp(
            item.get('tujuan')
        )

        if tujuan:
            tp_tertinggi.append(tujuan)

    # --------------------------------------------------
    # 3. AMBIL TP YANG PERLU PENGUATAN
    # --------------------------------------------------

    tp_penguatan = []

    for item in daftar_tp_penguatan:

        tujuan = normalisasi_kalimat_tp(
            item.get('tujuan')
        )

        if tujuan:
            tp_penguatan.append(tujuan)

    if not tp_tertinggi and not tp_penguatan:
        raise ValueError(
            'Belum tersedia Tujuan Pembelajaran yang memiliki nilai '
            'untuk menyusun deskripsi rapor.'
        )

    # --------------------------------------------------
    # 4. GABUNGKAN TUJUAN PEMBELAJARAN
    # --------------------------------------------------

    def gabungkan_tp(daftar):

        if len(daftar) == 1:
            return daftar[0]

        if len(daftar) == 2:
            return f'{daftar[0]} dan {daftar[1]}'

        return (
            ', '.join(daftar[:-1])
            + ', dan '
            + daftar[-1]
        )

    kalimat = []

    # --------------------------------------------------
    # 5. VARIASI NARASI CAPAIAN TP
    # --------------------------------------------------
    
    
    variasi_capaian = [

        'Peserta didik menunjukkan kemampuan untuk {tp}.',

        'Peserta didik telah mengembangkan kemampuan untuk {tp}.',

        'Dalam pembelajaran, peserta didik menunjukkan kemampuan untuk {tp}.',

        'Peserta didik memiliki kemampuan dalam {tp}.',

        'Kemampuan peserta didik dalam {tp} menjadi salah satu hasil pembelajaran yang dicapai.',

        'Peserta didik memperlihatkan perkembangan kemampuan untuk {tp}.',

        'Pada aspek kemampuan untuk {tp}, peserta didik menunjukkan hasil pembelajaran.',

        'Peserta didik telah mengembangkan pemahaman dan keterampilan untuk {tp}.',

        'Hasil pembelajaran peserta didik mencakup kemampuan untuk {tp}.',

        'Peserta didik menunjukkan perkembangan dalam menguasai kemampuan untuk {tp}.',

        'Kemampuan untuk {tp} menjadi bagian dari perkembangan belajar peserta didik.',

        'Peserta didik telah menunjukkan pemahaman dalam {tp}.',

        'Pada tujuan pembelajaran terkait kemampuan untuk {tp}, peserta didik menunjukkan perkembangan.',

        'Peserta didik memperlihatkan kemampuan dalam {tp} sebagai bagian dari capaian pembelajarannya.',

        'Proses pembelajaran telah mengembangkan kemampuan peserta didik untuk {tp}.',

        'Peserta didik menunjukkan pemahaman dan keterampilan dalam {tp}.',

        'Salah satu kemampuan yang dikembangkan peserta didik adalah {tp}.',

        'Peserta didik telah mengembangkan penguasaan dalam kemampuan untuk {tp}.',

        'Perkembangan belajar peserta didik mencakup kemampuan untuk {tp}.',

        'Peserta didik menunjukkan hasil pembelajaran pada aspek kemampuan untuk {tp}.'
    ]



    if tp_tertinggi:

        daftar_tp = gabungkan_tp(tp_tertinggi)

        template = pilih_variasi_deskripsi(
            variasi_capaian,
            data_rapor,
            'capaian_tp'
        )

        kalimat.append(
            template.format(tp=daftar_tp)
        )

    # --------------------------------------------------
    # 6. VARIASI NARASI TP YANG PERLU PENGUATAN
    # --------------------------------------------------

    variasi_penguatan = [

        'Peserta didik masih perlu memperkuat kemampuan dalam {tp}.',

        'Aspek yang perlu mendapatkan perhatian lebih lanjut adalah kemampuan untuk {tp}.',

        'Penguatan pembelajaran dapat diarahkan pada kemampuan untuk {tp}.',

        'Peserta didik perlu meningkatkan penguasaan pada kemampuan untuk {tp}.',

        'Kemampuan untuk {tp} masih perlu dikembangkan melalui pembelajaran lanjutan.',

        'Pada aspek {tp}, peserta didik masih memerlukan penguatan agar capaian pembelajaran semakin optimal.',

        'Pembelajaran berikutnya dapat lebih difokuskan pada pengembangan kemampuan untuk {tp}.',

        'Peserta didik perlu memperoleh latihan dan pendalaman lebih lanjut dalam {tp}.',

        'Aspek kemampuan untuk {tp} masih menjadi bagian yang perlu ditingkatkan.',

        'Untuk mencapai penguasaan yang lebih optimal, peserta didik perlu memperkuat kemampuan untuk {tp}.',

        'Pengembangan kemampuan dalam {tp} masih perlu menjadi perhatian pada pembelajaran selanjutnya.',

        'Peserta didik dapat meningkatkan hasil belajarnya melalui penguatan kemampuan untuk {tp}.',

        'Kemampuan untuk {tp} masih memerlukan pendalaman agar dapat dikuasai dengan lebih baik.',

        'Pada tujuan pembelajaran terkait {tp}, peserta didik masih perlu mendapatkan penguatan.',

        'Pendampingan dan latihan lanjutan dapat diarahkan pada kemampuan untuk {tp}.',

        'Peserta didik perlu lebih mendalami pembelajaran yang berkaitan dengan {tp}.',

        'Peningkatan capaian berikutnya dapat difokuskan pada kemampuan untuk {tp}.',

        'Aspek {tp} masih perlu dikembangkan agar penguasaan materi semakin baik.',

        'Peserta didik perlu memperdalam pemahaman dan keterampilan dalam {tp}.',

        'Penguatan pada kemampuan untuk {tp} diperlukan untuk mendukung peningkatan capaian pembelajaran.'
    ]

    if tp_penguatan:

        daftar_tp = gabungkan_tp(tp_penguatan)

        template = pilih_variasi_deskripsi(
            variasi_penguatan,
            data_rapor,
            'penguatan_tp'
        )

        kalimat.append(
            template.format(tp=daftar_tp)
        )
    
    # --------------------------------------------------
    # VARIASI KESIMPULAN BERDASARKAN KATEGORI
    # --------------------------------------------------

    variasi_kesimpulan = {

        1: [
            'Capaian pembelajaran {mapel} masih memerlukan pendampingan lebih lanjut agar kemampuan peserta didik dapat berkembang secara optimal.',
            'Peserta didik masih memerlukan pendampingan dalam mengembangkan penguasaan tujuan pembelajaran pada mata pelajaran {mapel}.',
            'Penguasaan tujuan pembelajaran {mapel} perlu terus diperkuat melalui pendampingan dan latihan yang berkelanjutan.',
            'Dengan pendampingan yang sesuai, peserta didik diharapkan dapat mengembangkan kemampuan dalam mata pelajaran {mapel}.',
            'Capaian pembelajaran {mapel} masih perlu ditingkatkan melalui bimbingan dan penguatan secara bertahap.',
            'Peserta didik memerlukan dukungan pembelajaran lebih lanjut untuk memperkuat pemahaman dan keterampilan dalam {mapel}.',
            'Pengembangan kemampuan peserta didik dalam {mapel} perlu dilanjutkan melalui pembelajaran yang terarah dan pendampingan berkelanjutan.',
            'Pada mata pelajaran {mapel}, peserta didik masih membutuhkan penguatan dasar untuk mencapai penguasaan tujuan pembelajaran secara optimal.',
            'Proses pembelajaran {mapel} perlu disertai pendampingan lebih lanjut agar kemampuan peserta didik semakin berkembang.',
            'Peserta didik diharapkan terus memperoleh bimbingan dan kesempatan berlatih untuk meningkatkan capaian dalam {mapel}.',
            'Penguasaan materi dan keterampilan dalam {mapel} masih perlu dikembangkan dengan dukungan pembelajaran yang sesuai.',
            'Capaian peserta didik dalam {mapel} memerlukan perhatian dan pendampingan agar perkembangan belajarnya semakin baik.',
            'Melalui pendampingan dan latihan yang berkesinambungan, kemampuan peserta didik dalam {mapel} diharapkan dapat meningkat.',
            'Peserta didik perlu mendapatkan penguatan pembelajaran secara bertahap untuk mengembangkan kemampuan dalam {mapel}.',
            'Hasil pembelajaran {mapel} menunjukkan perlunya pendampingan lanjutan dalam mencapai tujuan pembelajaran.',
            'Kemampuan peserta didik dalam {mapel} masih perlu dibangun dan diperkuat melalui proses pembelajaran yang berkelanjutan.',
            'Peserta didik memerlukan kesempatan belajar dan pendampingan lebih lanjut untuk meningkatkan penguasaan dalam {mapel}.',
            'Capaian dalam {mapel} perlu terus dikembangkan dengan memberikan penguatan sesuai kebutuhan belajar peserta didik.',
            'Pembelajaran lanjutan yang disertai pendampingan diharapkan dapat membantu peserta didik meningkatkan penguasaan {mapel}.',
            'Secara keseluruhan, peserta didik masih memerlukan pendampingan untuk mengembangkan capaian pembelajaran {mapel}.'
        ],

        2: [
            'Peserta didik mulai menunjukkan perkembangan dalam mencapai tujuan pembelajaran pada mata pelajaran {mapel}.',
            'Capaian pembelajaran {mapel} menunjukkan bahwa peserta didik telah memiliki dasar kemampuan yang perlu terus dikembangkan.',
            'Peserta didik mulai memperlihatkan penguasaan terhadap tujuan pembelajaran dalam {mapel}.',
            'Kemampuan peserta didik dalam {mapel} mulai berkembang dan perlu terus diperkuat melalui latihan.',
            'Peserta didik telah menunjukkan perkembangan awal dalam memahami materi dan keterampilan pada {mapel}.',
            'Proses pembelajaran {mapel} telah memberikan dasar kemampuan yang dapat terus dikembangkan oleh peserta didik.',
            'Peserta didik mulai membangun pemahaman terhadap tujuan pembelajaran pada mata pelajaran {mapel}.',
            'Capaian dalam {mapel} menunjukkan adanya perkembangan kemampuan yang perlu ditingkatkan secara berkelanjutan.',
            'Peserta didik telah memperlihatkan kemajuan awal dalam penguasaan pembelajaran {mapel}.',
            'Penguasaan peserta didik dalam {mapel} mulai terbentuk dan masih perlu diperdalam.',
            'Peserta didik menunjukkan perkembangan kemampuan yang menjadi dasar untuk mencapai penguasaan pembelajaran yang lebih baik dalam {mapel}.',
            'Kemampuan awal peserta didik dalam {mapel} telah berkembang dan perlu mendapatkan penguatan lebih lanjut.',
            'Peserta didik mulai mampu mengembangkan pemahaman dan keterampilan yang dipelajari dalam {mapel}.',
            'Hasil pembelajaran {mapel} menunjukkan adanya kemajuan yang dapat terus ditingkatkan.',
            'Peserta didik telah menunjukkan langkah awal yang positif dalam mencapai tujuan pembelajaran {mapel}.',
            'Capaian pembelajaran {mapel} memperlihatkan perkembangan kemampuan yang perlu terus diasah.',
            'Peserta didik mulai menguasai beberapa kemampuan dalam {mapel} dan perlu melanjutkan proses pengembangannya.',
            'Perkembangan belajar peserta didik dalam {mapel} perlu terus didukung agar penguasaannya semakin kuat.',
            'Peserta didik telah memiliki bekal awal untuk mengembangkan kemampuan lebih lanjut dalam {mapel}.',
            'Secara keseluruhan, kemampuan peserta didik dalam {mapel} mulai berkembang dan perlu terus ditingkatkan.'
        ],

        3: [
            'Peserta didik telah menunjukkan perkembangan yang cukup baik dalam mencapai tujuan pembelajaran {mapel}.',
            'Penguasaan peserta didik terhadap pembelajaran {mapel} telah berkembang dan masih dapat ditingkatkan.',
            'Peserta didik menunjukkan pemahaman dan keterampilan yang cukup berkembang dalam mata pelajaran {mapel}.',
            'Capaian pembelajaran {mapel} menunjukkan perkembangan kemampuan yang cukup baik.',
            'Peserta didik telah mengembangkan kemampuan dalam {mapel} dan perlu terus memperdalam penguasaannya.',
            'Pemahaman peserta didik terhadap tujuan pembelajaran {mapel} telah berkembang dengan cukup baik.',
            'Peserta didik menunjukkan kemajuan dalam penguasaan materi dan keterampilan pada {mapel}.',
            'Kemampuan dalam {mapel} telah berkembang dan perlu terus diasah agar semakin optimal.',
            'Peserta didik telah mencapai perkembangan yang cukup baik dalam proses pembelajaran {mapel}.',
            'Capaian peserta didik dalam {mapel} memperlihatkan penguasaan yang terus berkembang.',
            'Peserta didik menunjukkan kemampuan yang cukup baik dalam mengikuti dan memahami pembelajaran {mapel}.',
            'Penguasaan tujuan pembelajaran {mapel} telah berkembang dan perlu diperkuat melalui pembelajaran lanjutan.',
            'Peserta didik telah memperlihatkan kemajuan yang baik dalam mengembangkan keterampilan pada {mapel}.',
            'Hasil pembelajaran {mapel} menunjukkan bahwa kemampuan peserta didik telah berkembang secara cukup baik.',
            'Peserta didik memiliki pemahaman yang cukup berkembang dan perlu memperluas penerapannya dalam {mapel}.',
            'Kemampuan peserta didik dalam {mapel} menunjukkan perkembangan positif yang perlu dipertahankan.',
            'Peserta didik telah mengembangkan dasar pemahaman dan keterampilan dalam mencapai tujuan pembelajaran {mapel}.',
            'Capaian pembelajaran {mapel} menunjukkan bahwa peserta didik telah mengalami perkembangan yang cukup baik.',
            'Peserta didik mampu mengembangkan kemampuan dalam {mapel} dan perlu terus meningkatkan kedalaman pemahamannya.',
            'Secara keseluruhan, perkembangan kemampuan peserta didik dalam {mapel} telah menunjukkan hasil yang cukup baik.'
        ],

        4: [
            'Peserta didik telah mencapai tujuan pembelajaran {mapel} sesuai dengan harapan.',
            'Peserta didik menunjukkan penguasaan yang baik terhadap tujuan pembelajaran dalam {mapel}.',
            'Capaian pembelajaran {mapel} menunjukkan bahwa peserta didik telah berkembang sesuai dengan tujuan yang diharapkan.',
            'Peserta didik mampu menguasai materi dan keterampilan yang menjadi tujuan pembelajaran {mapel}.',
            'Hasil pembelajaran menunjukkan bahwa kemampuan peserta didik dalam {mapel} telah berkembang dengan baik.',
            'Peserta didik telah menunjukkan pemahaman dan keterampilan yang sesuai dengan tujuan pembelajaran {mapel}.',
            'Penguasaan peserta didik terhadap tujuan pembelajaran {mapel} telah berkembang sesuai harapan.',
            'Peserta didik memperlihatkan capaian yang baik dalam memahami dan menerapkan pembelajaran {mapel}.',
            'Capaian peserta didik dalam {mapel} telah menunjukkan hasil yang sesuai dengan harapan pembelajaran.',
            'Peserta didik telah mengembangkan kemampuan yang baik dalam mencapai tujuan pembelajaran {mapel}.',
            'Pemahaman dan keterampilan peserta didik dalam {mapel} telah berkembang secara baik.',
            'Peserta didik menunjukkan hasil belajar yang baik dalam mencapai kompetensi pada mata pelajaran {mapel}.',
            'Tujuan pembelajaran {mapel} telah dicapai dengan baik oleh peserta didik.',
            'Peserta didik telah menunjukkan perkembangan kemampuan yang sesuai dengan target pembelajaran {mapel}.',
            'Penguasaan materi dan keterampilan dalam {mapel} telah berkembang sesuai dengan capaian yang diharapkan.',
            'Peserta didik memperlihatkan kemampuan yang baik dalam mengikuti dan menerapkan pembelajaran {mapel}.',
            'Hasil belajar peserta didik menunjukkan penguasaan yang baik terhadap materi pembelajaran {mapel}.',
            'Peserta didik telah mencapai perkembangan kemampuan yang diharapkan dalam mata pelajaran {mapel}.',
            'Capaian pembelajaran peserta didik dalam {mapel} menunjukkan penguasaan yang baik dan terarah.',
            'Secara keseluruhan, peserta didik telah menunjukkan capaian pembelajaran {mapel} sesuai harapan.'
        ],

        5: [
            'Peserta didik menunjukkan penguasaan yang sangat baik terhadap tujuan pembelajaran {mapel}.',
            'Peserta didik telah menguasai tujuan pembelajaran {mapel} dengan sangat baik.',
            'Capaian pembelajaran {mapel} menunjukkan penguasaan materi dan keterampilan yang sangat baik.',
            'Peserta didik memperlihatkan kemampuan yang sangat baik dalam memahami dan menerapkan pembelajaran {mapel}.',
            'Penguasaan peserta didik terhadap materi dan keterampilan dalam {mapel} telah berkembang dengan sangat baik.',
            'Peserta didik menunjukkan capaian yang sangat baik dalam mencapai tujuan pembelajaran {mapel}.',
            'Hasil pembelajaran menunjukkan bahwa peserta didik telah menguasai kompetensi dalam {mapel} dengan sangat baik.',
            'Peserta didik mampu memahami dan menerapkan pengetahuan serta keterampilan dalam {mapel} secara sangat baik.',
            'Capaian peserta didik dalam {mapel} menunjukkan tingkat penguasaan yang sangat baik.',
            'Peserta didik telah memperlihatkan pemahaman yang mendalam terhadap tujuan pembelajaran {mapel}.',
            'Penguasaan pembelajaran {mapel} oleh peserta didik menunjukkan hasil yang sangat memuaskan.',
            'Peserta didik menunjukkan kemampuan yang sangat baik dalam mengembangkan dan menerapkan pembelajaran {mapel}.',
            'Tujuan pembelajaran {mapel} telah dikuasai peserta didik dengan sangat baik.',
            'Peserta didik memperlihatkan pemahaman dan keterampilan yang sangat baik dalam pembelajaran {mapel}.',
            'Hasil belajar peserta didik dalam {mapel} mencerminkan penguasaan yang sangat baik terhadap tujuan pembelajaran.',
            'Peserta didik telah mencapai tingkat penguasaan yang sangat baik dalam mata pelajaran {mapel}.',
            'Capaian pembelajaran {mapel} memperlihatkan kemampuan peserta didik dalam menguasai materi secara optimal.',
            'Peserta didik menunjukkan penguasaan yang sangat baik dalam memahami dan mengembangkan keterampilan pada {mapel}.',
            'Kemampuan peserta didik dalam {mapel} telah berkembang dengan sangat baik dan menunjukkan penguasaan yang kuat.',
            'Secara keseluruhan, peserta didik menunjukkan capaian pembelajaran yang sangat baik dalam {mapel}.'
        ]
    }

    # Pilih variasi berdasarkan kategori hasil akhir
    daftar_kesimpulan = variasi_kesimpulan.get(
        urutan_kategori
    )

    if not daftar_kesimpulan:
        raise ValueError(
            'Variasi deskripsi untuk urutan kategori '
            f'{urutan_kategori} belum tersedia.'
        )

    template = pilih_variasi_deskripsi(
        daftar_kesimpulan,
        data_rapor,
        f'kesimpulan_{urutan_kategori}'
    )

    kalimat.append(
        template.format(
            mapel=nama_mapel
        )
    )


    # --------------------------------------------------
    # 8. GABUNGKAN MENJADI SATU PARAGRAF
    # --------------------------------------------------

    deskripsi = ' '.join(
        bagian.strip()
        for bagian in kalimat
        if bagian and bagian.strip()
    )

    return deskripsi


def generate_deskripsi_dengan_ai(data_rapor):

    # -------------------------------------------------
    # 1. VALIDASI DATA RAPOR
    # -------------------------------------------------

    hasil_akhir = data_rapor.get('hasil_akhir', {})

    if not hasil_akhir.get('lengkap'):
        raise ValueError(
            'Komponen nilai siswa belum lengkap. '
            'Deskripsi rapor belum dapat dibuat.'
        )

    # -------------------------------------------------
    # 2. AMBIL API KEY
    # -------------------------------------------------

    api_key = os.getenv('OPENAI_API_KEY')

    if not api_key:
        raise RuntimeError(
            'OPENAI_API_KEY belum dikonfigurasi.'
        )

    model = os.getenv(
        'OPENAI_MODEL',
        'gpt-5.5'
    )

    # -------------------------------------------------
    # 3. SUSUN PROMPT
    # -------------------------------------------------

    system_prompt, user_prompt = (
        buat_prompt_deskripsi_rapor(data_rapor)
    )

    # -------------------------------------------------
    # 4. HUBUNGI OPENAI API
    # -------------------------------------------------

    client = OpenAI(
        api_key=api_key,
        timeout=60.0,
        max_retries=2
    )

    response = client.responses.create(
        model=model,
        instructions=system_prompt,
        input=user_prompt,
        max_output_tokens=300,
        store=False
    )

    # -------------------------------------------------
    # 5. AMBIL HASIL DESKRIPSI
    # -------------------------------------------------

    deskripsi = (
        response.output_text or ''
    ).strip()

    # Rapikan menjadi satu paragraf.
    deskripsi = ' '.join(
        deskripsi.split()
    )

    if not deskripsi:
        raise RuntimeError(
            'AI tidak menghasilkan deskripsi rapor.'
        )

    return deskripsi


# =========================================================
# HALAMAN DAFTAR INPUT NILAI
# =========================================================

@input_nilai_guru_bp.route('/guru', methods=['GET'])
def index():

    user, guru, tahun_aktif, response = (
        get_guru_penilaian_context()
    )

    if response:
        return response

    if not tahun_aktif:

        return render_template(
            'sections/guru/input_nilai.html',
            user=user,
            guru=guru,
            tahun_aktif=None,
            daftar_penugasan=[],
            total_kelas=0,
            total_mapel=0,
            active_page='nilai_guru',
            halaman_aktif='utama'
        )

    # Hanya mengambil penugasan yang memiliki jadwal cocok.
    daftar_penugasan = (
        query_penugasan_valid(guru, tahun_aktif)
        .order_by(
            PengaturanMapelKelas.kelas_id.asc(),
            MataPelajaran.nama_pelajaran.asc()
        )
        .all()
    )

    total_kelas = len({
        item.kelas_id
        for item in daftar_penugasan
    })

    total_mapel = len({
        item.mata_pelajaran_id
        for item in daftar_penugasan
    })

    return render_template(
        'sections/guru/input_nilai.html',

        user=user,
        guru=guru,
        tahun_aktif=tahun_aktif,

        daftar_penugasan=daftar_penugasan,

        total_kelas=total_kelas,
        total_mapel=total_mapel,

        active_page='nilai_guru',
        halaman_aktif='utama'
    )


# =========================================================
# HALAMAN DAFTAR TUGAS
# =========================================================

@input_nilai_guru_bp.route(
    '/guru/penugasan/<int:penugasan_id>/daftar-tugas',
    methods=['GET']
)
def daftar_tugas(penugasan_id):

    user, guru, tahun_aktif, response = (
        get_guru_penilaian_context()
    )

    if response:
        return response

    if not tahun_aktif:
        flash('Tahun pelajaran belum aktif.', 'warning')
        return redirect(url_for('input_nilai_guru.index'))

    # -----------------------------------------------------
    # VALIDASI PENUGASAN
    # -----------------------------------------------------

    penugasan = get_penugasan_valid(
        penugasan_id,
        guru,
        tahun_aktif
    )

    if not penugasan:
        flash(
            'Penugasan tidak ditemukan atau bukan hak akses Anda.',
            'danger'
        )
        return redirect(url_for('input_nilai_guru.index'))

    # -----------------------------------------------------
    # DAFTAR SISWA
    # -----------------------------------------------------

    siswa_list = (
        db.session.query(Siswa)
        .join(
            RiwayatKelas,
            RiwayatKelas.siswa_id == Siswa.id
        )
        .filter(
            RiwayatKelas.kelas_id == penugasan.kelas_id,
            RiwayatKelas.tahun_pelajaran == tahun_aktif.kode
        )
        .distinct()
        .all()
    )

    siswa_ids = [s.id for s in siswa_list]
    total_siswa = len(siswa_ids)

    # -----------------------------------------------------
    # JURNAL PERTEMUAN
    # -----------------------------------------------------

    daftar_jurnal = (
        JurnalMengajar.query
        .filter(
            JurnalMengajar.guru_id == guru.id,
            JurnalMengajar.kelas_id == penugasan.kelas_id,
            JurnalMengajar.mata_pelajaran_id == penugasan.mata_pelajaran_id,
            JurnalMengajar.tahun_pelajaran == tahun_aktif.kode
        )
        .order_by(
            JurnalMengajar.tanggal.asc(),
            JurnalMengajar.jam_mulai.asc(),
            JurnalMengajar.id.asc()
        )
        .all()
    )

    jurnal_ids = [j.id for j in daftar_jurnal]

    jurnal_map = {
        j.id: j for j in daftar_jurnal
    }

    nomor_pertemuan_map = {
        j.id: nomor
        for nomor, j in enumerate(daftar_jurnal, start=1)
    }

    # -----------------------------------------------------
    # AMBIL TUGAS, KUIS, DAN PRAKTIK
    # -----------------------------------------------------

    daftar_penilaian = []

    if jurnal_ids:

        daftar_penilaian = (
            Penilaian.query
            .filter(
                Penilaian.jurnal_id.in_(jurnal_ids),
                Penilaian.pengaturan_mapel_kelas_id == penugasan.id,
                Penilaian.guru_id == guru.id,
                Penilaian.tahun_pelajaran == tahun_aktif.kode,
                Penilaian.jenis.in_([
                    'tugas',
                    'kuis',
                    'praktik'
                ])
            )
            .order_by(
                Penilaian.tanggal.asc(),
                Penilaian.id.asc()
            )
            .all()
        )

    # -----------------------------------------------------
    # AMBIL PEMETAAN TP
    # -----------------------------------------------------

    penilaian_ids = [
        item.id for item in daftar_penilaian
    ]

    daftar_pemetaan = []

    if penilaian_ids:

        daftar_pemetaan = (
            PenilaianTP.query
            .filter(
                PenilaianTP.penilaian_id.in_(penilaian_ids)
            )
            .all()
        )

    pemetaan_map = {}

    for pemetaan in daftar_pemetaan:

        pemetaan_map.setdefault(
            pemetaan.penilaian_id,
            []
        ).append(pemetaan)

    pemetaan_ids = [
        item.id for item in daftar_pemetaan
    ]

    # -----------------------------------------------------
    # AMBIL NILAI TP
    # -----------------------------------------------------

    daftar_nilai_tp = []

    if pemetaan_ids and siswa_ids:

        daftar_nilai_tp = (
            NilaiTP.query
            .filter(
                NilaiTP.penilaian_tp_id.in_(pemetaan_ids),
                NilaiTP.siswa_id.in_(siswa_ids)
            )
            .all()
        )

    nilai_tp_map = {}

    for item in daftar_nilai_tp:

        nilai_tp_map[
            (item.penilaian_tp_id, item.siswa_id)
        ] = item.nilai

    # -----------------------------------------------------
    # SUSUN PROGRES SETIAP KEGIATAN
    # -----------------------------------------------------

    daftar_tugas_data = []

    jumlah_lengkap = 0
    jumlah_belum_lengkap = 0

    for tugas in daftar_penilaian:

        jurnal = jurnal_map.get(tugas.jurnal_id)

        daftar_tp_tugas = pemetaan_map.get(
            tugas.id,
            []
        )

        jumlah_tp = len(daftar_tp_tugas)

        jumlah_dinilai = 0

        # Satu siswa dinyatakan selesai jika seluruh TP
        # yang dipetakan pada kegiatan ini sudah dinilai.
        if jumlah_tp > 0:

            for siswa_id in siswa_ids:

                seluruh_tp_terisi = all(
                    nilai_tp_map.get(
                        (pemetaan.id, siswa_id)
                    ) is not None
                    for pemetaan in daftar_tp_tugas
                )

                if seluruh_tp_terisi:
                    jumlah_dinilai += 1

        lengkap = (
            total_siswa > 0
            and jumlah_tp > 0
            and jumlah_dinilai == total_siswa
        )

        if lengkap:
            jumlah_lengkap += 1
        else:
            jumlah_belum_lengkap += 1

        persentase = (
            round(jumlah_dinilai / total_siswa * 100)
            if total_siswa > 0
            else 0
        )

        daftar_tugas_data.append({

            'tugas': tugas,

            'jurnal': jurnal,

            'nomor_pertemuan': nomor_pertemuan_map.get(
                tugas.jurnal_id
            ),

            'jumlah_dinilai': jumlah_dinilai,

            'total_siswa': total_siswa,

            'jumlah_tp': jumlah_tp,

            'sudah_dipetakan': jumlah_tp > 0,

            'persentase': persentase,

            'lengkap': lengkap

        })

    # -----------------------------------------------------
    # TAMPILKAN HALAMAN
    # -----------------------------------------------------

    return render_template(
        'sections/guru/daftar_tugas.html',

        user=user,
        guru=guru,
        tahun_aktif=tahun_aktif,

        penugasan=penugasan,

        daftar_tugas=daftar_tugas_data,

        total_tugas=len(daftar_tugas_data),
        total_siswa=total_siswa,

        jumlah_lengkap=jumlah_lengkap,
        jumlah_belum_lengkap=jumlah_belum_lengkap,

        active_page='nilai_guru',
        halaman_aktif='utama'
    )

# =========================================================
# EDIT DATA TUGAS DARI DAFTAR TUGAS
# =========================================================

@input_nilai_guru_bp.route(
    '/guru/penugasan/<int:penugasan_id>/tugas/<int:penilaian_id>/edit',
    methods=['POST']
)
def edit_tugas(penugasan_id, penilaian_id):

    # -----------------------------------------------------
    # 1. VALIDASI AKUN DAN TAHUN PELAJARAN
    # -----------------------------------------------------

    user, guru, tahun_aktif, response = (
        get_guru_penilaian_context()
    )

    if response:
        return response

    if not tahun_aktif:
        flash('Tahun pelajaran aktif belum tersedia.', 'warning')
        return redirect(url_for('input_nilai_guru.index'))

    # -----------------------------------------------------
    # 2. VALIDASI PENUGASAN
    # -----------------------------------------------------

    penugasan = get_penugasan_valid(
        penugasan_id,
        guru,
        tahun_aktif
    )

    if not penugasan:
        flash('Penugasan tidak ditemukan atau tidak memiliki akses.', 'danger')
        return redirect(url_for('input_nilai_guru.index'))

    url_kembali = url_for(
        'input_nilai_guru.daftar_tugas',
        penugasan_id=penugasan.id
    )

    # -----------------------------------------------------
    # 3. VALIDASI JURNAL MILIK GURU
    # -----------------------------------------------------

    daftar_jurnal = JurnalMengajar.query.filter_by(
        guru_id=guru.id,
        kelas_id=penugasan.kelas_id,
        mata_pelajaran_id=penugasan.mata_pelajaran_id,
        tahun_pelajaran=tahun_aktif.kode
    ).all()

    jurnal_ids = [
        jurnal.id for jurnal in daftar_jurnal
    ]

    if not jurnal_ids:
        flash('Jurnal Mengajar untuk penugasan ini tidak ditemukan.', 'danger')
        return redirect(url_kembali)

    # -----------------------------------------------------
    # 4. VALIDASI TUGAS
    # -----------------------------------------------------

    tugas = Penilaian.query.filter(
        Penilaian.id == penilaian_id,
        Penilaian.pengaturan_mapel_kelas_id == penugasan.id,
        Penilaian.guru_id == guru.id,
        Penilaian.tahun_pelajaran == tahun_aktif.kode,
        Penilaian.jenis.in_([
            'tugas',
            'kuis',
            'praktik'
        ]),
        Penilaian.jurnal_id.in_(jurnal_ids)
    ).first()

    if not tugas:
        flash('Data tugas tidak ditemukan atau bukan milik penugasan ini.', 'danger')
        return redirect(url_kembali)

    # -----------------------------------------------------
    # 5. AMBIL DATA FORM
    # -----------------------------------------------------

    judul = request.form.get('judul', '').strip()

    jenis = request.form.get('jenis', '').strip().lower()

    bentuk_tugas = (
        request.form.get('bentuk_tugas', '')
        .strip()
        .lower()
    )

    tanggal_input = request.form.get('tanggal', '').strip()
    deskripsi = request.form.get('deskripsi', '').strip()

    # -----------------------------------------------------
    # 6. VALIDASI JUDUL
    # -----------------------------------------------------

    if not judul:
        flash('Judul penilaian wajib diisi.', 'danger')
        return redirect(url_kembali)

    if len(judul) > 150:
        flash('Judul penilaian maksimal 150 karakter.', 'danger')
        return redirect(url_kembali)

    # -----------------------------------------------------
    # 7. VALIDASI BENTUK PENILAIAN
    # -----------------------------------------------------

    # Validasi jenis penilaian
    jenis_valid = {
        'tugas',
        'kuis',
        'praktik'
    }

    if jenis not in jenis_valid:
        flash('Jenis penilaian tidak valid.', 'danger')
        return redirect(url_kembali)


    # Validasi bentuk pengerjaan
    bentuk_valid = {
        'individu',
        'kelompok'
    }

    if bentuk_tugas not in bentuk_valid:
        flash('Bentuk pengerjaan tidak valid.', 'danger')
        return redirect(url_kembali)

    if len(deskripsi) > 10000:
        flash('Deskripsi penilaian maksimal 10.000 karakter.', 'danger')
        return redirect(url_kembali)

    # -----------------------------------------------------
    # 8. VALIDASI TANGGAL
    # -----------------------------------------------------

    try:
        tanggal = date.fromisoformat(tanggal_input)

    except (ValueError, TypeError):
        flash('Tanggal penilaian tidak valid.', 'danger')
        return redirect(url_kembali)

    # -----------------------------------------------------
    # 9. SIMPAN PERUBAHAN
    # -----------------------------------------------------

    try:

        tugas.judul = judul
        tugas.jenis = jenis
        tugas.bentuk_tugas = bentuk_tugas
        tugas.tanggal = tanggal
        tugas.deskripsi = deskripsi or None

        # Nilai maksimal selalu 100.
        tugas.nilai_maksimal = NILAI_MAKSIMAL_TUGAS

        db.session.commit()

        flash(
            'Data tugas berhasil diperbarui.',
            'success'
        )

    except Exception:

        db.session.rollback()

        flash(
            'Terjadi kesalahan saat memperbarui data tugas.',
            'danger'
        )

    return redirect(url_kembali)


# =========================================================
# HALAMAN INPUT NILAI TERPADU
# =========================================================

@input_nilai_guru_bp.route(
    '/guru/penugasan/<int:penugasan_id>',
    methods=['GET']
)
def detail_penugasan(penugasan_id):

    user, guru, tahun_aktif, response = (
        get_guru_penilaian_context()
    )

    if response:
        return response

    if not tahun_aktif:
        flash('Tahun pelajaran belum aktif.', 'warning')
        return redirect(
            url_for('input_nilai_guru.index')
        )

    # -----------------------------------------------------
    # VALIDASI PENUGASAN
    # -----------------------------------------------------

    penugasan = get_penugasan_valid(
        penugasan_id,
        guru,
        tahun_aktif
    )

    if not penugasan:
        flash(
            'Penugasan tidak ditemukan atau bukan hak akses Anda.',
            'danger'
        )
        return redirect(
            url_for('input_nilai_guru.index')
        )

    # -----------------------------------------------------
    # RENTANG KATEGORI CAPAIAN PENUGASAN
    # -----------------------------------------------------

    daftar_rentang = (
        RentangKetercapaianTP.query
        .filter_by(
            pengaturan_mapel_kelas_id=penugasan.id
        )
        .order_by(
            RentangKetercapaianTP.urutan.asc()
        )
        .all()
    )

    # -----------------------------------------------------
    # DAFTAR SISWA
    # -----------------------------------------------------

    siswa_list = (
        db.session.query(Siswa)
        .join(
            RiwayatKelas,
            RiwayatKelas.siswa_id == Siswa.id
        )
        .filter(
            RiwayatKelas.kelas_id == penugasan.kelas_id,
            RiwayatKelas.tahun_pelajaran == tahun_aktif.kode
        )
        .distinct()
        .order_by(Siswa.nama.asc())
        .all()
    )

    siswa_ids = [
        siswa.id for siswa in siswa_list
    ]

    # -----------------------------------------------------
    # JURNAL PERTEMUAN
    # -----------------------------------------------------

    daftar_jurnal = (
        JurnalMengajar.query
        .filter(
            JurnalMengajar.guru_id == guru.id,
            JurnalMengajar.kelas_id == penugasan.kelas_id,
            JurnalMengajar.mata_pelajaran_id
            == penugasan.mata_pelajaran_id,
            JurnalMengajar.tahun_pelajaran == tahun_aktif.kode
        )
        .order_by(
            JurnalMengajar.tanggal.asc(),
            JurnalMengajar.jam_mulai.asc(),
            JurnalMengajar.id.asc()
        )
        .all()
    )

    jurnal_ids = [
        jurnal.id for jurnal in daftar_jurnal
    ]

    nomor_pertemuan_map = {
        jurnal.id: nomor
        for nomor, jurnal in enumerate(
            daftar_jurnal,
            start=1
        )
    }

    # -----------------------------------------------------
    # TUGAS, KUIS, DAN PRAKTIK
    # -----------------------------------------------------

    daftar_tugas = []

    if jurnal_ids:

        daftar_tugas = (
            Penilaian.query
            .filter(
                Penilaian.jurnal_id.in_(jurnal_ids),
                Penilaian.pengaturan_mapel_kelas_id
                == penugasan.id,
                Penilaian.guru_id == guru.id,
                Penilaian.tahun_pelajaran == tahun_aktif.kode,
                Penilaian.jenis.in_([
                    'tugas',
                    'kuis',
                    'praktik'
                ])
            )
            .order_by(
                Penilaian.tanggal.asc(),
                Penilaian.id.asc()
            )
            .all()
        )

    # -----------------------------------------------------
    # SIAPKAN UTS DAN UAS
    # -----------------------------------------------------

    try:

        penilaian_uts = get_or_create_ujian(
            penugasan,
            guru,
            tahun_aktif,
            'uts'
        )

        penilaian_uas = get_or_create_ujian(
            penugasan,
            guru,
            tahun_aktif,
            'uas'
        )

        db.session.commit()

    except Exception:

        db.session.rollback()

        flash(
            'Gagal menyiapkan komponen UTS dan UAS.',
            'danger'
        )

        return redirect(
            url_for('input_nilai_guru.index')
        )

    # -----------------------------------------------------
    # ABSENSI SISWA
    # -----------------------------------------------------

    absensi_map = {}

    if jurnal_ids and siswa_ids:

        daftar_absensi = (
            AbsensiJurnalMengajar.query
            .filter(
                AbsensiJurnalMengajar.jurnal_id.in_(jurnal_ids),
                AbsensiJurnalMengajar.siswa_id.in_(siswa_ids)
            )
            .all()
        )

        for absensi in daftar_absensi:

            absensi_map.setdefault(
                absensi.siswa_id,
                {}
            )[absensi.jurnal_id] = absensi

    # -----------------------------------------------------
    # GABUNGKAN ID PENILAIAN TUGAS SAJA
    #
    # UTS DAN UAS TIDAK LAGI MENGGUNAKAN PEMETAAN TP.
    # -----------------------------------------------------

    seluruh_penilaian_ids = [
        tugas.id for tugas in daftar_tugas
    ]

    # -----------------------------------------------------
    # AMBIL PEMETAAN TP TUGAS SAJA
    # -----------------------------------------------------

    daftar_pemetaan = []

    if seluruh_penilaian_ids:

        daftar_pemetaan = (
            PenilaianTP.query
            .filter(
                PenilaianTP.penilaian_id.in_(
                    seluruh_penilaian_ids
                )
            )
            .all()
        )

    pemetaan_tugas_map = {}

    for pemetaan in daftar_pemetaan:

        pemetaan_tugas_map.setdefault(
            pemetaan.penilaian_id,
            []
        ).append(pemetaan)

    # -----------------------------------------------------
    # AMBIL NILAI TP TUGAS
    # -----------------------------------------------------

    pemetaan_ids = [
        pemetaan.id
        for pemetaan in daftar_pemetaan
    ]

    nilai_tp_map = {}

    if pemetaan_ids and siswa_ids:

        daftar_nilai_tp = (
            NilaiTP.query
            .filter(
                NilaiTP.penilaian_tp_id.in_(pemetaan_ids),
                NilaiTP.siswa_id.in_(siswa_ids)
            )
            .all()
        )

        for item in daftar_nilai_tp:

            nilai_tp_map[
                (item.penilaian_tp_id, item.siswa_id)
            ] = item.nilai

    # -----------------------------------------------------
    # AMBIL NILAI UTS DAN UAS LANGSUNG
    # DARI TABEL NILAI_SISWA
    # -----------------------------------------------------

    daftar_nilai_ujian = []

    if siswa_ids:

        daftar_nilai_ujian = (
            NilaiSiswa.query
            .filter(
                NilaiSiswa.penilaian_id.in_([
                    penilaian_uts.id,
                    penilaian_uas.id
                ]),
                NilaiSiswa.siswa_id.in_(siswa_ids),
                NilaiSiswa.nilai.isnot(None)
            )
            .all()
        )

    nilai_uts_map = {}
    nilai_uas_map = {}

    for item in daftar_nilai_ujian:

        if item.penilaian_id == penilaian_uts.id:
            nilai_uts_map[item.siswa_id] = item.nilai

        elif item.penilaian_id == penilaian_uas.id:
            nilai_uas_map[item.siswa_id] = item.nilai

    # -----------------------------------------------------
    # REKAP KELENGKAPAN NILAI UTS
    # -----------------------------------------------------

    jumlah_uts_dinilai = len(nilai_uts_map)

    total_siswa = len(siswa_list)

    uts_sudah_diinput = (
        total_siswa > 0
        and jumlah_uts_dinilai == total_siswa
    )

    uts_persentase = (
        round(jumlah_uts_dinilai / total_siswa * 100)
        if total_siswa > 0
        else 0
    )

    # -----------------------------------------------------
    # REKAP KELENGKAPAN NILAI UAS
    # -----------------------------------------------------

    jumlah_uas_dinilai = len(nilai_uas_map)

    uas_sudah_diinput = (
        total_siswa > 0
        and jumlah_uas_dinilai == total_siswa
    )

    uas_persentase = (
        round(jumlah_uas_dinilai / total_siswa * 100)
        if total_siswa > 0
        else 0
    )

    # -----------------------------------------------------
    # PERHITUNGAN NILAI SETIAP SISWA
    # -----------------------------------------------------

    daftar_nilai_siswa = []

    jumlah_lengkap = 0
    jumlah_belum_lengkap = 0

    for nomor, siswa in enumerate(
        siswa_list,
        start=1
    ):

        absensi_siswa = absensi_map.get(
            siswa.id,
            {}
        )

        # .................................................
        # KEHADIRAN
        # .................................................

        nilai_kehadiran = hitung_kehadiran(
            daftar_jurnal,
            absensi_siswa
        )

        # .................................................
        # KEAKTIFAN
        # .................................................

        nilai_keaktifan = hitung_keaktifan(
            daftar_jurnal,
            absensi_siswa
        )

        # .................................................
        # TUGAS, KUIS, DAN PRAKTIK
        # .................................................

        nilai_tugas = hitung_tugas(
            daftar_tugas,
            pemetaan_tugas_map,
            siswa.id,
            nilai_tp_map
        )

        # UTS - INPUT NILAI LANGSUNG

        nilai_uts = decimal_value(
            nilai_uts_map.get(siswa.id)
        )

        # .................................................
        # UAS - MENGGUNAKAN NILAI LANGSUNG
        # .................................................

        nilai_uas = decimal_value(
            nilai_uas_map.get(siswa.id)
        )

        # .................................................
        # NILAI AKHIR
        # .................................................

        komponen = {
            'kehadiran': nilai_kehadiran,
            'keaktifan': nilai_keaktifan,
            'tugas': nilai_tugas,
            'uts': nilai_uts,
            'uas': nilai_uas
        }

        nilai_akhir = hitung_nilai_akhir(
            komponen
        )

        kategori_capaian = cari_kategori_nilai(
            nilai_akhir,
            daftar_rentang
        )

        lengkap = nilai_akhir is not None

        if lengkap:
            jumlah_lengkap += 1
        else:
            jumlah_belum_lengkap += 1

        daftar_nilai_siswa.append({

            'nomor': nomor,

            'siswa': siswa,

            'kehadiran': format_nilai(
                nilai_kehadiran
            ),

            'keaktifan': format_nilai(
                nilai_keaktifan
            ),

            'tugas': format_nilai(
                nilai_tugas
            ),

            'uts': format_nilai(
                nilai_uts
            ),

            'uas': format_nilai(
                nilai_uas
            ),

            'nilai_akhir': format_nilai(
                nilai_akhir
            ),

            'kategori_capaian': kategori_capaian,

            'lengkap': lengkap

        })

    # -----------------------------------------------------
    # INFORMASI KELENGKAPAN PEMETAAN TUGAS DAN UTS
    # -----------------------------------------------------

    jumlah_tugas_belum_dipetakan = sum(
        1
        for tugas in daftar_tugas
        if not pemetaan_tugas_map.get(tugas.id)
    )

    # Status UTS dan UAS berdasarkan input nilai langsung.
    uts_jumlah_belum_dinilai = (
        total_siswa - jumlah_uts_dinilai
    )

    uas_jumlah_belum_dinilai = (
        total_siswa - jumlah_uas_dinilai
    )

    # UAS tidak lagi memiliki status pemetaan TP.
    # Status kelengkapannya dihitung berdasarkan nilai langsung.
    # -----------------------------------------------------

    return render_template(
        'sections/guru/detail_penugasan_nilai.html',

        user=user,
        guru=guru,
        tahun_aktif=tahun_aktif,

        penugasan=penugasan,

        siswa_list=siswa_list,

        daftar_jurnal=daftar_jurnal,
        nomor_pertemuan_map=nomor_pertemuan_map,

        daftar_tugas=daftar_tugas,

        penilaian_uts=penilaian_uts,
        penilaian_uas=penilaian_uas,

        daftar_nilai_siswa=daftar_nilai_siswa,
        daftar_rentang=daftar_rentang,

        total_siswa=total_siswa,
        total_pertemuan=len(daftar_jurnal),
        total_tugas=len(daftar_tugas),

        jumlah_lengkap=jumlah_lengkap,
        jumlah_belum_lengkap=jumlah_belum_lengkap,

        jumlah_tugas_belum_dipetakan=jumlah_tugas_belum_dipetakan,

        jumlah_uts_dinilai=jumlah_uts_dinilai,
        uts_sudah_diinput=uts_sudah_diinput,
        uts_persentase=uts_persentase,
        uts_jumlah_belum_dinilai=uts_jumlah_belum_dinilai,

        jumlah_uas_dinilai=jumlah_uas_dinilai,
        uas_sudah_diinput=uas_sudah_diinput,
        uas_persentase=uas_persentase,
        uas_jumlah_belum_dinilai=uas_jumlah_belum_dinilai,

        active_page='nilai_guru',
        halaman_aktif='utama'
    )

# =========================================================
# UJI DATA DESKRIPSI RAPOR PER SISWA PER MAPEL
# =========================================================

@input_nilai_guru_bp.route(
    '/guru/penugasan/<int:penugasan_id>/deskripsi-rapor/uji/<int:siswa_id>',
    methods=['GET']
)
def uji_data_deskripsi_rapor(penugasan_id, siswa_id):

    # -----------------------------------------------------
    # 1. VALIDASI AKUN GURU
    # -----------------------------------------------------

    user, guru, tahun_aktif, response = (
        get_guru_penilaian_context()
    )

    if response:
        return response

    if not tahun_aktif:
        return {
            'berhasil': False,
            'pesan': 'Tahun pelajaran belum aktif.'
        }, 400

    # -----------------------------------------------------
    # 2. VALIDASI PENUGASAN GURU
    # -----------------------------------------------------

    penugasan = get_penugasan_valid(
        penugasan_id,
        guru,
        tahun_aktif
    )

    if not penugasan:
        return {
            'berhasil': False,
            'pesan': 'Penugasan tidak ditemukan atau bukan hak akses Anda.'
        }, 403

    # -----------------------------------------------------
    # 3. KUMPULKAN DATA RAPOR
    # -----------------------------------------------------

    try:

        data_rapor = kumpulkan_data_rapor_mapel(
            penugasan_id=penugasan.id,
            siswa_id=siswa_id
        )

        return {
            'berhasil': True,
            'pesan': 'Data deskripsi rapor berhasil dikumpulkan.',
            'data': data_rapor
        }, 200

    except ValueError as e:

        return {
            'berhasil': False,
            'pesan': str(e)
        }, 404

    except Exception:

        db.session.rollback()

        return {
            'berhasil': False,
            'pesan': 'Terjadi kesalahan saat mengumpulkan data rapor.'
        }, 500


@input_nilai_guru_bp.route(
    '/guru/penugasan/<int:penugasan_id>/deskripsi-rapor/uji-prompt/<int:siswa_id>',
    methods=['GET']
)
def uji_prompt_deskripsi_rapor(penugasan_id, siswa_id):

    user, guru, tahun_aktif, response = (
        get_guru_penilaian_context()
    )

    if response:
        return response

    if not tahun_aktif:
        return {
            'berhasil': False,
            'pesan': 'Tahun pelajaran belum aktif.'
        }, 400

    penugasan = get_penugasan_valid(
        penugasan_id,
        guru,
        tahun_aktif
    )

    if not penugasan:
        return {
            'berhasil': False,
            'pesan': 'Penugasan tidak ditemukan.'
        }, 403

    try:

        data_rapor = kumpulkan_data_rapor_mapel(
            penugasan_id=penugasan.id,
            siswa_id=siswa_id
        )

        data_rapor.setdefault('identitas', {})[
            'pengaturan_mapel_kelas_id'
        ] = penugasan.id

        system_prompt, user_prompt = (
            buat_prompt_deskripsi_rapor(data_rapor)
        )

        return {
            'berhasil': True,
            'system_prompt': system_prompt,
            'user_prompt': user_prompt
        }, 200

    except ValueError as e:

        return {
            'berhasil': False,
            'pesan': str(e)
        }, 404

    except Exception:

        db.session.rollback()

        return {
            'berhasil': False,
            'pesan': 'Gagal menyusun prompt deskripsi rapor.'
        }, 500


@input_nilai_guru_bp.route(
    '/guru/penugasan/<int:penugasan_id>/deskripsi-rapor/uji-ai/<int:siswa_id>',
    methods=['GET']
)
def uji_ai_deskripsi_rapor(penugasan_id, siswa_id):

    user, guru, tahun_aktif, response = (
        get_guru_penilaian_context()
    )

    if response:
        return response

    if not tahun_aktif:
        return {
            'berhasil': False,
            'pesan': 'Tahun pelajaran belum aktif.'
        }, 400

    penugasan = get_penugasan_valid(
        penugasan_id,
        guru,
        tahun_aktif
    )

    if not penugasan:
        return {
            'berhasil': False,
            'pesan': 'Penugasan tidak ditemukan.'
        }, 403

    try:

        data_rapor = kumpulkan_data_rapor_mapel(
            penugasan_id=penugasan.id,
            siswa_id=siswa_id
        )

        deskripsi = generate_deskripsi_dengan_ai(
            data_rapor
        )

        return {
            'berhasil': True,
            'pesan': 'Deskripsi rapor berhasil dibuat oleh AI.',
            'deskripsi': deskripsi,
            'model': os.getenv(
                'OPENAI_MODEL',
                'gpt-5.5'
            )
        }, 200

    except ValueError as e:

        return {
            'berhasil': False,
            'pesan': str(e)
        }, 400

    except Exception as e:

        db.session.rollback()

        print(
            'ERROR UJI AI DESKRIPSI RAPOR:',
            repr(e)
        )

        return {
            'berhasil': False,
            'pesan': 'Gagal membuat deskripsi menggunakan AI. '
                     'Periksa konfigurasi API dan log server.'
        }, 500


@input_nilai_guru_bp.route(
    '/guru/penugasan/<int:penugasan_id>/deskripsi-rapor/uji-otomatis/<int:siswa_id>',
    methods=['GET']
)
def uji_deskripsi_rapor_otomatis(penugasan_id, siswa_id):

    user, guru, tahun_aktif, response = (
        get_guru_penilaian_context()
    )

    if response:
        return response

    if not tahun_aktif:
        return {
            'berhasil': False,
            'pesan': 'Tahun pelajaran belum aktif.'
        }, 400

    penugasan = get_penugasan_valid(
        penugasan_id,
        guru,
        tahun_aktif
    )

    if not penugasan:
        return {
            'berhasil': False,
            'pesan': 'Penugasan tidak ditemukan atau bukan hak akses Anda.'
        }, 403

    try:

        # ---------------------------------------------
        # 1. KUMPULKAN DATA RAPOR
        # ---------------------------------------------

        data_rapor = kumpulkan_data_rapor_mapel(
            penugasan_id=penugasan.id,
            siswa_id=siswa_id
        )

        data_rapor.setdefault('identitas', {})[
            'pengaturan_mapel_kelas_id'
        ] = penugasan.id

        # ---------------------------------------------
        # 2. GENERATE DESKRIPSI OTOMATIS
        # ---------------------------------------------

        deskripsi = generate_deskripsi_otomatis(
            data_rapor
        )

        # ---------------------------------------------
        # 3. KIRIM HASIL PENGUJIAN
        # ---------------------------------------------

        return {
            'berhasil': True,
            'pesan': 'Deskripsi rapor otomatis berhasil dibuat.',
            'identitas': data_rapor.get('identitas'),
            'hasil_akhir': data_rapor.get('hasil_akhir'),
            'deskripsi': deskripsi
        }, 200

    except ValueError as e:

        return {
            'berhasil': False,
            'pesan': str(e)
        }, 400

    except Exception as e:

        db.session.rollback()

        print(
            'ERROR UJI DESKRIPSI OTOMATIS:',
            repr(e)
        )

        return {
            'berhasil': False,
            'pesan': 'Terjadi kesalahan saat membuat deskripsi otomatis.'
        }, 500
