from flask import (
    Blueprint, render_template, session, redirect,
    url_for, request, flash, current_app
)

from datetime import datetime
from zoneinfo import ZoneInfo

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

PREDIKAT_INDIKATOR_EKSKUL = [
    'Berkembang Sangat Baik',
    'Berkembang Sesuai Harapan',
    'Mulai Berkembang',
    'Perlu Bimbingan'
]

PREDIKAT_AKHIR_EKSKUL = PREDIKAT_INDIKATOR_EKSKUL.copy()


STANDAR_INDIKATOR_EKSKUL = [
    {
        'nama': 'Kehadiran',
        'bobot': 0,
        'urutan': 1,
        'deskripsi': 'Konsistensi mengikuti kegiatan'
    },
    {
        'nama': 'Keaktifan',
        'bobot': 0,
        'urutan': 2,
        'deskripsi': 'Partisipasi dan antusiasme dalam kegiatan'
    },
    {
        'nama': 'Kedisiplinan',
        'bobot': 0,
        'urutan': 3,
        'deskripsi': 'Ketertiban dan kepatuhan terhadap aturan'
    },
    {
        'nama': 'Tanggung Jawab',
        'bobot': 0,
        'urutan': 4,
        'deskripsi': 'Kesungguhan dalam melaksanakan tugas'
    },
    {
        'nama': 'Keterampilan',
        'bobot': 0,
        'urutan': 5,
        'deskripsi': 'Kemampuan dan perkembangan keterampilan sesuai kegiatan'
    }
]

def pastikan_indikator_ekskul(ekskul_id):
    """
    Memastikan lima indikator standar tersedia.

    Indikator lama dinonaktifkan apabila tidak termasuk
    standar terbaru. Data indikator lama tidak dihapus.
    """

    indikator_lama = (
        IndikatorPenilaianKegiatan.query
        .filter_by(
            ekskul_id=ekskul_id,
            peminatan_id=None
        )
        .all()
    )

    indikator_tersedia = {
        (item.nama_indikator or '').strip().casefold(): item
        for item in indikator_lama
    }

    nama_standar = {
        item['nama'].strip().casefold()
        for item in STANDAR_INDIKATOR_EKSKUL
    }

    # Nonaktifkan seluruh indikator terlebih dahulu.
    for item in indikator_lama:
        item.aktif = False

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
                bobot=0,
                urutan=standar['urutan'],
                aktif=True
            )
            db.session.add(indikator)

        else:
            indikator.aktif = True
            indikator.urutan = standar['urutan']

            # Bobot tidak digunakan lagi untuk penilaian ekskul.
            indikator.bobot = 0

        daftar_indikator.append(indikator)

    # Pastikan indikator lama di luar standar tetap nonaktif.
    for item in indikator_lama:
        nama_lama = (
            (item.nama_indikator or '').strip().casefold()
        )

        if nama_lama not in nama_standar:
            item.aktif = False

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


def _anggota_ekskul_urut(ekskul):
    return sorted(
        ekskul.anggota,
        key=lambda siswa: (
            (siswa.nama or '').strip().lower()
        )
    )


def _predikat_valid_ekskul(predikat):
    """Memastikan predikat termasuk pilihan resmi sekolah."""

    if not predikat:
        return False

    return predikat.strip() in PREDIKAT_INDIKATOR_EKSKUL


def _deskripsi_otomatis_ekskul(detail_nilai):
    """
    Membuat deskripsi rapor berdasarkan predikat indikator.

    Kehadiran sengaja tidak dimasukkan dalam narasi.
    Kalimat dibuat ringkas dan menghindari pengulangan kata.
    """

    konfigurasi = {
        'keaktifan': {
            'positif': 'aktif dan antusias dalam mengikuti kegiatan',
            'pengembangan': 'keaktifan dan partisipasi'
        },
        'kedisiplinan': {
            'positif': 'disiplin dan tertib dalam mengikuti kegiatan',
            'pengembangan': 'kedisiplinan'
        },
        'tanggung jawab': {
            'positif': 'bertanggung jawab dalam melaksanakan tugas',
            'pengembangan': 'tanggung jawab'
        },
        'keterampilan': {
            'positif': 'terampil dalam melaksanakan kegiatan',
            'pengembangan': 'keterampilan'
        }
    }

    capaian = []
    pengembangan = []
    perlu_bimbingan = []

    for detail in detail_nilai:

        nama = (
            (detail.nama_indikator or '').strip().casefold()
        )

        # Kehadiran tidak dimasukkan ke deskripsi.
        if nama == 'kehadiran':
            continue

        data = konfigurasi.get(nama)

        if not data:
            continue

        predikat = (detail.predikat or '').strip()

        if predikat in (
            'Berkembang Sangat Baik',
            'Berkembang Sesuai Harapan'
        ):
            capaian.append(data['positif'])

        elif predikat == 'Mulai Berkembang':
            pengembangan.append(data['pengembangan'])

        elif predikat == 'Perlu Bimbingan':
            perlu_bimbingan.append(data['pengembangan'])

    def gabungkan(daftar):
        daftar = list(dict.fromkeys(daftar))

        if not daftar:
            return ''

        if len(daftar) == 1:
            return daftar[0]

        if len(daftar) == 2:
            return f'{daftar[0]} dan {daftar[1]}'

        return ', '.join(daftar[:-1]) + ', dan ' + daftar[-1]

    kalimat = []

    if capaian:
        kalimat.append(
            'Peserta didik menunjukkan sikap '
            + gabungkan(capaian)
            + '.'
        )

    aspek_perlu_dikembangkan = list(dict.fromkeys(
        pengembangan + perlu_bimbingan
    ))

    if aspek_perlu_dikembangkan:

        daftar_aspek = gabungkan(aspek_perlu_dikembangkan)

        if perlu_bimbingan:
            kalimat.append(
                'Kemampuan '
                + daftar_aspek
                + ' perlu ditingkatkan melalui latihan dan pendampingan.'
            )
        else:
            kalimat.append(
                'Kemampuan '
                + daftar_aspek
                + ' masih perlu dikembangkan secara konsisten.'
            )

    if not kalimat:
        return (
            'Peserta didik menunjukkan perkembangan dalam mengikuti '
            'kegiatan ekstrakurikuler.'
        )

    return ' '.join(kalimat)


def _validasi_pembina_ekskul(ekskul_id):
    """
    Memastikan akun adalah Pembina Ekskul yang berhak
    mengelola ekstrakurikuler pada periode aktif.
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