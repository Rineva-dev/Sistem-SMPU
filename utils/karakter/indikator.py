
# utils/karakter/indikator.py

"""
Konfigurasi baku Penilaian Karakter SMPU Hamzanwadi.

Predikat:
BM = Belum Muncul
MM = Mulai Muncul
B  = Berkembang
M  = Membudaya

Konfigurasi ini digunakan bersama oleh:
- Form penilaian guru
- Panduan rubrik
- Rekap penilaian
- Integrasi rapor
"""

PREDIKAT_KARAKTER = {
    "BM": {
        "nama": "Belum Muncul",
        "urutan": 1,
        "makna": (
            "Perilaku hampir tidak terlihat, "
            "meskipun sudah diingatkan."
        )
    },
    "MM": {
        "nama": "Mulai Muncul",
        "urutan": 2,
        "makna": (
            "Perilaku mulai muncul setelah "
            "diingatkan atau diarahkan."
        )
    },
    "B": {
        "nama": "Berkembang",
        "urutan": 3,
        "makna": (
            "Perilaku muncul atas kesadaran sendiri, "
            "tetapi belum konsisten."
        )
    },
    "M": {
        "nama": "Membudaya",
        "urutan": 4,
        "makna": (
            "Perilaku konsisten tanpa diingatkan "
            "dan dapat menjadi contoh bagi teman."
        )
    }
}


ASPEK_KARAKTER = [
    {
        "kode": "A",
        "nama": "Akhlak kepada Allah dan Rasul",
        "indikator": [
            {
                "kode": "A1",
                "nama": "Melaksanakan salat wajib tepat waktu",
                "deskripsi": (
                    "Melaksanakan salat wajib tepat waktu "
                    "sesuai tuntunan."
                ),
                "rubrik": {
                    "BM": (
                        "Sering tidak melaksanakan salat atau "
                        "melaksanakannya setelah berulang kali "
                        "diingatkan."
                    ),
                    "MM": (
                        "Melaksanakan salat setelah diingatkan "
                        "atau diarahkan."
                    ),
                    "B": (
                        "Umumnya melaksanakan salat tepat waktu, "
                        "tetapi sesekali masih perlu diingatkan."
                    ),
                    "M": (
                        "Konsisten melaksanakan salat tepat waktu "
                        "atas kesadaran sendiri."
                    )
                }
            },
            {
                "kode": "A2",
                "nama": "Menunjukkan rasa syukur",
                "deskripsi": (
                    "Menunjukkan rasa syukur kepada Allah "
                    "melalui ucapan dan perilaku sehari-hari."
                ),
                "rubrik": {
                    "BM": (
                        "Jarang menunjukkan rasa syukur dan sering "
                        "mengeluh atau tidak menghargai nikmat "
                        "yang diterima."
                    ),
                    "MM": (
                        "Mengucapkan syukur atau menunjukkan "
                        "perilaku menghargai setelah diingatkan."
                    ),
                    "B": (
                        "Umumnya mengucapkan syukur dan menghargai "
                        "nikmat, tetapi belum konsisten."
                    ),
                    "M": (
                        "Konsisten mengungkapkan rasa syukur "
                        "melalui ucapan dan perilaku sehari-hari."
                    )
                }
            },
            {
                "kode": "A3",
                "nama": "Adab dan kesungguhan dalam beribadah",
                "deskripsi": (
                    "Menjaga adab, ketertiban, dan kesungguhan "
                    "selama melaksanakan ibadah."
                ),
                "rubrik": {
                    "BM": (
                        "Sering mengganggu, bercanda, atau tidak "
                        "tertib saat kegiatan ibadah meskipun "
                        "sudah diingatkan."
                    ),
                    "MM": (
                        "Menjaga ketertiban dan adab setelah "
                        "diarahkan atau diingatkan."
                    ),
                    "B": (
                        "Umumnya tertib dan menjaga adab selama "
                        "ibadah, tetapi sesekali masih perlu "
                        "diingatkan."
                    ),
                    "M": (
                        "Konsisten menjaga kebersihan, ketertiban, "
                        "dan kesungguhan selama beribadah tanpa "
                        "diingatkan."
                    )
                }
            },
            {
                "kode": "A4",
                "nama": "Membaca Al-Qur'an dengan tartil",
                "deskripsi": (
                    "Membaca Al-Qur'an dengan tartil sesuai "
                    "kemampuan serta memperhatikan adab "
                    "terhadap Al-Qur'an."
                ),
                "rubrik": {
                    "BM": (
                        "Belum menunjukkan kebiasaan membaca "
                        "Al-Qur'an atau masih memerlukan "
                        "pendampingan intensif."
                    ),
                    "MM": (
                        "Membaca Al-Qur'an dengan bimbingan; "
                        "kelancaran dan ketepatan bacaan masih "
                        "perlu banyak diperbaiki."
                    ),
                    "B": (
                        "Membaca Al-Qur'an cukup lancar dan mulai "
                        "memperhatikan makhraj serta tajwid, "
                        "tetapi belum konsisten."
                    ),
                    "M": (
                        "Membaca Al-Qur'an secara rutin dan tartil "
                        "sesuai kemampuan, serta berupaya menjaga "
                        "ketepatan makhraj dan tajwid."
                    )
                }
            },
            {
                "kode": "A5",
                "nama": "Membiasakan membaca shalawat",
                "deskripsi": (
                    "Membiasakan membaca shalawat kepada "
                    "Nabi Muhammad saw."
                ),
                "rubrik": {
                    "BM": (
                        "Belum terbiasa membaca shalawat meskipun "
                        "telah diajak atau diingatkan."
                    ),
                    "MM": (
                        "Membaca shalawat ketika dipandu "
                        "atau diingatkan."
                    ),
                    "B": (
                        "Mulai membaca shalawat secara mandiri, "
                        "tetapi belum rutin."
                    ),
                    "M": (
                        "Terbiasa membaca shalawat atas kesadaran "
                        "sendiri dan mengikuti pembiasaan "
                        "shalawat di sekolah."
                    )
                }
            }
        ]
    },

    {
        "kode": "B",
        "nama": "Akhlak kepada Orang Tua dan Guru",
        "indikator": [
            {
                "kode": "B1",
                "nama": "Salam saat bertemu dan masuk/keluar ruangan",
                "deskripsi": (
                    "Mengucapkan salam saat bertemu dan "
                    "masuk atau keluar ruangan."
                ),
                "rubrik": {
                    "BM": "Tidak memberi salam meski diingatkan.",
                    "MM": "Memberi salam bila diingatkan.",
                    "B": (
                        "Biasanya memberi salam kepada guru dan "
                        "orang tua, tetapi kadang lupa."
                    ),
                    "M": (
                        "Selalu menyapa dan memberi salam lebih "
                        "dahulu dengan sopan."
                    )
                }
            },
            {
                "kode": "B2",
                "nama": "Permisi saat melewati orang lain",
                "deskripsi": (
                    "Mengucapkan permisi ketika melewati "
                    "orang lain."
                ),
                "rubrik": {
                    "BM": (
                        "Melewati orang tanpa permisi, "
                        "juga setelah ditegur."
                    ),
                    "MM": "Permisi setelah diingatkan.",
                    "B": (
                        "Biasanya permisi, tetapi lupa "
                        "saat terburu-buru."
                    ),
                    "M": "Selalu permisi dengan sopan di mana pun."
                }
            },
            {
                "kode": "B3",
                "nama": "Menatap dan merespons dengan sopan",
                "deskripsi": (
                    "Menatap dan merespons dengan sopan "
                    "saat diajak bicara."
                ),
                "rubrik": {
                    "BM": "Mengabaikan atau menjawab ketus.",
                    "MM": "Merespons sopan setelah ditegur.",
                    "B": (
                        "Umumnya sopan, kadang kurang menatap "
                        "atau menjawab singkat."
                    ),
                    "M": (
                        "Selalu menatap, menjawab santun, "
                        "dan menyimak sampai selesai."
                    )
                }
            },
            {
                "kode": "B4",
                "nama": "Mengucapkan terima kasih dan meminta maaf",
                "deskripsi": (
                    "Mengucapkan terima kasih dan meminta "
                    "maaf dengan tepat."
                ),
                "rubrik": {
                    "BM": "Hampir tidak pernah mengucapkan.",
                    "MM": "Mengucapkan bila diingatkan.",
                    "B": (
                        "Mengucapkan secara spontan, tetapi belum "
                        "selalu tepat waktu atau tulus."
                    ),
                    "M": (
                        "Spontan, tepat, dan tulus; "
                        "berani mengakui kesalahan."
                    )
                }
            },
            {
                "kode": "B5",
                "nama": "Mendengarkan instruksi dengan hormat",
                "deskripsi": (
                    "Mendengarkan instruksi dengan sikap hormat."
                ),
                "rubrik": {
                    "BM": "Sering memotong atau sibuk sendiri.",
                    "MM": "Menyimak bila ditegur.",
                    "B": (
                        "Umumnya menyimak, tetapi sesekali "
                        "terganggu."
                    ),
                    "M": (
                        "Menyimak penuh, mengikuti instruksi "
                        "dengan benar, dan bertanya dengan sopan."
                    )
                }
            }
        ]
    },

    {
        "kode": "C",
        "nama": "Akhlak kepada Diri Sendiri",
        "indikator": [
            {
                "kode": "C1",
                "nama": "Kebersihan diri dan kerapian pakaian",
                "deskripsi": (
                    "Menjaga kebersihan diri dan kerapian pakaian."
                ),
                "rubrik": {
                    "BM": (
                        "Sering tidak rapi atau tidak bersih "
                        "meskipun sudah ditegur."
                    ),
                    "MM": "Rapi setelah diingatkan.",
                    "B": (
                        "Umumnya rapi, tetapi kadang masih "
                        "ada yang terlewat."
                    ),
                    "M": (
                        "Selalu bersih dan rapi atas "
                        "kesadaran sendiri."
                    )
                }
            },
            {
                "kode": "C2",
                "nama": "Tepat waktu dan menyiapkan perlengkapan",
                "deskripsi": (
                    "Datang tepat waktu dan menyiapkan "
                    "perlengkapan belajar."
                ),
                "rubrik": {
                    "BM": (
                        "Sering terlambat dan perlengkapan "
                        "tidak lengkap."
                    ),
                    "MM": (
                        "Tepat waktu atau membawa perlengkapan "
                        "lengkap bila diingatkan."
                    ),
                    "B": (
                        "Umumnya tepat waktu dan lengkap, "
                        "tetapi sesekali lupa."
                    ),
                    "M": (
                        "Selalu tepat waktu dan perlengkapan "
                        "siap tanpa diingatkan."
                    )
                }
            },
            {
                "kode": "C3",
                "nama": "Mengelola emosi",
                "deskripsi": "Mengelola emosi dengan baik.",
                "rubrik": {
                    "BM": (
                        "Sering meledak, seperti membentak, "
                        "memukul, atau membanting, dan sulit "
                        "ditenangkan."
                    ),
                    "MM": (
                        "Dapat tenang setelah dibantu "
                        "guru atau teman."
                    ),
                    "B": (
                        "Biasanya dapat menenangkan diri, "
                        "tetapi masih kewalahan saat tekanan tinggi."
                    ),
                    "M": (
                        "Mampu menenangkan diri dan menyampaikan "
                        "perasaan dengan tepat, serta dapat "
                        "menenangkan teman."
                    )
                }
            },
            {
                "kode": "C4",
                "nama": "Memperbaiki diri setelah menerima masukan",
                "deskripsi": (
                    "Berusaha memperbaiki diri setelah "
                    "diberi masukan."
                ),
                "rubrik": {
                    "BM": "Menolak atau mengabaikan masukan.",
                    "MM": (
                        "Memperbaiki diri setelah diingatkan "
                        "berulang kali."
                    ),
                    "B": (
                        "Menerima masukan dan mulai berubah, "
                        "tetapi belum konsisten."
                    ),
                    "M": (
                        "Menerima masukan dengan terbuka dan "
                        "menunjukkan perubahan nyata yang bertahan."
                    )
                }
            },
            {
                "kode": "C5",
                "nama": "Mandiri",
                "deskripsi": "Menunjukkan sikap mandiri.",
                "rubrik": {
                    "BM": "Selalu bergantung pada bantuan.",
                    "MM": "Mengerjakan sesuatu bila didampingi.",
                    "B": (
                        "Mengerjakan sendiri hal-hal rutin, "
                        "tetapi masih ragu pada hal baru."
                    ),
                    "M": (
                        "Mandiri dan berinisiatif, serta "
                        "menyelesaikan tugas tanpa disuruh."
                    )
                }
            },
            {
                "kode": "C6",
                "nama": "Membaca buku non-pelajaran secara mandiri",
                "deskripsi": (
                    "Membaca buku non-pelajaran secara mandiri "
                    "dan rutin."
                ),
                "rubrik": {
                    "BM": (
                        "Belum menunjukkan kebiasaan membaca "
                        "buku non-pelajaran meskipun telah "
                        "diingatkan atau diarahkan."
                    ),
                    "MM": (
                        "Membaca buku non-pelajaran ketika "
                        "diingatkan atau diberikan arahan."
                    ),
                    "B": (
                        "Mulai membaca buku non-pelajaran atas "
                        "inisiatif sendiri, tetapi belum rutin."
                    ),
                    "M": (
                        "Terbiasa membaca buku non-pelajaran "
                        "secara mandiri dan rutin serta "
                        "menunjukkan minat untuk menambah "
                        "wawasan."
                    )
                }
            }
        ]
    },

    {
        "kode": "D",
        "nama": "Akhlak kepada Sesama",
        "indikator": [
            {
                "kode": "D1",
                "nama": "Berbicara sopan dan tidak mengejek teman",
                "deskripsi": (
                    "Berbicara sopan dan tidak mengejek teman."
                ),
                "rubrik": {
                    "BM": "Sering mengejek atau berkata kasar.",
                    "MM": "Berhenti setelah ditegur.",
                    "B": (
                        "Umumnya sopan, tetapi sesekali "
                        "bercanda berlebihan."
                    ),
                    "M": (
                        "Selalu sopan dan menghentikan atau "
                        "mengingatkan ejekan di sekitarnya."
                    )
                }
            },
            {
                "kode": "D2",
                "nama": "Membantu teman tanpa diminta",
                "deskripsi": (
                    "Bersedia membantu teman tanpa diminta."
                ),
                "rubrik": {
                    "BM": "Tidak peduli saat teman kesulitan.",
                    "MM": "Membantu hanya jika diminta.",
                    "B": (
                        "Sesekali menawarkan bantuan, terutama "
                        "kepada teman dekat."
                    ),
                    "M": (
                        "Peka dan sering menawarkan bantuan "
                        "kepada siapa pun."
                    )
                }
            },
            {
                "kode": "D3",
                "nama": "Tidak melakukan bullying",
                "deskripsi": "Tidak melakukan bullying.",
                "rubrik": {
                    "BM": (
                        "Terlibat dalam bullying, baik fisik, "
                        "verbal, maupun siber."
                    ),
                    "MM": (
                        "Pernah terlibat dalam bullying, "
                        "kemudian berhenti setelah dibina."
                    ),
                    "B": (
                        "Tidak melakukan bullying, tetapi "
                        "masih diam ketika melihat kejadian."
                    ),
                    "M": (
                        "Tidak melakukan bullying, serta "
                        "membela korban atau melaporkan "
                        "kejadian kepada guru."
                    )
                }
            },
            {
                "kode": "D4",
                "nama": "Bekerja sama dalam kelompok",
                "deskripsi": (
                    "Mau bekerja sama dalam kelompok."
                ),
                "rubrik": {
                    "BM": "Menolak atau mengganggu kelompok.",
                    "MM": "Ikut bekerja bila diatur.",
                    "B": (
                        "Berkontribusi, tetapi masih memilih-"
                        "milih anggota kelompok."
                    ),
                    "M": (
                        "Berkontribusi aktif, mendengarkan "
                        "anggota lain, dan membantu kelompok "
                        "menyelesaikan tugas."
                    )
                }
            },
            {
                "kode": "D5",
                "nama": "Menghargai perbedaan",
                "deskripsi": (
                    "Menghargai perbedaan pendapat "
                    "dan kebiasaan teman."
                ),
                "rubrik": {
                    "BM": (
                        "Meremehkan pendapat atau kebiasaan teman."
                    ),
                    "MM": "Menerima perbedaan setelah diingatkan.",
                    "B": (
                        "Umumnya menghargai, tetapi kadang "
                        "masih memaksakan pendapat."
                    ),
                    "M": (
                        "Menghargai dan menanggapi perbedaan "
                        "dengan terbuka dan santun."
                    )
                }
            }
        ]
    },

    {
        "kode": "E",
        "nama": "Akhlak kepada Lingkungan",
        "indikator": [
            {
                "kode": "E1",
                "nama": "Membuang sampah pada tempatnya",
                "deskripsi": (
                    "Membuang sampah pada tempatnya."
                ),
                "rubrik": {
                    "BM": "Sering membuang sampah sembarangan.",
                    "MM": (
                        "Membuang sampah pada tempatnya "
                        "setelah diingatkan."
                    ),
                    "B": (
                        "Umumnya membuang sampah pada tempatnya "
                        "atas kesadaran sendiri."
                    ),
                    "M": (
                        "Selalu membuang sampah pada tempatnya, "
                        "memungut sampah yang bukan miliknya, "
                        "dan mengingatkan teman."
                    )
                }
            },
            {
                "kode": "E2",
                "nama": "Melaksanakan piket kelas",
                "deskripsi": (
                    "Melaksanakan piket kelas dengan tanggung jawab."
                ),
                "rubrik": {
                    "BM": "Mengabaikan jadwal piket.",
                    "MM": "Melaksanakan piket bila diingatkan.",
                    "B": (
                        "Melaksanakan piket sesuai jadwal, "
                        "tetapi hasilnya masih sekadarnya."
                    ),
                    "M": (
                        "Melaksanakan piket dengan tuntas dan "
                        "teliti, serta membantu ketika ada "
                        "teman berhalangan."
                    )
                }
            },
            {
                "kode": "E3",
                "nama": "Merawat fasilitas sekolah",
                "deskripsi": (
                    "Merawat fasilitas sekolah seperti meja, "
                    "kursi, buku, dan alat."
                ),
                "rubrik": {
                    "BM": "Merusak atau mencoret fasilitas.",
                    "MM": "Merawat fasilitas setelah ditegur.",
                    "B": (
                        "Umumnya merawat fasilitas, tetapi "
                        "sesekali masih ceroboh."
                    ),
                    "M": (
                        "Merawat fasilitas dengan baik dan "
                        "melaporkan atau membantu memperbaiki "
                        "kerusakan."
                    )
                }
            },
            {
                "kode": "E4",
                "nama": "Hemat air, listrik, dan kertas",
                "deskripsi": (
                    "Menghemat penggunaan air, listrik, dan kertas."
                ),
                "rubrik": {
                    "BM": (
                        "Boros dan tidak memedulikan penggunaan "
                        "air, listrik, atau kertas."
                    ),
                    "MM": "Berhemat setelah diingatkan.",
                    "B": (
                        "Umumnya berhemat, tetapi sesekali "
                        "masih lupa."
                    ),
                    "M": (
                        "Konsisten berhemat dan mengingatkan "
                        "teman untuk melakukan hal yang sama."
                    )
                }
            },
            {
                "kode": "E5",
                "nama": "Peduli tanaman dan lingkungan sekitar",
                "deskripsi": (
                    "Peduli terhadap tanaman dan lingkungan sekitar."
                ),
                "rubrik": {
                    "BM": "Tidak peduli atau merusak lingkungan.",
                    "MM": (
                        "Terlibat dalam menjaga lingkungan "
                        "bila ditugaskan."
                    ),
                    "B": (
                        "Terlibat dalam kegiatan menjaga "
                        "lingkungan, tetapi belum berinisiatif."
                    ),
                    "M": (
                        "Berinisiatif merawat dan mengajak "
                        "teman menjaga lingkungan."
                    )
                }
            }
        ]
    }
]


# =========================================================
# FUNGSI BANTU
# =========================================================

def daftar_semua_indikator():
    """
    Menghasilkan seluruh indikator dalam satu daftar.
    """
    hasil = []

    for aspek in ASPEK_KARAKTER:
        for indikator in aspek["indikator"]:
            hasil.append({
                **indikator,
                "kode_aspek": aspek["kode"],
                "nama_aspek": aspek["nama"]
            })

    return hasil


def cari_indikator(kode):
    """
    Mengambil satu indikator berdasarkan kode, misalnya A1 atau C6.
    """
    for aspek in ASPEK_KARAKTER:
        for indikator in aspek["indikator"]:
            if indikator["kode"] == kode:
                return {
                    **indikator,
                    "kode_aspek": aspek["kode"],
                    "nama_aspek": aspek["nama"]
                }

    return None


def validasi_nilai_karakter(nilai_aspek, wajib_lengkap=False):
    """
    Memvalidasi kode indikator dan predikat.

    nilai_aspek harus berupa dictionary:
    {"A1": "M", "A2": "B"}
    """

    if not isinstance(nilai_aspek, dict):
        return False, "Format nilai karakter tidak valid."

    indikator_valid = {
        item["kode"]
        for item in daftar_semua_indikator()
    }

    # Tolak kode indikator yang tidak dikenal.
    for kode, predikat in nilai_aspek.items():
        if kode not in indikator_valid:
            return False, f"Kode indikator {kode} tidak dikenal."

        if predikat not in PREDIKAT_KARAKTER:
            return False, (
                f"Predikat untuk indikator {kode} "
                f"tidak valid."
            )

    # Pastikan semua indikator terisi jika diminta.
    if wajib_lengkap:
        belum_diisi = indikator_valid - set(nilai_aspek.keys())

        if belum_diisi:
            return False, (
                "Masih ada indikator yang belum dinilai: "
                + ", ".join(sorted(belum_diisi))
            )

    return True, None


def jumlah_indikator_karakter():
    """
    Mengembalikan jumlah seluruh indikator.
    """
    return sum(
        len(aspek["indikator"])
        for aspek in ASPEK_KARAKTER
    )
