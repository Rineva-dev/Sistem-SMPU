
from flask import (
    Blueprint, render_template, request, redirect,
    url_for, session, flash, current_app
)
from functools import wraps
from decimal import Decimal, InvalidOperation
from datetime import date, time

from models import (
    db,
    User,
    JurnalMengajar,
    RiwayatKelas,
    Siswa,
    AbsensiJurnalMengajar,
    MataPelajaran,
    Kelas,
    Penilaian,
    PengaturanMapelKelas
)


absensi_siswa_bp = Blueprint(
    'absensi_siswa',
    __name__,
    template_folder='../../templates',
    url_prefix='/absensi-siswa'
)


# =========================================================
# AKSES KHUSUS GURU
# =========================================================
def guru_wajib(f):
    @wraps(f)
    def decorator(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('login.halaman_login'))

        if (
            session.get('jabatan') != 'Guru'
            and session.get('role') != 'Guru'
        ):
            flash('Halaman ini khusus guru.', 'danger')
            return redirect(url_for('dashboard.index'))

        return f(*args, **kwargs)

    return decorator


# =========================================================
# HELPER: VALIDASI JURNAL MILIK GURU LOGIN
# =========================================================
def ambil_jurnal_guru(jurnal_id):
    user_id = session.get('user_id')
    user_db = User.query.get(user_id) if user_id else None
    guru_data = user_db.guru if user_db else None

    if not guru_data:
        return None, None

    jurnal = JurnalMengajar.query.filter_by(
        id=jurnal_id,
        guru_id=guru_data.id
    ).first()

    return guru_data, jurnal


# =========================================================
# HELPER: DAFTAR SISWA SESUAI KELAS DAN TAHUN JURNAL
# =========================================================
def ambil_daftar_siswa(jurnal):
    riwayat_list = RiwayatKelas.query.filter_by(
        kelas_id=jurnal.kelas_id,
        tahun_pelajaran=jurnal.tahun_pelajaran
    ).join(
        Siswa,
        RiwayatKelas.siswa_id == Siswa.id
    ).order_by(
        Siswa.nama.asc()
    ).all()

    return [
        riwayat.siswa
        for riwayat in riwayat_list
        if riwayat.siswa
    ]


# =========================================================
# HELPER: CEK NILAI SISWA PADA PENILAIAN
# =========================================================
def penilaian_memiliki_nilai(penilaian):
    if not penilaian:
        return False

    try:
        return len(penilaian.daftar_nilai) > 0
    except (AttributeError, TypeError):
        return False


# =========================================================
# HALAMAN ABSENSI SISWA
# =========================================================
@absensi_siswa_bp.route('/<int:jurnal_id>')
@guru_wajib
def halaman_absensi(jurnal_id):

    guru_data, jurnal = ambil_jurnal_guru(jurnal_id)

    if not guru_data:
        flash('Data guru tidak ditemukan.', 'danger')
        return redirect(url_for('jurnal_mengajar.halaman_jurnal'))

    if not jurnal:
        flash(
            'Jurnal tidak ditemukan atau bukan milik Anda.',
            'danger'
        )
        return redirect(url_for('jurnal_mengajar.halaman_jurnal'))

    daftar_siswa = ambil_daftar_siswa(jurnal)

    absensi_list = AbsensiJurnalMengajar.query.filter_by(
        jurnal_id=jurnal.id
    ).all()

    absensi_map = {
        item.siswa_id: item
        for item in absensi_list
    }

    data_siswa = []

    for siswa in daftar_siswa:
        absensi = absensi_map.get(siswa.id)

        data_siswa.append({
            'id': siswa.id,
            'nis': siswa.nis,
            'nama': siswa.nama,
            'jenis_kelamin': siswa.jenis_kelamin,
            'status_absensi': absensi.status if absensi else None,
            'keterangan': absensi.keterangan if absensi else '',
            'nilai_partisipasi': (
                absensi.nilai_partisipasi if absensi else None
            ),
            'catatan_partisipasi': (
                absensi.catatan_partisipasi if absensi else ''
            )
        })

    # Ambil penilaian yang terhubung dengan jurnal.
    penilaian = Penilaian.query.filter_by(
        jurnal_id=jurnal.id
    ).first()

    ada_nilai_tugas = penilaian_memiliki_nilai(penilaian)

    user = {
        'nama': session.get('user_name', 'Guru'),
        'gelar_depan': guru_data.gelar_depan,
        'gelar_belakang': guru_data.gelar_belakang,
        'jabatan': session.get('jabatan', session.get('role', '')),
        'tugas_tambahan': session.get('daftar_tugas', []),
        'inisial': session.get('user_initials', 'G')
    }

    jumlah_status = {
        'hadir': sum(
            1 for s in data_siswa
            if s['status_absensi'] == 'hadir'
        ),
        'izin': sum(
            1 for s in data_siswa
            if s['status_absensi'] == 'izin'
        ),
        'sakit': sum(
            1 for s in data_siswa
            if s['status_absensi'] == 'sakit'
        ),
        'alpha': sum(
            1 for s in data_siswa
            if s['status_absensi'] == 'alpha'
        )
    }

    return render_template(
        'sections/guru/absensi_siswa.html',
        user=user,
        halaman_aktif='utama',
        active_page='jurnal_mengajar',
        jurnal=jurnal,
        mapel=MataPelajaran.query.get(jurnal.mata_pelajaran_id),
        kelas=Kelas.query.get(jurnal.kelas_id),
        daftar_siswa=data_siswa,
        total_siswa=len(data_siswa),
        total_absen=len(absensi_list),
        jumlah_status=jumlah_status,
        tahun_ajaran=jurnal.tahun_pelajaran,
        penilaian=penilaian,
        ada_nilai_tugas=ada_nilai_tugas
    )


# =========================================================
# EDIT JURNAL MENGAJAR DARI HALAMAN ABSENSI
# =========================================================
@absensi_siswa_bp.route(
    '/<int:jurnal_id>/edit-jurnal',
    methods=['POST']
)
@guru_wajib
def edit_jurnal(jurnal_id):

    guru_data, jurnal = ambil_jurnal_guru(jurnal_id)

    if not guru_data:
        flash('Data guru tidak ditemukan.', 'danger')
        return redirect(url_for('jurnal_mengajar.halaman_jurnal'))

    if not jurnal:
        flash(
            'Jurnal tidak ditemukan atau bukan milik Anda.',
            'danger'
        )
        return redirect(url_for('jurnal_mengajar.halaman_jurnal'))

    try:
        # -------------------------------------------------
        # 1. AMBIL DATA FORM DENGAN FALLBACK NILAI LAMA
        # -------------------------------------------------
        # Jika suatu field tidak dikirim oleh form,
        # gunakan nilai sebelumnya dari database.
        #
        # Jika field dikirim tetapi kosong, nilai kosong
        # tetap diproses sesuai aturan masing-masing field.

        form = request.form

        tanggal_raw = (
            form.get('tanggal')
            if 'tanggal' in form
            else (
                jurnal.tanggal.isoformat()
                if jurnal.tanggal else ''
            )
        )

        jam_mulai_raw = (
            form.get('jam_mulai')
            if 'jam_mulai' in form
            else str(jurnal.jam_mulai or '')[:5]
        )

        jam_selesai_raw = (
            form.get('jam_selesai')
            if 'jam_selesai' in form
            else str(jurnal.jam_selesai or '')[:5]
        )

        materi = (
            form.get('materi')
            if 'materi' in form
            else jurnal.materi
        )

        kegiatan = (
            form.get('kegiatan')
            if 'kegiatan' in form
            else jurnal.kegiatan
        )

        metode = (
            form.get('metode')
            if 'metode' in form
            else jurnal.metode
        )

        catatan = (
            form.get('catatan')
            if 'catatan' in form
            else jurnal.catatan
        )

        tanggal_raw = (tanggal_raw or '').strip()
        jam_mulai_raw = (jam_mulai_raw or '').strip()
        jam_selesai_raw = (jam_selesai_raw or '').strip()

        materi = (materi or '').strip()
        kegiatan = (kegiatan or '').strip()
        metode = (metode or '').strip()
        catatan = (catatan or '').strip()

        # -------------------------------------------------
        # 2. VALIDASI DATA JURNAL
        # -------------------------------------------------
        if not tanggal_raw:
            raise ValueError('Tanggal jurnal wajib diisi.')

        if not jam_mulai_raw or not jam_selesai_raw:
            raise ValueError('Waktu pembelajaran wajib diisi.')

        if not materi:
            raise ValueError('Materi pembelajaran wajib diisi.')

        if not kegiatan:
            raise ValueError('Kegiatan pembelajaran wajib diisi.')

        tanggal_baru = date.fromisoformat(tanggal_raw)

        jam_mulai_obj = time.fromisoformat(jam_mulai_raw)
        jam_selesai_obj = time.fromisoformat(jam_selesai_raw)

        if jam_selesai_obj <= jam_mulai_obj:
            raise ValueError(
                'Jam selesai harus lebih besar daripada jam mulai.'
            )

        # Kolom model berupa String(10), bukan TIME.
        jam_mulai_baru = jam_mulai_obj.strftime('%H:%M')
        jam_selesai_baru = jam_selesai_obj.strftime('%H:%M')

        # -------------------------------------------------
        # 3. CEK JURNAL GANDA
        # -------------------------------------------------
        jurnal_ganda = JurnalMengajar.query.filter(
            JurnalMengajar.jadwal_id == jurnal.jadwal_id,
            JurnalMengajar.tanggal == tanggal_baru,
            JurnalMengajar.id != jurnal.id
        ).first()

        if jurnal_ganda:
            raise ValueError(
                'Sudah ada jurnal lain pada jadwal dan tanggal tersebut.'
            )

        # -------------------------------------------------
        # 4. AMBIL PENILAIAN YANG TERHUBUNG
        # -------------------------------------------------
        penilaian = Penilaian.query.filter_by(
            jurnal_id=jurnal.id
        ).first()

        ada_nilai_lama = penilaian_memiliki_nilai(penilaian)

        # -------------------------------------------------
        # 5. TENTUKAN PILIHAN TUGAS
        # -------------------------------------------------
        # Jika field ada_tugas tidak dikirim, pertahankan
        # kondisi tugas yang sudah tersimpan.

        if 'ada_tugas' in form:
            pilihan_tugas = (
                form.get('ada_tugas') or ''
            ).strip().lower()
        else:
            pilihan_tugas = 'ya' if penilaian else 'tidak'

        if pilihan_tugas not in {'ya', 'tidak'}:
            raise ValueError('Pilihan penugasan tidak valid.')

        # -------------------------------------------------
        # 6. AMBIL DATA TUGAS DENGAN FALLBACK
        # -------------------------------------------------
        tugas_judul = (
            form.get('tugas_judul')
            if 'tugas_judul' in form
            else (penilaian.judul if penilaian else '')
        )

        tugas_jenis = (
            form.get('tugas_jenis')
            if 'tugas_jenis' in form
            else (penilaian.jenis if penilaian else 'tugas')
        )

        tugas_bentuk = (
            form.get('tugas_bentuk')
            if 'tugas_bentuk' in form
            else (
                penilaian.bentuk_tugas
                if penilaian else 'individu'
            )
        )

        tugas_deskripsi = (
            form.get('tugas_deskripsi')
            if 'tugas_deskripsi' in form
            else (
                penilaian.deskripsi
                if penilaian else ''
            )
        )

        tugas_judul = (tugas_judul or '').strip()
        tugas_jenis = (tugas_jenis or '').strip().lower()
        tugas_bentuk = (tugas_bentuk or '').strip().lower()
        tugas_deskripsi = (tugas_deskripsi or '').strip()

        # -------------------------------------------------
        # 7. VALIDASI TUGAS
        # -------------------------------------------------
        if pilihan_tugas == 'ya':

            if not tugas_judul:
                raise ValueError('Judul tugas wajib diisi.')

            if len(tugas_judul) > 150:
                raise ValueError(
                    'Judul tugas maksimal 150 karakter.'
                )

            if tugas_jenis not in {'tugas', 'kuis', 'praktik'}:
                raise ValueError('Jenis tugas tidak valid.')

            if tugas_bentuk not in {'individu', 'kelompok'}:
                raise ValueError('Bentuk tugas tidak valid.')

        # -------------------------------------------------
        # 8. LINDUNGI PENILAIAN YANG SUDAH MEMILIKI NILAI
        # -------------------------------------------------
        if pilihan_tugas == 'tidak' and ada_nilai_lama:
            raise ValueError(
                'Tugas tidak dapat dihapus karena sudah memiliki '
                'nilai siswa.'
            )

        # -------------------------------------------------
        # 9. PERBARUI JURNAL
        # -------------------------------------------------
        jurnal.tanggal = tanggal_baru
        jurnal.jam_mulai = jam_mulai_baru
        jurnal.jam_selesai = jam_selesai_baru
        jurnal.materi = materi
        jurnal.kegiatan = kegiatan
        jurnal.metode = metode or None
        jurnal.catatan = catatan or None

        # -------------------------------------------------
        # 10. PERBARUI / TAMBAH / HAPUS PENILAIAN
        # -------------------------------------------------
        if pilihan_tugas == 'ya':

            if penilaian:
                # Pertahankan ID penilaian dan seluruh nilai siswa.
                # Hanya metadata yang diperbarui.

                penilaian.judul = tugas_judul
                penilaian.jenis = tugas_jenis
                penilaian.bentuk_tugas = tugas_bentuk
                penilaian.deskripsi = tugas_deskripsi or None
                penilaian.tanggal = tanggal_baru

            else:
                # Buat tugas baru berdasarkan pengaturan mapel
                # milik guru, kelas, dan tahun pelajaran jurnal.

                pengaturan = PengaturanMapelKelas.query.filter_by(
                    guru_id=jurnal.guru_id,
                    mata_pelajaran_id=jurnal.mata_pelajaran_id,
                    kelas_id=jurnal.kelas_id,
                    tahun_pelajaran=jurnal.tahun_pelajaran
                ).first()

                if not pengaturan:
                    raise ValueError(
                        'Pengaturan mata pelajaran untuk guru dan kelas '
                        'ini tidak ditemukan. Tugas baru belum dapat dibuat.'
                    )

                penilaian_baru = Penilaian(
                    jurnal_id=jurnal.id,
                    pengaturan_mapel_kelas_id=pengaturan.id,
                    guru_id=jurnal.guru_id,
                    tahun_pelajaran=jurnal.tahun_pelajaran,
                    jenis=tugas_jenis,
                    judul=tugas_judul,
                    deskripsi=tugas_deskripsi or None,
                    tanggal=tanggal_baru,
                    nilai_maksimal=100,
                    bobot=0,
                    status='aktif',
                    bentuk_tugas=tugas_bentuk
                )

                db.session.add(penilaian_baru)

        elif pilihan_tugas == 'tidak' and penilaian:
            # Hanya boleh menghapus jika belum ada nilai siswa.
            if ada_nilai_lama:
                raise ValueError(
                    'Tugas tidak dapat dihapus karena sudah memiliki '
                    'nilai siswa.'
                )

            db.session.delete(penilaian)

        # -------------------------------------------------
        # 11. SIMPAN PERUBAHAN
        # -------------------------------------------------
        db.session.commit()

        flash(
            'Jurnal mengajar berhasil diperbarui. '
            'Data absensi dan nilai siswa tetap dipertahankan.',
            'success'
        )

    except (ValueError, InvalidOperation) as e:
        db.session.rollback()
        flash(str(e), 'warning')

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            'Gagal memperbarui jurnal ID %s',
            jurnal_id
        )

        flash(
            'Terjadi kesalahan saat memperbarui jurnal. '
            'Silakan periksa log aplikasi.',
            'danger'
        )

    return redirect(
        url_for(
            'absensi_siswa.halaman_absensi',
            jurnal_id=jurnal_id
        )
    )



# =========================================================
# SIMPAN / PERBARUI ABSENSI DAN PARTISIPASI SISWA
# =========================================================
@absensi_siswa_bp.route('/<int:jurnal_id>/simpan', methods=['POST'])
@guru_wajib
def simpan_absensi(jurnal_id):

    guru_data, jurnal = ambil_jurnal_guru(jurnal_id)

    if not guru_data:
        flash('Data guru tidak ditemukan.', 'danger')
        return redirect(url_for('jurnal_mengajar.halaman_jurnal'))

    if not jurnal:
        flash(
            'Jurnal tidak ditemukan atau bukan milik Anda.',
            'danger'
        )
        return redirect(url_for('jurnal_mengajar.halaman_jurnal'))

    daftar_siswa = ambil_daftar_siswa(jurnal)
    siswa_valid = {siswa.id for siswa in daftar_siswa}

    status_valid = {'hadir', 'izin', 'sakit', 'alpha'}

    try:
        if not daftar_siswa:
            flash(
                'Belum ada siswa yang terdaftar pada kelas ini '
                'di tahun pelajaran jurnal tersebut.',
                'warning'
            )
            return redirect(
                url_for(
                    'absensi_siswa.halaman_absensi',
                    jurnal_id=jurnal.id
                )
            )

        data_absensi = []

        # 1. VALIDASI SEMUA DATA SEBELUM DISIMPAN
        for siswa_id in siswa_valid:

            status = (
                request.form.get(f'status_{siswa_id}') or ''
            ).strip().lower()

            keterangan = (
                request.form.get(f'keterangan_{siswa_id}') or ''
            ).strip()

            if status not in status_valid:
                raise ValueError(
                    f'Status absensi siswa ID {siswa_id} tidak valid.'
                )

            nilai_partisipasi = None
            catatan_partisipasi = None

            if status == 'hadir':

                nilai_raw = (
                    request.form.get(f'partisipasi_{siswa_id}') or ''
                ).strip()

                catatan_partisipasi = (
                    request.form.get(
                        f'catatan_partisipasi_{siswa_id}'
                    ) or ''
                ).strip() or None

                if nilai_raw:
                    try:
                        nilai_partisipasi = Decimal(nilai_raw)
                    except InvalidOperation:
                        raise ValueError(
                            f'Nilai partisipasi siswa ID {siswa_id} '
                            'harus berupa angka.'
                        )

                    if (
                        not nilai_partisipasi.is_finite()
                        or nilai_partisipasi < 0
                        or nilai_partisipasi > 100
                    ):
                        raise ValueError(
                            f'Nilai partisipasi siswa ID {siswa_id} '
                            'harus antara 0 sampai 100.'
                        )

            data_absensi.append({
                'siswa_id': siswa_id,
                'status': status,
                'keterangan': keterangan or None,
                'nilai_partisipasi': nilai_partisipasi,
                'catatan_partisipasi': catatan_partisipasi
            })

        # 2. AMBIL ABSENSI YANG SUDAH ADA
        absensi_lama = AbsensiJurnalMengajar.query.filter_by(
            jurnal_id=jurnal.id
        ).all()

        absensi_map = {
            item.siswa_id: item
            for item in absensi_lama
        }

        # 3. SIMPAN / PERBARUI ABSENSI
        for item in data_absensi:

            absensi = absensi_map.get(item['siswa_id'])

            if not absensi:
                absensi = AbsensiJurnalMengajar(
                    jurnal_id=jurnal.id,
                    siswa_id=item['siswa_id']
                )
                db.session.add(absensi)

            absensi.status = item['status']
            absensi.keterangan = item['keterangan']
            absensi.nilai_partisipasi = item['nilai_partisipasi']
            absensi.catatan_partisipasi = item['catatan_partisipasi']

        # 4. SIMPAN TRANSAKSI
        db.session.commit()

        flash(
            f'Absensi dan data partisipasi {len(data_absensi)} '
            'siswa berhasil disimpan.',
            'success'
        )

    except ValueError as e:
        db.session.rollback()
        flash(str(e), 'warning')

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            'Gagal menyimpan absensi untuk jurnal ID %s',
            jurnal.id
        )

        flash(
            'Gagal menyimpan absensi. Silakan periksa kembali.',
            'danger'
        )

    return redirect(
        url_for(
            'absensi_siswa.halaman_absensi',
            jurnal_id=jurnal.id
        )
    )
