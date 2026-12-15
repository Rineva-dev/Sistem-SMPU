from io import BytesIO
from openpyxl import Workbook, load_workbook
from openpyxl.styles import (
    Font, PatternFill, Alignment,
    Border, Side, Protection
)
from openpyxl.worksheet.datavalidation import DataValidation
from flask import send_file

from utils.karakter.generator_narasi import generate_narasi_karakter
from datetime import datetime

from flask import (
    Blueprint, render_template, session, abort, request,
    redirect, url_for, flash, jsonify, current_app
)

from models import (
    db, User, TahunPelajaran, Kelas, Siswa, RiwayatKelas,
    PenugasanPenilaiKarakter, PenilaianKarakter
)

from utils.karakter.indikator import (
    ASPEK_KARAKTER,
    PREDIKAT_KARAKTER,
    validasi_nilai_karakter
)


penilaian_karakter_bp = Blueprint(
    'penilaian_karakter',
    __name__,
    url_prefix='/penilaian-karakter'
)

# =========================================================
# HELPER
# =========================================================

def _guru_penilai_aktif():
    if (
        not session.get('logged_in')
        or session.get('sistem_mode') != 'sekolah'
        or not session.get('user_id')
    ):
        abort(403)

    user = db.session.get(User, session.get('user_id'))

    if not user or not user.aktif or not user.guru_id:
        abort(403)

    tahun_aktif = TahunPelajaran.query.filter_by(aktif=True).first()

    return user, tahun_aktif


def _cek_penugasan(kelas_id, guru_id, tahun_pelajaran):
    return PenugasanPenilaiKarakter.query.filter_by(
        kelas_id=kelas_id,
        guru_id=guru_id,
        tahun_pelajaran=tahun_pelajaran,
        aktif=True
    ).first_or_404()


def _daftar_kode_indikator():
    return [
        indikator['kode']
        for aspek in ASPEK_KARAKTER
        for indikator in aspek['indikator']
    ]


def _jumlah_indikator():
    return len(_daftar_kode_indikator())

def _buat_formula_gabung(slot1, slot2, slot3):
    """Menggabungkan maksimal tiga nama aspek dengan bahasa Indonesia."""
    return (
        f'IF({slot1}="","",'
        f'IF({slot3}<>"",'
        f'{slot1}&", "&{slot2}&", dan "&{slot3},'
        f'IF({slot2}<>"",'
        f'{slot1}&" dan "&{slot2},'
        f'{slot1})))'
    )

def _buat_formula_keterangan(
    baris_bantu,
    jenis,
    kolom_m,
    kolom_b,
    kolom_jumlah
):
    """Membuat formula untuk empat keterangan karakter."""

    # Kolom nama aspek yang sudah dikelompokkan.
    if jenis == 'catatan':
        baik = _buat_formula_gabung(
            f'Bantu!G{baris_bantu}',
            f'Bantu!H{baris_bantu}',
            f'Bantu!I{baris_bantu}'
        )
        perlu = _buat_formula_gabung(
            f'Bantu!J{baris_bantu}',
            f'Bantu!K{baris_bantu}',
            f'Bantu!L{baris_bantu}'
        )

        return (
            f'=IF(Bantu!{kolom_jumlah}{baris_bantu}=0,"",'
            f'IF(AND(Bantu!G{baris_bantu}<>"",'
            f'Bantu!J{baris_bantu}<>""),'
            f'"Menunjukkan perkembangan karakter yang positif pada aspek "&'
            f'{baik}&". Perkembangan pada aspek "&{perlu}&'
            f'" masih perlu diperkuat melalui pembiasaan dan pendampingan secara konsisten.",'
            f'IF(Bantu!G{baris_bantu}<>"",'
            f'"Menunjukkan perkembangan karakter yang positif pada aspek "&'
            f'{baik}&". Perilaku positif tersebut perlu dipertahankan dan diterapkan secara konsisten dalam kehidupan sehari-hari.",'
            f'IF(Bantu!J{baris_bantu}<>"",'
            f'"Sedang mengembangkan karakter pada aspek "&{perlu}&'
            f'" dan masih memerlukan pembiasaan serta pendampingan secara berkelanjutan.",'
            f'"Perkembangan karakter mulai teridentifikasi melalui hasil pengamatan dan perlu terus diperkuat melalui pembiasaan positif."))))'
        )

    if jenis == 'kekuatan':
        baik = _buat_formula_gabung(
            f'Bantu!G{baris_bantu}',
            f'Bantu!H{baris_bantu}',
            f'Bantu!I{baris_bantu}'
        )

        return (
            f'=IF(Bantu!{kolom_jumlah}{baris_bantu}=0,"",'
            f'IF(Bantu!G{baris_bantu}="",'
            f'"Mulai menunjukkan potensi perilaku positif yang perlu diperkuat melalui pembiasaan, keteladanan, dan bimbingan.",'
            f'IF(AND(Bantu!{kolom_m}{baris_bantu}>0,'
            f'Bantu!{kolom_b}{baris_bantu}>0),'
            f'"Menunjukkan sikap dan kebiasaan positif pada aspek "&{baik}&".",'
            f'IF(Bantu!{kolom_m}{baris_bantu}>0,'
            f'"Telah membiasakan perilaku positif pada aspek "&{baik}&".",'
            f'"Menunjukkan perkembangan perilaku positif pada aspek "&{baik}&"."))))'
        )

    if jenis == 'perlu':
        perlu = _buat_formula_gabung(
            f'Bantu!J{baris_bantu}',
            f'Bantu!K{baris_bantu}',
            f'Bantu!L{baris_bantu}'
        )

        return (
            f'=IF(Bantu!{kolom_jumlah}{baris_bantu}=0,"",'
            f'IF(Bantu!J{baris_bantu}<>"",'
            f'"Perlu meningkatkan pembiasaan dan konsistensi perilaku positif pada aspek "&{perlu}&".",'
            f'"Perlu mempertahankan kedisiplinan, tanggung jawab, dan konsistensi dalam menerapkan perilaku positif di lingkungan sekolah maupun rumah."))'
        )

    if jenis == 'tindak_lanjut':
        perlu = _buat_formula_gabung(
            f'Bantu!J{baris_bantu}',
            f'Bantu!K{baris_bantu}',
            f'Bantu!L{baris_bantu}'
        )

        return (
            f'=IF(Bantu!{kolom_jumlah}{baris_bantu}=0,"",'
            f'IF(Bantu!J{baris_bantu}<>"",'
            f'"Memberikan pendampingan, keteladanan, dan pembiasaan secara berkelanjutan pada aspek "&{perlu}&" di lingkungan sekolah dan rumah.",'
            f'"Memberikan penguatan positif melalui pembiasaan, keteladanan, dan kesempatan menerapkan perilaku baik secara konsisten di lingkungan sekolah dan rumah."))'
        )

    return '=""'


def _isi_sheet_bantu(wb, ws, nomor_baris, kode_indikator):
    """Membuat perhitungan aspek dan nama aspek pada sheet tersembunyi."""

    bantu = wb['Bantu'] if 'Bantu' in wb.sheetnames else wb.create_sheet('Bantu')

    # B:F = kategori lima aspek.
    # G:I = tiga nama aspek baik.
    # J:L = tiga nama aspek yang perlu diperkuat.
    # M = jumlah M, N = jumlah B, O = jumlah indikator terisi.
    if bantu.max_row == 1 and bantu['A1'].value is None:
        bantu.append([
            'NO',
            'A', 'B', 'C', 'D', 'E',
            'BAIK 1', 'BAIK 2', 'BAIK 3',
            'PERLU 1', 'PERLU 2', 'PERLU 3',
            'JUMLAH M', 'JUMLAH B', 'JUMLAH TERISI'
        ])

    baris = nomor_baris
    bantu.cell(baris, 1, nomor_baris - 1)

    # Posisi indikator pada sheet utama.
    posisi = {
        kode: ws.cell(1, kolom).column_letter
        for kolom, kode in enumerate(kode_indikator, start=4)
    }

    kolom_kategori = ['B', 'C', 'D', 'E', 'F']

    for indeks, aspek in enumerate(ASPEK_KARAKTER):
        kode_aspek = [
            item['kode']
            for item in aspek.get('indikator', [])
        ]

        kolom_awal = posisi[kode_aspek[0]]
        kolom_akhir = posisi[kode_aspek[-1]]

        rentang = (
            f"'Penilaian Karakter'!"
            f"${kolom_awal}${nomor_baris}:"
            f"${kolom_akhir}${nomor_baris}"
        )

        kolom = kolom_kategori[indeks]

        jumlah = f'COUNTA({rentang})'

        skor = (
            f'(COUNTIF({rentang},"BM")'
            f'+2*COUNTIF({rentang},"MM")'
            f'+3*COUNTIF({rentang},"B")'
            f'+4*COUNTIF({rentang},"M"))'
        )

        bantu[f'{kolom}{baris}'] = (
            f'=IF({jumlah}=0,"",'
            f'IF({skor}/{jumlah}>=2.5,"baik","perlu"))'
        )

    # Nama aspek baik dan aspek yang perlu diperkuat.
    nama_kolom = [
        ['G', 'H', 'I'],
        ['J', 'K', 'L']
    ]

    for kelompok_index, kategori in enumerate(['baik', 'perlu']):
        kolom_tujuan = nama_kolom[kelompok_index]

        for slot, kolom_tujuan_satu in enumerate(kolom_tujuan, start=1):
            pilihan = []

            for indeks, aspek in enumerate(ASPEK_KARAKTER):
                kolom_kat = kolom_kategori[indeks]
                nama = aspek['nama']

                pilihan.append(
                    f'IF(AND({kolom_kat}{baris}="{kategori}",'
                    f'COUNTIF($B{baris}:{kolom_kat}{baris},"{kategori}")={slot}),'
                    f'"{nama}",'
                )

            formula = '=' + ''.join(pilihan) + '""' + ')' * len(pilihan)

            bantu[f'{kolom_tujuan_satu}{baris}'] = formula

    # Hitung jumlah predikat M, B, dan seluruh indikator.
    seluruh_indikator = (
        f"'Penilaian Karakter'!D{nomor_baris}:"
        f"{ws.cell(nomor_baris, 3 + len(kode_indikator)).column_letter}"
        f"{nomor_baris}"
    )

    bantu[f'M{baris}'] = f'=COUNTIF({seluruh_indikator},"M")'
    bantu[f'N{baris}'] = f'=COUNTIF({seluruh_indikator},"B")'
    bantu[f'O{baris}'] = f'=COUNTA({seluruh_indikator})'

    return bantu

def _hitung_kelengkapan(nilai_aspek):
    nilai_aspek = nilai_aspek or {}
    kode_indikator = _daftar_kode_indikator()

    terisi = [
        kode for kode in kode_indikator
        if nilai_aspek.get(kode) in PREDIKAT_KARAKTER
    ]

    kosong = [
        kode for kode in kode_indikator
        if kode not in terisi
    ]

    jumlah = len(terisi)
    total = len(kode_indikator)

    if jumlah == 0:
        status = 'belum'
        label = 'Belum Dinilai'
    elif jumlah == total:
        status = 'lengkap'
        label = 'Lengkap'
    else:
        status = 'belum_lengkap'
        label = 'Belum Lengkap'

    return {
        'jumlah_terisi': jumlah,
        'jumlah_kosong': len(kosong),
        'indikator_kosong': kosong,
        'persentase': round(jumlah / total * 100) if total else 0,
        'status_kode': status,
        'status_label': label
    }

def _ambil_daftar_siswa(kelas_id, tahun_pelajaran):
    data_siswa = (
        db.session.query(RiwayatKelas, Siswa)
        .join(Siswa, Siswa.id == RiwayatKelas.siswa_id)
        .filter(
            RiwayatKelas.kelas_id == kelas_id,
            RiwayatKelas.tahun_pelajaran == tahun_pelajaran
        )
        .order_by(Siswa.nama.asc())
        .all()
    )

    if not data_siswa:
        return []

    siswa_ids = [siswa.id for _, siswa in data_siswa]

    daftar_penilaian = PenilaianKarakter.query.filter(
        PenilaianKarakter.siswa_id.in_(siswa_ids),
        PenilaianKarakter.kelas_id == kelas_id,
        PenilaianKarakter.tahun_pelajaran == tahun_pelajaran
    ).all()

    penilaian_map = {
        item.siswa_id: item
        for item in daftar_penilaian
    }

    hasil = []

    for riwayat, siswa in data_siswa:
        penilaian = penilaian_map.get(siswa.id)
        nilai_tersimpan = (
            penilaian.nilai_aspek or {}
            if penilaian else {}
        )

        kelengkapan = _hitung_kelengkapan(nilai_tersimpan)

        hasil.append({
            'siswa': siswa,
            'penilaian': penilaian,
            'nilai_tersimpan': nilai_tersimpan,
            'sudah_disahkan': bool(
                penilaian and penilaian.status == 'disahkan'
            ),
            **kelengkapan
        })

    return hasil


def _ambil_data_form(form):
    nilai_aspek = {}

    for kode in _daftar_kode_indikator():
        nilai = str(form.get(f'nilai_{kode}', '') or '').strip()

        if nilai:
            nilai_aspek[kode] = nilai

    catatan = {
        'catatan_perkembangan': str(
            form.get('catatan_perkembangan', '') or ''
        ).strip() or None,
        'kekuatan': str(
            form.get('kekuatan', '') or ''
        ).strip() or None,
        'perlu_dikembangkan': str(
            form.get('perlu_dikembangkan', '') or ''
        ).strip() or None,
        'rencana_tindak_lanjut': str(
            form.get('rencana_tindak_lanjut', '') or ''
        ).strip() or None
    }

    return nilai_aspek, catatan


def _bersihkan_data_penilaian(nilai_aspek, catatan):
    if not isinstance(nilai_aspek, dict):
        raise ValueError('Format indikator penilaian tidak valid.')

    if not isinstance(catatan, dict):
        raise ValueError('Format catatan penilaian tidak valid.')

    kode_valid = set(_daftar_kode_indikator())

    # Tolak kode indikator yang tidak dikenal.
    kode_tidak_valid = set(nilai_aspek.keys()) - kode_valid
    if kode_tidak_valid:
        raise ValueError('Terdapat kode indikator yang tidak dikenal.')

    nilai_bersih = {}

    for kode, nilai in nilai_aspek.items():
        if nilai in (None, ''):
            continue

        nilai = str(nilai).strip()

        if nilai not in PREDIKAT_KARAKTER:
            raise ValueError(
                f'Predikat untuk indikator {kode} tidak valid.'
            )

        nilai_bersih[kode] = nilai

    catatan_bersih = {
        'catatan_perkembangan': str(
            catatan.get('catatan_perkembangan') or ''
        ).strip() or None,
        'kekuatan': str(
            catatan.get('kekuatan') or ''
        ).strip() or None,
        'perlu_dikembangkan': str(
            catatan.get('perlu_dikembangkan') or ''
        ).strip() or None,
        'rencana_tindak_lanjut': str(
            catatan.get('rencana_tindak_lanjut') or ''
        ).strip() or None
    }

    valid, pesan = validasi_nilai_karakter(
        nilai_bersih,
        wajib_lengkap=False
    )

    if not valid:
        raise ValueError(pesan)

    return nilai_bersih, catatan_bersih


def _simpan_data_siswa(
    siswa_id,
    kelas_id,
    guru_id,
    tahun_pelajaran,
    nilai_aspek,
    catatan
):
    nilai_aspek, catatan = _bersihkan_data_penilaian(
        nilai_aspek,
        catatan
    )

    # Cari penilaian yang sudah ada.
    penilaian = PenilaianKarakter.query.filter_by(
        siswa_id=siswa_id,
        kelas_id=kelas_id,
        tahun_pelajaran=tahun_pelajaran
    ).first()

    ada_indikator = bool(nilai_aspek)

    # Buat empat deskripsi otomatis dari nilai indikator.
    if ada_indikator:
        narasi_otomatis = generate_narasi_karakter(
            nilai_aspek
        )

        catatan = narasi_otomatis
    else:
        catatan = {
            'catatan_perkembangan': None,
            'kekuatan': None,
            'perlu_dikembangkan': None,
            'rencana_tindak_lanjut': None
        }

    ada_catatan = any(
        bool(value) for value in catatan.values()
    )

    # Jika seluruh indikator dan catatan kosong,
    # hapus record lama jika memang ada.
    if not ada_indikator and not ada_catatan:
        if penilaian:
            db.session.delete(penilaian)

        return None, _hitung_kelengkapan({}), False

    if not penilaian:
        penilaian = PenilaianKarakter(
            siswa_id=siswa_id,
            kelas_id=kelas_id,
            guru_id=guru_id,
            tahun_pelajaran=tahun_pelajaran
        )

    penilaian.guru_id = guru_id
    penilaian.nilai_aspek = nilai_aspek

    # Simpan deskripsi otomatis ke database.
    penilaian.catatan_perkembangan = (
        catatan['catatan_perkembangan']
    )

    penilaian.kekuatan = catatan['kekuatan']

    penilaian.perlu_dikembangkan = (
        catatan['perlu_dikembangkan']
    )

    penilaian.rencana_tindak_lanjut = (
        catatan['rencana_tindak_lanjut']
    )

    kelengkapan = _hitung_kelengkapan(nilai_aspek)

    penilaian.status = kelengkapan['status_kode']
    penilaian.ditetapkan_pada = None

    db.session.add(penilaian)

    return penilaian, kelengkapan, True

# =========================================================
# DASHBOARD GURU
# =========================================================

@penilaian_karakter_bp.route('/')
def index():
    user, tahun_aktif = _guru_penilai_aktif()

    if not tahun_aktif:
        return render_template(
            'karakter/penilaian_guru.html',
            user=user,
            tahun_aktif=None,
            daftar_kelas=[],
            halaman_aktif=session.get('halaman_aktif', 'utama'),
            active_page='penilaian_karakter'
        )

    penugasan = (
        PenugasanPenilaiKarakter.query
        .filter_by(
            guru_id=user.guru_id,
            tahun_pelajaran=tahun_aktif.kode,
            aktif=True
        )
        .join(
            Kelas,
            PenugasanPenilaiKarakter.kelas_id == Kelas.id
        )
        .order_by(Kelas.nama_kelas)
        .all()
    )

    daftar_kelas = []

    for tugas in penugasan:
        daftar = _ambil_daftar_siswa(
            tugas.kelas_id,
            tahun_aktif.kode
        )

        daftar_kelas.append({
            'kelas': tugas.kelas,
            'jumlah_siswa': len(daftar),
            'jumlah_dinilai': sum(
                1 for item in daftar
                if item['status_kode'] != 'belum'
            ),
            'jumlah_lengkap': sum(
                1 for item in daftar
                if item['status_kode'] == 'lengkap'
            )
        })

    return render_template(
        'karakter/penilaian_guru.html',
        user=user,
        tahun_aktif=tahun_aktif,
        daftar_kelas=daftar_kelas,
        halaman_aktif=session.get('halaman_aktif', 'utama'),
        active_page='penilaian_karakter'
    )


# =========================================================
# INFORMASI DAN PROGRES KELAS
# =========================================================

@penilaian_karakter_bp.route('/kelas/<int:kelas_id>')
def daftar_siswa(kelas_id):
    user, tahun_aktif = _guru_penilai_aktif()

    if not tahun_aktif:
        abort(403)

    tugas = _cek_penugasan(
        kelas_id, user.guru_id, tahun_aktif.kode
    )

    daftar_siswa = _ambil_daftar_siswa(
        kelas_id, tahun_aktif.kode
    )

    jumlah_total = len(daftar_siswa)
    jumlah_lengkap = sum(
        1 for item in daftar_siswa
        if item['status_kode'] == 'lengkap'
    )
    jumlah_draf = sum(
        1 for item in daftar_siswa
        if item['status_kode'] == 'belum_lengkap'
    )
    jumlah_belum = sum(
        1 for item in daftar_siswa
        if item['status_kode'] == 'belum'
    )

    return render_template(
        'karakter/daftar_siswa_penilaian.html',
        user=user,
        tahun_aktif=tahun_aktif,
        kelas=tugas.kelas,
        daftar_siswa=daftar_siswa,
        jumlah_total=jumlah_total,
        jumlah_lengkap=jumlah_lengkap,
        jumlah_ditetapkan=jumlah_lengkap,
        jumlah_draf=jumlah_draf,
        jumlah_belum=jumlah_belum,
        jumlah_indikator=_jumlah_indikator(),
        halaman_aktif=session.get('halaman_aktif', 'utama'),
        active_page='penilaian_karakter'
    )

# =========================================================
# TEMPLATE EXCEL PENILAIAN KARAKTER
# =========================================================

@penilaian_karakter_bp.route(
    '/kelas/<int:kelas_id>/template-excel'
)
def unduh_template_excel(kelas_id):
    user, tahun_aktif = _guru_penilai_aktif()

    if not tahun_aktif:
        abort(403)

    tugas = _cek_penugasan(
        kelas_id, user.guru_id, tahun_aktif.kode
    )

    daftar_siswa = _ambil_daftar_siswa(
        kelas_id, tahun_aktif.kode
    )

    kode_indikator = _daftar_kode_indikator()

    # =====================================================
    # PENGATURAN WORKBOOK
    # =====================================================

    wb = Workbook()
    ws = wb.active
    ws.title = 'Penilaian Karakter'

    bantu = wb.create_sheet('Bantu')

    # Baris identitas: 1-3
    # Baris 4: kosong
    # Baris 5: header tabel
    # Baris 6 dan seterusnya: data siswa

    BARIS_HEADER = 5
    BARIS_DATA_AWAL = 6

    # =====================================================
    # IDENTITAS PENILAIAN
    # =====================================================

    ws.merge_cells('A1:C1')
    ws['A1'] = 'PENILAIAN KARAKTER'

    ws['A1'].font = Font(
        name='Arial',
        size=16,
        bold=True,
        color='123D32'
    )

    ws['A1'].alignment = Alignment(
        horizontal='left',
        vertical='center'
    )

    ws.row_dimensions[1].height = 30

    identitas = [
        ('Nama Penilaian', 'Karakter'),
        ('Kelas', tugas.kelas.nama_kelas),
        ('Tahun Pelajaran', tahun_aktif.kode)
    ]

    for nomor, (label, isi) in enumerate(
        identitas,
        start=2
    ):
        ws.cell(nomor, 1, label)
        ws.cell(nomor, 2, ':')

        ws.cell(nomor, 3, isi)

        ws.cell(nomor, 1).font = Font(
            name='Arial',
            size=10,
            bold=True,
            color='344B43'
        )

        ws.cell(nomor, 2).alignment = Alignment(
            horizontal='center'
        )

        ws.cell(nomor, 3).font = Font(
            name='Arial',
            size=10,
            bold=True,
            color='123D32'
        )

        for kolom in range(1, 4):
            ws.cell(nomor, kolom).alignment = Alignment(
                vertical='center'
            )

    ws.row_dimensions[2].height = 22
    ws.row_dimensions[3].height = 22
    ws.row_dimensions[4].height = 22

    # =====================================================
    # HEADER TABEL
    # =====================================================

    headers = [
        'NO',
        'NISN',
        'NAMA',
        *kode_indikator,
        'KET 1',
        'KET 2',
        'KET 3',
        'KET 4'
    ]

    BARIS_HEADER = 5
    BARIS_DATA_AWAL = 6

    # Tulis header langsung ke baris 5.
    # Tidak menggunakan ws.append() agar tidak bergeser.

    for kolom, judul in enumerate(headers, start=1):
        cell = ws.cell(
            row=BARIS_HEADER,
            column=kolom,
            value=judul
        )

        cell.fill = PatternFill(
            'solid',
            fgColor='123D32'
        )

        cell.font = Font(
            name='Arial',
            size=10,
            bold=True,
            color='FFFFFF'
        )

        cell.alignment = Alignment(
            horizontal='center',
            vertical='center',
            wrap_text=True
        )

    ws.row_dimensions[BARIS_HEADER].height = 30

    # =====================================================
    # DATA SISWA DAN FORMULA KETERANGAN
    # =====================================================

    for nomor, item in enumerate(
        daftar_siswa,
        start=1
    ):
        siswa = item['siswa']
        nilai = item.get('nilai_tersimpan') or {}

        baris = [
            nomor,
            str(siswa.nisn or ''),
            siswa.nama or '',
            *[
                nilai.get(kode, '')
                for kode in kode_indikator
            ],
            '', '', '', ''
        ]

        nomor_baris = BARIS_DATA_AWAL + nomor - 1

        for kolom, nilai_sel in enumerate(baris, start=1):
            ws.cell(
                row=nomor_baris,
                column=kolom,
                value=nilai_sel
            )

        # NISN sebagai teks.
        ws.cell(
            nomor_baris, 2
        ).number_format = '@'

        # Format seluruh sel.
        for kolom in range(1, len(headers) + 1):
            cell = ws.cell(
                nomor_baris,
                kolom
            )

            cell.alignment = Alignment(
                vertical='center',
                horizontal=(
                    'left' if kolom in (2, 3)
                    else 'center'
                ),
                wrap_text=kolom >= (
                    4 + len(kode_indikator)
                )
            )

        # Warna khusus kolom indikator.
        for kolom in range(
            4,
            4 + len(kode_indikator)
        ):
            ws.cell(
                nomor_baris,
                kolom
            ).fill = PatternFill(
                'solid',
                fgColor='F0F8F3'
            )

        # Buat perhitungan pada sheet Bantu.
        _isi_sheet_bantu(
            wb,
            ws,
            nomor_baris,
            kode_indikator
        )

        # Formula empat keterangan.
        kolom_ket_awal = (
            4 + len(kode_indikator)
        )

        jenis_keterangan = [
            'catatan',
            'kekuatan',
            'perlu',
            'tindak_lanjut'
        ]

        for indeks, jenis in enumerate(
            jenis_keterangan
        ):
            kolom_excel = kolom_ket_awal + indeks

            cell = ws.cell(
                nomor_baris,
                kolom_excel
            )

            cell.value = _buat_formula_keterangan(
                baris_bantu=nomor_baris,
                jenis=jenis,
                kolom_m='M',
                kolom_b='N',
                kolom_jumlah='O'
            )

            cell.alignment = Alignment(
                vertical='top',
                horizontal='left',
                wrap_text=True
            )

        ws.row_dimensions[
            nomor_baris
        ].height = 75

    # =====================================================
    # DROPDOWN PREDIKAT
    # =====================================================

    validasi = DataValidation(
        type='list',
        formula1='"BM,MM,B,M"',
        allow_blank=True
    )

    validasi.errorTitle = 'Predikat tidak valid'
    validasi.error = (
        'Pilih BM, MM, B, atau M dari daftar.'
    )

    validasi.promptTitle = 'Predikat Karakter'
    validasi.prompt = (
        'Pilih salah satu predikat.'
    )

    validasi.showErrorMessage = True
    validasi.showInputMessage = True

    ws.add_data_validation(validasi)

    baris_akhir = max(
        ws.max_row,
        BARIS_DATA_AWAL
    )

    kolom_indikator_akhir = (
        3 + len(kode_indikator)
    )

    validasi.add(
        f'D{BARIS_DATA_AWAL}:'
        f'{ws.cell(baris_akhir, kolom_indikator_akhir).coordinate}'
    )

    # =====================================================
    # LEBAR KOLOM
    # =====================================================

    ws.column_dimensions['A'].width = 9
    ws.column_dimensions['B'].width = 18
    ws.column_dimensions['C'].width = 32

    for kolom in range(
        4,
        4 + len(kode_indikator)
    ):
        huruf = ws.cell(
            BARIS_HEADER,
            kolom
        ).column_letter

        ws.column_dimensions[huruf].width = 10

    for kolom in range(
        4 + len(kode_indikator),
        8 + len(kode_indikator)
    ):
        huruf = ws.cell(
            BARIS_HEADER,
            kolom
        ).column_letter

        ws.column_dimensions[huruf].width = 42

    # =====================================================
    # FREEZE DAN FILTER
    # =====================================================

    ws.freeze_panes = 'D6'

    ws.auto_filter.ref = (
        f'A{BARIS_HEADER}:'
        f'{ws.cell(ws.max_row, len(headers)).coordinate}'
    )

    # =====================================================
    # PROTEKSI SHEET
    # =====================================================

    # Buka kunci seluruh sel indikator.
    # Kolom A-C dan kolom KET tetap terkunci.

    for baris in range(
        BARIS_DATA_AWAL,
        baris_akhir + 1
    ):
        for kolom in range(
            4,
            4 + len(kode_indikator)
        ):
            cell = ws.cell(baris, kolom)

            cell.protection = Protection(
                locked=False,
                hidden=False
            )

    # Aktifkan proteksi setelah seluruh sel indikator dibuka.
    ws.protection.sheet = True

    # Pengaturan izin pemilihan sel.
    # False berarti pengguna BOLEH memilih sel tersebut.
    ws.protection.selectLockedCells = True
    ws.protection.selectUnlockedCells = False

    # Izinkan penggunaan filter dan pengurutan.
    ws.protection.autoFilter = True
    ws.protection.sort = True

    # Proteksi sheet perhitungan.
    bantu.sheet_state = 'hidden'
    bantu.protection.sheet = True

    # =====================================================
    # KALKULASI FORMULA
    # =====================================================

    wb.calculation.fullCalcOnLoad = True
    wb.calculation.forceFullCalc = True
    wb.calculation.calcMode = 'auto'

    # =====================================================
    # SHEET PETUNJUK
    # =====================================================

    petunjuk = wb.create_sheet('Petunjuk')

    petunjuk.append([
        'PETUNJUK PENGISIAN'
    ])

    petunjuk.append([
        '1. Isi nilai indikator menggunakan dropdown BM, MM, B, atau M.'
    ])

    petunjuk.append([
        '2. Kolom NO, NISN, NAMA, dan identitas penilaian tidak boleh diubah.'
    ])

    petunjuk.append([
        '3. Hanya kolom indikator yang dapat diisi atau diubah.'
    ])

    petunjuk.append([
        '4. Kolom KET 1 sampai KET 4 dibuat otomatis oleh Excel.'
    ])

    petunjuk.append([
        '5. Kolom KET hanya sebagai referensi dan tidak diimpor.'
    ])

    petunjuk.append([
        '6. Jangan menghapus atau mengganti urutan kolom.'
    ])

    petunjuk.append([
        '7. Simpan file dalam format .xlsx sebelum diunggah.'
    ])

    petunjuk.column_dimensions['A'].width = 110

    petunjuk['A1'].font = Font(
        bold=True,
        color='123D32',
        size=14
    )

    # =====================================================
    # SIMPAN FILE
    # =====================================================

    output = BytesIO()

    wb.save(output)
    output.seek(0)

    nama_file = (
        f'Template_Penilaian_Karakter_'
        f'{tugas.kelas.nama_kelas}_'
        f'{tahun_aktif.kode.replace("/", "-")}.xlsx'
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

# =========================================================
# IMPORT NILAI KARAKTER DARI EXCEL
# =========================================================

@penilaian_karakter_bp.route(
    '/kelas/<int:kelas_id>/import-excel',
    methods=['POST']
)
def import_nilai_excel(kelas_id):
    user, tahun_aktif = _guru_penilai_aktif()

    if not tahun_aktif:
        abort(403)

    _cek_penugasan(
        kelas_id, user.guru_id, tahun_aktif.kode
    )

    file = request.files.get('file_excel')

    if not file or not file.filename:
        return jsonify({
            'success': False,
            'message': 'Silakan pilih file Excel terlebih dahulu.'
        }), 400

    if not file.filename.lower().endswith('.xlsx'):
        return jsonify({
            'success': False,
            'message': 'Format file harus Excel .xlsx.'
        }), 400

    if request.content_length and request.content_length > 10 * 1024 * 1024:
        return jsonify({
            'success': False,
            'message': 'Ukuran file maksimal 10 MB.'
        }), 400

    try:
        wb = load_workbook(
            file,
            data_only=True,
            read_only=True
        )

        if 'Penilaian Karakter' not in wb.sheetnames:
            raise ValueError(
                'Sheet "Penilaian Karakter" tidak ditemukan.'
            )

        ws = wb['Penilaian Karakter']

        kode_indikator = _daftar_kode_indikator()

        headers_wajib = [
            'NO', 'NISN', 'NAMA',
            *kode_indikator,
            'KET 1', 'KET 2', 'KET 3', 'KET 4'
        ]

        headers_file = [
            str(cell or '').strip().upper()
            for cell in next(ws.iter_rows(
                min_row=5,
                max_row=5,
                values_only=True
            ))
        ]

        if headers_file != headers_wajib:
            raise ValueError(
                'Struktur kolom template tidak sesuai. '
                'Silakan unduh template terbaru.'
            )

        # Ambil anggota kelas dan petakan berdasarkan NISN.
        daftar_siswa = _ambil_daftar_siswa(
            kelas_id, tahun_aktif.kode
        )

        siswa_by_nisn = {}

        for item in daftar_siswa:
            nisn = str(item['siswa'].nisn or '').strip()

            if not nisn:
                continue

            if nisn in siswa_by_nisn:
                raise ValueError(
                    f'Terdapat NISN ganda pada data kelas: {nisn}. '
                    'Periksa data siswa terlebih dahulu.'
                )

            siswa_by_nisn[nisn] = item['siswa']

        # Validasi seluruh baris sebelum menyimpan apa pun.
        data_valid = []
        daftar_error = []
        nisn_dipakai = set()

        for nomor_baris, row in enumerate(
            ws.iter_rows(min_row=6, values_only=True),
            start=6
        ):
            if not row or not any(
                value not in (None, '')
                for value in row
            ):
                continue

            nisn = str(row[1] or '').strip()

            # Baris tanpa NISN dan tanpa nilai diabaikan.
            nilai_aspek = {}

            for index, kode in enumerate(kode_indikator, start=3):
                nilai = row[index] if index < len(row) else None

                if nilai in (None, ''):
                    continue

                nilai = str(nilai).strip().upper()

                if nilai not in PREDIKAT_KARAKTER:
                    daftar_error.append(
                        f'Baris {nomor_baris}: '
                        f'{kode} berisi predikat "{nilai}" yang tidak valid.'
                    )
                    continue

                nilai_aspek[kode] = nilai

            if not nisn and not nilai_aspek:
                continue

            if not nisn:
                daftar_error.append(
                    f'Baris {nomor_baris}: NISN belum diisi.'
                )
                continue

            if nisn in nisn_dipakai:
                daftar_error.append(
                    f'Baris {nomor_baris}: NISN {nisn} muncul lebih dari sekali.'
                )
                continue

            nisn_dipakai.add(nisn)

            siswa = siswa_by_nisn.get(nisn)

            if not siswa:
                daftar_error.append(
                    f'Baris {nomor_baris}: NISN {nisn} '
                    'tidak ditemukan pada kelas ini.'
                )
                continue

            # Baris tanpa indikator tidak mengubah data tersimpan.
            if not nilai_aspek:
                continue

            try:
                nilai_aspek, _ = _bersihkan_data_penilaian(
                    nilai_aspek,
                    {}
                )
            except ValueError as exc:
                daftar_error.append(
                    f'Baris {nomor_baris}: {str(exc)}'
                )
                continue

            # Keterangan dibuat ulang dari nilai indikator.
            catatan = generate_narasi_karakter(nilai_aspek)

            data_valid.append({
                'siswa_id': siswa.id,
                'nilai_aspek': nilai_aspek,
                'catatan': catatan
            })

        wb.close()

        if daftar_error:
            return jsonify({
                'success': False,
                'message': (
                    f'Ditemukan {len(daftar_error)} kesalahan. '
                    'Tidak ada nilai yang disimpan.'
                ),
                'errors': daftar_error[:50],
                'total_errors': len(daftar_error)
            }), 400

        if not data_valid:
            return jsonify({
                'success': False,
                'message': (
                    'Tidak ada nilai indikator yang dapat diimpor. '
                    'Pastikan file sudah diisi.'
                )
            }), 400

        # Simpan hanya setelah seluruh baris lolos validasi.
        jumlah_disimpan = 0

        try:
            for data in data_valid:
                _simpan_data_siswa(
                    siswa_id=data['siswa_id'],
                    kelas_id=kelas_id,
                    guru_id=user.guru_id,
                    tahun_pelajaran=tahun_aktif.kode,
                    nilai_aspek=data['nilai_aspek'],
                    catatan=data['catatan']
                )

                jumlah_disimpan += 1

            db.session.commit()

        except Exception:
            db.session.rollback()
            raise

        return jsonify({
            'success': True,
            'message': (
                f'Berhasil mengimpor {jumlah_disimpan} '
                'penilaian peserta didik.'
            ),
            'jumlah_disimpan': jumlah_disimpan
        })

    except ValueError as exc:
        return jsonify({
            'success': False,
            'message': str(exc)
        }), 400

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            'Gagal import penilaian karakter kelas %s',
            kelas_id
        )

        return jsonify({
            'success': False,
            'message': (
                'Terjadi kesalahan saat membaca atau menyimpan file Excel.'
            )
        }), 500

# =========================================================
# RUANG KERJA PENILAIAN
# =========================================================

@penilaian_karakter_bp.route('/kelas/<int:kelas_id>/ruang')
def ruang_penilaian(kelas_id):
    user, tahun_aktif = _guru_penilai_aktif()

    if not tahun_aktif:
        abort(403)

    tugas = _cek_penugasan(
        kelas_id, user.guru_id, tahun_aktif.kode
    )

    daftar_siswa = _ambil_daftar_siswa(
        kelas_id, tahun_aktif.kode
    )

    jumlah_total = len(daftar_siswa)
    jumlah_lengkap = sum(
        1 for item in daftar_siswa
        if item['status_kode'] == 'lengkap'
    )
    jumlah_draf = sum(
        1 for item in daftar_siswa
        if item['status_kode'] == 'belum_lengkap'
    )
    jumlah_belum = sum(
        1 for item in daftar_siswa
        if item['status_kode'] == 'belum'
    )

    return render_template(
        'karakter/form_penilaian_karakter.html',
        user=user,
        tahun_aktif=tahun_aktif,
        kelas=tugas.kelas,
        daftar_siswa=daftar_siswa,
        jumlah_total=jumlah_total,
        jumlah_ditetapkan=jumlah_lengkap,
        jumlah_draf=jumlah_draf,
        jumlah_belum=jumlah_belum,
        aspek_karakter=ASPEK_KARAKTER,
        predikat_karakter=PREDIKAT_KARAKTER,
        jumlah_indikator=_jumlah_indikator(),
        halaman_aktif=session.get('halaman_aktif', 'utama'),
        active_page='penilaian_karakter'
    )


# =========================================================
# SIMPAN SELURUH PENILAIAN KELAS
# =========================================================
@penilaian_karakter_bp.route(
    '/kelas/<int:kelas_id>/simpan-massal',
    methods=['POST']
)
def simpan_massal(kelas_id):
    user, tahun_aktif = _guru_penilai_aktif()

    if not tahun_aktif:
        abort(403)

    _cek_penugasan(
        kelas_id, user.guru_id, tahun_aktif.kode
    )

    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return jsonify({
            'success': False,
            'message': 'Data penilaian tidak valid.'
        }), 400

    daftar_data = payload.get('daftar_siswa', [])

    if not isinstance(daftar_data, list):
        return jsonify({
            'success': False,
            'message': 'Format daftar peserta didik tidak valid.'
        }), 400

    anggota_kelas = {
        row.siswa_id
        for row in RiwayatKelas.query.filter_by(
            kelas_id=kelas_id,
            tahun_pelajaran=tahun_aktif.kode
        ).all()
    }

    hasil = []
    jumlah_disimpan = 0
    jumlah_dihapus = 0
    jumlah_gagal = 0

    try:
        for data in daftar_data:
            if not isinstance(data, dict):
                jumlah_gagal += 1
                hasil.append({
                    'siswa_id': None,
                    'success': False,
                    'message': 'Format data peserta didik tidak valid.'
                })
                continue

            try:
                siswa_id = int(data.get('siswa_id'))
            except (TypeError, ValueError):
                jumlah_gagal += 1
                hasil.append({
                    'siswa_id': data.get('siswa_id'),
                    'success': False,
                    'message': 'Identitas peserta didik tidak valid.'
                })
                continue

            if siswa_id not in anggota_kelas:
                jumlah_gagal += 1
                hasil.append({
                    'siswa_id': siswa_id,
                    'success': False,
                    'message': 'Peserta didik bukan anggota kelas ini.'
                })
                continue

            try:
                catatan = {
                    'catatan_perkembangan': data.get(
                        'catatan_perkembangan', ''
                    ),
                    'kekuatan': data.get('kekuatan', ''),
                    'perlu_dikembangkan': data.get(
                        'perlu_dikembangkan', ''
                    ),
                    'rencana_tindak_lanjut': data.get(
                        'rencana_tindak_lanjut', ''
                    )
                }

                penilaian, kelengkapan, ada_record = _simpan_data_siswa(
                    siswa_id=siswa_id,
                    kelas_id=kelas_id,
                    guru_id=user.guru_id,
                    tahun_pelajaran=tahun_aktif.kode,
                    nilai_aspek=data.get('nilai_aspek', {}),
                    catatan=catatan
                )

                if ada_record:
                    jumlah_disimpan += 1
                else:
                    jumlah_dihapus += 1

                hasil.append({
                    'siswa_id': siswa_id,
                    'success': True,
                    'status': kelengkapan['status_kode'],
                    'status_kode': kelengkapan['status_kode'],
                    'status_label': kelengkapan['status_label'],
                    'jumlah_terisi': kelengkapan['jumlah_terisi'],
                    'jumlah_kosong': kelengkapan['jumlah_kosong'],
                    'persentase': kelengkapan['persentase'],
                    'indikator_kosong': kelengkapan['indikator_kosong'],
                    'has_record': ada_record
                })

            except ValueError as exc:
                jumlah_gagal += 1
                hasil.append({
                    'siswa_id': siswa_id,
                    'success': False,
                    'message': str(exc)
                })

        db.session.commit()

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            'Gagal menyimpan penilaian karakter massal kelas %s',
            kelas_id
        )

        return jsonify({
            'success': False,
            'message': (
                'Terjadi kesalahan saat menyimpan penilaian. '
                'Tidak ada perubahan yang disimpan.'
            )
        }), 500

    return jsonify({
        'success': True,
        'message': (
            f'{jumlah_disimpan} penilaian berhasil disimpan. '
            f'{jumlah_dihapus} data kosong dibersihkan. '
            f'{jumlah_gagal} data gagal disimpan.'
        ),
        'jumlah_disimpan': jumlah_disimpan,
        'jumlah_dihapus': jumlah_dihapus,
        'jumlah_gagal': jumlah_gagal,
        'hasil': hasil
    })

# =========================================================
# KOMPATIBILITAS URL LAMA
# =========================================================

@penilaian_karakter_bp.route(
    '/kelas/<int:kelas_id>/siswa/<int:siswa_id>',
    methods=['GET', 'POST']
)
def form_siswa(kelas_id, siswa_id):
    user, tahun_aktif = _guru_penilai_aktif()

    if not tahun_aktif:
        abort(403)

    _cek_penugasan(
        kelas_id, user.guru_id, tahun_aktif.kode
    )

    RiwayatKelas.query.filter_by(
        siswa_id=siswa_id,
        kelas_id=kelas_id,
        tahun_pelajaran=tahun_aktif.kode
    ).first_or_404()

    if request.method == 'GET':
        return redirect(url_for(
            'penilaian_karakter.ruang_penilaian',
            kelas_id=kelas_id,
            siswa_id=siswa_id
        ))

    nilai_aspek, catatan = _ambil_data_form(request.form)

    try:
        _simpan_data_siswa(
            siswa_id=siswa_id,
            kelas_id=kelas_id,
            guru_id=user.guru_id,
            tahun_pelajaran=tahun_aktif.kode,
            nilai_aspek=nilai_aspek,
            catatan=catatan
        )

        db.session.commit()
        flash('Penilaian berhasil disimpan.', 'success')

    except ValueError as exc:
        db.session.rollback()
        flash(str(exc), 'danger')

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            'Gagal menyimpan penilaian karakter siswa %s',
            siswa_id
        )
        flash('Gagal menyimpan penilaian.', 'danger')

    return redirect(url_for(
        'penilaian_karakter.ruang_penilaian',
        kelas_id=kelas_id,
        siswa_id=siswa_id
    ))
