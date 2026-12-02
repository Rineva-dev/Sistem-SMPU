
from models import (
    db,
    Guru,
    Kelas,
    Ekstrakurikuler,
    Peminatan,
    TahunPelajaran
)


# =========================================================
# TUGAS YANG DIKELOLA OTOMATIS
# =========================================================

TUGAS_OTOMATIS = {
    "Wali Kelas",
    "Pembina Ekstrakurikuler",
    "Pembina Peminatan"
}


# =========================================================
# FUNGSI BANTU
# =========================================================

def get_base_tahun(kode_tp):
    if not kode_tp:
        return ""

    if "-" in kode_tp:
        kode_tp = kode_tp.split("-")[0]

    if " " in kode_tp:
        kode_tp = kode_tp.split(" ")[0]

    return kode_tp.strip()


def _urai_tugas(nilai):
    if not nilai:
        return []

    if isinstance(nilai, str):
        return [
            tugas.strip()
            for tugas in nilai.split(",")
            if tugas.strip()
        ]

    return []


def _gabungkan_tugas(daftar):
    hasil = []
    sudah_ada = set()

    for tugas in daftar:
        tugas = str(tugas).strip()

        if tugas and tugas not in sudah_ada:
            hasil.append(tugas)
            sudah_ada.add(tugas)

    return hasil


# =========================================================
# SINKRONISASI TUGAS TAMBAHAN GURU
# =========================================================

def sinkronisasi_tugas_tambahan():

    tahun_aktif = TahunPelajaran.query.filter_by(
        aktif=True
    ).first()

    if not tahun_aktif:
        raise ValueError(
            "Tidak ditemukan Tahun Pelajaran yang aktif."
        )

    kode_semester = tahun_aktif.kode
    kode_tahun_dasar = get_base_tahun(kode_semester)

    # -----------------------------------------------------
    # WALI KELAS: MENGGUNAKAN TAHUN DASAR
    # -----------------------------------------------------

    daftar_wali = {
        str(guru_id)
        for (guru_id,) in db.session.query(
            Kelas.wali_kelas_id
        ).filter(
            Kelas.tahun_pelajaran == kode_tahun_dasar,
            Kelas.wali_kelas_id.isnot(None)
        ).distinct().all()
    }

    # -----------------------------------------------------
    # PEMBINA EKSTRAKURIKULER: KODE SEMESTER
    # -----------------------------------------------------

    daftar_pembina_ekskul = {
        str(guru_id)
        for (guru_id,) in db.session.query(
            Ekstrakurikuler.pembina_id
        ).filter(
            Ekstrakurikuler.tahun_pelajaran == kode_semester,
            Ekstrakurikuler.pembina_id.isnot(None)
        ).distinct().all()
    }

    # -----------------------------------------------------
    # PEMBINA PEMINATAN: KODE SEMESTER
    # -----------------------------------------------------

    daftar_pembina_peminatan = {
        str(guru_id)
        for (guru_id,) in db.session.query(
            Peminatan.pembina_id
        ).filter(
            Peminatan.tahun_pelajaran == kode_semester,
            Peminatan.pembina_id.isnot(None)
        ).distinct().all()
    }

    # -----------------------------------------------------
    # SINKRONISASI SELURUH GURU
    # -----------------------------------------------------

    daftar_guru = Guru.query.all()

    for guru in daftar_guru:

        guru_id = str(guru.id)

        tugas_lama = _gabungkan_tugas(
            _urai_tugas(guru.tugas_tambahan)
            +
            _urai_tugas(
                guru.akun.tugas_tambahan if guru.akun else None
            )
        )

        # Pertahankan tugas manual
        tugas_manual = [
            tugas for tugas in tugas_lama
            if tugas not in TUGAS_OTOMATIS
        ]

        # Bentuk ulang tugas otomatis
        tugas_otomatis = []

        if guru_id in daftar_wali:
            tugas_otomatis.append("Wali Kelas")

        if guru_id in daftar_pembina_ekskul:
            tugas_otomatis.append("Pembina Ekstrakurikuler")

        if guru_id in daftar_pembina_peminatan:
            tugas_otomatis.append("Pembina Peminatan")

        tugas_final = _gabungkan_tugas(
            tugas_manual + tugas_otomatis
        )

        hasil = ", ".join(tugas_final) or None

        guru.tugas_tambahan = hasil

        if guru.akun:
            guru.akun.tugas_tambahan = hasil

    # Flush tanpa commit
    db.session.flush()

    return {
        "kode_semester": kode_semester,
        "tahun_dasar": kode_tahun_dasar,
        "jumlah_guru": len(daftar_guru),
        "jumlah_wali_kelas": len(daftar_wali),
        "jumlah_pembina_ekskul": len(daftar_pembina_ekskul),
        "jumlah_pembina_peminatan": len(daftar_pembina_peminatan)
    }
