
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    current_app
)

from sqlalchemy.exc import IntegrityError

from models import (
    db,
    User,
    HakAksesPengguna,
    TahunPelajaran,
    Peminatan,
    IndikatorPenilaianKegiatan,
    PenilaianKegiatan
)


pengaturan_indikator_peminatan_bp = Blueprint(
    'pengaturan_indikator_peminatan',
    __name__,
    url_prefix='/admin-sistem/pengaturan-indikator-peminatan'
)


KODE_AKSES = 'kelola_indikator_peminatan'


# =========================================================
# VALIDASI HAK AKSES
# =========================================================

def _daftar_tugas(user):
    tugas = user.tugas_tambahan or []

    if isinstance(tugas, str):
        return [
            item.strip()
            for item in tugas.split(',')
            if item.strip()
        ]

    return tugas

def _tentukan_workspace(user):
    tugas = _daftar_tugas(user)

    # Admin Sistem yang membuka dari workspace Admin Sistem
    if (
        'Admin Sistem' in tugas
        and session.get('halaman_aktif') == 'admin_sistem'
    ):
        return 'admin_sistem'

    # Pembina Peminatan
    if 'Pembina Peminatan' in tugas:
        return 'pembina_peminatan'

    return session.get('halaman_aktif', 'utama')

def _validasi_pengguna():

    if not (
        session.get('logged_in')
        and session.get('sistem_mode') == 'sekolah'
        and session.get('user_id')
    ):
        return None

    user = db.session.get(
        User,
        session.get('user_id')
    )

    if not user or not user.aktif:
        return None

    tugas = _daftar_tugas(user)

    # Admin Sistem memiliki akses penuh.
    if 'Admin Sistem' in tugas:
        user._akses_admin_sistem_indikator = True
        return user

    # Pengguna biasa harus merupakan Pembina Peminatan.
    if 'Pembina Peminatan' not in tugas:
        return None

    if not user.guru_id:
        return None

    izin = HakAksesPengguna.query.filter_by(
        user_id=user.id,
        kode_akses=KODE_AKSES,
        aktif=True
    ).first()

    if not izin:
        return None

    user._akses_admin_sistem_indikator = False

    return user

# =========================================================
# HELPER PROGRAM PEMINATAN
# =========================================================
def _program_peminatan_aktif(peminatan_id, user):

    tahun_aktif = TahunPelajaran.query.filter_by(
        aktif=True
    ).first()

    if not tahun_aktif:
        return None, None

    query = Peminatan.query.filter_by(
        id=peminatan_id,
        tahun_pelajaran=tahun_aktif.kode
    )

    # Pembina hanya boleh mengelola program binaannya.
    if not getattr(
        user,
        '_akses_admin_sistem_indikator',
        False
    ):
        query = query.filter_by(
            pembina_id=user.guru_id
        )

    peminatan = query.first()

    return peminatan, tahun_aktif


def _sudah_memiliki_penilaian(peminatan_id):

    return (
        PenilaianKegiatan.query
        .filter_by(
            peminatan_id=peminatan_id,
            ekskul_id=None
        )
        .first()
        is not None
    )

def _redirect_halaman(peminatan_id=None):

    active_page_asal = request.values.get(
        'active_page_asal',
        'penilaian_peminatan'
    )

    return redirect(
        url_for(
            'pengaturan_indikator_peminatan.halaman',
            peminatan_id=peminatan_id,
            active_page_asal=active_page_asal
        )
    )

# =========================================================
# HALAMAN PENGATURAN INDIKATOR
# =========================================================

@pengaturan_indikator_peminatan_bp.route(
    '/',
    methods=['GET', 'POST']
)
def halaman():

    user = _validasi_pengguna()

    if not user:
        flash(
            'Anda tidak memiliki hak akses untuk mengelola indikator Peminatan.',
            'danger'
        )
        return redirect(url_for('login.halaman_login'))

    # Workspace mengikuti pengguna yang membuka halaman.
    tugas = _daftar_tugas(user)

    if (
        'Admin Sistem' in tugas
        and session.get('halaman_aktif') == 'admin_sistem'
    ):
        workspace_pengguna = 'admin_sistem'
    elif 'Pembina Peminatan' in tugas:
        workspace_pengguna = 'pembina_peminatan'
    else:
        workspace_pengguna = session.get('halaman_aktif', 'utama')

    # Menu sidebar mengikuti halaman asal.
    active_page = request.values.get(
        'active_page_asal',
        'penilaian_peminatan'
    )

    template = (
        'sections/pembina/peminatan/'
        'pengaturan_indikator_peminatan.html'
    )

    tahun_aktif = TahunPelajaran.query.filter_by(
        aktif=True
    ).first()

    # =====================================================
    # BELUM ADA TAHUN PELAJARAN AKTIF
    # =====================================================

    if not tahun_aktif:
        if request.method == 'POST':
            flash(
                'Tahun pelajaran aktif belum tersedia.',
                'warning'
            )
            return _redirect_halaman()

        return render_template(
            template,
            user=user,
            halaman_aktif=workspace_pengguna,
            active_page=active_page,
            tahun_aktif=None,
            peminatan_terpilih=None,
            daftar_indikator=[],
            jumlah_indikator_aktif=0,
            jumlah_indikator_nonaktif=0,
            terkunci=False
        )

    # =====================================================
    # IDENTIFIKASI PROGRAM DARI URL / FORM
    # =====================================================

    peminatan_id = request.values.get(
        'peminatan_id',
        type=int
    )

    peminatan_terpilih = None

    if peminatan_id:
        peminatan_terpilih, _ = _program_peminatan_aktif(
            peminatan_id,
            user
        )

    # =====================================================
    # PROSES TAMBAH, EDIT, NONAKTIFKAN, AKTIFKAN
    # =====================================================

    if request.method == 'POST':

        if not peminatan_terpilih:
            flash(
                'Program tidak ditemukan atau Anda tidak memiliki akses.',
                'danger'
            )
            return _redirect_halaman()

        program_id = peminatan_terpilih.id

        if _sudah_memiliki_penilaian(program_id):
            flash(
                'Pengaturan indikator dikunci karena program ini '
                'sudah memiliki riwayat penilaian.',
                'warning'
            )
            return _redirect_halaman(program_id)

        aksi = request.form.get('aksi', '').strip()

        try:

            # ---------------------------------------------
            # TAMBAH INDIKATOR
            # ---------------------------------------------

            if aksi == 'tambah':

                nama = (
                    request.form.get('nama_indikator') or ''
                ).strip()

                urutan = request.form.get(
                    'urutan',
                    type=int
                )

                if not nama:
                    raise ValueError(
                        'Nama indikator wajib diisi.'
                    )

                if len(nama) > 150:
                    raise ValueError(
                        'Nama indikator maksimal 150 karakter.'
                    )

                if not urutan or urutan < 1:
                    raise ValueError(
                        'Urutan indikator harus berupa angka positif.'
                    )

                indikator_lama = (
                    IndikatorPenilaianKegiatan.query
                    .filter_by(
                        peminatan_id=program_id,
                        ekskul_id=None,
                        nama_indikator=nama
                    )
                    .first()
                )

                if indikator_lama:

                    if indikator_lama.aktif:
                        raise ValueError(
                            'Indikator dengan nama tersebut sudah tersedia.'
                        )

                    indikator_lama.aktif = True
                    indikator_lama.urutan = urutan
                    indikator_lama.bobot = 0

                else:
                    indikator = IndikatorPenilaianKegiatan(
                        peminatan_id=program_id,
                        ekskul_id=None,
                        nama_indikator=nama,
                        bobot=0,
                        urutan=urutan,
                        aktif=True
                    )

                    db.session.add(indikator)

                db.session.commit()

                flash(
                    'Indikator berhasil ditambahkan.',
                    'success'
                )

            # ---------------------------------------------
            # EDIT INDIKATOR
            # ---------------------------------------------

            elif aksi == 'ubah':

                indikator_id = request.form.get(
                    'indikator_id',
                    type=int
                )

                nama = (
                    request.form.get('nama_indikator') or ''
                ).strip()

                urutan = request.form.get(
                    'urutan',
                    type=int
                )

                if not indikator_id:
                    raise ValueError(
                        'Indikator tidak valid.'
                    )

                if not nama:
                    raise ValueError(
                        'Nama indikator wajib diisi.'
                    )

                if len(nama) > 150:
                    raise ValueError(
                        'Nama indikator maksimal 150 karakter.'
                    )

                if not urutan or urutan < 1:
                    raise ValueError(
                        'Urutan indikator harus berupa angka positif.'
                    )

                indikator = (
                    IndikatorPenilaianKegiatan.query
                    .filter_by(
                        id=indikator_id,
                        peminatan_id=program_id,
                        ekskul_id=None
                    )
                    .first()
                )

                if not indikator:
                    raise ValueError(
                        'Indikator tidak ditemukan.'
                    )

                duplikat = (
                    IndikatorPenilaianKegiatan.query
                    .filter(
                        IndikatorPenilaianKegiatan.peminatan_id
                        == program_id,
                        IndikatorPenilaianKegiatan.ekskul_id.is_(None),
                        IndikatorPenilaianKegiatan.nama_indikator
                        == nama,
                        IndikatorPenilaianKegiatan.id
                        != indikator.id
                    )
                    .first()
                )

                if duplikat:
                    raise ValueError(
                        'Nama indikator tersebut sudah digunakan.'
                    )

                indikator.nama_indikator = nama
                indikator.urutan = urutan

                db.session.commit()

                flash(
                    'Indikator berhasil diperbarui.',
                    'success'
                )

            # ---------------------------------------------
            # NONAKTIFKAN INDIKATOR
            # ---------------------------------------------

            elif aksi == 'hapus':

                indikator_id = request.form.get(
                    'indikator_id',
                    type=int
                )

                indikator = (
                    IndikatorPenilaianKegiatan.query
                    .filter_by(
                        id=indikator_id,
                        peminatan_id=program_id,
                        ekskul_id=None
                    )
                    .first()
                )

                if not indikator:
                    raise ValueError(
                        'Indikator tidak ditemukan.'
                    )

                indikator.aktif = False

                db.session.commit()

                flash(
                    'Indikator berhasil dinonaktifkan. '
                    'Riwayat indikator tetap dipertahankan.',
                    'success'
                )

            # ---------------------------------------------
            # AKTIFKAN KEMBALI INDIKATOR
            # ---------------------------------------------

            elif aksi == 'aktifkan':

                indikator_id = request.form.get(
                    'indikator_id',
                    type=int
                )

                indikator = (
                    IndikatorPenilaianKegiatan.query
                    .filter_by(
                        id=indikator_id,
                        peminatan_id=program_id,
                        ekskul_id=None
                    )
                    .first()
                )

                if not indikator:
                    raise ValueError(
                        'Indikator tidak ditemukan.'
                    )

                indikator.aktif = True

                db.session.commit()

                flash(
                    'Indikator berhasil diaktifkan kembali.',
                    'success'
                )

            else:
                raise ValueError(
                    'Tindakan tidak dikenali.'
                )

        except ValueError as exc:
            db.session.rollback()
            flash(str(exc), 'warning')

        except IntegrityError:
            db.session.rollback()

            flash(
                'Nama indikator sudah digunakan atau terjadi konflik data.',
                'warning'
            )

        except Exception:
            db.session.rollback()

            current_app.logger.exception(
                'Gagal mengelola indikator Peminatan.'
            )

            flash(
                'Terjadi kesalahan saat mengelola indikator.',
                'danger'
            )

        return _redirect_halaman(program_id)

    # =====================================================
    # AMBIL INDIKATOR PROGRAM TERPILIH
    # =====================================================

    daftar_indikator = []
    terkunci = False

    if peminatan_terpilih:

        daftar_indikator = (
            IndikatorPenilaianKegiatan.query
            .filter_by(
                peminatan_id=peminatan_terpilih.id,
                ekskul_id=None
            )
            .order_by(
                IndikatorPenilaianKegiatan.urutan.asc(),
                IndikatorPenilaianKegiatan.id.asc()
            )
            .all()
        )

        terkunci = _sudah_memiliki_penilaian(
            peminatan_terpilih.id
        )

    jumlah_indikator_aktif = sum(
        1 for item in daftar_indikator if item.aktif
    )

    jumlah_indikator_nonaktif = sum(
        1 for item in daftar_indikator if not item.aktif
    )

    return render_template(
        template,
        user=user,
        halaman_aktif=workspace_pengguna,
        active_page=active_page,
        tahun_aktif=tahun_aktif,
        peminatan_terpilih=peminatan_terpilih,
        daftar_indikator=daftar_indikator,
        jumlah_indikator_aktif=jumlah_indikator_aktif,
        jumlah_indikator_nonaktif=jumlah_indikator_nonaktif,
        terkunci=terkunci
    )
