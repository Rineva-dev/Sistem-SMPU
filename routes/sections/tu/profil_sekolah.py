
from flask import (
    Blueprint, render_template, request, redirect,
    url_for, session, flash
)
from datetime import datetime, date
from models import db, User, Guru, ProfilSekolah, RiwayatProfilSekolah


profil_sekolah_bp = Blueprint(
    'profil_sekolah',
    __name__,
    url_prefix='/tu/profil-sekolah'
)


# =====================================================
# FUNGSI BANTU: USER LOGIN
# =====================================================

def ambil_user_login():
    if not session.get('logged_in'):
        return None

    return User.query.get(session.get('user_id'))


# =====================================================
# FUNGSI BANTU: HAK AKSES
# =====================================================

def jabatan_user(user):
    if not user:
        return []

    daftar = []

    if user.jabatan:
        daftar.append(user.jabatan.strip().lower())

    if user.tugas_tambahan:
        daftar.extend([
            item.strip().lower()
            for item in user.tugas_tambahan.split(',')
            if item.strip()
        ])

    return daftar


def boleh_kelola_profil(user):
    jabatan = jabatan_user(user)

    return (
        'admin' in jabatan
        or 'tata usaha' in jabatan
        or 'tu' in jabatan
    )


def boleh_verifikasi_profil(user):
    jabatan = jabatan_user(user)

    return (
        'admin' in jabatan
        or 'kepala sekolah' in jabatan
    )


# =====================================================
# FUNGSI BANTU: SNAPSHOT DATA
# =====================================================

def snapshot_profil(profil):
    if not profil:
        return {}

    kolom = [
        'nama_sekolah', 'nama_singkat', 'npsn', 'nss', 'nis',
        'jenjang', 'status_sekolah', 'akreditasi',
        'alamat', 'desa_kelurahan', 'kecamatan',
        'kabupaten', 'provinsi', 'kode_pos',
        'telepon', 'email', 'website',
        'nama_yayasan', 'alamat_yayasan',
        'kepala_sekolah_id',
        'logo_sekolah', 'logo_yayasan',
        'kota_tanda_tangan', 'tanggal_rapor'
    ]

    hasil = {}

    for nama_kolom in kolom:
        nilai = getattr(profil, nama_kolom)

        if isinstance(nilai, (date, datetime)):
            nilai = nilai.isoformat()

        hasil[nama_kolom] = nilai

    return hasil


# =====================================================
# HALAMAN UTAMA
# =====================================================

@profil_sekolah_bp.route('/')
def index():

    user = ambil_user_login()

    if not user:
        return redirect(url_for('login.halaman_login'))

    if not (
        boleh_kelola_profil(user)
        or boleh_verifikasi_profil(user)
    ):
        flash('Anda tidak memiliki akses ke Profil Sekolah.', 'danger')
        return redirect(url_for('login.halaman_login'))

    profil = ProfilSekolah.query.first()

    daftar_kepala_sekolah = Guru.query.filter_by(
        status='Aktif'
    ).order_by(Guru.nama.asc()).all()

    return render_template(
        'sections/tu/profil_sekolah.html',
        active_page='profil_sekolah',
        halaman_aktif=session.get('halaman_aktif', 'utama'),
        user=user,
        role=user.jabatan,
        profil=profil,
        daftar_kepala_sekolah=daftar_kepala_sekolah,
        boleh_kelola=boleh_kelola_profil(user),
        boleh_verifikasi=boleh_verifikasi_profil(user)
    )


# =====================================================
# SIMPAN / PERBARUI PROFIL
# KHUSUS TU DAN ADMIN
# =====================================================

@profil_sekolah_bp.route('/simpan', methods=['POST'])
def simpan():

    user = ambil_user_login()

    if not user:
        return redirect(url_for('login.halaman_login'))

    if not boleh_kelola_profil(user):
        flash('Anda tidak memiliki izin mengubah profil sekolah.', 'danger')
        return redirect(url_for('profil_sekolah.index'))

    # =============================================
    # VALIDASI AWAL
    # =============================================

    nama_sekolah = request.form.get('nama_sekolah', '').strip()

    if not nama_sekolah:
        flash('Nama sekolah wajib diisi.', 'danger')
        return redirect(url_for('profil_sekolah.index'))

    kepala_sekolah_id = request.form.get(
        'kepala_sekolah_id', ''
    ).strip()

    kepala = None

    if kepala_sekolah_id:
        kepala = Guru.query.filter_by(
            id=kepala_sekolah_id,
            status='Aktif'
        ).first()

        if not kepala:
            flash(
                'Data kepala sekolah tidak ditemukan atau tidak aktif.',
                'danger'
            )
            return redirect(url_for('profil_sekolah.index'))

    tanggal_rapor = request.form.get('tanggal_rapor', '').strip()

    try:
        tanggal_rapor_obj = (
            date.fromisoformat(tanggal_rapor)
            if tanggal_rapor else None
        )
    except ValueError:
        flash('Format tanggal rapor tidak valid.', 'danger')
        return redirect(url_for('profil_sekolah.index'))

    # =============================================
    # SIMPAN DATA
    # =============================================

    try:
        profil = ProfilSekolah.query.first()
        data_sebelum = snapshot_profil(profil)

        profil_baru = profil is None

        if profil_baru:
            profil = ProfilSekolah(
                nama_sekolah=nama_sekolah,
                dibuat_oleh=user.id
            )
            db.session.add(profil)

        profil.nama_sekolah = nama_sekolah

        kolom_teks = [
            'nama_singkat', 'npsn', 'nss', 'nis',
            'jenjang', 'status_sekolah', 'akreditasi',
            'alamat', 'desa_kelurahan', 'kecamatan',
            'kabupaten', 'provinsi', 'kode_pos',
            'telepon', 'email', 'website',
            'nama_yayasan', 'alamat_yayasan',
            'logo_sekolah', 'logo_yayasan',
            'kota_tanda_tangan'
        ]

        for kolom in kolom_teks:
            setattr(
                profil,
                kolom,
                request.form.get(kolom, '').strip() or None
            )

        profil.kepala_sekolah_id = kepala.id if kepala else None
        profil.tanggal_rapor = tanggal_rapor_obj

        profil.diperbarui_oleh = user.id

        # Perubahan profil harus diverifikasi kembali.
        profil.status_verifikasi = 'Menunggu Verifikasi'
        profil.diverifikasi_oleh = None
        profil.tanggal_verifikasi = None
        profil.catatan_verifikasi = None

        db.session.flush()

        data_sesudah = snapshot_profil(profil)

        db.session.add(
            RiwayatProfilSekolah(
                profil_id=profil.id,
                user_id=user.id,
                aksi='Pembuatan' if profil_baru else 'Perubahan',
                data_sebelum=data_sebelum,
                data_sesudah=data_sesudah,
                catatan='Profil sekolah disimpan oleh Tata Usaha.'
            )
        )

        db.session.commit()

        flash(
            'Profil sekolah berhasil disimpan. Menunggu verifikasi Kepala Sekolah.',
            'success'
        )

    except Exception as e:
        db.session.rollback()
        flash(f'Gagal menyimpan profil sekolah: {str(e)}', 'danger')

    return redirect(url_for('profil_sekolah.index'))


# =====================================================
# VERIFIKASI PROFIL
# KHUSUS KEPALA SEKOLAH DAN ADMIN
# =====================================================

@profil_sekolah_bp.route('/verifikasi', methods=['POST'])
def verifikasi():

    user = ambil_user_login()

    if not user:
        return redirect(url_for('login.halaman_login'))

    if not boleh_verifikasi_profil(user):
        flash('Hanya Kepala Sekolah yang dapat memverifikasi profil.', 'danger')
        return redirect(url_for('profil_sekolah.index'))

    profil = ProfilSekolah.query.first()

    if not profil:
        flash('Profil sekolah belum tersedia.', 'warning')
        return redirect(url_for('profil_sekolah.index'))

    if profil.status_verifikasi != 'Menunggu Verifikasi':
        flash(
            'Profil sekolah tidak sedang menunggu verifikasi.',
            'warning'
        )
        return redirect(url_for('profil_sekolah.index'))

    keputusan = request.form.get('keputusan', '').strip()
    catatan = request.form.get('catatan_verifikasi', '').strip()

    if keputusan not in ['Disetujui', 'Perlu Perbaikan']:
        flash('Keputusan verifikasi tidak valid.', 'danger')
        return redirect(url_for('profil_sekolah.index'))

    try:
        data_sebelum = snapshot_profil(profil)

        profil.status_verifikasi = keputusan
        profil.diverifikasi_oleh = user.id
        profil.tanggal_verifikasi = datetime.utcnow()
        profil.catatan_verifikasi = catatan or None

        db.session.add(
            RiwayatProfilSekolah(
                profil_id=profil.id,
                user_id=user.id,
                aksi='Verifikasi',
                data_sebelum=data_sebelum,
                data_sesudah=data_sebelum,
                catatan=catatan or keputusan
            )
        )

        db.session.commit()

        if keputusan == 'Disetujui':
            flash('Profil sekolah berhasil diverifikasi.', 'success')
        else:
            flash('Profil sekolah dikembalikan untuk diperbaiki.', 'warning')

    except Exception as e:
        db.session.rollback()
        flash(f'Gagal memproses verifikasi: {str(e)}', 'danger')

    return redirect(url_for('profil_sekolah.index'))
