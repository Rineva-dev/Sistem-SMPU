
from flask import (
    Blueprint,
    render_template,
    session,
    redirect,
    url_for,
    flash,
    request
)

from sqlalchemy.orm import joinedload

from models import (
    db,
    User,
    Guru,
    TahunPelajaran,
    PengaturanMapelKelas,
    MataPelajaran,
    JadwalPelajaran,
    TujuanPembelajaran,
    KriteriaKetercapaianTP,
    RentangKetercapaianTP,
    Penilaian,
    PenilaianTP,
    NilaiTP,
    NilaiSiswa,
    CapaianTP,
    Siswa,
    RiwayatKelas,
)

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from routes.sections.guru.capaian_tp import hitung_dan_simpan_capaian_tp

from flask import current_app

# =========================================================
# BLUEPRINT KELOLA TP
# =========================================================

kelola_tp_bp = Blueprint(
    'kelola_tp',
    __name__,
    url_prefix='/nilai/guru'
)


# =========================================================
# KONTEKS GURU DAN TAHUN PELAJARAN
# =========================================================

def get_guru_tp_context():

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
# VALIDASI PENUGASAN GURU
# =========================================================

def query_penugasan_tp_valid(guru, tahun_aktif):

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


def get_penugasan_tp_valid(penugasan_id, guru, tahun_aktif):

    return (
        query_penugasan_tp_valid(guru, tahun_aktif)
        .filter(
            PengaturanMapelKelas.id == penugasan_id
        )
        .first()
    )


# =========================================================
# HALAMAN KELOLA TP
# =========================================================

@kelola_tp_bp.route(
    '/penugasan/<int:penugasan_id>/tp',
    methods=['GET', 'POST']
)
def kelola_tp(penugasan_id):

    # -----------------------------------------------------
    # 1. VALIDASI AKUN GURU
    # -----------------------------------------------------

    user, guru, tahun_aktif, response = (
        get_guru_tp_context()
    )

    if response:
        return response

    if not tahun_aktif:
        flash(
            'Tahun pelajaran aktif belum tersedia.',
            'warning'
        )
        return redirect(
            url_for('input_nilai_guru.index')
        )

    # -----------------------------------------------------
    # 2. VALIDASI PENUGASAN
    # -----------------------------------------------------

    penugasan = get_penugasan_tp_valid(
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
    # 3. TAMBAH TUJUAN PEMBELAJARAN
    # -----------------------------------------------------

    if request.method == 'POST':

        kode = request.form.get(
            'kode', ''
        ).strip()

        tujuan = request.form.get(
            'tujuan', ''
        ).strip()

        deskripsi = request.form.get(
            'deskripsi', ''
        ).strip()

        if not tujuan:
            flash(
                'Tujuan Pembelajaran wajib diisi.',
                'danger'
            )

        elif len(kode) > 30:
            flash(
                'Kode TP maksimal 30 karakter.',
                'danger'
            )

        elif len(tujuan) > 10000:
            flash(
                'Tujuan Pembelajaran terlalu panjang.',
                'danger'
            )

        elif len(deskripsi) > 10000:
            flash(
                'Deskripsi TP terlalu panjang.',
                'danger'
            )

        else:

            kode = kode or None

            # Cek kode hanya dalam penugasan yang sama.
            kode_sudah_ada = False

            if kode:
                kode_sudah_ada = (
                    TujuanPembelajaran.query
                    .filter_by(
                        pengaturan_mapel_kelas_id=penugasan.id,
                        kode=kode
                    )
                    .first()
                    is not None
                )

            if kode_sudah_ada:
                flash(
                    f'Kode TP {kode} sudah digunakan pada penugasan ini.',
                    'danger'
                )

            else:

                urutan_terakhir = (
                    db.session.query(
                        db.func.max(TujuanPembelajaran.urutan)
                    )
                    .filter_by(
                        pengaturan_mapel_kelas_id=penugasan.id
                    )
                    .scalar()
                ) or 0

                tp = TujuanPembelajaran(
                    pengaturan_mapel_kelas_id=penugasan.id,
                    kode=kode,
                    urutan=urutan_terakhir + 1,
                    tujuan=tujuan,
                    deskripsi=deskripsi or None,
                    status='aktif'
                )

                try:
                    db.session.add(tp)
                    db.session.commit()

                    flash(
                        'Tujuan Pembelajaran berhasil ditambahkan.',
                        'success'
                    )

                    return redirect(
                        url_for(
                            'kelola_tp.kelola_tp',
                            penugasan_id=penugasan.id
                        )
                    )

                except Exception:
                    db.session.rollback()

                    flash(
                        'Gagal menyimpan Tujuan Pembelajaran.',
                        'danger'
                    )

    # -----------------------------------------------------
    # 4. AMBIL DAFTAR TP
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

    # -----------------------------------------------------
    # 5. TAMPILKAN HALAMAN
    # -----------------------------------------------------

    return render_template(
        'sections/guru/kelola_tp.html',

        user=user,
        guru=guru,
        tahun_aktif=tahun_aktif,

        penugasan=penugasan,
        daftar_tp=daftar_tp,

        total_tp=len(daftar_tp),

        active_page='nilai_guru',
        halaman_aktif='utama'
    )


@kelola_tp_bp.route(
    '/penugasan/<int:penugasan_id>/tp/<int:tp_id>/edit',
    methods=['POST']
)
def edit_tp(penugasan_id, tp_id):
    user, guru, tahun_aktif, response = get_guru_tp_context()

    if response:
        return response

    if not tahun_aktif:
        flash('Tahun pelajaran aktif belum tersedia.', 'warning')
        return redirect(url_for('input_nilai_guru.index'))

    penugasan = get_penugasan_tp_valid(
        penugasan_id, guru, tahun_aktif
    )

    if not penugasan:
        flash('Penugasan tidak ditemukan.', 'danger')
        return redirect(url_for('input_nilai_guru.index'))

    tp = TujuanPembelajaran.query.filter_by(
        id=tp_id,
        pengaturan_mapel_kelas_id=penugasan.id
    ).first()

    if not tp:
        flash('Tujuan Pembelajaran tidak ditemukan.', 'danger')
        return redirect(url_for(
            'kelola_tp.kelola_tp',
            penugasan_id=penugasan.id
        ))

    kode = request.form.get('kode', '').strip() or None
    tujuan = request.form.get('tujuan', '').strip()
    deskripsi = request.form.get('deskripsi', '').strip()

    if not tujuan:
        flash('Rumusan TP wajib diisi.', 'danger')

    elif len(kode or '') > 30:
        flash('Kode TP maksimal 30 karakter.', 'danger')

    elif len(tujuan) > 10000 or len(deskripsi) > 10000:
        flash('Teks terlalu panjang.', 'danger')

    else:
        duplikat = None

        if kode:
            duplikat = TujuanPembelajaran.query.filter(
                TujuanPembelajaran.pengaturan_mapel_kelas_id == penugasan.id,
                TujuanPembelajaran.kode == kode,
                TujuanPembelajaran.id != tp.id
            ).first()

        if duplikat:
            flash(f'Kode TP {kode} sudah digunakan.', 'danger')
        else:
            try:
                tp.kode = kode
                tp.tujuan = tujuan
                tp.deskripsi = deskripsi or None

                db.session.commit()

                flash('Tujuan Pembelajaran berhasil diperbarui.', 'success')

            except Exception:
                db.session.rollback()
                flash('Gagal memperbarui TP.', 'danger')

    return redirect(url_for(
        'kelola_tp.kelola_tp',
        penugasan_id=penugasan.id
    ))

@kelola_tp_bp.route(
    '/penugasan/<int:penugasan_id>/tp/<int:tp_id>/status',
    methods=['POST']
)
def ubah_status_tp(penugasan_id, tp_id):
    user, guru, tahun_aktif, response = get_guru_tp_context()

    if response:
        return response

    if not tahun_aktif:
        flash('Tahun pelajaran aktif belum tersedia.', 'warning')
        return redirect(url_for('input_nilai_guru.index'))

    penugasan = get_penugasan_tp_valid(
        penugasan_id, guru, tahun_aktif
    )

    if not penugasan:
        flash('Penugasan tidak ditemukan.', 'danger')
        return redirect(url_for('input_nilai_guru.index'))

    tp = TujuanPembelajaran.query.filter_by(
        id=tp_id,
        pengaturan_mapel_kelas_id=penugasan.id
    ).first()

    if not tp:
        flash('TP tidak ditemukan.', 'danger')
    else:
        try:
            tp.status = 'nonaktif' if tp.status == 'aktif' else 'aktif'
            db.session.commit()

            flash(
                'Status TP berhasil diperbarui.',
                'success'
            )

        except Exception:
            db.session.rollback()
            flash('Gagal mengubah status TP.', 'danger')

    return redirect(url_for(
        'kelola_tp.kelola_tp',
        penugasan_id=penugasan.id
    ))

@kelola_tp_bp.route(
    '/penugasan/<int:penugasan_id>/tp/<int:tp_id>/kktp',
    methods=['GET', 'POST']
)
def kelola_kktp(penugasan_id, tp_id):
    user, guru, tahun_aktif, response = get_guru_tp_context()

    if response:
        return response

    if not tahun_aktif:
        flash('Tahun pelajaran aktif belum tersedia.', 'warning')
        return redirect(url_for('input_nilai_guru.index'))

    penugasan = get_penugasan_tp_valid(
        penugasan_id, guru, tahun_aktif
    )

    if not penugasan:
        flash('Penugasan tidak ditemukan.', 'danger')
        return redirect(url_for('input_nilai_guru.index'))

    tp = TujuanPembelajaran.query.filter_by(
        id=tp_id,
        pengaturan_mapel_kelas_id=penugasan.id
    ).first()

    if not tp:
        flash('TP tidak ditemukan.', 'danger')
        return redirect(url_for(
            'kelola_tp.kelola_tp',
            penugasan_id=penugasan.id
        ))

    if request.method == 'POST':
        indikator = request.form.get('indikator', '').strip()
        deskripsi = request.form.get(
            'deskripsi_ketercapaian', ''
        ).strip()

        if not indikator:
            flash('Indikator KKTP wajib diisi.', 'danger')

        elif len(indikator) > 200:
            flash('Indikator maksimal 200 karakter.', 'danger')

        elif not deskripsi:
            flash('Deskripsi ketercapaian wajib diisi.', 'danger')

        elif len(deskripsi) > 10000:
            flash('Deskripsi terlalu panjang.', 'danger')

        else:
            urutan_terakhir = (
                db.session.query(
                    db.func.max(KriteriaKetercapaianTP.urutan)
                )
                .filter_by(tujuan_pembelajaran_id=tp.id)
                .scalar()
            ) or 0

            kriteria = KriteriaKetercapaianTP(
                tujuan_pembelajaran_id=tp.id,
                urutan=urutan_terakhir + 1,
                indikator=indikator,
                deskripsi_ketercapaian=deskripsi
            )

            try:
                db.session.add(kriteria)
                db.session.commit()

                flash('Kriteria KKTP berhasil ditambahkan.', 'success')

                return redirect(url_for(
                    'kelola_tp.kelola_kktp',
                    penugasan_id=penugasan.id,
                    tp_id=tp.id
                ))

            except Exception:
                db.session.rollback()
                flash('Gagal menyimpan kriteria KKTP.', 'danger')

    daftar_kriteria = (
        KriteriaKetercapaianTP.query
        .filter_by(tujuan_pembelajaran_id=tp.id)
        .order_by(
            KriteriaKetercapaianTP.urutan.asc(),
            KriteriaKetercapaianTP.id.asc()
        )
        .all()
    )

    return render_template(
        'sections/guru/kelola_kktp.html',
        user=user,
        guru=guru,
        tahun_aktif=tahun_aktif,
        penugasan=penugasan,
        tp=tp,
        daftar_kriteria=daftar_kriteria,
        active_page='nilai_guru',
        halaman_aktif='utama'
    )

@kelola_tp_bp.route(
    '/penugasan/<int:penugasan_id>/tp/<int:tp_id>/kktp/<int:kriteria_id>/edit',
    methods=['POST']
)
def edit_kktp(penugasan_id, tp_id, kriteria_id):
    user, guru, tahun_aktif, response = get_guru_tp_context()

    if response:
        return response

    if not tahun_aktif:
        flash('Tahun pelajaran aktif belum tersedia.', 'warning')
        return redirect(url_for('input_nilai_guru.index'))

    penugasan = get_penugasan_tp_valid(
        penugasan_id, guru, tahun_aktif
    )

    if not penugasan:
        flash('Penugasan tidak ditemukan.', 'danger')
        return redirect(url_for('input_nilai_guru.index'))

    tp = TujuanPembelajaran.query.filter_by(
        id=tp_id,
        pengaturan_mapel_kelas_id=penugasan.id
    ).first()

    if not tp:
        flash('TP tidak ditemukan.', 'danger')
        return redirect(url_for(
            'kelola_tp.kelola_tp',
            penugasan_id=penugasan.id
        ))

    kriteria = KriteriaKetercapaianTP.query.filter_by(
        id=kriteria_id,
        tujuan_pembelajaran_id=tp.id
    ).first()

    if not kriteria:
        flash('Kriteria KKTP tidak ditemukan.', 'danger')
    else:
        indikator = request.form.get('indikator', '').strip()
        deskripsi = request.form.get(
            'deskripsi_ketercapaian', ''
        ).strip()

        if not indikator or not deskripsi:
            flash('Indikator dan deskripsi wajib diisi.', 'danger')

        elif len(indikator) > 200 or len(deskripsi) > 10000:
            flash('Teks melebihi batas maksimal.', 'danger')

        else:
            try:
                kriteria.indikator = indikator
                kriteria.deskripsi_ketercapaian = deskripsi

                db.session.commit()

                flash('Kriteria KKTP berhasil diperbarui.', 'success')

            except Exception:
                db.session.rollback()
                flash('Gagal memperbarui KKTP.', 'danger')

    return redirect(url_for(
        'kelola_tp.kelola_kktp',
        penugasan_id=penugasan.id,
        tp_id=tp.id
    ))


@kelola_tp_bp.route(
    '/penugasan/<int:penugasan_id>/tp/<int:tp_id>/kktp/<int:kriteria_id>/hapus',
    methods=['POST']
)
def hapus_kktp(penugasan_id, tp_id, kriteria_id):
    user, guru, tahun_aktif, response = get_guru_tp_context()

    if response:
        return response

    if not tahun_aktif:
        flash('Tahun pelajaran aktif belum tersedia.', 'warning')
        return redirect(url_for('input_nilai_guru.index'))

    penugasan = get_penugasan_tp_valid(
        penugasan_id, guru, tahun_aktif
    )

    if not penugasan:
        flash('Penugasan tidak ditemukan.', 'danger')
        return redirect(url_for('input_nilai_guru.index'))

    tp = TujuanPembelajaran.query.filter_by(
        id=tp_id,
        pengaturan_mapel_kelas_id=penugasan.id
    ).first()

    if not tp:
        flash('TP tidak ditemukan.', 'danger')
        return redirect(url_for(
            'kelola_tp.kelola_tp',
            penugasan_id=penugasan.id
        ))

    kriteria = KriteriaKetercapaianTP.query.filter_by(
        id=kriteria_id,
        tujuan_pembelajaran_id=tp.id
    ).first()

    if not kriteria:
        flash('Kriteria KKTP tidak ditemukan.', 'danger')
    else:
        try:
            db.session.delete(kriteria)
            db.session.commit()
            flash('Kriteria KKTP berhasil dihapus.', 'success')

        except Exception:
            db.session.rollback()
            flash('Gagal menghapus kriteria KKTP.', 'danger')

    return redirect(url_for(
        'kelola_tp.kelola_kktp',
        penugasan_id=penugasan.id,
        tp_id=tp.id
    ))


# =========================================================
# PEMETAAN PENILAIAN DENGAN TUJUAN PEMBELAJARAN
# =========================================================

@kelola_tp_bp.route(
    '/penugasan/<int:penugasan_id>/penilaian/<int:penilaian_id>/tp',
    methods=['GET', 'POST']
)
def pemetaan_tp_penilaian(penugasan_id, penilaian_id):

    # -----------------------------------------------------
    # 1. VALIDASI AKUN GURU
    # -----------------------------------------------------

    user, guru, tahun_aktif, response = get_guru_tp_context()

    if response:
        return response

    if not tahun_aktif:
        flash('Tahun pelajaran aktif belum tersedia.', 'warning')
        return redirect(url_for('input_nilai_guru.index'))

    # -----------------------------------------------------
    # 2. VALIDASI PENUGASAN
    # -----------------------------------------------------

    penugasan = get_penugasan_tp_valid(
        penugasan_id,
        guru,
        tahun_aktif
    )

    if not penugasan:
        flash('Penugasan tidak ditemukan atau bukan hak akses Anda.', 'danger')
        return redirect(url_for('input_nilai_guru.index'))

    # -----------------------------------------------------
    # 3. VALIDASI PENILAIAN
    # -----------------------------------------------------

    penilaian = Penilaian.query.filter_by(
        id=penilaian_id,
        pengaturan_mapel_kelas_id=penugasan.id,
        guru_id=guru.id,
        tahun_pelajaran=tahun_aktif.kode
    ).first()

    if not penilaian:
        flash(
            'Penilaian tidak ditemukan atau bukan milik penugasan Anda.',
            'danger'
        )
        return redirect(url_for(
            'kelola_tp.kelola_tp',
            penugasan_id=penugasan.id
        ))

    # UAS tidak lagi menggunakan pemetaan TP.
    if penilaian.jenis in ('uts', 'uas'):
        jenis_label = penilaian.jenis.upper()

        flash(
            f'{jenis_label} menggunakan input nilai langsung 0–100, '
            'tanpa pemetaan TP.',
            'info'
        )

        return redirect(url_for(
            f'kelola_tp.input_nilai_{penilaian.jenis}',
            penugasan_id=penugasan.id,
            penilaian_id=penilaian.id
        ))

    # -----------------------------------------------------
    # 4. AMBIL TP PADA PENUGASAN INI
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

    # -----------------------------------------------------
    # 5. AMBIL PEMETAAN YANG SUDAH ADA
    # -----------------------------------------------------

    pemetaan_lama = (
        PenilaianTP.query
        .join(
            TujuanPembelajaran,
            PenilaianTP.tujuan_pembelajaran_id
            == TujuanPembelajaran.id
        )
        .filter(
            PenilaianTP.penilaian_id == penilaian.id,
            TujuanPembelajaran.pengaturan_mapel_kelas_id
            == penugasan.id
        )
        .all()
    )

    pemetaan_by_tp = {
        item.tujuan_pembelajaran_id: item
        for item in pemetaan_lama
    }

    # -----------------------------------------------------
    # DEFAULT PEMETAAN UAS
    # -----------------------------------------------------

    # Jika UAS belum pernah dipetakan,
    # seluruh TP aktif otomatis dipilih.
    #
    # Ini hanya pilihan awal di halaman.
    # Belum disimpan ke database sampai guru menekan tombol simpan.

    pemetaan_awal_otomatis = (
        penilaian.jenis == 'uas'
        and len(pemetaan_lama) == 0
    )

    if pemetaan_awal_otomatis:

        tp_default_uas = {
            tp.id
            for tp in daftar_tp
            if tp.status == 'aktif'
        }

    else:

        tp_default_uas = set(pemetaan_by_tp.keys())

    # -----------------------------------------------------
    # 6. SIMPAN PEMETAAN
    # -----------------------------------------------------

    if request.method == 'POST':

        tp_ids_raw = request.form.getlist('tp_ids')

        # Wajib memilih minimal satu TP.
        if not tp_ids_raw:
            flash(
                'Pilih minimal satu Tujuan Pembelajaran sebelum menyimpan pemetaan.',
                'warning'
            )
            return redirect(request.url)

        try:
            tp_ids = {
                int(value)
                for value in tp_ids_raw
            }
        except (TypeError, ValueError):
            flash('Pilihan Tujuan Pembelajaran tidak valid.', 'danger')
            return redirect(request.url)

        # Pastikan seluruh TP berasal dari penugasan ini.
        tp_valid = (
            TujuanPembelajaran.query
            .filter(
                TujuanPembelajaran.pengaturan_mapel_kelas_id == penugasan.id,
                TujuanPembelajaran.id.in_(tp_ids)
            )
            .all()
            if tp_ids else []
        )

        tp_valid_ids = {
            tp.id for tp in tp_valid
        }

        if tp_valid_ids != tp_ids:
            flash(
                'Ada TP yang tidak valid atau bukan milik penugasan ini.',
                'danger'
            )
            return redirect(request.url)

        # TP nonaktif tidak boleh ditambahkan sebagai pemetaan baru.
        for tp in tp_valid:
            if (
                tp.status != 'aktif'
                and tp.id not in pemetaan_by_tp
            ):
                flash(
                    f'TP {tp.kode or tp.id} sudah nonaktif dan tidak dapat '
                    'ditambahkan ke penilaian baru.',
                    'warning'
                )
                return redirect(request.url)

        # Periksa apakah pemetaan lama yang akan dilepas
        # sudah memiliki bukti nilai TP.
        tp_dilepas = (
            set(pemetaan_by_tp.keys()) - tp_ids
        )

        pemetaan_memiliki_nilai = []

        for tp_id in tp_dilepas:
            pemetaan = pemetaan_by_tp[tp_id]

            if pemetaan.daftar_nilai_tp:
                pemetaan_memiliki_nilai.append(
                    pemetaan.tujuan_pembelajaran.kode
                    or f'TP #{tp_id}'
                )

        if pemetaan_memiliki_nilai:
            flash(
                'Pemetaan berikut tidak dapat dilepas karena sudah '
                'memiliki data nilai TP: '
                + ', '.join(pemetaan_memiliki_nilai),
                'danger'
            )
            return redirect(request.url)

        # -------------------------------------------------
        # SIMPAN PERUBAHAN
        # -------------------------------------------------

        try:
            # Hapus pemetaan lama yang belum memiliki nilai TP.
            for tp_id in tp_dilepas:
                db.session.delete(pemetaan_by_tp[tp_id])

            # Tambahkan pemetaan baru.
            for tp_id in tp_ids:
                if tp_id not in pemetaan_by_tp:
                    db.session.add(
                        PenilaianTP(
                            penilaian_id=penilaian.id,
                            tujuan_pembelajaran_id=tp_id
                        )
                    )

            db.session.commit()

            flash(
                'Pemetaan Tujuan Pembelajaran berhasil disimpan.',
                'success'
            )

            return redirect(url_for(
                'kelola_tp.pemetaan_tp_penilaian',
                penugasan_id=penugasan.id,
                penilaian_id=penilaian.id
            ))

        except Exception:
            db.session.rollback()
            flash(
                'Gagal menyimpan pemetaan Tujuan Pembelajaran.',
                'danger'
            )

    # -----------------------------------------------------
    # 7. TAMPILKAN HALAMAN
    # -----------------------------------------------------

    pemetaan_aktif = (
        PenilaianTP.query
        .join(
            TujuanPembelajaran,
            PenilaianTP.tujuan_pembelajaran_id
            == TujuanPembelajaran.id
        )
        .filter(
            PenilaianTP.penilaian_id == penilaian.id,
            TujuanPembelajaran.pengaturan_mapel_kelas_id
            == penugasan.id
        )
        .all()
    )

    if pemetaan_aktif:

        tp_terpilih = {
            item.tujuan_pembelajaran_id
            for item in pemetaan_aktif
        }

    else:

        tp_terpilih = tp_default_uas

    return render_template(
        'sections/guru/pemetaan_tp_penilaian.html',

        user=user,
        guru=guru,
        tahun_aktif=tahun_aktif,

        penugasan=penugasan,
        penilaian=penilaian,

        daftar_tp=daftar_tp,
        tp_terpilih=tp_terpilih,

        total_tp=len(daftar_tp),
        total_tp_terpilih=len(tp_terpilih),
        pemetaan_awal_otomatis=pemetaan_awal_otomatis,

        active_page='nilai_guru',
        halaman_aktif='utama'
    )

# =========================================================
# INPUT NILAI PER TUJUAN PEMBELAJARAN
# =========================================================

@kelola_tp_bp.route(
    '/penugasan/<int:penugasan_id>/penilaian/<int:penilaian_id>/tp/<int:tp_id>/nilai',
    methods=['GET', 'POST']
)
def input_nilai_tp(penugasan_id, penilaian_id, tp_id):

    # -----------------------------------------------------
    # 1. VALIDASI AKUN GURU
    # -----------------------------------------------------

    user, guru, tahun_aktif, response = get_guru_tp_context()

    if response:
        return response

    if not tahun_aktif:
        flash('Tahun pelajaran aktif belum tersedia.', 'warning')
        return redirect(url_for('input_nilai_guru.index'))

    # -----------------------------------------------------
    # 2. VALIDASI PENUGASAN DAN PENILAIAN
    # -----------------------------------------------------

    penugasan = get_penugasan_tp_valid(
        penugasan_id,
        guru,
        tahun_aktif
    )

    if not penugasan:
        flash('Penugasan tidak ditemukan atau bukan hak akses Anda.', 'danger')
        return redirect(url_for('input_nilai_guru.index'))

    penilaian = Penilaian.query.filter_by(
        id=penilaian_id,
        pengaturan_mapel_kelas_id=penugasan.id,
        guru_id=guru.id,
        tahun_pelajaran=tahun_aktif.kode
    ).first()

    if not penilaian:
        flash('Data penilaian tidak ditemukan.', 'danger')
        return redirect(url_for(
            'kelola_tp.kelola_tp',
            penugasan_id=penugasan.id
        ))

    # -----------------------------------------------------
    # 3. VALIDASI TP DAN PEMETAAN
    # -----------------------------------------------------

    tp = TujuanPembelajaran.query.filter_by(
        id=tp_id,
        pengaturan_mapel_kelas_id=penugasan.id
    ).first()

    if not tp:
        flash('Tujuan Pembelajaran tidak ditemukan.', 'danger')
        return redirect(url_for(
            'kelola_tp.kelola_tp',
            penugasan_id=penugasan.id
        ))

    pemetaan = PenilaianTP.query.filter_by(
        penilaian_id=penilaian.id,
        tujuan_pembelajaran_id=tp.id
    ).first()

    if not pemetaan:
        flash(
            'TP ini belum dipetakan ke kegiatan penilaian tersebut.',
            'warning'
        )
        return redirect(url_for(
            'kelola_tp.pemetaan_tp_penilaian',
            penugasan_id=penugasan.id,
            penilaian_id=penilaian.id
        ))

    # -----------------------------------------------------
    # 4. AMBIL SISWA DALAM KELAS DAN TAHUN AKTIF
    # -----------------------------------------------------

    daftar_siswa = (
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

    siswa_ids = [siswa.id for siswa in daftar_siswa]

    # -----------------------------------------------------
    # 5. SIMPAN NILAI DAN CATATAN PER SISWA
    # -----------------------------------------------------

    if request.method == 'POST':

        nilai_lama = {}

        if siswa_ids:

            nilai_lama = {
                item.siswa_id: item
                for item in NilaiTP.query.filter(
                    NilaiTP.penilaian_tp_id == pemetaan.id,
                    NilaiTP.siswa_id.in_(siswa_ids)
                ).all()
            }

        perubahan = []
        kesalahan = []

        for siswa in daftar_siswa:

            raw_nilai = request.form.get(
                f'nilai_{siswa.id}', ''
            ).strip().replace(',', '.')

            catatan = request.form.get(
                f'catatan_{siswa.id}', ''
            ).strip()

            if len(catatan) > 5000:
                kesalahan.append(
                    f'Catatan {siswa.nama} melebihi 5.000 karakter.'
                )
                continue

            # Kolom kosong tidak menghapus nilai lama.
            if not raw_nilai:

                data_nilai = nilai_lama.get(siswa.id)

                if data_nilai and catatan:
                    perubahan.append((
                        siswa.id,
                        data_nilai.nilai,
                        catatan
                    ))

                continue

            try:
                nilai = Decimal(raw_nilai)

                if not nilai.is_finite():
                    raise InvalidOperation

            except (InvalidOperation, ValueError):
                kesalahan.append(
                    f'Nilai {siswa.nama} bukan angka yang valid.'
                )
                continue

            if nilai < 0 or nilai > 100:
                kesalahan.append(
                    f'Nilai {siswa.nama} harus antara 0 sampai 100.'
                )
                continue

            perubahan.append((
                siswa.id,
                nilai,
                catatan
            ))

        if kesalahan:

            for pesan in kesalahan:
                flash(pesan, 'danger')

        elif not perubahan:

            flash(
                'Belum ada nilai yang diisi. Tidak ada perubahan disimpan.',
                'warning'
            )

        else:

            try:
                for siswa_id, nilai, catatan in perubahan:

                    data_nilai = nilai_lama.get(siswa_id)

                    if data_nilai:
                        data_nilai.nilai = nilai
                        data_nilai.catatan = catatan or None

                    else:
                        db.session.add(
                            NilaiTP(
                                penilaian_tp_id=pemetaan.id,
                                siswa_id=siswa_id,
                                nilai=nilai,
                                catatan=catatan or None
                            )
                        )

                # Perbarui rekap capaian TP seluruh siswa
                # berdasarkan seluruh aktivitas penilaian terkait.
                hitung_dan_simpan_capaian_tp(
                    penugasan_id=penugasan.id,
                    tp_id=tp.id,
                    siswa_ids=siswa_ids
                )

                db.session.commit()

                flash(
                    f'{len(perubahan)} nilai siswa berhasil disimpan '
                    'dan rekap capaian TP berhasil diperbarui.',
                    'success'
                )

                return redirect(url_for(
                    'kelola_tp.input_nilai_tp',
                    penugasan_id=penugasan.id,
                    penilaian_id=penilaian.id,
                    tp_id=tp.id
                ))

            except Exception:
                db.session.rollback()

                current_app.logger.exception(
                    "GAGAL MENYIMPAN NILAI TP | "
                    "Penugasan ID: %s | "
                    "Penilaian ID: %s | "
                    "TP ID: %s",
                    penugasan.id,
                    penilaian.id,
                    tp.id
                )

                flash(
                    'Terjadi kesalahan saat menyimpan nilai TP. '
                    'Silakan periksa log sistem.',
                    'danger'
                )

    # -----------------------------------------------------
    # 6. AMBIL NILAI PADA KEGIATAN INI
    # -----------------------------------------------------

    nilai_sekarang = (
        NilaiTP.query
        .filter(
            NilaiTP.penilaian_tp_id == pemetaan.id,
            NilaiTP.siswa_id.in_(siswa_ids)
        )
        .all()
        if siswa_ids else []
    )

    nilai_by_siswa = {
        item.siswa_id: item
        for item in nilai_sekarang
    }

    # -----------------------------------------------------
    # 7. AMBIL SELURUH RIWAYAT PENILAIAN TP INI
    # -----------------------------------------------------

    riwayat_tp = []

    if siswa_ids:

        riwayat_tp = (
            NilaiTP.query
            .join(
                PenilaianTP,
                NilaiTP.penilaian_tp_id == PenilaianTP.id
            )
            .join(
                Penilaian,
                PenilaianTP.penilaian_id == Penilaian.id
            )
            .options(
                joinedload(NilaiTP.penilaian_tp)
                .joinedload(PenilaianTP.penilaian)
            )
            .filter(
                PenilaianTP.tujuan_pembelajaran_id == tp.id,
                Penilaian.pengaturan_mapel_kelas_id == penugasan.id,
                Penilaian.guru_id == guru.id,
                Penilaian.tahun_pelajaran == tahun_aktif.kode,
                NilaiTP.siswa_id.in_(siswa_ids)
            )
            .order_by(
                Penilaian.id.asc(),
                NilaiTP.siswa_id.asc()
            )
            .all()
        )

    # -----------------------------------------------------
    # 8. HITUNG RATA-RATA SELURUH KEGIATAN PER SISWA
    # -----------------------------------------------------

    rekap_tp = {}

    for item in riwayat_tp:

        siswa_id = item.siswa_id

        if item.nilai is None:
            continue

        if siswa_id not in rekap_tp:
            rekap_tp[siswa_id] = {
                'total_nilai': Decimal('0'),
                'jumlah_penilaian': 0,
                'rata_rata': None
            }

        rekap_tp[siswa_id]['total_nilai'] += Decimal(
            str(item.nilai)
        )

        rekap_tp[siswa_id]['jumlah_penilaian'] += 1

    for data in rekap_tp.values():

        if data['jumlah_penilaian']:

            data['rata_rata'] = (
                data['total_nilai']
                / Decimal(data['jumlah_penilaian'])
            ).quantize(
                Decimal('0.01'),
                rounding=ROUND_HALF_UP
            )

    # -----------------------------------------------------
    # 9. AMBIL KRITERIA KKTP
    # -----------------------------------------------------

    daftar_kriteria = (
        KriteriaKetercapaianTP.query
        .filter_by(tujuan_pembelajaran_id=tp.id)
        .order_by(
            KriteriaKetercapaianTP.urutan.asc(),
            KriteriaKetercapaianTP.id.asc()
        )
        .all()
    )

    # -----------------------------------------------------
    # 10. TAMPILKAN HALAMAN
    # -----------------------------------------------------

    return render_template(
        'sections/guru/input_nilai_tp.html',

        user=user,
        guru=guru,
        tahun_aktif=tahun_aktif,

        penugasan=penugasan,
        penilaian=penilaian,
        tp=tp,
        pemetaan=pemetaan,

        daftar_siswa=daftar_siswa,
        daftar_kriteria=daftar_kriteria,

        nilai_by_siswa=nilai_by_siswa,
        riwayat_tp=riwayat_tp,
        rekap_tp=rekap_tp,

        total_siswa=len(daftar_siswa),
        total_dinilai=sum(
            1 for item in nilai_by_siswa.values()
            if item.nilai is not None
        ),

        active_page='nilai_guru',
        halaman_aktif='utama'
    )


@kelola_tp_bp.route(
    '/penugasan/<int:penugasan_id>/penilaian/<int:penilaian_id>/tp/nilai',
    methods=['GET']
)
def daftar_input_nilai_tp(penugasan_id, penilaian_id):

    # -----------------------------------------------------
    # 1. VALIDASI GURU
    # -----------------------------------------------------

    user, guru, tahun_aktif, response = get_guru_tp_context()

    if response:
        return response

    if not tahun_aktif:
        flash('Tahun pelajaran aktif belum tersedia.', 'warning')
        return redirect(url_for('input_nilai_guru.index'))

    # -----------------------------------------------------
    # 2. VALIDASI PENUGASAN
    # -----------------------------------------------------

    penugasan = get_penugasan_tp_valid(
        penugasan_id,
        guru,
        tahun_aktif
    )

    if not penugasan:
        flash('Penugasan tidak ditemukan.', 'danger')
        return redirect(url_for('input_nilai_guru.index'))

    # -----------------------------------------------------
    # 3. VALIDASI PENILAIAN
    # -----------------------------------------------------

    penilaian = Penilaian.query.filter_by(
        id=penilaian_id,
        pengaturan_mapel_kelas_id=penugasan.id,
        guru_id=guru.id,
        tahun_pelajaran=tahun_aktif.kode
    ).first()

    if not penilaian:
        flash('Kegiatan penilaian tidak ditemukan.', 'danger')
        return redirect(url_for(
            'input_nilai_guru.detail_penugasan',
            penugasan_id=penugasan.id
        ))

    # -----------------------------------------------------
    # 4. AMBIL TP YANG SUDAH DIPETAKAN
    # -----------------------------------------------------

    daftar_pemetaan = (
        PenilaianTP.query
        .join(
            TujuanPembelajaran,
            PenilaianTP.tujuan_pembelajaran_id
            == TujuanPembelajaran.id
        )
        .options(
            joinedload(PenilaianTP.tujuan_pembelajaran)
        )
        .filter(
            PenilaianTP.penilaian_id == penilaian.id,
            TujuanPembelajaran.pengaturan_mapel_kelas_id
            == penugasan.id
        )
        .all()
    )

    daftar_pemetaan.sort(
        key=lambda item: (
            item.tujuan_pembelajaran.urutan,
            item.tujuan_pembelajaran.id
        )
    )

    # -----------------------------------------------------
    # 5. HITUNG JUMLAH SISWA
    # -----------------------------------------------------

    total_siswa = (
        db.session.query(Siswa.id)
        .join(
            RiwayatKelas,
            RiwayatKelas.siswa_id == Siswa.id
        )
        .filter(
            RiwayatKelas.kelas_id == penugasan.kelas_id,
            RiwayatKelas.tahun_pelajaran == tahun_aktif.kode
        )
        .distinct()
        .count()
    )

    # -----------------------------------------------------
    # 6. REKAP JUMLAH NILAI SETIAP TP
    # -----------------------------------------------------

    rekap_nilai = {}

    pemetaan_ids = [
        item.id for item in daftar_pemetaan
    ]

    if pemetaan_ids:

        hasil_rekap = (
            db.session.query(
                NilaiTP.penilaian_tp_id,
                db.func.count(
                    db.func.distinct(NilaiTP.siswa_id)
                )
            )
            .join(
                RiwayatKelas,
                RiwayatKelas.siswa_id == NilaiTP.siswa_id
            )
            .filter(
                NilaiTP.penilaian_tp_id.in_(pemetaan_ids),
                NilaiTP.nilai.isnot(None),
                RiwayatKelas.kelas_id == penugasan.kelas_id,
                RiwayatKelas.tahun_pelajaran == tahun_aktif.kode
            )
            .group_by(
                NilaiTP.penilaian_tp_id
            )
            .all()
        )

        rekap_nilai = {
            pemetaan_id: jumlah
            for pemetaan_id, jumlah in hasil_rekap
        }

    # -----------------------------------------------------
    # 7. DATA UNTUK TEMPLATE
    # -----------------------------------------------------

    daftar_tp = []

    for pemetaan in daftar_pemetaan:

        tp = pemetaan.tujuan_pembelajaran

        jumlah_dinilai = rekap_nilai.get(
            pemetaan.id,
            0
        )

        daftar_tp.append({
            'tp': tp,
            'pemetaan': pemetaan,
            'jumlah_dinilai': jumlah_dinilai,
            'total_siswa': total_siswa,
            'lengkap': (
                total_siswa > 0
                and jumlah_dinilai >= total_siswa
            )
        })

    # -----------------------------------------------------
    # 8. TAMPILKAN HALAMAN
    # -----------------------------------------------------

    return render_template(
        'sections/guru/daftar_input_nilai_tp.html',

        user=user,
        guru=guru,
        tahun_aktif=tahun_aktif,

        penugasan=penugasan,
        penilaian=penilaian,

        daftar_tp=daftar_tp,
        total_siswa=total_siswa,

        active_page='nilai_guru',
        halaman_aktif='utama'
    )

# =========================================================
# PENGATURAN RENTANG KETERCAPAIAN TP
# =========================================================

def buat_rentang_otomatis(kkm):

    kkm = Decimal(str(kkm)).quantize(
        Decimal('0.01'),
        rounding=ROUND_HALF_UP
    )

    if kkm < Decimal('60.01') or kkm > Decimal('85.00'):
        raise ValueError(
            'KKM harus berada di antara 60,01 sampai 85,00.'
        )

    satu = Decimal('0.01')
    nol = Decimal('0.00')
    seratus = Decimal('100.00')

    # Interval predikat C, B, dan A
    interval = (
        (seratus - kkm) / Decimal('3')
    ).quantize(
        Decimal('0.01'),
        rounding=ROUND_HALF_UP
    )

    # Membagi nilai di bawah KKM menjadi dua bagian
    batas_bawah = (
        kkm / Decimal('2')
    ).quantize(
        Decimal('0.01'),
        rounding=ROUND_HALF_UP
    )

    # Batas akhir kategori C
    batas_c = kkm + interval - satu

    # Batas akhir kategori B
    batas_b = kkm + (interval * Decimal('2')) - satu

    return [
        {
            'nama_kategori': 'Perlu Pendampingan',
            'nilai_min': nol,
            'nilai_max': batas_bawah - satu
        },
        {
            'nama_kategori': 'Mulai Berkembang',
            'nilai_min': batas_bawah,
            'nilai_max': kkm - satu
        },
        {
            'nama_kategori': 'Cukup Berkembang',
            'nilai_min': kkm,
            'nilai_max': batas_c
        },
        {
            'nama_kategori': 'Berkembang Sesuai Harapan',
            'nilai_min': batas_c + satu,
            'nilai_max': batas_b
        },
        {
            'nama_kategori': 'Sangat Cakap/Mahir',
            'nilai_min': batas_b + satu,
            'nilai_max': seratus
        }
    ]



def buat_rentang_default(penugasan_id):

    penugasan = db.session.get(
        PengaturanMapelKelas,
        penugasan_id
    )

    if not penugasan:
        raise ValueError('Pengaturan mata pelajaran tidak ditemukan.')

    daftar_rentang = buat_rentang_otomatis(penugasan.kkm)

    for urutan, item in enumerate(daftar_rentang, start=1):

        db.session.add(
            RentangKetercapaianTP(
                pengaturan_mapel_kelas_id=penugasan_id,
                nama_kategori=item['nama_kategori'],
                nilai_min=item['nilai_min'],
                nilai_max=item['nilai_max'],
                urutan=urutan
            )
        )


def validasi_rentang_ketercapaian(daftar_rentang):

    if not daftar_rentang:
        return False, 'Minimal harus ada satu kategori ketercapaian.'

    daftar_rentang = sorted(
        daftar_rentang,
        key=lambda item: item['nilai_min']
    )

    if daftar_rentang[0]['nilai_min'] != Decimal('0.00'):
        return False, 'Rentang pertama harus dimulai dari nilai 0.'

    if daftar_rentang[-1]['nilai_max'] != Decimal('100.00'):
        return False, 'Rentang terakhir harus berakhir pada nilai 100.'

    for index, item in enumerate(daftar_rentang):

        if not item['nama_kategori']:
            return False, 'Nama kategori tidak boleh kosong.'

        if len(item['nama_kategori']) > 100:
            return False, 'Nama kategori maksimal 100 karakter.'

        if item['nilai_min'] < 0 or item['nilai_max'] > 100:
            return False, 'Rentang nilai harus berada antara 0 sampai 100.'

        if item['nilai_min'] > item['nilai_max']:
            return False, 'Nilai minimum tidak boleh lebih besar dari maksimum.'

        if index > 0:

            sebelumnya = daftar_rentang[index - 1]

            batas_berikutnya = (
                sebelumnya['nilai_max'] + Decimal('0.01')
            ).quantize(Decimal('0.01'))

            if item['nilai_min'] != batas_berikutnya:
                return False, (
                    'Rentang kategori harus berurutan tanpa celah '
                    'dan tanpa tumpang tindih.'
                )

    return True, None


@kelola_tp_bp.route(
    '/penugasan/<int:penugasan_id>/rentang-ketercapaian',
    methods=['GET', 'POST']
)
def pengaturan_rentang_ketercapaian(penugasan_id):

    # =====================================================
    # 1. VALIDASI GURU DAN TAHUN PELAJARAN
    # =====================================================

    user, guru, tahun_aktif, response = get_guru_tp_context()

    if response:
        return response

    if not tahun_aktif:
        flash(
            'Tahun pelajaran aktif belum tersedia.',
            'warning'
        )
        return redirect(url_for('input_nilai_guru.index'))

    # =====================================================
    # 2. VALIDASI PENUGASAN
    # =====================================================

    penugasan = get_penugasan_tp_valid(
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

    # Menampung input sementara jika validasi gagal.
    rentang_form = None
    kkm_form = str(penugasan.kkm or Decimal('70.00'))

    # =====================================================
    # 3. AMBIL RENTANG DARI DATABASE
    # =====================================================

    daftar_rentang = (
        RentangKetercapaianTP.query
        .filter_by(
            pengaturan_mapel_kelas_id=penugasan.id
        )
        .order_by(
            RentangKetercapaianTP.urutan.asc(),
            RentangKetercapaianTP.id.asc()
        )
        .all()
    )

    # =====================================================
    # 4. BUAT RENTANG DEFAULT JIKA BELUM ADA
    # =====================================================

    if not daftar_rentang:

        try:
            buat_rentang_default(penugasan.id)
            db.session.commit()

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

        except Exception:
            db.session.rollback()

            flash(
                'Gagal membuat rentang ketercapaian awal.',
                'danger'
            )

    
    # =====================================================
    # 5. PROSES PENYIMPANAN KKM DAN RENTANG OTOMATIS
    # =====================================================

    if request.method == 'POST':

        kkm_raw = request.form.get('kkm', '').strip().replace(',', '.')
        nama_list = request.form.getlist('nama_kategori[]')

        try:

            # -------------------------------------------------
            # VALIDASI KKM
            # -------------------------------------------------

            if not kkm_raw:
                raise ValueError('KKM wajib diisi.')

            kkm_baru = Decimal(kkm_raw).quantize(
                Decimal('0.01')
            )

            if not kkm_baru.is_finite():
                raise ValueError('Nilai KKM tidak valid.')

            if (
                kkm_baru < Decimal('60.01')
                or kkm_baru > Decimal('85.00')
            ):
                raise ValueError(
                    'KKM harus berada pada rentang 60,01 sampai 85,00.'
                )

            # -------------------------------------------------
            # BENTUK RENTANG BERDASARKAN KKM
            # -------------------------------------------------

            rentang_baru = buat_rentang_otomatis(kkm_baru)

            if len(nama_list) != 5:
                raise ValueError(
                    'Sistem harus memiliki tepat lima kategori ketercapaian.'
                )

            # -------------------------------------------------
            # VALIDASI DAN GUNAKAN NAMA KATEGORI
            # -------------------------------------------------

            for index, nama in enumerate(nama_list):

                nama = nama.strip()

                if not nama:
                    raise ValueError(
                        f'Nama kategori ke-{index + 1} wajib diisi.'
                    )

                if len(nama) > 100:
                    raise ValueError(
                        f'Nama kategori ke-{index + 1} maksimal 100 karakter.'
                    )

                rentang_baru[index]['nama_kategori'] = nama

            # -------------------------------------------------
            # TAMBAHKAN URUTAN
            # -------------------------------------------------

            for urutan, item in enumerate(rentang_baru, start=1):
                item['urutan'] = urutan

            # -------------------------------------------------
            # SIMPAN DALAM SATU TRANSAKSI
            # -------------------------------------------------

            # Perbarui KKM pada pengaturan mapel dan kelas.
            penugasan.kkm = kkm_baru

            # Hapus rentang lama.
            RentangKetercapaianTP.query.filter_by(
                pengaturan_mapel_kelas_id=penugasan.id
            ).delete(
                synchronize_session=False
            )

            objek_rentang_baru = []

            # Buat rentang terbaru.
            for item in rentang_baru:

                rentang = RentangKetercapaianTP(
                    pengaturan_mapel_kelas_id=penugasan.id,
                    nama_kategori=item['nama_kategori'],
                    nilai_min=item['nilai_min'],
                    nilai_max=item['nilai_max'],
                    urutan=item['urutan']
                )

                db.session.add(rentang)
                objek_rentang_baru.append(rentang)

            db.session.flush()

            # -------------------------------------------------
            # PERBARUI KATEGORI CAPAIAN SISWA
            # -------------------------------------------------

            daftar_tp_id = [
                tp.id
                for tp in TujuanPembelajaran.query.filter_by(
                    pengaturan_mapel_kelas_id=penugasan.id
                ).all()
            ]

            jumlah_capaian_diperbarui = 0

            if daftar_tp_id:

                daftar_capaian = (
                    CapaianTP.query
                    .filter(
                        CapaianTP.tujuan_pembelajaran_id.in_(
                            daftar_tp_id
                        )
                    )
                    .all()
                )

                for capaian in daftar_capaian:

                    nilai = capaian.nilai_rata_rata

                    if nilai is None:
                        capaian.kategori_capaian = None
                        capaian.status_capaian = 'belum_dinilai'
                        continue

                    nilai = Decimal(str(nilai))

                    kategori_ditemukan = None

                    for rentang in objek_rentang_baru:

                        if (
                            rentang.nilai_min
                            <= nilai
                            <= rentang.nilai_max
                        ):
                            kategori_ditemukan = rentang.nama_kategori
                            break

                    capaian.kategori_capaian = kategori_ditemukan

                    capaian.status_capaian = (
                        kategori_ditemukan
                        if kategori_ditemukan
                        else 'belum_dinilai'
                    )

                    jumlah_capaian_diperbarui += 1

            # -------------------------------------------------
            # COMMIT
            # -------------------------------------------------

            db.session.commit()

            flash(
                f'Pengaturan KKM dan rentang berhasil disimpan. '
                f'{jumlah_capaian_diperbarui} capaian siswa diperbarui.',
                'success'
            )

            return redirect(
                url_for(
                    'kelola_tp.pengaturan_rentang_ketercapaian',
                    penugasan_id=penugasan.id
                )
            )

        except (ValueError, InvalidOperation) as e:

            db.session.rollback()

            kkm_form = kkm_raw or str(penugasan.kkm or 70)

            flash(str(e), 'danger')

            try:
                nilai_kkm_form = Decimal(kkm_form)
                rentang_form = buat_rentang_otomatis(nilai_kkm_form)

                if len(nama_list) == 5:
                    for index, nama in enumerate(nama_list):
                        rentang_form[index]['nama_kategori'] = nama

            except Exception:
                rentang_form = None

        except Exception:

            db.session.rollback()

            flash(
                'Gagal menyimpan pengaturan KKM dan rentang. '
                'Silakan periksa kembali.',
                'danger'
            )

    # =====================================================
    # 6. TENTUKAN DATA YANG DITAMPILKAN
    # =====================================================

    if rentang_form is not None:

        # Jika POST gagal, tampilkan kembali input guru.
        daftar_rentang = rentang_form

    else:

        # Jika GET atau setelah proses normal,
        # tampilkan data dari database.
        daftar_rentang = (
            RentangKetercapaianTP.query
            .filter_by(
                pengaturan_mapel_kelas_id=penugasan.id
            )
            .order_by(
                RentangKetercapaianTP.urutan.asc(),
                RentangKetercapaianTP.id.asc()
            )
            .all()
        )

    # =====================================================
    # 7. TAMPILKAN HALAMAN
    # =====================================================

    return render_template(
        'sections/guru/pengaturan_rentang_ketercapaian.html',

        user=user,
        guru=guru,
        tahun_aktif=tahun_aktif,

        penugasan=penugasan,
        daftar_rentang=daftar_rentang,
        kkm=kkm_form,

        active_page='nilai_guru',
        halaman_aktif='utama'
    )


# =========================================================
# INPUT NILAI UAS LANGSUNG (TANPA PEMETAAN TP)
# =========================================================

@kelola_tp_bp.route(
    '/penugasan/<int:penugasan_id>/penilaian/<int:penilaian_id>/uas',
    methods=['GET', 'POST']
)
def input_nilai_uas(penugasan_id, penilaian_id):

    # -----------------------------------------------------
    # 1. VALIDASI AKUN GURU
    # -----------------------------------------------------

    user, guru, tahun_aktif, response = get_guru_tp_context()

    if response:
        return response

    if not tahun_aktif:
        flash(
            'Tahun pelajaran aktif belum tersedia.',
            'warning'
        )
        return redirect(url_for('input_nilai_guru.index'))

    # -----------------------------------------------------
    # 2. VALIDASI PENUGASAN
    # -----------------------------------------------------

    penugasan = get_penugasan_tp_valid(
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
    # 3. VALIDASI PENILAIAN UAS
    # -----------------------------------------------------

    penilaian = Penilaian.query.filter_by(
        id=penilaian_id,
        pengaturan_mapel_kelas_id=penugasan.id,
        guru_id=guru.id,
        tahun_pelajaran=tahun_aktif.kode,
        jenis='uas',
        jurnal_id=None
    ).first()

    if not penilaian:
        flash(
            'Data UAS tidak ditemukan atau bukan milik penugasan Anda.',
            'danger'
        )
        return redirect(url_for(
            'input_nilai_guru.detail_penugasan',
            penugasan_id=penugasan.id
        ))

    # -----------------------------------------------------
    # 4. AMBIL DAFTAR SISWA KELAS
    # -----------------------------------------------------

    daftar_siswa = (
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
        siswa.id for siswa in daftar_siswa
    ]

    # -----------------------------------------------------
    # 5. AMBIL NILAI UAS YANG SUDAH TERSIMPAN
    # -----------------------------------------------------

    nilai_lama = {}

    if siswa_ids:

        nilai_lama = {
            item.siswa_id: item
            for item in NilaiSiswa.query.filter(
                NilaiSiswa.penilaian_id == penilaian.id,
                NilaiSiswa.siswa_id.in_(siswa_ids)
            ).all()
        }

    # -----------------------------------------------------
    # 6. PROSES PENYIMPANAN NILAI
    # -----------------------------------------------------

    if request.method == 'POST':

        perubahan = []
        kesalahan = []

        for siswa in daftar_siswa:

            raw_nilai = request.form.get(
                f'nilai_{siswa.id}',
                ''
            ).strip().replace(',', '.')

            keterangan = request.form.get(
                f'keterangan_{siswa.id}',
                ''
            ).strip()

            if len(keterangan) > 5000:
                kesalahan.append(
                    f'Keterangan {siswa.nama} maksimal 5.000 karakter.'
                )
                continue

            data_lama = nilai_lama.get(siswa.id)

            # Kolom nilai kosong tidak menghapus nilai lama.
            # Keterangan tetap boleh diperbarui.
            if not raw_nilai:

                if data_lama and (
                    keterangan != (data_lama.keterangan or '')
                ):
                    perubahan.append({
                        'siswa_id': siswa.id,
                        'nilai': data_lama.nilai,
                        'keterangan': keterangan or None,
                        'hanya_keterangan': True
                    })

                continue

            # Validasi angka.
            try:
                nilai = Decimal(raw_nilai)

                if not nilai.is_finite():
                    raise InvalidOperation

            except (InvalidOperation, ValueError):
                kesalahan.append(
                    f'Nilai UAS {siswa.nama} bukan angka yang valid.'
                )
                continue

            # Validasi batas nilai.
            if nilai < 0 or nilai > 100:
                kesalahan.append(
                    f'Nilai UAS {siswa.nama} harus antara 0 sampai 100.'
                )
                continue

            # Simpan dengan ketelitian dua angka desimal.
            nilai = nilai.quantize(
                Decimal('0.01'),
                rounding=ROUND_HALF_UP
            )

            perubahan.append({
                'siswa_id': siswa.id,
                'nilai': nilai,
                'keterangan': keterangan or None,
                'hanya_keterangan': False
            })

        # -------------------------------------------------
        # 7. VALIDASI SELURUH INPUT
        # -------------------------------------------------

        if kesalahan:

            for pesan in kesalahan:
                flash(pesan, 'danger')

        elif not perubahan:

            flash(
                'Belum ada perubahan nilai UAS yang disimpan.',
                'warning'
            )

        else:

            # -------------------------------------------------
            # 8. SIMPAN KE TABEL NILAI_SISWA
            # -------------------------------------------------

            try:

                for item in perubahan:

                    siswa_id = item['siswa_id']
                    data_nilai = nilai_lama.get(siswa_id)

                    if data_nilai:

                        if not item['hanya_keterangan']:
                            data_nilai.nilai = item['nilai']

                        data_nilai.keterangan = item['keterangan']

                    else:

                        db.session.add(
                            NilaiSiswa(
                                penilaian_id=penilaian.id,
                                siswa_id=siswa_id,
                                nilai=item['nilai'],
                                keterangan=item['keterangan']
                            )
                        )

                db.session.commit()

                jumlah_bernilai = NilaiSiswa.query.filter(
                    NilaiSiswa.penilaian_id == penilaian.id,
                    NilaiSiswa.siswa_id.in_(siswa_ids),
                    NilaiSiswa.nilai.isnot(None)
                ).count() if siswa_ids else 0

                flash(
                    f'Nilai UAS berhasil disimpan. '
                    f'{jumlah_bernilai} dari {len(daftar_siswa)} '
                    f'siswa sudah memiliki nilai.',
                    'success'
                )

                return redirect(url_for(
                    'kelola_tp.input_nilai_uas',
                    penugasan_id=penugasan.id,
                    penilaian_id=penilaian.id
                ))

            except Exception:

                db.session.rollback()

                current_app.logger.exception(
                    'GAGAL MENYIMPAN NILAI UAS LANGSUNG | '
                    'Penugasan ID: %s | '
                    'Penilaian ID: %s',
                    penugasan.id,
                    penilaian.id
                )

                flash(
                    'Terjadi kesalahan saat menyimpan nilai UAS. '
                    'Silakan periksa log sistem.',
                    'danger'
                )

    # -----------------------------------------------------
    # 9. AMBIL ULANG NILAI TERBARU
    # -----------------------------------------------------

    nilai_sekarang = (
        NilaiSiswa.query
        .filter(
            NilaiSiswa.penilaian_id == penilaian.id,
            NilaiSiswa.siswa_id.in_(siswa_ids)
        )
        .all()
        if siswa_ids else []
    )

    nilai_by_siswa = {
        item.siswa_id: item
        for item in nilai_sekarang
    }

    total_dinilai = sum(
        1
        for item in nilai_by_siswa.values()
        if item.nilai is not None
    )

    # -----------------------------------------------------
    # 10. TAMPILKAN HALAMAN INPUT UAS
    # -----------------------------------------------------

    return render_template(
        'sections/guru/input_nilai_uas.html',

        user=user,
        guru=guru,
        tahun_aktif=tahun_aktif,

        penugasan=penugasan,
        penilaian=penilaian,

        daftar_siswa=daftar_siswa,
        nilai_by_siswa=nilai_by_siswa,

        total_siswa=len(daftar_siswa),
        total_dinilai=total_dinilai,
        total_belum_dinilai=(
            len(daftar_siswa) - total_dinilai
        ),

        jenis_ujian='UAS',
        nama_ujian='Ujian Akhir Semester',

        active_page='nilai_guru',
        halaman_aktif='utama'
    )

@kelola_tp_bp.route(
    '/penugasan/<int:penugasan_id>/penilaian/<int:penilaian_id>/uts',
    methods=['GET', 'POST']
)
def input_nilai_uts(penugasan_id, penilaian_id):

    # -----------------------------------------------------
    # 1. VALIDASI AKUN GURU
    # -----------------------------------------------------

    user, guru, tahun_aktif, response = get_guru_tp_context()

    if response:
        return response

    if not tahun_aktif:
        flash('Tahun pelajaran aktif belum tersedia.', 'warning')
        return redirect(url_for('input_nilai_guru.index'))

    # -----------------------------------------------------
    # 2. VALIDASI PENUGASAN
    # -----------------------------------------------------

    penugasan = get_penugasan_tp_valid(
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
    # 3. VALIDASI PENILAIAN UTS
    # -----------------------------------------------------

    penilaian = Penilaian.query.filter_by(
        id=penilaian_id,
        pengaturan_mapel_kelas_id=penugasan.id,
        guru_id=guru.id,
        tahun_pelajaran=tahun_aktif.kode,
        jenis='uts',
        jurnal_id=None
    ).first()

    if not penilaian:
        flash(
            'Data UTS tidak ditemukan atau bukan milik penugasan Anda.',
            'danger'
        )
        return redirect(url_for(
            'input_nilai_guru.detail_penugasan',
            penugasan_id=penugasan.id
        ))

    # -----------------------------------------------------
    # 4. AMBIL DAFTAR SISWA KELAS
    # -----------------------------------------------------

    daftar_siswa = (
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

    siswa_ids = [siswa.id for siswa in daftar_siswa]

    # -----------------------------------------------------
    # 5. AMBIL NILAI UTS YANG SUDAH TERSIMPAN
    # -----------------------------------------------------

    nilai_lama = {}

    if siswa_ids:
        nilai_lama = {
            item.siswa_id: item
            for item in NilaiSiswa.query.filter(
                NilaiSiswa.penilaian_id == penilaian.id,
                NilaiSiswa.siswa_id.in_(siswa_ids)
            ).all()
        }

    # -----------------------------------------------------
    # 6. PROSES PENYIMPANAN NILAI
    # -----------------------------------------------------

    if request.method == 'POST':

        perubahan = []
        kesalahan = []

        for siswa in daftar_siswa:

            raw_nilai = request.form.get(
                f'nilai_{siswa.id}',
                ''
            ).strip().replace(',', '.')

            keterangan = request.form.get(
                f'keterangan_{siswa.id}',
                ''
            ).strip()

            if len(keterangan) > 5000:
                kesalahan.append(
                    f'Keterangan {siswa.nama} maksimal 5.000 karakter.'
                )
                continue

            data_lama = nilai_lama.get(siswa.id)

            if not raw_nilai:

                if data_lama and (
                    keterangan != (data_lama.keterangan or '')
                ):
                    perubahan.append({
                        'siswa_id': siswa.id,
                        'nilai': data_lama.nilai,
                        'keterangan': keterangan or None,
                        'hanya_keterangan': True
                    })

                continue

            try:
                nilai = Decimal(raw_nilai)

                if not nilai.is_finite():
                    raise InvalidOperation

            except (InvalidOperation, ValueError):
                kesalahan.append(
                    f'Nilai UTS {siswa.nama} bukan angka yang valid.'
                )
                continue

            if nilai < 0 or nilai > 100:
                kesalahan.append(
                    f'Nilai UTS {siswa.nama} harus antara 0 sampai 100.'
                )
                continue

            nilai = nilai.quantize(
                Decimal('0.01'),
                rounding=ROUND_HALF_UP
            )

            perubahan.append({
                'siswa_id': siswa.id,
                'nilai': nilai,
                'keterangan': keterangan or None,
                'hanya_keterangan': False
            })

        # -------------------------------------------------
        # 7. VALIDASI SELURUH INPUT
        # -------------------------------------------------

        if kesalahan:

            for pesan in kesalahan:
                flash(pesan, 'danger')

        elif not perubahan:

            flash(
                'Belum ada perubahan nilai UTS yang disimpan.',
                'warning'
            )

        else:

            # -------------------------------------------------
            # 8. SIMPAN KE TABEL NILAI_SISWA
            # -------------------------------------------------

            try:

                for item in perubahan:

                    siswa_id = item['siswa_id']
                    data_nilai = nilai_lama.get(siswa_id)

                    if data_nilai:

                        if not item['hanya_keterangan']:
                            data_nilai.nilai = item['nilai']

                        data_nilai.keterangan = item['keterangan']

                    else:

                        db.session.add(
                            NilaiSiswa(
                                penilaian_id=penilaian.id,
                                siswa_id=siswa_id,
                                nilai=item['nilai'],
                                keterangan=item['keterangan']
                            )
                        )

                db.session.commit()

                jumlah_bernilai = NilaiSiswa.query.filter(
                    NilaiSiswa.penilaian_id == penilaian.id,
                    NilaiSiswa.siswa_id.in_(siswa_ids),
                    NilaiSiswa.nilai.isnot(None)
                ).count() if siswa_ids else 0

                flash(
                    f'Nilai UTS berhasil disimpan. '
                    f'{jumlah_bernilai} dari {len(daftar_siswa)} '
                    f'siswa sudah memiliki nilai.',
                    'success'
                )

                return redirect(url_for(
                    'kelola_tp.input_nilai_uts',
                    penugasan_id=penugasan.id,
                    penilaian_id=penilaian.id
                ))

            except Exception:

                db.session.rollback()

                current_app.logger.exception(
                    'GAGAL MENYIMPAN NILAI UTS LANGSUNG | '
                    'Penugasan ID: %s | Penilaian ID: %s',
                    penugasan.id,
                    penilaian.id
                )

                flash(
                    'Terjadi kesalahan saat menyimpan nilai UTS. '
                    'Silakan periksa log sistem.',
                    'danger'
                )

    # -----------------------------------------------------
    # 9. AMBIL ULANG NILAI TERBARU
    # -----------------------------------------------------

    nilai_sekarang = (
        NilaiSiswa.query
        .filter(
            NilaiSiswa.penilaian_id == penilaian.id,
            NilaiSiswa.siswa_id.in_(siswa_ids)
        )
        .all()
        if siswa_ids else []
    )

    nilai_by_siswa = {
        item.siswa_id: item
        for item in nilai_sekarang
    }

    total_dinilai = sum(
        1
        for item in nilai_by_siswa.values()
        if item.nilai is not None
    )

    # -----------------------------------------------------
    # 10. TAMPILKAN HALAMAN INPUT UTS
    # -----------------------------------------------------

    return render_template(
        'sections/guru/input_nilai_uas.html',

        user=user,
        guru=guru,
        tahun_aktif=tahun_aktif,

        penugasan=penugasan,
        penilaian=penilaian,

        daftar_siswa=daftar_siswa,
        nilai_by_siswa=nilai_by_siswa,

        total_siswa=len(daftar_siswa),
        total_dinilai=total_dinilai,
        total_belum_dinilai=len(daftar_siswa) - total_dinilai,

        jenis_ujian='UTS',
        nama_ujian='Ujian Tengah Semester',

        active_page='nilai_guru',
        halaman_aktif='utama'
    )