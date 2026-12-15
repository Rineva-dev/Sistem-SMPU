
from utils.karakter.indikator import ASPEK_KARAKTER, PREDIKAT_KARAKTER


URUTAN_PREDIKAT = {
    "BM": 1,
    "MM": 2,
    "B": 3,
    "M": 4,
}


def _ambil_indikator():
    """Mengumpulkan seluruh indikator beserta nama aspek."""
    hasil = []

    for aspek in ASPEK_KARAKTER:
        for indikator in aspek.get("indikator", []):
            hasil.append({
                "kode": indikator["kode"],
                "nama": indikator["nama"],
                "aspek": aspek["nama"],
            })

    return hasil


def _kelompokkan_indikator(nilai_aspek):
    indikator = _ambil_indikator()

    kelompok = {
        "BM": [],
        "MM": [],
        "B": [],
        "M": [],
    }

    for item in indikator:
        predikat = nilai_aspek.get(item["kode"])

        if predikat in kelompok:
            kelompok[predikat].append(item)

    return kelompok


def _ringkas_aspek(nilai_aspek):
    """Menentukan gambaran perkembangan setiap aspek."""
    ringkasan = []

    for aspek in ASPEK_KARAKTER:
        daftar = aspek.get("indikator", [])
        nilai = [
            nilai_aspek.get(item["kode"])
            for item in daftar
            if nilai_aspek.get(item["kode"]) in URUTAN_PREDIKAT
        ]

        if not nilai:
            continue

        skor = sum(URUTAN_PREDIKAT[v] for v in nilai) / len(nilai)

        if skor >= 3.5:
            kategori = "sangat_baik"
        elif skor >= 2.5:
            kategori = "berkembang"
        elif skor >= 1.5:
            kategori = "mulai"
        else:
            kategori = "perlu_pendampingan"

        ringkasan.append({
            "nama": aspek["nama"],
            "kategori": kategori,
            "jumlah": len(nilai),
        })

    return ringkasan


def _gabungkan_nama(daftar, batas=3):
    """Menggabungkan nama aspek tanpa membuat kalimat terlalu panjang."""
    nama = [item["nama"] for item in daftar[:batas]]

    if not nama:
        return ""

    if len(nama) == 1:
        return nama[0]

    if len(nama) == 2:
        return f"{nama[0]} dan {nama[1]}"

    return f"{', '.join(nama[:-1])}, dan {nama[-1]}"


def _susun_catatan(ringkasan):
    baik = [
        item for item in ringkasan
        if item["kategori"] in ("sangat_baik", "berkembang")
    ]

    perlu = [
        item for item in ringkasan
        if item["kategori"] in ("mulai", "perlu_pendampingan")
    ]

    if baik and perlu:
        return (
            f"Menunjukkan perkembangan karakter yang positif pada aspek "
            f"{_gabungkan_nama(baik)}. "
            f"Perkembangan pada aspek { _gabungkan_nama(perlu) } "
            f"masih perlu diperkuat melalui pembiasaan dan pendampingan "
            f"secara berkelanjutan."
        )

    if baik:
        return (
            f"Menunjukkan perkembangan karakter yang positif pada aspek "
            f"{_gabungkan_nama(baik)}. "
            f"Perkembangan tersebut perlu dipertahankan dan dibiasakan "
            f"secara konsisten dalam kehidupan sehari-hari."
        )

    if perlu:
        return (
            f"Masih memerlukan penguatan karakter pada aspek "
            f"{_gabungkan_nama(perlu)} melalui pembiasaan, keteladanan, "
            f"dan pendampingan yang berkelanjutan."
        )

    return ""


def _susun_kekuatan(kelompok, ringkasan):
    aspek_kuat = [
        item for item in ringkasan
        if item["kategori"] in ("sangat_baik", "berkembang")
    ]

    if not aspek_kuat:
        return ""

    membudaya = len(kelompok["M"])
    berkembang = len(kelompok["B"])

    if membudaya and berkembang:
        pembuka = "Menunjukkan sikap dan kebiasaan positif"
    elif membudaya:
        pembuka = "Telah membiasakan perilaku positif"
    else:
        pembuka = "Mulai menunjukkan perkembangan perilaku positif"

    return (
        f"{pembuka} pada aspek "
        f"{_gabungkan_nama(aspek_kuat)}."
    )


def _susun_perlu_dikembangkan(ringkasan):
    aspek_perlu = [
        item for item in ringkasan
        if item["kategori"] in ("mulai", "perlu_pendampingan")
    ]

    if not aspek_perlu:
        return ""

    nama = _gabungkan_nama(aspek_perlu)

    return (
        f"Perlu meningkatkan pembiasaan dan konsistensi perilaku "
        f"positif pada aspek {nama}."
    )


def _susun_catatan(ringkasan):
    baik = [
        item for item in ringkasan
        if item["kategori"] in ("sangat_baik", "berkembang")
    ]

    perlu = [
        item for item in ringkasan
        if item["kategori"] in ("mulai", "perlu_pendampingan")
    ]

    nama_baik = _gabungkan_nama(baik)
    nama_perlu = _gabungkan_nama(perlu)

    if baik and perlu:
        return (
            f"Menunjukkan perkembangan karakter yang positif pada aspek "
            f"{nama_baik}. Perkembangan pada aspek {nama_perlu} "
            f"masih perlu diperkuat melalui pembiasaan dan pendampingan "
            f"secara konsisten."
        )

    if baik:
        return (
            f"Menunjukkan perkembangan karakter yang positif pada aspek "
            f"{nama_baik}. Perilaku positif tersebut perlu dipertahankan "
            f"dan diterapkan secara konsisten dalam kehidupan sehari-hari."
        )

    if perlu:
        return (
            f"Sedang mengembangkan karakter pada aspek {nama_perlu} "
            f"dan masih memerlukan pembiasaan serta pendampingan "
            f"secara berkelanjutan."
        )

    return (
        "Perkembangan karakter mulai teridentifikasi melalui hasil "
        "pengamatan dan perlu terus diperkuat melalui pembiasaan positif."
    )


def _susun_kekuatan(kelompok, ringkasan):
    aspek_kuat = [
        item for item in ringkasan
        if item["kategori"] in ("sangat_baik", "berkembang")
    ]

    if aspek_kuat:
        membudaya = len(kelompok["M"])
        berkembang = len(kelompok["B"])

        if membudaya and berkembang:
            pembuka = "Menunjukkan sikap dan kebiasaan positif"
        elif membudaya:
            pembuka = "Telah membiasakan perilaku positif"
        else:
            pembuka = "Menunjukkan perkembangan perilaku positif"

        return (
            f"{pembuka} pada aspek "
            f"{_gabungkan_nama(aspek_kuat)}."
        )

    # Tetap berikan keterangan ketika belum ada aspek yang
    # mencapai kategori berkembang.
    return (
        "Mulai menunjukkan potensi perilaku positif yang perlu "
        "diperkuat melalui pembiasaan, keteladanan, dan bimbingan."
    )


def _susun_perlu_dikembangkan(ringkasan):
    aspek_perlu = [
        item for item in ringkasan
        if item["kategori"] in ("mulai", "perlu_pendampingan")
    ]

    if aspek_perlu:
        nama = _gabungkan_nama(aspek_perlu)

        return (
            f"Perlu meningkatkan pembiasaan dan konsistensi perilaku "
            f"positif pada aspek {nama}."
        )

    # Jika seluruh aspek sudah berkembang baik, gunakan penguatan
    # dan pemeliharaan karakter sebagai fokus pengembangan.
    return (
        "Perlu mempertahankan kedisiplinan, tanggung jawab, "
        "dan konsistensi dalam menerapkan perilaku positif "
        "di lingkungan sekolah maupun rumah."
    )


def _susun_tindak_lanjut(ringkasan):
    aspek_perlu = [
        item for item in ringkasan
        if item["kategori"] in ("mulai", "perlu_pendampingan")
    ]

    if aspek_perlu:
        return (
            "Memberikan pendampingan, keteladanan, dan pembiasaan "
            "secara berkelanjutan pada aspek "
            f"{_gabungkan_nama(aspek_perlu)} di lingkungan sekolah "
            "dan rumah."
        )

    return (
        "Memberikan penguatan positif melalui pembiasaan, keteladanan, "
        "dan kesempatan menerapkan perilaku baik secara konsisten "
        "di lingkungan sekolah dan rumah."
    )


def generate_narasi_karakter(nilai_aspek):
    """
    Menghasilkan empat bagian narasi karakter.
    Seluruh bagian terisi apabila minimal satu indikator dinilai.
    """

    nilai_aspek = nilai_aspek or {}

    kelompok = _kelompokkan_indikator(nilai_aspek)
    ringkasan = _ringkas_aspek(nilai_aspek)

    jumlah_terisi = sum(len(v) for v in kelompok.values())

    # Belum ada penilaian sama sekali:
    # jangan membuat narasi yang seolah-olah sudah ada pengamatan.
    if jumlah_terisi == 0:
        return {
            "catatan_perkembangan": "",
            "kekuatan": "",
            "perlu_dikembangkan": "",
            "rencana_tindak_lanjut": "",
        }

    hasil = {
        "catatan_perkembangan": _susun_catatan(ringkasan),
        "kekuatan": _susun_kekuatan(kelompok, ringkasan),
        "perlu_dikembangkan": _susun_perlu_dikembangkan(ringkasan),
        "rencana_tindak_lanjut": _susun_tindak_lanjut(ringkasan),
    }

    # Pemeriksaan terakhir agar tidak ada bagian kosong.
    for nama, teks in hasil.items():
        if not teks or not teks.strip():
            raise ValueError(
                f"Narasi karakter {nama} tidak boleh kosong."
            )

    return hasil
