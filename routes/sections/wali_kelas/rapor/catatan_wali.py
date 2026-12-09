
from io import BytesIO
from flask import send_file
from openpyxl import Workbook, load_workbook
from openpyxl.styles import (
    Font,
    PatternFill,
    Border,
    Side,
    Alignment,
    Protection
)
from openpyxl.worksheet.protection import SheetProtection
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter

from flask import (
    Blueprint,
    render_template,
    session,
    redirect,
    url_for,
    abort,
    request,
    flash,
    current_app
)

from models import (
    db,
    User,
    Guru,
    Kelas,
    Siswa,
    RiwayatKelas,
    TahunPelajaran,
    CatatanWaliKelas
)


catatan_wali_bp = Blueprint(
    'catatan_wali',
    __name__,
    url_prefix='/wali-kelas/catatan'
)


# =====================================================
# HELPER: VALIDASI AKUN, GURU, TAHUN, DAN KELAS
# =====================================================

def ambil_konteks_kelas(kelas_id):

    if (
        not session.get('logged_in')
        or session.get('sistem_mode') != 'sekolah'
        or not session.get('user_id')
    ):
        return None

    user = User.query.get(session.get('user_id'))

    if not user or not user.guru_id:
        abort(403)

    guru = Guru.query.get(user.guru_id)

    if not guru:
        abort(403)

    tahun_pelajaran = (
        TahunPelajaran.query
        .filter_by(aktif=True)
        .order_by(TahunPelajaran.id.desc())
        .first()
    )

    if not tahun_pelajaran:
        abort(404)

    kode_tp = tahun_pelajaran.kode
    tahun_dasar = kode_tp.split('-')[0].strip()

    kelas = Kelas.query.filter_by(
        id=kelas_id,
        wali_kelas_id=guru.id,
        tahun_pelajaran=tahun_dasar
    ).first()

    if not kelas:
        abort(404)

    return {
        'user': user,
        'guru': guru,
        'kelas': kelas,
        'tahun_pelajaran': tahun_pelajaran,
        'kode_tp': kode_tp
    }


# =====================================================
# HELPER: DAFTAR SISWA SEMESTER AKTIF
# =====================================================

def ambil_daftar_siswa(kelas_id, kode_tp):

    return (
        db.session.query(Siswa)
        .join(
            RiwayatKelas,
            RiwayatKelas.siswa_id == Siswa.id
        )
        .filter(
            RiwayatKelas.kelas_id == kelas_id,
            RiwayatKelas.tahun_pelajaran == kode_tp
        )
        .order_by(Siswa.nama.asc())
        .all()
    )


# =====================================================
# HELPER: FORMAT DAN PEMBUATAN TEMPLATE EXCEL
# =====================================================

def buat_template_catatan(konteks, daftar_siswa):

    wb = Workbook()
    ws = wb.active
    ws.title = 'Catatan Wali Kelas'

    kelas = konteks['kelas']
    guru = konteks['guru']
    tp = konteks['tahun_pelajaran']
    kode_tp = konteks['kode_tp']

    hijau = '087653'
    hijau_gelap = '064E3B'
    hijau_muda = 'EDF7F0'
    emas = 'B18A4B'
    putih = 'FFFFFF'
    abu = '78867E'
    garis = 'DCE7DF'

    thin_border = Border(
        bottom=Side(style='thin', color=garis)
    )

    # -------------------------------------------------
    # JUDUL
    # -------------------------------------------------

    ws.merge_cells('A1:D1')
    ws['A1'] = 'SMPU HAMZANWADI'
    ws['A1'].font = Font(
        name='Aptos Display',
        size=16,
        bold=True,
        color=putih
    )
    ws['A1'].fill = PatternFill('solid', fgColor=hijau_gelap)
    ws['A1'].alignment = Alignment(
        horizontal='left',
        vertical='center'
    )

    for cell in ws[1][:4]:
        cell.fill = PatternFill('solid', fgColor=hijau_gelap)

    ws.row_dimensions[1].height = 32

    ws.merge_cells('A2:D2')
    ws['A2'] = 'TEMPLATE IMPORT CATATAN WALI KELAS'
    ws['A2'].font = Font(
        name='Aptos',
        size=11,
        bold=True,
        color=hijau_gelap
    )
    ws['A2'].alignment = Alignment(vertical='center')
    ws.row_dimensions[2].height = 24

    # -------------------------------------------------
    # IDENTITAS KELAS
    # -------------------------------------------------

    identitas = [
        ('A4', 'Kelas', 'B4', f'{kelas.jenjang} {kelas.nama_kelas}'),
        ('C4', 'Wali Kelas', 'D4', guru.nama),
        ('A5', 'Tahun Pelajaran', 'B5', kode_tp),
        (
            'C5',
            'Semester',
            'D5',
            'Ganjil' if tp.semester == 1 else 'Genap'
        )
    ]

    for label_cell, label, value_cell, value in identitas:
        ws[label_cell] = label
        ws[label_cell].font = Font(
            name='Aptos',
            size=10,
            bold=True,
            color=abu
        )

        ws[value_cell] = str(value or '-')
        ws[value_cell].font = Font(
            name='Aptos',
            size=10,
            bold=True,
            color=hijau_gelap
        )

    # Metadata tersembunyi untuk validasi server
    ws['F1'] = str(kelas.id)
    ws['F2'] = str(guru.id)
    ws['F3'] = kode_tp

    # -------------------------------------------------
    # PETUNJUK
    # -------------------------------------------------

    ws.merge_cells('A6:D6')
    ws['A6'] = (
        'Petunjuk: Isi atau perbarui kolom CATATAN saja. '
        'Kolom identitas peserta didik tidak boleh diubah.'
    )
    ws['A6'].font = Font(
        name='Aptos',
        size=9,
        italic=True,
        color=emas
    )
    ws['A6'].alignment = Alignment(
        vertical='center',
        wrap_text=True
    )
    ws.row_dimensions[6].height = 30

    # -------------------------------------------------
    # HEADER TABEL
    # -------------------------------------------------

    headers = [
        'No.',
        'NISN',
        'Nama',
        'Catatan',
        'ID Siswa'
    ]

    for col, header in enumerate(headers, start=1):
        cell = ws.cell(row=7, column=col, value=header)
        cell.font = Font(
            name='Aptos',
            size=10,
            bold=True,
            color=putih
        )
        cell.fill = PatternFill('solid', fgColor=hijau)
        cell.alignment = Alignment(
            horizontal='center',
            vertical='center'
        )
        cell.border = thin_border

    ws.row_dimensions[7].height = 25

    # -------------------------------------------------
    # CATATAN LAMA
    # -------------------------------------------------

    siswa_ids = [s.id for s in daftar_siswa]

    catatan_by_siswa = {}

    if siswa_ids:
        catatan_lama = (
            CatatanWaliKelas.query
            .filter(
                CatatanWaliKelas.kelas_id == kelas.id,
                CatatanWaliKelas.tahun_pelajaran == kode_tp,
                CatatanWaliKelas.siswa_id.in_(siswa_ids)
            )
            .all()
        )

        catatan_by_siswa = {
            item.siswa_id: item.catatan or ''
            for item in catatan_lama
        }

    # -------------------------------------------------
    # ISI DATA SISWA
    # -------------------------------------------------

    for nomor, siswa in enumerate(daftar_siswa, start=1):

        row = nomor + 7

        values = [
            nomor,
            str(siswa.nisn or ''),
            siswa.nama or '',
            catatan_by_siswa.get(siswa.id, ''),
            str(siswa.id)
        ]

        for col, value in enumerate(values, start=1):

            cell = ws.cell(
                row=row,
                column=col,
                value=value
            )

            cell.font = Font(
                name='Aptos',
                size=10,
                color='34483D'
            )

            cell.alignment = Alignment(
                vertical='top',
                wrap_text=(col in (3, 4))
            )

            cell.border = thin_border

            # -------------------------------------
            # PROTEKSI SEL
            # -------------------------------------

            if col == 4:
                # HANYA KOLOM CATATAN YANG TERBUKA
                cell.protection = Protection(
                    locked=False,
                    hidden=False
                )

                cell.fill = PatternFill(
                    'solid',
                    fgColor='F3FAF5'
                )

                cell.alignment = Alignment(
                    vertical='top',
                    wrap_text=True
                )

                cell.number_format = '@'

            else:
                # KOLOM IDENTITAS TETAP TERKUNCI
                cell.protection = Protection(
                    locked=True,
                    hidden=False
                )

            if col == 2:
                cell.number_format = '@'

        ws.row_dimensions[row].height = 48

    # -------------------------------------------------
    # UKURAN KOLOM
    # -------------------------------------------------

    ws.column_dimensions['A'].width = 8
    ws.column_dimensions['B'].width = 19
    ws.column_dimensions['C'].width = 34
    ws.column_dimensions['D'].width = 75
    ws.column_dimensions['E'].hidden = True
    ws.column_dimensions['F'].hidden = True

    # -------------------------------------------------
    # VALIDASI PANJANG CATATAN
    # -------------------------------------------------

    if daftar_siswa:
        batas = len(daftar_siswa) + 7

        validasi = DataValidation(
            type='textLength',
            operator='lessThanOrEqual',
            formula1='2000',
            allow_blank=True
        )

        validasi.error = 'Catatan maksimal 2.000 karakter.'
        validasi.errorTitle = 'Catatan terlalu panjang'
        validasi.showErrorMessage = True

        ws.add_data_validation(validasi)
        validasi.add(f'D8:D{batas}')

    # -------------------------------------------------
    # PROTEKSI SHEET
    # -------------------------------------------------

    ws.protection = SheetProtection(
        sheet=True,
        objects=True,
        scenarios=True,

        # Izinkan memilih sel terkunci maupun tidak terkunci
        selectLockedCells=False,
        selectUnlockedCells=False,

        # Izinkan penggunaan filter dan pengurutan
        autoFilter=False,
        sort=False
    )

    ws.freeze_panes = 'A8'

    ws.auto_filter.ref = (
        f'A7:D{len(daftar_siswa) + 7}'
    )

    ws.sheet_view.showGridLines = False

    ws.print_title_rows = '1:7'
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.page_setup.orientation = 'landscape'
    ws.page_setup.paperSize = ws.PAPERSIZE_A4

    ws.print_area = f'A1:D{len(daftar_siswa) + 7}'

    # Urutan tab hanya satu sheet
    wb.active = 0

    output = BytesIO()
    wb.save(output)
    output.seek(0)

    return output

# =====================================================
# HALAMAN 1: REKAP CATATAN WALI KELAS
# =====================================================

@catatan_wali_bp.route('/kelas/<int:kelas_id>')
def index(kelas_id):

    konteks = ambil_konteks_kelas(kelas_id)

    if not konteks:
        return redirect(url_for('login'))

    guru = konteks['guru']
    kelas = konteks['kelas']
    tahun_pelajaran = konteks['tahun_pelajaran']
    kode_tp = konteks['kode_tp']

    # ================================================
    # AMBIL SELURUH SISWA KELAS SEMESTER AKTIF
    # ================================================

    daftar_siswa = ambil_daftar_siswa(
        kelas.id,
        kode_tp
    )

    siswa_ids = [
        siswa.id for siswa in daftar_siswa
    ]

    # ================================================
    # AMBIL CATATAN YANG SUDAH TERSIMPAN
    # ================================================

    catatan_by_siswa = {}

    if siswa_ids:

        daftar_catatan = (
            CatatanWaliKelas.query
            .filter(
                CatatanWaliKelas.kelas_id == kelas.id,
                CatatanWaliKelas.tahun_pelajaran == kode_tp,
                CatatanWaliKelas.siswa_id.in_(siswa_ids)
            )
            .all()
        )

        catatan_by_siswa = {
            item.siswa_id: item.catatan or ''
            for item in daftar_catatan
        }

    # ================================================
    # GABUNGKAN IDENTITAS DAN ISI CATATAN
    # ================================================

    daftar_rekap = []

    for nomor, siswa in enumerate(daftar_siswa, start=1):

        # Ambil teks catatan, bukan objek model
        isi_catatan = catatan_by_siswa.get(
            siswa.id,
            ''
        )

        sudah_diisi = bool(
            isi_catatan.strip()
        )

        daftar_rekap.append({
            'nomor': nomor,
            'siswa': siswa,
            'catatan': isi_catatan,
            'sudah_diisi': sudah_diisi
        })

    # ================================================
    # HITUNG RINGKASAN
    # ================================================

    total_siswa = len(daftar_rekap)

    total_terisi = sum(
        1 for item in daftar_rekap
        if item['sudah_diisi']
    )

    total_belum = total_siswa - total_terisi

    # ================================================
    # TAMPILKAN HALAMAN REKAP
    # ================================================

    return render_template(
        'sections/wali_kelas/rapor/catatan_wali.html',

        user=konteks['user'],
        guru=guru,
        kelas=kelas,
        tahun_pelajaran=tahun_pelajaran,

        daftar_rekap=daftar_rekap,

        total_siswa=total_siswa,
        total_terisi=total_terisi,
        total_belum=total_belum,

        active_page='rapor_wali',
        halaman_aktif='wali_kelas'
    )



# =====================================================
# DOWNLOAD: TEMPLATE EXCEL CATATAN WALI KELAS
# =====================================================

@catatan_wali_bp.route(
    '/kelas/<int:kelas_id>/template-excel'
)
def unduh_template(kelas_id):

    konteks = ambil_konteks_kelas(kelas_id)

    if not konteks:
        return redirect(url_for('login'))

    daftar_siswa = ambil_daftar_siswa(
        kelas_id,
        konteks['kode_tp']
    )

    output = buat_template_catatan(
        konteks,
        daftar_siswa
    )

    nama_file = (
        f"Template_Catatan_Wali_Kelas_"
        f"{konteks['kelas'].nama_kelas}_"
        f"{konteks['kode_tp'].replace('/', '-')}.xlsx"
    )

    return send_file(
        output,
        as_attachment=True,
        download_name=nama_file,
        mimetype=(
            'application/vnd.openxmlformats-officedocument.'
            'spreadsheetml.sheet'
        )
    )

# =====================================================
# IMPORT: CATATAN WALI KELAS DARI EXCEL
# =====================================================

@catatan_wali_bp.route(
    '/kelas/<int:kelas_id>/import-excel',
    methods=['POST']
)
def import_catatan(kelas_id):

    konteks = ambil_konteks_kelas(kelas_id)

    if not konteks:
        return redirect(url_for('login'))

    kelas = konteks['kelas']
    guru = konteks['guru']
    kode_tp = konteks['kode_tp']

    file = request.files.get('file_excel')

    if not file or not file.filename:
        flash('Pilih file Excel terlebih dahulu.', 'warning')
        return redirect(
            url_for('catatan_wali.index', kelas_id=kelas.id)
        )

    if not file.filename.lower().endswith('.xlsx'):
        flash('Format file harus Excel .xlsx.', 'warning')
        return redirect(
            url_for('catatan_wali.index', kelas_id=kelas.id)
        )

    # Batasi ukuran file maksimal 5 MB
    isi_file = file.read()

    if len(isi_file) > 5 * 1024 * 1024:
        flash('Ukuran file terlalu besar. Maksimal 5 MB.', 'warning')
        return redirect(
            url_for('catatan_wali.index', kelas_id=kelas.id)
        )

    if not isi_file:
        flash('File Excel yang diunggah kosong.', 'warning')
        return redirect(
            url_for('catatan_wali.index', kelas_id=kelas.id)
        )

    try:
        wb = load_workbook(
            BytesIO(isi_file),
            data_only=False,
            read_only=False
        )

        if 'Catatan Wali Kelas' not in wb.sheetnames:
            raise ValueError(
                'Sheet Catatan Wali Kelas tidak ditemukan.'
            )

        ws = wb['Catatan Wali Kelas']

        # -------------------------------------------------
        # VALIDASI IDENTITAS TEMPLATE
        # -------------------------------------------------

        if str(ws['F1'].value or '') != str(kelas.id):
            raise ValueError(
                'Template bukan milik kelas yang sedang dibuka.'
            )

        if str(ws['F2'].value or '') != str(guru.id):
            raise ValueError(
                'Identitas Wali Kelas pada template tidak sesuai.'
            )

        if str(ws['F3'].value or '') != str(kode_tp):
            raise ValueError(
                'Template berasal dari tahun pelajaran atau semester berbeda.'
            )

        if str(ws['B4'].value or '').strip() != (
            f'{kelas.jenjang} {kelas.nama_kelas}'
        ):
            raise ValueError(
                'Identitas kelas pada template telah berubah.'
            )

        if str(ws['D4'].value or '').strip() != str(guru.nama or ''):
            raise ValueError(
                'Nama Wali Kelas pada template telah berubah.'
            )

        if str(ws['B5'].value or '').strip() != kode_tp:
            raise ValueError(
                'Tahun pelajaran pada template tidak sesuai.'
            )

        semester = 'Ganjil' if konteks['tahun_pelajaran'].semester == 1 else 'Genap'

        if str(ws['D5'].value or '').strip() != semester:
            raise ValueError(
                'Semester pada template tidak sesuai.'
            )

        # -------------------------------------------------
        # VALIDASI HEADER
        # -------------------------------------------------

        header_yang_diharapkan = [
            'No.',
            'NISN',
            'Nama',
            'Catatan',
            'ID Siswa'
        ]

        header_file = [
            ws.cell(row=7, column=kolom).value
            for kolom in range(1, 6)
        ]

        if header_file != header_yang_diharapkan:
            raise ValueError(
                'Struktur kolom Excel tidak sesuai dengan template.'
            )

        # -------------------------------------------------
        # DATA SISWA YANG SAH
        # -------------------------------------------------

        daftar_siswa = ambil_daftar_siswa(
            kelas.id,
            kode_tp
        )

        siswa_by_id = {
            str(siswa.id): siswa
            for siswa in daftar_siswa
        }

        if not siswa_by_id:
            raise ValueError(
                'Tidak ada peserta didik pada kelas dan semester ini.'
            )

        data_import = {}
        kesalahan = []

        # -------------------------------------------------
        # BACA DAN VALIDASI BARIS
        # -------------------------------------------------

        for row in range(8, ws.max_row + 1):

            nomor = ws.cell(row=row, column=1).value
            nisn = ws.cell(row=row, column=2).value
            nama = ws.cell(row=row, column=3).value
            cell_catatan = ws.cell(row=row, column=4)
            id_siswa = ws.cell(row=row, column=5).value

            # Abaikan baris yang benar-benar kosong
            if all(
                value is None
                for value in (nomor, nisn, nama, cell_catatan.value, id_siswa)
            ):
                continue

            if id_siswa is None or str(id_siswa).strip() == '':
                kesalahan.append(
                    f'Baris {row}: identitas siswa tidak ditemukan.'
                )
                continue

            id_siswa = str(id_siswa).strip()

            if id_siswa not in siswa_by_id:
                kesalahan.append(
                    f'Baris {row}: siswa tidak terdaftar pada kelas ini.'
                )
                continue

            if id_siswa in data_import:
                kesalahan.append(
                    f'Baris {row}: ditemukan data siswa ganda.'
                )
                continue

            siswa = siswa_by_id[id_siswa]

            # Validasi NISN dan nama agar tidak tertukar
            nisn_file = str(nisn or '').strip()
            nisn_database = str(siswa.nisn or '').strip()

            nama_file = str(nama or '').strip()

            if nisn_file != nisn_database:
                kesalahan.append(
                    f'Baris {row}: NISN tidak sesuai dengan data siswa '
                    f'{siswa.nama}.'
                )
                continue

            if nama_file != str(siswa.nama or '').strip():
                kesalahan.append(
                    f'Baris {row}: nama siswa tidak sesuai.'
                )
                continue

            # Formula tidak boleh dimasukkan sebagai catatan
            if cell_catatan.data_type == 'f':
                kesalahan.append(
                    f'Baris {row}: kolom Catatan tidak boleh berisi formula.'
                )
                continue

            isi = cell_catatan.value

            if isi is None:
                isi = ''
            elif not isinstance(isi, str):
                isi = str(isi)

            isi = isi.strip()

            if len(isi) > 2000:
                kesalahan.append(
                    f'Baris {row}: catatan {siswa.nama} melebihi '
                    f'2.000 karakter.'
                )
                continue

            data_import[id_siswa] = isi

        # -------------------------------------------------
        # PASTIKAN SEMUA SISWA TEMPLATE TETAP ADA
        # -------------------------------------------------

        id_diharapkan = set(siswa_by_id.keys())
        id_ditemukan = set(data_import.keys())

        siswa_hilang = id_diharapkan - id_ditemukan

        if siswa_hilang:
            nama_hilang = [
                siswa_by_id[sid].nama
                for sid in siswa_hilang
            ]

            kesalahan.append(
                'Ada peserta didik yang hilang dari template: '
                + ', '.join(nama_hilang[:5])
            )

        if kesalahan:
            ringkasan = ' '.join(kesalahan[:5])

            if len(kesalahan) > 5:
                ringkasan += (
                    f' Dan {len(kesalahan) - 5} kesalahan lainnya.'
                )

            raise ValueError(ringkasan)

        # -------------------------------------------------
        # SIMPAN CATATAN
        # -------------------------------------------------

        jumlah_baru = 0
        jumlah_diperbarui = 0
        jumlah_kosong = 0

        for id_siswa, isi in data_import.items():

            # Sel kosong tidak menghapus catatan lama
            if not isi:
                jumlah_kosong += 1
                continue

            siswa_id = int(id_siswa)

            catatan = CatatanWaliKelas.query.filter_by(
                siswa_id=siswa_id,
                kelas_id=kelas.id,
                tahun_pelajaran=kode_tp
            ).first()

            if catatan:
                if catatan.catatan != isi:
                    catatan.catatan = isi
                    catatan.guru_id = guru.id
                    jumlah_diperbarui += 1
            else:
                catatan = CatatanWaliKelas(
                    siswa_id=siswa_id,
                    kelas_id=kelas.id,
                    guru_id=guru.id,
                    tahun_pelajaran=kode_tp,
                    catatan=isi
                )

                db.session.add(catatan)
                jumlah_baru += 1

        db.session.commit()

        flash(
            (
                'Import berhasil. '
                f'{jumlah_baru} catatan baru, '
                f'{jumlah_diperbarui} catatan diperbarui, '
                f'{jumlah_kosong} baris kosong dilewati.'
            ),
            'success'
        )

    except ValueError as error:
        db.session.rollback()

        flash(
            f'Import dibatalkan: {error}',
            'danger'
        )

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            'Gagal mengimpor Catatan Wali Kelas'
        )

        flash(
            'Terjadi kesalahan saat membaca file Excel. '
            'Pastikan file berasal dari template resmi dan tidak rusak.',
            'danger'
        )

    return redirect(
        url_for('catatan_wali.index', kelas_id=kelas.id)
    )

# =====================================================
# HALAMAN 2: ISI / EDIT CATATAN SISWA
# =====================================================

@catatan_wali_bp.route(
    '/kelas/<int:kelas_id>/siswa/<int:siswa_id>',
    methods=['GET', 'POST']
)
def isi_catatan(kelas_id, siswa_id):

    konteks = ambil_konteks_kelas(kelas_id)

    if not konteks:
        return redirect(url_for('login'))

    user = konteks['user']
    guru = konteks['guru']
    kelas = konteks['kelas']
    tahun_pelajaran = konteks['tahun_pelajaran']
    kode_tp = konteks['kode_tp']

    # Pastikan siswa anggota kelas pada semester aktif
    siswa = (
        db.session.query(Siswa)
        .join(
            RiwayatKelas,
            RiwayatKelas.siswa_id == Siswa.id
        )
        .filter(
            Siswa.id == siswa_id,
            RiwayatKelas.kelas_id == kelas.id,
            RiwayatKelas.tahun_pelajaran == kode_tp
        )
        .first()
    )

    if not siswa:
        abort(404)

    # Ambil catatan sebelumnya jika sudah ada
    catatan = CatatanWaliKelas.query.filter_by(
        siswa_id=siswa.id,
        kelas_id=kelas.id,
        tahun_pelajaran=kode_tp
    ).first()

    # -----------------------------------------
    # SIMPAN CATATAN
    # -----------------------------------------

    if request.method == 'POST':

        isi = request.form.get(
            'catatan',
            ''
        ).strip()

        if not isi:
            flash(
                'Catatan wali kelas tidak boleh kosong.',
                'warning'
            )

            return redirect(
                url_for(
                    'catatan_wali.isi_catatan',
                    kelas_id=kelas.id,
                    siswa_id=siswa.id
                )
            )

        try:

            # Buat baru jika belum ada
            if not catatan:

                catatan = CatatanWaliKelas(
                    siswa_id=siswa.id,
                    kelas_id=kelas.id,
                    guru_id=guru.id,
                    tahun_pelajaran=kode_tp,
                    catatan=isi
                )

                db.session.add(catatan)

            else:

                # Perbarui catatan lama
                catatan.catatan = isi
                catatan.guru_id = guru.id

            db.session.commit()

            flash(
                f'Catatan wali kelas untuk {siswa.nama} berhasil disimpan.',
                'success'
            )

            return redirect(
                url_for(
                    'catatan_wali.index',
                    kelas_id=kelas.id
                )
            )

        except Exception:
            db.session.rollback()

            flash(
                'Terjadi kesalahan saat menyimpan catatan.',
                'danger'
            )

    return render_template(
        'sections/wali_kelas/rapor/isi_catatan.html',
        user=user,
        guru=guru,
        kelas=kelas,
        siswa=siswa,
        tahun_pelajaran=tahun_pelajaran,
        catatan=catatan,
        active_page='rapor_wali',
        halaman_aktif='wali_kelas'
    )

