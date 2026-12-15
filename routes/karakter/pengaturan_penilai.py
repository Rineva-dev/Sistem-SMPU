
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
)
from functools import wraps

from models import (
    db,
    User,
    Guru,
    Kelas,
    TahunPelajaran,
    PenugasanPenilaiKarakter,
)


pengaturan_penilai_karakter_bp = Blueprint(
    'pengaturan_penilai_karakter',
    __name__,
    url_prefix='/karakter/pengaturan'
)


# =========================================================
# HELPER: DAFTAR TUGAS TAMBAHAN
# =========================================================

def _daftar_tugas_user(user):
    """
    Mengambil tugas tambahan dari data User.
    Mendukung format teks yang dipisahkan koma/baris baru.
    """

    tugas = user.tugas_tambahan or ''

    if isinstance(tugas, list):
        return [str(item).strip() for item in tugas if str(item).strip()]

    return [
        item.strip()
        for item in tugas.replace('\n', ',').split(',')
        if item.strip()
    ]


# =========================================================
# HELPER: VALIDASI ADMINISTRATOR
# =========================================================

def _validasi_admin_penilai():
    if (
        not session.get('logged_in')
        or session.get('sistem_mode') != 'sekolah'
        or not session.get('user_id')
    ):
        return None, redirect(url_for('login.halaman_login'))

    user = db.session.get(User, session.get('user_id'))

    if not user or not user.aktif:
        session.clear()
        return None, redirect(url_for('login.halaman_login'))

    jabatan = (user.jabatan or '').strip().lower()
    tugas = _daftar_tugas_user(user)

    tugas_normal = [item.lower() for item in tugas]

    boleh_mengelola = (
        jabatan in ('admin', 'tu', 'waka kurikulum')
        or 'admin sistem' in tugas_normal
    )

    if not boleh_mengelola:
        flash(
            'Anda tidak memiliki hak akses untuk mengatur penilai karakter.',
            'danger'
        )
        return None, redirect(url_for('dashboard.index'))

    tahun_aktif = TahunPelajaran.query.filter_by(
        aktif=True
    ).first()

    if not tahun_aktif:
        flash('Belum ada tahun pelajaran aktif.', 'warning')
        return None, redirect(url_for('dashboard.index'))

    return {
        'user': user,
        'tahun_aktif': tahun_aktif,
    }, None


# =========================================================
# HALAMAN PENGATURAN PENILAI KARAKTER
# =========================================================

@pengaturan_penilai_karakter_bp.route('/', methods=['GET'])
def index():

    akses, error = _validasi_admin_penilai()

    if error:
        return error

    tahun_aktif = akses['tahun_aktif']

    # Kode semester: 2026/2027-1
    # Kode tahun dasar kelas: 2026/2027
    tahun_dasar = tahun_aktif.kode.split('-')[0]

    # Ambil kelas pada tahun pelajaran aktif
    daftar_kelas = (
        Kelas.query
        .filter_by(tahun_pelajaran=tahun_dasar)
        .order_by(
            Kelas.jenjang.asc(),
            Kelas.nama_kelas.asc()
        )
        .all()
    )

    # Ambil seluruh guru aktif
    daftar_guru = (
        Guru.query
        .filter_by(status='Aktif')
        .order_by(Guru.nama.asc())
        .all()
    )

    # Ambil penugasan untuk semester aktif
    daftar_penugasan = (
        PenugasanPenilaiKarakter.query
        .filter_by(
            tahun_pelajaran=tahun_aktif.kode,
            aktif=True
        )
        .all()
    )

    # Susun berdasarkan kelas
    penugasan_per_kelas = {
        item.kelas_id: item
        for item in daftar_penugasan
    }

    return render_template(
        'karakter/pengaturan_penilai.html',
        user=akses['user'],
        tahun_aktif=tahun_aktif,
        daftar_kelas=daftar_kelas,
        daftar_guru=daftar_guru,
        penugasan_per_kelas=penugasan_per_kelas,
        halaman_aktif='pengaturan_penilai_karakter',
    )


# =========================================================
# SIMPAN / UBAH PENUGASAN PENILAI
# =========================================================

@pengaturan_penilai_karakter_bp.route(
    '/penugasan',
    methods=['POST']
)
def simpan_penugasan():

    akses, error = _validasi_admin_penilai()

    if error:
        return error

    tahun_aktif = akses['tahun_aktif']

    kelas_id = request.form.get('kelas_id', type=int)
    guru_id = (request.form.get('guru_id') or '').strip()

    if not kelas_id:
        flash('Kelas tidak valid.', 'danger')
        return redirect(url_for('pengaturan_penilai_karakter.index'))

    tahun_dasar = tahun_aktif.kode.split('-')[0]

    kelas = Kelas.query.filter_by(
        id=kelas_id,
        tahun_pelajaran=tahun_dasar
    ).first()

    if not kelas:
        flash(
            'Kelas tidak ditemukan pada tahun pelajaran aktif.',
            'danger'
        )
        return redirect(url_for('pengaturan_penilai_karakter.index'))

    # Cari penugasan yang sudah ada untuk kelas dan semester ini
    penugasan = PenugasanPenilaiKarakter.query.filter_by(
        kelas_id=kelas.id,
        tahun_pelajaran=tahun_aktif.kode
    ).first()

    # Jika pilihan guru dikosongkan, nonaktifkan penugasan
    if not guru_id:

        if penugasan:
            penugasan.aktif = False
            db.session.commit()

        flash(
            f'Penugasan penilai untuk kelas {kelas.nama_kelas} dinonaktifkan.',
            'success'
        )

        return redirect(url_for('pengaturan_penilai_karakter.index'))

    # Pastikan guru benar-benar aktif
    guru = Guru.query.filter_by(
        id=guru_id,
        status='Aktif'
    ).first()

    if not guru:
        flash('Guru tidak ditemukan atau tidak aktif.', 'danger')
        return redirect(url_for('pengaturan_penilai_karakter.index'))

    try:

        if penugasan:
            # Perbarui penugasan yang sudah ada
            penugasan.guru_id = guru.id
            penugasan.aktif = True

        else:
            # Buat penugasan baru
            penugasan = PenugasanPenilaiKarakter(
                kelas_id=kelas.id,
                guru_id=guru.id,
                tahun_pelajaran=tahun_aktif.kode,
                aktif=True
            )

            db.session.add(penugasan)

        db.session.commit()

        flash(
            f'{guru.nama} berhasil ditugaskan sebagai penilai karakter '
            f'kelas {kelas.nama_kelas} untuk semester {tahun_aktif.nama}.',
            'success'
        )

    except Exception:
        db.session.rollback()

        flash(
            'Terjadi kesalahan saat menyimpan penugasan penilai.',
            'danger'
        )

    return redirect(url_for('pengaturan_penilai_karakter.index'))


# =========================================================
# NONAKTIFKAN PENUGASAN
# =========================================================

@pengaturan_penilai_karakter_bp.route(
    '/penugasan/<int:penugasan_id>/hapus',
    methods=['POST']
)
def hapus_penugasan(penugasan_id):

    akses, error = _validasi_admin_penilai()

    if error:
        return error

    tahun_aktif = akses['tahun_aktif']

    penugasan = PenugasanPenilaiKarakter.query.filter_by(
        id=penugasan_id,
        tahun_pelajaran=tahun_aktif.kode
    ).first()

    if not penugasan:
        flash('Penugasan tidak ditemukan.', 'danger')
        return redirect(url_for('pengaturan_penilai_karakter.index'))

    try:
        # Jangan hapus permanen agar riwayat penugasan terjaga
        penugasan.aktif = False

        db.session.commit()

        flash('Penugasan berhasil dinonaktifkan.', 'success')

    except Exception:
        db.session.rollback()
        flash('Gagal menonaktifkan penugasan.', 'danger')

    return redirect(url_for('pengaturan_penilai_karakter.index'))
