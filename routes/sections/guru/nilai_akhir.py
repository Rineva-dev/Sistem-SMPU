
from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    flash,
    request
)

from sqlalchemy.orm import joinedload

from models import (
    db,
    PengaturanMapelKelas,
    MataPelajaran,
    Siswa,
    RiwayatKelas,
    DeskripsiRaporMapel
)

import hashlib
import json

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

def buat_hash_sumber_deskripsi(data_rapor):

    sumber = {
        'hasil_akhir': data_rapor.get('hasil_akhir', {}),
        'capaian_tp': data_rapor.get('capaian_tp', {}),
        'identitas': {
            'nama_mata_pelajaran': (
                data_rapor.get('identitas', {}).get(
                    'nama_mata_pelajaran'
                )
            )
        }
    }

    data_json = json.dumps(
        sumber,
        ensure_ascii=False,
        sort_keys=True,
        default=str
    )

    return hashlib.sha256(
        data_json.encode('utf-8')
    ).hexdigest()

def ambil_atau_perbarui_deskripsi(
    penugasan,
    siswa,
    data_rapor,
    user
):

    deskripsi_db = (
        DeskripsiRaporMapel.query
        .filter_by(
            pengaturan_mapel_kelas_id=penugasan.id,
            siswa_id=siswa.id
        )
        .first()
    )

    hash_sumber = buat_hash_sumber_deskripsi(
        data_rapor
    )

    # -------------------------------------------------
    # 1. DESKRIPSI SUDAH DIEDIT ATAU DIBUAT MANUAL
    # -------------------------------------------------

    if deskripsi_db and deskripsi_db.status_deskripsi in (
        'diedit_guru',
        'manual'
    ):

        return deskripsi_db.deskripsi

    # -------------------------------------------------
    # 2. DESKRIPSI OTOMATIS MASIH SAMA DENGAN SUMBER
    # -------------------------------------------------

    if (
        deskripsi_db
        and deskripsi_db.status_deskripsi == 'ai'
        and deskripsi_db.sumber_data_hash == hash_sumber
    ):

        return deskripsi_db.deskripsi

    # -------------------------------------------------
    # 3. BUAT ATAU PERBARUI DESKRIPSI OTOMATIS
    # -------------------------------------------------

    deskripsi_baru = generate_deskripsi_otomatis(
        data_rapor
    )

    if deskripsi_db:

        deskripsi_db.deskripsi = deskripsi_baru
        deskripsi_db.sumber_data_hash = hash_sumber
        deskripsi_db.status_deskripsi = 'ai'
        deskripsi_db.diperbarui_oleh = user.id

    else:

        deskripsi_db = DeskripsiRaporMapel(
            pengaturan_mapel_kelas_id=penugasan.id,
            siswa_id=siswa.id,
            deskripsi=deskripsi_baru,
            sumber_data_hash=hash_sumber,
            status_deskripsi='ai',
            dibuat_oleh=user.id,
            diperbarui_oleh=user.id
        )

        db.session.add(deskripsi_db)

    db.session.commit()

    return deskripsi_baru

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
            'status_deskripsi': None,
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
            # AMBIL ATAU PERBARUI DESKRIPSI RAPOR
            # ---------------------------------------------

            try:

                deskripsi = ambil_atau_perbarui_deskripsi(
                    penugasan=penugasan,
                    siswa=siswa,
                    data_rapor=data_rapor,
                    user=user
                )

                item_rekap['deskripsi'] = deskripsi

                deskripsi_db = (
                    DeskripsiRaporMapel.query
                    .filter_by(
                        pengaturan_mapel_kelas_id=penugasan.id,
                        siswa_id=siswa.id
                    )
                    .first()
                )

                item_rekap['status_deskripsi'] = (
                    deskripsi_db.status_deskripsi
                    if deskripsi_db else None
                )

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

# =========================================================
# SIMPAN DESKRIPSI RAPOR HASIL EDIT GURU
# =========================================================

@nilai_akhir_bp.route(
    '/<int:penugasan_id>/<int:siswa_id>/simpan-deskripsi',
    methods=['POST']
)
def simpan_deskripsi(penugasan_id, siswa_id):

    user, guru, tahun_aktif, response = (
        get_guru_penilaian_context()
    )

    if response:
        return response

    if not tahun_aktif:
        flash('Tahun pelajaran belum aktif.', 'warning')
        return redirect(url_for('nilai_akhir.index'))

    penugasan = get_penugasan_valid(
        penugasan_id,
        guru,
        tahun_aktif
    )

    if not penugasan:
        flash('Penugasan tidak valid.', 'danger')
        return redirect(url_for('nilai_akhir.index'))

    siswa = (
        Siswa.query
        .join(
            RiwayatKelas,
            RiwayatKelas.siswa_id == Siswa.id
        )
        .filter(
            Siswa.id == siswa_id,
            RiwayatKelas.kelas_id == penugasan.kelas_id,
            RiwayatKelas.tahun_pelajaran == penugasan.tahun_pelajaran
        )
        .first()
    )

    if not siswa:
        flash('Peserta didik tidak ditemukan.', 'danger')
        return redirect(
            url_for(
                'nilai_akhir.detail',
                penugasan_id=penugasan.id
            )
        )

    deskripsi = request.form.get(
        'deskripsi', ''
    ).strip()

    mode = request.form.get(
        'mode_deskripsi', 'diedit_guru'
    )

    if not deskripsi:
        flash('Deskripsi tidak boleh kosong.', 'warning')
        return redirect(
            url_for(
                'nilai_akhir.detail',
                penugasan_id=penugasan.id
            )
        )

    if mode not in ('diedit_guru', 'manual'):
        mode = 'diedit_guru'

    deskripsi_db = (
        DeskripsiRaporMapel.query
        .filter_by(
            pengaturan_mapel_kelas_id=penugasan.id,
            siswa_id=siswa.id
        )
        .first()
    )

    if not deskripsi_db:

        deskripsi_db = DeskripsiRaporMapel(
            pengaturan_mapel_kelas_id=penugasan.id,
            siswa_id=siswa.id,
            deskripsi=deskripsi,
            status_deskripsi=mode,
            dibuat_oleh=user.id,
            diperbarui_oleh=user.id
        )

        db.session.add(deskripsi_db)

    else:

        deskripsi_db.deskripsi = deskripsi
        deskripsi_db.status_deskripsi = mode
        deskripsi_db.diperbarui_oleh = user.id

    try:

        db.session.commit()

        flash(
            'Deskripsi capaian berhasil disimpan.',
            'success'
        )

    except Exception as e:

        db.session.rollback()

        print(
            'ERROR SIMPAN DESKRIPSI RAPOR:',
            repr(e)
        )

        flash(
            'Deskripsi gagal disimpan.',
            'danger'
        )

    return redirect(
        url_for(
            'nilai_akhir.detail',
            penugasan_id=penugasan.id
        )
    )

# =========================================================
# GENERATE ULANG DESKRIPSI RAPOR
# =========================================================

@nilai_akhir_bp.route(
    '/<int:penugasan_id>/<int:siswa_id>/generate-deskripsi',
    methods=['POST']
)
def generate_ulang_deskripsi(penugasan_id, siswa_id):

    user, guru, tahun_aktif, response = (
        get_guru_penilaian_context()
    )

    if response:
        return response

    if not tahun_aktif:
        flash('Tahun pelajaran belum aktif.', 'warning')
        return redirect(url_for('nilai_akhir.index'))

    penugasan = get_penugasan_valid(
        penugasan_id,
        guru,
        tahun_aktif
    )

    if not penugasan:
        flash('Penugasan tidak valid.', 'danger')
        return redirect(url_for('nilai_akhir.index'))

    siswa = (
        Siswa.query
        .join(
            RiwayatKelas,
            RiwayatKelas.siswa_id == Siswa.id
        )
        .filter(
            Siswa.id == siswa_id,
            RiwayatKelas.kelas_id == penugasan.kelas_id,
            RiwayatKelas.tahun_pelajaran == penugasan.tahun_pelajaran
        )
        .first()
    )

    if not siswa:
        flash('Peserta didik tidak ditemukan.', 'danger')
        return redirect(
            url_for(
                'nilai_akhir.detail',
                penugasan_id=penugasan.id
            )
        )

    try:

        data_rapor = kumpulkan_data_rapor_mapel(
            penugasan_id=penugasan.id,
            siswa_id=siswa.id
        )

        data_rapor.setdefault(
            'identitas', {}
        )['pengaturan_mapel_kelas_id'] = penugasan.id

        # Buat deskripsi berdasarkan nilai terbaru.
        deskripsi_baru = generate_deskripsi_otomatis(
            data_rapor
        )

        hash_sumber = buat_hash_sumber_deskripsi(
            data_rapor
        )

        deskripsi_db = (
            DeskripsiRaporMapel.query
            .filter_by(
                pengaturan_mapel_kelas_id=penugasan.id,
                siswa_id=siswa.id
            )
            .first()
        )

        if not deskripsi_db:

            deskripsi_db = DeskripsiRaporMapel(
                pengaturan_mapel_kelas_id=penugasan.id,
                siswa_id=siswa.id,
                deskripsi=deskripsi_baru,
                sumber_data_hash=hash_sumber,
                status_deskripsi='ai',
                dibuat_oleh=user.id,
                diperbarui_oleh=user.id
            )

            db.session.add(deskripsi_db)

        else:

            # Timpa deskripsi sebelumnya, termasuk hasil edit manual.
            deskripsi_db.deskripsi = deskripsi_baru
            deskripsi_db.sumber_data_hash = hash_sumber
            deskripsi_db.status_deskripsi = 'ai'
            deskripsi_db.diperbarui_oleh = user.id

        db.session.commit()

        flash(
            f'Deskripsi {siswa.nama} berhasil dibuat ulang berdasarkan nilai terbaru.',
            'success'
        )

    except ValueError as e:

        db.session.rollback()

        flash(str(e), 'warning')

    except Exception as e:

        db.session.rollback()

        print(
            'ERROR GENERATE ULANG DESKRIPSI:',
            repr(e)
        )

        flash(
            'Terjadi kesalahan saat membuat ulang deskripsi.',
            'danger'
        )

    return redirect(
        url_for(
            'nilai_akhir.detail',
            penugasan_id=penugasan.id
        )
    )