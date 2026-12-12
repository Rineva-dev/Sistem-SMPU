
from datetime import datetime

from flask import (
    Blueprint,
    render_template,
    session,
    redirect,
    url_for,
    request,
    flash,
    current_app,
)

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


# Indikator awal berdasarkan jenis program.
# Indikator hanya dibuat ketika program belum memiliki indikator.
# Setelah dibuat, indikator tidak akan ditimpa otomatis.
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

# Program yang belum dikenali menggunakan indikator umum.
INDIKATOR_PEMINATAN_UMUM = [
    'Pemahaman Materi',
    'Penguasaan Keterampilan',
    'Penerapan Pengetahuan',
    'Kreativitas dan Inisiatif',
    'Pemecahan Masalah',
]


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
    """Validasi akun Pembina Peminatan dan periode aktif."""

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
    """
    Memeriksa apakah Pembina Peminatan memiliki izin
    untuk mengelola indikator program binaannya.
    """

    if not user:
        return False

    izin = HakAksesPengguna.query.filter_by(
        user_id=user.id,
        kode_akses='kelola_indikator_peminatan',
        aktif=True
    ).first()

    return izin is not None

def _validasi_pembina_peminatan(peminatan_id):
    """Pastikan program benar-benar milik pembina yang login."""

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
    """
    Menentukan indikator awal berdasarkan nama program.

    Fungsi ini hanya digunakan ketika program belum memiliki
    indikator sama sekali.
    """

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
    """
    Membuat indikator awal hanya jika program belum memilikinya.

    Tidak menghapus atau menimpa indikator yang sudah ada.
    """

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

    for urutan, nama in enumerate(
        daftar_nama,
        start=1
    ):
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


def _deskripsi_otomatis_peminatan(detail_nilai):
    """
    Menyusun deskripsi berdasarkan indikator aktif dan
    predikat yang diperoleh peserta didik.

    Tidak bergantung pada nama atau jenis program tertentu.
    """

    kelompok_capaian = {
        'Berkembang Sangat Baik': [],
        'Berkembang Sesuai Harapan': [],
        'Mulai Berkembang': [],
        'Perlu Bimbingan': [],
    }

    for detail in detail_nilai:
        nama = (detail.nama_indikator or '').strip()
        predikat = (detail.predikat or '').strip()

        if not nama or predikat not in kelompok_capaian:
            continue

        # Huruf pertama dibuat kecil agar sesuai dengan
        # susunan kalimat deskripsi.
        nama_aspek = nama[0].lower() + nama[1:]

        kelompok_capaian[predikat].append(nama_aspek)

    kalimat = []

    aspek_sangat_baik = _gabungkan_frasa(
        kelompok_capaian['Berkembang Sangat Baik']
    )

    aspek_sesuai = _gabungkan_frasa(
        kelompok_capaian['Berkembang Sesuai Harapan']
    )

    aspek_mulai = _gabungkan_frasa(
        kelompok_capaian['Mulai Berkembang']
    )

    aspek_bimbingan = _gabungkan_frasa(
        kelompok_capaian['Perlu Bimbingan']
    )

    # Capaian sangat baik
    if aspek_sangat_baik:
        kalimat.append(
            'memiliki penguasaan yang sangat baik pada aspek '
            + aspek_sangat_baik
        )

    # Capaian sesuai harapan
    if aspek_sesuai:
        kalimat.append(
            'menunjukkan kemampuan sesuai harapan pada aspek '
            + aspek_sesuai
        )

    # Capaian mulai berkembang
    if aspek_mulai:
        kalimat.append(
            'mulai menunjukkan perkembangan pada aspek '
            + aspek_mulai
        )

    # Capaian yang memerlukan bimbingan
    if aspek_bimbingan:
        kalimat.append(
            'masih memerlukan bimbingan untuk mengembangkan aspek '
            + aspek_bimbingan
        )

    if not kalimat:
        return ''

    # Menggabungkan seluruh capaian menjadi satu paragraf
    if len(kalimat) == 1:
        isi_deskripsi = kalimat[0]

    elif len(kalimat) == 2:
        isi_deskripsi = (
            kalimat[0] + ', serta ' + kalimat[1]
        )

    else:
        isi_deskripsi = (
            '; '.join(kalimat[:-1])
            + '; serta '
            + kalimat[-1]
        )

    deskripsi = (
        'Peserta didik '
        + isi_deskripsi
        + '.'
    )

    return deskripsi



# =========================================================
# DAFTAR PROGRAM UNTUK PENILAIAN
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

    # Hak untuk mengatur indikator berlaku pada seluruh
    # program yang menjadi binaan Pembina tersebut.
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

            # Hak pengaturan indikator.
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
        indikator = pastikan_indikator_peminatan(
            peminatan
        )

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

        terkunci = status_db == 'disahkan'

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

        if terkunci:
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

        # Indikator aktif untuk formulir penilaian.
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
        jumlah_terkunci = 0

        waktu_simpan = datetime.utcnow()

        for siswa in anggota:
            penilaian = penilaian_per_siswa.get(siswa.id)

            # Penilaian yang sudah disahkan tidak boleh diubah
            # melalui pengiriman formulir biasa.
            if (
                penilaian
                and (penilaian.status or '').strip().lower()
                == 'disahkan'
            ):
                jumlah_terkunci += 1
                continue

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
                    if (penilaian.status or '').strip().lower() != 'disahkan':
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

            if deskripsi_manual:
                penilaian.deskripsi = deskripsi_manual

            elif lengkap:
                penilaian.deskripsi = (
                    _deskripsi_otomatis_peminatan(
                        detail_untuk_deskripsi
                    )
                )

            else:
                penilaian.deskripsi = None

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
            f'{jumlah_dilewati} dilewati, '
            f'{jumlah_terkunci} sudah disahkan dan dikunci.',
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
