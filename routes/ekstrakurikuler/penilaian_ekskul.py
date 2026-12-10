from io import BytesIO
from datetime import datetime

from flask import (
    Blueprint, render_template, session,
    redirect, url_for, request, flash, current_app,
    send_file
)

from openpyxl import Workbook, load_workbook
from openpyxl.styles import (
    Font,
    PatternFill,
    Alignment,
    Border,
    Side,
    Protection
)
from openpyxl.worksheet.datavalidation import DataValidation

from models import (
    db, User, Guru, TahunPelajaran,
    Ekstrakurikuler, PenilaianKegiatan,
    IndikatorPenilaianKegiatan,
    DetailPenilaianKegiatan
)

penilaian_ekskul_bp = Blueprint(
    'penilaian_ekskul',
    __name__,
    url_prefix='/pembina'
)

# =========================================================
# HELPER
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


def _validasi_akses_penilaian():
    """Validasi akun Pembina dan periode akademik."""

    if not (
        session.get('logged_in')
        and session.get('sistem_mode') == 'sekolah'
        and session.get('user_id')
    ):
        return None, None, None, redirect(
            url_for('login.halaman_login')
        )

    user = db.session.get(User, session.get('user_id'))

    if not user or not user.aktif or not user.guru_id:
        return None, None, None, redirect(
            url_for('dashboard.index')
        )

    guru = db.session.get(Guru, user.guru_id)

    if not guru or guru.status != 'Aktif':
        return None, None, None, redirect(
            url_for('dashboard.index')
        )

    if 'Pembina Ekstrakurikuler' not in _daftar_tugas_user():
        return None, None, None, redirect(
            url_for('dashboard.index')
        )

    tahun_aktif = TahunPelajaran.query.filter_by(
        aktif=True
    ).first()

    session['halaman_aktif'] = 'pembina_ekskul'

    return user, guru, tahun_aktif, None


def _nilai_excel(nilai):
    """Mengubah nilai sel Excel menjadi teks yang bersih."""
    if nilai is None:
        return ''
    return str(nilai).strip()


def _buat_detail_excel(penilaian, indikator):
    """Mengambil predikat indikator yang tersimpan."""
    if not penilaian:
        return {}

    return {
        detail.indikator_id: (detail.predikat or '').strip()
        for detail in penilaian.detail_nilai
        if detail.indikator_id is not None
    }

def _buat_file_template_penilaian(
    ekskul,
    tahun_aktif,
    anggota,
    indikator
):
    """
    Membuat template Excel penilaian ekstrakurikuler.

    Seluruh bagian dikunci kecuali kolom predikat.
    Identitas teknis disimpan pada kolom tersembunyi.
    """

    wb = Workbook()

    ws = wb.active
    ws.title = 'Penilaian Ekskul'
    ws.sheet_view.showGridLines = False

    # =====================================================
    # KONFIGURASI
    # =====================================================

    header_row = 5
    deskripsi_row = 6
    data_start_row = 7

    kolom_akhir_predikat = 3 + len(indikator)
    kolom_deskripsi_rapor = kolom_akhir_predikat + 1
    jumlah_kolom = kolom_deskripsi_rapor

    kolom_akhir = jumlah_kolom

    nama_semester = (
        'Ganjil'
        if tahun_aktif.semester == 1
        else 'Genap'
    )

    headers = [
        'ID SISWA',
        'NAMA PESERTA DIDIK',
        *[
            item.nama_indikator
            for item in indikator
        ],
        'PREDIKAT AKHIR',
        'DESKRIPSI RAPOR'
    ]

    deskripsi_indikator = {
        item['nama'].strip().casefold(): item['deskripsi']
        for item in STANDAR_INDIKATOR_EKSKUL
    }

    deskripsi_kolom = [
        'Identitas tetap peserta didik.',
        'Nama peserta didik sesuai data sekolah.',
        *[
            deskripsi_indikator.get(
                item.nama_indikator.strip().casefold(),
                ''
            )
            for item in indikator
        ],
        'Predikat akhir hasil penilaian ekstrakurikuler.',
        'Deskripsi perkembangan peserta didik yang dihasilkan otomatis.'
    ]

    # =====================================================
    # IDENTITAS TEKNIS TERSEMBUNYI
    # =====================================================

    ws['J1'] = 'EKSKUL_ID'
    ws['K1'] = ekskul.id

    ws['J2'] = 'TAHUN_PELAJARAN'
    ws['K2'] = tahun_aktif.kode

    ws['J3'] = 'SEMESTER'
    ws['K3'] = tahun_aktif.semester

    ws.column_dimensions['J'].hidden = True
    ws.column_dimensions['K'].hidden = True

    # =====================================================
    # JUDUL DAN IDENTITAS PERIODE
    # =====================================================

    ws.merge_cells('A1:I1')

    ws['A1'] = f'FORM PENILAIAN EKSTRAKURIKULER — {ekskul.nama}'
    ws['A1'].font = Font(
        name='Arial',
        size=16,
        bold=True,
        color='FFFFFF'
    )

    ws['A1'].fill = PatternFill(
        'solid',
        fgColor='087653'
    )

    ws['A1'].alignment = Alignment(
        horizontal='center',
        vertical='center'
    )

    ws.row_dimensions[1].height = 34

    ws.merge_cells('A2:I2')

    ws['A2'] = ekskul.nama

    ws['A2'].font = Font(
        name='Arial',
        size=14,
        bold=True,
        color='087653'
    )

    ws['A2'].alignment = Alignment(
        horizontal='center',
        vertical='center'
    )

    ws.row_dimensions[2].height = 28

    ws.merge_cells('A3:I3')

    ws['A3'] = (
        f'Tahun Pelajaran: {tahun_aktif.nama}'
        f'     |     Semester: {nama_semester}'
    )

    ws['A3'].font = Font(
        name='Arial',
        size=11,
        bold=True,
        color='52616B'
    )

    ws['A3'].alignment = Alignment(
        horizontal='center',
        vertical='center'
    )

    ws.row_dimensions[3].height = 25

    ws.merge_cells('A4:I4')

    ws['A4'] = (
        'Isi predikat pada kolom yang disediakan. '
        'Jangan mengubah identitas peserta didik, '
        'nama kolom, maupun deskripsi indikator.'
    )

    ws['A4'].font = Font(
        name='Arial',
        size=10,
        italic=True,
        color='748278'
    )

    ws['A4'].alignment = Alignment(
        horizontal='center',
        vertical='center',
        wrap_text=True
    )

    ws.row_dimensions[4].height = 30

    # =====================================================
    # HEADER TABEL
    # =====================================================

    for col, header in enumerate(headers, start=1):

        cell = ws.cell(
            row=header_row,
            column=col,
            value=header
        )

        cell.font = Font(
            name='Arial',
            size=10,
            bold=True,
            color='FFFFFF'
        )

        cell.fill = PatternFill(
            'solid',
            fgColor='087653'
        )

        cell.alignment = Alignment(
            horizontal='center',
            vertical='center',
            wrap_text=True
        )

    ws.row_dimensions[header_row].height = 38

    # =====================================================
    # DESKRIPSI INDIKATOR
    # =====================================================

    for col, deskripsi in enumerate(
        deskripsi_kolom,
        start=1
    ):

        cell = ws.cell(
            row=deskripsi_row,
            column=col,
            value=deskripsi
        )

        cell.font = Font(
            name='Arial',
            size=9,
            italic=True,
            color='64766B'
        )

        cell.fill = PatternFill(
            'solid',
            fgColor='EAF3EC'
        )

        cell.alignment = Alignment(
            horizontal='center',
            vertical='center',
            wrap_text=True
        )

    ws.row_dimensions[deskripsi_row].height = 48

    # =====================================================
    # AMBIL PENILAIAN YANG SUDAH TERSIMPAN
    # =====================================================

    daftar_penilaian = (
        PenilaianKegiatan.query
        .filter_by(
            ekskul_id=ekskul.id,
            peminatan_id=None,
            tahun_pelajaran=tahun_aktif.kode
        )
        .all()
    )

    penilaian_per_siswa = {
        item.siswa_id: item
        for item in daftar_penilaian
    }

    # =====================================================
    # DATA PESERTA DIDIK
    # =====================================================

    for nomor, siswa in enumerate(
        anggota,
        start=1
    ):

        row = data_start_row + nomor - 1

        penilaian = penilaian_per_siswa.get(
            siswa.id
        )

        detail_per_indikator = _buat_detail_excel(
            penilaian,
            indikator
        )

        # ID dan nama siswa
        ws.cell(
            row=row,
            column=1,
            value=siswa.id
        )

        ws.cell(
            row=row,
            column=2,
            value=siswa.nama or ''
        )

        # Predikat setiap indikator
        for index, item in enumerate(
            indikator,
            start=3
        ):

            ws.cell(
                row=row,
                column=index,
                value=detail_per_indikator.get(
                    item.id,
                    ''
                )
            )

        # Predikat akhir
        ws.cell(
            row=row,
            column=kolom_akhir_predikat,
            value=(
                penilaian.predikat
                if penilaian
                else ''
            )
        )

        # Deskripsi rapor otomatis menggunakan formula Excel.
        # Formula muncul setelah seluruh indikator dan predikat akhir terisi.
        ws.cell(
            row=row,
            column=kolom_deskripsi_rapor,
            value=_formula_deskripsi_excel(row)
        )

        for col in range(1, jumlah_kolom + 1):

            cell = ws.cell(
                row=row,
                column=col
            )

            cell.font = Font(
                name='Arial',
                size=10,
                color='263D30'
            )

            cell.alignment = Alignment(
                horizontal=(
                    'left' if col == 2 else 'center'
                ),
                vertical='center',
                wrap_text=True
            )

            if nomor % 2 == 0:
                cell.fill = PatternFill(
                    'solid',
                    fgColor='F3F8F4'
                )

        ws.row_dimensions[row].height = 28

    # =====================================================
    # DROPDOWN PREDIKAT
    # =====================================================

    daftar_predikat = ','.join(
        PREDIKAT_INDIKATOR_EKSKUL
    )

    validasi = DataValidation(
        type='list',
        formula1=f'"{daftar_predikat}"',
        allow_blank=True
    )

    validasi.error = (
        'Pilih salah satu predikat yang tersedia.'
    )

    validasi.errorTitle = 'Predikat tidak valid'

    validasi.promptTitle = 'Pilihan Predikat'

    validasi.prompt = (
        'Pilih predikat sesuai hasil pengamatan.'
    )

    validasi.showErrorMessage = True
    validasi.showInputMessage = True

    ws.add_data_validation(validasi)

    if anggota:

        baris_terakhir = (
            data_start_row + len(anggota) - 1
        )

        # Hanya kolom C sampai H yang dapat diisi.
        validasi.add(
            f'C{data_start_row}:'
            f'{ws.cell(row=baris_terakhir, column=kolom_akhir_predikat).coordinate}'
        )

    # =====================================================
    # BORDER TABEL
    # =====================================================

    thin = Side(
        style='thin',
        color='D9E2DC'
    )

    border_tabel = Border(
        left=thin,
        right=thin,
        top=thin,
        bottom=thin
    )

    baris_akhir = (
        data_start_row + len(anggota) - 1
        if anggota
        else deskripsi_row
    )

    for row in ws.iter_rows(
        min_row=header_row,
        max_row=baris_akhir,
        min_col=1,
        max_col=jumlah_kolom
    ):

        for cell in row:
            cell.border = border_tabel

    # =====================================================
    # KUNCI SEL: HANYA KOLOM NILAI YANG TERBUKA
    # =====================================================

    # Pastikan seluruh sel terkunci terlebih dahulu.
    for row in ws.iter_rows(
        min_row=1,
        max_row=baris_akhir,
        min_col=1,
        max_col=jumlah_kolom
    ):
        for cell in row:
            cell.protection = Protection(locked=True)

    # Buka hanya kolom C:H pada baris peserta didik.
    for row in range(data_start_row, baris_akhir + 1):

        for col in range(3, kolom_deskripsi_rapor + 1):

            cell = ws.cell(row=row, column=col)

            cell.protection = Protection(locked=False)

            cell.fill = PatternFill(
                'solid',
                fgColor='FFFDF2'
            )

    # Aktifkan proteksi worksheet.
    ws.protection.sheet = True

    # Izinkan pemilihan sel yang terkunci maupun tidak terkunci.
    ws.protection.selectLockedCells = False
    ws.protection.selectUnlockedCells = False

    # Larang perubahan format dan struktur worksheet.
    ws.protection.formatCells = True
    ws.protection.formatColumns = True
    ws.protection.formatRows = True

    ws.protection.insertColumns = True
    ws.protection.insertRows = True
    ws.protection.deleteColumns = True
    ws.protection.deleteRows = True

    ws.protection.sort = True
    ws.protection.autoFilter = True

    # =====================================================
    # UKURAN KOLOM
    # =====================================================

    ws.column_dimensions['A'].width = 14
    ws.column_dimensions['B'].width = 32
    ws.column_dimensions['I'].width = 55

    for col in range(3, kolom_akhir + 1):

        ws.column_dimensions[
            ws.cell(
                row=header_row,
                column=col
            ).column_letter
        ].width = 26

    # Baris identitas dan deskripsi tidak digulir.
    ws.freeze_panes = 'C7'

    # =====================================================
    # SHEET PETUNJUK
    # =====================================================

    petunjuk = wb.create_sheet('Petunjuk')

    petunjuk.sheet_view.showGridLines = False

    daftar_petunjuk = [
        ['PETUNJUK PENGISIAN PENILAIAN EKSTRAKURIKULER'],
        ['1. Isi predikat pada lima kolom indikator dan satu kolom predikat akhir.'],
        ['2. Gunakan dropdown untuk memilih predikat yang tersedia.'],
        ['3. Kolom ID siswa dan nama peserta didik tidak boleh diubah.'],
        ['4. Jangan menghapus, menambah, atau memindahkan baris anggota.'],
        ['5. Nama indikator dan deskripsinya tidak boleh diubah.'],
        ['6. Deskripsi Rapor muncul otomatis setelah seluruh nilai terisi. Pembina dapat mengubah deskripsi jika diperlukan.'],
        ['7. Sel kosong saat diunggah akan mengosongkan nilai lama siswa tersebut.'],
        ['8. Seluruh lima indikator dan predikat akhir harus terisi agar penilaian ditetapkan.'],
        ['9. Penilaian yang sudah ditetapkan dapat diperbarui melalui proses impor Excel.'],
        ['10. Simpan file dalam format Excel Workbook (.xlsx).']
    ]

    for baris in daftar_petunjuk:
        petunjuk.append(baris)

    petunjuk.merge_cells('A1:F1')

    petunjuk['A1'].font = Font(
        name='Arial',
        size=14,
        bold=True,
        color='FFFFFF'
    )

    petunjuk['A1'].fill = PatternFill(
        'solid',
        fgColor='087653'
    )

    petunjuk['A1'].alignment = Alignment(
        vertical='center'
    )

    petunjuk.row_dimensions[1].height = 32

    for row in range(2, len(daftar_petunjuk) + 1):

        cell = petunjuk.cell(
            row=row,
            column=1
        )

        cell.font = Font(
            name='Arial',
            size=10,
            color='52616B'
        )

        cell.alignment = Alignment(
            vertical='center',
            wrap_text=True
        )

        petunjuk.row_dimensions[row].height = 27

    petunjuk.column_dimensions['A'].width = 105

    # Semua isi petunjuk terkunci.
    petunjuk.protection.sheet = True
    petunjuk.protection.selectLockedCells = False
    petunjuk.protection.selectUnlockedCells = False

    # =====================================================
    # SIMPAN WORKBOOK
    # =====================================================

    output = BytesIO()

    wb.save(output)

    output.seek(0)

    return output

# =========================================================
# DAFTAR EKSTRAKURIKULER UNTUK PENILAIAN
# =========================================================

@penilaian_ekskul_bp.route(
    '/penilaian-ekskul',
    methods=['GET']
)
def daftar_penilaian_ekskul():

    user, guru, tahun_aktif, error = (
        _validasi_akses_penilaian()
    )

    if error:
        return error

    # -----------------------------------------------------
    # PERIODE BELUM TERSEDIA
    # -----------------------------------------------------

    if not tahun_aktif:
        return render_template(
            'sections/pembina/daftar_penilaian_ekskul.html',
            active_page='daftar_penilaian_ekskul',
            halaman_aktif='pembina_ekskul',
            user=user,
            guru=guru,
            nama_guru=guru.nama,
            tahun_ajaran=None,
            semester=None,
            daftar_ekskul=[],
            total_ekskul=0,
            periode_tidak_tersedia=True
        )

    # -----------------------------------------------------
    # AMBIL KEGIATAN BINAAN PEMBINA
    # -----------------------------------------------------

    daftar_ekskul_db = (
        Ekstrakurikuler.query
        .filter_by(
            pembina_id=guru.id,
            tahun_pelajaran=tahun_aktif.kode
        )
        .order_by(Ekstrakurikuler.nama.asc())
        .all()
    )

    daftar_ekskul = []

    # -----------------------------------------------------
    # HITUNG PROGRES PENILAIAN SETIAP EKSKUL
    # -----------------------------------------------------

    for ekskul in daftar_ekskul_db:

        anggota = list(ekskul.anggota)

        anggota_ids = {
            siswa.id for siswa in anggota
        }

        total_anggota = len(anggota_ids)

        # Ambil penilaian pada ekskul dan tahun aktif.
        daftar_penilaian = (
            PenilaianKegiatan.query
            .filter_by(
                ekskul_id=ekskul.id,
                peminatan_id=None,
                tahun_pelajaran=tahun_aktif.kode
            )
            .all()
        )

        # Hanya peserta yang termasuk anggota ekskul ini
        # dan memiliki status penilaian disahkan.
        siswa_sudah_dinilai = {
            item.siswa_id
            for item in daftar_penilaian
            if (
                item.siswa_id in anggota_ids
                and (item.status or '').strip().lower()
                == 'disahkan'
            )
        }

        jumlah_ditetapkan = len(siswa_sudah_dinilai)

        jumlah_belum_dinilai = max(
            total_anggota - jumlah_ditetapkan,
            0
        )

        persentase = (
            round(
                jumlah_ditetapkan
                / total_anggota
                * 100
            )
            if total_anggota > 0
            else 0
        )

        # Status keseluruhan kegiatan.
        if total_anggota > 0 and jumlah_ditetapkan == total_anggota:
            status_penilaian = 'selesai'

        elif jumlah_ditetapkan > 0:
            status_penilaian = 'belum_lengkap'

        else:
            status_penilaian = 'belum_dinilai'

        daftar_ekskul.append({
            'id': ekskul.id,
            'nama': ekskul.nama,
            'keterangan': ekskul.keterangan,

            'total_anggota': total_anggota,

            'sudah_dinilai': jumlah_ditetapkan,
            'belum_dinilai': jumlah_belum_dinilai,

            'persentase': persentase,

            'status_penilaian': status_penilaian
        })

    # -----------------------------------------------------
    # RENDER HALAMAN
    # -----------------------------------------------------

    return render_template(
        'sections/pembina/daftar_penilaian_ekskul.html',

        active_page='daftar_penilaian_ekskul',
        halaman_aktif='pembina_ekskul',

        user=user,
        guru=guru,
        nama_guru=guru.nama,

        tahun_ajaran=tahun_aktif.nama,
        kode_tahun_pelajaran=tahun_aktif.kode,

        semester=tahun_aktif.semester,

        daftar_ekskul=daftar_ekskul,
        total_ekskul=len(daftar_ekskul),

        periode_tidak_tersedia=False
    )


# =========================================================
# HELPER PENILAIAN EKSTRAKURIKULER
# =========================================================

PREDIKAT_INDIKATOR_EKSKUL = [
    'Berkembang Sangat Baik',
    'Berkembang Sesuai Harapan',
    'Mulai Berkembang',
    'Perlu Bimbingan'
]

PREDIKAT_AKHIR_EKSKUL = PREDIKAT_INDIKATOR_EKSKUL.copy()


STANDAR_INDIKATOR_EKSKUL = [
    {
        'nama': 'Kehadiran',
        'bobot': 0,
        'urutan': 1,
        'deskripsi': 'Konsistensi mengikuti kegiatan'
    },
    {
        'nama': 'Keaktifan',
        'bobot': 0,
        'urutan': 2,
        'deskripsi': 'Partisipasi dan antusiasme dalam kegiatan'
    },
    {
        'nama': 'Kedisiplinan',
        'bobot': 0,
        'urutan': 3,
        'deskripsi': 'Ketertiban dan kepatuhan terhadap aturan'
    },
    {
        'nama': 'Tanggung Jawab',
        'bobot': 0,
        'urutan': 4,
        'deskripsi': 'Kesungguhan dalam melaksanakan tugas'
    },
    {
        'nama': 'Keterampilan',
        'bobot': 0,
        'urutan': 5,
        'deskripsi': 'Kemampuan dan perkembangan keterampilan sesuai kegiatan'
    }
]


def pastikan_indikator_ekskul(ekskul_id):
    """
    Memastikan lima indikator standar tersedia.

    Indikator lama di luar standar dinonaktifkan,
    bukan dihapus.
    """

    indikator_lama = (
        IndikatorPenilaianKegiatan.query
        .filter_by(
            ekskul_id=ekskul_id,
            peminatan_id=None
        )
        .all()
    )

    indikator_tersedia = {
        (item.nama_indikator or '').strip().casefold(): item
        for item in indikator_lama
    }

    nama_standar = {
        item['nama'].strip().casefold()
        for item in STANDAR_INDIKATOR_EKSKUL
    }

    for item in indikator_lama:
        item.aktif = False

    daftar_indikator = []

    for standar in STANDAR_INDIKATOR_EKSKUL:

        nama = standar['nama']
        kunci = nama.strip().casefold()

        indikator = indikator_tersedia.get(kunci)

        if indikator is None:
            indikator = IndikatorPenilaianKegiatan(
                ekskul_id=ekskul_id,
                peminatan_id=None,
                nama_indikator=nama,
                bobot=0,
                urutan=standar['urutan'],
                aktif=True
            )

            db.session.add(indikator)

        else:
            indikator.aktif = True
            indikator.urutan = standar['urutan']
            indikator.bobot = 0

        daftar_indikator.append(indikator)

    for item in indikator_lama:
        nama_lama = (
            (item.nama_indikator or '').strip().casefold()
        )

        if nama_lama not in nama_standar:
            item.aktif = False

    db.session.flush()

    return daftar_indikator


def _indikator_ekskul(ekskul_id):
    return (
        IndikatorPenilaianKegiatan.query
        .filter_by(
            ekskul_id=ekskul_id,
            peminatan_id=None,
            aktif=True
        )
        .order_by(
            IndikatorPenilaianKegiatan.urutan.asc(),
            IndikatorPenilaianKegiatan.id.asc()
        )
        .all()
    )

def _anggota_ekskul_urut(ekskul):
    return sorted(
        ekskul.anggota,
        key=lambda siswa: (
            (siswa.nama or '').strip().lower()
        )
    )


def _predikat_valid_ekskul(predikat):
    if not predikat:
        return False

    return (
        predikat.strip()
        in PREDIKAT_INDIKATOR_EKSKUL
    )

def _deskripsi_otomatis_ekskul(detail_nilai):
    """
    Membuat deskripsi rapor berdasarkan predikat indikator.

    Kehadiran tidak dimasukkan ke dalam narasi.
    """

    konfigurasi = {
        'keaktifan': {
            'positif': 'aktif dan antusias dalam mengikuti kegiatan',
            'pengembangan': 'keaktifan dan partisipasi'
        },
        'kedisiplinan': {
            'positif': 'disiplin dan tertib dalam mengikuti kegiatan',
            'pengembangan': 'kedisiplinan'
        },
        'tanggung jawab': {
            'positif': 'bertanggung jawab dalam melaksanakan tugas',
            'pengembangan': 'tanggung jawab'
        },
        'keterampilan': {
            'positif': 'terampil dalam melaksanakan kegiatan',
            'pengembangan': 'keterampilan'
        }
    }

    capaian = []
    pengembangan = []
    perlu_bimbingan = []

    for detail in detail_nilai:

        nama = (
            (detail.nama_indikator or '').strip().casefold()
        )

        if nama == 'kehadiran':
            continue

        data = konfigurasi.get(nama)

        if not data:
            continue

        predikat = (detail.predikat or '').strip()

        if predikat in (
            'Berkembang Sangat Baik',
            'Berkembang Sesuai Harapan'
        ):
            capaian.append(data['positif'])

        elif predikat == 'Mulai Berkembang':
            pengembangan.append(data['pengembangan'])

        elif predikat == 'Perlu Bimbingan':
            perlu_bimbingan.append(data['pengembangan'])

    def gabungkan(daftar):
        daftar = list(dict.fromkeys(daftar))

        if not daftar:
            return ''

        if len(daftar) == 1:
            return daftar[0]

        if len(daftar) == 2:
            return f'{daftar[0]} dan {daftar[1]}'

        return ', '.join(daftar[:-1]) + ', dan ' + daftar[-1]

    kalimat = []

    if capaian:
        kalimat.append(
            'Peserta didik menunjukkan sikap '
            + gabungkan(capaian)
            + '.'
        )

    aspek_perlu_dikembangkan = list(dict.fromkeys(
        pengembangan + perlu_bimbingan
    ))

    if aspek_perlu_dikembangkan:

        daftar_aspek = gabungkan(
            aspek_perlu_dikembangkan
        )

        if perlu_bimbingan:
            kalimat.append(
                'Kemampuan '
                + daftar_aspek
                + ' perlu ditingkatkan melalui latihan dan pendampingan.'
            )
        else:
            kalimat.append(
                'Kemampuan '
                + daftar_aspek
                + ' masih perlu dikembangkan secara konsisten.'
            )

    if not kalimat:
        return (
            'Peserta didik menunjukkan perkembangan dalam mengikuti '
            'kegiatan ekstrakurikuler.'
        )

    return ' '.join(kalimat)


def _formula_deskripsi_excel(baris):
    """
    Formula deskripsi otomatis yang kompatibel dengan Excel versi lama.

    Kolom C = Kehadiran (tidak masuk narasi).
    Kolom D = Keaktifan.
    Kolom E = Kedisiplinan.
    Kolom F = Tanggung Jawab.
    Kolom G = Keterampilan.
    Kolom H = Predikat akhir.
    Kolom I = Deskripsi otomatis.

    Tidak menggunakan LET atau TEXTJOIN.
    """

    # Kondisi capaian positif
    kondisi_positif = [
        f'OR(D{baris}="Berkembang Sangat Baik",D{baris}="Berkembang Sesuai Harapan")',
        f'OR(E{baris}="Berkembang Sangat Baik",E{baris}="Berkembang Sesuai Harapan")',
        f'OR(F{baris}="Berkembang Sangat Baik",F{baris}="Berkembang Sesuai Harapan")',
        f'OR(G{baris}="Berkembang Sangat Baik",G{baris}="Berkembang Sesuai Harapan")'
    ]

    # Kalimat capaian positif
    frasa_positif = [
        "aktif dan antusias dalam mengikuti kegiatan",
        "disiplin dan tertib dalam mengikuti kegiatan",
        "bertanggung jawab dalam melaksanakan tugas",
        "terampil dalam melaksanakan kegiatan"
    ]

    bagian_positif = []

    for i in range(4):
        kondisi = kondisi_positif[i]

        if i == 0:
            bagian = (
                f'IF({kondisi},"{frasa_positif[i]}","")'
            )
        else:
            kondisi_sebelumnya = (
                f'OR({",".join(kondisi_positif[:i])})'
            )

            bagian = (
                f'IF({kondisi},'
                f'IF({kondisi_sebelumnya},", ","")'
                f'&"{frasa_positif[i]}",'
                f'"")'
            )

        bagian_positif.append(bagian)

    formula_positif = "&".join(bagian_positif)

    # Kondisi aspek yang masih perlu dikembangkan
    kondisi_pengembangan = [
        f'OR(D{baris}="Mulai Berkembang",D{baris}="Perlu Bimbingan")',
        f'OR(E{baris}="Mulai Berkembang",E{baris}="Perlu Bimbingan")',
        f'OR(F{baris}="Mulai Berkembang",F{baris}="Perlu Bimbingan")',
        f'OR(G{baris}="Mulai Berkembang",G{baris}="Perlu Bimbingan")'
    ]

    frasa_pengembangan = [
        "keaktifan dan partisipasi",
        "kedisiplinan",
        "tanggung jawab",
        "keterampilan"
    ]

    bagian_pengembangan = []

    for i in range(4):
        kondisi = kondisi_pengembangan[i]

        if i == 0:
            bagian = (
                f'IF({kondisi},"{frasa_pengembangan[i]}","")'
            )
        else:
            kondisi_sebelumnya = (
                f'OR({",".join(kondisi_pengembangan[:i])})'
            )

            bagian = (
                f'IF({kondisi},'
                f'IF({kondisi_sebelumnya},", ","")'
                f'&"{frasa_pengembangan[i]}",'
                f'"")'
            )

        bagian_pengembangan.append(bagian)

    formula_pengembangan = "&".join(bagian_pengembangan)

    # Awalan kalimat capaian
    kalimat_positif = (
        f'IF({formula_positif}<>"",'
        f'"Peserta didik menunjukkan sikap "&{formula_positif}&". ",'
        f'"" )'
    )

    # Kalimat pengembangan
    kalimat_pengembangan = (
        f'IF({formula_pengembangan}<>"",'
        f'IF(COUNTIF(D{baris}:G{baris},"Perlu Bimbingan")>0,'
        f'"Kemampuan "&{formula_pengembangan}'
        f'&" perlu ditingkatkan melalui latihan dan pendampingan.",'
        f'"Kemampuan "&{formula_pengembangan}'
        f'&" masih perlu dikembangkan secara konsisten."),'
        f'"" )'
    )

    return (
        f'=IF(OR(COUNTA(C{baris}:G{baris})<5,H{baris}=""),"",'
        f'{kalimat_positif}&{kalimat_pengembangan})'
    )


def _validasi_pembina_ekskul(ekskul_id):
    """
    Memvalidasi akun Pembina dan kepemilikan kegiatan
    pada tahun pelajaran aktif.
    """

    user, guru, tahun_aktif, error = (
        _validasi_akses_penilaian()
    )

    if error:
        return None, None, None, None, error

    if not tahun_aktif:
        flash(
            'Tahun pelajaran aktif belum tersedia.',
            'warning'
        )

        return (
            None, None, None, None,
            redirect(
                url_for(
                    'penilaian_ekskul.daftar_penilaian_ekskul'
                )
            )
        )

    ekskul = Ekstrakurikuler.query.filter_by(
        id=ekskul_id,
        pembina_id=guru.id,
        tahun_pelajaran=tahun_aktif.kode
    ).first_or_404()

    return user, guru, ekskul, tahun_aktif, None


def _redirect_daftar_penilaian_ekskul():
    return redirect(
        url_for(
            'penilaian_ekskul.daftar_penilaian_ekskul'
        )
    )

# =========================================================
# HALAMAN FORM PENILAIAN EKSTRAKURIKULER
# =========================================================

@penilaian_ekskul_bp.route(
    '/penilaian-ekskul/<int:ekskul_id>',
    methods=['GET']
)
def form_penilaian_ekskul(ekskul_id):

    user, guru, ekskul, tahun_aktif, error = (
        _validasi_pembina_ekskul(ekskul_id)
    )

    if error:
        return error

    try:
        indikator_aktif = pastikan_indikator_ekskul(ekskul.id)
        db.session.commit()

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            'Gagal memastikan indikator penilaian ekskul.'
        )
        flash('Indikator penilaian belum dapat dimuat.', 'danger')
        return _redirect_daftar_penilaian_ekskul()

    anggota = _anggota_ekskul_urut(ekskul)

    daftar_penilaian = (
        PenilaianKegiatan.query
        .filter_by(
            ekskul_id=ekskul.id,
            peminatan_id=None,
            tahun_pelajaran=tahun_aktif.kode
        )
        .all()
    )

    penilaian_per_siswa = {
        item.siswa_id: item
        for item in daftar_penilaian
    }

    data_siswa = []

    jumlah_sudah_ditetapkan = 0
    jumlah_dalam_pengisian = 0
    jumlah_belum_diisi = 0
    jumlah_siap_ditetapkan = 0

    for siswa in anggota:

        penilaian = penilaian_per_siswa.get(siswa.id)

        predikat_indikator = {}
        detail_per_indikator = {}

        if penilaian:
            for detail in penilaian.detail_nilai:
                if detail.indikator_id is None:
                    continue

                predikat_indikator[detail.indikator_id] = (
                    detail.predikat or ''
                )
                detail_per_indikator[detail.indikator_id] = detail

        predikat_akhir = (
            penilaian.predikat or ''
            if penilaian else ''
        )

        status_db = (
            (penilaian.status or '').strip().lower()
            if penilaian else ''
        )

        terkunci = status_db == 'disahkan'

        jumlah_indikator_terisi = sum(
            1
            for item in indikator_aktif
            if predikat_indikator.get(item.id, '').strip()
        )

        ada_isian = (
            jumlah_indikator_terisi > 0
            or bool(predikat_akhir.strip())
        )

        lengkap = (
            jumlah_indikator_terisi == len(indikator_aktif)
            and predikat_akhir in PREDIKAT_AKHIR_EKSKUL
        )

        if terkunci:
            status_penilaian = 'disahkan'
            jumlah_sudah_ditetapkan += 1

        elif lengkap:
            status_penilaian = 'siap'
            jumlah_siap_ditetapkan += 1

        elif ada_isian:
            status_penilaian = 'draft'
            jumlah_dalam_pengisian += 1

        else:
            status_penilaian = 'belum'
            jumlah_belum_diisi += 1

        data_siswa.append({
            'siswa': siswa,
            'penilaian': penilaian,
            'predikat_indikator': predikat_indikator,
            'detail_per_indikator': detail_per_indikator,
            'predikat_akhir': predikat_akhir,
            'deskripsi': (
                penilaian.deskripsi or ''
                if penilaian else ''
            ),
            'status': status_penilaian,
            'terkunci': terkunci,
            'sudah_ditetapkan': terkunci
        })

    total_anggota = len(anggota)

    context = {
        'user': user,
        'guru': guru,
        'nama_guru': guru.nama,
        'ekskul': ekskul,
        'tahun_ajaran': tahun_aktif.nama,
        'semester': (
            'Ganjil' if tahun_aktif.semester == 1 else 'Genap'
        ),
        'kode_tahun_pelajaran': tahun_aktif.kode,
        'daftar_indikator': indikator_aktif,
        'indikator_aktif': indikator_aktif,
        'standar_indikator': STANDAR_INDIKATOR_EKSKUL,
        'keterangan_indikator': {
            item['nama']: item['deskripsi']
            for item in STANDAR_INDIKATOR_EKSKUL
        },
        'daftar_predikat': PREDIKAT_INDIKATOR_EKSKUL,
        'daftar_predikat_akhir': PREDIKAT_AKHIR_EKSKUL,
        'sudah_ditetapkan': (
            total_anggota > 0
            and jumlah_sudah_ditetapkan == total_anggota
        ),
        'halaman_aktif': 'pembina_ekskul',
        'data_siswa': data_siswa,
        'total_anggota': total_anggota,
        'jumlah_sudah_dinilai': jumlah_sudah_ditetapkan,
        'jumlah_belum_dinilai': jumlah_belum_diisi,
        'jumlah_dalam_pengisian': jumlah_dalam_pengisian,
        'jumlah_siap_ditetapkan': jumlah_siap_ditetapkan
    }

    return render_template(
        'sections/pembina/penilaian_ekskul.html',
        active_page='penilaian_ekskul',
        **context
    )

# =========================================================
# TETAPKAN SELURUH PENILAIAN EKSTRAKURIKULER
# =========================================================

@penilaian_ekskul_bp.route(
    '/penilaian-ekskul/<int:ekskul_id>/tetapkan',
    methods=['POST']
)
def tetapkan_penilaian_ekskul(ekskul_id):

    user, guru, ekskul, tahun_aktif, error = (
        _validasi_pembina_ekskul(ekskul_id)
    )

    if error:
        return error

    kode_tp = tahun_aktif.kode

    try:
        # 1. Pastikan lima indikator standar tersedia.
        indikator = pastikan_indikator_ekskul(ekskul.id)

        if len(indikator) != 5:
            raise ValueError(
                'Lima indikator penilaian standar belum tersedia.'
            )

        anggota = _anggota_ekskul_urut(ekskul)

        if not anggota:
            raise ValueError(
                'Belum ada anggota ekstrakurikuler yang dapat dinilai.'
            )

        # 2. Ambil seluruh penilaian sebelumnya.
        daftar_penilaian_lama = (
            PenilaianKegiatan.query
            .filter_by(
                ekskul_id=ekskul.id,
                peminatan_id=None,
                tahun_pelajaran=kode_tp
            )
            .all()
        )

        penilaian_per_siswa = {
            item.siswa_id: item
            for item in daftar_penilaian_lama
        }

        jumlah_draft = 0
        jumlah_ditetapkan = 0
        jumlah_dilewati = 0

        waktu_simpan = datetime.utcnow()

        # 3. Proses setiap peserta didik.
        for siswa in anggota:

            nilai_indikator = {}
            jumlah_terisi = 0

            # Ambil lima predikat indikator.
            for item in indikator:

                field_name = f'predikat_{siswa.id}_{item.id}'

                predikat = (
                    request.form.get(field_name) or ''
                ).strip()

                if predikat:
                    if not _predikat_valid_ekskul(predikat):
                        raise ValueError(
                            f'Predikat {item.nama_indikator} '
                            f'untuk {siswa.nama} tidak valid.'
                        )

                    jumlah_terisi += 1

                nilai_indikator[item.id] = predikat

            # Ambil predikat akhir.
            predikat_akhir = (
                request.form.get(
                    f'predikat_akhir_{siswa.id}'
                ) or ''
            ).strip()

            if (
                predikat_akhir
                and predikat_akhir not in PREDIKAT_AKHIR_EKSKUL
            ):
                raise ValueError(
                    f'Predikat akhir untuk {siswa.nama} tidak valid.'
                )

            # Ambil deskripsi dari textarea.
            deskripsi_manual = (
                request.form.get(
                    f'deskripsi_{siswa.id}'
                ) or ''
            ).strip()

            # Tidak ada isian sama sekali.
            ada_isian = (
                jumlah_terisi > 0
                or bool(predikat_akhir)
                or bool(deskripsi_manual)
            )

            if not ada_isian:
                jumlah_dilewati += 1
                continue

            # 4. Ambil atau buat record penilaian.
            penilaian = penilaian_per_siswa.get(siswa.id)

            if penilaian is None:

                penilaian = PenilaianKegiatan(
                    siswa_id=siswa.id,
                    ekskul_id=ekskul.id,
                    peminatan_id=None,
                    tahun_pelajaran=kode_tp,
                    dibuat_oleh=user.id
                )

                db.session.add(penilaian)
                db.session.flush()

                penilaian_per_siswa[siswa.id] = penilaian

            # 5. Simpan detail seluruh indikator.
            detail_lama = {
                detail.indikator_id: detail
                for detail in penilaian.detail_nilai
                if detail.indikator_id is not None
            }

            detail_untuk_deskripsi = []

            for item in indikator:

                detail = detail_lama.get(item.id)

                if detail is None:
                    detail = DetailPenilaianKegiatan(
                        penilaian_id=penilaian.id,
                        indikator_id=item.id
                    )
                    db.session.add(detail)

                detail.nama_indikator = item.nama_indikator
                detail.bobot = 0
                detail.nilai = None
                detail.predikat = nilai_indikator[item.id]
                detail.urutan = item.urutan

                detail_untuk_deskripsi.append(detail)

            db.session.flush()

            # 6. Periksa kelengkapan penilaian.
            lengkap = (
                jumlah_terisi == len(indikator)
                and predikat_akhir in PREDIKAT_AKHIR_EKSKUL
            )

            # 7. Simpan predikat akhir meskipun masih draft.
            penilaian.nilai_akhir = None
            penilaian.predikat = predikat_akhir or None

            # 8. Simpan deskripsi.
            # Deskripsi manual selalu diprioritaskan.
            if deskripsi_manual:
                penilaian.deskripsi = deskripsi_manual

            elif lengkap:
                penilaian.deskripsi = (
                    _deskripsi_otomatis_ekskul(
                        detail_untuk_deskripsi
                    )
                )

            else:
                penilaian.deskripsi = None

            # 9. Atur status sesuai kelengkapan.
            if lengkap:

                penilaian.status = 'disahkan'
                penilaian.disahkan_oleh = user.id
                penilaian.disahkan_pada = waktu_simpan

                jumlah_ditetapkan += 1

            else:

                penilaian.status = 'draft'
                penilaian.disahkan_oleh = None
                penilaian.disahkan_pada = None

                jumlah_draft += 1

        # 10. Simpan semua perubahan sekaligus.
        db.session.commit()

        flash(
            'Perubahan penilaian berhasil disimpan. '
            f'{jumlah_ditetapkan} siswa ditetapkan, '
            f'{jumlah_draft} siswa tersimpan sebagai draf, '
            f'{jumlah_dilewati} siswa tidak mengalami perubahan.',
            'success'
        )

    except ValueError as exc:
        db.session.rollback()
        flash(str(exc), 'warning')

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            'Gagal menyimpan penilaian ekstrakurikuler.'
        )

        flash(
            'Terjadi kesalahan saat menyimpan penilaian. '
            'Tidak ada perubahan yang disimpan.',
            'danger'
        )

    return redirect(
        url_for(
            'penilaian_ekskul.form_penilaian_ekskul',
            ekskul_id=ekskul.id
        )
    )

# =========================================================
# REKAP PENILAIAN EKSTRAKURIKULER
# =========================================================

@penilaian_ekskul_bp.route(
    '/penilaian-ekskul/<int:ekskul_id>/rekap',
    methods=['GET']
)
def rekap_penilaian_ekskul(ekskul_id):

    user, guru, ekskul, tahun_aktif, error = (
        _validasi_pembina_ekskul(ekskul_id)
    )

    indikator_aktif = (
        IndikatorPenilaianKegiatan.query
        .filter_by(ekskul_id=ekskul.id)
        .order_by(IndikatorPenilaianKegiatan.urutan.asc())
        .all()
    )

    if error:
        return error

    anggota = _anggota_ekskul_urut(ekskul)

    daftar_penilaian = (
        PenilaianKegiatan.query
        .filter_by(
            ekskul_id=ekskul.id,
            peminatan_id=None,
            tahun_pelajaran=tahun_aktif.kode
        )
        .all()
    )

    penilaian_per_siswa = {
        item.siswa_id: item
        for item in daftar_penilaian
    }

    daftar_rekap = []

    for nomor, siswa in enumerate(anggota, start=1):

        item = penilaian_per_siswa.get(siswa.id)

        predikat_indikator = {}

        if item:
            for detail in item.detail_nilai:
                if detail.indikator_id is not None:
                    predikat_indikator[detail.indikator_id] = (
                        detail.predikat or ''
                    )

        jumlah_terisi = sum(
            1
            for indikator_item in indikator_aktif
            if predikat_indikator.get(
                indikator_item.id, ''
            ).strip()
        )

        predikat_akhir = (
            item.predikat or ''
            if item else ''
        )

        status_db = (
            (item.status or '').strip().lower()
            if item else ''
        )

        if status_db == 'disahkan':
            status = 'disahkan'
            label_predikat = predikat_akhir or 'Sudah Ditetapkan'

        elif jumlah_terisi == 0 and not predikat_akhir:
            status = 'belum'
            label_predikat = 'Belum Dinilai'

        else:
            status = 'draft'
            label_predikat = 'Dalam Pengisian'

        daftar_rekap.append({
            'nomor': nomor,
            'siswa': siswa,
            'penilaian': item,
            'nilai_akhir': None,
            'predikat': label_predikat,
            'status': status,
            'deskripsi': (
                item.deskripsi
                if item and status == 'disahkan'
                else None
            )
        })

    jumlah_ditetapkan = sum(
        1 for item in daftar_rekap
        if item['status'] == 'disahkan'
    )

    jumlah_dalam_pengisian = sum(
        1 for item in daftar_rekap
        if item['status'] == 'draft'
    )

    jumlah_belum_dinilai = sum(
        1 for item in daftar_rekap
        if item['status'] == 'belum'
    )

    context = {
        'user': user,
        'guru': guru,
        'nama_guru': guru.nama,
        'ekskul': ekskul,

        'tahun_ajaran': tahun_aktif.nama,
        'semester': (
            'Ganjil'
            if tahun_aktif.semester == 1
            else 'Genap'
        ),
        'kode_tahun_pelajaran': tahun_aktif.kode,
        'halaman_aktif': 'pembina_ekskul',

        'daftar_rekap': daftar_rekap,
        'total_anggota': len(anggota),
        'jumlah_ditetapkan': jumlah_ditetapkan,
        'jumlah_dalam_pengisian': jumlah_dalam_pengisian,
        'jumlah_belum_dinilai': jumlah_belum_dinilai,
    }

    return render_template(
        'sections/pembina/rekap_penilaian_ekskul.html',
        active_page='rekap_penilaian_ekskul',
        **context
    )

@penilaian_ekskul_bp.route(
    '/penilaian-ekskul/<int:ekskul_id>/download-excel',
    methods=['GET']
)
def download_penilaian_ekskul_excel(ekskul_id):

    user, guru, ekskul, tahun_aktif, error = (
        _validasi_pembina_ekskul(ekskul_id)
    )

    if error:
        return error

    try:
        indikator = pastikan_indikator_ekskul(ekskul.id)
        db.session.commit()

        anggota = _anggota_ekskul_urut(ekskul)

        if not anggota:
            flash('Belum ada anggota ekstrakurikuler.', 'warning')
            return redirect(
                url_for(
                    'penilaian_ekskul.form_penilaian_ekskul',
                    ekskul_id=ekskul.id
                )
            )

        file_excel = _buat_file_template_penilaian(
            ekskul,
            tahun_aktif,
            anggota,
            indikator
        )

        nama_file = (
            f'Penilaian_Ekskul_{ekskul.nama}_'
            f'{tahun_aktif.kode}.xlsx'
        )

        nama_file = (
            nama_file.replace('/', '-')
            .replace('\\', '-')
            .replace(' ', '_')
        )

        return send_file(
            file_excel,
            as_attachment=True,
            download_name=nama_file,
            mimetype=(
                'application/vnd.openxmlformats-officedocument.'
                'spreadsheetml.sheet'
            )
        )

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            'Gagal mengunduh template penilaian ekskul.'
        )
        flash('File Excel gagal dibuat.', 'danger')

        return redirect(
            url_for(
                'penilaian_ekskul.form_penilaian_ekskul',
                ekskul_id=ekskul.id
            )
        )

@penilaian_ekskul_bp.route(
    '/penilaian-ekskul/<int:ekskul_id>/upload-excel',
    methods=['POST']
)
def upload_penilaian_ekskul_excel(ekskul_id):

    user, guru, ekskul, tahun_aktif, error = (
        _validasi_pembina_ekskul(ekskul_id)
    )

    if error:
        return error

    file_excel = request.files.get('file_excel')

    if not file_excel or not file_excel.filename:
        flash('Pilih file Excel terlebih dahulu.', 'warning')
        return redirect(
            url_for(
                'penilaian_ekskul.form_penilaian_ekskul',
                ekskul_id=ekskul.id
            )
        )

    if not file_excel.filename.lower().endswith('.xlsx'):
        flash('Format file harus .xlsx.', 'warning')
        return redirect(
            url_for(
                'penilaian_ekskul.form_penilaian_ekskul',
                ekskul_id=ekskul.id
            )
        )

    try:
        # 1. Pastikan indikator standar tersedia.
        indikator = pastikan_indikator_ekskul(ekskul.id)

        if len(indikator) != 5:
            raise ValueError(
                'Lima indikator standar belum tersedia.'
            )

        # 2. Baca workbook.
        workbook = load_workbook(
            file_excel,
            data_only=True
        )

        if 'Penilaian Ekskul' not in workbook.sheetnames:
            raise ValueError(
                'Lembar "Penilaian Ekskul" tidak ditemukan.'
            )

        ws = workbook['Penilaian Ekskul']

        # =====================================================
        # 3. VALIDASI IDENTITAS TEMPLATE
        # =====================================================

        if _nilai_excel(ws['J1'].value) != 'EKSKUL_ID':
            raise ValueError('Identitas ekstrakurikuler tidak valid.')

        if _nilai_excel(ws['K1'].value) != str(ekskul.id):
            raise ValueError(
                'File ini bukan template untuk ekstrakurikuler ini.'
            )

        if _nilai_excel(ws['J2'].value) != 'TAHUN_PELAJARAN':
            raise ValueError('Identitas tahun pelajaran tidak valid.')

        if _nilai_excel(ws['K2'].value) != str(tahun_aktif.kode):
            raise ValueError(
                'File berasal dari tahun pelajaran yang berbeda.'
            )

        if _nilai_excel(ws['J3'].value) != 'SEMESTER':
            raise ValueError('Identitas semester tidak valid.')

        if _nilai_excel(ws['K3'].value) != str(tahun_aktif.semester):
            raise ValueError(
                'File berasal dari semester yang berbeda.'
            )

        # =====================================================
        # 4. VALIDASI HEADER DAN DESKRIPSI
        # =====================================================

        header_wajib = [
            'ID SISWA',
            'NAMA PESERTA DIDIK',
            *[
                item.nama_indikator
                for item in indikator
            ],
            'PREDIKAT AKHIR',
            'DESKRIPSI RAPOR'
        ]

        headers = [
            _nilai_excel(
                ws.cell(row=5, column=col).value
            )
            for col in range(1, 10)
        ]

        if headers != header_wajib:
            raise ValueError(
                'Susunan kolom tidak sesuai template. '
                'Unduh template terbaru sebelum mengunggah.'
            )

        deskripsi_wajib = [
            'Identitas tetap peserta didik.',
            'Nama peserta didik sesuai data sekolah.',
            *[
                next(
                    (
                        standar['deskripsi']
                        for standar in STANDAR_INDIKATOR_EKSKUL
                        if standar['nama'].casefold()
                        == item.nama_indikator.strip().casefold()
                    ),
                    ''
                )
                for item in indikator
            ],
            'Predikat akhir hasil penilaian ekstrakurikuler.',
            'Deskripsi perkembangan peserta didik yang dihasilkan otomatis.'
        ]

        deskripsi_excel = [
            _nilai_excel(
                ws.cell(row=6, column=col).value
            )
            for col in range(1, 10)
        ]

        if deskripsi_excel != deskripsi_wajib:
            raise ValueError(
                'Deskripsi atau susunan template telah berubah. '
                'Unduh template terbaru.'
            )

        # 5. Pastikan seluruh anggota aktif tercantum.
        anggota = _anggota_ekskul_urut(ekskul)

        anggota_per_id = {
            siswa.id: siswa
            for siswa in anggota
        }

        data_excel = {}
        daftar_id_excel = set()

        for row in range(7, ws.max_row + 1):

            nilai_id = ws.cell(row=row, column=1).value

            # Baris yang benar-benar kosong dilewati.
            if nilai_id is None:
                if any(
                    ws.cell(row=row, column=col).value is not None
                    for col in range(2, 10)
                ):
                    raise ValueError(
                        f'ID siswa pada baris {row} kosong.'
                    )
                continue

            try:
                siswa_id = int(nilai_id)
            except (TypeError, ValueError):
                raise ValueError(
                    f'ID siswa pada baris {row} tidak valid.'
                )

            if siswa_id in daftar_id_excel:
                raise ValueError(
                    f'ID siswa {siswa_id} tercantum lebih dari sekali.'
                )

            if siswa_id not in anggota_per_id:
                raise ValueError(
                    f'ID siswa {siswa_id} bukan anggota aktif '
                    f'ekstrakurikuler ini.'
                )

            nama_excel = _nilai_excel(
                ws.cell(row=row, column=2).value
            )

            nama_asli = (anggota_per_id[siswa_id].nama or '').strip()

            if nama_excel != nama_asli:
                raise ValueError(
                    f'Nama peserta didik pada baris {row} telah berubah. '
                    'Unduh template terbaru.'
                )

            daftar_id_excel.add(siswa_id)

            nilai_indikator = {}

            for index, item in enumerate(indikator, start=3):
                predikat = _nilai_excel(
                    ws.cell(row=row, column=index).value
                )

                if (
                    predikat
                    and predikat not in PREDIKAT_INDIKATOR_EKSKUL
                ):
                    raise ValueError(
                        f'Predikat {item.nama_indikator} '
                        f'pada baris {row} tidak valid.'
                    )

                nilai_indikator[item.id] = predikat

            predikat_akhir = _nilai_excel(
                ws.cell(row=row, column=8).value
            )

            if (
                predikat_akhir
                and predikat_akhir not in PREDIKAT_AKHIR_EKSKUL
            ):
                raise ValueError(
                    f'Predikat akhir pada baris {row} tidak valid.'
                )

            deskripsi_excel = _nilai_excel(
                ws.cell(row=row, column=9).value
            )

            data_excel[siswa_id] = {
                'indikator': nilai_indikator,
                'predikat_akhir': predikat_akhir,
                'deskripsi': deskripsi_excel
            }

        if daftar_id_excel != set(anggota_per_id):
            raise ValueError(
                'Daftar anggota pada Excel tidak lengkap. '
                'Jangan menghapus baris anggota. '
                'Unduh template terbaru dan lengkapi kembali.'
            )

        # 6. Ambil penilaian lama.
        daftar_penilaian_lama = (
            PenilaianKegiatan.query
            .filter_by(
                ekskul_id=ekskul.id,
                peminatan_id=None,
                tahun_pelajaran=tahun_aktif.kode
            )
            .all()
        )

        penilaian_per_siswa = {
            item.siswa_id: item
            for item in daftar_penilaian_lama
        }

        jumlah_ditetapkan = 0
        jumlah_draft = 0
        jumlah_dikosongkan = 0

        waktu_import = datetime.utcnow()

        # 7. TIMPA seluruh penilaian berdasarkan Excel.
        for siswa in anggota:

            data = data_excel[siswa.id]
            nilai_indikator = data['indikator']
            predikat_akhir = data['predikat_akhir']

            jumlah_terisi = sum(
                1 for nilai in nilai_indikator.values()
                if nilai
            )

            ada_isian = (
                jumlah_terisi > 0
                or bool(predikat_akhir)
            )

            penilaian = penilaian_per_siswa.get(siswa.id)

            # Semua kosong: bersihkan penilaian lama.
            if not ada_isian:

                if penilaian:
                    for detail in penilaian.detail_nilai:
                        if detail.indikator_id is not None:
                            detail.predikat = ''

                    penilaian.nilai_akhir = None
                    penilaian.predikat = None
                    penilaian.deskripsi = None
                    penilaian.status = 'draft'
                    penilaian.disahkan_oleh = None
                    penilaian.disahkan_pada = None

                jumlah_dikosongkan += 1
                continue

            # Buat record jika sebelumnya belum ada.
            if penilaian is None:
                penilaian = PenilaianKegiatan(
                    siswa_id=siswa.id,
                    ekskul_id=ekskul.id,
                    peminatan_id=None,
                    tahun_pelajaran=tahun_aktif.kode,
                    dibuat_oleh=user.id
                )

                db.session.add(penilaian)
                db.session.flush()

                penilaian_per_siswa[siswa.id] = penilaian

            detail_lama = {
                detail.indikator_id: detail
                for detail in penilaian.detail_nilai
                if detail.indikator_id is not None
            }

            detail_untuk_deskripsi = []

            for item in indikator:

                detail = detail_lama.get(item.id)

                if detail is None:
                    detail = DetailPenilaianKegiatan(
                        penilaian_id=penilaian.id,
                        indikator_id=item.id
                    )
                    db.session.add(detail)

                detail.nama_indikator = item.nama_indikator
                detail.bobot = 0
                detail.nilai = None
                detail.predikat = nilai_indikator[item.id]
                detail.urutan = item.urutan

                detail_untuk_deskripsi.append(detail)

            lengkap = (
                jumlah_terisi == len(indikator)
                and predikat_akhir in PREDIKAT_AKHIR_EKSKUL
            )

            penilaian.nilai_akhir = None

            if lengkap:
                penilaian.predikat = predikat_akhir
                penilaian.deskripsi = (
                    data['deskripsi']
                    or _deskripsi_otomatis_ekskul(
                        detail_untuk_deskripsi
                    )
                )
                penilaian.status = 'disahkan'
                penilaian.disahkan_oleh = user.id
                penilaian.disahkan_pada = waktu_import

                jumlah_ditetapkan += 1

            else:
                penilaian.predikat = None
                penilaian.deskripsi = None
                penilaian.status = 'draft'
                penilaian.disahkan_oleh = None
                penilaian.disahkan_pada = None

                jumlah_draft += 1

        # 8. Commit seluruh perubahan sekaligus.
        db.session.commit()

        flash(
            'Impor penilaian berhasil. '
            f'{jumlah_ditetapkan} siswa ditetapkan, '
            f'{jumlah_draft} siswa disimpan sebagai draf, '
            f'{jumlah_dikosongkan} siswa dikosongkan. '
            'Penilaian lama, termasuk yang sebelumnya disahkan, '
            'telah diperbarui mengikuti isi Excel.',
            'success'
        )

    except ValueError as exc:
        db.session.rollback()
        flash(str(exc), 'warning')

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            'Gagal mengimpor penilaian ekstrakurikuler.'
        )

        flash(
            'Terjadi kesalahan saat mengimpor Excel. '
            'Tidak ada perubahan yang disimpan.',
            'danger'
        )

    return redirect(
        url_for(
            'penilaian_ekskul.form_penilaian_ekskul',
            ekskul_id=ekskul.id
        )
    )
