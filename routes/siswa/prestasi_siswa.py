
from flask import (
    Blueprint, render_template, request,
    redirect, url_for, session, flash, abort
)
from datetime import datetime
from sqlalchemy import or_

from models import (
    db, User, Guru, Siswa, Kelas,
    RiwayatKelas, TahunPelajaran, PrestasiSiswa
)


prestasi_siswa_bp = Blueprint(
    'prestasi_siswa',
    __name__,
    url_prefix='/prestasi-siswa'
)


# =====================================================
# HAK AKSES
# =====================================================

def status_akses():
    jabatan = (session.get('jabatan') or '').strip()
    halaman = session.get('halaman_aktif', '')
    tugas = [
        x.strip()
        for x in (session.get('tugas_tambahan') or '').split(',')
        if x.strip()
    ]

    if jabatan == 'Admin' or halaman in ['admin_sistem', 'admin_dev']:
        return 'kelola'

    if jabatan in ['Tata Usaha', 'TU']:
        return 'kelola'

    if halaman == 'wali_kelas':
        return 'wali'

    if jabatan == 'Kepala Sekolah':
        return 'lihat'

    if any(x in ['Admin Sistem', 'Admin Dev'] for x in tugas):
        return 'kelola'

    return None


def ambil_periode():
    kode = (
        request.args.get('tahun')
        or request.form.get('tahun_pelajaran')
        or session.get('tahun_pelajaran')
    )

    periode = TahunPelajaran.query.filter_by(kode=kode).first() if kode else None

    if not periode:
        periode = TahunPelajaran.query.filter_by(
            aktif=True
        ).order_by(TahunPelajaran.id.desc()).first()

    return periode

def ambil_kelas_wali(kode_periode):
    akun = db.session.get(User, session.get('user_id'))

    if not akun or not akun.guru_id:
        return []

    guru = db.session.get(Guru, akun.guru_id)

    if not guru:
        return []

    periode = TahunPelajaran.query.filter_by(
        kode=kode_periode
    ).first()

    if not periode:
        return []

    tahun_dasar = f"{periode.tahun_mulai}/{periode.tahun_selesai}"

    return Kelas.query.filter_by(
        wali_kelas_id=guru.id,
        tahun_pelajaran=tahun_dasar
    ).order_by(Kelas.nama_kelas).all()

def ambil_siswa_yang_diizinkan(akses, kode_periode):
    if akses == 'wali':
        kelas_wali = ambil_kelas_wali(kode_periode)
        kelas_ids = [k.id for k in kelas_wali]

        if not kelas_ids:
            return []

        return (
            Siswa.query
            .join(
                RiwayatKelas,
                RiwayatKelas.siswa_id == Siswa.id
            )
            .filter(
                RiwayatKelas.tahun_pelajaran == kode_periode,
                RiwayatKelas.kelas_id.in_(kelas_ids),
                Siswa.status == 'Aktif'
            )
            .order_by(Siswa.nama)
            .all()
        )

    return (
        Siswa.query
        .join(
            RiwayatKelas,
            RiwayatKelas.siswa_id == Siswa.id
        )
        .filter(
            RiwayatKelas.tahun_pelajaran == kode_periode,
            Siswa.status == 'Aktif'
        )
        .order_by(Siswa.nama)
        .all()
    )


def periksa_akses():
    if not session.get('logged_in'):
        return None, redirect(url_for('login.halaman_login'))

    akses = status_akses()

    if not akses:
        flash('Anda tidak memiliki akses ke halaman Prestasi Siswa.', 'danger')
        return None, redirect(url_for('dashboard.index'))

    return akses, None


# =====================================================
# DAFTAR PRESTASI SISWA
# =====================================================

@prestasi_siswa_bp.route('/')
def index():
    akses, redirect_response = periksa_akses()

    if redirect_response:
        return redirect_response

    periode = ambil_periode()

    if not periode:
        flash('Tahun pelajaran belum tersedia.', 'warning')
        return redirect(url_for('dashboard.index'))

    daftar_siswa = ambil_siswa_yang_diizinkan(
        akses, periode.kode
    )

    ids_siswa = [s.id for s in daftar_siswa]

    query = PrestasiSiswa.query.filter_by(
        tahun_pelajaran=periode.kode
    )

    if akses == 'wali':
        if ids_siswa:
            query = query.filter(
                PrestasiSiswa.siswa_id.in_(ids_siswa)
            )
        else:
            query = query.filter(False)

    daftar_prestasi = query.order_by(
        PrestasiSiswa.tahun.desc(),
        PrestasiSiswa.dibuat_pada.desc()
    ).all()

    semua_periode = TahunPelajaran.query.order_by(
        TahunPelajaran.kode.desc()
    ).all()

    return render_template(
        'siswa/prestasi_siswa.html',
        daftar_prestasi=daftar_prestasi,
        daftar_siswa=daftar_siswa,
        periode=periode,
        semua_periode=semua_periode,
        akses=akses,
        user=db.session.get(User, session.get('user_id')),
        active_page='prestasi_siswa',
        halaman_aktif=session.get('halaman_aktif', 'utama')
    )


# =====================================================
# TAMBAH PRESTASI
# =====================================================

@prestasi_siswa_bp.route('/tambah', methods=['GET', 'POST'])
def tambah():
    akses, redirect_response = periksa_akses()

    if redirect_response:
        return redirect_response

    if akses == 'lihat':
        abort(403)

    periode = ambil_periode()

    if not periode:
        flash('Tahun pelajaran belum tersedia.', 'warning')
        return redirect(url_for('prestasi_siswa.index'))

    daftar_siswa = ambil_siswa_yang_diizinkan(
        akses, periode.kode
    )

    if request.method == 'POST':
        siswa_id = request.form.get('siswa_id', type=int)
        judul = request.form.get('judul', '').strip()
        jenis = request.form.get('jenis', '').strip()
        tingkat = request.form.get('tingkat_prestasi', '').strip()
        peringkat = request.form.get('peringkat', '').strip()
        tahun = request.form.get('tahun', type=int)
        tanggal = request.form.get('tanggal', '').strip()
        penyelenggara = request.form.get('penyelenggara', '').strip()
        keterangan = request.form.get('keterangan', '').strip()

        siswa = next(
            (s for s in daftar_siswa if s.id == siswa_id),
            None
        )

        pilihan_jenis = ['Akademik', 'Nonakademik']
        pilihan_tingkat = [
            'Sekolah',
            'Kecamatan',
            'Kabupaten',
            'Provinsi',
            'Nasional',
            'Internasional'
        ]

        if not siswa:
            flash('Siswa tidak valid atau bukan siswa yang berada dalam kewenangan Anda.', 'danger')

        elif not judul or jenis not in pilihan_jenis or tingkat not in pilihan_tingkat or not tahun:
            flash('Lengkapi data prestasi dengan benar.', 'danger')

        else:
            try:
                tanggal_obj = (
                    datetime.strptime(tanggal, '%Y-%m-%d').date()
                    if tanggal else None
                )

                prestasi = PrestasiSiswa(
                    siswa_id=siswa.id,
                    tahun_pelajaran=periode.kode,
                    judul=judul,
                    jenis=jenis,
                    tingkat_prestasi=tingkat,
                    peringkat=peringkat or None,
                    tahun=tahun,
                    tanggal=tanggal_obj,
                    penyelenggara=penyelenggara or None,
                    keterangan=keterangan or None,
                    dibuat_oleh=session.get('user_id')
                )

                db.session.add(prestasi)
                db.session.commit()

                flash('Prestasi siswa berhasil ditambahkan.', 'success')
                return redirect(url_for(
                    'prestasi_siswa.index',
                    tahun=periode.kode
                ))

            except Exception:
                db.session.rollback()
                flash('Terjadi kesalahan saat menyimpan prestasi.', 'danger')

    return render_template(
        'siswa/prestasi_siswa.html',
        mode='tambah',
        daftar_siswa=daftar_siswa,
        periode=periode,
        semua_periode=TahunPelajaran.query.order_by(
            TahunPelajaran.kode.desc()
        ).all(),
        akses=akses,
        user=db.session.get(User, session.get('user_id')),
        active_page='prestasi_siswa',
        halaman_aktif=session.get('halaman_aktif', 'utama')
    )


# =====================================================
# EDIT PRESTASI
# =====================================================

@prestasi_siswa_bp.route('/ubah/<int:prestasi_id>', methods=['GET', 'POST'])
def ubah(prestasi_id):
    akses, redirect_response = periksa_akses()

    if redirect_response:
        return redirect_response

    if akses == 'lihat':
        abort(403)

    prestasi = db.session.get(PrestasiSiswa, prestasi_id)

    if not prestasi:
        abort(404)

    periode = TahunPelajaran.query.filter_by(
        kode=prestasi.tahun_pelajaran
    ).first()

    if not periode:
        flash('Periode prestasi tidak ditemukan.', 'danger')
        return redirect(url_for('prestasi_siswa.index'))

    daftar_siswa = ambil_siswa_yang_diizinkan(
        akses, prestasi.tahun_pelajaran
    )

    # Pembatasan siswa hanya berlaku untuk Wali Kelas.
    if akses == 'wali':
        if prestasi.siswa_id not in [s.id for s in daftar_siswa]:
            abort(403)

    if request.method == 'POST':
        siswa_id = request.form.get('siswa_id', type=int)
        siswa = next(
            (s for s in daftar_siswa if s.id == siswa_id),
            None
        )

        jenis = request.form.get('jenis', '').strip()
        tingkat = request.form.get('tingkat_prestasi', '').strip()
        tahun = request.form.get('tahun', type=int)

        if (
            not siswa
            or not request.form.get('judul', '').strip()
            or jenis not in ['Akademik', 'Nonakademik']
            or tingkat not in [
                'Sekolah', 'Kecamatan', 'Kabupaten',
                'Provinsi', 'Nasional', 'Internasional'
            ]
            or not tahun
        ):
            flash('Data prestasi tidak valid. Periksa kembali formulir.', 'danger')

        else:
            try:
                tanggal = request.form.get('tanggal', '').strip()

                prestasi.siswa_id = siswa.id
                prestasi.judul = request.form.get('judul').strip()
                prestasi.jenis = jenis
                prestasi.tingkat_prestasi = tingkat
                prestasi.peringkat = request.form.get('peringkat', '').strip() or None
                prestasi.tahun = tahun
                prestasi.tanggal = (
                    datetime.strptime(tanggal, '%Y-%m-%d').date()
                    if tanggal else None
                )
                prestasi.penyelenggara = request.form.get('penyelenggara', '').strip() or None
                prestasi.keterangan = request.form.get('keterangan', '').strip() or None

                db.session.commit()

                flash('Prestasi siswa berhasil diperbarui.', 'success')
                return redirect(url_for(
                    'prestasi_siswa.index',
                    tahun=prestasi.tahun_pelajaran
                ))

            except Exception:
                db.session.rollback()
                flash('Terjadi kesalahan saat memperbarui prestasi.', 'danger')

    return render_template(
        'siswa/prestasi_siswa.html',
        mode='ubah',
        prestasi=prestasi,
        daftar_siswa=daftar_siswa,
        periode=periode,
        semua_periode=TahunPelajaran.query.order_by(
            TahunPelajaran.kode.desc()
        ).all(),
        akses=akses,
        user=db.session.get(User, session.get('user_id')),
        active_page='prestasi_siswa',
        halaman_aktif=session.get('halaman_aktif', 'utama')
    )


@prestasi_siswa_bp.route(
    '/hapus/<int:prestasi_id>',
    methods=['POST']
)
def hapus(prestasi_id):

    prestasi = PrestasiSiswa.query.get_or_404(prestasi_id)

    tahun = request.args.get(
        'tahun',
        prestasi.tahun_pelajaran
    )

    db.session.delete(prestasi)
    db.session.commit()

    flash('Data prestasi berhasil dihapus.', 'success')

    return redirect(
        url_for('prestasi_siswa.index', tahun=tahun)
    )
