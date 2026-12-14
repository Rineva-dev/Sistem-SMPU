
from io import BytesIO
from datetime import datetime
import json

from flask import (
    Blueprint,
    render_template,
    session,
    redirect,
    url_for,
    request,
    flash,
    current_app,
    send_file,
)

from openpyxl import Workbook, load_workbook
from openpyxl.styles import (
    Font,
    PatternFill,
    Alignment,
    Protection
)
from openpyxl.worksheet.protection import SheetProtection
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter

from models import (
    db,
    User,
    Guru,
    TahunPelajaran,
    Peminatan,
    PenilaianKegiatan,
    IndikatorPenilaianKegiatan,
    DetailPenilaianKegiatan,
    HakAksesPengguna,
)


penilaian_peminatan_bp = Blueprint(
    'penilaian_peminatan',
    __name__,
    url_prefix='/pembina'
)


# =========================================================
# KONFIGURASI PENILAIAN
# =========================================================

PREDIKAT_PEMINATAN = [
    'Berkembang Sangat Baik',
    'Berkembang Sesuai Harapan',
    'Mulai Berkembang',
    'Perlu Bimbingan',
]

PREDIKAT_AKHIR_PEMINATAN = PREDIKAT_PEMINATAN.copy()

KODE_PREDIKAT_PEMINATAN = {
    'BSB': 'Berkembang Sangat Baik',
    'BSH': 'Berkembang Sesuai Harapan',
    'MB': 'Mulai Berkembang',
    'PB': 'Perlu Bimbingan',
}

PREDIKAT_KE_KODE_PEMINATAN = {
    nilai: kode
    for kode, nilai in KODE_PREDIKAT_PEMINATAN.items()
}

STANDAR_INDIKATOR_PEMINATAN = {
    'ipa': [
        'Pemahaman Konsep',
        'Keterampilan Eksperimen',
        'Ketelitian',
        'Kemampuan Analisis',
        'Pemecahan Masalah',
    ],
    'ips': [
        'Pemahaman Sosial',
        'Kemampuan Analisis',
        'Berpikir Kritis',
        'Komunikasi',
        'Kepedulian Sosial',
    ],
    'matematika': [
        'Pemahaman Konsep',
        'Penalaran Matematis',
        'Ketepatan Perhitungan',
        'Penerapan Konsep',
        'Pemecahan Masalah',
    ],
    'robotik': [
        'Perancangan',
        'Keterampilan Perakitan',
        'Pemrograman',
        'Kreativitas',
        'Pemecahan Masalah',
    ],
    'komputer': [
        'Pengoperasian Perangkat',
        'Penggunaan Aplikasi',
        'Keterampilan Digital',
        'Ketelitian',
        'Etika Digital',
    ],
    'desain': [
        'Kreativitas',
        'Komposisi Visual',
        'Penggunaan Perangkat Desain',
        'Keterampilan Berkarya',
        'Penyelesaian Karya',
    ],
    'al-quran': [
        'Kelancaran Membaca',
        'Ketepatan Tajwid',
        'Makhraj Huruf',
        'Hafalan',
        'Adab',
    ],
}

INDIKATOR_PEMINATAN_UMUM = [
    'Pemahaman Materi',
    'Penguasaan Keterampilan',
    'Penerapan Pengetahuan',
    'Kreativitas dan Inisiatif',
    'Pemecahan Masalah',
]


# =========================================================
# STATUS DESKRIPSI
# =========================================================

def _ambil_status_deskripsi(penilaian):
    """
    Format metadata:
    {
        "mode": "manual",
        "snapshot": "..."
    }

    Metadata lama yang bukan format tersebut dianggap auto.
    """

    if not penilaian or not penilaian.deskripsi_template:
        return {
            'mode': 'auto',
            'snapshot': None
        }

    try:
        data = json.loads(penilaian.deskripsi_template)

        if (
            isinstance(data, dict)
            and data.get('mode') in ('auto', 'manual')
            and 'snapshot' in data
        ):
            return data

    except (ValueError, TypeError):
        pass

    return {
        'mode': 'auto',
        'snapshot': None
    }


def _simpan_status_deskripsi(mode, snapshot):
    return json.dumps(
        {
            'mode': mode,
            'snapshot': snapshot
        },
        ensure_ascii=False
    )


# =========================================================
# HELPER UMUM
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


def _validasi_akses_penilaian_peminatan():
    if not (
        session.get('logged_in')
        and session.get('sistem_mode') == 'sekolah'
        and session.get('user_id')
    ):
        return None, None, None, redirect(
            url_for('login.halaman_login')
        )

    user = db.session.get(
        User,
        session.get('user_id')
    )

    if not user or not user.aktif or not user.guru_id:
        return None, None, None, redirect(
            url_for('dashboard.index')
        )

    guru = db.session.get(Guru, user.guru_id)

    if not guru or guru.status != 'Aktif':
        return None, None, None, redirect(
            url_for('dashboard.index')
        )

    if 'Pembina Peminatan' not in _daftar_tugas_user():
        return None, None, None, redirect(
            url_for('dashboard.index')
        )

    tahun_aktif = TahunPelajaran.query.filter_by(
        aktif=True
    ).first()

    session['halaman_aktif'] = 'pembina_peminatan'

    return user, guru, tahun_aktif, None


def _boleh_kelola_indikator_peminatan(user):
    if not user:
        return False

    izin = HakAksesPengguna.query.filter_by(
        user_id=user.id,
        kode_akses='kelola_indikator_peminatan',
        aktif=True
    ).first()

    return izin is not None


def _validasi_pembina_peminatan(peminatan_id):
    user, guru, tahun_aktif, error = (
        _validasi_akses_penilaian_peminatan()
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
                    'penilaian_peminatan.daftar_penilaian_peminatan'
                )
            )
        )

    peminatan = Peminatan.query.filter_by(
        id=peminatan_id,
        pembina_id=guru.id,
        tahun_pelajaran=tahun_aktif.kode
    ).first_or_404()

    return user, guru, peminatan, tahun_aktif, None


def _redirect_daftar_peminatan():
    return redirect(
        url_for(
            'penilaian_peminatan.daftar_penilaian_peminatan'
        )
    )


def _anggota_peminatan_urut(peminatan):
    return sorted(
        peminatan.anggota,
        key=lambda siswa: (
            (siswa.nama or '').strip().casefold()
        )
    )


def _predikat_valid_peminatan(predikat):
    return (
        bool(predikat)
        and predikat.strip() in PREDIKAT_PEMINATAN
    )


def _semester_label(tahun_aktif):
    return (
        'Ganjil'
        if tahun_aktif.semester == 1
        else 'Genap'
    )


# =========================================================
# INDIKATOR PEMINATAN
# =========================================================

def _tentukan_indikator_awal(nama_program):
    nama = (nama_program or '').strip().casefold()

    if 'robot' in nama:
        return STANDAR_INDIKATOR_PEMINATAN['robotik']

    if 'komputer' in nama or 'informatika' in nama:
        return STANDAR_INDIKATOR_PEMINATAN['komputer']

    if 'desain' in nama or 'multimedia' in nama:
        return STANDAR_INDIKATOR_PEMINATAN['desain']

    if (
        'al-qur' in nama
        or 'alqur' in nama
        or 'quran' in nama
        or 'tahfiz' in nama
        or 'tahfidz' in nama
    ):
        return STANDAR_INDIKATOR_PEMINATAN['al-quran']

    if 'matematika' in nama or 'math' in nama:
        return STANDAR_INDIKATOR_PEMINATAN['matematika']

    if (
        nama == 'ipa'
        or 'ilmu pengetahuan alam' in nama
        or 'sains' in nama
    ):
        return STANDAR_INDIKATOR_PEMINATAN['ipa']

    if (
        nama == 'ips'
        or 'ilmu pengetahuan sosial' in nama
    ):
        return STANDAR_INDIKATOR_PEMINATAN['ips']

    return INDIKATOR_PEMINATAN_UMUM


def pastikan_indikator_peminatan(peminatan):
    indikator_lama = (
        IndikatorPenilaianKegiatan.query
        .filter_by(
            peminatan_id=peminatan.id,
            ekskul_id=None
        )
        .order_by(
            IndikatorPenilaianKegiatan.urutan.asc(),
            IndikatorPenilaianKegiatan.id.asc()
        )
        .all()
    )

    if indikator_lama:
        return [
            item for item in indikator_lama
            if item.aktif
        ]

    daftar_nama = _tentukan_indikator_awal(
        peminatan.nama
    )

    daftar_indikator = []

    for urutan, nama in enumerate(daftar_nama, start=1):
        indikator = IndikatorPenilaianKegiatan(
            ekskul_id=None,
            peminatan_id=peminatan.id,
            nama_indikator=nama,
            bobot=0,
            urutan=urutan,
            aktif=True
        )

        db.session.add(indikator)
        daftar_indikator.append(indikator)

    db.session.flush()

    return daftar_indikator


def _indikator_peminatan(peminatan_id):
    return (
        IndikatorPenilaianKegiatan.query
        .filter_by(
            peminatan_id=peminatan_id,
            ekskul_id=None,
            aktif=True
        )
        .order_by(
            IndikatorPenilaianKegiatan.urutan.asc(),
            IndikatorPenilaianKegiatan.id.asc()
        )
        .all()
    )


# =========================================================
# DESKRIPSI OTOMATIS
# =========================================================

def _gabungkan_frasa(daftar):
    daftar = list(dict.fromkeys(
        item.strip()
        for item in daftar
        if item and item.strip()
    ))

    if not daftar:
        return ''

    if len(daftar) == 1:
        return daftar[0]

    if len(daftar) == 2:
        return f'{daftar[0]} dan {daftar[1]}'

    return ', '.join(daftar[:-1]) + ', dan ' + daftar[-1]


def _ambil_nilai_detail(detail, nama_field):
    if isinstance(detail, dict):
        return detail.get(nama_field, '') or ''

    return getattr(detail, nama_field, '') or ''


def _snapshot_predikat_peminatan(detail_nilai):
    snapshot = []

    for detail in detail_nilai:
        indikator_id = _ambil_nilai_detail(
            detail,
            'indikator_id'
        )

        # Data ORM dengan indikator_id None adalah detail
        # nonindikator sehingga tidak dimasukkan.
        #
        # Data dict boleh tidak memiliki indikator_id,
        # karena data tersebut memang digunakan oleh
        # proses penyimpanan dan impor Excel.
        if isinstance(detail, dict):
            if (
                'indikator_id' in detail
                and indikator_id is None
            ):
                continue
        elif indikator_id is None:
            continue

        nama = str(
            _ambil_nilai_detail(
                detail,
                'nama_indikator'
            )
        ).strip()

        predikat = str(
            _ambil_nilai_detail(
                detail,
                'predikat'
            )
        ).strip()

        if not nama:
            continue

        snapshot.append({
            'nama_indikator': nama,
            'predikat': predikat
        })

    snapshot.sort(
        key=lambda item: item['nama_indikator'].casefold()
    )

    return json.dumps(
        snapshot,
        ensure_ascii=False,
        sort_keys=True
    )


def _deskripsi_otomatis_peminatan(detail_nilai):
    kelompok = {
        'BSB': [],
        'BSH': [],
        'MB': [],
        'PB': []
    }

    for detail in detail_nilai:
        nama = str(
            _ambil_nilai_detail(
                detail,
                'nama_indikator'
            )
        ).strip()

        predikat = str(
            _ambil_nilai_detail(
                detail,
                'predikat'
            )
        ).strip()

        kode = PREDIKAT_KE_KODE_PEMINATAN.get(
            predikat,
            predikat
        )

        if not nama or kode not in kelompok:
            continue

        nama_aspek = nama[0].lower() + nama[1:]
        kelompok[kode].append(nama_aspek)

    bagian = []

    # Capaian sangat baik
    aspek_bsb = _gabungkan_frasa(kelompok['BSB'])

    if aspek_bsb:
        bagian.append(
            'menunjukkan penguasaan yang sangat baik '
            f'pada aspek {aspek_bsb}'
        )

    # Capaian sesuai harapan
    aspek_bsh = _gabungkan_frasa(kelompok['BSH'])

    if aspek_bsh:
        bagian.append(
            'telah mencapai perkembangan sesuai harapan '
            f'pada aspek {aspek_bsh}'
        )

    # Aspek yang mulai berkembang
    aspek_mb = _gabungkan_frasa(kelompok['MB'])

    if aspek_mb:
        bagian.append(
            'mulai mengembangkan kemampuan '
            f'pada aspek {aspek_mb}'
        )

    # Aspek yang memerlukan pendampingan
    aspek_pb = _gabungkan_frasa(kelompok['PB'])

    if aspek_pb:
        bagian.append(
            'masih memerlukan pendampingan untuk '
            f'mengembangkan kemampuan pada aspek {aspek_pb}'
        )

    if not bagian:
        return ''

    isi_deskripsi = ', serta '.join(bagian)

    return f'Peserta didik {isi_deskripsi}.'

def _detail_deskripsi_dari_penilaian(penilaian, indikator):
    detail_lama = {
        detail.indikator_id: detail
        for detail in penilaian.detail_nilai
        if detail.indikator_id is not None
    }

    hasil = []

    for item in indikator:
        detail = detail_lama.get(item.id)

        hasil.append({
            'nama_indikator': item.nama_indikator,
            'predikat': (
                detail.predikat or ''
                if detail else ''
            )
        })

    return hasil


# =========================================================
# DAFTAR PROGRAM PENILAIAN
# =========================================================

@penilaian_peminatan_bp.route(
    '/penilaian-peminatan',
    methods=['GET']
)
def daftar_penilaian_peminatan():

    user, guru, tahun_aktif, error = (
        _validasi_akses_penilaian_peminatan()
    )

    if error:
        return error

    if not tahun_aktif:
        return render_template(
            'sections/pembina/peminatan/daftar_penilaian_peminatan.html',
            active_page='penilaian_peminatan',
            halaman_aktif='pembina_peminatan',
            user=user,
            guru=guru,
            nama_guru=guru.nama,
            tahun_ajaran=None,
            semester=None,
            daftar_peminatan=[],
            total_peminatan=0,
            periode_tidak_tersedia=True
        )

    daftar_db = (
        Peminatan.query
        .filter_by(
            pembina_id=guru.id,
            tahun_pelajaran=tahun_aktif.kode
        )
        .order_by(Peminatan.nama.asc())
        .all()
    )

    boleh_kelola_indikator = (
        _boleh_kelola_indikator_peminatan(user)
    )

    daftar_peminatan = []

    for peminatan in daftar_db:
        anggota_ids = {
            siswa.id
            for siswa in peminatan.anggota
        }

        total_anggota = len(anggota_ids)

        daftar_penilaian = (
            PenilaianKegiatan.query
            .filter_by(
                peminatan_id=peminatan.id,
                ekskul_id=None,
                tahun_pelajaran=tahun_aktif.kode
            )
            .all()
        )

        sudah_ditetapkan = {
            item.siswa_id
            for item in daftar_penilaian
            if (
                item.siswa_id in anggota_ids
                and (item.status or '').strip().lower()
                == 'disahkan'
            )
        }

        jumlah_selesai = len(sudah_ditetapkan)
        jumlah_belum = max(
            total_anggota - jumlah_selesai,
            0
        )

        persentase = (
            round(jumlah_selesai / total_anggota * 100)
            if total_anggota
            else 0
        )

        if total_anggota == 0:
            status = 'tanpa_anggota'
        elif jumlah_selesai == total_anggota:
            status = 'selesai'
        elif jumlah_selesai > 0:
            status = 'belum_lengkap'
        else:
            status = 'belum_dinilai'

        daftar_peminatan.append({
            'id': peminatan.id,
            'nama': peminatan.nama,
            'keterangan': peminatan.keterangan,
            'total_anggota': total_anggota,
            'sudah_dinilai': jumlah_selesai,
            'belum_dinilai': jumlah_belum,
            'persentase': persentase,
            'status_penilaian': status,
            'boleh_kelola_indikator': boleh_kelola_indikator,
        })

    return render_template(
        'sections/pembina/peminatan/daftar_penilaian_peminatan.html',
        active_page='penilaian_peminatan',
        halaman_aktif='pembina_peminatan',
        user=user,
        guru=guru,
        nama_guru=guru.nama,
        tahun_ajaran=tahun_aktif.nama,
        semester=_semester_label(tahun_aktif),
        kode_tahun_pelajaran=tahun_aktif.kode,
        daftar_peminatan=daftar_peminatan,
        total_peminatan=len(daftar_peminatan),
        periode_tidak_tersedia=False
    )


# =========================================================
# FORM PENILAIAN
# =========================================================

@penilaian_peminatan_bp.route(
    '/penilaian-peminatan/<int:peminatan_id>',
    methods=['GET']
)
def form_penilaian_peminatan(peminatan_id):

    user, guru, peminatan, tahun_aktif, error = (
        _validasi_pembina_peminatan(peminatan_id)
    )

    if error:
        return error

    try:
        indikator = pastikan_indikator_peminatan(peminatan)

        if not indikator:
            raise ValueError(
                'Program ini belum memiliki indikator penilaian aktif.'
            )

        db.session.commit()

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            'Gagal memuat indikator penilaian Peminatan.'
        )

        flash(
            'Indikator penilaian belum dapat dimuat.',
            'danger'
        )

        return _redirect_daftar_peminatan()

    anggota = _anggota_peminatan_urut(peminatan)

    daftar_penilaian = (
        PenilaianKegiatan.query
        .filter_by(
            peminatan_id=peminatan.id,
            ekskul_id=None,
            tahun_pelajaran=tahun_aktif.kode
        )
        .all()
    )

    penilaian_per_siswa = {
        item.siswa_id: item
        for item in daftar_penilaian
    }

    data_siswa = []

    jumlah_disahkan = 0
    jumlah_draft = 0
    jumlah_belum = 0
    jumlah_siap = 0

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

        terkunci = False

        jumlah_terisi = sum(
            1
            for item in indikator
            if predikat_indikator.get(item.id, '').strip()
        )

        ada_isian = (
            jumlah_terisi > 0
            or bool(predikat_akhir)
        )

        lengkap = (
            jumlah_terisi == len(indikator)
            and predikat_akhir in PREDIKAT_AKHIR_PEMINATAN
        )

        if status_db == 'disahkan':
            status = 'disahkan'
            jumlah_disahkan += 1
        elif lengkap:
            status = 'siap'
            jumlah_siap += 1
        elif ada_isian:
            status = 'draft'
            jumlah_draft += 1
        else:
            status = 'belum'
            jumlah_belum += 1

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
            'status': status,
            'terkunci': terkunci,
            'sudah_ditetapkan': terkunci,
        })

    total_anggota = len(anggota)

    return render_template(
        'sections/pembina/peminatan/penilaian_peminatan.html',
        active_page='form_penilaian_peminatan',
        halaman_aktif='pembina_peminatan',
        user=user,
        guru=guru,
        nama_guru=guru.nama,
        peminatan=peminatan,
        tahun_ajaran=tahun_aktif.nama,
        semester=_semester_label(tahun_aktif),
        kode_tahun_pelajaran=tahun_aktif.kode,
        indikator_aktif=indikator,
        daftar_predikat=PREDIKAT_PEMINATAN,
        daftar_predikat_akhir=PREDIKAT_AKHIR_PEMINATAN,
        data_siswa=data_siswa,
        total_anggota=total_anggota,
        jumlah_sudah_dinilai=jumlah_disahkan,
        jumlah_belum_dinilai=jumlah_belum,
        jumlah_dalam_pengisian=jumlah_draft,
        jumlah_siap_ditetapkan=jumlah_siap,
        sudah_ditetapkan=(
            total_anggota > 0
            and jumlah_disahkan == total_anggota
        )
    )

# =========================================================
# SIMPAN DAN TETAPKAN PENILAIAN
# =========================================================

@penilaian_peminatan_bp.route(
    '/penilaian-peminatan/<int:peminatan_id>/tetapkan',
    methods=['POST']
)
def tetapkan_penilaian_peminatan(peminatan_id):

    user, guru, peminatan, tahun_aktif, error = (
        _validasi_pembina_peminatan(peminatan_id)
    )

    if error:
        return error

    try:
        indikator = _indikator_peminatan(peminatan.id)

        if not indikator:
            raise ValueError(
                'Belum ada indikator penilaian aktif.'
            )

        anggota = _anggota_peminatan_urut(peminatan)

        if not anggota:
            raise ValueError(
                'Belum ada peserta didik dalam program ini.'
            )

        daftar_lama = (
            PenilaianKegiatan.query
            .filter_by(
                peminatan_id=peminatan.id,
                ekskul_id=None,
                tahun_pelajaran=tahun_aktif.kode
            )
            .all()
        )

        penilaian_per_siswa = {
            item.siswa_id: item
            for item in daftar_lama
        }

        jumlah_draft = 0
        jumlah_ditetapkan = 0
        jumlah_dilewati = 0
        jumlah_diperbarui = 0

        waktu_simpan = datetime.utcnow()

        for siswa in anggota:
            penilaian = penilaian_per_siswa.get(siswa.id)

            nilai_indikator = {}
            jumlah_terisi = 0

            for item in indikator:
                field = f'predikat_{siswa.id}_{item.id}'

                predikat = (
                    request.form.get(field) or ''
                ).strip()

                if predikat:
                    if not _predikat_valid_peminatan(predikat):
                        raise ValueError(
                            f'Predikat {item.nama_indikator} '
                            f'untuk {siswa.nama} tidak valid.'
                        )

                    jumlah_terisi += 1

                nilai_indikator[item.id] = predikat

            predikat_akhir = (
                request.form.get(
                    f'predikat_akhir_{siswa.id}'
                ) or ''
            ).strip()

            if (
                predikat_akhir
                and predikat_akhir not in PREDIKAT_AKHIR_PEMINATAN
            ):
                raise ValueError(
                    f'Predikat akhir untuk {siswa.nama} tidak valid.'
                )

            deskripsi_manual = (
                request.form.get(
                    f'deskripsi_{siswa.id}'
                ) or ''
            ).strip()

            ada_isian = (
                jumlah_terisi > 0
                or bool(predikat_akhir)
                or bool(deskripsi_manual)
            )

            if not ada_isian:
                if penilaian:
                    for detail in list(penilaian.detail_nilai):
                        db.session.delete(detail)

                    db.session.delete(penilaian)
                    penilaian_per_siswa.pop(siswa.id, None)

                jumlah_dilewati += 1
                continue

            if penilaian is None:
                penilaian = PenilaianKegiatan(
                    siswa_id=siswa.id,
                    ekskul_id=None,
                    peminatan_id=peminatan.id,
                    tahun_pelajaran=tahun_aktif.kode,
                    dibuat_oleh=user.id
                )

                db.session.add(penilaian)
                db.session.flush()

                penilaian_per_siswa[siswa.id] = penilaian

            if penilaian is not None:
                jumlah_diperbarui += 1

            status_deskripsi_lama = _ambil_status_deskripsi(
                penilaian
            )

            deskripsi_lama = (
                (penilaian.deskripsi or '').strip()
            )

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

            lengkap = (
                jumlah_terisi == len(indikator)
                and predikat_akhir in PREDIKAT_AKHIR_PEMINATAN
            )

            penilaian.nilai_akhir = None
            penilaian.predikat = predikat_akhir or None

            snapshot_baru = _snapshot_predikat_peminatan(
                detail_untuk_deskripsi
            )

            snapshot_lama = status_deskripsi_lama.get(
                'snapshot'
            )

            mode_lama = status_deskripsi_lama.get(
                'mode',
                'auto'
            )

            predikat_berubah = (
                snapshot_lama is not None
                and snapshot_lama != snapshot_baru
            )

            if lengkap:
                deskripsi_otomatis = (
                    _deskripsi_otomatis_peminatan(
                        detail_untuk_deskripsi
                    )
                )

                if predikat_berubah:
                    penilaian.deskripsi = deskripsi_otomatis
                    mode_deskripsi = 'auto'

                elif (
                    mode_lama == 'manual'
                    and snapshot_lama == snapshot_baru
                ):
                    if (
                        deskripsi_manual
                        and deskripsi_manual != deskripsi_lama
                    ):
                        penilaian.deskripsi = deskripsi_manual
                    else:
                        penilaian.deskripsi = deskripsi_lama

                    mode_deskripsi = 'manual'

                elif (
                    deskripsi_manual
                    and deskripsi_manual != deskripsi_otomatis
                    and (
                        not deskripsi_lama
                        or deskripsi_manual != deskripsi_lama
                    )
                ):
                    penilaian.deskripsi = deskripsi_manual
                    mode_deskripsi = 'manual'

                else:
                    penilaian.deskripsi = deskripsi_otomatis
                    mode_deskripsi = 'auto'

            else:
                penilaian.deskripsi = None
                mode_deskripsi = 'auto'

            penilaian.deskripsi_template = (
                _simpan_status_deskripsi(
                    mode_deskripsi,
                    snapshot_baru
                )
            )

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

        db.session.commit()

        flash(
            'Penilaian Peminatan berhasil disimpan. '
            f'{jumlah_ditetapkan} peserta ditetapkan, '
            f'{jumlah_draft} tersimpan sebagai draf, '
            f'{jumlah_diperbarui} penilaian diperbarui, '
            f'{jumlah_dilewati} dilewati.',
            'success'
        )

    except ValueError as exc:
        db.session.rollback()
        flash(str(exc), 'warning')

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            'Gagal menyimpan penilaian Peminatan.'
        )

        flash(
            'Terjadi kesalahan saat menyimpan penilaian. '
            'Tidak ada perubahan yang disimpan.',
            'danger'
        )

    return redirect(
        url_for(
            'penilaian_peminatan.form_penilaian_peminatan',
            peminatan_id=peminatan.id
        )
    )


# =========================================================
# REKAP PENILAIAN
# =========================================================

@penilaian_peminatan_bp.route(
    '/penilaian-peminatan/<int:peminatan_id>/rekap',
    methods=['GET']
)
def rekap_penilaian_peminatan(peminatan_id):

    user, guru, peminatan, tahun_aktif, error = (
        _validasi_pembina_peminatan(peminatan_id)
    )

    if error:
        return error

    indikator = _indikator_peminatan(peminatan.id)
    anggota = _anggota_peminatan_urut(peminatan)

    daftar_penilaian = (
        PenilaianKegiatan.query
        .filter_by(
            peminatan_id=peminatan.id,
            ekskul_id=None,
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
        penilaian = penilaian_per_siswa.get(siswa.id)

        predikat_indikator = {}

        if penilaian:
            for detail in penilaian.detail_nilai:
                if detail.indikator_id is not None:
                    predikat_indikator[detail.indikator_id] = (
                        detail.predikat or ''
                    )

        jumlah_terisi = sum(
            1
            for item in indikator
            if predikat_indikator.get(item.id, '').strip()
        )

        predikat_akhir = (
            penilaian.predikat or ''
            if penilaian else ''
        )

        status_db = (
            (penilaian.status or '').strip().lower()
            if penilaian else ''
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
            'penilaian': penilaian,
            'predikat_indikator': predikat_indikator,
            'predikat': label_predikat,
            'status': status,
            'deskripsi': (
                penilaian.deskripsi
                if penilaian and status == 'disahkan'
                else None
            )
        })

    jumlah_ditetapkan = sum(
        1 for item in daftar_rekap
        if item['status'] == 'disahkan'
    )

    jumlah_draft = sum(
        1 for item in daftar_rekap
        if item['status'] == 'draft'
    )

    jumlah_belum = sum(
        1 for item in daftar_rekap
        if item['status'] == 'belum'
    )

    return render_template(
        'sections/pembina/peminatan/rekap_penilaian_peminatan.html',
        active_page='penilaian_peminatan',
        halaman_aktif='pembina_peminatan',
        user=user,
        guru=guru,
        nama_guru=guru.nama,
        peminatan=peminatan,
        tahun_ajaran=tahun_aktif.nama,
        semester=_semester_label(tahun_aktif),
        kode_tahun_pelajaran=tahun_aktif.kode,
        daftar_indikator=indikator,
        daftar_rekap=daftar_rekap,
        total_anggota=len(anggota),
        jumlah_ditetapkan=jumlah_ditetapkan,
        jumlah_dalam_pengisian=jumlah_draft,
        jumlah_belum_dinilai=jumlah_belum,
    )


# =========================================================
# EDIT DESKRIPSI MANUAL
# =========================================================

@penilaian_peminatan_bp.route(
    '/penilaian-peminatan/<int:peminatan_id>/deskripsi/<int:siswa_id>',
    methods=['POST']
)
def perbarui_deskripsi_penilaian_peminatan(
    peminatan_id,
    siswa_id
):
    """
    Mengubah deskripsi saja.

    Nilai indikator, predikat akhir, status pengesahan,
    dan identitas pengesah tidak diubah oleh route ini.
    """

    user, guru, peminatan, tahun_aktif, error = (
        _validasi_pembina_peminatan(peminatan_id)
    )

    if error:
        return error

    try:
        siswa = next(
            (
                item for item in peminatan.anggota
                if item.id == siswa_id
            ),
            None
        )

        if not siswa:
            raise ValueError(
                'Peserta didik tidak ditemukan dalam program ini.'
            )

        penilaian = PenilaianKegiatan.query.filter_by(
            siswa_id=siswa.id,
            peminatan_id=peminatan.id,
            ekskul_id=None,
            tahun_pelajaran=tahun_aktif.kode
        ).first()

        if not penilaian:
            raise ValueError(
                'Data penilaian peserta didik belum tersedia.'
            )

        if (penilaian.status or '').strip().lower() != 'disahkan':
            raise ValueError(
                'Deskripsi manual hanya dapat diubah '
                'setelah penilaian disahkan.'
            )

        teks_deskripsi = (
            request.form.get('deskripsi') or ''
        ).strip()

        if not teks_deskripsi:
            raise ValueError(
                'Deskripsi tidak boleh kosong.'
            )

        indikator = _indikator_peminatan(peminatan.id)

        if not indikator:
            raise ValueError(
                'Indikator penilaian tidak ditemukan.'
            )

        detail_deskripsi = _detail_deskripsi_dari_penilaian(
            penilaian,
            indikator
        )

        if any(
            not item['predikat']
            for item in detail_deskripsi
        ):
            raise ValueError(
                'Penilaian indikator belum lengkap. '
                'Deskripsi belum dapat diubah.'
            )

        snapshot_sekarang = _snapshot_predikat_peminatan(
            detail_deskripsi
        )

        status_lama = _ambil_status_deskripsi(penilaian)
        snapshot_lama = status_lama.get('snapshot')

        # Jika snapshot lama berbeda, berarti nilai indikator
        # sudah tidak sama dengan kondisi saat deskripsi dibuat.
        if (
            snapshot_lama is not None
            and snapshot_lama != snapshot_sekarang
        ):
            penilaian.deskripsi = (
                _deskripsi_otomatis_peminatan(detail_deskripsi)
            )

            penilaian.deskripsi_template = (
                _simpan_status_deskripsi(
                    'auto',
                    snapshot_sekarang
                )
            )

            db.session.commit()

            flash(
                'Predikat indikator telah berubah. '
                'Deskripsi otomatis diperbarui. '
                'Silakan periksa kembali sebelum mengubahnya.',
                'warning'
            )

            return redirect(
                url_for(
                    'penilaian_peminatan.rekap_penilaian_peminatan',
                    peminatan_id=peminatan.id
                )
            )

        penilaian.deskripsi = teks_deskripsi
        penilaian.deskripsi_template = (
            _simpan_status_deskripsi(
                'manual',
                snapshot_sekarang
            )
        )

        db.session.commit()

        flash(
            'Deskripsi penilaian berhasil diperbarui.',
            'success'
        )

    except ValueError as exc:
        db.session.rollback()
        flash(str(exc), 'warning')

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            'Gagal memperbarui deskripsi penilaian Peminatan.'
        )

        flash(
            'Terjadi kesalahan saat memperbarui deskripsi.',
            'danger'
        )

    return redirect(
        url_for(
            'penilaian_peminatan.rekap_penilaian_peminatan',
            peminatan_id=peminatan.id
        )
    )


def _formula_deskripsi_excel_dinamis(
    baris,
    indikator,
    baris_meta
):
    """
    Deskripsi dinamis menggunakan formula Excel standar.
    Mendukung deskripsi manual selama predikat tidak berubah.
    """

    kolom_awal = 4
    kolom_akhir = kolom_awal + len(indikator) - 1

    rentang_indikator = (
        f'D{baris}:'
        f'{get_column_letter(kolom_akhir)}{baris}'
    )

    kode_saat_ini = '&"|"&'.join(
        f'{get_column_letter(kolom_awal + i)}{baris}'
        for i in range(len(indikator))
    )

    referensi_mode = f"'_metadata'!$F${baris_meta}"
    referensi_snapshot = f"'_metadata'!$G${baris_meta}"
    referensi_deskripsi = f"'_metadata'!$H${baris_meta}"

    klausa = [
        f"'_metadata'!M{baris_meta}",
        f"'_metadata'!N{baris_meta}",
        f"'_metadata'!O{baris_meta}",
        f"'_metadata'!P{baris_meta}",
    ]

    m, n, o, p = klausa

    gabungan = (
        f'{m}'
        f'&IF(AND({m}<>"",{n}<>""),", serta ","")'
        f'&{n}'
        f'&IF(AND({o}<>"",OR({m}<>"",{n}<>"")),'
        f'", serta ","")'
        f'&{o}'
        f'&IF(AND({p}<>"",OR({m}<>"",{n}<>"",{o}<>"")),'
        f'", serta ","")'
        f'&{p}'
    )

    formula_otomatis = (
        f'IF(COUNTA({rentang_indikator})=0,"",'
        f'IF({gabungan}="","",'
        f'"Peserta didik "&{gabungan}&"."))'
    )

    return (
        f'=IF('
        f'AND('
        f'{referensi_mode}="manual",'
        f'{kode_saat_ini}={referensi_snapshot}'
        f'),'
        f'{referensi_deskripsi},'
        f'{formula_otomatis}'
        f')'
    )

# =========================================================
# TEMPLATE EXCEL
# =========================================================

def _buat_template_excel_peminatan(
    peminatan,
    tahun_aktif,
    indikator
):
    wb = Workbook()
    ws = wb.active
    ws.title = 'Penilaian Peminatan'

    hijau = '176B50'
    putih = 'FFFFFF'

    jumlah_indikator = len(indikator)

    kolom_predikat_akhir = 4 + jumlah_indikator
    kolom_deskripsi = kolom_predikat_akhir + 1

    huruf_predikat_akhir = get_column_letter(
        kolom_predikat_akhir
    )

    huruf_deskripsi = get_column_letter(
        kolom_deskripsi
    )

    # -----------------------------------------------------
    # IDENTITAS PROGRAM
    # -----------------------------------------------------

    ws.merge_cells(
        start_row=1,
        start_column=1,
        end_row=1,
        end_column=kolom_deskripsi
    )

    ws['A1'] = 'PENILAIAN KELAS PEMINATAN'
    ws['A1'].font = Font(
        bold=True,
        size=16,
        color=putih
    )
    ws['A1'].fill = PatternFill(
        'solid',
        fgColor=hijau
    )
    ws['A1'].alignment = Alignment(
        horizontal='center',
        vertical='center'
    )

    ws.row_dimensions[1].height = 32

    identitas = [
        ('A3', 'PROGRAM PEMINATAN', 'B3', peminatan.nama),
        ('A4', 'TAHUN PELAJARAN', 'B4', tahun_aktif.nama),
        (
            'A5',
            'PEMBINA',
            'B5',
            peminatan.pembina.nama if peminatan.pembina else ''
        ),
    ]

    for label_cell, label, value_cell, value in identitas:
        ws[label_cell] = label
        ws[label_cell].font = Font(
            bold=True,
            color=hijau
        )

        ws[value_cell] = value
        ws[value_cell].font = Font(
            bold=True,
            color='26352E'
        )

    # -----------------------------------------------------
    # HEADER TABEL
    # -----------------------------------------------------

    header_row = 7

    headers = [
        'NO',
        'NISN',
        'NAMA',
    ]

    headers.extend([
        f'I{nomor}'
        for nomor in range(1, jumlah_indikator + 1)
    ])

    headers.extend([
        'KESIMPULAN PREDIKAT',
        'DESKRIPSI AUTO',
    ])

    for kolom, judul in enumerate(headers, start=1):
        cell = ws.cell(
            row=header_row,
            column=kolom,
            value=judul
        )

        cell.font = Font(
            bold=True,
            color=putih
        )

        cell.fill = PatternFill(
            'solid',
            fgColor=hijau
        )

        cell.alignment = Alignment(
            horizontal='center',
            vertical='center',
            wrap_text=True
        )

    ws.row_dimensions[header_row].height = 32

    # -----------------------------------------------------
    # KETERANGAN INDIKATOR
    # -----------------------------------------------------

    for nomor, item in enumerate(indikator, start=1):
        kolom = 3 + nomor

        cell = ws.cell(
            row=6,
            column=kolom,
            value=item.nama_indikator
        )

        cell.font = Font(
            italic=True,
            color='64756B',
            size=9
        )

        cell.alignment = Alignment(
            horizontal='center',
            wrap_text=True
        )

    # -----------------------------------------------------
    # DATA ANGGOTA DAN PENILAIAN TERSIMPAN
    # -----------------------------------------------------

    anggota = _anggota_peminatan_urut(peminatan)

    daftar_penilaian = (
        PenilaianKegiatan.query
        .filter_by(
            peminatan_id=peminatan.id,
            ekskul_id=None,
            tahun_pelajaran=tahun_aktif.kode
        )
        .all()
    )

    penilaian_per_siswa = {
        item.siswa_id: item
        for item in daftar_penilaian
    }
    metadata_deskripsi = []

    for nomor, siswa in enumerate(anggota, start=1):
        baris = header_row + nomor
        penilaian = penilaian_per_siswa.get(siswa.id)

        ws.cell(baris, 1, nomor)
        ws.cell(baris, 2, siswa.nisn or '')
        ws.cell(baris, 3, siswa.nama or '')

        detail_per_indikator = {}

        if penilaian:
            for detail in penilaian.detail_nilai:
                if detail.indikator_id is not None:
                    detail_per_indikator[
                        detail.indikator_id
                    ] = detail

        detail_untuk_deskripsi = []

        for urutan, item in enumerate(indikator):
            kolom = 4 + urutan
            detail = detail_per_indikator.get(item.id)

            predikat = (
                (detail.predikat or '').strip()
                if detail else ''
            )

            kode = PREDIKAT_KE_KODE_PEMINATAN.get(
                predikat,
                ''
            )

            ws.cell(
                baris,
                kolom,
                kode
            )

            detail_untuk_deskripsi.append({
                'nama_indikator': item.nama_indikator,
                'predikat': predikat
            })

        predikat_akhir = (
            (penilaian.predikat or '').strip()
            if penilaian else ''
        )

        kode_predikat_akhir = (
            PREDIKAT_KE_KODE_PEMINATAN.get(
                predikat_akhir,
                ''
            )
        )

        ws.cell(
            baris,
            kolom_predikat_akhir,
            kode_predikat_akhir
        )

        
        # -------------------------------------------------
        # DESKRIPSI DINAMIS DENGAN FORMULA EXCEL
        # -------------------------------------------------

        status_deskripsi = _ambil_status_deskripsi(
            penilaian
        )

        snapshot_sekarang = _snapshot_predikat_peminatan(
            detail_untuk_deskripsi
        )

        snapshot_tersimpan = status_deskripsi.get(
            'snapshot'
        )

        mode_manual_valid = (
            penilaian is not None
            and status_deskripsi.get('mode') == 'manual'
            and snapshot_tersimpan == snapshot_sekarang
            and bool((penilaian.deskripsi or '').strip())
        )

        # Simpan kode predikat sesuai urutan indikator.
        snapshot_kode = '|'.join(
            PREDIKAT_KE_KODE_PEMINATAN.get(
                str(detail.get('predikat') or '').strip(),
                ''
            )
            for detail in detail_untuk_deskripsi
        )

        # Metadata per peserta didik.
        metadata_deskripsi.append({
            'siswa_id': siswa.id,
            'nisn': siswa.nisn or '',
            'mode': (
                'manual'
                if mode_manual_valid
                else 'auto'
            ),
            'snapshot': (
                snapshot_kode
                if mode_manual_valid
                else ''
            ),
            'deskripsi': (
                penilaian.deskripsi.strip()
                if mode_manual_valid
                else ''
            )
        })

        # Baris metadata dimulai dari baris 2.
        baris_meta = nomor + 1

        cell_deskripsi = ws.cell(
            baris,
            kolom_deskripsi
        )

        cell_deskripsi.value = (
            _formula_deskripsi_excel_dinamis(
                baris,
                indikator,
                baris_meta
            )
        )

        # Sel berisi formula, bukan teks biasa.
        cell_deskripsi.number_format = 'General'

        cell_deskripsi.alignment = Alignment(
            vertical='top',
            wrap_text=True
        )

        
        # -------------------------------------------------
        # FORMAT SEL TANPA PROTEKSI
        # -------------------------------------------------

        for kolom in range(1, kolom_deskripsi + 1):
            cell = ws.cell(baris, kolom)

            # NO dan NISN: tengah, posisi atas.
            if kolom in (1, 2):
                cell.alignment = Alignment(
                    horizontal='center',
                    vertical='top',
                    wrap_text=True
                )

            # NAMA: rata kiri, posisi atas.
            elif kolom == 3:
                cell.alignment = Alignment(
                    horizontal='left',
                    vertical='top',
                    wrap_text=True
                )

            # Kolom predikat: tengah.
            elif 4 <= kolom <= kolom_predikat_akhir:
                cell.fill = PatternFill(
                    'solid',
                    fgColor='EAF6EE'
                )

                cell.alignment = Alignment(
                    horizontal='center',
                    vertical='center'
                )

            # Deskripsi: kiri, atas, dan Wrap Text.
            elif kolom == kolom_deskripsi:
                cell.alignment = Alignment(
                    horizontal='left',
                    vertical='top',
                    wrap_text=True
                )

    # -----------------------------------------------------
    # PROTEKSI SEL
    # -----------------------------------------------------
    baris_pertama_data = header_row + 1
    baris_terakhir_data = header_row + len(anggota)

    for baris in ws.iter_rows(
        min_row=1,
        max_row=baris_terakhir_data,
        min_col=1,
        max_col=kolom_deskripsi
    ):
        for cell in baris:
            cell.protection = Protection(
                locked=True,
                hidden=False
            )

    for baris in range(
        baris_pertama_data,
        baris_terakhir_data + 1
    ):
        for kolom in range(
            4,
            kolom_predikat_akhir + 1
        ):
            ws.cell(
                row=baris,
                column=kolom
            ).protection = Protection(
                locked=False,
                hidden=False
            )

    ws.protection = SheetProtection(
        sheet=True,
        objects=True,
        scenarios=True,

        selectLockedCells=False,
        selectUnlockedCells=False,

        formatCells=True,
        formatColumns=True,
        formatRows=True,

        insertColumns=True,
        insertRows=True,
        insertHyperlinks=True,

        deleteColumns=True,
        deleteRows=True,

        sort=True,
        autoFilter=True,
        pivotTables=True
    )

    # -----------------------------------------------------
    # DROPDOWN PREDIKAT
    # -----------------------------------------------------

    validasi = DataValidation(
        type='list',
        formula1='"BSB,BSH,MB,PB"',
        allow_blank=True
    )

    validasi.error = (
        'Gunakan kode BSB, BSH, MB, atau PB.'
    )
    validasi.errorTitle = 'Predikat tidak valid'

    validasi.prompt = (
        'BSB = Berkembang Sangat Baik; '
        'BSH = Berkembang Sesuai Harapan; '
        'MB = Mulai Berkembang; '
        'PB = Perlu Bimbingan.'
    )
    validasi.promptTitle = 'Pilihan predikat'

    ws.add_data_validation(validasi)

    baris_akhir = header_row + len(anggota)

    if baris_akhir > header_row:
        for kolom in range(4, kolom_predikat_akhir + 1):
            huruf = get_column_letter(kolom)

            validasi.add(
                f'{huruf}{header_row + 1}:'
                f'{huruf}{baris_akhir}'
            )

    
    # -----------------------------------------------------
    # LEBAR KOLOM DAN TAMPILAN
    # -----------------------------------------------------

    ws.column_dimensions['A'].width = 7
    ws.column_dimensions['B'].width = 20
    ws.column_dimensions['C'].width = 30

    for kolom in range(4, kolom_predikat_akhir + 1):
        ws.column_dimensions[
            get_column_letter(kolom)
        ].width = 19

    # Kolom deskripsi dibuat lebih lebar.
    ws.column_dimensions[
        huruf_deskripsi
    ].width = 75

    # Aktifkan Wrap Text dan perataan atas.
    for baris in range(
        header_row + 1,
        baris_akhir + 1
    ):
        cell = ws.cell(
            row=baris,
            column=kolom_deskripsi
        )

        cell.alignment = Alignment(
            horizontal='left',
            vertical='top',
            wrap_text=True
        )

        # Tinggi baris awal agar deskripsi nyaman dibaca.
        ws.row_dimensions[baris].height = 60

    ws.freeze_panes = 'D8'

    ws.auto_filter.ref = (
        f'A{header_row}:{huruf_deskripsi}{baris_akhir}'
    )

    # -----------------------------------------------------
    # PETUNJUK
    # -----------------------------------------------------

    petunjuk = wb.create_sheet('Petunjuk')

    petunjuk.append(['KODE', 'KETERANGAN'])

    for kode, nama in KODE_PREDIKAT_PEMINATAN.items():
        petunjuk.append([kode, nama])

    petunjuk.append([
        'PETUNJUK',
        'Isi seluruh indikator dan kesimpulan predikat.'
    ])

    petunjuk.append([
        '',
        'Gunakan kode BSB, BSH, MB, atau PB pada kolom penilaian.'
    ])

    petunjuk.append([
        '',
        'Kolom DESKRIPSI AUTO dibuat oleh sistem dan tidak perlu diedit.'
    ])

    petunjuk.append([
        '',
        'Deskripsi diperbarui otomatis jika predikat indikator berubah.'
    ])

    petunjuk.append([
        '',
        'Perubahan deskripsi manual dilakukan melalui aplikasi.'
    ])

    petunjuk.append([
        '',
        'Jangan mengubah NISN, nama peserta didik, atau urutan kolom.'
    ])

    petunjuk.column_dimensions['A'].width = 18
    petunjuk.column_dimensions['B'].width = 75

    for cell in petunjuk[1]:
        cell.font = Font(
            bold=True,
            color=putih
        )
        cell.fill = PatternFill(
            'solid',
            fgColor=hijau
        )

    petunjuk.protection = SheetProtection(
        sheet=True,
        objects=True,
        scenarios=True,
        selectLockedCells=False,
        selectUnlockedCells=False
    )

    
    # -----------------------------------------------------
    # METADATA TERSEMBUNYI
    # -----------------------------------------------------

    meta = wb.create_sheet('_metadata')
    meta.sheet_state = 'veryHidden'

    meta.protection = SheetProtection(
        sheet=True,
        objects=True,
        scenarios=True,
        selectLockedCells=False,
        selectUnlockedCells=False
    )

    # Identitas template.
    meta['A1'] = 'peminatan_id'
    meta['B1'] = peminatan.id

    meta['A2'] = 'tahun_pelajaran'
    meta['B2'] = tahun_aktif.kode

    meta['A3'] = 'jumlah_indikator'
    meta['B3'] = jumlah_indikator

    # Identitas indikator.
    for nomor, item in enumerate(indikator, start=1):
        meta.cell(
            row=3 + nomor,
            column=1,
            value=item.id
        )

        meta.cell(
            row=3 + nomor,
            column=2,
            value=item.nama_indikator
        )
    
    meta['D1'] = 'siswa_id'
    meta['E1'] = 'nisn'
    meta['F1'] = 'mode_deskripsi'
    meta['G1'] = 'snapshot_predikat'
    meta['H1'] = 'deskripsi_manual'

    # Helper aspek dan klausa deskripsi otomatis.
    for kolom, nama in enumerate(
        [
            'aspek_BSB',
            'aspek_BSH',
            'aspek_MB',
            'aspek_PB',
            'klausa_BSB',
            'klausa_BSH',
            'klausa_MB',
            'klausa_PB',
        ],
        start=9
    ):
        meta.cell(row=1, column=kolom, value=nama)


    for nomor, data in enumerate(
        metadata_deskripsi,
        start=2
    ):
        meta.cell(
            row=nomor,
            column=4,
            value=data['siswa_id']
        )

        meta.cell(
            row=nomor,
            column=5,
            value=data['nisn']
        )

        meta.cell(
            row=nomor,
            column=6,
            value=data['mode']
        )

        meta.cell(
            row=nomor,
            column=7,
            value=data['snapshot']
        )

        meta.cell(
            row=nomor,
            column=8,
            value=data['deskripsi']
        )

        # -------------------------------------------------
        # HELPER FORMULA DESKRIPSI
        # -------------------------------------------------
        
        baris_excel = header_row + (nomor - 1)

        daftar_kode = ['BSB', 'BSH', 'MB', 'PB']

        # -------------------------------------------------
        # HELPER ASPEK BERDASARKAN PREDIKAT
        # -------------------------------------------------

        for indeks, kode in enumerate(daftar_kode):
            bagian_aspek = []

            for urutan, item in enumerate(indikator):
                kolom_excel = get_column_letter(4 + urutan)

                nama_aspek = (
                    (item.nama_indikator or '').strip()
                )

                if nama_aspek:
                    nama_aspek = (
                        nama_aspek[0].lower()
                        + nama_aspek[1:]
                    )

                nama_aspek = nama_aspek.replace('"', '""')

                # PENTING:
                # Referensikan sheet Penilaian Peminatan secara eksplisit.
                referensi_nilai = (
                    f"'Penilaian Peminatan'!"
                    f'{kolom_excel}{baris_excel}'
                )

                bagian_aspek.append(
                    f'IF('
                    f'{referensi_nilai}="{kode}",'
                    f'"{nama_aspek}, ",'
                    f'""'
                    f')'
                )

            ekspresi_aspek = '&'.join(bagian_aspek)

            # Kolom I:L menyimpan daftar aspek.
            kolom_helper_aspek = 9 + indeks
            huruf_helper_aspek = get_column_letter(
                kolom_helper_aspek
            )

            meta.cell(
                row=nomor,
                column=kolom_helper_aspek,
                value=(
                    f'=IF('
                    f'LEN({ekspresi_aspek})>0,'
                    f'LEFT({ekspresi_aspek},'
                    f'LEN({ekspresi_aspek})-2),'
                    f'""'
                    f')'
                )
            )

        # -------------------------------------------------
        # HELPER KLAUSA DESKRIPSI
        # -------------------------------------------------

        daftar_klausa = [
            'menunjukkan penguasaan yang sangat baik pada aspek ',
            'menunjukkan perkembangan sesuai harapan pada aspek ',
            'mulai mengembangkan kemampuan pada aspek ',
            'masih memerlukan pendampingan untuk mengembangkan aspek ',
        ]

        for indeks, teks_klausa in enumerate(daftar_klausa):
            huruf_aspek = get_column_letter(9 + indeks)
            kolom_klausa = 13 + indeks

            teks_klausa = teks_klausa.replace('"', '""')

            meta.cell(
                row=nomor,
                column=kolom_klausa,
                value=(
                    f'=IF('
                    f'{huruf_aspek}{nomor}<>"",'
                    f'"{teks_klausa}"&{huruf_aspek}{nomor},'
                    f'""'
                    f')'
                )
            )

    wb.calculation.fullCalcOnLoad = True
    wb.calculation.forceFullCalc = True
    wb.calculation.calcMode = 'auto'


    output = BytesIO()

    wb.save(output)
    output.seek(0)

    return output

# =========================================================
# DOWNLOAD TEMPLATE EXCEL
# =========================================================

@penilaian_peminatan_bp.route(
    '/penilaian-peminatan/<int:peminatan_id>/template-excel',
    methods=['GET']
)
def download_template_excel_peminatan(peminatan_id):

    user, guru, peminatan, tahun_aktif, error = (
        _validasi_pembina_peminatan(peminatan_id)
    )

    if error:
        return error

    try:
        indikator = _indikator_peminatan(peminatan.id)

        if not indikator:
            indikator = pastikan_indikator_peminatan(
                peminatan
            )
            db.session.commit()

        if not indikator:
            flash(
                'Program belum memiliki indikator aktif.',
                'warning'
            )
            return _redirect_daftar_peminatan()

        output = _buat_template_excel_peminatan(
            peminatan,
            tahun_aktif,
            indikator
        )

        nama_file = (
            f'Template_Penilaian_Peminatan_'
            f'{peminatan.id}.xlsx'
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

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            'Gagal membuat template Excel Peminatan.'
        )

        flash(
            'Template Excel gagal dibuat.',
            'danger'
        )

        return _redirect_daftar_peminatan()


# =========================================================
# IMPORT EXCEL
# =========================================================

@penilaian_peminatan_bp.route(
    '/penilaian-peminatan/<int:peminatan_id>/import-excel',
    methods=['POST']
)
def import_penilaian_peminatan_excel(peminatan_id):

    user, guru, peminatan, tahun_aktif, error = (
        _validasi_pembina_peminatan(peminatan_id)
    )

    if error:
        return error

    url_rekap = url_for(
        'penilaian_peminatan.rekap_penilaian_peminatan',
        peminatan_id=peminatan.id
    )

    file_excel = request.files.get('file_excel')

    if not file_excel or not file_excel.filename:
        flash(
            'Pilih file Excel terlebih dahulu.',
            'warning'
        )
        return redirect(url_rekap)

    if not file_excel.filename.lower().endswith('.xlsx'):
        flash(
            'Format file harus berupa .xlsx.',
            'warning'
        )
        return redirect(url_rekap)

    try:
        wb = load_workbook(
            file_excel,
            data_only=False
        )

        if (
            'Penilaian Peminatan' not in wb.sheetnames
            or '_metadata' not in wb.sheetnames
        ):
            raise ValueError(
                'File bukan template Penilaian Peminatan terbaru. '
                'Unduh ulang template Excel.'
            )

        ws = wb['Penilaian Peminatan']
        meta = wb['_metadata']

        # -------------------------------------------------
        # VALIDASI METADATA
        # -------------------------------------------------

        if meta['A1'].value != 'peminatan_id':
            raise ValueError(
                'Metadata template tidak valid.'
            )

        if int(meta['B1'].value or 0) != peminatan.id:
            raise ValueError(
                'Template berasal dari program peminatan berbeda.'
            )

        if str(meta['B2'].value or '') != tahun_aktif.kode:
            raise ValueError(
                'Template berasal dari tahun pelajaran berbeda.'
            )

        # -------------------------------------------------
        # VALIDASI INDIKATOR
        # -------------------------------------------------

        indikator = _indikator_peminatan(peminatan.id)

        if not indikator:
            raise ValueError(
                'Program tidak memiliki indikator aktif.'
            )

        jumlah_indikator = len(indikator)

        if int(meta['B3'].value or 0) != jumlah_indikator:
            raise ValueError(
                'Jumlah indikator telah berubah. '
                'Unduh template terbaru.'
            )

        for nomor, item in enumerate(indikator, start=1):
            id_lama = meta.cell(
                row=3 + nomor,
                column=1
            ).value

            nama_lama = meta.cell(
                row=3 + nomor,
                column=2
            ).value

            if (
                int(id_lama or 0) != item.id
                or str(nama_lama or '') != item.nama_indikator
            ):
                raise ValueError(
                    'Daftar indikator telah berubah. '
                    'Unduh template terbaru.'
                )

        # -------------------------------------------------
        # VALIDASI HEADER
        # -------------------------------------------------

        header_row = 7

        kolom_predikat_akhir = 4 + jumlah_indikator
        kolom_deskripsi = kolom_predikat_akhir + 1

        header_wajib = [
            'NO',
            'NISN',
            'NAMA',
        ]

        header_wajib.extend([
            f'I{nomor}'
            for nomor in range(1, jumlah_indikator + 1)
        ])

        header_wajib.extend([
            'KESIMPULAN PREDIKAT',
            'DESKRIPSI AUTO',
        ])

        header_excel = [
            str(
                ws.cell(
                    row=header_row,
                    column=kolom
                ).value or ''
            ).strip().upper()
            for kolom in range(1, len(header_wajib) + 1)
        ]

        if header_excel != header_wajib:
            raise ValueError(
                'Struktur kolom template telah berubah. '
                'Gunakan template asli.'
            )

        # -------------------------------------------------
        # SIAPKAN ANGGOTA
        # -------------------------------------------------

        anggota = _anggota_peminatan_urut(peminatan)

        anggota_by_nisn = {}

        for siswa in anggota:
            nisn = str(siswa.nisn or '').strip()

            if not nisn:
                continue

            if nisn in anggota_by_nisn:
                raise ValueError(
                    f'Terdapat NISN ganda pada anggota program: {nisn}.'
                )

            anggota_by_nisn[nisn] = siswa

        # -------------------------------------------------
        # BACA DAN VALIDASI SELURUH BARIS
        # -------------------------------------------------

        data_import = []
        nisn_terpakai = set()

        for nomor_baris in range(
            header_row + 1,
            ws.max_row + 1
        ):
            nisn = str(
                ws.cell(
                    row=nomor_baris,
                    column=2
                ).value or ''
            ).strip()

            if not nisn:
                continue

            if nisn in nisn_terpakai:
                raise ValueError(
                    f'NISN {nisn} tercantum lebih dari satu kali.'
                )

            nisn_terpakai.add(nisn)

            siswa = anggota_by_nisn.get(nisn)

            if not siswa:
                raise ValueError(
                    f'NISN {nisn} tidak ditemukan '
                    'dalam anggota program peminatan ini.'
                )

            nama_excel = str(
                ws.cell(
                    row=nomor_baris,
                    column=3
                ).value or ''
            ).strip()

            if nama_excel.casefold() != (
                (siswa.nama or '').strip().casefold()
            ):
                raise ValueError(
                    f'Nama peserta dengan NISN {nisn} '
                    'tidak sesuai dengan data sekolah.'
                )

            nilai_indikator = []
            detail_deskripsi = []

            for urutan, item in enumerate(indikator):
                kolom = 4 + urutan

                kode = str(
                    ws.cell(
                        row=nomor_baris,
                        column=kolom
                    ).value or ''
                ).strip().upper()

                if kode not in KODE_PREDIKAT_PEMINATAN:
                    raise ValueError(
                        f'Predikat indikator "{item.nama_indikator}" '
                        f'untuk {siswa.nama} belum valid. '
                        'Gunakan BSB, BSH, MB, atau PB.'
                    )

                predikat = KODE_PREDIKAT_PEMINATAN[kode]

                nilai_indikator.append(
                    (item, predikat)
                )

                detail_deskripsi.append({
                    'nama_indikator': item.nama_indikator,
                    'predikat': predikat
                })

            kode_akhir = str(
                ws.cell(
                    row=nomor_baris,
                    column=kolom_predikat_akhir
                ).value or ''
            ).strip().upper()

            if kode_akhir not in KODE_PREDIKAT_PEMINATAN:
                raise ValueError(
                    f'Kesimpulan predikat untuk {siswa.nama} '
                    'belum valid. Gunakan BSB, BSH, MB, atau PB.'
                )

            predikat_akhir = (
                KODE_PREDIKAT_PEMINATAN[kode_akhir]
            )

            # -------------------------------------------------
            # DESKRIPSI: DIBUAT DI PYTHON, BUKAN DARI EXCEL
            # -------------------------------------------------

            snapshot_baru = _snapshot_predikat_peminatan(
                detail_deskripsi
            )

            deskripsi_otomatis = (
                _deskripsi_otomatis_peminatan(
                    detail_deskripsi
                )
            )

            if not deskripsi_otomatis:
                raise ValueError(
                    f'Deskripsi otomatis gagal dibuat untuk {siswa.nama}.'
                )

            penilaian_lama = PenilaianKegiatan.query.filter_by(
                siswa_id=siswa.id,
                peminatan_id=peminatan.id,
                ekskul_id=None,
                tahun_pelajaran=tahun_aktif.kode
            ).first()

            status_deskripsi_lama = _ambil_status_deskripsi(
                penilaian_lama
            )

            snapshot_lama = status_deskripsi_lama.get('snapshot')
            mode_lama = status_deskripsi_lama.get('mode', 'auto')

            manual_tetap = (
                penilaian_lama is not None
                and mode_lama == 'manual'
                and snapshot_lama is not None
                and snapshot_lama == snapshot_baru
                and bool((penilaian_lama.deskripsi or '').strip())
            )

            if manual_tetap:
                deskripsi_final = penilaian_lama.deskripsi.strip()
                mode_final = 'manual'
            else:
                deskripsi_final = deskripsi_otomatis
                mode_final = 'auto'

            metadata_deskripsi = _simpan_status_deskripsi(
                mode_final,
                snapshot_baru
            )

            # Kolom DESKRIPSI AUTO sengaja tidak dibaca.
            # Isinya hanya informasi untuk Pembina.

            data_import.append({
                'siswa': siswa,
                'nilai_indikator': nilai_indikator,
                'predikat_akhir': predikat_akhir,
                'deskripsi': deskripsi_final,
                'deskripsi_template': metadata_deskripsi
            })

        if not data_import:
            raise ValueError(
                'Tidak ada data peserta didik yang dapat diimpor.'
            )

        # -------------------------------------------------
        # SIMPAN / PERBARUI PENILAIAN
        # -------------------------------------------------

        waktu_simpan = datetime.utcnow()

        jumlah_dibuat = 0
        jumlah_diperbarui = 0

        for data in data_import:
            siswa = data['siswa']

            penilaian = PenilaianKegiatan.query.filter_by(
                siswa_id=siswa.id,
                peminatan_id=peminatan.id,
                ekskul_id=None,
                tahun_pelajaran=tahun_aktif.kode
            ).first()

            if penilaian:
                jumlah_diperbarui += 1

                for detail in list(penilaian.detail_nilai):
                    db.session.delete(detail)

            else:
                jumlah_dibuat += 1

                penilaian = PenilaianKegiatan(
                    siswa_id=siswa.id,
                    ekskul_id=None,
                    peminatan_id=peminatan.id,
                    tahun_pelajaran=tahun_aktif.kode,
                    dibuat_oleh=user.id
                )

                db.session.add(penilaian)
                db.session.flush()

            for item, predikat in data['nilai_indikator']:
                detail = DetailPenilaianKegiatan(
                    penilaian_id=penilaian.id,
                    indikator_id=item.id,
                    nama_indikator=item.nama_indikator,
                    bobot=0,
                    nilai=None,
                    predikat=predikat,
                    urutan=item.urutan
                )

                db.session.add(detail)

            penilaian.nilai_akhir = None
            penilaian.predikat = data['predikat_akhir']
            penilaian.deskripsi = data['deskripsi']
            penilaian.deskripsi_template = (
                data['deskripsi_template']
            )

            penilaian.status = 'disahkan'
            penilaian.disahkan_oleh = user.id
            penilaian.disahkan_pada = waktu_simpan

        db.session.commit()

        flash(
            'Import penilaian Peminatan berhasil. '
            f'{len(data_import)} peserta diproses, '
            f'{jumlah_dibuat} penilaian baru dibuat, '
            f'{jumlah_diperbarui} penilaian diperbarui.',
            'success'
        )

    except ValueError as exc:
        db.session.rollback()

        flash(
            str(exc),
            'warning'
        )

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            'Gagal mengimpor penilaian Peminatan dari Excel.'
        )

        flash(
            'Terjadi kesalahan saat mengimpor file Excel. '
            'Tidak ada perubahan yang disimpan.',
            'danger'
        )

    return redirect(url_rekap)
