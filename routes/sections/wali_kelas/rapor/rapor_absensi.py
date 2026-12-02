
from models import (
    db,
    JurnalMengajar,
    AbsensiJurnalMengajar,
    RekapAbsensiRapor
)


def _urutan_jam(jam):
    """Mengurutkan jam dalam format HH:MM."""
    try:
        jam, menit = str(jam).strip().split(":")
        return int(jam) * 60 + int(menit)
    except (ValueError, TypeError):
        return 24 * 60


def rekap_absensi_rapor(
    kelas_id,
    tahun_pelajaran,
    tanggal_mulai,
    tanggal_selesai,
    siswa_ids
):
    """
    Mengambil status absensi dari jurnal pertama
    yang memiliki catatan absensi untuk setiap siswa
    pada setiap tanggal.

    Hari tanpa catatan absensi tidak dihitung.
    """

    hasil = {
        siswa_id: {
            "hadir": 0,
            "sakit": 0,
            "izin": 0,
            "alpha": 0,
            "total_terhitung": 0
        }
        for siswa_id in siswa_ids
    }

    if not siswa_ids:
        return hasil

    data = (
        db.session.query(
            JurnalMengajar.tanggal,
            JurnalMengajar.jam_mulai,
            JurnalMengajar.id.label("jurnal_id"),
            AbsensiJurnalMengajar.siswa_id,
            AbsensiJurnalMengajar.status
        )
        .join(
            AbsensiJurnalMengajar,
            AbsensiJurnalMengajar.jurnal_id == JurnalMengajar.id
        )
        .filter(
            JurnalMengajar.kelas_id == kelas_id,
            JurnalMengajar.tahun_pelajaran == tahun_pelajaran,
            JurnalMengajar.tanggal >= tanggal_mulai,
            JurnalMengajar.tanggal <= tanggal_selesai,
            AbsensiJurnalMengajar.siswa_id.in_(siswa_ids)
        )
        .all()
    )

    # Urutkan berdasarkan tanggal dan jam pelajaran.
    data = sorted(
        data,
        key=lambda item: (
            item.tanggal,
            _urutan_jam(item.jam_mulai),
            item.jurnal_id
        )
    )

    # Ambil satu status pertama untuk setiap siswa per tanggal.
    status_harian = {}

    for item in data:
        kunci = (item.tanggal, item.siswa_id)

        if kunci not in status_harian:
            status_harian[kunci] = item.status

    # Hitung rekap semester.
    for (tanggal, siswa_id), status in status_harian.items():

        if siswa_id not in hasil:
            continue

        if status not in ("hadir", "sakit", "izin", "alpha"):
            continue

        hasil[siswa_id][status] += 1
        hasil[siswa_id]["total_terhitung"] += 1

    return hasil

def ambil_rekap_absensi_final(
    kelas_id,
    tahun_pelajaran,
    tanggal_mulai,
    tanggal_selesai,
    siswa_ids
):
    # Hitung data otomatis dari jurnal
    hasil = rekap_absensi_rapor(
        kelas_id=kelas_id,
        tahun_pelajaran=tahun_pelajaran,
        tanggal_mulai=tanggal_mulai,
        tanggal_selesai=tanggal_selesai,
        siswa_ids=siswa_ids
    )

    # Salin sebagai data awal rekap final
    for siswa_id in siswa_ids:
        data = hasil.get(siswa_id, {})

        hasil[siswa_id] = {
            "hadir": data.get("hadir", 0),
            "sakit": data.get("sakit", 0),
            "izin": data.get("izin", 0),
            "alpha": data.get("alpha", 0),
            "total_terhitung": data.get("total_terhitung", 0),
            "sumber": "otomatis",
            "catatan": None
        }

    if not siswa_ids:
        return hasil

    # Ambil koreksi Wali Kelas
    koreksi = RekapAbsensiRapor.query.filter(
        RekapAbsensiRapor.kelas_id == kelas_id,
        RekapAbsensiRapor.tahun_pelajaran == tahun_pelajaran,
        RekapAbsensiRapor.siswa_id.in_(siswa_ids)
    ).all()

    # Jika ada koreksi, gunakan sebagai angka final
    for item in koreksi:
        hasil[item.siswa_id] = {
            "hadir": item.hadir,
            "sakit": item.sakit,
            "izin": item.izin,
            "alpha": item.alpha,
            "total_terhitung": (
                item.hadir +
                item.sakit +
                item.izin +
                item.alpha
            ),
            "sumber": "koreksi",
            "catatan": item.catatan
        }

    return hasil
