
from flask import (
    Blueprint,
    render_template,
    session,
    redirect,
    url_for,
    flash,
    request,
    send_file,
    jsonify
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
    CapaianKriteriaTP,
    Penilaian,
    PenilaianTP,
    NilaiTP,
    NilaiSiswa,
    CapaianTP,
    Siswa,
    RiwayatKelas,
    Kelas,
)

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from routes.sections.guru.capaian_tp import hitung_dan_simpan_capaian_tp

from flask import current_app

import io
import json
import uuid
import tempfile
import os

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side, Protection
from openpyxl.utils import get_column_letter

# =========================================================
# BLUEPRINT KELOLA TP
# =========================================================

kelola_tp_bp = Blueprint(
    'kelola_tp',
    __name__,
    url_prefix='/nilai/guru'
)


def buat_template_tp_excel():

    wb = Workbook()

    ws = wb.active
    ws.title = 'Daftar TP'

    # Header
    headers = [
        'Kode TP',
        'Tujuan Pembelajaran',
        'Deskripsi'
    ]

    ws.append(headers)

    # Contoh pengisian
    ws.append([
        'TP-01',
        'Peserta didik mampu memahami konsep dasar materi pembelajaran.',
        'Memahami konsep dan menjelaskan kembali dengan bahasa sendiri.'
    ])

    ws.append([
        'TP-02',
        'Peserta didik mampu menerapkan konsep dalam menyelesaikan permasalahan.',
        ''
    ])

    # Styling header
    for cell in ws[1]:
        cell.font = Font(
            bold=True,
            color='FFFFFF'
        )
        cell.fill = PatternFill(
            fill_type='solid',
            fgColor='145A45'
        )
        cell.alignment = Alignment(
            horizontal='center',
            vertical='center'
        )

    ws.row_dimensions[1].height = 25

    ws.column_dimensions['A'].width = 18
    ws.column_dimensions['B'].width = 65
    ws.column_dimensions['C'].width = 65

    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(
                vertical='top',
                wrap_text=True
            )

    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = 'A1:C3'

    # Sheet petunjuk
    petunjuk = wb.create_sheet('Petunjuk')

    isi_petunjuk = [
        ['PETUNJUK PENGISIAN TEMPLATE TP'],
        [''],
        ['1. Satu baris digunakan untuk satu Tujuan Pembelajaran.'],
        ['2. Kolom Kode TP bersifat opsional.'],
        ['3. Kolom Tujuan Pembelajaran wajib diisi.'],
        ['4. Kolom Deskripsi bersifat opsional.'],
        ['5. Kode TP tidak boleh sama dalam satu penugasan.'],
        ['6. Baris contoh dapat diubah atau dihapus.'],
        ['7. Jangan mengubah nama kolom pada sheet Daftar TP.'],
        ['8. Simpan file dalam format Excel (.xlsx).'],
    ]

    for row in isi_petunjuk:
        petunjuk.append(row)

    petunjuk['A1'].font = Font(
        bold=True,
        color='145A45',
        size=14
    )

    petunjuk.column_dimensions['A'].width = 85

    for row in petunjuk.iter_rows():
        for cell in row:
            cell.alignment = Alignment(
                vertical='center',
                wrap_text=True
            )

    output = io.BytesIO()

    wb.save(output)
    output.seek(0)

    return output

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
    '/penugasan/<int:penugasan_id>/tp/<int:tp_id>/hapus',
    methods=['POST']
)
def hapus_tp(penugasan_id, tp_id):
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

    # Lindungi TP yang sudah digunakan dalam penilaian.
    ada_penilaian = PenilaianTP.query.filter_by(
        tujuan_pembelajaran_id=tp.id
    ).first()

    # Lindungi rekap capaian TP peserta didik.
    ada_capaian = CapaianTP.query.filter_by(
        tujuan_pembelajaran_id=tp.id
    ).first()

    # Lindungi capaian kriteria KKTP peserta didik.
    ada_capaian_kriteria = (
        CapaianKriteriaTP.query
        .join(
            KriteriaKetercapaianTP,
            CapaianKriteriaTP.kriteria_id ==
            KriteriaKetercapaianTP.id
        )
        .filter(
            KriteriaKetercapaianTP.tujuan_pembelajaran_id == tp.id
        )
        .first()
    )

    if ada_penilaian or ada_capaian or ada_capaian_kriteria:
        flash(
            'TP tidak dapat dihapus karena sudah memiliki '
            'riwayat penilaian atau capaian peserta didik. '
            'Gunakan fitur nonaktifkan TP jika tidak lagi digunakan.',
            'warning'
        )

        return redirect(url_for(
            'kelola_tp.kelola_tp',
            penugasan_id=penugasan.id
        ))

    try:
        kode_tp = tp.kode or f'TP-{tp.urutan}'

        # Kriteria KKTP yang belum memiliki capaian ikut terhapus
        # melalui relasi cascade pada model TujuanPembelajaran.
        db.session.delete(tp)
        db.session.commit()

        flash(
            f'{kode_tp} berhasil dihapus.',
            'success'
        )

    except Exception:
        db.session.rollback()
        flash(
            'TP gagal dihapus. Silakan coba kembali.',
            'danger'
        )

    return redirect(url_for(
        'kelola_tp.kelola_tp',
        penugasan_id=penugasan.id
    ))


@kelola_tp_bp.route(
    '/template-tp-excel',
    methods=['GET']
)
def download_template_tp():

    file_excel = buat_template_tp_excel()

    return send_file(
        file_excel,
        as_attachment=True,
        download_name='Template_Tujuan_Pembelajaran.xlsx',
        mimetype=(
            'application/vnd.openxmlformats-officedocument.'
            'spreadsheetml.sheet'
        )
    )

def baca_excel_tp(file, penugasan_id):

    daftar_data = []
    daftar_error = []

    try:
        wb = load_workbook(
            file,
            read_only=True,
            data_only=True
        )

        if 'Daftar TP' not in wb.sheetnames:
            return [], [
                'Sheet "Daftar TP" tidak ditemukan.'
            ]

        ws = wb['Daftar TP']

        header = [
            str(cell.value or '').strip().lower()
            for cell in ws[1]
        ]

        kolom_wajib = [
            'kode tp',
            'tujuan pembelajaran',
            'deskripsi'
        ]

        if header[:3] != kolom_wajib:
            return [], [
                'Format kolom tidak sesuai template. '
                'Gunakan template resmi dan jangan ubah nama kolom.'
            ]

        kode_dalam_file = set()

        kode_database = {
            str(kode).strip().casefold()
            for (kode,) in (
                db.session.query(TujuanPembelajaran.kode)
                .filter(
                    TujuanPembelajaran.pengaturan_mapel_kelas_id
                    == penugasan_id,
                    TujuanPembelajaran.kode.isnot(None)
                )
                .all()
            )
            if kode
        }

        for nomor_baris, row in enumerate(
            ws.iter_rows(min_row=2, max_col=3, values_only=True),
            start=2
        ):

            kode = str(row[0] or '').strip()
            tujuan = str(row[1] or '').strip()
            deskripsi = str(row[2] or '').strip()

            # Lewati baris kosong
            if not kode and not tujuan and not deskripsi:
                continue

            if not tujuan:
                daftar_error.append(
                    f'Baris {nomor_baris}: Tujuan Pembelajaran wajib diisi.'
                )
                continue

            if len(kode) > 30:
                daftar_error.append(
                    f'Baris {nomor_baris}: Kode TP maksimal 30 karakter.'
                )
                continue

            if len(tujuan) > 10000:
                daftar_error.append(
                    f'Baris {nomor_baris}: Tujuan Pembelajaran terlalu panjang.'
                )
                continue

            if len(deskripsi) > 10000:
                daftar_error.append(
                    f'Baris {nomor_baris}: Deskripsi terlalu panjang.'
                )
                continue

            kode_key = kode.casefold()

            if kode and kode_key in kode_database:
                daftar_error.append(
                    f'Baris {nomor_baris}: Kode TP "{kode}" sudah digunakan.'
                )
                continue

            if kode and kode_key in kode_dalam_file:
                daftar_error.append(
                    f'Baris {nomor_baris}: Kode TP "{kode}" '
                    'terduplikasi dalam file.'
                )
                continue

            if kode:
                kode_dalam_file.add(kode_key)

            daftar_data.append({
                'kode': kode or None,
                'tujuan': tujuan,
                'deskripsi': deskripsi or None
            })

        wb.close()

    except Exception:
        return [], [
            'File Excel tidak dapat dibaca. '
            'Pastikan file menggunakan format .xlsx.'
        ]

    if not daftar_data and not daftar_error:
        daftar_error.append(
            'Tidak ada data Tujuan Pembelajaran yang ditemukan.'
        )

    return daftar_data, daftar_error


@kelola_tp_bp.route(
    '/penugasan/<int:penugasan_id>/tp/import-preview',
    methods=['POST']
)
def preview_import_tp(penugasan_id):

    user, guru, tahun_aktif, response = get_guru_tp_context()

    if response:
        return response

    if not tahun_aktif:
        return jsonify({
            'success': False,
            'message': 'Tahun pelajaran aktif belum tersedia.'
        }), 400

    penugasan = get_penugasan_tp_valid(
        penugasan_id,
        guru,
        tahun_aktif
    )

    if not penugasan:
        return jsonify({
            'success': False,
            'message': 'Penugasan tidak ditemukan atau bukan hak akses Anda.'
        }), 403

    file = request.files.get('file_excel')

    if not file or not file.filename:
        return jsonify({
            'success': False,
            'message': 'Silakan pilih file Excel terlebih dahulu.'
        }), 400

    if not file.filename.lower().endswith('.xlsx'):
        return jsonify({
            'success': False,
            'message': 'File harus menggunakan format .xlsx.'
        }), 400

    isi_file = file.read()

    if len(isi_file) > 5 * 1024 * 1024:
        return jsonify({
            'success': False,
            'message': 'Ukuran file maksimal 5 MB.'
        }), 400

    file.seek(0)

    try:
        daftar_data, daftar_error = baca_excel_tp(
            file,
            penugasan.id
        )

        return jsonify({
            'success': True,
            'preview_tp': daftar_data,
            'error_import_tp': daftar_error
        })

    except Exception as e:
        current_app.logger.exception(
            'Gagal memeriksa file Excel TP'
        )

        return jsonify({
            'success': False,
            'message': f'Gagal membaca file Excel: {str(e)}'
        }), 400


@kelola_tp_bp.route(
    '/penugasan/<int:penugasan_id>/tp/import-confirm',
    methods=['POST']
)
def confirm_import_tp(penugasan_id):

    user, guru, tahun_aktif, response = get_guru_tp_context()

    if response:
        return response

    if not tahun_aktif:
        return jsonify({
            'success': False,
            'message': 'Tahun pelajaran aktif belum tersedia.'
        }), 400

    penugasan = get_penugasan_tp_valid(
        penugasan_id,
        guru,
        tahun_aktif
    )

    if not penugasan:
        return jsonify({
            'success': False,
            'message': 'Penugasan tidak ditemukan atau bukan hak akses Anda.'
        }), 403

    try:
        data_tp = json.loads(
            request.form.get('data_tp', '[]')
        )

        if not isinstance(data_tp, list) or not data_tp:
            raise ValueError('Data TP tidak ditemukan.')

        kode_terpakai = set()

        kode_database = {
            str(kode).strip().casefold()
            for (kode,) in (
                db.session.query(TujuanPembelajaran.kode)
                .filter(
                    TujuanPembelajaran.pengaturan_mapel_kelas_id
                    == penugasan.id,
                    TujuanPembelajaran.kode.isnot(None)
                )
                .all()
            )
            if kode
        }

        data_bersih = []

        for item in data_tp:

            if not isinstance(item, dict):
                raise ValueError('Format data TP tidak valid.')

            kode = str(item.get('kode') or '').strip()
            tujuan = str(item.get('tujuan') or '').strip()
            deskripsi = str(item.get('deskripsi') or '').strip()

            if not tujuan:
                raise ValueError(
                    'Ada Tujuan Pembelajaran yang kosong.'
                )

            if len(kode) > 30:
                raise ValueError(
                    'Kode TP maksimal 30 karakter.'
                )

            if len(tujuan) > 10000 or len(deskripsi) > 10000:
                raise ValueError(
                    'Terdapat data TP yang terlalu panjang.'
                )

            kode_key = kode.casefold()

            if kode and (
                kode_key in kode_database
                or kode_key in kode_terpakai
            ):
                raise ValueError(
                    f'Kode TP "{kode}" sudah digunakan atau terduplikasi.'
                )

            if kode:
                kode_terpakai.add(kode_key)

            data_bersih.append({
                'kode': kode or None,
                'tujuan': tujuan,
                'deskripsi': deskripsi or None
            })

        urutan_terakhir = (
            db.session.query(
                db.func.max(TujuanPembelajaran.urutan)
            )
            .filter_by(
                pengaturan_mapel_kelas_id=penugasan.id
            )
            .scalar()
        ) or 0

        for index, item in enumerate(data_bersih, start=1):

            tp = TujuanPembelajaran(
                pengaturan_mapel_kelas_id=penugasan.id,
                kode=item['kode'],
                urutan=urutan_terakhir + index,
                tujuan=item['tujuan'],
                deskripsi=item['deskripsi'],
                status='aktif'
            )

            db.session.add(tp)

        db.session.commit()

        return jsonify({
            'success': True,
            'message': (
                f'{len(data_bersih)} Tujuan Pembelajaran '
                'berhasil diimpor.'
            ),
            'total': len(data_bersih)
        })

    except Exception as e:
        db.session.rollback()

        current_app.logger.exception(
            'Gagal mengimpor TP dari Excel'
        )

        return jsonify({
            'success': False,
            'message': f'Impor TP gagal: {str(e)}'
        }), 400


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

    user, guru, tahun_aktif, response = get_guru_tp_context()

    if response:
        return response

    if not tahun_aktif:
        flash('Tahun pelajaran aktif belum tersedia.', 'warning')
        return redirect(url_for('input_nilai_guru.index'))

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

    if penilaian.jenis in ('uts', 'uas'):
        return redirect(url_for(
            f'kelola_tp.input_nilai_{penilaian.jenis}',
            penugasan_id=penugasan.id,
            penilaian_id=penilaian.id
        ))

    if penilaian.jenis in ('tugas', 'kuis', 'praktik'):
        return redirect(url_for(
            'kelola_tp.daftar_input_nilai_tp',
            penugasan_id=penugasan.id,
            penilaian_id=penilaian.id
        ))

    flash(
        'Kegiatan penilaian ini tidak mendukung pemetaan TP.',
        'warning'
    )

    return redirect(url_for(
        'input_nilai_guru.detail_penugasan',
        penugasan_id=penugasan.id
    ))

@kelola_tp_bp.route(
    '/penugasan/<int:penugasan_id>/penilaian/<int:penilaian_id>/tp/<int:tp_id>/nilai',
    methods=['GET', 'POST']
)
def input_nilai_tp(penugasan_id, penilaian_id, tp_id):

    if request.method == 'POST':
        flash(
            'Halaman input per TP telah diperbarui. '
            'Silakan gunakan matriks penilaian.',
            'info'
        )

    return redirect(url_for(
        'kelola_tp.daftar_input_nilai_tp',
        penugasan_id=penugasan_id,
        penilaian_id=penilaian_id
    ))

@kelola_tp_bp.route(
    '/penugasan/<int:penugasan_id>/penilaian/<int:penilaian_id>/tp/nilai',
    methods=['GET', 'POST']
)
def daftar_input_nilai_tp(penugasan_id, penilaian_id):

    # -----------------------------------------------------
    # 1. VALIDASI GURU DAN TAHUN PELAJARAN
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
    # INFORMASI KELAS
    # -----------------------------------------------------

    kelas = Kelas.query.get(penugasan.kelas_id)

    nama_kelas_lengkap = (
        f"{kelas.jenjang} {kelas.nama_kelas}"
        if kelas else '-'
    )

    # -----------------------------------------------------
    # 3. VALIDASI KEGIATAN PENILAIAN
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

    if penilaian.jenis in ('uts', 'uas'):
        return redirect(url_for(
            f'kelola_tp.input_nilai_{penilaian.jenis}',
            penugasan_id=penugasan.id,
            penilaian_id=penilaian.id
        ))

    if penilaian.jenis not in ('tugas', 'kuis', 'praktik'):
        flash(
            'Jenis penilaian ini tidak menggunakan matriks TP.',
            'warning'
        )
        return redirect(url_for(
            'input_nilai_guru.detail_penugasan',
            penugasan_id=penugasan.id
        ))

    # -----------------------------------------------------
    # 4. AMBIL TP AKTIF DAN TP LAMA YANG SUDAH DIGUNAKAN
    # -----------------------------------------------------

    daftar_pemetaan = (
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
        for item in daftar_pemetaan
    }

    tp_terpakai_ids = set(pemetaan_by_tp.keys())

    semua_tp = (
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

    daftar_tp = [
        tp for tp in semua_tp
        if tp.status == 'aktif' or tp.id in tp_terpakai_ids
    ]

    if not daftar_tp:
        flash(
            'Belum tersedia Tujuan Pembelajaran aktif untuk penugasan ini.',
            'warning'
        )
        return redirect(url_for(
            'input_nilai_guru.detail_penugasan',
            penugasan_id=penugasan.id
        ))

    # -----------------------------------------------------
    # 5. AMBIL SISWA KELAS PADA TAHUN PELAJARAN AKTIF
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
    tp_ids = [tp.id for tp in daftar_tp]

    # -----------------------------------------------------
    # 6. AMBIL NILAI YANG SUDAH TERSIMPAN
    # -----------------------------------------------------

    pemetaan_ids = [
        pemetaan.id
        for pemetaan in daftar_pemetaan
    ]

    nilai_lama = {}

    if pemetaan_ids and siswa_ids:

        daftar_nilai_lama = (
            NilaiTP.query
            .filter(
                NilaiTP.penilaian_tp_id.in_(pemetaan_ids),
                NilaiTP.siswa_id.in_(siswa_ids)
            )
            .all()
        )

        nilai_lama = {
            (item.penilaian_tp_id, item.siswa_id): item
            for item in daftar_nilai_lama
        }

    # -----------------------------------------------------
    # 7. SIMPAN SELURUH NILAI MATRIKS SEKALIGUS
    # -----------------------------------------------------

    if request.method == 'POST':

        perubahan_per_tp = {}
        kesalahan = []

        # Validasi seluruh input terlebih dahulu.
        # Belum ada perubahan database pada tahap ini.

        for tp in daftar_tp:

            for siswa in daftar_siswa:

                nama_field = f'nilai_{tp.id}_{siswa.id}'

                raw_nilai = (
                    request.form.get(nama_field, '')
                    .strip()
                    .replace(',', '.')
                )

                # Nilai kosong berarti belum dinilai.
                # Tidak menghapus nilai lama dan tidak dianggap nol.
                if not raw_nilai:
                    continue

                try:
                    nilai = Decimal(raw_nilai)

                    if not nilai.is_finite():
                        raise InvalidOperation

                except (InvalidOperation, ValueError):
                    kesalahan.append(
                        f'Nilai {siswa.nama} pada '
                        f'{tp.kode or "TP"} bukan angka yang valid.'
                    )
                    continue

                if nilai < 0 or nilai > 100:
                    kesalahan.append(
                        f'Nilai {siswa.nama} pada '
                        f'{tp.kode or "TP"} harus antara 0 sampai 100.'
                    )
                    continue

                nilai = nilai.quantize(
                    Decimal('0.01'),
                    rounding=ROUND_HALF_UP
                )

                perubahan_per_tp.setdefault(tp.id, []).append({
                    'siswa_id': siswa.id,
                    'nilai': nilai
                })

        if kesalahan:

            for pesan in kesalahan[:20]:
                flash(pesan, 'danger')

            if len(kesalahan) > 20:
                flash(
                    f'Masih terdapat {len(kesalahan) - 20} '
                    'kesalahan input lainnya.',
                    'warning'
                )

        elif not perubahan_per_tp:

            flash(
                'Belum ada nilai baru yang diisi. '
                'Tidak ada perubahan yang disimpan.',
                'warning'
            )

        else:

            try:

                jumlah_disimpan = 0
                siswa_berubah_per_tp = {}

                # Proses setiap TP yang memiliki nilai baru.
                for tp_id, daftar_perubahan in perubahan_per_tp.items():

                    pemetaan = pemetaan_by_tp.get(tp_id)

                    # Buat relasi otomatis hanya jika TP
                    # benar-benar memiliki nilai yang akan disimpan.
                    if not pemetaan:

                        tp = next(
                            (
                                item for item in daftar_tp
                                if item.id == tp_id
                            ),
                            None
                        )

                        if not tp or tp.status != 'aktif':
                            raise ValueError(
                                'TP tidak aktif tidak dapat digunakan '
                                'untuk penilaian baru.'
                            )

                        pemetaan = PenilaianTP(
                            penilaian_id=penilaian.id,
                            tujuan_pembelajaran_id=tp.id
                        )

                        db.session.add(pemetaan)
                        db.session.flush()

                        pemetaan_by_tp[tp_id] = pemetaan

                    siswa_berubah = []

                    for perubahan in daftar_perubahan:

                        siswa_id = perubahan['siswa_id']
                        nilai = perubahan['nilai']

                        data_nilai = nilai_lama.get(
                            (pemetaan.id, siswa_id)
                        )

                        if data_nilai:
                            data_nilai.nilai = nilai

                        else:
                            data_nilai = NilaiTP(
                                penilaian_tp_id=pemetaan.id,
                                siswa_id=siswa_id,
                                nilai=nilai,
                                catatan=None
                            )

                            db.session.add(data_nilai)

                        siswa_berubah.append(siswa_id)
                        jumlah_disimpan += 1

                    siswa_berubah_per_tp[tp_id] = siswa_berubah

                # Perbarui capaian TP untuk siswa yang nilainya berubah.
                for tp_id, daftar_siswa_berubah in siswa_berubah_per_tp.items():

                    if daftar_siswa_berubah:
                        hitung_dan_simpan_capaian_tp(
                            penugasan_id=penugasan.id,
                            tp_id=tp_id,
                            siswa_ids=daftar_siswa_berubah
                        )

                db.session.commit()

                flash(
                    f'{jumlah_disimpan} nilai berhasil disimpan. '
                    'Rekap capaian TP telah diperbarui.',
                    'success'
                )

                return redirect(url_for(
                    'kelola_tp.daftar_input_nilai_tp',
                    penugasan_id=penugasan.id,
                    penilaian_id=penilaian.id
                ))

            except Exception:

                db.session.rollback()

                current_app.logger.exception(
                    'GAGAL MENYIMPAN MATRIKS NILAI TP | '
                    'Penugasan ID: %s | Penilaian ID: %s',
                    penugasan.id,
                    penilaian.id
                )

                flash(
                    'Terjadi kesalahan saat menyimpan matriks nilai. '
                    'Tidak ada perubahan yang berhasil disimpan.',
                    'danger'
                )

    # -----------------------------------------------------
    # 8. AMBIL ULANG NILAI UNTUK DITAMPILKAN
    # -----------------------------------------------------

    nilai_matriks = {}

    if pemetaan_by_tp and siswa_ids:

        daftar_nilai = (
            NilaiTP.query
            .filter(
                NilaiTP.penilaian_tp_id.in_([
                    item.id for item in pemetaan_by_tp.values()
                ]),
                NilaiTP.siswa_id.in_(siswa_ids)
            )
            .all()
        )

        pemetaan_to_tp = {
            pemetaan.id: tp_id
            for tp_id, pemetaan in pemetaan_by_tp.items()
        }

        for item in daftar_nilai:

            tp_id = pemetaan_to_tp.get(item.penilaian_tp_id)

            if tp_id is not None:
                nilai_matriks[(tp_id, item.siswa_id)] = item

    # -----------------------------------------------------
    # 9. HITUNG PROGRES SETIAP TP
    # -----------------------------------------------------

    progres_tp = {}

    for tp in daftar_tp:

        jumlah_dinilai = sum(
            1
            for siswa in daftar_siswa
            if (
                (data := nilai_matriks.get((tp.id, siswa.id)))
                and data.nilai is not None
            )
        )

        progres_tp[tp.id] = {
            'jumlah_dinilai': jumlah_dinilai,
            'total_siswa': len(daftar_siswa),
            'persentase': (
                round(jumlah_dinilai / len(daftar_siswa) * 100)
                if daftar_siswa else 0
            ),
            'lengkap': (
                bool(daftar_siswa)
                and jumlah_dinilai == len(daftar_siswa)
            )
        }

    # -----------------------------------------------------
    # 10. HITUNG RATA-RATA PER SISWA
    # -----------------------------------------------------

    rata_rata_siswa = {}

    for siswa in daftar_siswa:

        nilai_terisi = [
            Decimal(str(data.nilai))
            for tp in daftar_tp
            if (
                (data := nilai_matriks.get((tp.id, siswa.id)))
                and data.nilai is not None
            )
        ]

        if nilai_terisi:

            rata_rata_siswa[siswa.id] = (
                sum(nilai_terisi, Decimal('0'))
                / Decimal(len(nilai_terisi))
            ).quantize(
                Decimal('0.01'),
                rounding=ROUND_HALF_UP
            )

        else:
            rata_rata_siswa[siswa.id] = None

    # -----------------------------------------------------
    # 11. RINGKASAN MATRIKS
    # -----------------------------------------------------

    jumlah_sel_terisi = sum(
        1
        for data in nilai_matriks.values()
        if data.nilai is not None
    )

    total_sel = len(daftar_tp) * len(daftar_siswa)

    return render_template(
        'sections/guru/daftar_input_nilai_tp.html',

        user=user,
        guru=guru,
        tahun_aktif=tahun_aktif,

        penugasan=penugasan,
        penilaian=penilaian,

        daftar_tp=daftar_tp,
        daftar_siswa=daftar_siswa,

        kelas=kelas,
        nama_kelas_lengkap=nama_kelas_lengkap,

        nilai_matriks=nilai_matriks,
        progres_tp=progres_tp,
        rata_rata_siswa=rata_rata_siswa,

        total_siswa=len(daftar_siswa),
        jumlah_sel_terisi=jumlah_sel_terisi,
        total_sel=total_sel,

        active_page='nilai_guru',
        halaman_aktif='utama'
    )

# =========================================================
# IMPORT NILAI TP DARI EXCEL
# =========================================================

def _ambil_konteks_matriks_import(penugasan_id, penilaian_id):
    """
    Mengambil dan memvalidasi konteks matriks nilai TP.
    Digunakan bersama oleh download, preview, dan confirm.
    """

    user, guru, tahun_aktif, response = get_guru_tp_context()

    if response:
        return None, None, None, None, None, None, response

    if not tahun_aktif:
        return None, None, None, None, None, None, (
            jsonify({
                'success': False,
                'message': 'Tahun pelajaran aktif belum tersedia.'
            }),
            400
        )

    penugasan = get_penugasan_tp_valid(
        penugasan_id,
        guru,
        tahun_aktif
    )

    if not penugasan:
        return None, None, None, None, None, None, (
            jsonify({
                'success': False,
                'message': 'Penugasan tidak ditemukan atau bukan hak akses Anda.'
            }),
            403
        )

    penilaian = Penilaian.query.filter_by(
        id=penilaian_id,
        pengaturan_mapel_kelas_id=penugasan.id,
        guru_id=guru.id,
        tahun_pelajaran=tahun_aktif.kode
    ).first()

    if not penilaian or penilaian.jenis not in (
        'tugas', 'kuis', 'praktik'
    ):
        return None, None, None, None, None, None, (
            jsonify({
                'success': False,
                'message': 'Sesi penilaian tidak valid untuk impor Nilai TP.'
            }),
            400
        )

    daftar_pemetaan = (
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
        for item in daftar_pemetaan
    }

    tp_terpakai_ids = set(pemetaan_by_tp.keys())

    semua_tp = (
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

    daftar_tp = [
        tp for tp in semua_tp
        if tp.status == 'aktif' or tp.id in tp_terpakai_ids
    ]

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

    if not daftar_tp:
        return None, None, None, None, None, None, (
            jsonify({
                'success': False,
                'message': 'Belum ada TP yang tersedia untuk diimpor.'
            }),
            400
        )

    if not daftar_siswa:
        return None, None, None, None, None, None, (
            jsonify({
                'success': False,
                'message': 'Belum ada peserta didik pada penugasan ini.'
            }),
            400
        )

    return (
        user,
        guru,
        tahun_aktif,
        penugasan,
        penilaian,
        (daftar_tp, daftar_siswa, pemetaan_by_tp),
        None
    )

def _buat_excel_nilai_tp(
    user,
    tahun_aktif,
    penugasan,
    penilaian,
    daftar_tp,
    daftar_siswa,
    pemetaan_by_tp
):
    """Membuat template Excel nilai TP dengan proteksi identitas."""

    wb = Workbook()
    ws = wb.active
    ws.title = 'Nilai TP'

    # ==========================================
    # WARNA
    # ==========================================
    HIJAU = '145A45'
    HIJAU_MUDA = 'EAF3EE'
    EMAS = 'C8A96A'
    PUTIH = 'FFFFFF'
    ABU = '64748B'
    GARIS = 'D9E5DF'
    BIRU_INPUT = 'EAF3FF'

    # ==========================================
    # INFORMASI KELAS DAN PENUGASAN
    # ==========================================
    nama_mapel = (
        getattr(penugasan.mata_pelajaran, 'nama_pelajaran', '')
        or ''
    )

    kelas = penugasan.kelas

    jenjang = getattr(kelas, 'jenjang', '') or ''
    nama_kelas = getattr(kelas, 'nama_kelas', '') or ''

    identitas_kelas = ' - '.join(
        bagian for bagian in [jenjang, nama_kelas] if bagian
    )

    # ==========================================
    # JUDUL DAN IDENTITAS
    # ==========================================
    jumlah_kolom = 3 + len(daftar_tp)
    kolom_akhir = get_column_letter(max(jumlah_kolom, 3))

    ws.merge_cells(f'A1:{kolom_akhir}1')
    ws['A1'] = 'LEMBAR INPUT NILAI TUJUAN PEMBELAJARAN'

    ws['A1'].font = Font(
        name='Arial',
        size=15,
        bold=True,
        color=PUTIH
    )
    ws['A1'].fill = PatternFill(
        'solid',
        fgColor=HIJAU
    )
    ws['A1'].alignment = Alignment(
        horizontal='center',
        vertical='center'
    )
    ws.row_dimensions[1].height = 34

    informasi = [
        ('Mata Pelajaran', nama_mapel),
        ('Kelas / Rombel', identitas_kelas),
        ('Tahun Pelajaran', tahun_aktif.kode),
        ('Sesi Penilaian', penilaian.judul),
    ]

    for nomor, (label, nilai) in enumerate(informasi, start=3):
        ws.cell(nomor, 1, label)
        ws.cell(nomor, 2, ':')
        ws.cell(nomor, 3, nilai)

        ws.merge_cells(
            start_row=nomor,
            start_column=3,
            end_row=nomor,
            end_column=max(jumlah_kolom, 3)
        )

        ws.cell(nomor, 1).font = Font(
            bold=True,
            color=HIJAU
        )
        ws.cell(nomor, 1).fill = PatternFill(
            'solid',
            fgColor=HIJAU_MUDA
        )

        ws.cell(nomor, 3).font = Font(
            bold=True,
            color='26352E'
        )

        for kolom in range(1, jumlah_kolom + 1):
            ws.cell(nomor, kolom).alignment = Alignment(
                vertical='center',
                wrap_text=True
            )

        ws.row_dimensions[nomor].height = 23

    # ==========================================
    # PETUNJUK SINGKAT
    # ==========================================
    baris_petunjuk = 8

    ws.merge_cells(
        start_row=baris_petunjuk,
        start_column=1,
        end_row=baris_petunjuk,
        end_column=jumlah_kolom
    )

    ws.cell(
        baris_petunjuk,
        1,
        'PETUNJUK: Isi hanya kolom nilai TP. Nilai harus berupa angka 0–100. '
        'Sel kosong akan dilewati dan tidak menghapus nilai yang sudah tersimpan.'
    )

    ws.cell(baris_petunjuk, 1).font = Font(
        italic=True,
        color=ABU,
        size=9
    )
    ws.cell(baris_petunjuk, 1).alignment = Alignment(
        vertical='center',
        wrap_text=True
    )
    ws.row_dimensions[baris_petunjuk].height = 30

    # ==========================================
    # HEADER TABEL
    # ==========================================
    BARIS_HEADER = 10
    BARIS_DATA = BARIS_HEADER + 1

    header = [
        'No',
        'NISN',
        'Nama Peserta Didik'
    ] + [
        tp.kode or f'TP-{tp.urutan}'
        for tp in daftar_tp
    ]

    for kolom, judul in enumerate(header, start=1):
        cell = ws.cell(
            row=BARIS_HEADER,
            column=kolom,
            value=judul
        )

        cell.font = Font(
            bold=True,
            color=PUTIH
        )
        cell.fill = PatternFill(
            'solid',
            fgColor=HIJAU
        )
        cell.alignment = Alignment(
            horizontal='center',
            vertical='center',
            wrap_text=True
        )
        cell.border = Border(
            bottom=Side(
                style='medium',
                color=EMAS
            )
        )

    ws.row_dimensions[BARIS_HEADER].height = 36

    # ==========================================
    # AMBIL NILAI YANG SUDAH TERSIMPAN
    # ==========================================
    nilai_tersimpan = {}

    daftar_id_pemetaan = [
        pemetaan.id
        for pemetaan in pemetaan_by_tp.values()
        if pemetaan
    ]

    if daftar_id_pemetaan:
        daftar_nilai_db = NilaiTP.query.filter(
            NilaiTP.penilaian_tp_id.in_(daftar_id_pemetaan)
        ).all()

        pemetaan_id_ke_tp = {
            pemetaan.id: tp_id
            for tp_id, pemetaan in pemetaan_by_tp.items()
            if pemetaan
        }

        for data_nilai in daftar_nilai_db:
            tp_id = pemetaan_id_ke_tp.get(
                data_nilai.penilaian_tp_id
            )

            if tp_id is None:
                continue

            nilai_tersimpan[
                (tp_id, data_nilai.siswa_id)
            ] = (
                float(data_nilai.nilai)
                if data_nilai.nilai is not None
                else None
            )

    # ==========================================
    # DATA PESERTA DIDIK
    # ==========================================
    for nomor, siswa in enumerate(daftar_siswa, start=1):

        baris = BARIS_DATA + nomor - 1

        data = [
            nomor,
            getattr(siswa, 'nisn', '') or '',
            siswa.nama or ''
        ] + [
            nilai_tersimpan.get((tp.id, siswa.id))
            for tp in daftar_tp
        ]

        for kolom, nilai in enumerate(data, start=1):
            cell = ws.cell(
                row=baris,
                column=kolom,
                value=nilai
            )

            cell.alignment = Alignment(
                vertical='center',
                horizontal='left' if kolom == 3 else 'center'
            )

            cell.border = Border(
                bottom=Side(
                    style='thin',
                    color=GARIS
                )
            )

            # Semua sel dikunci secara default.
            cell.protection = Protection(locked=True)

            # Kolom nilai TP saja yang dibuka.
            if kolom >= 4:
                cell.protection = Protection(locked=False)

                cell.fill = PatternFill(
                    'solid',
                    fgColor=BIRU_INPUT
                )

                cell.font = Font(
                    color='174EA6'
                )

                cell.number_format = '0.00'

            cell.alignment = Alignment(
                vertical='center',
                horizontal='left' if kolom == 3 else 'center'
            )

        ws.row_dimensions[baris].height = 24

    # ==========================================
    # LEBAR KOLOM
    # ==========================================
    ws.column_dimensions['A'].width = 8
    ws.column_dimensions['B'].width = 20
    ws.column_dimensions['C'].width = 36

    for kolom in range(4, jumlah_kolom + 1):
        ws.column_dimensions[
            get_column_letter(kolom)
        ].width = 16

    # ==========================================
    # FREEZE DAN FILTER
    # ==========================================
    ws.freeze_panes = f'D{BARIS_DATA}'

    if daftar_siswa:
        ws.auto_filter.ref = (
            f'A{BARIS_HEADER}:'
            f'{kolom_akhir}{BARIS_HEADER + len(daftar_siswa)}'
        )

    # ==========================================
    # PROTEKSI SHEET
    # ==========================================
    ws.protection.sheet = True
    ws.protection.selectLockedCells = True
    ws.protection.selectUnlockedCells = False
    ws.protection.formatCells = True
    ws.protection.formatColumns = True
    ws.protection.formatRows = True
    ws.protection.insertColumns = True
    ws.protection.insertRows = True
    ws.protection.deleteColumns = True
    ws.protection.deleteRows = True
    ws.protection.sort = False
    ws.protection.autoFilter = False

    # ==========================================
    # SHEET PETUNJUK
    # ==========================================
    petunjuk = wb.create_sheet('Petunjuk')

    isi_petunjuk = [
        ['PETUNJUK IMPORT NILAI TP'],
        [''],
        ['1. Isi nilai pada kolom TP sesuai peserta didik.'],
        ['2. Nilai harus berupa angka antara 0 sampai 100.'],
        ['3. Nilai boleh menggunakan angka desimal.'],
        ['4. Gunakan koma atau titik sebagai pemisah desimal.'],
        ['5. Sel kosong akan dilewati dan tidak menghapus nilai lama.'],
        ['6. Jangan mengubah nama, NISN, atau urutan peserta didik.'],
        ['7. Jangan mengubah nama kolom TP.'],
        ['8. Jangan menghapus atau mengganti nama sheet.'],
        ['9. Hanya kolom nilai TP yang dapat diedit.'],
        ['10. Unggah kembali file dalam format .xlsx.'],
        [''],
        [f'Mata Pelajaran: {nama_mapel}'],
        [f'Kelas / Rombel: {identitas_kelas}'],
        [f'Tahun Pelajaran: {tahun_aktif.kode}'],
        [f'Sesi Penilaian: {penilaian.judul}'],
    ]

    for row in isi_petunjuk:
        petunjuk.append(row)

    petunjuk['A1'].font = Font(
        bold=True,
        color=HIJAU,
        size=14
    )

    petunjuk.column_dimensions['A'].width = 100

    for row in petunjuk.iter_rows():
        for cell in row:
            cell.alignment = Alignment(
                vertical='center',
                wrap_text=True
            )
            cell.protection = Protection(locked=True)

    petunjuk.protection.sheet = True

    # ==========================================
    # METADATA TERSEMBUNYI
    # ==========================================
    meta = wb.create_sheet('_META')

    metadata = [
        ['key', 'value'],
        ['format', 'NILAI_TP_V1'],
        ['user_id', str(user.id)],
        ['penugasan_id', str(penugasan.id)],
        ['penilaian_id', str(penilaian.id)],
        ['kelas_id', str(penugasan.kelas_id)],
        ['mata_pelajaran_id', str(penugasan.mata_pelajaran_id)],
        ['tahun_pelajaran', str(tahun_aktif.kode)],
        ['jumlah_tp', str(len(daftar_tp))],
        ['jumlah_siswa', str(len(daftar_siswa))],
        ['header_row', str(BARIS_HEADER)],
        ['data_start_row', str(BARIS_DATA)],
    ]

    for row in metadata:
        meta.append(row)

    meta.append(['TP_IDS'])

    for tp in daftar_tp:
        meta.append([
            str(tp.id),
            str(tp.kode or '')
        ])

    meta.append(['SISWA_IDS'])

    for siswa in daftar_siswa:
        meta.append([
            str(siswa.id),
            str(getattr(siswa, 'nisn', '') or ''),
            str(siswa.nama or '')
        ])

    meta.sheet_state = 'hidden'
    meta.protection.sheet = True

    # ==========================================
    # OUTPUT
    # ==========================================
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    return output

@kelola_tp_bp.route(
    '/penugasan/<int:penugasan_id>/penilaian/<int:penilaian_id>/tp/nilai/template-excel',
    methods=['GET']
)
def download_template_nilai_tp(penugasan_id, penilaian_id):

    (
        user,
        guru,
        tahun_aktif,
        penugasan,
        penilaian,
        data,
        response
    ) = _ambil_konteks_matriks_import(
        penugasan_id,
        penilaian_id
    )

    if response:
        return response

    daftar_tp, daftar_siswa, pemetaan_by_tp = data

    file_excel = _buat_excel_nilai_tp(
        user,
        tahun_aktif,
        penugasan,
        penilaian,
        daftar_tp,
        daftar_siswa,
        pemetaan_by_tp
    )

    return send_file(
        file_excel,
        as_attachment=True,
        download_name='Template_Import_Nilai_TP.xlsx',
        mimetype=(
            'application/vnd.openxmlformats-officedocument.'
            'spreadsheetml.sheet'
        )
    )


def _baca_template_nilai_tp(
    file,
    user,
    tahun_aktif,
    penugasan,
    penilaian,
    daftar_tp,
    daftar_siswa
):
    """Memeriksa isi, identitas, dan metadata Excel sebelum nilai disimpan."""

    wb = load_workbook(
        file,
        read_only=True,
        data_only=True
    )

    try:
        # ==========================================
        # 1. VALIDASI SHEET
        # ==========================================
        if (
            'Nilai TP' not in wb.sheetnames
            or '_META' not in wb.sheetnames
        ):
            raise ValueError(
                'Template tidak dikenali. Unduh kembali template resmi.'
            )

        ws = wb['Nilai TP']
        meta = wb['_META']

        # ==========================================
        # 2. BACA METADATA
        # ==========================================
        metadata = {}

        for row in meta.iter_rows(
            min_row=2,
            max_col=2,
            values_only=True
        ):
            if row[0] is not None:
                metadata[str(row[0])] = str(row[1] or '')

        metadata_wajib = {
            'format': 'NILAI_TP_V1',
            'user_id': str(user.id),
            'penugasan_id': str(penugasan.id),
            'penilaian_id': str(penilaian.id),
            'kelas_id': str(penugasan.kelas_id),
            'mata_pelajaran_id': str(penugasan.mata_pelajaran_id),
            'tahun_pelajaran': str(tahun_aktif.kode),
            'jumlah_tp': str(len(daftar_tp)),
            'jumlah_siswa': str(len(daftar_siswa)),
            'header_row': '10',
            'data_start_row': '11'
        }

        for key, expected in metadata_wajib.items():
            if metadata.get(key) != expected:
                raise ValueError(
                    'File Excel tidak sesuai dengan penugasan atau '
                    'sesi penilaian yang sedang dibuka. '
                    'Silakan unduh template terbaru.'
                )

        BARIS_HEADER = int(metadata['header_row'])
        BARIS_DATA = int(metadata['data_start_row'])

        # ==========================================
        # 3. VALIDASI METADATA TP DAN SISWA
        # ==========================================
        rows_meta = list(
            meta.iter_rows(values_only=True)
        )

        try:
            index_tp = next(
                i for i, row in enumerate(rows_meta)
                if row and row[0] == 'TP_IDS'
            )

            index_siswa = next(
                i for i, row in enumerate(rows_meta)
                if row and row[0] == 'SISWA_IDS'
            )

        except StopIteration:
            raise ValueError(
                'Metadata TP atau peserta didik tidak lengkap.'
            )

        if index_siswa <= index_tp:
            raise ValueError(
                'Struktur metadata template tidak valid.'
            )

        tp_meta = [
            (
                str(row[0]),
                str(row[1] or '')
            )
            for row in rows_meta[index_tp + 1:index_siswa]
            if row and row[0] is not None
        ]

        siswa_meta = [
            (
                str(row[0]),
                str(row[1] or ''),
                str(row[2] or '')
            )
            for row in rows_meta[index_siswa + 1:]
            if row and row[0] is not None
        ]

        tp_seharusnya = [
            (
                str(tp.id),
                str(tp.kode or '')
            )
            for tp in daftar_tp
        ]

        siswa_seharusnya = [
            (
                str(siswa.id),
                str(getattr(siswa, 'nisn', '') or ''),
                str(siswa.nama or '')
            )
            for siswa in daftar_siswa
        ]

        if tp_meta != tp_seharusnya:
            raise ValueError(
                'Daftar TP pada file telah berubah atau tidak sesuai '
                'dengan matriks penilaian saat ini.'
            )

        if siswa_meta != siswa_seharusnya:
            raise ValueError(
                'Identitas atau daftar peserta didik pada metadata '
                'tidak sesuai dengan kelas saat ini.'
            )

        # ==========================================
        # 4. VALIDASI HEADER TABEL
        # ==========================================
        header_seharusnya = [
            'No',
            'NISN',
            'Nama Peserta Didik'
        ] + [
            tp.kode or f'TP-{tp.urutan}'
            for tp in daftar_tp
        ]

        header_file = [
            str(cell or '').strip()
            for cell in next(
                ws.iter_rows(
                    min_row=BARIS_HEADER,
                    max_row=BARIS_HEADER,
                    max_col=len(header_seharusnya),
                    values_only=True
                )
            )
        ]

        if header_file != header_seharusnya:
            raise ValueError(
                'Susunan kolom Excel berubah. '
                'Gunakan template resmi tanpa mengubah judul kolom.'
            )

        # ==========================================
        # 5. VALIDASI JUMLAH BARIS
        # ==========================================
        jumlah_kolom = len(daftar_tp) + 3

        baris_terakhir = (
            BARIS_DATA + len(daftar_siswa) - 1
        )

        if ws.max_row != baris_terakhir:
            raise ValueError(
                'Jumlah baris peserta didik berubah. '
                'Jangan menghapus atau menambahkan baris.'
            )

        hasil = []
        daftar_error = []

        # ==========================================
        # 6. VALIDASI IDENTITAS DAN NILAI
        # ==========================================
        for index, siswa in enumerate(daftar_siswa):

            nomor_baris = BARIS_DATA + index

            row = next(
                ws.iter_rows(
                    min_row=nomor_baris,
                    max_row=nomor_baris,
                    max_col=jumlah_kolom,
                    values_only=True
                )
            )

            # --------------------------------------
            # Nomor urut
            # --------------------------------------
            nomor_file = row[0]

            if (
                nomor_file is None
                or str(nomor_file).strip() != str(index + 1)
            ):
                daftar_error.append(
                    f'Baris {nomor_baris}: Nomor urut peserta didik '
                    'berubah atau tidak sesuai.'
                )
                continue

            # --------------------------------------
            # NISN dan nama
            # --------------------------------------
            nisn_file = str(row[1] or '').strip()
            nama_file = str(row[2] or '').strip()

            nisn_db = str(
                getattr(siswa, 'nisn', '') or ''
            ).strip()

            nama_db = str(siswa.nama or '').strip()

            if (
                nisn_file != nisn_db
                or nama_file != nama_db
            ):
                daftar_error.append(
                    f'Baris {nomor_baris}: Identitas peserta didik '
                    f'berubah atau tidak sesuai ({nama_db}).'
                )
                continue

            # --------------------------------------
            # Nilai setiap TP
            # --------------------------------------
            for index_tp, tp in enumerate(daftar_tp):

                raw = row[index_tp + 3]

                if raw is None or str(raw).strip() == '':
                    continue

                try:
                    nilai = Decimal(
                        str(raw).strip().replace(',', '.')
                    )

                    if not nilai.is_finite():
                        raise InvalidOperation

                except (InvalidOperation, ValueError):
                    daftar_error.append(
                        f'Baris {nomor_baris}, '
                        f'{tp.kode or "TP"}: '
                        'Nilai harus berupa angka.'
                    )
                    continue

                if nilai < 0 or nilai > 100:
                    daftar_error.append(
                        f'Baris {nomor_baris}, '
                        f'{tp.kode or "TP"}: '
                        'Nilai harus antara 0 sampai 100.'
                    )
                    continue

                nilai = nilai.quantize(
                    Decimal('0.01'),
                    rounding=ROUND_HALF_UP
                )

                hasil.append({
                    'tp_id': tp.id,
                    'siswa_id': siswa.id,
                    'nama_siswa': siswa.nama,
                    'kode_tp': tp.kode or f'TP-{tp.urutan}',
                    'nilai': str(nilai)
                })

        # ==========================================
        # 7. HASIL VALIDASI
        # ==========================================
        if daftar_error:
            raise ValueError(
                '\n'.join(daftar_error[:30])
            )

        if not hasil:
            raise ValueError(
                'Tidak ditemukan nilai yang dapat diimpor. '
                'Pastikan setidaknya ada satu sel nilai yang diisi.'
            )

        return hasil

    finally:
        wb.close()


@kelola_tp_bp.route(
    '/penugasan/<int:penugasan_id>/penilaian/<int:penilaian_id>/tp/nilai/import-preview',
    methods=['POST']
)
def preview_import_nilai_tp(penugasan_id, penilaian_id):

    (
        user,
        guru,
        tahun_aktif,
        penugasan,
        penilaian,
        data,
        response
    ) = _ambil_konteks_matriks_import(
        penugasan_id,
        penilaian_id
    )

    if response:
        return response

    file = request.files.get('file_excel')

    if not file or not file.filename:
        return jsonify({
            'success': False,
            'message': 'Silakan pilih file Excel terlebih dahulu.'
        }), 400

    if not file.filename.lower().endswith('.xlsx'):
        return jsonify({
            'success': False,
            'message': 'File harus berformat .xlsx.'
        }), 400

    isi_file = file.read()

    if not isi_file:
        return jsonify({
            'success': False,
            'message': 'File Excel kosong.'
        }), 400

    if len(isi_file) > 5 * 1024 * 1024:
        return jsonify({
            'success': False,
            'message': 'Ukuran file maksimal 5 MB.'
        }), 400

    daftar_tp, daftar_siswa, pemetaan_by_tp = data

    try:
        hasil = _baca_template_nilai_tp(
            io.BytesIO(isi_file),
            user,
            tahun_aktif,
            penugasan,
            penilaian,
            daftar_tp,
            daftar_siswa
        )

        token = uuid.uuid4().hex

        folder = os.path.join(
            current_app.instance_path,
            'tmp_import_nilai_tp'
        )

        os.makedirs(folder, exist_ok=True)

        path_file = os.path.join(
            folder,
            f'{token}.json'
        )

        with open(path_file, 'w', encoding='utf-8') as f:
            json.dump(
                hasil,
                f,
                ensure_ascii=False
            )

        daftar_token = session.get(
            'import_nilai_tp_tokens',
            {}
        )

        daftar_token[token] = {
            'user_id': user.id,
            'penugasan_id': penugasan.id,
            'penilaian_id': penilaian.id
        }

        session['import_nilai_tp_tokens'] = daftar_token
        session.modified = True

        return jsonify({
            'success': True,
            'token': token,
            'total_nilai': len(hasil),
            'preview': hasil[:100],
            'message': (
                f'{len(hasil)} nilai lolos pemeriksaan '
                'dan siap diimpor.'
            )
        })

    except ValueError as e:
        return jsonify({
            'success': False,
            'message': str(e)
        }), 400

    except Exception:
        current_app.logger.exception(
            'Gagal memeriksa Excel Nilai TP.'
        )

        return jsonify({
            'success': False,
            'message': 'Terjadi kesalahan saat membaca file Excel.'
        }), 400

@kelola_tp_bp.route(
    '/penugasan/<int:penugasan_id>/penilaian/<int:penilaian_id>/tp/nilai/import-confirm',
    methods=['POST']
)
def confirm_import_nilai_tp(penugasan_id, penilaian_id):

    (
        user,
        guru,
        tahun_aktif,
        penugasan,
        penilaian,
        data,
        response
    ) = _ambil_konteks_matriks_import(
        penugasan_id,
        penilaian_id
    )

    if response:
        return response

    token = request.form.get('token', '').strip()

    if not token or not token.isalnum() or len(token) != 32:
        return jsonify({
            'success': False,
            'message': 'Token pratinjau tidak valid. Silakan ulangi proses impor.'
        }), 400

    daftar_token = session.get(
        'import_nilai_tp_tokens',
        {}
    )

    data_token = daftar_token.get(token)

    if not data_token or (
        data_token.get('user_id') != user.id
        or data_token.get('penugasan_id') != penugasan.id
        or data_token.get('penilaian_id') != penilaian.id
    ):
        return jsonify({
            'success': False,
            'message': 'Pratinjau tidak ditemukan atau sudah kedaluwarsa.'
        }), 400

    folder = os.path.join(
        current_app.instance_path,
        'tmp_import_nilai_tp'
    )

    path_file = os.path.join(
        folder,
        f'{token}.json'
    )

    if not os.path.isfile(path_file):
        return jsonify({
            'success': False,
            'message': 'Data pratinjau sudah tidak tersedia. Silakan unggah ulang.'
        }), 400

    try:
        with open(path_file, 'r', encoding='utf-8') as f:
            hasil = json.load(f)

        daftar_tp, daftar_siswa, pemetaan_by_tp = data

        tp_valid = {tp.id: tp for tp in daftar_tp}
        siswa_valid = {siswa.id: siswa for siswa in daftar_siswa}

        # Validasi ulang semua ID dan nilai sebelum menyimpan.
        perubahan_per_tp = {}

        for item in hasil:
            tp_id = int(item['tp_id'])
            siswa_id = int(item['siswa_id'])

            if tp_id not in tp_valid or siswa_id not in siswa_valid:
                raise ValueError(
                    'Ada data TP atau peserta didik yang tidak lagi valid.'
                )

            nilai = Decimal(str(item['nilai']))

            if not nilai.is_finite() or nilai < 0 or nilai > 100:
                raise ValueError('Ditemukan nilai di luar rentang 0 sampai 100.')

            perubahan_per_tp.setdefault(tp_id, []).append({
                'siswa_id': siswa_id,
                'nilai': nilai.quantize(
                    Decimal('0.01'),
                    rounding=ROUND_HALF_UP
                )
            })

        jumlah_disimpan = 0
        siswa_berubah_per_tp = {}

        for tp_id, daftar_perubahan in perubahan_per_tp.items():

            tp = tp_valid[tp_id]
            pemetaan = pemetaan_by_tp.get(tp_id)

            if not pemetaan:
                if tp.status != 'aktif':
                    raise ValueError(
                        f'{tp.kode or "TP"} sudah nonaktif dan belum '
                        'pernah digunakan pada sesi penilaian ini.'
                    )

                pemetaan = PenilaianTP(
                    penilaian_id=penilaian.id,
                    tujuan_pembelajaran_id=tp.id
                )

                db.session.add(pemetaan)
                db.session.flush()

                pemetaan_by_tp[tp_id] = pemetaan

            siswa_ids_perubahan = [
                item['siswa_id']
                for item in daftar_perubahan
            ]

            nilai_lama = {
                item.siswa_id: item
                for item in NilaiTP.query.filter(
                    NilaiTP.penilaian_tp_id == pemetaan.id,
                    NilaiTP.siswa_id.in_(siswa_ids_perubahan)
                ).all()
            }

            siswa_berubah = []

            for perubahan in daftar_perubahan:
                siswa_id = perubahan['siswa_id']
                nilai = perubahan['nilai']

                data_nilai = nilai_lama.get(siswa_id)

                if data_nilai:
                    data_nilai.nilai = nilai
                else:
                    db.session.add(
                        NilaiTP(
                            penilaian_tp_id=pemetaan.id,
                            siswa_id=siswa_id,
                            nilai=nilai,
                            catatan=None
                        )
                    )

                siswa_berubah.append(siswa_id)
                jumlah_disimpan += 1

            siswa_berubah_per_tp[tp_id] = siswa_berubah

        for tp_id, siswa_ids in siswa_berubah_per_tp.items():
            if siswa_ids:
                hitung_dan_simpan_capaian_tp(
                    penugasan_id=penugasan.id,
                    tp_id=tp_id,
                    siswa_ids=siswa_ids
                )

        db.session.commit()

        # Hapus file sementara dan token setelah berhasil.
        try:
            os.remove(path_file)
        except OSError:
            current_app.logger.warning(
                'File sementara import Nilai TP gagal dihapus: %s',
                token
            )

        daftar_token.pop(token, None)
        session['import_nilai_tp_tokens'] = daftar_token
        session.modified = True

        return jsonify({
            'success': True,
            'total': jumlah_disimpan,
            'message': (
                f'{jumlah_disimpan} nilai berhasil diimpor. '
                'Rekap capaian TP telah diperbarui.'
            )
        })

    except Exception as e:
        db.session.rollback()

        current_app.logger.exception(
            'Gagal menyimpan hasil import Nilai TP.'
        )

        return jsonify({
            'success': False,
            'message': str(e) if isinstance(e, ValueError)
            else 'Terjadi kesalahan saat menyimpan nilai. Tidak ada perubahan yang disimpan.'
        }), 400

@kelola_tp_bp.route(
    '/penugasan/<int:penugasan_id>/input-nilai-tugas',
    methods=['GET']
)
def buka_matriks_nilai_tugas(penugasan_id):

    user, guru, tahun_aktif, response = get_guru_tp_context()

    if response:
        return response

    if not tahun_aktif:
        flash('Tahun pelajaran aktif belum tersedia.', 'warning')
        return redirect(url_for('input_nilai_guru.index'))

    penugasan = get_penugasan_tp_valid(
        penugasan_id,
        guru,
        tahun_aktif
    )

    if not penugasan:
        flash('Penugasan tidak ditemukan.', 'danger')
        return redirect(url_for('input_nilai_guru.index'))

    # Cari wadah penilaian khusus matriks TP.
    penilaian = Penilaian.query.filter_by(
        pengaturan_mapel_kelas_id=penugasan.id,
        guru_id=guru.id,
        tahun_pelajaran=tahun_aktif.kode,
        jenis='tugas',
        jurnal_id=None,
        judul='Penilaian Nilai TP'
    ).first()

    # Buat jika belum tersedia.
    if not penilaian:
        try:
            penilaian = Penilaian(
                jurnal_id=None,
                pengaturan_mapel_kelas_id=penugasan.id,
                guru_id=guru.id,
                tahun_pelajaran=tahun_aktif.kode,
                jenis='tugas',
                judul='Penilaian Nilai TP',
                deskripsi='Input nilai seluruh Tujuan Pembelajaran.',
                nilai_maksimal=100,
                bobot=0,
                status='aktif'
            )

            db.session.add(penilaian)
            db.session.commit()

        except Exception:
            db.session.rollback()

            current_app.logger.exception(
                'Gagal menyiapkan matriks nilai TP.'
            )

            flash('Gagal menyiapkan input nilai TP.', 'danger')
            return redirect(url_for(
                'input_nilai_guru.detail_penugasan',
                penugasan_id=penugasan.id
            ))

    return redirect(url_for(
        'kelola_tp.daftar_input_nilai_tp',
        penugasan_id=penugasan.id,
        penilaian_id=penilaian.id
    ))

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