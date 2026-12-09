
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
# HALAMAN PENILAIAN
# =========================================================

@penilaian_sikap_bp.route('/kelas/<int:kelas_id>')
def index(kelas_id):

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
            'status': record.status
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

    if record and record.status == 'ditetapkan':
        return jsonify({
            'success': False,
            'message': 'Penilaian sudah ditetapkan. Buka kembali penilaian untuk mengubahnya.'
        }), 409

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

        status = 'ditetapkan'

    elif aksi == 'draf':
        status = 'draf'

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

    record.status = status
    record.diperbarui_pada = datetime.utcnow()

    if status == 'ditetapkan':
        record.ditetapkan_oleh = user.id
        record.ditetapkan_pada = datetime.utcnow()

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

    if record.status != 'ditetapkan':
        return jsonify({
            'success': False,
            'message': 'Penilaian ini belum ditetapkan.'
        }), 400

    record.status = 'draf'
    record.ditetapkan_oleh = None
    record.ditetapkan_pada = None
    record.diperbarui_pada = datetime.utcnow()

    db.session.commit()

    return jsonify({
        'success': True,
        'message': 'Penilaian berhasil dibuka kembali.',
        'status': 'draf'
    })
