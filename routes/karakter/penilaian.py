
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
        status = 'disahkan'
        label = 'Ditetapkan'
    else:
        status = 'dalam_proses'
        label = 'Dalam Proses'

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

    penilaian = PenilaianKarakter.query.filter_by(
        siswa_id=siswa_id,
        kelas_id=kelas_id,
        tahun_pelajaran=tahun_pelajaran
    ).first()

    ada_indikator = bool(nilai_aspek)
    ada_catatan = any(bool(value) for value in catatan.values())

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

    penilaian.catatan_perkembangan = catatan['catatan_perkembangan']
    penilaian.kekuatan = catatan['kekuatan']
    penilaian.perlu_dikembangkan = catatan['perlu_dikembangkan']
    penilaian.rencana_tindak_lanjut = catatan['rencana_tindak_lanjut']

    kelengkapan = _hitung_kelengkapan(nilai_aspek)

    # Penetapan otomatis berdasarkan kelengkapan 26 indikator.
    if kelengkapan['status_kode'] == 'disahkan':
        penilaian.status = 'disahkan'
        if not penilaian.ditetapkan_pada:
            penilaian.ditetapkan_pada = datetime.utcnow()
    else:
        penilaian.status = 'draft'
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
                if item['status_kode'] == 'disahkan'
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
        if item['status_kode'] == 'disahkan'
    )
    jumlah_draf = sum(
        1 for item in daftar_siswa
        if item['status_kode'] == 'dalam_proses'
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
        if item['status_kode'] == 'disahkan'
    )
    jumlah_draf = sum(
        1 for item in daftar_siswa
        if item['status_kode'] == 'dalam_proses'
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
