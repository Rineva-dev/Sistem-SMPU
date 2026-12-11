
from flask import Blueprint, render_template, session, redirect, url_for
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, case

from models import (
    db,
    User,
    Guru,
    TahunPelajaran,
    Peminatan,
    JurnalPeminatan,
    AbsensiJurnalPeminatan,
    PenilaianKegiatan,
)


dashboard_peminatan_bp = Blueprint(
    'dashboard_peminatan',
    __name__,
    url_prefix='/dashboard-pembina-peminatan'
)


# =========================================================
# HELPER UMUM
# =========================================================

def _daftar_tugas_user():
    tugas = session.get('daftar_tugas', [])

    if isinstance(tugas, str):
        tugas = tugas.split(',')

    return [
        str(item).strip()
        for item in tugas
        if str(item).strip()
    ]


def _statistik_kosong():
    return {
        'jumlah_peminatan': 0,
        'total_peserta': 0,
        'total_jurnal': 0,
        'total_absensi': 0,
        'persen_kehadiran': 0,
        'total_penilaian': 0,
        'penilaian_draft': 0,
        'penilaian_selesai': 0,
    }


def _jumlah_peserta(daftar_peminatan):
    """Menghitung peserta didik unik dari seluruh peminatan binaan."""

    siswa_ids = set()

    for peminatan in daftar_peminatan:
        for siswa in peminatan.anggota:
            siswa_ids.add(siswa.id)

    return len(siswa_ids)


def _rekap_kehadiran_peminatan(daftar_id):
    """Menghitung rekap kehadiran dari jurnal peminatan binaan."""

    hasil_kosong = {
        'total': 0,
        'hadir': 0,
        'sakit': 0,
        'izin': 0,
        'alpha': 0,
        'persen': 0,
    }

    if not daftar_id:
        return hasil_kosong

    status = func.lower(
        func.trim(AbsensiJurnalPeminatan.status)
    )

    hasil = (
        db.session.query(
            func.count(AbsensiJurnalPeminatan.id),
            func.sum(case((status == 'hadir', 1), else_=0)),
            func.sum(case((status == 'sakit', 1), else_=0)),
            func.sum(case((status == 'izin', 1), else_=0)),
            func.sum(case((status == 'alpha', 1), else_=0)),
        )
        .join(
            JurnalPeminatan,
            JurnalPeminatan.id == AbsensiJurnalPeminatan.jurnal_id
        )
        .filter(
            JurnalPeminatan.peminatan_id.in_(daftar_id),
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
        'persen': round(hadir / total * 100, 1) if total else 0,
    }


def _validasi_pembina_peminatan():
    """
    Validasi akun Pembina Peminatan.

    Mengembalikan user, guru, atau redirect apabila tidak berhak.
    """

    if not (
        session.get('logged_in')
        and session.get('sistem_mode') == 'sekolah'
        and session.get('user_id')
    ):
        return None, None, redirect(
            url_for('login.halaman_login')
        )

    user = db.session.get(User, session.get('user_id'))

    if not user or not user.aktif or not user.guru_id:
        return None, None, redirect(
            url_for('dashboard.index')
        )

    guru = db.session.get(Guru, user.guru_id)

    if not guru or guru.status != 'Aktif':
        return None, None, redirect(
            url_for('dashboard.index')
        )

    if 'Pembina Peminatan' not in _daftar_tugas_user():
        return None, None, redirect(
            url_for('dashboard.index')
        )

    session['halaman_aktif'] = 'pembina_peminatan'

    return user, guru, None


# =========================================================
# DASHBOARD PEMBINA KELAS PEMINATAN
# =========================================================

@dashboard_peminatan_bp.route('/')
def index():

    sekarang = datetime.now(ZoneInfo('Asia/Makassar'))

    # 1. Validasi akun dan tugas tambahan
    user, guru, response = _validasi_pembina_peminatan()

    if response:
        return response

    # 2. Tahun pelajaran aktif
    tahun_aktif = TahunPelajaran.query.filter_by(
        aktif=True
    ).first()

    if not tahun_aktif:
        return render_template(
            'sections/pembina/dashboard_peminatan.html',
            active_page='dashboard_peminatan',
            halaman_aktif='pembina_peminatan',
            user=user,
            guru=guru,
            nama_guru=guru.nama,
            tahun_ajaran='Belum tersedia',
            semester='-',
            kode_tahun_pelajaran=None,
            daftar_peminatan=[],
            statistik=_statistik_kosong(),
            hadir_peminatan={
                'total': 0,
                'hadir': 0,
                'sakit': 0,
                'izin': 0,
                'alpha': 0,
                'persen': 0,
            },
            periode_tidak_tersedia=True,
            sekarang=sekarang,
        )

    kode_tp = tahun_aktif.kode

    nama_semester = (
        'Ganjil' if tahun_aktif.semester == 1 else 'Genap'
    )

    # 3. Ambil bidang peminatan yang dibina guru
    daftar_peminatan = (
        Peminatan.query
        .filter_by(
            pembina_id=guru.id,
            tahun_pelajaran=kode_tp,
        )
        .order_by(Peminatan.nama.asc())
        .all()
    )

    id_peminatan = [
        item.id for item in daftar_peminatan
    ]

    # 4. Statistik peserta didik
    total_peserta = _jumlah_peserta(daftar_peminatan)

    # 5. Statistik jurnal
    if id_peminatan:
        total_jurnal = (
            JurnalPeminatan.query
            .filter(
                JurnalPeminatan.peminatan_id.in_(id_peminatan)
            )
            .count()
        )
    else:
        total_jurnal = 0

    # 6. Statistik kehadiran
    hadir_peminatan = _rekap_kehadiran_peminatan(
        id_peminatan
    )

    # 7. Statistik penilaian
    if id_peminatan:
        query_penilaian = PenilaianKegiatan.query.filter(
            PenilaianKegiatan.tahun_pelajaran == kode_tp,
            PenilaianKegiatan.peminatan_id.in_(id_peminatan),
            PenilaianKegiatan.ekskul_id.is_(None),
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

    # 8. Statistik akhir
    statistik = {
        'jumlah_peminatan': len(daftar_peminatan),
        'total_peserta': total_peserta,
        'total_jurnal': total_jurnal,
        'total_absensi': hadir_peminatan['total'],
        'persen_kehadiran': hadir_peminatan['persen'],
        'total_penilaian': total_penilaian,
        'penilaian_draft': penilaian_draft,
        'penilaian_selesai': penilaian_selesai,
    }

    # 9. Render dashboard
    return render_template(
        'sections/pembina/peminatan/dashboard_peminatan.html',

        active_page='dashboard_peminatan',
        halaman_aktif='pembina_peminatan',

        user=user,
        guru=guru,
        nama_guru=guru.nama,

        tahun_ajaran=tahun_aktif.nama,
        semester=nama_semester,
        kode_tahun_pelajaran=kode_tp,

        daftar_peminatan=daftar_peminatan,
        statistik=statistik,
        hadir_peminatan=hadir_peminatan,

        periode_tidak_tersedia=False,
        sekarang=sekarang,
    )
