from flask import (
    Blueprint, render_template, session, redirect,
    url_for, request, flash, current_app
)

from datetime import datetime
from zoneinfo import ZoneInfo
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from sqlalchemy import func, case

from models import (
    db, User, Guru, Siswa, TahunPelajaran,
    Ekstrakurikuler, JurnalEkskul,
    AbsensiJurnalEkskul, PenilaianKegiatan,
    RiwayatKelas,
    IndikatorPenilaianKegiatan,
    DetailPenilaianKegiatan
)


dashboard_ekskul_bp = Blueprint(
    'dashboard_ekskul',
    __name__,
    url_prefix='/dashboard-pembina'
)

# =========================================================
# KONSTANTA INDIKATOR PENILAIAN EKSTRAKURIKULER
# =========================================================

STANDAR_INDIKATOR_EKSKUL = [
    {
        'nama': 'Kehadiran',
        'bobot': Decimal('20.00'),
        'urutan': 1,
        'deskripsi': 'Konsistensi mengikuti kegiatan'
    },
    {
        'nama': 'Keaktifan',
        'bobot': Decimal('25.00'),
        'urutan': 2,
        'deskripsi': 'Partisipasi dan antusiasme'
    },
    {
        'nama': 'Kedisiplinan',
        'bobot': Decimal('20.00'),
        'urutan': 3,
        'deskripsi': 'Ketertiban dan kepatuhan terhadap aturan'
    },
    {
        'nama': 'Kerja Sama',
        'bobot': Decimal('15.00'),
        'urutan': 4,
        'deskripsi': 'Kemampuan bekerja dalam kelompok'
    },
    {
        'nama': 'Tanggung Jawab dan Keterampilan',
        'bobot': Decimal('20.00'),
        'urutan': 5,
        'deskripsi': (
            'Tanggung jawab serta penguasaan keterampilan kegiatan'
        )
    }
]


# =========================================================
# HELPER UMUM
# =========================================================

def _daftar_tugas_user():
    """Mengambil tugas tambahan dari session dalam bentuk list."""

    tugas = session.get('daftar_tugas', [])

    if isinstance(tugas, str):
        tugas = tugas.split(',')

    return [
        str(item).strip()
        for item in tugas
        if str(item).strip()
    ]


def _format_tanggal_indonesia(tanggal):
    hari = [
        'Senin', 'Selasa', 'Rabu', 'Kamis',
        'Jumat', 'Sabtu', 'Minggu'
    ]

    bulan = [
        'Januari', 'Februari', 'Maret', 'April',
        'Mei', 'Juni', 'Juli', 'Agustus',
        'September', 'Oktober', 'November', 'Desember'
    ]

    return (
        f"{hari[tanggal.weekday()]}, "
        f"{tanggal.day} {bulan[tanggal.month - 1]} "
        f"{tanggal.year}"
    )


def _format_tanggal_singkat(tanggal):
    bulan = [
        'Januari', 'Februari', 'Maret', 'April',
        'Mei', 'Juni', 'Juli', 'Agustus',
        'September', 'Oktober', 'November', 'Desember'
    ]

    return (
        f"{tanggal.day} "
        f"{bulan[tanggal.month - 1]} "
        f"{tanggal.year}"
    )


def _jumlah_peserta(daftar_ekskul):
    """Menghitung jumlah peserta unik dari seluruh ekskul binaan."""

    siswa_ids = set()

    for ekskul in daftar_ekskul:
        for siswa in ekskul.anggota:
            siswa_ids.add(siswa.id)

    return len(siswa_ids)


def _rekap_kehadiran_ekskul(daftar_id):
    """Rekap kehadiran berdasarkan catatan absensi per siswa."""

    if not daftar_id:
        return {
            'total': 0,
            'hadir': 0,
            'sakit': 0,
            'izin': 0,
            'alpha': 0,
            'persen': 0
        }

    status = func.lower(
        func.trim(AbsensiJurnalEkskul.status)
    )

    hasil = (
        db.session.query(
            func.count(AbsensiJurnalEkskul.id),
            func.sum(case((status == 'hadir', 1), else_=0)),
            func.sum(case((status == 'sakit', 1), else_=0)),
            func.sum(case((status == 'izin', 1), else_=0)),
            func.sum(case((status == 'alpha', 1), else_=0))
        )
        .join(
            JurnalEkskul,
            JurnalEkskul.id == AbsensiJurnalEkskul.jurnal_id
        )
        .filter(
            JurnalEkskul.ekskul_id.in_(daftar_id),
            status.in_(['hadir', 'sakit', 'izin', 'alpha'])
        )
        .first()
    )

    total = int(hasil[0] or 0)
    hadir = int(hasil[1] or 0)
    sakit = int(hasil[2] or 0)
    izin = int(hasil[3] or 0)
    alpha = int(hasil[4] or 0)

    return {
        'total': total,
        'hadir': hadir,
        'sakit': sakit,
        'izin': izin,
        'alpha': alpha,
        'persen': round(hadir / total * 100, 1) if total else 0
    }


def _statistik_kosong():
    return {
        'jumlah_ekskul': 0,
        'total_peserta': 0,
        'total_jurnal': 0,
        'total_jurnal_bulan': 0,
        'persen_kehadiran': 0,
        'total_penilaian': 0,
        'penilaian_draft': 0,
        'penilaian_selesai': 0
    }


def _render_dashboard(
    user,
    guru,
    sekarang,
    tahun_ajaran='Belum tersedia',
    semester='-',
    kode_tp=None,
    daftar_ekskul=None,
    statistik=None,
    hadir_ekskul=None,
    periode_tidak_tersedia=False
):
    """Render dashboard dengan struktur variabel yang konsisten."""

    return render_template(
        'sections/pembina/dashboard_ekskul.html',
        active_page='dashboard_ekskul',
        halaman_aktif='pembina_ekskul',
        user=user,
        guru=guru,
        nama_guru=guru.nama,
        tahun_ajaran=tahun_ajaran,
        semester=semester,
        kode_tahun_pelajaran=kode_tp,
        daftar_ekskul=daftar_ekskul or [],
        statistik=statistik or _statistik_kosong(),
        today_date=_format_tanggal_singkat(sekarang.date()),
        today_date_long=_format_tanggal_indonesia(sekarang.date()),

        hadir_ekskul=hadir_ekskul or {
            'total': 0,
            'hadir': 0,
            'sakit': 0,
            'izin': 0,
            'alpha': 0,
            'persen': 0
        },

        periode_tidak_tersedia=periode_tidak_tersedia
    )


# =========================================================
# DASHBOARD PEMBINA EKSTRAKURIKULER
# =========================================================

@dashboard_ekskul_bp.route('/')
def index():

    sekarang = datetime.now(ZoneInfo('Asia/Makassar'))

    # 1. Validasi login
    if not (
        session.get('logged_in')
        and session.get('sistem_mode') == 'sekolah'
        and session.get('user_id')
    ):
        return redirect(url_for('login.halaman_login'))

    user = db.session.get(User, session.get('user_id'))

    if not user or not user.aktif or not user.guru_id:
        return redirect(url_for('dashboard.index'))

    guru = db.session.get(Guru, user.guru_id)

    if not guru or guru.status != 'Aktif':
        return redirect(url_for('dashboard.index'))

    # 2. Validasi tugas Pembina Ekskul
    if 'Pembina Ekstrakurikuler' not in _daftar_tugas_user():
        return redirect(url_for('dashboard.index'))

    session['halaman_aktif'] = 'pembina_ekskul'

    # 3. Tahun pelajaran aktif
    tahun_aktif = TahunPelajaran.query.filter_by(
        aktif=True
    ).first()

    if not tahun_aktif:
        return _render_dashboard(
            user=user,
            guru=guru,
            sekarang=sekarang,
            statistik=_statistik_kosong(),
            periode_tidak_tersedia=True
        )

    kode_tp = tahun_aktif.kode

    nama_semester = (
        'Ganjil' if tahun_aktif.semester == 1 else 'Genap'
    )

    # 4. Ambil ekstrakurikuler yang dibina
    daftar_ekskul = (
        Ekstrakurikuler.query
        .filter_by(
            pembina_id=guru.id,
            tahun_pelajaran=kode_tp
        )
        .order_by(Ekstrakurikuler.nama.asc())
        .all()
    )

    id_ekskul = [item.id for item in daftar_ekskul]

    # 5. Statistik peserta
    total_peserta = _jumlah_peserta(daftar_ekskul)

    # 6. Statistik jurnal
    if id_ekskul:
        total_jurnal = (
            JurnalEkskul.query
            .filter(JurnalEkskul.ekskul_id.in_(id_ekskul))
            .count()
        )

        total_jurnal_bulan = (
            JurnalEkskul.query
            .filter(
                JurnalEkskul.ekskul_id.in_(id_ekskul),
                func.extract(
                    'month',
                    JurnalEkskul.tanggal_kegiatan
                ) == sekarang.month,
                func.extract(
                    'year',
                    JurnalEkskul.tanggal_kegiatan
                ) == sekarang.year
            )
            .count()
        )
    else:
        total_jurnal = 0
        total_jurnal_bulan = 0

    # 7. Statistik kehadiran
    hadir_ekskul = _rekap_kehadiran_ekskul(id_ekskul)

    # 8. Statistik penilaian
    if id_ekskul:
        query_penilaian = PenilaianKegiatan.query.filter(
            PenilaianKegiatan.tahun_pelajaran == kode_tp,
            PenilaianKegiatan.ekskul_id.in_(id_ekskul),
            PenilaianKegiatan.peminatan_id.is_(None)
        )

        total_penilaian = query_penilaian.count()

        penilaian_draft = query_penilaian.filter(
            func.lower(
                func.trim(PenilaianKegiatan.status)
            ) == 'draft'
        ).count()

        penilaian_selesai = query_penilaian.filter(
            func.lower(
                func.trim(PenilaianKegiatan.status)
            ) == 'disahkan'
        ).count()
    else:
        total_penilaian = 0
        penilaian_draft = 0
        penilaian_selesai = 0

    # 9. Statistik final
    statistik = {
        'jumlah_ekskul': len(daftar_ekskul),
        'total_peserta': total_peserta,
        'total_jurnal': total_jurnal,
        'total_jurnal_bulan': total_jurnal_bulan,
        'persen_kehadiran': hadir_ekskul['persen'],
        'total_penilaian': total_penilaian,
        'penilaian_draft': penilaian_draft,
        'penilaian_selesai': penilaian_selesai
    }

    # 10. Tampilkan dashboard
    return _render_dashboard(
        user=user,
        guru=guru,
        sekarang=sekarang,
        tahun_ajaran=tahun_aktif.nama,
        semester=nama_semester,
        kode_tp=kode_tp,
        daftar_ekskul=daftar_ekskul,
        statistik=statistik,
        hadir_ekskul=hadir_ekskul,
        periode_tidak_tersedia=False
    )


# =========================================================
# KEGIATAN BINAAN PEMBINA EKSTRAKURIKULER
# =========================================================

@dashboard_ekskul_bp.route('/kegiatan', methods=['GET'])
def kegiatan_binaan():

    if (
        not session.get('logged_in')
        or session.get('sistem_mode') != 'sekolah'
    ):
        return redirect(url_for('login.halaman_login'))

    user = db.session.get(User, session.get('user_id'))

    if not user or not user.aktif or not user.guru_id:
        return redirect(url_for('dashboard.index'))

    guru = db.session.get(Guru, user.guru_id)

    if not guru or guru.status != 'Aktif':
        return redirect(url_for('dashboard.index'))

    if 'Pembina Ekstrakurikuler' not in _daftar_tugas_user():
        return redirect(url_for('dashboard.index'))

    session['halaman_aktif'] = 'pembina_ekskul'

    tahun_aktif = TahunPelajaran.query.filter_by(
        aktif=True
    ).first()

    daftar_ekskul = []

    if tahun_aktif:
        daftar_ekskul = (
            Ekstrakurikuler.query
            .filter_by(
                pembina_id=guru.id,
                tahun_pelajaran=tahun_aktif.kode
            )
            .order_by(Ekstrakurikuler.nama.asc())
            .all()
        )

    return render_template(
        'sections/pembina/kegiatan_binaan.html',
        active_page='kegiatan_binaan',
        halaman_aktif='pembina_ekskul',

        user=user,
        guru=guru,
        nama_guru=guru.nama,

        tahun_ajaran=tahun_aktif.nama if tahun_aktif else None,
        kode_tahun_pelajaran=(
            tahun_aktif.kode if tahun_aktif else None
        ),
        semester=(
            'Ganjil' if tahun_aktif.semester == 1 else 'Genap'
        ) if tahun_aktif else None,

        daftar_ekskul=daftar_ekskul,
        total_ekskul=len(daftar_ekskul),
        total_peserta=_jumlah_peserta(daftar_ekskul),
        periode_tidak_tersedia=not bool(tahun_aktif)
    )


# =========================================================
# DETAIL KEGIATAN EKSTRAKURIKULER
# =========================================================

@dashboard_ekskul_bp.route(
    '/kegiatan/<int:ekskul_id>',
    methods=['GET']
)
def detail_kegiatan(ekskul_id):

    if (
        not session.get('logged_in')
        or session.get('sistem_mode') != 'sekolah'
    ):
        return redirect(url_for('login.halaman_login'))

    user = db.session.get(User, session.get('user_id'))

    if not user or not user.aktif or not user.guru_id:
        return redirect(url_for('dashboard.index'))

    guru = db.session.get(Guru, user.guru_id)

    if not guru or guru.status != 'Aktif':
        return redirect(url_for('dashboard.index'))

    if 'Pembina Ekstrakurikuler' not in _daftar_tugas_user():
        return redirect(url_for('dashboard.index'))

    session['halaman_aktif'] = 'pembina_ekskul'

    tahun_aktif = TahunPelajaran.query.filter_by(
        aktif=True
    ).first()

    if not tahun_aktif:
        return redirect(
            url_for('dashboard_ekskul.kegiatan_binaan')
        )

    ekskul = Ekstrakurikuler.query.filter_by(
        id=ekskul_id,
        pembina_id=guru.id,
        tahun_pelajaran=tahun_aktif.kode
    ).first_or_404()

    # Data peserta
    total_peserta = len(ekskul.anggota)

    # Data jurnal
    total_jurnal = JurnalEkskul.query.filter_by(
        ekskul_id=ekskul.id
    ).count()

    jurnal_terbaru = (
        JurnalEkskul.query
        .filter_by(ekskul_id=ekskul.id)
        .order_by(
            JurnalEkskul.tanggal_kegiatan.desc(),
            JurnalEkskul.id.desc()
        )
        .limit(5)
        .all()
    )

    # Rekap absensi
    hasil_absensi = (
        db.session.query(
            func.lower(func.trim(AbsensiJurnalEkskul.status)),
            func.count(AbsensiJurnalEkskul.id)
        )
        .join(
            JurnalEkskul,
            JurnalEkskul.id == AbsensiJurnalEkskul.jurnal_id
        )
        .filter(JurnalEkskul.ekskul_id == ekskul.id)
        .group_by(
            func.lower(func.trim(AbsensiJurnalEkskul.status))
        )
        .all()
    )

    rekap_absensi = {
        'hadir': 0,
        'sakit': 0,
        'izin': 0,
        'alpha': 0
    }

    for status, jumlah in hasil_absensi:
        if status in rekap_absensi:
            rekap_absensi[status] = jumlah

    total_absensi = sum(rekap_absensi.values())

    persentase_hadir = (
        round(
            rekap_absensi['hadir'] / total_absensi * 100,
            1
        )
        if total_absensi else 0
    )

    # Data penilaian
    query_penilaian = PenilaianKegiatan.query.filter_by(
        ekskul_id=ekskul.id,
        peminatan_id=None,
        tahun_pelajaran=tahun_aktif.kode
    )

    total_penilaian = query_penilaian.count()

    penilaian_draft = query_penilaian.filter(
        func.lower(
            func.trim(PenilaianKegiatan.status)
        ) == 'draft'
    ).count()

    penilaian_disahkan = query_penilaian.filter(
        func.lower(
            func.trim(PenilaianKegiatan.status)
        ) == 'disahkan'
    ).count()

    return render_template(
        'sections/pembina/detail_kegiatan.html',

        active_page='detail_kegiatan',
        halaman_aktif='pembina_ekskul',

        user=user,
        guru=guru,
        nama_guru=guru.nama,

        ekskul=ekskul,

        tahun_ajaran=tahun_aktif.nama,
        kode_tahun_pelajaran=tahun_aktif.kode,
        semester=(
            'Ganjil' if tahun_aktif.semester == 1 else 'Genap'
        ),

        total_peserta=total_peserta,
        total_jurnal=total_jurnal,
        jurnal_terbaru=jurnal_terbaru,

        rekap_absensi=rekap_absensi,
        total_absensi=total_absensi,
        persentase_hadir=persentase_hadir,

        total_penilaian=total_penilaian,
        penilaian_draft=penilaian_draft,
        penilaian_disahkan=penilaian_disahkan
    )


# =========================================================
# ANGGOTA KEGIATAN
# =========================================================

@dashboard_ekskul_bp.route(
    '/kegiatan/<int:ekskul_id>/anggota',
    methods=['GET']
)
def anggota_kegiatan(ekskul_id):

    # 1. Validasi session
    if (
        not session.get('logged_in')
        or session.get('sistem_mode') != 'sekolah'
    ):
        return redirect(url_for('login.halaman_login'))

    user = db.session.get(User, session.get('user_id'))

    if not user or not user.aktif or not user.guru_id:
        return redirect(url_for('dashboard.index'))

    guru = db.session.get(Guru, user.guru_id)

    if not guru or guru.status != 'Aktif':
        return redirect(url_for('dashboard.index'))

    if 'Pembina Ekstrakurikuler' not in _daftar_tugas_user():
        return redirect(url_for('dashboard.index'))

    session['halaman_aktif'] = 'pembina_ekskul'

    # 2. Tahun pelajaran aktif
    tahun_aktif = TahunPelajaran.query.filter_by(
        aktif=True
    ).first()

    if not tahun_aktif:
        flash(
            'Tahun pelajaran aktif belum tersedia.',
            'warning'
        )
        return redirect(
            url_for('dashboard_ekskul.kegiatan_binaan')
        )

    # 3. Validasi kepemilikan ekskul
    ekskul = Ekstrakurikuler.query.filter_by(
        id=ekskul_id,
        pembina_id=guru.id,
        tahun_pelajaran=tahun_aktif.kode
    ).first_or_404()

    # 4. Ambil anggota
    daftar_anggota = []

    anggota = sorted(
        ekskul.anggota,
        key=lambda siswa: (siswa.nama or '').lower()
    )

    for siswa in anggota:

        riwayat = RiwayatKelas.query.filter_by(
            siswa_id=siswa.id,
            tahun_pelajaran=ekskul.tahun_pelajaran
        ).first()

        if riwayat and riwayat.kelas:
            nama_kelas = riwayat.kelas.nama_kelas
            nama_rombel = (
                getattr(riwayat.kelas, 'rombel', '-') or '-'
            )
        else:
            nama_kelas = '-'
            nama_rombel = '-'

        daftar_anggota.append({
            'id': siswa.id,
            'nisn': siswa.nisn or '-',
            'nama': siswa.nama,
            'kelas': nama_kelas,
            'rombel': nama_rombel
        })

    # 5. Statistik anggota
    rekap_kelas = {}

    for siswa in daftar_anggota:
        kelas = siswa['kelas']
        rekap_kelas[kelas] = rekap_kelas.get(kelas, 0) + 1

    total_anggota = len(daftar_anggota)
    total_kelas = len(rekap_kelas)

    # 6. Context
    context = {
        'user': user,
        'guru': guru,
        'nama_guru': guru.nama,
        'ekskul': ekskul,
        'tahun_ajaran': tahun_aktif.nama,
        'semester': (
            'Ganjil' if tahun_aktif.semester == 1 else 'Genap'
        ),
        'kode_tahun_pelajaran': tahun_aktif.kode,
        'daftar_anggota': daftar_anggota,
        'total_anggota': total_anggota,
        'rekap_kelas': rekap_kelas,
        'total_kelas': total_kelas
    }

    # 7. AJAX
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return render_template(
            'sections/pembina/anggota_kegiatan.html',
            active_page='anggota_kegiatan',
            halaman_aktif='pembina_ekskul',
            **context
        )

    # 8. Akses langsung
    return redirect(
        url_for(
            'dashboard_ekskul.detail_kegiatan',
            ekskul_id=ekskul.id
        )
    )


# =========================================================
# HELPER PENILAIAN EKSTRAKURIKULER
# =========================================================

def pastikan_indikator_ekskul(ekskul_id):
    """
    Memastikan lima indikator standar tersedia.

    Indikator lama yang bukan standar dinonaktifkan,
    bukan dihapus.
    """

    indikator_lama = IndikatorPenilaianKegiatan.query.filter_by(
        ekskul_id=ekskul_id,
        peminatan_id=None
    ).all()

    nama_standar = {
        item['nama'].strip().casefold()
        for item in STANDAR_INDIKATOR_EKSKUL
    }

    indikator_tersedia = {
        (item.nama_indikator or '').strip().casefold(): item
        for item in indikator_lama
    }

    daftar_indikator = []

    for standar in STANDAR_INDIKATOR_EKSKUL:

        nama = standar['nama']
        kunci = nama.strip().casefold()

        indikator = indikator_tersedia.get(kunci)

        if indikator is None:
            indikator = IndikatorPenilaianKegiatan(
                ekskul_id=ekskul_id,
                peminatan_id=None,
                nama_indikator=nama,
                bobot=standar['bobot'],
                urutan=standar['urutan'],
                aktif=True
            )

            db.session.add(indikator)

        else:
            indikator.nama_indikator = nama
            indikator.bobot = standar['bobot']
            indikator.urutan = standar['urutan']
            indikator.aktif = True

        daftar_indikator.append(indikator)

    # Nonaktifkan indikator lama yang bukan standar.
    for indikator in indikator_lama:

        nama_lama = (
            indikator.nama_indikator or ''
        ).strip().casefold()

        if nama_lama not in nama_standar:
            indikator.aktif = False

    db.session.flush()

    return daftar_indikator


def _indikator_ekskul(ekskul_id):
    return (
        IndikatorPenilaianKegiatan.query
        .filter_by(
            ekskul_id=ekskul_id,
            peminatan_id=None,
            aktif=True
        )
        .order_by(
            IndikatorPenilaianKegiatan.urutan.asc(),
            IndikatorPenilaianKegiatan.id.asc()
        )
        .all()
    )


def _total_bobot_indikator(daftar_indikator):
    return sum(
        (
            Decimal(str(item.bobot or 0))
            for item in daftar_indikator
            if item.aktif
        ),
        Decimal('0.00')
    )


def _anggota_ekskul_urut(ekskul):
    return sorted(
        ekskul.anggota,
        key=lambda siswa: (
            (siswa.nama or '').strip().lower()
        )
    )


def _predikat_ekskul(nilai):

    if nilai is None:
        return '-'

    nilai = Decimal(str(nilai))

    if nilai < Decimal('60'):
        return 'Perlu Pendampingan'

    if nilai < Decimal('70'):
        return 'Mulai Berkembang'

    if nilai < Decimal('80'):
        return 'Cukup Berkembang'

    if nilai < Decimal('90'):
        return 'Berkembang Sesuai Harapan'

    return 'Sangat Cakap/Mahir'



def _deskripsi_otomatis_ekskul(nilai_akhir, detail_nilai):
    """
    Menghasilkan deskripsi penilaian ekstrakurikuler yang ringkas,
    alami, dan sesuai gaya bahasa rapor.

    Kehadiran tetap diperhitungkan dalam nilai akhir, tetapi
    tidak ditampilkan dalam narasi.
    """

    nilai_akhir = Decimal(str(nilai_akhir or 0))

    # Indikator yang dinilai dalam narasi.
    # Kehadiran sengaja tidak dimasukkan.
    indikator = {
        'keaktifan': {
            'positif': 'antusias dalam mengikuti kegiatan',
            'pengembangan': 'keaktifan dan partisipasi'
        },
        'kedisiplinan': {
            'positif': 'disiplin dalam menaati aturan',
            'pengembangan': 'kedisiplinan'
        },
        'kerja sama': {
            'positif': 'mampu bekerja sama dalam kelompok',
            'pengembangan': 'kemampuan bekerja sama'
        },
        'tanggung jawab dan keterampilan': {
            'positif': 'bertanggung jawab dalam melaksanakan tugas',
            'pengembangan': 'tanggung jawab dan keterampilan'
        }
    }

    capaian = []
    perlu_ditingkatkan = []
    perlu_pendampingan = []

    for detail in detail_nilai:
        if detail.nilai is None:
            continue

        nama = (detail.nama_indikator or '').strip().lower()
        nilai = Decimal(str(detail.nilai))

        # Abaikan kehadiran dalam penyusunan deskripsi.
        if 'kehadiran' in nama:
            continue

        konfigurasi = None

        for kunci, data in indikator.items():
            if kunci in nama:
                konfigurasi = data
                break

        if not konfigurasi:
            continue

        if nilai >= Decimal('80'):
            capaian.append(konfigurasi['positif'])

        elif nilai >= Decimal('70'):
            perlu_ditingkatkan.append(
                konfigurasi['pengembangan']
            )

        else:
            perlu_pendampingan.append(
                konfigurasi['pengembangan']
            )

    def gabungkan_daftar(daftar):
        daftar = list(dict.fromkeys(daftar))

        if len(daftar) == 0:
            return ''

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

    # Kalimat capaian.
    if capaian:
        kalimat.append(
            'Peserta didik menunjukkan '
            + gabungkan_daftar(capaian)
            + '.'
        )

    # Gabungkan aspek yang perlu dikembangkan dan pendampingan.
    aspek_pengembangan = list(dict.fromkeys(
        perlu_ditingkatkan + perlu_pendampingan
    ))

    if aspek_pengembangan:
        daftar = gabungkan_daftar(aspek_pengembangan)

        if perlu_pendampingan:
            kalimat.append(
                'Peserta didik masih memerlukan pendampingan '
                f'untuk meningkatkan {daftar} dalam kegiatan.'
            )
        else:
            kalimat.append(
                f'Kemampuan {daftar} masih perlu dikembangkan '
                'melalui latihan dan pembiasaan.'
            )

    # Jika seluruh indikator belum memiliki nilai.
    if not kalimat:
        return (
            'Penilaian kegiatan ekstrakurikuler belum '
            'memiliki data yang cukup untuk menyusun deskripsi.'
        )

    return ' '.join(kalimat)

def _validasi_pembina_ekskul(ekskul_id):
    """
    Memastikan akun adalah Pembina Ekskul yang berhak
    mengelola ekstrakurikuler tersebut pada periode aktif.
    """

    if not (
        session.get('logged_in')
        and session.get('sistem_mode') == 'sekolah'
        and session.get('user_id')
    ):
        return None, None, None, redirect(
            url_for('login.halaman_login')
        )

    user = db.session.get(User, session.get('user_id'))

    if not user or not user.aktif or not user.guru_id:
        return None, None, None, redirect(
            url_for('dashboard.index')
        )

    guru = db.session.get(Guru, user.guru_id)

    if not guru or guru.status != 'Aktif':
        return None, None, None, redirect(
            url_for('dashboard.index')
        )

    if 'Pembina Ekstrakurikuler' not in _daftar_tugas_user():
        return None, None, None, redirect(
            url_for('dashboard.index')
        )

    session['halaman_aktif'] = 'pembina_ekskul'

    tahun_aktif = TahunPelajaran.query.filter_by(
        aktif=True
    ).first()

    if not tahun_aktif:
        flash(
            'Tahun pelajaran aktif belum tersedia.',
            'warning'
        )

        return None, None, None, redirect(
            url_for('dashboard_ekskul.kegiatan_binaan')
        )

    ekskul = Ekstrakurikuler.query.filter_by(
        id=ekskul_id,
        pembina_id=guru.id,
        tahun_pelajaran=tahun_aktif.kode
    ).first_or_404()

    return user, guru, ekskul, None


def _redirect_penilaian_ekskul(ekskul_id):
    return redirect(
        url_for(
            'dashboard_ekskul.detail_kegiatan',
            ekskul_id=ekskul_id
        ) + '?tab=penilaian_ekskul'
    )


# =========================================================
# HALAMAN PENILAIAN EKSTRAKURIKULER
# =========================================================

@dashboard_ekskul_bp.route(
    '/kegiatan/<int:ekskul_id>/penilaian',
    methods=['GET']
)
def penilaian_ekskul(ekskul_id):

    user, guru, ekskul, error = _validasi_pembina_ekskul(
        ekskul_id
    )

    if error:
        return error

    tahun_aktif = TahunPelajaran.query.filter_by(
        aktif=True
    ).first()

    # Pastikan lima indikator standar tersedia.
    indikator_aktif = pastikan_indikator_ekskul(
        ekskul.id
    )

    db.session.commit()

    total_bobot = _total_bobot_indikator(
        indikator_aktif
    )

    bobot_valid = (
        len(indikator_aktif) == 5
        and total_bobot == Decimal('100.00')
    )

    anggota = _anggota_ekskul_urut(ekskul)

    daftar_penilaian = (
        PenilaianKegiatan.query
        .filter_by(
            ekskul_id=ekskul.id,
            peminatan_id=None,
            tahun_pelajaran=tahun_aktif.kode
        )
        .all()
    )

    penilaian_per_siswa = {
        item.siswa_id: item
        for item in daftar_penilaian
    }

    data_siswa = []

    for siswa in anggota:

        penilaian = penilaian_per_siswa.get(siswa.id)

        nilai_indikator = {}

        if penilaian:
            for detail in penilaian.detail_nilai:

                if detail.indikator_id:
                    nilai_indikator[detail.indikator_id] = (
                        float(detail.nilai)
                        if detail.nilai is not None
                        else None
                    )

        data_siswa.append({
            'siswa': siswa,
            'penilaian': penilaian,
            'nilai_indikator': nilai_indikator,
            'nilai_akhir': (
                float(penilaian.nilai_akhir)
                if (
                    penilaian
                    and penilaian.nilai_akhir is not None
                )
                else None
            ),
            'predikat': (
                _predikat_ekskul(penilaian.nilai_akhir)
                if (
                    penilaian
                    and penilaian.nilai_akhir is not None
                )
                else '-'
            )
        })

    jumlah_sudah_dinilai = sum(
        1 for item in daftar_penilaian
        if (item.status or '').strip().lower() == 'disahkan'
    )

    context = {
        'user': user,
        'guru': guru,
        'nama_guru': guru.nama,
        'ekskul': ekskul,

        'tahun_ajaran': tahun_aktif.nama,
        'semester': (
            'Ganjil' if tahun_aktif.semester == 1 else 'Genap'
        ),
        'kode_tahun_pelajaran': tahun_aktif.kode,

        'daftar_indikator': indikator_aktif,
        'indikator_aktif': indikator_aktif,

        'standar_indikator': STANDAR_INDIKATOR_EKSKUL,

        'keterangan_indikator': {
            item['nama']: item['deskripsi']
            for item in STANDAR_INDIKATOR_EKSKUL
        },

        'total_bobot': total_bobot,
        'bobot_valid': bobot_valid,

        # Tidak ada penguncian meskipun sudah disahkan.
        'sudah_ditetapkan': False,

        'data_siswa': data_siswa,
        'total_anggota': len(anggota),
        'jumlah_sudah_dinilai': jumlah_sudah_dinilai
    }

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return render_template(
            'sections/pembina/penilaian_ekskul.html',
            active_page='penilaian_ekskul',
            **context
        )

    return _redirect_penilaian_ekskul(ekskul.id)


# =========================================================
# SIMPAN DAN TETAPKAN NILAI EKSTRAKURIKULER
# =========================================================

# =========================================================
# SIMPAN PROGRES DAN TETAPKAN NILAI EKSTRAKURIKULER
# =========================================================

@dashboard_ekskul_bp.route(
    '/kegiatan/<int:ekskul_id>/penilaian/tetapkan',
    methods=['POST']
)
def tetapkan_penilaian_ekskul(ekskul_id):

    user, guru, ekskul, error = _validasi_pembina_ekskul(
        ekskul_id
    )

    if error:
        return error

    kode_tp = ekskul.tahun_pelajaran

    try:
        # -------------------------------------------------
        # 1. PASTIKAN INDIKATOR STANDAR VALID
        # -------------------------------------------------

        indikator = pastikan_indikator_ekskul(ekskul.id)

        total_bobot = _total_bobot_indikator(indikator)

        if (
            len(indikator) != 5
            or total_bobot != Decimal('100.00')
        ):
            raise ValueError(
                'Standar indikator penilaian belum valid.'
            )

        anggota = _anggota_ekskul_urut(ekskul)

        if not anggota:
            raise ValueError(
                'Belum ada anggota ekstrakurikuler yang dapat dinilai.'
            )

        # -------------------------------------------------
        # 2. SIAPKAN STATISTIK PENYIMPANAN
        # -------------------------------------------------

        jumlah_disimpan = 0
        jumlah_ditetapkan = 0
        jumlah_draft = 0
        jumlah_dilewati = 0

        # -------------------------------------------------
        # 3. PROSES SETIAP SISWA SECARA INDEPENDEN
        # -------------------------------------------------

        for siswa in anggota:

            penilaian = PenilaianKegiatan.query.filter_by(
                siswa_id=siswa.id,
                ekskul_id=ekskul.id,
                peminatan_id=None,
                tahun_pelajaran=kode_tp
            ).first()

            # Detail lama digunakan untuk mempertahankan nilai
            # jika suatu field tidak dikirim oleh form.
            detail_lama = {}

            if penilaian:
                detail_lama = {
                    detail.indikator_id: detail
                    for detail in penilaian.detail_nilai
                    if detail.indikator_id is not None
                }

            nilai_indikator = {}

            # ---------------------------------------------
            # 4. BACA DAN VALIDASI NILAI SISWA
            # ---------------------------------------------

            for item in indikator:

                field_name = f'nilai_{siswa.id}_{item.id}'

                if field_name in request.form:

                    nilai_raw = (
                        request.form.get(field_name) or ''
                    ).strip()

                    if not nilai_raw:
                        nilai = None
                    else:
                        try:
                            nilai = Decimal(
                                nilai_raw.replace(',', '.')
                            )
                        except (InvalidOperation, ValueError):
                            raise ValueError(
                                f'Nilai {item.nama_indikator} '
                                f'untuk {siswa.nama} tidak valid.'
                            )

                        if (
                            not nilai.is_finite()
                            or nilai < Decimal('0')
                            or nilai > Decimal('100')
                        ):
                            raise ValueError(
                                f'Nilai {item.nama_indikator} '
                                f'untuk {siswa.nama} harus '
                                'antara 0 sampai 100.'
                            )

                        nilai = nilai.quantize(
                            Decimal('0.01'),
                            rounding=ROUND_HALF_UP
                        )

                else:
                    # Jika field tidak dikirim, pertahankan nilai lama.
                    detail_sebelumnya = detail_lama.get(item.id)

                    nilai = (
                        Decimal(str(detail_sebelumnya.nilai))
                        if (
                            detail_sebelumnya
                            and detail_sebelumnya.nilai is not None
                        )
                        else None
                    )

                nilai_indikator[item.id] = nilai

            # ---------------------------------------------
            # 5. PERIKSA APAKAH SISWA MEMILIKI NILAI
            # ---------------------------------------------

            ada_nilai = any(
                nilai is not None
                for nilai in nilai_indikator.values()
            )

            # Siswa yang belum pernah dinilai dan seluruh
            # kolomnya kosong tidak perlu dibuatkan record.
            if not penilaian and not ada_nilai:
                jumlah_dilewati += 1
                continue

            # ---------------------------------------------
            # 6. BUAT RECORD JIKA BELUM ADA
            # ---------------------------------------------

            if not penilaian:

                penilaian = PenilaianKegiatan(
                    siswa_id=siswa.id,
                    ekskul_id=ekskul.id,
                    peminatan_id=None,
                    tahun_pelajaran=kode_tp,
                    dibuat_oleh=user.id,
                    status='draft'
                )

                db.session.add(penilaian)
                db.session.flush()

            # ---------------------------------------------
            # 7. PERBARUI DETAIL PENILAIAN
            # ---------------------------------------------

            id_indikator_aktif = {
                item.id for item in indikator
            }

            # Hapus detail yang tidak lagi termasuk
            # indikator standar aktif.
            for detail in list(penilaian.detail_nilai):

                if detail.indikator_id not in id_indikator_aktif:
                    penilaian.detail_nilai.remove(detail)

            detail_baru = []

            for item in indikator:

                detail = detail_lama.get(item.id)

                if detail is None:
                    detail = DetailPenilaianKegiatan(
                        penilaian_id=penilaian.id,
                        indikator_id=item.id
                    )

                # Simpan snapshot indikator.
                detail.nama_indikator = item.nama_indikator
                detail.bobot = item.bobot
                detail.nilai = nilai_indikator[item.id]
                detail.urutan = item.urutan

                detail_baru.append(detail)

            db.session.add_all(detail_baru)
            db.session.flush()

            # ---------------------------------------------
            # 8. TENTUKAN STATUS SISWA
            # ---------------------------------------------

            semua_lengkap = all(
                nilai_indikator[item.id] is not None
                for item in indikator
            )

            jumlah_disimpan += 1

            if semua_lengkap:

                # Hitung nilai akhir berdasarkan bobot.
                nilai_akhir = sum(
                    (
                        nilai_indikator[item.id]
                        * Decimal(str(item.bobot))
                        / Decimal('100')
                    )
                    for item in indikator
                ).quantize(
                    Decimal('0.01'),
                    rounding=ROUND_HALF_UP
                )

                penilaian.nilai_akhir = nilai_akhir
                penilaian.status = 'disahkan'
                penilaian.disahkan_oleh = user.id
                penilaian.disahkan_pada = datetime.utcnow()

                penilaian.deskripsi = (
                    _deskripsi_otomatis_ekskul(
                        nilai_akhir,
                        detail_baru
                    )
                )

                jumlah_ditetapkan += 1

            else:

                # Nilai parsial tetap tersimpan sebagai draft.
                penilaian.nilai_akhir = None
                penilaian.status = 'draft'
                penilaian.disahkan_oleh = None
                penilaian.disahkan_pada = None
                penilaian.deskripsi = None

                jumlah_draft += 1

        # -------------------------------------------------
        # 9. SIMPAN SELURUH PERUBAHAN
        # -------------------------------------------------

        db.session.commit()

        # -------------------------------------------------
        # 10. PESAN HASIL PENYIMPANAN
        # -------------------------------------------------

        if jumlah_disimpan == 0:

            flash(
                'Belum ada nilai yang diisi. '
                'Silakan isi nilai terlebih dahulu sebelum menyimpan.',
                'info'
            )

        else:

            pesan = (
                f'{jumlah_disimpan} data siswa berhasil disimpan. '
                f'{jumlah_ditetapkan} siswa telah ditetapkan.'
            )

            if jumlah_draft:
                pesan += (
                    f' {jumlah_draft} siswa masih dalam progres '
                    'dan dapat dilanjutkan nanti.'
                )

            if jumlah_dilewati:
                pesan += (
                    f' {jumlah_dilewati} siswa belum diisi '
                    'dan belum dibuatkan data penilaian.'
                )

            flash(pesan, 'success')

    except ValueError as exc:

        db.session.rollback()
        flash(str(exc), 'warning')

    except Exception:

        db.session.rollback()

        current_app.logger.exception(
            'Gagal menyimpan penilaian ekstrakurikuler.'
        )

        flash(
            'Terjadi kesalahan saat menyimpan penilaian. '
            'Periksa kembali data dan coba lagi.',
            'danger'
        )

    return _redirect_penilaian_ekskul(ekskul.id)

# =========================================================
# REKAP PENILAIAN EKSTRAKURIKULER
# =========================================================

@dashboard_ekskul_bp.route(
    '/kegiatan/<int:ekskul_id>/rekap-penilaian',
    methods=['GET']
)
def rekap_penilaian_ekskul(ekskul_id):

    user, guru, ekskul, error = _validasi_pembina_ekskul(
        ekskul_id
    )

    if error:
        return error

    tahun_aktif = TahunPelajaran.query.filter_by(
        aktif=True
    ).first()

    anggota = _anggota_ekskul_urut(ekskul)

    daftar_penilaian = (
        PenilaianKegiatan.query
        .filter_by(
            ekskul_id=ekskul.id,
            peminatan_id=None,
            tahun_pelajaran=tahun_aktif.kode
        )
        .all()
    )

    penilaian_per_siswa = {
        item.siswa_id: item
        for item in daftar_penilaian
    }

    daftar_rekap = []

    for nomor, siswa in enumerate(anggota, start=1):

        item = penilaian_per_siswa.get(siswa.id)

        nilai_akhir = (
            float(item.nilai_akhir)
            if item and item.nilai_akhir is not None
            else None
        )

        status = (
            (item.status or '').strip().lower()
            if item else 'belum'
        )

        daftar_rekap.append({
            'nomor': nomor,
            'siswa': siswa,
            'penilaian': item,
            'nilai_akhir': nilai_akhir,
            'predikat': (
                _predikat_ekskul(nilai_akhir)
                if nilai_akhir is not None
                else 'Belum Dinilai'
            ),
            'status': status,
            'deskripsi': (
                item.deskripsi if item else None
            )
        })

    jumlah_ditetapkan = sum(
        1 for item in daftar_rekap
        if item['status'] == 'disahkan'
    )

    nilai_tersedia = [
        item['nilai_akhir']
        for item in daftar_rekap
        if item['nilai_akhir'] is not None
    ]

    rata_rata = (
        round(
            sum(nilai_tersedia) / len(nilai_tersedia),
            2
        )
        if nilai_tersedia else 0
    )

    context = {
        'user': user,
        'guru': guru,
        'nama_guru': guru.nama,
        'ekskul': ekskul,

        'tahun_ajaran': tahun_aktif.nama,
        'semester': (
            'Ganjil' if tahun_aktif.semester == 1 else 'Genap'
        ),
        'kode_tahun_pelajaran': tahun_aktif.kode,

        'daftar_rekap': daftar_rekap,
        'total_anggota': len(anggota),
        'jumlah_ditetapkan': jumlah_ditetapkan,
        'jumlah_belum_dinilai': (
            len(anggota) - jumlah_ditetapkan
        ),
        'rata_rata': rata_rata
    }

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return render_template(
            'sections/pembina/rekap_penilaian_ekskul.html',
            active_page='rekap_penilaian_ekskul',
            **context
        )

    return redirect(
        url_for(
            'dashboard_ekskul.detail_kegiatan',
            ekskul_id=ekskul.id
        )
    )