from flask import Blueprint, render_template, request, redirect, url_for, session, current_app, g, flash
from datetime import datetime
from models import (
    db, Guru, User, MataPelajaran, PengaturanMapelKelas,
    JadwalPelajaran, Kelas, JurnalMengajar, TahunPelajaran,
    Siswa, RiwayatKelas, AbsensiJurnalMengajar, Penilaian
)

jurnal_mengajar_bp = Blueprint(
    'jurnal_mengajar',
    __name__,
    template_folder='../../templates',
    url_prefix='/jurnal-mengajar'
)

def guru_wajib(f):
    from functools import wraps
    @wraps(f)
    def decorator(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('login.halaman_login'))
        if session.get('jabatan') != 'Guru' and session.get('role') != 'Guru':
            flash("<i class='fas fa-ban'></i> Halaman ini khusus guru", "danger")
            return redirect(url_for('dashboard.index'))
        return f(*args, **kwargs)
    return decorator

@jurnal_mengajar_bp.route('/')
@guru_wajib
def halaman_jurnal():
    user_id = session.get('user_id')
    user_db = User.query.get(user_id) if user_id else None
    guru_data = user_db.guru if user_db else None
    
    if not guru_data:
        flash("<i class='fas fa-exclamation-triangle'></i> Data guru tidak ditemukan", "warning")
        return render_template('sections/guru/jurnal_mengajar.html', daftar_mapel=[])
    
    # Siapkan data user
    user = {
        'nama': session.get('user_name', 'Guru'),
        'gelar_depan': guru_data.gelar_depan if guru_data else None,
        'gelar_belakang': guru_data.gelar_belakang if guru_data else None,
        'jabatan': session.get('jabatan', session.get('role', '')),
        'tugas_tambahan': session.get('daftar_tugas', []),
        'inisial': session.get('user_initials', 'G')
    }
    
    halaman_aktif = 'utama'
    active_page = 'jurnal_mengajar'
    
    # Ambil tahun/semester aktif
    from models import TahunPelajaran
    tahun_aktif = TahunPelajaran.query.filter_by(aktif=True).first()
    kode_tahun = request.args.get('tahun') or session.get('tahun_pelajaran')
    if not kode_tahun and tahun_aktif:
        kode_tahun = tahun_aktif.kode
    
    # === KONEKSI DATA JADWAL YANG SUDAH DISETTING ===
    pengaturan_list = PengaturanMapelKelas.query.filter_by(
        guru_id=guru_data.id,
        tahun_pelajaran=kode_tahun
    ).all()
    
    daftar_mapel = []
    sudah_diproses = set()
    
    
    for aturan in pengaturan_list:

        # Ambil data mapel dan kelas
        mapel = MataPelajaran.query.get(aturan.mata_pelajaran_id)
        kelas = Kelas.query.get(aturan.kelas_id)

        if not mapel or not kelas:
            current_app.logger.warning(
                f"Pengaturan mapel-kelas tidak valid: "
                f"ID aturan={aturan.id}, "
                f"mapel_id={aturan.mata_pelajaran_id}, "
                f"kelas_id={aturan.kelas_id}, "
                f"guru_id={guru_data.id}"
            )
            continue

        # ==========================================
        # WAJIB ADA JADWAL MILIK GURU YANG LOGIN
        # ==========================================
        jadwal_list = JadwalPelajaran.query.filter_by(
            guru_id=guru_data.id,
            kelas_id=kelas.id,
            mata_pelajaran_id=mapel.id,
            tahun_pelajaran=kode_tahun
        ).order_by(
            db.case(
                (JadwalPelajaran.hari == 'Senin', 1),
                (JadwalPelajaran.hari == 'Selasa', 2),
                (JadwalPelajaran.hari == 'Rabu', 3),
                (JadwalPelajaran.hari == 'Kamis', 4),
                (JadwalPelajaran.hari == 'Jumat', 5),
                else_=99
            ),
            JadwalPelajaran.jam_mulai
        ).all()

        # Tidak ada jadwal = jangan tampilkan mapel
        if not jadwal_list:
            current_app.logger.info(
                f"Mapel dilewati karena belum memiliki jadwal: "
                f"{mapel.nama_pelajaran}, "
                f"Kelas: {kelas.nama_kelas}, "
                f"Guru: {guru_data.id}"
            )
            continue

        # Cegah mapel dan kelas yang sama muncul berulang
        kunci = (mapel.id, kelas.id)

        if kunci in sudah_diproses:
            continue

        sudah_diproses.add(kunci)

        # ==========================================
        # FORMAT JADWAL
        # ==========================================
        jadwal_formatted = []

        for j in jadwal_list:
            jadwal_formatted.append({
                'hari': j.hari,
                'waktu_mulai': j.jam_mulai,
                'waktu_selesai': j.jam_selesai
            })

        # ==========================================
        # HITUNG JUMLAH JURNAL
        # ==========================================
        total_jurnal = JurnalMengajar.query.filter_by(
            guru_id=guru_data.id,
            mata_pelajaran_id=mapel.id,
            kelas_id=kelas.id,
            tahun_pelajaran=kode_tahun
        ).count()

        jurnal_terakhir = JurnalMengajar.query.filter_by(
            guru_id=guru_data.id,
            mata_pelajaran_id=mapel.id,
            kelas_id=kelas.id,
            tahun_pelajaran=kode_tahun
        ).order_by(
            JurnalMengajar.tanggal.desc()
        ).first()

        # ==========================================
        # MASUKKAN KE DAFTAR MAPEL
        # ==========================================
        daftar_mapel.append({
            'id': mapel.id,
            'nama_mapel': mapel.nama_pelajaran,
            'kode_mapel': mapel.kode,
            'kelas': kelas.nama_kelas,
            'jenjang': kelas.jenjang,
            'kelas_id': kelas.id,
            'jadwal': jadwal_formatted,
            'total_jurnal': total_jurnal,
            'jurnal_terakhir': {
                'tanggal': (
                    jurnal_terakhir.tanggal.strftime('%d/%m/%Y')
                    if jurnal_terakhir else '-'
                ),
                'materi': (
                    jurnal_terakhir.materi
                    if jurnal_terakhir else '-'
                )
            }
        })

    
    context = {
        'user': user,
        'halaman_aktif': halaman_aktif,
        'active_page': active_page,
        'daftar_mapel': daftar_mapel,
        'tahun_ajaran': kode_tahun,
        'semester': 'Ganjil' if kode_tahun and kode_tahun.endswith('-1') else 'Genap'
    }
    
    return render_template('sections/guru/jurnal_mengajar.html', **context)


@jurnal_mengajar_bp.route('/simpan', methods=['POST'])
@guru_wajib
def simpan_jurnal():

    try:
        # ==========================================
        # 1. IDENTITAS GURU
        # ==========================================
        user_id = session.get('user_id')
        user_db = User.query.get(user_id) if user_id else None
        guru_data = user_db.guru if user_db else None

        if not guru_data:
            flash('Data guru tidak ditemukan.', 'danger')
            return redirect(url_for('jurnal_mengajar.halaman_jurnal'))

        # ==========================================
        # 2. DATA FORM
        # ==========================================
        mapel_id = request.form.get('mapel_id', type=int)
        kelas_id = request.form.get('kelas_id', type=int)

        tanggal_input = (request.form.get('tanggal') or '').strip()
        jam_mulai_input = (request.form.get('jam_mulai') or '').strip()
        jam_selesai_input = (request.form.get('jam_selesai') or '').strip()

        materi = (request.form.get('materi') or '').strip()
        kegiatan = (request.form.get('kegiatan') or '').strip()
        metode = (request.form.get('metode') or '').strip()
        catatan = (request.form.get('catatan') or '').strip()

        # ==========================================
        # DATA TUGAS PEMBELAJARAN
        # ==========================================
        ada_tugas = (
            request.form.get('ada_tugas', 'tidak')
            .strip()
            .lower()
        )

        tugas_judul = (
            request.form.get('tugas_judul') or ''
        ).strip()

        tugas_bentuk = (
            request.form.get('tugas_bentuk') or ''
        ).strip().lower()

        tugas_jenis = (
            request.form.get('tugas_jenis') or ''
        ).strip().lower()

        tugas_deskripsi = (
            request.form.get('tugas_deskripsi') or ''
        ).strip()

        halaman_kembali = (
            request.referrer
            or url_for('jurnal_mengajar.halaman_jurnal')
        )

        # ==========================================
        # 3. VALIDASI DATA WAJIB
        # ==========================================
        if not mapel_id or not kelas_id:
            flash('Mata pelajaran atau kelas tidak valid.', 'danger')
            return redirect(halaman_kembali)

        if not tanggal_input:
            flash('Tanggal jurnal wajib diisi.', 'warning')
            return redirect(halaman_kembali)

        if not jam_mulai_input or not jam_selesai_input:
            flash('Jam mulai dan jam selesai wajib diisi.', 'warning')
            return redirect(halaman_kembali)

        if not materi:
            flash('Materi pembelajaran wajib diisi.', 'warning')
            return redirect(halaman_kembali)

        # ==========================================
        # VALIDASI TUGAS
        # ==========================================
        if ada_tugas not in ('ya', 'tidak'):
            flash('Pilihan tugas tidak valid.', 'warning')
            return redirect(halaman_kembali)

        if ada_tugas == 'ya':

            if not tugas_judul:
                flash('Judul tugas wajib diisi.', 'warning')
                return redirect(halaman_kembali)

            if len(tugas_judul) > 150:
                flash('Judul tugas maksimal 150 karakter.', 'warning')
                return redirect(halaman_kembali)

            if tugas_bentuk not in ('individu', 'kelompok'):
                flash('Bentuk tugas tidak valid.', 'warning')
                return redirect(halaman_kembali)

            if tugas_jenis not in ('tugas', 'kuis', 'praktik'):
                flash('Jenis penilaian tidak valid.', 'warning')
                return redirect(halaman_kembali)

            if len(tugas_deskripsi) > 10000:
                flash('Deskripsi tugas terlalu panjang.', 'warning')
                return redirect(halaman_kembali)

        # ==========================================
        # 4. VALIDASI FORMAT TANGGAL
        # ==========================================
        try:
            tanggal_jurnal = datetime.strptime(
                tanggal_input,
                '%Y-%m-%d'
            ).date()
        except (ValueError, TypeError):
            flash('Format tanggal jurnal tidak valid.', 'warning')
            return redirect(halaman_kembali)

        # ==========================================
        # 5. VALIDASI FORMAT JAM
        # ==========================================
        try:
            jam_mulai = datetime.strptime(
                jam_mulai_input,
                '%H:%M'
            ).strftime('%H:%M')

            jam_selesai = datetime.strptime(
                jam_selesai_input,
                '%H:%M'
            ).strftime('%H:%M')

        except (ValueError, TypeError):
            flash('Format jam mulai atau selesai tidak valid.', 'warning')
            return redirect(halaman_kembali)

        # ==========================================
        # 6. TAHUN PELAJARAN
        # ==========================================
        tahun_aktif = TahunPelajaran.query.filter_by(
            aktif=True
        ).first()

        kode_tahun = (
            session.get('tahun_pelajaran')
            or (tahun_aktif.kode if tahun_aktif else None)
        )

        if not kode_tahun:
            flash('Tahun pelajaran aktif tidak ditemukan.', 'danger')
            return redirect(halaman_kembali)

        # ==========================================
        # 7. VALIDASI PENUGASAN GURU
        # ==========================================
        penugasan = PengaturanMapelKelas.query.filter_by(
            guru_id=guru_data.id,
            mata_pelajaran_id=mapel_id,
            kelas_id=kelas_id,
            tahun_pelajaran=kode_tahun
        ).first()

        if not penugasan:
            flash(
                'Anda tidak memiliki penugasan mata pelajaran '
                'untuk kelas tersebut.',
                'danger'
            )
            return redirect(halaman_kembali)

        mapel = MataPelajaran.query.get(mapel_id)
        kelas = Kelas.query.get(kelas_id)

        if not mapel or not kelas:
            flash(
                'Data mata pelajaran atau kelas tidak ditemukan.',
                'danger'
            )
            return redirect(halaman_kembali)

        # ==========================================
        # 8. CEK JURNAL GANDA
        # ==========================================
        jurnal_lama = JurnalMengajar.query.filter_by(
            guru_id=guru_data.id,
            mata_pelajaran_id=mapel_id,
            kelas_id=kelas_id,
            tahun_pelajaran=kode_tahun,
            tanggal=tanggal_jurnal
        ).first()

        if jurnal_lama:
            flash(
                'Jurnal untuk mata pelajaran dan kelas ini '
                'pada tanggal tersebut sudah pernah dibuat.',
                'warning'
            )
            return redirect(halaman_kembali)

        # ==========================================
        # 9. CARI REFERENSI JADWAL
        # ==========================================
        # Tidak lagi memvalidasi hari atau jam berdasarkan jadwal.
        # Jadwal hanya menjadi referensi relasi jurnal.
        jadwal = JadwalPelajaran.query.filter_by(
            guru_id=guru_data.id,
            mata_pelajaran_id=mapel_id,
            kelas_id=kelas_id,
            tahun_pelajaran=kode_tahun
        ).first()

        if not jadwal:
            flash(
                'Referensi jadwal mata pelajaran tidak ditemukan.',
                'danger'
            )
            return redirect(halaman_kembali)

        # ==========================================
        # 10. SIMPAN JURNAL
        # ==========================================
        jurnal = JurnalMengajar(
            jadwal_id=jadwal.id,
            guru_id=guru_data.id,
            mata_pelajaran_id=mapel_id,
            kelas_id=kelas_id,
            tahun_pelajaran=kode_tahun,
            tanggal=tanggal_jurnal,

            # Kolom model menggunakan String(10).
            # Simpan sebagai string HH:MM, bukan datetime.time.
            jam_mulai=jam_mulai,
            jam_selesai=jam_selesai,

            materi=materi,
            kegiatan=kegiatan or None,
            metode=metode or None,
            catatan=catatan or None,
            status='jurnal_tersimpan'
        )


        # ==========================================
        # SIMPAN JURNAL DAN TUGAS DALAM SATU TRANSAKSI
        # ==========================================

        db.session.add(jurnal)

        # Flush agar jurnal.id sudah tersedia
        # sebelum membuat relasi Penilaian.
        db.session.flush()

        penilaian_tugas = None

        if ada_tugas == 'ya':

            penilaian_tugas = Penilaian(
                jurnal_id=jurnal.id,

                pengaturan_mapel_kelas_id=penugasan.id,
                guru_id=guru_data.id,
                tahun_pelajaran=kode_tahun,

                jenis=tugas_jenis,
                judul=tugas_judul,
                deskripsi=tugas_deskripsi or None,

                tanggal=tanggal_jurnal,
                nilai_maksimal=100,
                bobot=0,
                bentuk_tugas=tugas_bentuk,
                status='aktif'
            )

            db.session.add(penilaian_tugas)

        # Jurnal dan tugas disimpan bersamaan.
        # Jika salah satunya gagal, keduanya dibatalkan.
        db.session.commit()

        current_app.logger.info(
            'Jurnal berhasil disimpan. ID jurnal: %s, Guru: %s, Kelas: %s',
            jurnal.id,
            guru_data.id,
            kelas.nama_kelas
        )

        if penilaian_tugas:
            flash(
                'Jurnal dan tugas pembelajaran berhasil disimpan. '
                'Nilai tugas dapat diinput melalui halaman Input Nilai.',
                'success'
            )
        else:
            flash(
                'Jurnal berhasil disimpan. Silakan lanjutkan absensi siswa.',
                'success'
            )

        # Langsung menuju halaman absensi untuk jurnal yang baru dibuat
        return redirect(
            url_for(
                'absensi_siswa.halaman_absensi',
                jurnal_id=jurnal.id
            )
        )

    except Exception as e:
        db.session.rollback()

        current_app.logger.exception(
            'Gagal menyimpan jurnal mengajar: %s', e
        )

        flash(
            'Terjadi kesalahan saat menyimpan jurnal. Silakan coba kembali.',
            'danger'
        )

        return redirect(
            request.referrer
            or url_for('jurnal_mengajar.halaman_jurnal')
        )


@jurnal_mengajar_bp.route('/edit/<int:jurnal_id>', methods=['POST'])
@guru_wajib
def edit_jurnal(jurnal_id):
    try:
        # ==========================================
        # 1. VALIDASI IDENTITAS GURU DAN JURNAL
        # ==========================================
        user_id = session.get('user_id')
        user_db = User.query.get(user_id) if user_id else None
        guru_data = user_db.guru if user_db else None

        if not guru_data:
            flash('Data guru tidak ditemukan.', 'danger')
            return redirect(url_for('jurnal_mengajar.halaman_jurnal'))

        jurnal = JurnalMengajar.query.filter_by(
            id=jurnal_id,
            guru_id=guru_data.id
        ).first()

        if not jurnal:
            flash('Jurnal tidak ditemukan atau bukan milik Anda.', 'danger')
            return redirect(url_for('jurnal_mengajar.halaman_jurnal'))

        url_kembali = url_for(
            'absensi_siswa.halaman_absensi',
            jurnal_id=jurnal.id
        )

        # ==========================================
        # 2. AMBIL DAN VALIDASI FORM
        # ==========================================
        tanggal_input = (request.form.get('tanggal') or '').strip()
        jam_mulai_input = (request.form.get('jam_mulai') or '').strip()
        jam_selesai_input = (request.form.get('jam_selesai') or '').strip()

        materi = (request.form.get('materi') or '').strip()
        kegiatan = (request.form.get('kegiatan') or '').strip()
        metode = (request.form.get('metode') or '').strip()
        catatan = (request.form.get('catatan') or '').strip()

        ada_tugas = (
            request.form.get('ada_tugas', 'tidak') or ''
        ).strip().lower()

        tugas_judul = (request.form.get('tugas_judul') or '').strip()
        tugas_bentuk = (request.form.get('tugas_bentuk') or '').strip().lower()
        tugas_jenis = (request.form.get('tugas_jenis') or '').strip().lower()
        tugas_deskripsi = (request.form.get('tugas_deskripsi') or '').strip()

        if not tanggal_input:
            raise ValueError('Tanggal jurnal wajib diisi.')

        if not jam_mulai_input or not jam_selesai_input:
            raise ValueError('Jam mulai dan jam selesai wajib diisi.')

        if not materi:
            raise ValueError('Materi pembelajaran wajib diisi.')

        if len(materi) > 5000:
            raise ValueError('Materi maksimal 5.000 karakter.')

        if len(kegiatan) > 5000:
            raise ValueError('Kegiatan maksimal 5.000 karakter.')

        if len(metode) > 255:
            raise ValueError('Metode pembelajaran maksimal 255 karakter.')

        if len(catatan) > 3000:
            raise ValueError('Catatan tambahan maksimal 3.000 karakter.')

        if ada_tugas not in ('ya', 'tidak'):
            raise ValueError('Pilihan tugas tidak valid.')

        if ada_tugas == 'ya':
            if not tugas_judul:
                raise ValueError('Judul tugas wajib diisi.')

            if len(tugas_judul) > 150:
                raise ValueError('Judul tugas maksimal 150 karakter.')

            if tugas_bentuk not in ('individu', 'kelompok'):
                raise ValueError('Bentuk tugas tidak valid.')

            if tugas_jenis not in ('tugas', 'kuis', 'praktik'):
                raise ValueError('Jenis penilaian tidak valid.')

            if len(tugas_deskripsi) > 3000:
                raise ValueError('Deskripsi tugas maksimal 3.000 karakter.')

        # ==========================================
        # 3. VALIDASI TANGGAL DAN WAKTU
        # ==========================================
        try:
            tanggal_jurnal = datetime.strptime(
                tanggal_input, '%Y-%m-%d'
            ).date()

            jam_mulai = datetime.strptime(
                jam_mulai_input, '%H:%M'
            ).strftime('%H:%M')

            jam_selesai = datetime.strptime(
                jam_selesai_input, '%H:%M'
            ).strftime('%H:%M')

        except (ValueError, TypeError):
            raise ValueError('Format tanggal atau waktu tidak valid.')

        if jam_selesai <= jam_mulai:
            raise ValueError('Jam selesai harus lebih besar dari jam mulai.')

        # ==========================================
        # 4. CEK JURNAL GANDA
        # ==========================================
        jurnal_ganda = JurnalMengajar.query.filter(
            JurnalMengajar.jadwal_id == jurnal.jadwal_id,
            JurnalMengajar.tanggal == tanggal_jurnal,
            JurnalMengajar.id != jurnal.id
        ).first()

        if jurnal_ganda:
            raise ValueError(
                'Sudah ada jurnal lain pada jadwal ini '
                'dengan tanggal yang dipilih.'
            )

        # ==========================================
        # 5. AMBIL PENILAIAN YANG SUDAH TERHUBUNG
        # ==========================================
        penilaian = Penilaian.query.filter_by(
            jurnal_id=jurnal.id
        ).first()

        # ==========================================
        # 6. LINDUNGI NILAI SISWA
        # ==========================================
        if ada_tugas == 'tidak' and penilaian:
            sudah_ada_nilai = bool(penilaian.daftar_nilai)

            if sudah_ada_nilai:
                raise ValueError(
                    'Tugas ini sudah memiliki data nilai siswa. '
                    'Pilihan tugas tidak dapat dihapus agar nilai '
                    'yang sudah diinput tetap aman.'
                )

        # ==========================================
        # 7. PERBARUI DATA JURNAL
        # ==========================================
        jurnal.tanggal = tanggal_jurnal
        jurnal.jam_mulai = jam_mulai
        jurnal.jam_selesai = jam_selesai
        jurnal.materi = materi
        jurnal.kegiatan = kegiatan or None
        jurnal.metode = metode or None
        jurnal.catatan = catatan or None

        # ==========================================
        # 8. PERBARUI / BUAT / HAPUS PENILAIAN
        # ==========================================
        if ada_tugas == 'ya':

            if not penilaian:
                penugasan = PengaturanMapelKelas.query.filter_by(
                    guru_id=guru_data.id,
                    mata_pelajaran_id=jurnal.mata_pelajaran_id,
                    kelas_id=jurnal.kelas_id,
                    tahun_pelajaran=jurnal.tahun_pelajaran
                ).first()

                if not penugasan:
                    raise ValueError(
                        'Penugasan mata pelajaran tidak ditemukan. '
                        'Tugas tidak dapat dibuat.'
                    )

                penilaian = Penilaian(
                    jurnal_id=jurnal.id,
                    pengaturan_mapel_kelas_id=penugasan.id,
                    guru_id=guru_data.id,
                    tahun_pelajaran=jurnal.tahun_pelajaran,
                    nilai_maksimal=100,
                    bobot=0,
                    status='aktif'
                )

                db.session.add(penilaian)

            # Pertahankan ID Penilaian agar relasi nilai siswa aman.
            penilaian.jenis = tugas_jenis
            penilaian.judul = tugas_judul
            penilaian.deskripsi = tugas_deskripsi or None
            penilaian.tanggal = tanggal_jurnal
            penilaian.bentuk_tugas = tugas_bentuk

        elif penilaian:
            # Hanya boleh dihapus jika belum ada nilai siswa.
            db.session.delete(penilaian)

        # ==========================================
        # 9. SIMPAN DALAM SATU TRANSAKSI
        # ==========================================
        db.session.commit()

        current_app.logger.info(
            'Jurnal berhasil diperbarui. ID jurnal: %s, Guru: %s',
            jurnal.id,
            guru_data.id
        )

        flash('Jurnal mengajar berhasil diperbarui.', 'success')

        return redirect(url_kembali)

    except ValueError as e:
        db.session.rollback()
        flash(str(e), 'warning')

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            'Gagal memperbarui jurnal ID %s',
            jurnal_id
        )

        flash(
            'Terjadi kesalahan saat memperbarui jurnal. '
            'Silakan coba kembali.',
            'danger'
        )

    return redirect(
        url_for(
            'absensi_siswa.halaman_absensi',
            jurnal_id=jurnal_id
        )
    )


@jurnal_mengajar_bp.route('/riwayat/<int:mapel_id>')
@guru_wajib
def daftar_jurnal(mapel_id):

    # ==========================================
    # 1. DATA GURU
    # ==========================================
    user_id = session.get('user_id')
    user_db = User.query.get(user_id) if user_id else None
    guru_data = user_db.guru if user_db else None

    if not guru_data:
        flash("Data guru tidak ditemukan.", "danger")
        return redirect(url_for('jurnal_mengajar.halaman_jurnal'))

    # ==========================================
    # 2. TAHUN PELAJARAN
    # ==========================================
    tahun_aktif = TahunPelajaran.query.filter_by(
        aktif=True
    ).first()

    kode_tahun = (
        request.args.get('tahun')
        or session.get('tahun_pelajaran')
        or (tahun_aktif.kode if tahun_aktif else None)
    )

    if not kode_tahun:
        flash("Tahun pelajaran belum ditentukan.", "warning")
        return redirect(url_for('jurnal_mengajar.halaman_jurnal'))

    # ==========================================
    # 3. AMBIL DAN VALIDASI KELAS
    # ==========================================
    kelas_id = request.args.get('kelas_id', type=int)

    if not kelas_id:
        flash(
            "Kelas belum ditentukan. Silakan pilih Riwayat dari kartu mata pelajaran.",
            "warning"
        )
        return redirect(url_for('jurnal_mengajar.halaman_jurnal'))

    kelas = Kelas.query.get(kelas_id)

    if not kelas:
        flash("Data kelas tidak ditemukan.", "danger")
        return redirect(url_for('jurnal_mengajar.halaman_jurnal'))

    # ==========================================
    # 4. VALIDASI MATA PELAJARAN
    # ==========================================
    mapel = MataPelajaran.query.get(mapel_id)

    if not mapel:
        flash("Mata pelajaran tidak ditemukan.", "danger")
        return redirect(url_for('jurnal_mengajar.halaman_jurnal'))

    # Pastikan guru benar-benar ditugaskan
    # mengajar mapel tersebut di kelas terpilih.
    penugasan = PengaturanMapelKelas.query.filter_by(
        mata_pelajaran_id=mapel_id,
        kelas_id=kelas_id,
        guru_id=guru_data.id,
        tahun_pelajaran=kode_tahun
    ).first()

    if not penugasan:
        flash(
            "Anda tidak memiliki penugasan mata pelajaran "
            "untuk kelas tersebut.",
            "danger"
        )
        return redirect(url_for('jurnal_mengajar.halaman_jurnal'))

    # ==========================================
    # 5. AMBIL JURNAL KHUSUS KELAS TERPILIH
    # ==========================================
    daftar_jurnal = JurnalMengajar.query.filter_by(
        guru_id=guru_data.id,
        mata_pelajaran_id=mapel_id,
        kelas_id=kelas_id,
        tahun_pelajaran=kode_tahun
    ).order_by(
        JurnalMengajar.tanggal.desc(),
        JurnalMengajar.id.desc()
    ).all()

    # ==========================================
    # 6. SIAPKAN REKAP JURNAL + ABSENSI
    # ==========================================
    riwayat_data = []

    total_hadir = 0
    total_sakit = 0
    total_izin = 0
    total_alpha = 0
    total_siswa_terdata = 0
    total_absensi_terisi = 0
    total_absensi_belum = 0
    total_sesi_lengkap = 0
    total_sesi_belum = 0
    total_sesi_sebagian = 0

    # Jumlah siswa kelas terpilih pada tahun pelajaran.
    jumlah_siswa_kelas = RiwayatKelas.query.filter_by(
        kelas_id=kelas_id,
        tahun_pelajaran=kode_tahun
    ).count()

    for jurnal in daftar_jurnal:

        # --------------------------------------
        # Rekap absensi jurnal
        # --------------------------------------
        absensi = AbsensiJurnalMengajar.query.filter_by(
            jurnal_id=jurnal.id
        ).all()

        jumlah_hadir = sum(
            1 for a in absensi if a.status == 'hadir'
        )
        jumlah_sakit = sum(
            1 for a in absensi if a.status == 'sakit'
        )
        jumlah_izin = sum(
            1 for a in absensi if a.status == 'izin'
        )
        jumlah_alpha = sum(
            1 for a in absensi if a.status == 'alpha'
        )

        jumlah_terisi = (
            jumlah_hadir
            + jumlah_sakit
            + jumlah_izin
            + jumlah_alpha
        )

        jumlah_belum = max(
            jumlah_siswa_kelas - jumlah_terisi,
            0
        )

        # --------------------------------------
        # Status penyelesaian absensi
        # --------------------------------------
        if jumlah_siswa_kelas == 0:
            status_absensi = 'tanpa_siswa'
            label_absensi = 'Data siswa kosong'

        elif jumlah_terisi == 0:
            status_absensi = 'belum'
            label_absensi = 'Belum diabsen'

        elif jumlah_terisi < jumlah_siswa_kelas:
            status_absensi = 'sebagian'
            label_absensi = 'Belum lengkap'

        else:
            status_absensi = 'lengkap'
            label_absensi = 'Absensi lengkap'

        # --------------------------------------
        # Persentase kelengkapan absensi
        # --------------------------------------
        persentase = (
            round(
                (jumlah_terisi / jumlah_siswa_kelas) * 100
            )
            if jumlah_siswa_kelas > 0
            else 0
        )

        # --------------------------------------
        # Akumulasi statistik
        # --------------------------------------
        total_hadir += jumlah_hadir
        total_sakit += jumlah_sakit
        total_izin += jumlah_izin
        total_alpha += jumlah_alpha

        total_siswa_terdata += jumlah_siswa_kelas
        total_absensi_terisi += jumlah_terisi
        total_absensi_belum += jumlah_belum

        if status_absensi == 'lengkap':
            total_sesi_lengkap += 1
        elif status_absensi == 'sebagian':
            total_sesi_sebagian += 1
        else:
            total_sesi_belum += 1

        # --------------------------------------
        # Data untuk template
        # --------------------------------------
        riwayat_data.append({
            'jurnal': jurnal,
            'nama_kelas': kelas.nama_kelas,
            'jenjang': kelas.jenjang,

            'jumlah_siswa': jumlah_siswa_kelas,
            'jumlah_terisi': jumlah_terisi,
            'jumlah_belum': jumlah_belum,

            'jumlah_hadir': jumlah_hadir,
            'jumlah_sakit': jumlah_sakit,
            'jumlah_izin': jumlah_izin,
            'jumlah_alpha': jumlah_alpha,

            'persentase': persentase,
            'status_absensi': status_absensi,
            'label_absensi': label_absensi
        })

    # ==========================================
    # 7. DATA USER
    # ==========================================
    user = {
        'nama': session.get('user_name', 'Guru'),
        'gelar_depan': guru_data.gelar_depan,
        'gelar_belakang': guru_data.gelar_belakang,
        'jabatan': session.get(
            'jabatan',
            session.get('role', '')
        ),
        'tugas_tambahan': session.get('daftar_tugas', []),
        'inisial': session.get('user_initials', 'G')
    }

    # ==========================================
    # 8. STATISTIK KELAS TERPILIH
    # ==========================================
    total_jurnal = len(daftar_jurnal)

    jurnal_terbaru = (
        daftar_jurnal[0]
        if daftar_jurnal
        else None
    )

    persentase_absensi = (
        round(
            (total_absensi_terisi / total_siswa_terdata) * 100
        )
        if total_siswa_terdata > 0
        else 0
    )

    # ==========================================
    # 9. CONTEXT
    # ==========================================
    context = {
        'user': user,
        'halaman_aktif': 'utama',
        'active_page': 'jurnal_mengajar',

        'mapel': mapel,
        'kelas': kelas,
        'kelas_id': kelas_id,
        'nama_kelas': kelas.nama_kelas,
        'jenjang': kelas.jenjang,

        'daftar_jurnal': daftar_jurnal,
        'riwayat_data': riwayat_data,

        'total_jurnal': total_jurnal,
        'jurnal_terbaru': jurnal_terbaru,

        'total_hadir': total_hadir,
        'total_sakit': total_sakit,
        'total_izin': total_izin,
        'total_alpha': total_alpha,

        'total_siswa_terdata': total_siswa_terdata,
        'total_absensi_terisi': total_absensi_terisi,
        'total_absensi_belum': total_absensi_belum,

        'total_sesi_lengkap': total_sesi_lengkap,
        'total_sesi_sebagian': total_sesi_sebagian,
        'total_sesi_belum': total_sesi_belum,

        'persentase_absensi': persentase_absensi,

        'tahun_ajaran': kode_tahun,
        'semester': (
            'Ganjil'
            if kode_tahun.endswith('-1')
            else 'Genap'
        )
    }

    return render_template(
        'sections/guru/riwayat_jurnal.html',
        **context
    )
