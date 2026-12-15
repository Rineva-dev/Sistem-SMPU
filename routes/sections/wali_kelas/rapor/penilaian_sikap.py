from io import BytesIO

from openpyxl import Workbook, load_workbook
from openpyxl.styles import (
    Font, PatternFill, Border, Side, Alignment, Protection
)
from openpyxl.worksheet.protection import SheetProtection
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter
from openpyxl.comments import Comment
import json
from datetime import datetime

from flask import (
    Blueprint, render_template, request, session,
    redirect, url_for, jsonify, abort
)

from models import (
    db, User, Guru, Kelas, TahunPelajaran,
    RiwayatKelas, Siswa, PenilaianSikapRapor
)

from routes.sections.wali_kelas.rapor_wali import get_base_tahun


penilaian_sikap_bp = Blueprint(
    'penilaian_sikap',
    __name__,
    url_prefix='/wali-kelas/penilaian-sikap'
)


# =========================================================
# KONFIGURASI INDIKATOR
# =========================================================

INDIKATOR_SPIRITUAL = {
    'ketaatan_beribadah': 'Ketaatan menjalankan ibadah sesuai agama dan kepercayaan',
    'berdoa': 'Membiasakan berdoa sebelum dan sesudah kegiatan',
    'bersyukur': 'Menunjukkan rasa syukur',
    'toleransi': 'Menghormati orang lain '
}

INDIKATOR_SOSIAL = {
    'jujur': 'Menunjukkan perilaku jujur',
    'disiplin': 'Menunjukkan sikap disiplin',
    'tanggung_jawab': 'Melaksanakan tanggung jawab',
    'peduli': 'Menunjukkan kepedulian dan sikap suka menolong',
    'santun': 'Bersikap santun dalam berinteraksi',
    'percaya_diri': 'Menunjukkan rasa percaya diri',
    'gotong_royong': 'Bekerja sama dan bergotong royong',
    'menghargai_perbedaan': 'Menghargai perbedaan'
}

PREDIKAT = {
    'MB': 'Mulai Berkembang',
    'SB': 'Sedang Berkembang',
    'BSH': 'Berkembang Sesuai Harapan',
    'SAB': 'Sangat Berkembang'
}

KODE_PREDIKAT = tuple(PREDIKAT.keys())


# =========================================================
# HELPER
# =========================================================

def parse_json(nilai, default=None):
    if default is None:
        default = {}

    if not nilai:
        return default

    try:
        hasil = json.loads(nilai)
        return hasil if isinstance(hasil, dict) else default
    except (TypeError, ValueError):
        return default


def konteks_penilaian(kelas_id):
    """
    Memastikan pengguna adalah Wali Kelas dari kelas yang diminta,
    berada pada mode sekolah, dan menggunakan tahun pelajaran aktif.
    """

    if not session.get('logged_in'):
        return None

    if session.get('sistem_mode') != 'sekolah':
        return None

    user_id = session.get('user_id')
    if not user_id:
        return None

    user = User.query.get(user_id)
    if not user or not user.guru_id:
        return None

    guru = Guru.query.get(user.guru_id)
    if not guru:
        return None

    tp = TahunPelajaran.query.filter_by(aktif=True).first()
    if not tp:
        return None

    tahun_dasar = get_base_tahun(tp.kode)

    kelas = Kelas.query.filter_by(
        id=kelas_id,
        wali_kelas_id=guru.id,
        tahun_pelajaran=tahun_dasar
    ).first()

    if not kelas:
        return None

    riwayat = RiwayatKelas.query.filter_by(
        kelas_id=kelas.id,
        tahun_pelajaran=tp.kode
    ).all()

    daftar_siswa = []

    for item in riwayat:
        siswa = Siswa.query.get(item.siswa_id)
        if siswa:
            daftar_siswa.append(siswa)

    daftar_siswa.sort(
        key=lambda siswa: (
            getattr(siswa, 'nama', '') or ''
        ).lower()
    )

    return {
        'user': user,
        'guru': guru,
        'tp': tp,
        'kelas': kelas,
        'daftar_siswa': daftar_siswa
    }

# =========================================================
# DATA REKAPITULASI
# =========================================================
def ambil_data_rekap_sikap(konteks):
    tp = konteks['tp']
    kelas = konteks['kelas']
    daftar_siswa = konteks['daftar_siswa']

    records = PenilaianSikapRapor.query.filter_by(
        kelas_id=kelas.id,
        tahun_pelajaran=tp.kode
    ).all()

    record_map = {
        record.siswa_id: record
        for record in records
    }

    rekap_siswa = []

    total_sudah_spiritual = 0
    total_sudah_sosial = 0

    for nomor, siswa in enumerate(daftar_siswa, start=1):
        record = record_map.get(siswa.id)

        spiritual = parse_json(record.spiritual) if record else {}
        sosial = parse_json(record.sosial) if record else {}

        kesimpulan_spiritual = (
            record.kesimpulan_spiritual or ''
            if record else ''
        )
        kesimpulan_sosial = (
            record.kesimpulan_sosial or ''
            if record else ''
        )

        # Status dihitung secara terpisah untuk setiap jenis.
        sudah_spiritual = (
            validasi_indikator(spiritual, INDIKATOR_SPIRITUAL)
            and kesimpulan_spiritual in KODE_PREDIKAT
        )

        sudah_sosial = (
            validasi_indikator(sosial, INDIKATOR_SOSIAL)
            and kesimpulan_sosial in KODE_PREDIKAT
        )

        if sudah_spiritual:
            total_sudah_spiritual += 1

        if sudah_sosial:
            total_sudah_sosial += 1

        rekap_siswa.append({
            'nomor': nomor,
            'siswa': siswa,

            'status_spiritual': (
                'sudah' if sudah_spiritual else 'belum'
            ),
            'status_sosial': (
                'sudah' if sudah_sosial else 'belum'
            ),

            'kesimpulan_spiritual': (
                kesimpulan_spiritual or None
            ),
            'deskripsi_spiritual': (
                record.deskripsi_spiritual or ''
                if record else ''
            ),

            'kesimpulan_sosial': (
                kesimpulan_sosial or None
            ),
            'deskripsi_sosial': (
                record.deskripsi_sosial or ''
                if record else ''
            )
        })

    total_siswa = len(rekap_siswa)

    return {
        'rekap_siswa': rekap_siswa,
        'total_siswa': total_siswa,

        'total_sudah_spiritual': total_sudah_spiritual,
        'total_belum_spiritual': (
            total_siswa - total_sudah_spiritual
        ),

        'total_sudah_sosial': total_sudah_sosial,
        'total_belum_sosial': (
            total_siswa - total_sudah_sosial
        )
    }

def rekomendasi_kesimpulan(indikator):
    """
    Mengambil kategori yang paling banyak dipilih.
    Jika jumlah tertinggi seri, hasilnya None agar Wali Kelas
    menentukan kesimpulan akhir secara manual.
    """

    if not isinstance(indikator, dict):
        return None

    jumlah = {
        kode: 0 for kode in KODE_PREDIKAT
    }

    for nilai in indikator.values():
        if nilai in jumlah:
            jumlah[nilai] += 1

    total = sum(jumlah.values())
    if total == 0:
        return None

    nilai_tertinggi = max(jumlah.values())

    if nilai_tertinggi == 0:
        return None

    kandidat = [
        kode
        for kode, jumlah_nilai in jumlah.items()
        if jumlah_nilai == nilai_tertinggi
    ]

    return kandidat[0] if len(kandidat) == 1 else None


def buat_deskripsi(indikator, catatan='', jenis='sosial', kesimpulan=''):
    """
    Menyusun narasi penilaian sikap secara terpadu.
    Capaian positif dan aspek pengembangan dirangkai menjadi
    paragraf yang alami, ringkas, dan tidak mengulang indikator.
    """

    konfigurasi = {
        'spiritual': {
            'nama': 'sikap spiritual',
            'indikator': INDIKATOR_SPIRITUAL,
            'frasa': {
                'ketaatan_beribadah': 'ketaatan menjalankan ibadah sesuai agama dan kepercayaan',
                'berdoa': 'kebiasaan berdoa sebelum dan sesudah kegiatan',
                'bersyukur': 'pembiasaan bersyukur',
                'toleransi': 'sikap menghormati orang lain'
            }
        },
        'sosial': {
            'nama': 'sikap sosial',
            'indikator': INDIKATOR_SOSIAL,
            'frasa': {
                'jujur': 'perilaku jujur',
                'disiplin': 'kedisiplinan',
                'tanggung_jawab': 'tanggung jawab dalam melaksanakan tugas',
                'peduli': 'kepedulian dan kesediaan membantu orang lain',
                'santun': 'kesantunan dalam berinteraksi',
                'percaya_diri': 'rasa percaya diri',
                'gotong_royong': 'kemampuan bekerja sama dan bergotong royong',
                'menghargai_perbedaan': 'sikap menghargai perbedaan'
            }
        }
    }

    if jenis not in konfigurasi:
        return ''

    if not isinstance(indikator, dict):
        indikator = {}

    pengaturan = konfigurasi[jenis]
    daftar_indikator = pengaturan['indikator']
    frasa_indikator = pengaturan['frasa']
    nama_aspek = pengaturan['nama']

    kelompok = {
        'positif': [],
        'pengembangan': []
    }

    for kode in daftar_indikator:
        nilai = indikator.get(kode)
        frasa = frasa_indikator.get(kode)

        if not frasa:
            continue

        if nilai in ('SAB', 'BSH'):
            kelompok['positif'].append(frasa)

        elif nilai in ('SB', 'MB'):
            kelompok['pengembangan'].append(frasa)

    def gabungkan(daftar):
        daftar = [item.strip() for item in daftar if item and item.strip()]

        if not daftar:
            return ''

        if len(daftar) == 1:
            return daftar[0]

        if len(daftar) == 2:
            return f'{daftar[0]} dan {daftar[1]}'

        return ', '.join(daftar[:-1]) + ', dan ' + daftar[-1]

    pembuka = {
        'SAB': (
            f'Peserta didik menunjukkan perkembangan {nama_aspek} '
            f'yang sangat baik.'
        ),
        'BSH': (
            f'Peserta didik telah menunjukkan perkembangan '
            f'{nama_aspek} sesuai harapan.'
        ),
        'SB': (
            f'Peserta didik sedang mengembangkan '
            f'{nama_aspek} secara bertahap.'
        ),
        'MB': (
            f'Peserta didik mulai menunjukkan perkembangan '
            f'{nama_aspek}.'
        )
    }

    if kesimpulan not in KODE_PREDIKAT:
        kesimpulan = rekomendasi_kesimpulan(indikator)

    kalimat = []

    if kesimpulan in pembuka:
        kalimat.append(pembuka[kesimpulan])

    capaian = gabungkan(kelompok['positif'])

    if capaian:
        kalimat.append(
            f'Capaian positif terlihat pada {capaian}.'
        )

    pengembangan = gabungkan(kelompok['pengembangan'])

    if pengembangan:
        kalimat.append(
            f'Sementara itu, {pengembangan} masih perlu '
            f'dikembangkan melalui pembiasaan dan pendampingan '
            f'secara berkelanjutan.'
        )

    hasil = ' '.join(kalimat)

    catatan = (catatan or '').strip()

    if catatan:
        if hasil and catatan[0].islower():
            catatan = catatan[0].upper() + catatan[1:]

        if hasil and hasil[-1] not in '.!?':
            hasil += '.'

        hasil = f'{hasil} {catatan}' if hasil else catatan

    return hasil.strip()


def validasi_indikator(data, konfigurasi):
    if not isinstance(data, dict):
        return False

    for kode in konfigurasi:
        if data.get(kode) not in KODE_PREDIKAT:
            return False

    return True


def validasi_deskripsi(nilai):
    nilai = str(nilai or '').strip()

    if len(nilai) > 2000:
        return None

    return nilai


# =========================================================
# IMPORT PENILAIAN SIKAP - EXCEL
# =========================================================

WARNA_EMERALD = '087653'
WARNA_EMERALD_GELAP = '075B40'
WARNA_CHAMPAGNE = 'D8C39A'
WARNA_PUTIH = 'FFFFFF'
WARNA_ABU = 'F2F5F3'
WARNA_GARIS = 'DCE5DF'


def normalisasi_teks(nilai):
    if nilai is None:
        return ''
    return str(nilai).strip()


def nama_kelas_excel(kelas):
    return (
        getattr(kelas, 'nama_kelas', None)
        or getattr(kelas, 'nama', None)
        or str(kelas.id)
    )


def semester_excel(tp):
    kode = normalisasi_teks(tp.kode)
    bagian = kode.rsplit('-', 1)

    if len(bagian) == 2:
        return 'Ganjil' if bagian[-1] == '1' else 'Genap'

    return '-'

def buat_formula_deskripsi(jenis, nomor_baris, indikator):
    """
    Membuat formula Excel untuk menghasilkan deskripsi otomatis
    berdasarkan indikator dan kesimpulan.

    Kompatibel dengan Excel versi lama:
    - Tidak menggunakan TEXTJOIN.
    - Tidak menggunakan implicit intersection (@).
    - Hanya menggunakan IF, OR, dan penggabungan teks (&).
    """

    konfigurasi = {
        'spiritual': {
            'nama': 'sikap spiritual',
            'frasa': {
                'ketaatan_beribadah': 'ketaatan menjalankan ibadah sesuai agama dan kepercayaan',
                'berdoa': 'kebiasaan berdoa sebelum dan sesudah kegiatan',
                'bersyukur': 'pembiasaan bersyukur',
                'toleransi': 'sikap menghormati orang lain'
            }
        },
        'sosial': {
            'nama': 'sikap sosial',
            'frasa': {
                'jujur': 'perilaku jujur',
                'disiplin': 'kedisiplinan',
                'tanggung_jawab': 'tanggung jawab dalam melaksanakan tugas',
                'peduli': 'kepedulian dan kesediaan membantu orang lain',
                'santun': 'kesantunan dalam berinteraksi',
                'percaya_diri': 'rasa percaya diri',
                'gotong_royong': 'kemampuan bekerja sama dan bergotong royong',
                'menghargai_perbedaan': 'sikap menghargai perbedaan'
            }
        }
    }

    if jenis not in konfigurasi:
        raise ValueError(f'Jenis penilaian tidak dikenal: {jenis}')

    pengaturan = konfigurasi[jenis]
    nama_aspek = pengaturan['nama']

    kolom_awal = 4
    kolom_kesimpulan = kolom_awal + len(indikator)

    ref_kesimpulan = (
        f'{get_column_letter(kolom_kesimpulan)}{nomor_baris}'
    )

    referensi_kosong = []
    kondisi_positif = []
    kondisi_pengembangan = []

    bagian_positif = []
    bagian_pengembangan = []

    for indeks, kode in enumerate(indikator):
        kolom = get_column_letter(kolom_awal + indeks)
        sel = f'{kolom}{nomor_baris}'
        frasa = pengaturan['frasa'][kode]

        referensi_kosong.append(f'{sel}=""')

        kondisi_baik = f'OR({sel}="SAB",{sel}="BSH")'
        kondisi_perlu = f'OR({sel}="SB",{sel}="MB")'

        # Capaian positif
        bagian_positif.append(
            (kondisi_baik, frasa)
        )

        # Aspek yang masih perlu dikembangkan
        bagian_pengembangan.append(
            (kondisi_perlu, frasa)
        )

    referensi_kosong.append(f'{ref_kesimpulan}=""')

    def gabungkan_frasa(daftar):
        """
        Menggabungkan frasa tanpa TEXTJOIN.
        Pemisah koma hanya muncul jika ada frasa sebelumnya.
        """

        hasil = []

        kondisi_sebelumnya = []

        for kondisi, frasa in daftar:
            if kondisi_sebelumnya:
                pemisah = (
                    f'IF(OR({",".join(kondisi_sebelumnya)}),'
                    f'", ","")'
                )
            else:
                pemisah = '""'

            hasil.append(
                f'IF({kondisi},'
                f'{pemisah}&"{frasa}","")'
            )

            kondisi_sebelumnya.append(kondisi)

        return '&'.join(hasil)

    formula_positif = gabungkan_frasa(bagian_positif)
    formula_pengembangan = gabungkan_frasa(
        bagian_pengembangan
    )

    pembuka = (
        f'IF({ref_kesimpulan}="SAB",'
        f'"Peserta didik menunjukkan perkembangan {nama_aspek} yang sangat baik.",'
        f'IF({ref_kesimpulan}="BSH",'
        f'"Peserta didik telah menunjukkan perkembangan {nama_aspek} sesuai harapan.",'
        f'IF({ref_kesimpulan}="SB",'
        f'"Peserta didik sedang mengembangkan {nama_aspek} secara bertahap.",'
        f'IF({ref_kesimpulan}="MB",'
        f'"Peserta didik mulai menunjukkan perkembangan {nama_aspek}.",""))))'
    )

    formula = (
        f'=IF(OR({",".join(referensi_kosong)}),"",'
        f'{pembuka}'
        f'&IF({formula_positif}<>"",'
        f'" Capaian positif terlihat pada "&{formula_positif}&".","")'
        f'&IF({formula_pengembangan}<>"",'
        f'" Sementara itu, "&{formula_pengembangan}'
        f'&" masih perlu dikembangkan melalui pembiasaan dan pendampingan secara berkelanjutan.",""))'
    )

    return formula

def buat_formula_kesimpulan(nomor_baris, indikator):
    """
    Membuat kesimpulan otomatis berdasarkan predikat terbanyak.
    Jika jumlah predikat tertinggi seri, hasilnya kosong.
    """

    kolom_awal = 4
    kolom_akhir = kolom_awal + len(indikator) - 1

    rentang = (
        f'{get_column_letter(kolom_awal)}{nomor_baris}:'
        f'{get_column_letter(kolom_akhir)}{nomor_baris}'
    )

    jumlah = {
        kode: f'COUNTIF({rentang},"{kode}")'
        for kode in KODE_PREDIKAT
    }

    kondisi = []

    for kode in KODE_PREDIKAT:
        pembanding = [
            f'{jumlah[kode]}>{jumlah[kode_lain]}'
            for kode_lain in KODE_PREDIKAT
            if kode_lain != kode
        ]

        kondisi.append(
            f'IF(AND({",".join(pembanding)}),"{kode}",'
        )

    formula = (
        f'=IF(COUNTA({rentang})<>{len(indikator)},"",'
        + ''.join(kondisi)
        + '""' + ')' * len(KODE_PREDIKAT)
        + ')'
    )

    return formula

def buat_template_import(konteks, jenis):

    kelas = konteks['kelas']
    tp = konteks['tp']
    daftar_siswa = konteks['daftar_siswa']

    if jenis == 'spiritual':
        indikator = INDIKATOR_SPIRITUAL
        judul_jenis = 'SPIRITUAL'
    else:
        indikator = INDIKATOR_SOSIAL
        judul_jenis = 'SOSIAL'

    wb = Workbook()

    ws = wb.active
    ws.title = 'Import Penilaian'

    petunjuk = wb.create_sheet('Petunjuk')

    jumlah_indikator = len(indikator)

    kolom_kesimpulan = 4 + jumlah_indikator
    kolom_deskripsi = kolom_kesimpulan + 1
    kolom_id = kolom_deskripsi + 1

    kolom_terakhir = kolom_deskripsi

        # -----------------------------------------------------
    # AMBIL PENILAIAN YANG SUDAH TERSIMPAN
    # -----------------------------------------------------

    records_lama = PenilaianSikapRapor.query.filter_by(
        kelas_id=kelas.id,
        tahun_pelajaran=tp.kode
    ).all()

    record_map = {
        record.siswa_id: record
        for record in records_lama
    }

    # -----------------------------------------------------
    # JUDUL DAN IDENTITAS
    # -----------------------------------------------------

    ws.merge_cells(
        start_row=1,
        start_column=1,
        end_row=1,
        end_column=kolom_terakhir
    )

    judul = ws.cell(1, 1, 'IMPORT PENILAIAN SIKAP')
    judul.fill = PatternFill('solid', fgColor=WARNA_EMERALD_GELAP)
    judul.font = Font(
        name='Arial',
        size=16,
        bold=True,
        color=WARNA_PUTIH
    )
    judul.alignment = Alignment(
        horizontal='center',
        vertical='center'
    )

    ws.row_dimensions[1].height = 34

    identitas = [
        ('Jenis Penilaian', judul_jenis),
        ('Kelas', nama_kelas_excel(kelas)),
        ('Tahun Pelajaran', tp.kode),
        ('Semester', semester_excel(tp))
    ]

    for nomor, (label, nilai) in enumerate(identitas, start=2):

        ws.cell(nomor, 1, label)
        ws.cell(nomor, 1).font = Font(bold=True, color=WARNA_EMERALD_GELAP)

        ws.cell(nomor, 2, nilai)
        ws.cell(nomor, 2).font = Font(bold=True)
        ws.cell(nomor, 2).fill = PatternFill(
            'solid',
            fgColor=WARNA_ABU
        )

    # -----------------------------------------------------
    # HEADER TABEL
    # -----------------------------------------------------

    baris_header = 7

    headers = ['No', 'NISN', 'Nama']
    headers.extend(indikator.values())
    headers.extend(['Kesimpulan', 'Deskripsi'])

    for nomor, header in enumerate(headers, start=1):

        cell = ws.cell(baris_header, nomor, header)

        cell.fill = PatternFill(
            'solid',
            fgColor=WARNA_EMERALD
        )

        cell.font = Font(
            bold=True,
            color=WARNA_PUTIH,
            size=10
        )

        cell.alignment = Alignment(
            horizontal='center',
            vertical='center',
            wrap_text=True
        )

        cell.border = Border(
            bottom=Side(style='medium', color=WARNA_CHAMPAGNE)
        )

    ws.row_dimensions[baris_header].height = 42

    # -----------------------------------------------------
    # DATA SISWA DAN NILAI YANG SUDAH TERSIMPAN
    # -----------------------------------------------------

    baris_awal = 8

    for nomor, siswa in enumerate(daftar_siswa, start=1):

        baris = baris_awal + nomor - 1

        nisn = normalisasi_teks(
            getattr(siswa, 'nisn', '')
        )

        nama = normalisasi_teks(
            getattr(siswa, 'nama', '')
        )

        record = record_map.get(siswa.id)

        # Ambil nilai sesuai jenis template.
        if record:
            if jenis == 'spiritual':
                indikator_lama = parse_json(record.spiritual)
                kesimpulan_lama = record.kesimpulan_spiritual or ''
                deskripsi_lama = record.deskripsi_spiritual or ''
            else:
                indikator_lama = parse_json(record.sosial)
                kesimpulan_lama = record.kesimpulan_sosial or ''
                deskripsi_lama = record.deskripsi_sosial or ''
        else:
            indikator_lama = {}
            kesimpulan_lama = ''
            deskripsi_lama = ''

        # Identitas siswa
        ws.cell(baris, 1, nomor)
        ws.cell(baris, 2, nisn)
        ws.cell(baris, 3, nama)

        ws.cell(baris, 2).number_format = '@'

        # Kolom No, NISN, Nama dikunci.
        for kolom in range(1, 4):

            cell = ws.cell(baris, kolom)

            cell.fill = PatternFill(
                'solid',
                fgColor='EDF3EF'
            )

            cell.protection = Protection(
                locked=False,
                hidden=False
            )

        # Kolom indikator diisi dengan nilai lama.
        for indeks, kode in enumerate(indikator):

            kolom = 4 + indeks
            nilai = indikator_lama.get(kode, '')

            cell = ws.cell(
                baris,
                kolom,
                nilai
            )

            cell.alignment = Alignment(
                horizontal='center',
                vertical='center'
            )

            cell.protection = Protection(
                locked=False,
                hidden=False
            )

            cell.fill = PatternFill(
                'solid',
                fgColor='FFFDF7'
            )

        # Kolom kesimpulan diisi dengan nilai lama.
        # -------------------------------------------------
        # KESIMPULAN OTOMATIS
        # -------------------------------------------------

        formula_kesimpulan = buat_formula_kesimpulan(
            nomor_baris=baris,
            indikator=indikator
        )

        sel_kesimpulan = ws.cell(
            baris,
            kolom_kesimpulan,
            formula_kesimpulan
        )

        sel_kesimpulan.alignment = Alignment(
            horizontal='center',
            vertical='center'
        )

        sel_kesimpulan.fill = PatternFill(
            'solid',
            fgColor='E8F2EC'
        )

        # Kesimpulan dikunci agar formula tidak terhapus.
        sel_kesimpulan.protection = Protection(
            locked=False,
            hidden=False
        )

        # -------------------------------------------------
        # DESKRIPSI OTOMATIS
        # -------------------------------------------------

        formula_deskripsi = buat_formula_deskripsi(
            jenis=jenis,
            nomor_baris=baris,
            indikator=indikator
        )

        sel_deskripsi = ws.cell(
            baris,
            kolom_deskripsi,
            formula_deskripsi
        )

        sel_deskripsi.alignment = Alignment(
            vertical='top',
            wrap_text=True
        )

        sel_deskripsi.fill = PatternFill(
            'solid',
            fgColor='F7FAF8'
        )

        # Deskripsi tetap bisa diedit manual.
        sel_deskripsi.protection = Protection(
            locked=False,
            hidden=False
        )


        # ID siswa tersembunyi untuk pencocokan database.
        sel_id = ws.cell(
            baris,
            kolom_id,
            siswa.id
        )

        sel_id.protection = (
            sel_id.protection.copy(locked=True)
        )

        ws.row_dimensions[baris].height = 65

        if nomor % 2 == 0:
            for kolom in range(1, kolom_terakhir + 1):
                if kolom not in range(4, kolom_deskripsi + 1):
                    ws.cell(baris, kolom).fill = PatternFill(
                        'solid',
                        fgColor=WARNA_ABU
                    )


    # -----------------------------------------------------
    # DROPDOWN PREDIKAT
    # -----------------------------------------------------

    pilihan_predikat = '"MB,SB,BSH,SAB"'

    validasi = DataValidation(
        type='list',
        formula1=pilihan_predikat,
        allow_blank=True
    )

    validasi.error = (
        'Pilih predikat melalui daftar pilihan yang tersedia.'
    )
    validasi.errorTitle = 'Predikat tidak valid'
    validasi.prompt = 'Pilih MB, SB, BSH, atau SAB.'
    validasi.promptTitle = 'Pilih Predikat'

    ws.add_data_validation(validasi)

    if daftar_siswa:
        baris_akhir = baris_awal + len(daftar_siswa) - 1

        for kolom in range(4, kolom_kesimpulan + 1):
            huruf = get_column_letter(kolom)

            validasi.add(
                f'{huruf}{baris_awal}:{huruf}{baris_akhir}'
            )

    # -----------------------------------------------------
    # FORMAT TABEL
    # -----------------------------------------------------

    ws.column_dimensions['A'].width = 7
    ws.column_dimensions['B'].width = 18
    ws.column_dimensions['C'].width = 28

    for kolom in range(4, kolom_kesimpulan + 1):
        ws.column_dimensions[get_column_letter(kolom)].width = 22

    ws.column_dimensions[
        get_column_letter(kolom_deskripsi)
    ].width = 65

    ws.column_dimensions[
        get_column_letter(kolom_id)
    ].hidden = True

    ws.freeze_panes = 'D8'

    ws.auto_filter.ref = (
        f'A7:{get_column_letter(kolom_deskripsi)}'
        f'{baris_awal + len(daftar_siswa) - 1}'
        if daftar_siswa else
        f'A7:{get_column_letter(kolom_deskripsi)}7'
    )

    ws.sheet_view.showGridLines = False

    # -----------------------------------------------------
    # PROTEKSI SHEET
    # -----------------------------------------------------
    ws.protection = SheetProtection(
        sheet=True,
        objects=True,
        scenarios=True,
        selectLockedCells=False,
        selectUnlockedCells=False,
        autoFilter=False,
        sort=False
    )

    # -----------------------------------------------------
    # SHEET PETUNJUK
    # -----------------------------------------------------

    petunjuk.sheet_view.showGridLines = False
    petunjuk.column_dimensions['A'].width = 25
    petunjuk.column_dimensions['B'].width = 95

    petunjuk.merge_cells('A1:B1')
    petunjuk['A1'] = 'PETUNJUK PENGISIAN PENILAIAN SIKAP'

    petunjuk['A1'].fill = PatternFill(
        'solid',
        fgColor=WARNA_EMERALD_GELAP
    )

    petunjuk['A1'].font = Font(
        size=15,
        bold=True,
        color=WARNA_PUTIH
    )

    petunjuk['A1'].alignment = Alignment(
        horizontal='center',
        vertical='center'
    )

    petunjuk.row_dimensions[1].height = 35

    isi_petunjuk = [
        ('JENIS PENILAIAN', judul_jenis),
        ('MB', 'Mulai Berkembang'),
        ('SB', 'Sedang Berkembang'),
        ('BSH', 'Berkembang Sesuai Harapan'),
        ('SAB', 'Sangat Berkembang'),
        ('', ''),
        ('CARA PENGISIAN', 'Pilih predikat pada setiap kolom indikator melalui dropdown.'),
        ('KESIMPULAN', 'Pilih satu predikat yang menggambarkan perkembangan sikap peserta didik secara keseluruhan.'),
        (
            'DESKRIPSI',
            'Deskripsi dibuat otomatis setelah seluruh indikator dan kesimpulan diisi. Jika diperlukan, deskripsi dapat diedit secara manual.'
        ),
        ('IDENTITAS', 'Jangan mengubah nomor, NISN, nama, maupun identitas kelas.'),
        ('BARIS SISWA', 'Jangan menghapus, menambah, atau menukar baris peserta didik.'),
        ('PENYIMPANAN', 'Simpan file dalam format Excel Workbook (.xlsx).'),
        ('PENGUNGGAHAN', 'Unggah kembali file melalui halaman Rekapitulasi Penilaian Sikap.'),
        ('STATUS', 'Data hasil import akan langsung ditetapkan dan dapat diperbarui melalui pengisian maupun import ulang.')
    ]

    for nomor, (label, keterangan) in enumerate(isi_petunjuk, start=3):

        petunjuk.cell(nomor, 1, label)
        petunjuk.cell(nomor, 2, keterangan)

        petunjuk.cell(nomor, 1).font = Font(
            bold=True,
            color=WARNA_EMERALD_GELAP
        )

        petunjuk.cell(nomor, 2).alignment = Alignment(
            vertical='top',
            wrap_text=True
        )

        petunjuk.cell(nomor, 1).fill = PatternFill(
            'solid',
            fgColor=WARNA_ABU
        )

        petunjuk.row_dimensions[nomor].height = 32

    petunjuk.freeze_panes = 'A3'

    # Minta Excel menghitung ulang formula ketika file dibuka.
    try:
        wb.calculation.fullCalcOnLoad = True
        wb.calculation.forceFullCalc = True
        wb.calculation.calcMode = 'auto'
    except AttributeError:
        pass

    output = BytesIO()
    wb.save(output)
    output.seek(0)

    return output

def baca_file_import(file_bytes, konteks, jenis):

    if jenis == 'spiritual':
        indikator_konfigurasi = INDIKATOR_SPIRITUAL
        nama_jenis = 'SPIRITUAL'
    elif jenis == 'sosial':
        indikator_konfigurasi = INDIKATOR_SOSIAL
        nama_jenis = 'SOSIAL'
    else:
        raise ValueError('Jenis penilaian tidak valid.')

    wb = load_workbook(
        BytesIO(file_bytes),
        data_only=True
    )

    if 'Import Penilaian' not in wb.sheetnames:
        raise ValueError('Sheet Import Penilaian tidak ditemukan.')

    ws = wb['Import Penilaian']

    # Validasi identitas template
    if normalisasi_teks(ws['B2'].value).upper() != nama_jenis:
        raise ValueError('Jenis penilaian pada file tidak sesuai.')

    if normalisasi_teks(ws['B3'].value) != nama_kelas_excel(konteks['kelas']):
        raise ValueError('Kelas pada file tidak sesuai.')

    if normalisasi_teks(ws['B4'].value) != normalisasi_teks(konteks['tp'].kode):
        raise ValueError('Tahun pelajaran pada file tidak sesuai.')

    if normalisasi_teks(ws['B5'].value) != semester_excel(konteks['tp']):
        raise ValueError('Semester pada file tidak sesuai.')

    # -------------------------------------------------
    # VALIDASI HEADER TEMPLATE
    # -------------------------------------------------

    header_diharapkan = [
        'No',
        'NISN',
        'Nama',
        *indikator_konfigurasi.values(),
        'Kesimpulan',
        'Deskripsi'
    ]

    def normalisasi_header(nilai):
        return ' '.join(
            normalisasi_teks(nilai)
            .replace('\n', ' ')
            .replace('\r', ' ')
            .split()
        ).casefold()

    header_aktual = [
        normalisasi_header(
            ws.cell(7, kolom).value
        )
        for kolom in range(1, len(header_diharapkan) + 1)
    ]

    header_target = [
        normalisasi_header(judul)
        for judul in header_diharapkan
    ]

    if header_aktual != header_target:
        perbedaan = []

        for indeks, (aktual, target) in enumerate(
            zip(header_aktual, header_target),
            start=1
        ):
            if aktual != target:
                perbedaan.append(
                    f'Kolom {indeks}: seharusnya '
                    f'"{header_diharapkan[indeks - 1]}", '
                    f'tetapi ditemukan '
                    f'"{ws.cell(7, indeks).value}".'
                )

        raise ValueError(
            'Struktur kolom template tidak sesuai. '
            + ' '.join(perbedaan)
        )

    kolom_awal = 4
    kolom_kesimpulan = kolom_awal + len(indikator_konfigurasi)
    kolom_deskripsi = kolom_kesimpulan + 1
    kolom_id = kolom_deskripsi + 1

    siswa_map = {
        int(siswa.id): siswa
        for siswa in konteks['daftar_siswa']
    }

    siswa_ditemukan = set()
    rows = []
    errors = []

    for nomor_baris in range(8, ws.max_row + 1):

        siswa_id_raw = ws.cell(nomor_baris, kolom_id).value

        nilai_baris = [
            ws.cell(nomor_baris, kolom).value
            for kolom in range(1, kolom_deskripsi + 1)
        ]

        # Lewati baris yang benar-benar kosong
        if siswa_id_raw is None and not any(
            nilai is not None for nilai in nilai_baris
        ):
            continue

        try:
            siswa_id = int(siswa_id_raw)
        except (TypeError, ValueError):
            errors.append(
                f'Baris {nomor_baris}: identitas siswa tidak valid.'
            )
            continue

        if siswa_id not in siswa_map:
            errors.append(
                f'Baris {nomor_baris}: siswa tidak terdaftar di kelas ini.'
            )
            continue

        if siswa_id in siswa_ditemukan:
            errors.append(
                f'Baris {nomor_baris}: siswa tercantum lebih dari satu kali.'
            )
            continue

        siswa_ditemukan.add(siswa_id)

        siswa = siswa_map[siswa_id]

        nisn_file = normalisasi_teks(
            ws.cell(nomor_baris, 2).value
        )

        nama_file = normalisasi_teks(
            ws.cell(nomor_baris, 3).value
        )

        nisn_database = normalisasi_teks(
            getattr(siswa, 'nisn', '')
        )

        nama_database = normalisasi_teks(
            getattr(siswa, 'nama', '')
        )

        if nisn_file != nisn_database or nama_file != nama_database:
            errors.append(
                f'Baris {nomor_baris}: NISN atau nama siswa berubah.'
            )
            continue

        nilai_indikator = {}

        for indeks, kode in enumerate(indikator_konfigurasi):
            kolom = kolom_awal + indeks

            nilai = normalisasi_teks(
                ws.cell(nomor_baris, kolom).value
            ).upper()

            nilai_indikator[kode] = nilai

            if nilai not in KODE_PREDIKAT:
                errors.append(
                    f'Baris {nomor_baris}: indikator '
                    f'"{list(indikator_konfigurasi.values())[indeks]}" '
                    f'belum diisi atau predikat tidak valid.'
                )

        # -------------------------------------------------
        # BACA KESIMPULAN
        # -------------------------------------------------
        kesimpulan = normalisasi_teks(
            ws.cell(nomor_baris, kolom_kesimpulan).value
        ).upper()

        indikator_lengkap = validasi_indikator(
            nilai_indikator,
            indikator_konfigurasi
        )

        # Jika formula Excel belum dihitung atau hasilnya kosong,
        # hitung ulang menggunakan Python.
        if kesimpulan not in KODE_PREDIKAT and indikator_lengkap:
            kesimpulan = rekomendasi_kesimpulan(
                nilai_indikator
            ) or ''

        if kesimpulan not in KODE_PREDIKAT:
            errors.append(
                f'Baris {nomor_baris}: kesimpulan belum dapat '
                f'ditentukan. Periksa indikator atau tentukan '
                f'kesimpulan secara manual jika hasil indikator seri.'
            )

        # -------------------------------------------------
        # BACA DESKRIPSI
        # -------------------------------------------------

        deskripsi = normalisasi_teks(
            ws.cell(nomor_baris, kolom_deskripsi).value
        )

        # Jika hasil formula belum tersedia atau Excel menyimpan
        # pesan error formula, buat ulang menggunakan Python.
        if (
            not deskripsi
            or deskripsi.startswith('#')
        ) and indikator_lengkap and kesimpulan in KODE_PREDIKAT:

            deskripsi = buat_deskripsi(
                indikator=nilai_indikator,
                jenis=jenis,
                kesimpulan=kesimpulan
            )

        if len(deskripsi) > 2000:
            errors.append(
                f'Baris {nomor_baris}: deskripsi melebihi 2.000 karakter.'
            )

        rows.append({
            'siswa_id': siswa_id,
            'nisn': nisn_database,
            'nama': nama_database,

            # Seluruh nilai indikator
            'indikator': nilai_indikator,

            # Data indikator untuk ditampilkan pada pemeriksaan
            'detail_indikator': [
                {
                    'kode': kode,
                    'nama': nama_indikator,
                    'nilai': nilai_indikator.get(kode, ''),
                    'label': PREDIKAT.get(
                        nilai_indikator.get(kode, ''),
                        'Tidak valid'
                    )
                }
                for kode, nama_indikator
                in indikator_konfigurasi.items()
            ],

            'kesimpulan': kesimpulan,
            'label_kesimpulan': PREDIKAT.get(
                kesimpulan, 'Tidak valid'
            ),
            'deskripsi': deskripsi
        })

    # Pastikan semua siswa dalam template tetap ada.
    siswa_hilang = set(siswa_map.keys()) - siswa_ditemukan

    if siswa_hilang:
        errors.append(
            f'{len(siswa_hilang)} peserta didik tidak ditemukan '
            f'dalam file. Jangan menghapus baris siswa.'
        )

    return rows, errors

# =========================================================
# HALAMAN UTAMA REKAPITULASI
# =========================================================

@penilaian_sikap_bp.route('/kelas/<int:kelas_id>')
def index(kelas_id):

    konteks = konteks_penilaian(kelas_id)

    if not konteks:
        abort(403)

    # Ambil ringkasan data penilaian
    data = ambil_data_rekap_sikap(konteks)
    data['total_sudah'] = data['total_sudah_spiritual']
    data['total_belum'] = data['total_belum_spiritual']

    return render_template(
        'sections/wali_kelas/rapor/rekap_penilaian_sikap.html',

        user=konteks['user'],
        guru=konteks['guru'],
        tp=konteks['tp'],
        tahun_pelajaran=konteks['tp'],
        kelas=konteks['kelas'],

        # Ringkasan
        total_siswa=data['total_siswa'],
        total_sudah=data['total_sudah_spiritual'],
        total_belum=data['total_belum_spiritual'],

        # Ringkasan kedua jenis untuk pergantian tab
        total_sudah_spiritual=data['total_sudah_spiritual'],
        total_belum_spiritual=data['total_belum_spiritual'],
        total_sudah_sosial=data['total_sudah_sosial'],
        total_belum_sosial=data['total_belum_sosial'],

        # URL navigasi lokal
        url_spiritual=url_for(
            'penilaian_sikap.rekap_spiritual',
            kelas_id=kelas_id
        ),

        url_sosial=url_for(
            'penilaian_sikap.rekap_sosial',
            kelas_id=kelas_id
        ),

        # URL halaman pengisian
        url_pengisian=url_for(
            'penilaian_sikap.isi',
            kelas_id=kelas_id
        ),

        halaman_aktif='wali_kelas',
        active_page='rapor_wali',
        # URL template Excel
        url_template_spiritual=url_for(
            'penilaian_sikap.unduh_template_import',
            kelas_id=kelas_id,
            jenis='spiritual'
        ),

        url_template_sosial=url_for(
            'penilaian_sikap.unduh_template_import',
            kelas_id=kelas_id,
            jenis='sosial'
        ),

        # URL preview import
        url_preview_spiritual=url_for(
            'penilaian_sikap.preview_import',
            kelas_id=kelas_id,
            jenis='spiritual'
        ),

        url_preview_sosial=url_for(
            'penilaian_sikap.preview_import',
            kelas_id=kelas_id,
            jenis='sosial'
        ),

        # URL konfirmasi import
        url_confirm_spiritual=url_for(
            'penilaian_sikap.konfirmasi_import',
            kelas_id=kelas_id,
            jenis='spiritual'
        ),

        url_confirm_sosial=url_for(
            'penilaian_sikap.konfirmasi_import',
            kelas_id=kelas_id,
            jenis='sosial'
        ),
    )

# =========================================================
# HALAMAN PENGISIAN PENILAIAN SIKAP
# =========================================================

@penilaian_sikap_bp.route('/kelas/<int:kelas_id>/isi')
def isi(kelas_id):

    konteks = konteks_penilaian(kelas_id)

    if not konteks:
        abort(403)

    user = konteks['user']
    guru = konteks['guru']
    tp = konteks['tp']
    kelas = konteks['kelas']
    daftar_siswa = konteks['daftar_siswa']

    records = PenilaianSikapRapor.query.filter_by(
        kelas_id=kelas.id,
        tahun_pelajaran=tp.kode
    ).all()

    data_penilaian = {}

    for record in records:
        data_penilaian[str(record.siswa_id)] = {
            'spiritual': parse_json(record.spiritual),
            'sosial': parse_json(record.sosial),

            'catatan_spiritual': record.catatan_spiritual or '',
            'catatan_sosial': record.catatan_sosial or '',

            'deskripsi_spiritual': record.deskripsi_spiritual or '',
            'deskripsi_sosial': record.deskripsi_sosial or '',

            'kesimpulan_spiritual': record.kesimpulan_spiritual or '',
            'kesimpulan_sosial': record.kesimpulan_sosial or '',

            'status_spiritual': record.status_spiritual,
            'status_sosial': record.status_sosial
        }

    return render_template(
        'sections/wali_kelas/rapor/penilaian_sikap.html',

        user=user,
        guru=guru,
        tp=tp,
        tahun_pelajaran=tp,
        kelas=kelas,
        daftar_siswa=daftar_siswa,

        data_penilaian=data_penilaian,

        indikator_spiritual=INDIKATOR_SPIRITUAL,
        indikator_sosial=INDIKATOR_SOSIAL,
        predikat=PREDIKAT,

        halaman_aktif='wali_kelas',
        active_page='rapor_wali'
    )

# =========================================================
# SIMPAN PENILAIAN
# =========================================================

@penilaian_sikap_bp.route(
    '/kelas/<int:kelas_id>/simpan',
    methods=['POST']
)
def simpan(kelas_id):

    konteks = konteks_penilaian(kelas_id)

    if not konteks:
        return jsonify({
            'success': False,
            'message': 'Anda tidak memiliki akses ke kelas ini.'
        }), 403

    user = konteks['user']
    tp = konteks['tp']
    kelas = konteks['kelas']

    payload = request.get_json(silent=True) or {}

    siswa_id = payload.get('siswa_id')
    aksi = payload.get('aksi', 'draf')

    if not siswa_id:
        return jsonify({
            'success': False,
            'message': 'Data peserta didik tidak ditemukan.'
        }), 400

    siswa = next(
        (
            item for item in konteks['daftar_siswa']
            if item.id == siswa_id
        ),
        None
    )

    if not siswa:
        return jsonify({
            'success': False,
            'message': 'Peserta didik tidak terdaftar di kelas ini.'
        }), 404

    record = PenilaianSikapRapor.query.filter_by(
        siswa_id=siswa.id,
        kelas_id=kelas.id,
        tahun_pelajaran=tp.kode
    ).first()

    spiritual = payload.get('spiritual') or {}
    sosial = payload.get('sosial') or {}

    if not isinstance(spiritual, dict) or not isinstance(sosial, dict):
        return jsonify({
            'success': False,
            'message': 'Format data indikator tidak valid.'
        }), 400

    for kode, nilai in spiritual.items():
        if kode not in INDIKATOR_SPIRITUAL or nilai not in KODE_PREDIKAT:
            return jsonify({
                'success': False,
                'message': 'Terdapat kategori Sikap Spiritual yang tidak valid.'
            }), 400

    for kode, nilai in sosial.items():
        if kode not in INDIKATOR_SOSIAL or nilai not in KODE_PREDIKAT:
            return jsonify({
                'success': False,
                'message': 'Terdapat kategori Sikap Sosial yang tidak valid.'
            }), 400

    catatan_spiritual = str(
        payload.get('catatan_spiritual') or ''
    ).strip()

    catatan_sosial = str(
        payload.get('catatan_sosial') or ''
    ).strip()

    if len(catatan_spiritual) > 1000 or len(catatan_sosial) > 1000:
        return jsonify({
            'success': False,
            'message': 'Catatan maksimal 1.000 karakter.'
        }), 400

    kesimpulan_spiritual = payload.get('kesimpulan_spiritual') or ''
    kesimpulan_sosial = payload.get('kesimpulan_sosial') or ''

    rekomendasi_spiritual = rekomendasi_kesimpulan(spiritual)
    rekomendasi_sosial = rekomendasi_kesimpulan(sosial)

    # Jika Wali Kelas belum memilih kesimpulan akhir,
    # gunakan rekomendasi apabila hasilnya tidak seri.
    if not kesimpulan_spiritual:
        kesimpulan_spiritual = rekomendasi_spiritual or ''

    if not kesimpulan_sosial:
        kesimpulan_sosial = rekomendasi_sosial or ''

    if kesimpulan_spiritual and kesimpulan_spiritual not in KODE_PREDIKAT:
        return jsonify({
            'success': False,
            'message': 'Kesimpulan Sikap Spiritual tidak valid.'
        }), 400

    if kesimpulan_sosial and kesimpulan_sosial not in KODE_PREDIKAT:
        return jsonify({
            'success': False,
            'message': 'Kesimpulan Sikap Sosial tidak valid.'
        }), 400

    deskripsi_spiritual = validasi_deskripsi(
        payload.get('deskripsi_spiritual')
    )

    deskripsi_sosial = validasi_deskripsi(
        payload.get('deskripsi_sosial')
    )

    if deskripsi_spiritual is None or deskripsi_sosial is None:
        return jsonify({
            'success': False,
            'message': 'Deskripsi maksimal 2.000 karakter.'
        }), 400

    # Deskripsi yang dikirim dari halaman diprioritaskan.
    # Generator hanya digunakan jika deskripsi masih kosong.
    if not deskripsi_spiritual:
        deskripsi_spiritual = buat_deskripsi(
            indikator=spiritual,
            catatan=catatan_spiritual,
            jenis='spiritual',
            kesimpulan=kesimpulan_spiritual
        )

    if not deskripsi_sosial:
        deskripsi_sosial = buat_deskripsi(
            indikator=sosial,
            catatan=catatan_sosial,
            jenis='sosial',
            kesimpulan=kesimpulan_sosial
        )

    if aksi == 'tetapkan':

        if not validasi_indikator(
            spiritual,
            INDIKATOR_SPIRITUAL
        ):
            return jsonify({
                'success': False,
                'message': 'Lengkapi seluruh indikator Sikap Spiritual.'
            }), 400

        if not validasi_indikator(
            sosial,
            INDIKATOR_SOSIAL
        ):
            return jsonify({
                'success': False,
                'message': 'Lengkapi seluruh indikator Sikap Sosial.'
            }), 400

        if kesimpulan_spiritual not in KODE_PREDIKAT:
            return jsonify({
                'success': False,
                'message': 'Tentukan kesimpulan akhir Sikap Spiritual.'
            }), 400

        if kesimpulan_sosial not in KODE_PREDIKAT:
            return jsonify({
                'success': False,
                'message': 'Tentukan kesimpulan akhir Sikap Sosial.'
            }), 400

        if aksi == 'tetapkan':

            if not validasi_indikator(
                spiritual,
                INDIKATOR_SPIRITUAL
            ):
                return jsonify({
                    'success': False,
                    'message': 'Lengkapi seluruh indikator Sikap Spiritual.'
                }), 400

            if not validasi_indikator(
                sosial,
                INDIKATOR_SOSIAL
            ):
                return jsonify({
                    'success': False,
                    'message': 'Lengkapi seluruh indikator Sikap Sosial.'
                }), 400

            if kesimpulan_spiritual not in KODE_PREDIKAT:
                return jsonify({
                    'success': False,
                    'message': 'Tentukan kesimpulan akhir Sikap Spiritual.'
                }), 400

            if kesimpulan_sosial not in KODE_PREDIKAT:
                return jsonify({
                    'success': False,
                    'message': 'Tentukan kesimpulan akhir Sikap Sosial.'
                }), 400

            status = 'ditetapkan'

        elif aksi == 'draf':
            status = 'draf'

        else:
            return jsonify({
                'success': False,
                'message': 'Aksi penyimpanan tidak dikenali.'
            }), 400

    else:
        return jsonify({
            'success': False,
            'message': 'Aksi penyimpanan tidak dikenali.'
        }), 400

    if not record:
        record = PenilaianSikapRapor(
            siswa_id=siswa.id,
            kelas_id=kelas.id,
            tahun_pelajaran=tp.kode,
            dibuat_oleh=user.id
        )
        db.session.add(record)

    record.spiritual = json.dumps(
        spiritual,
        ensure_ascii=False
    )

    record.sosial = json.dumps(
        sosial,
        ensure_ascii=False
    )

    record.catatan_spiritual = catatan_spiritual
    record.catatan_sosial = catatan_sosial

    record.deskripsi_spiritual = deskripsi_spiritual
    record.deskripsi_sosial = deskripsi_sosial

    record.kesimpulan_spiritual = kesimpulan_spiritual or None
    record.kesimpulan_sosial = kesimpulan_sosial or None

    waktu_sekarang = datetime.utcnow()

    # Status Spiritual
    record.status_spiritual = status

    # Status Sosial
    record.status_sosial = status

    record.diperbarui_pada = waktu_sekarang

    if status == 'ditetapkan':

        record.ditetapkan_oleh_spiritual = user.id
        record.ditetapkan_pada_spiritual = waktu_sekarang

        record.ditetapkan_oleh_sosial = user.id
        record.ditetapkan_pada_sosial = waktu_sekarang

    try:
        db.session.commit()

    except Exception:
        db.session.rollback()
        raise

    return jsonify({
        'success': True,
        'message': (
            'Penilaian berhasil ditetapkan.'
            if status == 'ditetapkan'
            else 'Draf penilaian berhasil disimpan.'
        ),
        'status': status,
        'deskripsi_spiritual': record.deskripsi_spiritual,
        'deskripsi_sosial': record.deskripsi_sosial,
        'kesimpulan_spiritual': record.kesimpulan_spiritual,
        'kesimpulan_sosial': record.kesimpulan_sosial,
        'label_kesimpulan_spiritual': PREDIKAT.get(
            record.kesimpulan_spiritual, ''
        ),
        'label_kesimpulan_sosial': PREDIKAT.get(
            record.kesimpulan_sosial, ''
        )
    })

# =========================================================
# BUKA KEMBALI PENILAIAN
# =========================================================

@penilaian_sikap_bp.route(
    '/kelas/<int:kelas_id>/buka-kembali',
    methods=['POST']
)
def buka_kembali(kelas_id):

    konteks = konteks_penilaian(kelas_id)

    if not konteks:
        return jsonify({
            'success': False,
            'message': 'Anda tidak memiliki akses ke kelas ini.'
        }), 403

    payload = request.get_json(silent=True) or {}
    siswa_id = payload.get('siswa_id')

    siswa = next(
        (
            item for item in konteks['daftar_siswa']
            if item.id == siswa_id
        ),
        None
    )

    if not siswa:
        return jsonify({
            'success': False,
            'message': 'Peserta didik tidak ditemukan di kelas ini.'
        }), 404

    record = PenilaianSikapRapor.query.filter_by(
        siswa_id=siswa.id,
        kelas_id=konteks['kelas'].id,
        tahun_pelajaran=konteks['tp'].kode
    ).first()

    if not record:
        return jsonify({
            'success': False,
            'message': 'Data penilaian belum tersedia.'
        }), 404

    if (
    record.status_spiritual != 'ditetapkan'
        and record.status_sosial != 'ditetapkan'
    ):
        return jsonify({
            'success': False,
            'message': 'Penilaian ini belum ditetapkan.'
        }), 400

    # Buka kembali kedua aspek.
    record.status_spiritual = 'draf'
    record.status_sosial = 'draf'

    record.ditetapkan_oleh_spiritual = None
    record.ditetapkan_pada_spiritual = None

    record.ditetapkan_oleh_sosial = None
    record.ditetapkan_pada_sosial = None

    record.diperbarui_pada = datetime.utcnow()

    db.session.commit()

    return jsonify({
        'success': True,
        'message': 'Penilaian berhasil dibuka kembali.',
        'status': 'draf'
    })


# =========================================================
# UNDUH TEMPLATE IMPORT
# =========================================================

@penilaian_sikap_bp.route(
    '/kelas/<int:kelas_id>/import/template/<jenis>'
)
def unduh_template_import(kelas_id, jenis):

    konteks = konteks_penilaian(kelas_id)

    if not konteks:
        abort(403)

    if jenis not in ('spiritual', 'sosial'):
        abort(404)

    output = buat_template_import(konteks, jenis)

    nama_file = (
        f'Template_Import_{jenis.capitalize()}_'
        f'{nama_kelas_excel(konteks["kelas"])}.xlsx'
    )

    from flask import send_file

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
# UNGGAH DAN PRATINJAU IMPORT
# =========================================================

@penilaian_sikap_bp.route(
    '/kelas/<int:kelas_id>/import/preview/<jenis>',
    methods=['POST']
)
def preview_import(kelas_id, jenis):

    konteks = konteks_penilaian(kelas_id)

    if not konteks:
        return jsonify({
            'success': False,
            'message': 'Anda tidak memiliki akses ke kelas ini.'
        }), 403

    if jenis not in ('spiritual', 'sosial'):
        return jsonify({
            'success': False,
            'message': 'Jenis penilaian tidak valid.'
        }), 400

    file = request.files.get('file')

    if not file or not file.filename:
        return jsonify({
            'success': False,
            'message': 'Pilih file Excel terlebih dahulu.'
        }), 400

    if not file.filename.lower().endswith('.xlsx'):
        return jsonify({
            'success': False,
            'message': 'File harus menggunakan format .xlsx.'
        }), 400

    file_bytes = file.read()

    if len(file_bytes) > 5 * 1024 * 1024:
        return jsonify({
            'success': False,
            'message': 'Ukuran file maksimal 5 MB.'
        }), 400

    try:
        rows, errors = baca_file_import(
            file_bytes,
            konteks,
            jenis
        )

    except Exception as error:
        return jsonify({
            'success': False,
            'message': str(error) or 'File Excel tidak dapat dibaca.'
        }), 400

    return jsonify({
        'success': True,
        'valid': len(errors) == 0,
        'jenis': jenis,
        'total': len(rows),
        'errors': errors,
        'rows': rows
    })

# =========================================================
# KONFIRMASI DAN SIMPAN IMPORT
# =========================================================

@penilaian_sikap_bp.route(
    '/kelas/<int:kelas_id>/import/confirm/<jenis>',
    methods=['POST']
)
def konfirmasi_import(kelas_id, jenis):

    konteks = konteks_penilaian(kelas_id)

    if not konteks:
        return jsonify({
            'success': False,
            'message': 'Anda tidak memiliki akses ke kelas ini.'
        }), 403

    if jenis not in ('spiritual', 'sosial'):
        return jsonify({
            'success': False,
            'message': 'Jenis penilaian tidak valid.'
        }), 400

    konfigurasi = (
        INDIKATOR_SPIRITUAL
        if jenis == 'spiritual'
        else INDIKATOR_SOSIAL
    )

    payload = request.get_json(silent=True) or {}
    rows = payload.get('rows')

    if not isinstance(rows, list) or not rows:
        return jsonify({
            'success': False,
            'message': 'Data import tidak ditemukan.'
        }), 400

    siswa_map = {
        int(siswa.id): siswa
        for siswa in konteks['daftar_siswa']
    }

    if len(rows) != len(siswa_map):
        return jsonify({
            'success': False,
            'message': 'Jumlah peserta didik dalam file tidak sesuai.'
        }), 400

    siswa_diproses = set()
    data_valid = []

    # Validasi semua data sebelum menyentuh database.
    for row in rows:

        try:
            siswa_id = int(row.get('siswa_id'))
        except (TypeError, ValueError):
            return jsonify({
                'success': False,
                'message': 'Identitas peserta didik tidak valid.'
            }), 400

        if siswa_id not in siswa_map or siswa_id in siswa_diproses:
            return jsonify({
                'success': False,
                'message': 'Terdapat identitas siswa yang tidak valid atau ganda.'
            }), 400

        siswa_diproses.add(siswa_id)

        siswa = siswa_map[siswa_id]

        if (
            normalisasi_teks(row.get('nisn'))
            != normalisasi_teks(getattr(siswa, 'nisn', ''))
            or normalisasi_teks(row.get('nama'))
            != normalisasi_teks(getattr(siswa, 'nama', ''))
        ):
            return jsonify({
                'success': False,
                'message': 'Identitas siswa tidak sesuai dengan database.'
            }), 400

        indikator = row.get('indikator')

        if not validasi_indikator(indikator, konfigurasi):
            return jsonify({
                'success': False,
                'message': f'Indikator {siswa.nama} belum lengkap atau tidak valid.'
            }), 400

        kesimpulan = normalisasi_teks(
            row.get('kesimpulan')
        ).upper()

        if kesimpulan not in KODE_PREDIKAT:
            return jsonify({
                'success': False,
                'message': f'Kesimpulan {siswa.nama} belum diisi atau tidak valid.'
            }), 400

        deskripsi = validasi_deskripsi(
            row.get('deskripsi')
        )

        if deskripsi is None:
            return jsonify({
                'success': False,
                'message': f'Deskripsi {siswa.nama} melebihi 2.000 karakter.'
            }), 400

        if not deskripsi:
            deskripsi = buat_deskripsi(
                indikator=indikator,
                jenis=jenis,
                kesimpulan=kesimpulan
            )

        data_valid.append({
            'siswa_id': siswa_id,
            'indikator': indikator,
            'kesimpulan': kesimpulan,
            'deskripsi': deskripsi
        })

    if siswa_diproses != set(siswa_map.keys()):
        return jsonify({
            'success': False,
            'message': 'Daftar peserta didik dalam file tidak lengkap.'
        }), 400

    # Ambil record lama sekaligus.
    records = PenilaianSikapRapor.query.filter(
        PenilaianSikapRapor.kelas_id == konteks['kelas'].id,
        PenilaianSikapRapor.tahun_pelajaran == konteks['tp'].kode,
        PenilaianSikapRapor.siswa_id.in_(siswa_diproses)
    ).all()

    record_map = {
        record.siswa_id: record
        for record in records
    }

    user = konteks['user']

    try:

        for item in data_valid:

            siswa_id = item['siswa_id']

            record = record_map.get(siswa_id)

            if not record:
                record = PenilaianSikapRapor(
                    siswa_id=siswa_id,
                    kelas_id=konteks['kelas'].id,
                    tahun_pelajaran=konteks['tp'].kode,
                    dibuat_oleh=user.id
                )

                db.session.add(record)

            if jenis == 'spiritual':

                record.spiritual = json.dumps(
                    item['indikator'],
                    ensure_ascii=False
                )

                record.kesimpulan_spiritual = item['kesimpulan']
                record.deskripsi_spiritual = item['deskripsi']

            else:

                record.sosial = json.dumps(
                    item['indikator'],
                    ensure_ascii=False
                )

                record.kesimpulan_sosial = item['kesimpulan']
                record.deskripsi_sosial = item['deskripsi']

            # Import langsung menetapkan aspek yang sedang diimpor.
            waktu_tetapkan = datetime.utcnow()

            setattr(
                record,
                f'status_{jenis}',
                'ditetapkan'
            )

            setattr(
                record,
                f'ditetapkan_oleh_{jenis}',
                user.id
            )

            setattr(
                record,
                f'ditetapkan_pada_{jenis}',
                waktu_tetapkan
            )

            record.diperbarui_pada = waktu_tetapkan

        db.session.commit()

    except Exception:
        db.session.rollback()
        raise

    return jsonify({
        'success': True,
        'message': (
            f'Import penilaian {jenis.capitalize()} berhasil dan '
            f'langsung ditetapkan untuk {len(data_valid)} peserta didik.'
        ),
        'total': len(data_valid),
        'status': 'ditetapkan'
    })

# =========================================================
# PARTIAL REKAP SPIRITUAL
# =========================================================

@penilaian_sikap_bp.route(
    '/kelas/<int:kelas_id>/rekap/spiritual'
)
def rekap_spiritual(kelas_id):

    konteks = konteks_penilaian(kelas_id)

    if not konteks:
        abort(403)

    if request.headers.get('X-Requested-With') != 'XMLHttpRequest':
        return redirect(
            url_for(
                'penilaian_sikap.index',
                kelas_id=kelas_id
            )
        )

    data = ambil_data_rekap_sikap(konteks)
    data['total_sudah'] = data['total_sudah_spiritual']
    data['total_belum'] = data['total_belum_spiritual']

    return render_template(
        'sections/wali_kelas/rapor/partials/rekap_spiritual.html',

        kelas=konteks['kelas'],
        tp=konteks['tp'],

        **data,

        predikat=PREDIKAT
    )


# =========================================================
# PARTIAL REKAP SOSIAL
# =========================================================

@penilaian_sikap_bp.route(
    '/kelas/<int:kelas_id>/rekap/sosial'
)
def rekap_sosial(kelas_id):

    konteks = konteks_penilaian(kelas_id)

    if not konteks:
        abort(403)

    if request.headers.get('X-Requested-With') != 'XMLHttpRequest':
        return redirect(
            url_for(
                'penilaian_sikap.index',
                kelas_id=kelas_id
            )
        )

    data = ambil_data_rekap_sikap(konteks)

    data['total_sudah'] = data['total_sudah_sosial']
    data['total_belum'] = data['total_belum_sosial']

    return render_template(
        'sections/wali_kelas/rapor/partials/rekap_sosial.html',

        kelas=konteks['kelas'],
        tp=konteks['tp'],

        **data,

        predikat=PREDIKAT
    )