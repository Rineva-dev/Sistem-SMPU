
from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    flash
)

from sqlalchemy.orm import joinedload

from models import (
    db,
    PengaturanMapelKelas,
    MataPelajaran,
    Siswa,
    RiwayatKelas
)

from routes.sections.guru.input_nilai import (
    get_guru_penilaian_context,
    query_penugasan_valid,
    get_penugasan_valid,
    kumpulkan_data_rapor_mapel,
    generate_deskripsi_otomatis
)

nilai_akhir_bp = Blueprint(
    'nilai_akhir',
    __name__,
    url_prefix='/guru/nilai-akhir'
)


# =========================================================
# HALAMAN DAFTAR PENUGASAN NILAI AKHIR
# =========================================================

@nilai_akhir_bp.route('/', methods=['GET'])
def index():

    user, guru, tahun_aktif, response = (
        get_guru_penilaian_context()
    )

    if response:
        return response

    if not tahun_aktif:
        return render_template(
            'sections/guru/nilai_akhir.html',
            user=user,
            guru=guru,
            tahun_aktif=None,
            daftar_penugasan=[],
            total_kelas=0,
            total_mapel=0,
            active_page='nilai_akhir',
            halaman_aktif='utama'
        )

    daftar_penugasan = (
        query_penugasan_valid(guru, tahun_aktif)
        .order_by(
            PengaturanMapelKelas.kelas_id.asc(),
            MataPelajaran.nama_pelajaran.asc()
        )
        .all()
    )

    total_kelas = len({
        item.kelas_id
        for item in daftar_penugasan
    })

    total_mapel = len({
        item.mata_pelajaran_id
        for item in daftar_penugasan
    })

    return render_template(
        'sections/guru/nilai_akhir.html',
        user=user,
        guru=guru,
        tahun_aktif=tahun_aktif,
        daftar_penugasan=daftar_penugasan,
        total_kelas=total_kelas,
        total_mapel=total_mapel,
        active_page='nilai_akhir',
        halaman_aktif='utama'
    )


# =========================================================
# REKAP NILAI AKHIR SELURUH SISWA
# =========================================================

@nilai_akhir_bp.route('/<int:penugasan_id>', methods=['GET'])
def detail(penugasan_id):

    # -----------------------------------------------------
    # 1. VALIDASI AKUN GURU
    # -----------------------------------------------------

    user, guru, tahun_aktif, response = (
        get_guru_penilaian_context()
    )

    if response:
        return response

    if not tahun_aktif:
        flash(
            'Tahun pelajaran belum aktif.',
            'warning'
        )
        return redirect(
            url_for('nilai_akhir.index')
        )

    # -----------------------------------------------------
    # 2. VALIDASI PENUGASAN
    # -----------------------------------------------------

    penugasan = get_penugasan_valid(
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
            url_for('nilai_akhir.index')
        )

    # -----------------------------------------------------
    # 3. AMBIL SISWA SESUAI KELAS DAN TAHUN PELAJARAN
    # -----------------------------------------------------

    daftar_siswa = (
        Siswa.query
        .join(
            RiwayatKelas,
            RiwayatKelas.siswa_id == Siswa.id
        )
        .filter(
            RiwayatKelas.kelas_id == penugasan.kelas_id,
            RiwayatKelas.tahun_pelajaran
            == penugasan.tahun_pelajaran
        )
        .order_by(
            Siswa.nama.asc()
        )
        .all()
    )

    # -----------------------------------------------------
    # 4. KUMPULKAN NILAI DAN DESKRIPSI SETIAP SISWA
    # -----------------------------------------------------

    daftar_rekap = []

    total_lengkap = 0
    total_belum_lengkap = 0
    total_deskripsi_berhasil = 0

    for siswa in daftar_siswa:

        item_rekap = {
            'siswa': siswa,
            'data_rapor': None,
            'hasil_akhir': None,
            'deskripsi': None,
            'pesan': None,
            'lengkap': False
        }

        try:

            # ---------------------------------------------
            # KUMPULKAN DATA RAPOR
            # ---------------------------------------------

            data_rapor = kumpulkan_data_rapor_mapel(
                penugasan_id=penugasan.id,
                siswa_id=siswa.id
            )

            data_rapor.setdefault(
                'identitas', {}
            )['pengaturan_mapel_kelas_id'] = penugasan.id

            item_rekap['data_rapor'] = data_rapor

            hasil_akhir = data_rapor.get(
                'hasil_akhir', {}
            )

            item_rekap['hasil_akhir'] = hasil_akhir

            item_rekap['lengkap'] = bool(
                hasil_akhir.get('lengkap')
            )

            if item_rekap['lengkap']:
                total_lengkap += 1
            else:
                total_belum_lengkap += 1

            # ---------------------------------------------
            # GENERATE DESKRIPSI OTOMATIS
            # ---------------------------------------------

            try:

                deskripsi = generate_deskripsi_otomatis(
                    data_rapor
                )

                item_rekap['deskripsi'] = deskripsi
                total_deskripsi_berhasil += 1

            except ValueError as e:

                item_rekap['pesan'] = str(e)

        except ValueError as e:

            item_rekap['pesan'] = str(e)
            total_belum_lengkap += 1

        except Exception as e:

            db.session.rollback()

            print(
                f'ERROR REKAP NILAI AKHIR SISWA {siswa.id}:',
                repr(e)
            )

            item_rekap['pesan'] = (
                'Terjadi kesalahan saat mengolah data siswa.'
            )

            total_belum_lengkap += 1

        daftar_rekap.append(item_rekap)

    # -----------------------------------------------------
    # 5. TAMPILKAN HALAMAN REKAP
    # -----------------------------------------------------

    return render_template(
        'sections/guru/nilai_akhir_detail.html',
        user=user,
        guru=guru,
        tahun_aktif=tahun_aktif,
        penugasan=penugasan,
        daftar_rekap=daftar_rekap,
        total_siswa=len(daftar_siswa),
        total_lengkap=total_lengkap,
        total_belum_lengkap=total_belum_lengkap,
        total_deskripsi_berhasil=total_deskripsi_berhasil,
        active_page='nilai_akhir',
        halaman_aktif='utama'
    )
