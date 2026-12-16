
from flask import Blueprint, render_template, session, redirect, url_for, abort, request, flash
from sqlalchemy import func, or_

from models import (
    db,
    User,
    Guru,
    Kelas,
    TahunPelajaran,
    RiwayatKelas,
    PengaturanMapelKelas,
    Siswa,
    JadwalPelajaran,
    RekapAbsensiRapor,
    JurnalMengajar,
    AbsensiJurnalMengajar,
    ProfilSekolah,
    DeskripsiRaporMapel,
    PenilaianSikapRapor,
    CatatanWaliKelas,
    Ekstrakurikuler,
    Peminatan,
    PenilaianKegiatan,
    PenilaianKarakter,
    PrestasiSiswa
)

from routes.sections.guru.input_nilai import (
    kumpulkan_data_rapor_mapel
)

from routes.sections.wali_kelas.rapor.rapor_absensi import (
    rekap_absensi_rapor,
    ambil_rekap_absensi_final
)

from utils.karakter.indikator import (
    ASPEK_KARAKTER,
    PREDIKAT_KARAKTER
)

rapor_wali_bp = Blueprint(
    'rapor_wali',
    __name__,
    url_prefix='/wali-kelas/rapor'
)


def get_base_tahun(kode_tp):
    """
    Mengambil tahun pelajaran tanpa kode semester.
    Contoh: 2026/2027-1 menjadi 2026/2027.
    """
    if not kode_tp:
        return None

    return kode_tp.split('-')[0].strip()


@rapor_wali_bp.route('/')
def index():

    # -----------------------------------------
    # 1. VALIDASI LOGIN
    # -----------------------------------------
    if not session.get('logged_in'):
        return redirect(url_for('login'))

    if session.get('sistem_mode') != 'sekolah':
        return redirect(url_for('login'))

    user_id = session.get('user_id')

    if not user_id:
        return redirect(url_for('login'))

    user = User.query.get(user_id)

    if not user:
        return redirect(url_for('login'))

    # -----------------------------------------
    # 2. VALIDASI GURU
    # -----------------------------------------
    if not user.guru_id:
        return render_template(
            'sections/wali_kelas/rapor/index.html',
            user=user,
            guru=None,
            tahun_pelajaran=None,
            daftar_kelas=[],
            total_kelas=0,
            total_siswa=0,
            pesan='Akun ini belum terhubung dengan data guru.',
            active_page='rapor_wali',
            halaman_aktif='wali_kelas'
        )

    guru = Guru.query.get(user.guru_id)

    if not guru:
        return render_template(
            'sections/wali_kelas/rapor/index.html',
            user=user,
            guru=None,
            tahun_pelajaran=None,
            daftar_kelas=[],
            total_kelas=0,
            total_siswa=0,
            pesan='Data guru tidak ditemukan.',
            active_page='rapor_wali',
            halaman_aktif='wali_kelas'
        )

    # -----------------------------------------
    # 3. AMBIL TAHUN PELAJARAN AKTIF
    # -----------------------------------------
    tahun_pelajaran = (
        TahunPelajaran.query
        .filter_by(aktif=True)
        .order_by(TahunPelajaran.id.desc())
        .first()
    )

    if not tahun_pelajaran:
        return render_template(
            'sections/wali_kelas/rapor/index.html',
            user=user,
            guru=guru,
            tahun_pelajaran=None,
            daftar_kelas=[],
            total_kelas=0,
            total_siswa=0,
            pesan='Belum ada tahun pelajaran aktif.',
            active_page='rapor_wali',
            halaman_aktif='wali_kelas'
        )

    kode_tp = tahun_pelajaran.kode
    tahun_dasar = get_base_tahun(kode_tp)

    # -----------------------------------------
    # 4. AMBIL KELAS YANG DIAMPU
    # -----------------------------------------
    query_kelas = Kelas.query.filter(
        Kelas.wali_kelas_id == guru.id
    )

    if tahun_dasar:
        query_kelas = query_kelas.filter(
            Kelas.tahun_pelajaran == tahun_dasar
        )

    daftar_kelas = query_kelas.order_by(
        Kelas.nama_kelas.asc()
    ).all()

    # -----------------------------------------
    # 5. HITUNG SISWA PER KELAS
    #    BERDASARKAN RIWAYAT SEMESTER
    # -----------------------------------------
    total_siswa = 0

    for kelas in daftar_kelas:

        jumlah_siswa = (
            db.session.query(
                func.count(
                    func.distinct(RiwayatKelas.siswa_id)
                )
            )
            .filter(
                RiwayatKelas.kelas_id == kelas.id,
                RiwayatKelas.tahun_pelajaran == kode_tp
            )
            .scalar()
            or 0
        )

        kelas.jumlah_siswa_rapor = jumlah_siswa
        total_siswa += jumlah_siswa

    # -----------------------------------------
    # 6. TAMPILKAN DASHBOARD RAPOR
    # -----------------------------------------
    return render_template(
        'sections/wali_kelas/rapor/index.html',
        user=user,
        guru=guru,
        tahun_pelajaran=tahun_pelajaran,
        daftar_kelas=daftar_kelas,
        total_kelas=len(daftar_kelas),
        total_siswa=total_siswa,
        pesan=None,
        active_page='rapor_wali',
        halaman_aktif='wali_kelas'
    )

@rapor_wali_bp.route('/kelas/<int:kelas_id>')
def daftar_siswa(kelas_id):

    # -----------------------------------------
    # 1. VALIDASI LOGIN
    # -----------------------------------------
    if not session.get('logged_in'):
        return redirect(url_for('login'))

    if session.get('sistem_mode') != 'sekolah':
        return redirect(url_for('login'))

    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('login'))

    user = User.query.get(user_id)
    if not user or not user.guru_id:
        abort(403)

    guru = Guru.query.get(user.guru_id)
    if not guru:
        abort(403)

    # -----------------------------------------
    # 2. TAHUN PELAJARAN AKTIF
    # -----------------------------------------
    tahun_pelajaran = (
        TahunPelajaran.query
        .filter_by(aktif=True)
        .order_by(TahunPelajaran.id.desc())
        .first()
    )

    if not tahun_pelajaran:
        return redirect(url_for('rapor_wali.index'))

    kode_tp = tahun_pelajaran.kode
    tahun_dasar = get_base_tahun(kode_tp)

    # -----------------------------------------
    # 3. VALIDASI KEPEMILIKAN KELAS
    # -----------------------------------------
    kelas = Kelas.query.filter_by(
        id=kelas_id,
        wali_kelas_id=guru.id,
        tahun_pelajaran=tahun_dasar
    ).first()

    if not kelas:
        abort(404)

    # -----------------------------------------
    # 4. AMBIL SISWA BERDASARKAN RIWAYAT
    # -----------------------------------------
    daftar_siswa = (
        db.session.query(Siswa)
        .join(
            RiwayatKelas,
            RiwayatKelas.siswa_id == Siswa.id
        )
        .filter(
            RiwayatKelas.kelas_id == kelas.id,
            RiwayatKelas.tahun_pelajaran == kode_tp
        )
        .order_by(Siswa.nama.asc())
        .all()
    )

    # -----------------------------------------
    # 5. REKAP ABSENSI SEMESTER UNTUK RAPOR
    # -----------------------------------------

    daftar_id_siswa = [
        siswa.id for siswa in daftar_siswa
    ]

    rekap_absensi = rekap_absensi_rapor(
        kelas_id=kelas.id,
        tahun_pelajaran=kode_tp,
        tanggal_mulai=tahun_pelajaran.tanggal_mulai,
        tanggal_selesai=tahun_pelajaran.tanggal_selesai,
        siswa_ids=daftar_id_siswa
    )

    return render_template(
        'sections/wali_kelas/rapor/daftar_siswa.html',
        user=user,
        guru=guru,
        kelas=kelas,
        tahun_pelajaran=tahun_pelajaran,
        daftar_siswa=daftar_siswa,
        rekap_absensi=rekap_absensi,
        total_siswa=len(daftar_siswa),
        active_page='rapor_wali',
        halaman_aktif='wali_kelas'
    )


# =====================================================
# HALAMAN REKAP KEHADIRAN RAPOR
# =====================================================

@rapor_wali_bp.route(
    '/kelas/<int:kelas_id>/rekap-kehadiran',
    methods=['GET', 'POST']
)
def rekap_kehadiran(kelas_id):

    # -----------------------------------------
    # 1. VALIDASI LOGIN
    # -----------------------------------------
    if (
        not session.get('logged_in')
        or session.get('sistem_mode') != 'sekolah'
        or not session.get('user_id')
    ):
        return redirect(url_for('login'))

    user = User.query.get(session.get('user_id'))

    if not user or not user.guru_id:
        abort(403)

    guru = Guru.query.get(user.guru_id)

    if not guru:
        abort(403)

    # -----------------------------------------
    # 2. TAHUN PELAJARAN AKTIF
    # -----------------------------------------
    tahun_pelajaran = (
        TahunPelajaran.query
        .filter_by(aktif=True)
        .order_by(TahunPelajaran.id.desc())
        .first()
    )

    if not tahun_pelajaran:
        abort(404)

    kode_tp = tahun_pelajaran.kode
    tahun_dasar = get_base_tahun(kode_tp)

    # -----------------------------------------
    # 3. VALIDASI KEPEMILIKAN KELAS
    # -----------------------------------------
    kelas = Kelas.query.filter_by(
        id=kelas_id,
        wali_kelas_id=guru.id,
        tahun_pelajaran=tahun_dasar
    ).first()

    if not kelas:
        abort(404)

    # -----------------------------------------
    # 4. AMBIL SISWA SEMESTER AKTIF
    # -----------------------------------------
    daftar_siswa = (
        db.session.query(Siswa)
        .join(
            RiwayatKelas,
            RiwayatKelas.siswa_id == Siswa.id
        )
        .filter(
            RiwayatKelas.kelas_id == kelas.id,
            RiwayatKelas.tahun_pelajaran == kode_tp
        )
        .order_by(Siswa.nama.asc())
        .all()
    )

    siswa_ids = [siswa.id for siswa in daftar_siswa]
    siswa_id_valid = set(siswa_ids)

    # -----------------------------------------
    # 5. SIMPAN KOREKSI WALI KELAS
    # -----------------------------------------
    if request.method == 'POST':

        ids_koreksi = request.form.getlist('koreksi_ids')

        if not ids_koreksi:
            flash(
                'Pilih minimal satu siswa yang ingin dikoreksi.',
                'warning'
            )
            return redirect(
                url_for(
                    'rapor_wali.rekap_kehadiran',
                    kelas_id=kelas.id
                )
            )

        try:
            for id_string in ids_koreksi:

                try:
                    siswa_id = int(id_string)
                except (ValueError, TypeError):
                    continue

                # Pastikan siswa benar-benar anggota kelas
                if siswa_id not in siswa_id_valid:
                    continue

                nilai = {}

                for kategori in ('hadir', 'sakit', 'izin', 'alpha'):
                    nilai[kategori] = int(
                        request.form.get(
                            f'{kategori}_{siswa_id}',
                            0
                        )
                    )

                    if nilai[kategori] < 0:
                        raise ValueError(
                            f'Jumlah {kategori} tidak boleh negatif.'
                        )

                catatan = request.form.get(
                    f'catatan_{siswa_id}',
                    ''
                ).strip()

                # Cari koreksi yang sudah ada
                rekap = RekapAbsensiRapor.query.filter_by(
                    siswa_id=siswa_id,
                    kelas_id=kelas.id,
                    tahun_pelajaran=kode_tp
                ).first()

                # Jika belum ada, buat baru
                if not rekap:
                    rekap = RekapAbsensiRapor(
                        siswa_id=siswa_id,
                        kelas_id=kelas.id,
                        tahun_pelajaran=kode_tp
                    )
                    db.session.add(rekap)

                # Perbarui angka final
                rekap.hadir = nilai['hadir']
                rekap.sakit = nilai['sakit']
                rekap.izin = nilai['izin']
                rekap.alpha = nilai['alpha']
                rekap.catatan = catatan or None
                rekap.diperbarui_oleh = user.id

            db.session.commit()

            flash(
                'Rekap kehadiran berhasil disimpan.',
                'success'
            )

        except (ValueError, TypeError) as e:
            db.session.rollback()
            flash(str(e), 'danger')

        except Exception:
            db.session.rollback()
            flash(
                'Terjadi kesalahan saat menyimpan rekap kehadiran.',
                'danger'
            )

        return redirect(
            url_for(
                'rapor_wali.rekap_kehadiran',
                kelas_id=kelas.id
            )
        )

    # -----------------------------------------
    # 6. AMBIL REKAP FINAL
    # -----------------------------------------
    rekap_absensi = ambil_rekap_absensi_final(
        kelas_id=kelas.id,
        tahun_pelajaran=kode_tp,
        tanggal_mulai=tahun_pelajaran.tanggal_mulai,
        tanggal_selesai=tahun_pelajaran.tanggal_selesai,
        siswa_ids=siswa_ids
    )

    # -----------------------------------------
    # 7. TAMPILKAN HALAMAN
    # -----------------------------------------
    return render_template(
        'sections/wali_kelas/rapor/rekap_kehadiran.html',
        user=user,
        guru=guru,
        kelas=kelas,
        tahun_pelajaran=tahun_pelajaran,
        daftar_siswa=daftar_siswa,
        rekap_absensi=rekap_absensi,
        total_siswa=len(daftar_siswa),
        active_page='rapor_wali',
        halaman_aktif='wali_kelas'
    )

# =====================================================
# KEMBALIKAN REKAP SISWA KE DATA JURNAL
# =====================================================

@rapor_wali_bp.route(
    '/kelas/<int:kelas_id>/rekap-kehadiran/<int:siswa_id>/reset',
    methods=['POST']
)
def reset_rekap_kehadiran(kelas_id, siswa_id):

    if (
        not session.get('logged_in')
        or session.get('sistem_mode') != 'sekolah'
        or not session.get('user_id')
    ):
        return redirect(url_for('login'))

    user = User.query.get(session.get('user_id'))

    if not user or not user.guru_id:
        abort(403)

    tahun_pelajaran = (
        TahunPelajaran.query
        .filter_by(aktif=True)
        .order_by(TahunPelajaran.id.desc())
        .first()
    )

    if not tahun_pelajaran:
        abort(404)

    kelas = Kelas.query.filter_by(
        id=kelas_id,
        wali_kelas_id=user.guru_id,
        tahun_pelajaran=get_base_tahun(tahun_pelajaran.kode)
    ).first()

    if not kelas:
        abort(404)

    anggota = RiwayatKelas.query.filter_by(
        siswa_id=siswa_id,
        kelas_id=kelas.id,
        tahun_pelajaran=tahun_pelajaran.kode
    ).first()

    if not anggota:
        abort(404)

    rekap = RekapAbsensiRapor.query.filter_by(
        siswa_id=siswa_id,
        kelas_id=kelas.id,
        tahun_pelajaran=tahun_pelajaran.kode
    ).first()

    if rekap:
        try:
            db.session.delete(rekap)
            db.session.commit()

            flash(
                'Koreksi dihapus. Rekap kembali mengikuti data jurnal.',
                'success'
            )

        except Exception:
            db.session.rollback()
            flash(
                'Gagal mengembalikan rekap ke data jurnal.',
                'danger'
            )

    return redirect(
        url_for(
            'rapor_wali.rekap_kehadiran',
            kelas_id=kelas.id
        )
    )

@rapor_wali_bp.route('/kelas/<int:kelas_id>/pratinjau-dokumen')
def pratinjau_dokumen(kelas_id):

    # --------------------------------------------------
    # 1. VALIDASI LOGIN
    # --------------------------------------------------
    if (
        not session.get('logged_in')
        or session.get('sistem_mode') != 'sekolah'
        or not session.get('user_id')
    ):
        abort(403)

    user = User.query.get(session.get('user_id'))

    if not user or not user.guru_id:
        abort(403)

    guru = Guru.query.get(user.guru_id)

    if not guru:
        abort(403)

    # --------------------------------------------------
    # 2. TAHUN PELAJARAN AKTIF
    # --------------------------------------------------
    tahun_pelajaran = (
        TahunPelajaran.query
        .filter_by(aktif=True)
        .order_by(TahunPelajaran.id.desc())
        .first()
    )

    if not tahun_pelajaran:
        abort(404)

    kode_tp = tahun_pelajaran.kode
    tahun_dasar = get_base_tahun(kode_tp)

    # --------------------------------------------------
    # 3. VALIDASI KEPEMILIKAN KELAS
    # --------------------------------------------------
    kelas = (
        Kelas.query
        .filter_by(
            id=kelas_id,
            wali_kelas_id=guru.id,
            tahun_pelajaran=tahun_dasar
        )
        .first()
    )

    if not kelas:
        abort(404)

    # --------------------------------------------------
    # 4. JENIS DOKUMEN DAN MODE PREVIEW
    # --------------------------------------------------
    jenis = request.args.get('jenis', 'cover')
    mode = request.args.get('mode', 'single')

    template_dokumen = {
        'cover': 'sections/wali_kelas/rapor/print/cover.html',
        'identitas_siswa': 'sections/wali_kelas/rapor/print/identitas_siswa.html',
        'identitas_sekolah': 'sections/wali_kelas/rapor/print/identitas_sekolah.html',
        'isi_rapor': 'sections/wali_kelas/rapor/print/isi_rapor.html',
        'karakter': 'sections/wali_kelas/rapor/print/karakter.html',
    }

    template = template_dokumen.get(jenis)

    if not template:
        abort(404)

    if mode not in ('single', 'massal'):
        abort(400)

    # --------------------------------------------------
    # 5. UKURAN KERTAS
    # --------------------------------------------------
    ukuran_kertas = request.args.get('ukuran', 'a4').lower()

    ukuran_paper = {
        'a4': '210mm 297mm',
        'f4': '215mm 330mm',
        'legal': '215.9mm 355.6mm'
    }

    if ukuran_kertas not in ukuran_paper:
        ukuran_kertas = 'a4'

        
    # --------------------------------------------------
    # 6. AMBIL SISWA
    # --------------------------------------------------
    siswa = None
    daftar_siswa_preview = []

        # --------------------------------------------------
    # ROSTER RAPOR KARAKTER
    # Semester 2 menjadi acuan kelas dan daftar siswa.
    # Jika belum tersedia, gunakan roster semester 1.
    # --------------------------------------------------

    kode_semester_1 = f'{tahun_dasar}-1'
    kode_semester_2 = f'{tahun_dasar}-2'

    kode_tp_roster = kode_tp

    if jenis == 'karakter':

        jumlah_siswa_semester_2 = (
            RiwayatKelas.query
            .filter_by(
                kelas_id=kelas.id,
                tahun_pelajaran=kode_semester_2
            )
            .count()
        )

        if jumlah_siswa_semester_2:
            kode_tp_roster = kode_semester_2
        else:
            kode_tp_roster = kode_semester_1

    # Identitas Sekolah merupakan dokumen umum.
    # Tidak membutuhkan data siswa.
    if jenis != 'identitas_sekolah':

        if mode == 'massal':

            raw_ids = request.args.get('siswa_ids', '')

            try:
                siswa_ids = list(dict.fromkeys(
                    int(item.strip())
                    for item in raw_ids.split(',')
                    if item.strip()
                ))
            except (TypeError, ValueError):
                abort(400)

            if not siswa_ids:
                abort(400)

            siswa_valid = (
                Siswa.query
                .join(
                    RiwayatKelas,
                    RiwayatKelas.siswa_id == Siswa.id
                )
                .filter(
                    Siswa.id.in_(siswa_ids),
                    RiwayatKelas.kelas_id == kelas.id,
                    RiwayatKelas.tahun_pelajaran == kode_tp_roster
                )
                .all()
            )

            siswa_by_id = {
                item.id: item
                for item in siswa_valid
            }

            if len(siswa_by_id) != len(siswa_ids):
                abort(404)

            daftar_siswa_preview = [
                siswa_by_id[siswa_id]
                for siswa_id in siswa_ids
            ]

        else:

            siswa_id = request.args.get('siswa_id', type=int)

            if not siswa_id:
                abort(400)

            siswa = (
                Siswa.query
                .join(
                    RiwayatKelas,
                    RiwayatKelas.siswa_id == Siswa.id
                )
                .filter(
                    Siswa.id == siswa_id,
                    RiwayatKelas.kelas_id == kelas.id,
                    RiwayatKelas.tahun_pelajaran == kode_tp_roster
                )
                .first()
            )

            if not siswa:
                abort(404)

    # --------------------------------------------------
    # 7. DATA KEPALA SEKOLAH
    # Mengambil identitas langsung dari tabel Guru
    # --------------------------------------------------

    kepala_sekolah = (
        Guru.query
        .join(User, User.guru_id == Guru.id)
        .filter(
            User.aktif.is_(True),
            User.guru_id.isnot(None),
            or_(
                func.lower(func.trim(User.jabatan)) == 'kepala sekolah',
                func.lower(func.trim(Guru.jabatan)) == 'kepala sekolah',
                User.tugas_tambahan.ilike('%kepala sekolah%'),
                Guru.tugas_tambahan.ilike('%kepala sekolah%')
            )
        )
        .first()
    )

    # Susun nama lengkap beserta gelar
    nama_kepala_sekolah = ''

    if kepala_sekolah:

        nama_kepala_sekolah = ' '.join(
            bagian.strip()
            for bagian in [
                kepala_sekolah.gelar_depan or '',
                (kepala_sekolah.nama or '').upper()
            ]
            if bagian and bagian.strip()
        )

        gelar_belakang = (
            kepala_sekolah.gelar_belakang or ''
        ).strip()

        if gelar_belakang:
            nama_kepala_sekolah += ', ' + gelar_belakang

    # --------------------------------------------------
    # DATA WALI KELAS
    # --------------------------------------------------

    nama_wali_kelas = ' '.join(
        bagian for bagian in [
            guru.gelar_depan,
            guru.nama
        ] if bagian
    )

    if guru.gelar_belakang:
        nama_wali_kelas += ', ' + guru.gelar_belakang

    profil_sekolah = ProfilSekolah.query.first()

    tanggal_rapor = (
        profil_sekolah.tanggal_rapor
        if profil_sekolah and profil_sekolah.tanggal_rapor
        else None
    )

    # --------------------------------------------------
    # SUSUN ALAMAT LENGKAP SEKOLAH
    # --------------------------------------------------

    alamat_sekolah = ''

    if profil_sekolah:

        komponen_alamat = [
            profil_sekolah.alamat,
            profil_sekolah.desa_kelurahan,
            profil_sekolah.kecamatan,
            profil_sekolah.kabupaten,
            profil_sekolah.provinsi,
            profil_sekolah.kode_pos
        ]

        alamat_sekolah = ', '.join(
            str(item).strip()
            for item in komponen_alamat
            if item and str(item).strip()
        )

    # --------------------------------------------------
    # 8. DATA NILAI DAN KEHADIRAN RAPOR
    # --------------------------------------------------

    daftar_mapel_rapor = []

    rekap_kehadiran_siswa = {
        'hadir': 0,
        'sakit': 0,
        'izin': 0,
        'alpha': 0
    }

    # Data khusus untuk cetak massal isi rapor.
    data_rapor_massal = []
    daftar_ekskul_rapor = []
    daftar_peminatan_rapor = []

    # Data prestasi peserta didik
    daftar_prestasi_rapor = []

    def siapkan_data_mapel_rapor(penugasan, siswa_id, deskripsi_by_siswa):
        """
        Mengambil nilai dari mekanisme Nilai Akhir dan deskripsi
        dari database DeskripsiRaporMapel.

        Tidak membuat atau memperbarui deskripsi otomatis.
        """

        data_rapor = kumpulkan_data_rapor_mapel(
            penugasan.id,
            siswa_id
        )

        hasil_akhir = (
            data_rapor.get('hasil_akhir') or {}
            if data_rapor else {}
        )

        lengkap = bool(hasil_akhir.get('lengkap'))

        # Ambil nilai dan kategori dari hasil Nilai Akhir
        nilai = hasil_akhir.get('nilai')
        kategori = hasil_akhir.get('kategori')

        # Ambil deskripsi yang benar-benar tersimpan
        record_deskripsi = deskripsi_by_siswa.get(
            (penugasan.id, siswa_id)
        )

        deskripsi = (
            record_deskripsi.deskripsi.strip()
            if (
                record_deskripsi
                and record_deskripsi.deskripsi
                and record_deskripsi.deskripsi.strip()
            )
            else None
        )

        return {
            'mata_pelajaran': penugasan.mata_pelajaran,
            'nama_mapel': (
                penugasan.mata_pelajaran.nama_pelajaran
                if penugasan.mata_pelajaran
                else '—'
            ),
            'nilai': nilai if nilai is not None else None,
            'kategori': kategori or '—',
            'deskripsi': deskripsi,
            'status_deskripsi': (
                record_deskripsi.status_deskripsi
                if record_deskripsi else None
            ),
            'lengkap': lengkap
        }

    penilaian_sikap_siswa = None
    catatan_wali_siswa = ''

    data_karakter = None
    data_karakter_massal = []

    if jenis == 'karakter':

        seluruh_siswa = (
            daftar_siswa_preview
            if mode == 'massal'
            else [siswa]
        )

        seluruh_siswa_ids = [
            item.id for item in seluruh_siswa
        ]

        # Ambil rekaman kedua semester sekaligus.
        daftar_penilaian_karakter = []

        if seluruh_siswa_ids:

            daftar_penilaian_karakter = (
                PenilaianKarakter.query
                .filter(
                    PenilaianKarakter.siswa_id.in_(
                        seluruh_siswa_ids
                    ),
                    PenilaianKarakter.tahun_pelajaran.in_([
                        kode_semester_1,
                        kode_semester_2
                    ])
                )
                .all()
            )

        # Petakan berdasarkan siswa dan semester.
        penilaian_karakter_by_key = {
            (
                item.siswa_id,
                item.tahun_pelajaran
            ): item
            for item in daftar_penilaian_karakter
        }

        def susun_data_karakter(siswa_id):
            """
            Mengambil dua rekaman karakter milik siswa.
            Nilai dan narasi tetap menggunakan data tersimpan.
            """

            return {
                'semester_1': penilaian_karakter_by_key.get(
                    (siswa_id, kode_semester_1)
                ),
                'semester_2': penilaian_karakter_by_key.get(
                    (siswa_id, kode_semester_2)
                )
            }

        if mode == 'single':

            data_karakter = susun_data_karakter(
                siswa.id
            )

        else:

            for siswa_item in daftar_siswa_preview:

                data_karakter_massal.append({
                    'siswa': siswa_item,
                    'data_karakter': susun_data_karakter(
                        siswa_item.id
                    )
                })

    if jenis == 'isi_rapor':

        # Ambil daftar penugasan mapel satu kali saja.
        jadwal_mapel_ids = db.session.query(
            JadwalPelajaran.mata_pelajaran_id
        ).filter(
            JadwalPelajaran.kelas_id == kelas.id,
            JadwalPelajaran.tahun_pelajaran == kode_tp,
            JadwalPelajaran.mata_pelajaran_id.isnot(None)
        ).distinct()

        daftar_penugasan = (
            PengaturanMapelKelas.query
            .filter(
                PengaturanMapelKelas.kelas_id == kelas.id,
                PengaturanMapelKelas.tahun_pelajaran == kode_tp,
                PengaturanMapelKelas.guru_id.isnot(None),
                PengaturanMapelKelas.jumlah_jp > 0,
                PengaturanMapelKelas.mata_pelajaran_id.in_(
                    jadwal_mapel_ids
                )
            )
            .order_by(
                PengaturanMapelKelas.mata_pelajaran_id
            )
            .all()
        )

        # --------------------------------------------------
        # AMBIL DESKRIPSI RAPOR YANG SUDAH TERSIMPAN
        # --------------------------------------------------

        seluruh_siswa = (
            daftar_siswa_preview
            if mode == 'massal'
            else [siswa]
        )

        seluruh_siswa_ids = [
            item.id for item in seluruh_siswa
        ]

        # --------------------------------------------------
        # AMBIL PRESTASI PESERTA DIDIK
        # BERDASARKAN TAHUN PELAJARAN AKTIF
        # --------------------------------------------------

        prestasi_by_siswa = {
            siswa_id: []
            for siswa_id in seluruh_siswa_ids
        }

        if seluruh_siswa_ids:

            daftar_prestasi = (
                PrestasiSiswa.query
                .filter(
                    PrestasiSiswa.siswa_id.in_(seluruh_siswa_ids),
                    PrestasiSiswa.tahun_pelajaran == kode_tp
                )
                .order_by(
                    PrestasiSiswa.tanggal.asc(),
                    PrestasiSiswa.id.asc()
                )
                .all()
            )

            for prestasi in daftar_prestasi:

                prestasi_by_siswa[prestasi.siswa_id].append(
                    prestasi
                )

        # --------------------------------------------------
        # AMBIL KEGIATAN EKSTRAKURIKULER DAN PEMINATAN
        # BERDASARKAN KEANGGOTAAN SISWA
        # --------------------------------------------------

        ekskul_by_siswa = {
            siswa_id: []
            for siswa_id in seluruh_siswa_ids
        }

        peminatan_by_siswa = {
            siswa_id: []
            for siswa_id in seluruh_siswa_ids
        }

        if seluruh_siswa_ids:
            # ----------------------------------------------
            # EKSTRAKURIKULER
            # ----------------------------------------------

            data_ekskul = (
                db.session.query(
                    Siswa.id,
                    Ekstrakurikuler
                )
                .join(Siswa.ekstrakurikuler)
                .filter(
                    Siswa.id.in_(seluruh_siswa_ids),
                    Ekstrakurikuler.tahun_pelajaran == kode_tp
                )
                .order_by(
                    Siswa.id.asc(),
                    Ekstrakurikuler.nama.asc()
                )
                .all()
            )

            for siswa_id, ekskul in data_ekskul:
                ekskul_by_siswa[siswa_id].append({
                    'ekskul_id': ekskul.id,
                    'nama': ekskul.nama,
                    'nilai': None,
                    'predikat': None,
                    'deskripsi': None
                })

            ekskul_ids = list({
                ekskul.id
                for _, ekskul in data_ekskul
            })

            if ekskul_ids:

                daftar_penilaian_ekskul = (
                    PenilaianKegiatan.query
                    .filter(
                        PenilaianKegiatan.siswa_id.in_(seluruh_siswa_ids),
                        PenilaianKegiatan.ekskul_id.in_(ekskul_ids),
                        PenilaianKegiatan.peminatan_id.is_(None),
                        PenilaianKegiatan.tahun_pelajaran == kode_tp,
                        PenilaianKegiatan.status == 'disahkan'
                    )
                    .all()
                )

                penilaian_ekskul_by_key = {
                    (item.siswa_id, item.ekskul_id): item
                    for item in daftar_penilaian_ekskul
                }

                for siswa_id, daftar_kegiatan in ekskul_by_siswa.items():

                    for kegiatan in daftar_kegiatan:

                        penilaian = penilaian_ekskul_by_key.get(
                            (siswa_id, kegiatan['ekskul_id'])
                        )

                        if not penilaian:
                            continue

                        kegiatan['nilai'] = penilaian.nilai_akhir
                        kegiatan['predikat'] = penilaian.predikat
                        kegiatan['deskripsi'] = (
                            penilaian.deskripsi.strip()
                            if penilaian.deskripsi
                            else None
                        )


            # ----------------------------------------------
            # PEMINATAN
            # ----------------------------------------------

            data_peminatan = (
                db.session.query(
                    Siswa.id,
                    Peminatan
                )
                .join(Siswa.peminatan_diikuti)
                .filter(
                    Siswa.id.in_(seluruh_siswa_ids),
                    Peminatan.tahun_pelajaran == kode_tp
                )
                .order_by(
                    Siswa.id.asc(),
                    Peminatan.nama.asc()
                )
                .all()
            )

            for siswa_id, peminatan in data_peminatan:
                peminatan_by_siswa[siswa_id].append({
                    'peminatan_id': peminatan.id,
                    'nama': peminatan.nama,
                    'nilai': None,
                    'predikat': None,
                    'deskripsi': None
                })

            peminatan_ids = list({
                peminatan.id
                for _, peminatan in data_peminatan
            })

            if peminatan_ids:

                daftar_penilaian_peminatan = (
                    PenilaianKegiatan.query
                    .filter(
                        PenilaianKegiatan.siswa_id.in_(seluruh_siswa_ids),
                        PenilaianKegiatan.peminatan_id.in_(peminatan_ids),
                        PenilaianKegiatan.ekskul_id.is_(None),
                        PenilaianKegiatan.tahun_pelajaran == kode_tp,
                        PenilaianKegiatan.status == 'disahkan'
                    )
                    .all()
                )

                penilaian_peminatan_by_key = {
                    (item.siswa_id, item.peminatan_id): item
                    for item in daftar_penilaian_peminatan
                }

                for siswa_id, daftar_kegiatan in peminatan_by_siswa.items():

                    for kegiatan in daftar_kegiatan:

                        penilaian = penilaian_peminatan_by_key.get(
                            (siswa_id, kegiatan['peminatan_id'])
                        )

                        if not penilaian:
                            continue

                        kegiatan['nilai'] = penilaian.nilai_akhir
                        kegiatan['predikat'] = penilaian.predikat
                        kegiatan['deskripsi'] = (
                            penilaian.deskripsi.strip()
                            if penilaian.deskripsi
                            else None
                        )

        seluruh_penugasan_ids = [
            item.id for item in daftar_penugasan
        ]

        # --------------------------------------------------
        # AMBIL PENILAIAN SIKAP DAN CATATAN WALI KELAS
        # --------------------------------------------------

        penilaian_sikap_by_siswa = {}
        catatan_wali_by_siswa = {}

        if seluruh_siswa_ids:

            daftar_penilaian_sikap = (
                PenilaianSikapRapor.query
                .filter(
                    PenilaianSikapRapor.siswa_id.in_(
                        seluruh_siswa_ids
                    ),
                    PenilaianSikapRapor.kelas_id == kelas.id,
                    PenilaianSikapRapor.tahun_pelajaran == kode_tp,

                    PenilaianSikapRapor.status_spiritual == 'ditetapkan',
                    PenilaianSikapRapor.status_sosial == 'ditetapkan'
                )
                .all()
            )

            penilaian_sikap_by_siswa = {
                item.siswa_id: {
                    'deskripsi_spiritual': (
                        item.deskripsi_spiritual or ''
                    ),
                    'deskripsi_sosial': (
                        item.deskripsi_sosial or ''
                    ),
                    'kesimpulan_spiritual': (
                        item.kesimpulan_spiritual or ''
                    ),
                    'kesimpulan_sosial': (
                        item.kesimpulan_sosial or ''
                    )
                }
                for item in daftar_penilaian_sikap
            }

            # Ambil catatan wali kelas per siswa
            daftar_catatan_wali = (
                CatatanWaliKelas.query
                .filter(
                    CatatanWaliKelas.siswa_id.in_(
                        seluruh_siswa_ids
                    ),
                    CatatanWaliKelas.kelas_id == kelas.id,
                    CatatanWaliKelas.tahun_pelajaran == kode_tp
                )
                .all()
            )

            catatan_wali_by_siswa = {
                item.siswa_id: item.catatan or ''
                for item in daftar_catatan_wali
            }

        deskripsi_by_siswa = {}

        if seluruh_siswa_ids and seluruh_penugasan_ids:

            daftar_deskripsi_tersimpan = (
                DeskripsiRaporMapel.query
                .filter(
                    DeskripsiRaporMapel.pengaturan_mapel_kelas_id.in_(
                        seluruh_penugasan_ids
                    ),
                    DeskripsiRaporMapel.siswa_id.in_(
                        seluruh_siswa_ids
                    )
                )
                .all()
            )

            deskripsi_by_siswa = {
                (
                    item.pengaturan_mapel_kelas_id,
                    item.siswa_id
                ): item
                for item in daftar_deskripsi_tersimpan
            }

        # --------------------------------------------------
        # MODE SINGLE
        # --------------------------------------------------
        
        if mode == 'single':

            for penugasan in daftar_penugasan:

                item_mapel = siapkan_data_mapel_rapor(
                    penugasan,
                    siswa.id,
                    deskripsi_by_siswa
                )

                daftar_mapel_rapor.append(item_mapel)

            # Data sikap dan catatan wali kelas
            penilaian_sikap_siswa = (
                penilaian_sikap_by_siswa.get(siswa.id)
            )

            catatan_wali_siswa = (
                catatan_wali_by_siswa.get(siswa.id, '')
            )

            daftar_ekskul_rapor = ekskul_by_siswa.get(
                siswa.id, []
            )

            daftar_peminatan_rapor = peminatan_by_siswa.get(
                siswa.id, []
            )

            daftar_prestasi_rapor = prestasi_by_siswa.get(
                siswa.id, []
            )

            rekap_final = ambil_rekap_absensi_final(
                kelas.id,
                kode_tp,
                tahun_pelajaran.tanggal_mulai,
                tahun_pelajaran.tanggal_selesai,
                [siswa.id]
            )

            rekap_kehadiran_siswa = rekap_final.get(
                siswa.id,
                rekap_kehadiran_siswa
            )


        # --------------------------------------------------
        # MODE MASSAL
        # --------------------------------------------------
        else:

            for siswa_item in daftar_siswa_preview:

                mapel_siswa = []

                for penugasan in daftar_penugasan:

                    item_mapel = siapkan_data_mapel_rapor(
                        penugasan,
                        siswa_item.id,
                        deskripsi_by_siswa
                    )

                    mapel_siswa.append(item_mapel)

                rekap_final = ambil_rekap_absensi_final(
                    kelas.id,
                    kode_tp,
                    tahun_pelajaran.tanggal_mulai,
                    tahun_pelajaran.tanggal_selesai,
                    [siswa_item.id]
                )

                rekap_siswa = rekap_final.get(
                    siswa_item.id,
                    {
                        'hadir': 0,
                        'sakit': 0,
                        'izin': 0,
                        'alpha': 0
                    }
                )

                data_rapor_massal.append({
                    'siswa': siswa_item,
                    'daftar_mapel_rapor': mapel_siswa,
                    'rekap_kehadiran': rekap_siswa,

                    # Penilaian sikap yang sudah ditetapkan
                    'penilaian_sikap': (
                        penilaian_sikap_by_siswa.get(siswa_item.id)
                    ),

                    # Catatan wali kelas
                    'catatan_wali': (
                        catatan_wali_by_siswa.get(siswa_item.id, '')
                    ),

                    'daftar_ekskul_rapor': (
                        ekskul_by_siswa.get(siswa_item.id, [])
                    ),

                    'daftar_peminatan_rapor': (
                        peminatan_by_siswa.get(siswa_item.id, [])
                    ),

                    'daftar_prestasi_rapor': (
                        prestasi_by_siswa.get(siswa_item.id, [])
                    ),
                })


    # --------------------------------------------------
    # 10. RENDER DOKUMEN
    # --------------------------------------------------
    return render_template(
        template,
        siswa=siswa,
        daftar_siswa=daftar_siswa_preview,
        data_rapor_massal=data_rapor_massal,
        mode_massal=(mode == 'massal'),
        kelas=kelas,
        tahun_pelajaran=tahun_pelajaran,
        ukuran_kertas=ukuran_kertas,
        kepala_sekolah=kepala_sekolah,
        nama_kepala_sekolah=nama_kepala_sekolah,
        nama_wali_kelas=nama_wali_kelas,
        daftar_mapel_rapor=daftar_mapel_rapor,
        daftar_ekskul_rapor=daftar_ekskul_rapor,
        daftar_peminatan_rapor=daftar_peminatan_rapor,
        daftar_prestasi_rapor=daftar_prestasi_rapor,
        rekap_kehadiran=rekap_kehadiran_siswa,
        page_size=ukuran_paper[ukuran_kertas],
        profil=profil_sekolah,
        alamat_sekolah=alamat_sekolah,
        tanggal_rapor=tanggal_rapor,
        penilaian_sikap=(
        penilaian_sikap_siswa
            if mode == 'single'
            else None
        ),
        catatan_wali=(
            catatan_wali_siswa
            if mode == 'single'
            else ''
        ),
        # Data Rapor Karakter
        data_karakter=data_karakter,
        data_karakter_massal=data_karakter_massal,
        aspek_karakter=ASPEK_KARAKTER,
        predikat_karakter=PREDIKAT_KARAKTER,
        kode_semester_1=kode_semester_1,
        kode_semester_2=kode_semester_2,
        active_page='rapor_wali',
        halaman_aktif='wali_kelas',
    )

@rapor_wali_bp.route('/kelas/<int:kelas_id>/monitoring')
def monitoring_mapel(kelas_id):

    # -----------------------------------------
    # 1. VALIDASI AKUN
    # -----------------------------------------
    if not session.get('logged_in'):
        return redirect(url_for('login'))

    if session.get('sistem_mode') != 'sekolah':
        return redirect(url_for('login'))

    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('login'))

    user = User.query.get(user_id)

    if not user or not user.guru_id:
        abort(403)

    guru = Guru.query.get(user.guru_id)

    if not guru:
        abort(403)

    # -----------------------------------------
    # 2. TAHUN PELAJARAN AKTIF
    # -----------------------------------------
    tahun_pelajaran = (
        TahunPelajaran.query
        .filter_by(aktif=True)
        .order_by(TahunPelajaran.id.desc())
        .first()
    )

    if not tahun_pelajaran:
        return redirect(url_for('rapor_wali.index'))

    kode_tp = tahun_pelajaran.kode
    tahun_dasar = get_base_tahun(kode_tp)

    # -----------------------------------------
    # 3. VALIDASI KELAS
    # -----------------------------------------
    kelas = Kelas.query.filter_by(
        id=kelas_id,
        wali_kelas_id=guru.id,
        tahun_pelajaran=tahun_dasar
    ).first()

    if not kelas:
        abort(404)

    # -----------------------------------------
    # 4. AMBIL SISWA SEMESTER AKTIF
    # -----------------------------------------
    daftar_siswa = (
        db.session.query(Siswa)
        .join(
            RiwayatKelas,
            RiwayatKelas.siswa_id == Siswa.id
        )
        .filter(
            RiwayatKelas.kelas_id == kelas.id,
            RiwayatKelas.tahun_pelajaran == kode_tp
        )
        .order_by(Siswa.nama.asc())
        .all()
    )

    # -----------------------------------------
    # 5. AMBIL SELURUH MAPEL KELAS
    # -----------------------------------------
    
    jadwal_mapel_ids = db.session.query(
        JadwalPelajaran.mata_pelajaran_id
    ).filter(
        JadwalPelajaran.kelas_id == kelas.id,
        JadwalPelajaran.tahun_pelajaran == kode_tp,
        JadwalPelajaran.mata_pelajaran_id.isnot(None)
    ).distinct()

    daftar_penugasan = PengaturanMapelKelas.query.filter(
        PengaturanMapelKelas.kelas_id == kelas.id,
        PengaturanMapelKelas.tahun_pelajaran == kode_tp,
        PengaturanMapelKelas.guru_id.isnot(None),
        PengaturanMapelKelas.jumlah_jp > 0,
        PengaturanMapelKelas.mata_pelajaran_id.in_(jadwal_mapel_ids)
    ).order_by(
        PengaturanMapelKelas.mata_pelajaran_id
    ).all()

    # -----------------------------------------
    # 6. HITUNG KELENGKAPAN SETIAP MAPEL
    # -----------------------------------------
    daftar_mapel = []

    total_lengkap = 0
    total_belum_lengkap = 0
    total_siswa_diperiksa = 0

    for penugasan in daftar_penugasan:

        jumlah_lengkap = 0
        jumlah_belum_lengkap = 0
        jumlah_data_tersedia = 0

        for siswa in daftar_siswa:

            data_rapor = kumpulkan_data_rapor_mapel(
                penugasan.id,
                siswa.id
            )

            if not data_rapor:
                jumlah_belum_lengkap += 1
                continue

            hasil_akhir = data_rapor.get(
                'hasil_akhir', {}
            )

            if hasil_akhir.get('lengkap'):
                jumlah_lengkap += 1
                jumlah_data_tersedia += 1
            else:
                jumlah_belum_lengkap += 1

        jumlah_belum_lengkap += (
            len(daftar_siswa)
            - jumlah_lengkap
            - jumlah_belum_lengkap
        )

        total_lengkap += jumlah_lengkap
        total_belum_lengkap += jumlah_belum_lengkap
        total_siswa_diperiksa += len(daftar_siswa)

        daftar_mapel.append({
            'penugasan': penugasan,
            'mata_pelajaran': penugasan.mata_pelajaran,
            'guru_pengampu': penugasan.guru,
            'jumlah_siswa': len(daftar_siswa),
            'jumlah_lengkap': jumlah_lengkap,
            'jumlah_belum_lengkap': jumlah_belum_lengkap,
            'persentase': (
                round(jumlah_lengkap / len(daftar_siswa) * 100)
                if daftar_siswa else 0
            )
        })

    # -----------------------------------------
    # 7. RENDER HALAMAN MONITORING
    # -----------------------------------------
    return render_template(
        'sections/wali_kelas/rapor/monitoring_mapel.html',
        user=user,
        guru=guru,
        kelas=kelas,
        tahun_pelajaran=tahun_pelajaran,
        daftar_siswa=daftar_siswa,
        daftar_mapel=daftar_mapel,
        total_mapel=len(daftar_mapel),
        total_siswa=len(daftar_siswa),
        total_lengkap=total_lengkap,
        total_belum_lengkap=total_belum_lengkap,
        active_page='rapor_wali',
        halaman_aktif='wali_kelas'
    )


@rapor_wali_bp.route(
    '/kelas/<int:kelas_id>/mapel/<int:penugasan_id>'
)
def monitoring_detail(kelas_id, penugasan_id):

    # Validasi akun
    if not session.get('logged_in'):
        return redirect(url_for('login'))

    if session.get('sistem_mode') != 'sekolah':
        return redirect(url_for('login'))

    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('login'))

    user = User.query.get(user_id)

    if not user or not user.guru_id:
        abort(403)

    guru = Guru.query.get(user.guru_id)

    if not guru:
        abort(403)

    # Tahun pelajaran aktif
    tahun_pelajaran = (
        TahunPelajaran.query
        .filter_by(aktif=True)
        .order_by(TahunPelajaran.id.desc())
        .first()
    )

    if not tahun_pelajaran:
        return redirect(url_for('rapor_wali.index'))

    kode_tp = tahun_pelajaran.kode
    tahun_dasar = get_base_tahun(kode_tp)

    # Validasi kelas
    kelas = Kelas.query.filter_by(
        id=kelas_id,
        wali_kelas_id=guru.id,
        tahun_pelajaran=tahun_dasar
    ).first()

    if not kelas:
        abort(404)

    # Validasi penugasan mapel
    penugasan = PengaturanMapelKelas.query.filter_by(
        id=penugasan_id,
        kelas_id=kelas.id,
        tahun_pelajaran=kode_tp
    ).first()

    if not penugasan:
        abort(404)

    # Daftar siswa semester aktif
    daftar_siswa = (
        db.session.query(Siswa)
        .join(
            RiwayatKelas,
            RiwayatKelas.siswa_id == Siswa.id
        )
        .filter(
            RiwayatKelas.kelas_id == kelas.id,
            RiwayatKelas.tahun_pelajaran == kode_tp
        )
        .order_by(Siswa.nama.asc())
        .all()
    )

    # -----------------------------------------
    # 7. AMBIL DESKRIPSI YANG SUDAH TERSIMPAN
    #    TIDAK MEMBUAT ULANG DESKRIPSI
    # -----------------------------------------

    siswa_ids = [siswa.id for siswa in daftar_siswa]

    daftar_deskripsi = []

    if siswa_ids:
        daftar_deskripsi = (
            DeskripsiRaporMapel.query
            .filter(
                DeskripsiRaporMapel.pengaturan_mapel_kelas_id == penugasan.id,
                DeskripsiRaporMapel.siswa_id.in_(siswa_ids)
            )
            .all()
        )

    # Petakan berdasarkan ID siswa agar mudah diambil
    deskripsi_by_siswa = {
        item.siswa_id: item
        for item in daftar_deskripsi
    }

    # -----------------------------------------
    # 8. SUSUN DATA MONITORING
    # -----------------------------------------

    daftar_hasil = []

    for siswa in daftar_siswa:

        data_rapor = kumpulkan_data_rapor_mapel(
            penugasan.id,
            siswa.id
        )

        hasil_akhir = (
            data_rapor.get('hasil_akhir') or {}
            if data_rapor else {}
        )

        lengkap = bool(hasil_akhir.get('lengkap'))

        # Ambil deskripsi yang sudah tersimpan
        record_deskripsi = deskripsi_by_siswa.get(siswa.id)

        deskripsi = (
            record_deskripsi.deskripsi.strip()
            if record_deskripsi and record_deskripsi.deskripsi
            else ''
        )

        status_deskripsi = (
            record_deskripsi.status_deskripsi
            if record_deskripsi else None
        )

        daftar_hasil.append({
            'siswa': siswa,
            'data': data_rapor,
            'hasil_akhir': hasil_akhir,
            'deskripsi': deskripsi,
            'status_deskripsi': status_deskripsi,
            'status': (
                'lengkap' if lengkap else 'belum_lengkap'
            )
        })


    jumlah_lengkap = sum(
        1 for item in daftar_hasil
        if item['status'] == 'lengkap'
    )

    return render_template(
        'sections/wali_kelas/rapor/monitoring_detail.html',
        user=user,
        guru=guru,
        kelas=kelas,
        tahun_pelajaran=tahun_pelajaran,
        penugasan=penugasan,
        daftar_hasil=daftar_hasil,
        total_siswa=len(daftar_hasil),
        jumlah_lengkap=jumlah_lengkap,
        jumlah_belum_lengkap=len(daftar_hasil) - jumlah_lengkap,
        active_page='rapor_wali',
        halaman_aktif='wali_kelas'
    )
