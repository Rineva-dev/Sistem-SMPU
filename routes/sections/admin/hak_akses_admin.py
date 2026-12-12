
from flask import (
    Blueprint, render_template, request,
    redirect, url_for, session, flash
)

from models import db, User, HakAksesPengguna

hak_akses_admin_bp = Blueprint(
    'hak_akses_admin',
    __name__,
    url_prefix='/admin-sistem/hak-akses'
)


# =========================================================
# DAFTAR HAK AKSES YANG DAPAT DIBERIKAN ADMIN SISTEM
# Tambahkan opsi baru di sini jika fitur berkembang.
# =========================================================

DAFTAR_OPSI_AKSES = [
    {
        'kode': 'kelola_indikator_peminatan',
        'nama': 'Kelola Indikator Peminatan',
        'deskripsi': (
            'Mengatur indikator penilaian pada program '
            'Peminatan yang menjadi binaannya.'
        ),
        'kategori': 'Peminatan'
    },
]

def daftar_tugas(user):
    tugas = user.tugas_tambahan or []

    if isinstance(tugas, str):
        return [
            x.strip()
            for x in tugas.split(',')
            if x.strip()
        ]

    return tugas


def admin_sistem_login():
    if not session.get('logged_in'):
        return None

    if session.get('sistem_mode') != 'sekolah':
        return None

    user_id = session.get('user_id')
    user = db.session.get(User, user_id) if user_id else None

    if not user or not user.aktif:
        return None

    if 'Admin Sistem' not in daftar_tugas(user):
        return None

    return user


@hak_akses_admin_bp.route('/', methods=['GET', 'POST'])
def halaman():

    admin = admin_sistem_login()

    if not admin:
        flash(
            'Anda tidak memiliki akses ke halaman ini.',
            'danger'
        )
        return redirect(url_for('login.halaman_login'))

    # =====================================================
    # SIMPAN HAK AKSES
    # =====================================================

    if request.method == 'POST':

        aksi = request.form.get('aksi', '')
        user_id = request.form.get('user_id', '')

        if aksi != 'simpan':
            flash('Aksi tidak valid.', 'danger')
            return redirect(url_for('hak_akses_admin.halaman'))

        if not user_id.isdigit():
            flash('Pengguna tidak valid.', 'danger')
            return redirect(url_for('hak_akses_admin.halaman'))

        target = db.session.get(User, int(user_id))

        if not target:
            flash('Akun pengguna tidak ditemukan.', 'danger')
            return redirect(url_for('hak_akses_admin.halaman'))

        if not target.aktif:
            flash('Akun pengguna tidak aktif.', 'warning')
            return redirect(url_for('hak_akses_admin.halaman'))

        kode_terdaftar = {
            opsi['kode']
            for opsi in DAFTAR_OPSI_AKSES
        }

        kode_dipilih = set(request.form.getlist('kode_akses'))
        kode_dipilih &= kode_terdaftar

        try:
            semua_izin = HakAksesPengguna.query.filter_by(
                user_id=target.id
            ).all()

            izin_per_kode = {
                izin.kode_akses: izin
                for izin in semua_izin
            }

            for kode in kode_terdaftar:

                izin = izin_per_kode.get(kode)

                if kode in kode_dipilih:

                    if izin:
                        izin.aktif = True
                        izin.diberikan_oleh_id = admin.id
                    else:
                        db.session.add(
                            HakAksesPengguna(
                                user_id=target.id,
                                kode_akses=kode,
                                aktif=True,
                                diberikan_oleh_id=admin.id
                            )
                        )

                elif izin:
                    izin.aktif = False

            db.session.commit()

            flash(
                'Hak akses pengguna berhasil diperbarui.',
                'success'
            )

        except Exception:
            db.session.rollback()

            flash(
                'Gagal memperbarui hak akses pengguna.',
                'danger'
            )

        return redirect(url_for('hak_akses_admin.halaman'))

    # =====================================================
    # AMBIL DAFTAR PENGGUNA
    # =====================================================

    q = request.args.get('q', '').strip()

    query = User.query

    if q:
        pola = f'%{q}%'

        query = query.filter(
            db.or_(
                User.username.ilike(pola),
                User.jabatan.ilike(pola)
            )
        )

    daftar_pengguna = query.order_by(
        User.username.asc()
    ).all()

    # =====================================================
    # AMBIL HAK AKSES AKTIF
    # =====================================================

    semua_izin = HakAksesPengguna.query.filter_by(
        aktif=True
    ).all()

    akses_aktif_per_user = {}

    for izin in semua_izin:
        akses_aktif_per_user.setdefault(
            izin.user_id, []
        ).append(izin.kode_akses)

    total_izin_aktif = len(akses_aktif_per_user)

    # =====================================================
    # TAMPILKAN HALAMAN
    # =====================================================

    return render_template(
        'sections/admin/hak_akses_pengguna.html',
        user=admin,
        active_page='hak_akses',
        halaman_aktif='admin_sistem',
        daftar_pengguna=daftar_pengguna,
        akses_aktif_per_user=akses_aktif_per_user,
        daftar_opsi_akses=DAFTAR_OPSI_AKSES,
        kata_kunci=q,
        total_pengguna=User.query.count(),
        total_izin_aktif=total_izin_aktif
    )
