
from decimal import Decimal, ROUND_HALF_UP

from models import (
    db,
    Penilaian,
    PenilaianTP,
    NilaiTP,
    TujuanPembelajaran,
    RentangKetercapaianTP,
    CapaianTP
)


DUA_DESIMAL = Decimal('0.01')

def cari_kategori_capaian(nilai, daftar_rentang):
    """
    Mencari kategori berdasarkan nilai rata-rata TP.
    """

    for rentang in daftar_rentang:
        nilai_min = Decimal(str(rentang.nilai_min))
        nilai_max = Decimal(str(rentang.nilai_max))

        if nilai_min <= nilai <= nilai_max:
            return rentang.nama_kategori

    return None


def hitung_dan_simpan_capaian_tp(
    penugasan_id,
    tp_id,
    siswa_ids
):
    """
    Menghitung rata-rata penilaian aktif/ditutup untuk satu TP.

    Kategori dan status capaian mengikuti nama kategori
    dari RentangKetercapaianTP.

    Fungsi tidak melakukan commit.
    """

    siswa_ids = list(set(siswa_ids or []))

    if not siswa_ids:
        return {}

    tp = TujuanPembelajaran.query.filter_by(
        id=tp_id,
        pengaturan_mapel_kelas_id=penugasan_id
    ).first()

    if not tp:
        raise ValueError('Tujuan Pembelajaran tidak ditemukan.')

    daftar_rentang = (
        RentangKetercapaianTP.query
        .filter_by(pengaturan_mapel_kelas_id=penugasan_id)
        .order_by(
            RentangKetercapaianTP.urutan.asc(),
            RentangKetercapaianTP.id.asc()
        )
        .all()
    )

    if not daftar_rentang:
        raise ValueError(
            'Rentang ketercapaian belum diatur untuk penugasan ini.'
        )

    data_nilai = (
        db.session.query(
            NilaiTP.siswa_id,
            NilaiTP.nilai
        )
        .join(
            PenilaianTP,
            NilaiTP.penilaian_tp_id == PenilaianTP.id
        )
        .join(
            Penilaian,
            PenilaianTP.penilaian_id == Penilaian.id
        )
        .filter(
            PenilaianTP.tujuan_pembelajaran_id == tp_id,
            Penilaian.pengaturan_mapel_kelas_id == penugasan_id,
            Penilaian.status.in_(['aktif', 'ditutup']),
            NilaiTP.siswa_id.in_(siswa_ids),
            NilaiTP.nilai.isnot(None)
        )
        .all()
    )

    rekap = {
        siswa_id: {
            'total': Decimal('0'),
            'jumlah': 0
        }
        for siswa_id in siswa_ids
    }

    for siswa_id, nilai in data_nilai:
        if siswa_id not in rekap or nilai is None:
            continue

        rekap[siswa_id]['total'] += Decimal(str(nilai))
        rekap[siswa_id]['jumlah'] += 1

    capaian_lama = {
        item.siswa_id: item
        for item in CapaianTP.query.filter(
            CapaianTP.tujuan_pembelajaran_id == tp_id,
            CapaianTP.siswa_id.in_(siswa_ids)
        ).all()
    }

    hasil = {}

    for siswa_id, data in rekap.items():

        capaian = capaian_lama.get(siswa_id)

        if not capaian:
            capaian = CapaianTP(
                tujuan_pembelajaran_id=tp_id,
                siswa_id=siswa_id
            )
            db.session.add(capaian)

        jumlah = data['jumlah']

        if jumlah == 0:

            capaian.nilai_rata_rata = None
            capaian.jumlah_penilaian = 0
            capaian.kategori_capaian = None
            capaian.status_capaian = 'belum_dinilai'

        else:

            rata_rata = (
                data['total'] / Decimal(jumlah)
            ).quantize(
                DUA_DESIMAL,
                rounding=ROUND_HALF_UP
            )

            kategori = cari_kategori_capaian(
                rata_rata,
                daftar_rentang
            )

            if kategori is None:
                raise ValueError(
                    f'Nilai {rata_rata} tidak masuk ke rentang '
                    f'ketercapaian TP {tp_id}. '
                    'Periksa pengaturan rentang.'
                )

            # Kategori dari database menjadi sumber utama.
            capaian.nilai_rata_rata = rata_rata
            capaian.jumlah_penilaian = jumlah
            capaian.kategori_capaian = kategori

            # Kompatibilitas sementara dengan kode lama.
            # Tidak lagi menggunakan status tetap.
            capaian.status_capaian = kategori

        hasil[siswa_id] = {
            'nilai_rata_rata': capaian.nilai_rata_rata,
            'jumlah_penilaian': capaian.jumlah_penilaian,
            'kategori_capaian': capaian.kategori_capaian,
            'status_capaian': capaian.status_capaian
        }

    db.session.flush()

    return hasil
