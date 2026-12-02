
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
    TujuanPembelajaran,
    CapaianTP,
    NilaiTP,
    PenilaianTP,
    Penilaian,
    Siswa,
    RiwayatKelas,
    RentangKetercapaianTP
)

from routes.sections.guru.kelola_tp import (
    get_guru_tp_context,
    get_penugasan_tp_valid
)

from decimal import Decimal


# =========================================================
# BLUEPRINT REKAP CAPAIAN TP
# =========================================================

rekap_capaian_tp_bp = Blueprint(
    'rekap_capaian_tp',
    __name__,
    url_prefix='/nilai/guru'
)

# =========================================================
# FUNGSI KATEGORI DINAMIS
# =========================================================

def cari_kategori_capaian(nilai, daftar_rentang):

    if nilai is None:
        return None

    nilai = Decimal(str(nilai))

    for rentang in daftar_rentang:

        nilai_min = Decimal(str(rentang.nilai_min))
        nilai_max = Decimal(str(rentang.nilai_max))

        if nilai_min <= nilai <= nilai_max:
            return rentang.nama_kategori

    return None

# =========================================================
# HALAMAN UTAMA REKAP CAPAIAN TP
# =========================================================

@rekap_capaian_tp_bp.route(
    '/penugasan/<int:penugasan_id>/rekap-capaian-tp',
    methods=['GET']
)
def index(penugasan_id):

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
        flash('Penugasan tidak ditemukan atau bukan hak akses Anda.', 'danger')
        return redirect(url_for('input_nilai_guru.index'))

    # -----------------------------------------------------
    # 3. AMBIL SISWA KELAS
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

    siswa_ids = [s.id for s in daftar_siswa]

    # -----------------------------------------------------
    # 4. AMBIL SELURUH TP PADA PENUGASAN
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

    tp_ids = [tp.id for tp in daftar_tp]

    # -----------------------------------------------------
    # 5. AMBIL DATA CAPAIAN
    # -----------------------------------------------------

    daftar_capaian = []

    if siswa_ids and tp_ids:

        daftar_capaian = (
            CapaianTP.query
            .filter(
                CapaianTP.tujuan_pembelajaran_id.in_(tp_ids),
                CapaianTP.siswa_id.in_(siswa_ids)
            )
            .all()
        )

    capaian_map = {
        (item.tujuan_pembelajaran_id, item.siswa_id): item
        for item in daftar_capaian
    }

    
    # -----------------------------------------------------
    # 6. AMBIL RENTANG KETERCAPAIAN PENUGASAN
    # -----------------------------------------------------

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

    # -----------------------------------------------------
    # 7. SUSUN REKAP SETIAP TP BERDASARKAN RENTANG
    # -----------------------------------------------------

    rekap_tp = []

    for tp in daftar_tp:

        capaian_siswa = [
            capaian_map.get((tp.id, siswa.id))
            for siswa in daftar_siswa
        ]

        total_dinilai = sum(
            1 for item in capaian_siswa
            if item and item.nilai_rata_rata is not None
        )

        total_belum_dinilai = (
            len(daftar_siswa) - total_dinilai
        )

        # Statistik kategori mengikuti pengaturan database.
        # Statistik dihitung langsung dari nilai rata-rata
        # menggunakan rentang kategori terbaru.

        statistik_kategori = []

        for rentang in daftar_rentang:

            nilai_min = Decimal(str(rentang.nilai_min))
            nilai_max = Decimal(str(rentang.nilai_max))

            jumlah_kategori = sum(
                1
                for item in capaian_siswa
                if (
                    item
                    and item.nilai_rata_rata is not None
                    and nilai_min <= Decimal(str(item.nilai_rata_rata)) <= nilai_max
                )
            )

            statistik_kategori.append({
                'nama_kategori': rentang.nama_kategori,
                'nilai_min': rentang.nilai_min,
                'nilai_max': rentang.nilai_max,
                'jumlah': jumlah_kategori
            })

        rekap_tp.append({
            'tp': tp,
            'total_siswa': len(daftar_siswa),
            'total_dinilai': total_dinilai,
            'total_belum_dinilai': total_belum_dinilai,
            'statistik_kategori': statistik_kategori,

            'persentase_dinilai': (
                round(total_dinilai / len(daftar_siswa) * 100, 1)
                if daftar_siswa else 0
            )
        })


    # -----------------------------------------------------
    # 7. RINGKASAN KESELURUHAN
    # -----------------------------------------------------

    total_tp = len(daftar_tp)

    total_capaian = len(daftar_capaian)

    total_capaian_dinilai = sum(
        1 for item in daftar_capaian
        if item.nilai_rata_rata is not None
    )

    return render_template(
        'sections/guru/rekap_capaian_tp.html',

        user=user,
        guru=guru,
        tahun_aktif=tahun_aktif,

        penugasan=penugasan,
        daftar_siswa=daftar_siswa,
        rekap_tp=rekap_tp,
        daftar_rentang=daftar_rentang,

        total_siswa=len(daftar_siswa),
        total_tp=total_tp,
        total_capaian=total_capaian,
        total_capaian_dinilai=total_capaian_dinilai,

        active_page='nilai_guru',
        halaman_aktif='utama'
    )


# =========================================================
# DETAIL CAPAIAN SATU TP
# =========================================================

@rekap_capaian_tp_bp.route(
    '/penugasan/<int:penugasan_id>/rekap-capaian-tp/<int:tp_id>',
    methods=['GET']
)
def detail(penugasan_id, tp_id):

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
    # 3. VALIDASI TP
    # -----------------------------------------------------

    tp = TujuanPembelajaran.query.filter_by(
        id=tp_id,
        pengaturan_mapel_kelas_id=penugasan.id
    ).first()

    if not tp:
        flash('Tujuan Pembelajaran tidak ditemukan.', 'danger')
        return redirect(url_for(
            'rekap_capaian_tp.index',
            penugasan_id=penugasan.id
        ))

    # -----------------------------------------------------
    # 4. AMBIL SISWA KELAS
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

    siswa_ids = [s.id for s in daftar_siswa]

    # -----------------------------------------------------
    # 5. AMBIL REKAP CAPAIAN
    # -----------------------------------------------------

    daftar_capaian = []

    if siswa_ids:

        daftar_capaian = (
            CapaianTP.query
            .filter(
                CapaianTP.tujuan_pembelajaran_id == tp.id,
                CapaianTP.siswa_id.in_(siswa_ids)
            )
            .all()
        )

    capaian_map = {
        item.siswa_id: item
        for item in daftar_capaian
    }

    # -----------------------------------------------------
    # 6. AMBIL BUKTI PENILAIAN
    # Hanya penilaian aktif dan ditutup.
    # -----------------------------------------------------

    daftar_nilai = []

    if siswa_ids:

        daftar_nilai = (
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
                Penilaian.tanggal.asc(),
                Penilaian.id.asc(),
                NilaiTP.siswa_id.asc()
            )
            .all()
        )


    # -----------------------------------------------------
    # 6A. AMBIL SELURUH PENILAIAN YANG TERHUBUNG KE TP
    # -----------------------------------------------------

    daftar_penilaian_tp = (
        db.session.query(PenilaianTP)
        .join(
            Penilaian,
            PenilaianTP.penilaian_id == Penilaian.id
        )
        .options(
            joinedload(PenilaianTP.penilaian)
        )
        .filter(
            PenilaianTP.tujuan_pembelajaran_id == tp.id,
            Penilaian.pengaturan_mapel_kelas_id == penugasan.id,
            Penilaian.guru_id == guru.id,
            Penilaian.tahun_pelajaran == tahun_aktif.kode
        )
        .order_by(
            Penilaian.tanggal.asc(),
            Penilaian.id.asc()
        )
        .all()
    )

    # -----------------------------------------------------
    # 7. KELOMPOKKAN BUKTI NILAI PER SISWA
    # -----------------------------------------------------

    nilai_per_siswa = {
        siswa_id: []
        for siswa_id in siswa_ids
    }

    for item in daftar_nilai:

        nilai_per_siswa.setdefault(
            item.siswa_id, []
        ).append(item)

    # -----------------------------------------------------
    # AMBIL RENTANG KETERCAPAIAN PENUGASAN
    # -----------------------------------------------------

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
    # 8. SUSUN DATA PENILAIAN PER SISWA
    # =====================================================

    rekap_siswa = {}

    for siswa in daftar_siswa:

        capaian = capaian_map.get(siswa.id)

        # Indeks nilai berdasarkan penilaian_tp_id
        nilai_map = {
            nilai.penilaian_tp_id: nilai
            for nilai in nilai_per_siswa.get(siswa.id, [])
        }

        daftar_bukti = []

        for pemetaan in daftar_penilaian_tp:

            penilaian = pemetaan.penilaian
            nilai_obj = nilai_map.get(pemetaan.id)

            nilai_terisi = (
                nilai_obj is not None
                and nilai_obj.nilai is not None
            )

            jenis = (penilaian.jenis or 'penilaian').lower()

            jenis_label = {
                'tugas': 'Tugas',
                'formatif': 'Formatif',
                'sumatif': 'Sumatif',
                'kuis': 'Kuis',
                'praktik': 'Praktik',
                'praktikum': 'Praktikum',
                'proyek': 'Proyek',
                'pts': 'PTS',
                'pas': 'PAS',
                'uts': 'UTS',
                'uas': 'UAS'
            }.get(
                jenis,
                jenis.replace('_', ' ').title()
            )

            daftar_bukti.append({
                'penilaian_id': penilaian.id,
                'penilaian_tp_id': pemetaan.id,
                'nama_penilaian': penilaian.judul,
                'jenis_penilaian': jenis_label,
                'tanggal': penilaian.tanggal,

                'nilai': nilai_obj.nilai if nilai_terisi else None,
                'catatan': nilai_obj.catatan if nilai_obj else None,

                'sudah_dinilai': nilai_terisi,

                'status_penilaian': penilaian.status,

                'status_label': {
                    'draft': 'Draft - Belum Masuk Rekap',
                    'aktif': 'Aktif - Masuk Rekap',
                    'ditutup': 'Ditutup - Masuk Rekap'
                }.get(
                    penilaian.status,
                    penilaian.status.title()
                ),

                'masuk_rekap': penilaian.status in ['aktif', 'ditutup'],

                'bisa_input': penilaian.status != 'ditutup'
            })

        total_bukti = len(daftar_bukti)

        total_bukti_terisi = sum(
            1 for bukti in daftar_bukti
            if bukti['sudah_dinilai']
        )

        rekap_siswa[siswa.id] = {
            'siswa': siswa,
            'capaian': capaian,

            'kategori_capaian': cari_kategori_capaian(
                capaian.nilai_rata_rata if capaian else None,
                daftar_rentang
            ),

            'daftar_nilai': daftar_bukti,
            'total_bukti': total_bukti,
            'total_bukti_terisi': total_bukti_terisi,
            'total_bukti_kosong': total_bukti - total_bukti_terisi
        }



    # =========================================================
    # 9. HITUNG STATISTIK DETAIL
    # =========================================================

    total_dinilai = sum(
        1 for item in rekap_siswa.values()
        if item['capaian']
        and item['capaian'].nilai_rata_rata is not None
    )

    total_belum_dinilai = len(daftar_siswa) - total_dinilai

    return render_template(
        'sections/guru/detail_rekap_capaian_tp.html',

        user=user,
        guru=guru,
        tahun_aktif=tahun_aktif,

        penugasan=penugasan,
        tp=tp,

        daftar_siswa=daftar_siswa,
        rekap_siswa=rekap_siswa,
        daftar_rentang=daftar_rentang,
        total_siswa=len(daftar_siswa),
        total_dinilai=total_dinilai,
        total_belum_dinilai=total_belum_dinilai,
        active_page='nilai_guru',
        halaman_aktif='utama'
    )
