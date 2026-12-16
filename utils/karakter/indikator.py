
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
# TERJEMAHAN BAHASA INGGRIS
# =========================================================

TERJEMAHAN_KARAKTER = {
    "A": {
        "nama": "Moral Conduct toward Allah and the Prophet",
        "indikator": {
            "A1": {
                "nama": "Performing obligatory prayers on time",
                "rubrik": {
                    "BM": "Often fails to perform prayers or performs them only after repeated reminders.",
                    "MM": "Performs prayers after being reminded or guided.",
                    "B": "Generally performs prayers on time but occasionally still needs reminders.",
                    "M": "Consistently performs prayers on time through personal awareness."
                }
            },
            "A2": {
                "nama": "Showing gratitude",
                "rubrik": {
                    "BM": "Rarely shows gratitude and often complains or fails to appreciate the blessings received.",
                    "MM": "Expresses gratitude or shows appreciation after being reminded.",
                    "B": "Generally expresses gratitude and appreciates blessings, but is not yet consistent.",
                    "M": "Consistently expresses gratitude through words and daily actions."
                }
            },
            "A3": {
                "nama": "Showing proper manners and sincerity in worship",
                "rubrik": {
                    "BM": "Often disrupts, jokes around, or behaves inappropriately during worship activities despite being reminded.",
                    "MM": "Maintains order and proper manners after being guided or reminded.",
                    "B": "Generally behaves properly and maintains good manners during worship, but occasionally still needs reminders.",
                    "M": "Consistently maintains cleanliness, order, and sincerity during worship without being reminded."
                }
            },
            "A4": {
                "nama": "Reciting the Qur'an with proper tartil",
                "rubrik": {
                    "BM": "Has not yet developed the habit of reading the Qur'an or still requires intensive guidance.",
                    "MM": "Reads the Qur'an with guidance; fluency and accuracy still require significant improvement.",
                    "B": "Reads the Qur'an fairly fluently and begins to pay attention to makhraj and tajwid, but is not yet consistent.",
                    "M": "Reads the Qur'an regularly and with proper tartil according to ability, while striving to maintain accurate makhraj and tajwid."
                }
            },
            "A5": {
                "nama": "Developing the habit of reciting salawat",
                "rubrik": {
                    "BM": "Has not yet developed the habit of reciting salawat despite being encouraged or reminded.",
                    "MM": "Recites salawat when guided or reminded.",
                    "B": "Begins to recite salawat independently but has not yet made it a regular habit.",
                    "M": "Habitually recites salawat through personal awareness and participates in the school's salawat activities."
                }
            }
        }
    },

    "B": {
        "nama": "Moral Conduct toward Parents and Teachers",
        "indikator": {
            "B1": {
                "nama": "Greeting others when meeting and entering or leaving a room",
                "rubrik": {
                    "BM": "Does not offer greetings even when reminded.",
                    "MM": "Offers greetings when reminded.",
                    "B": "Usually greets teachers and parents but occasionally forgets.",
                    "M": "Always greets others first in a polite manner."
                }
            },
            "B2": {
                "nama": "Asking permission when passing others",
                "rubrik": {
                    "BM": "Passes others without asking permission, even after being corrected.",
                    "MM": "Asks permission after being reminded.",
                    "B": "Usually asks permission but sometimes forgets when in a hurry.",
                    "M": "Always asks permission politely in every situation."
                }
            },
            "B3": {
                "nama": "Maintaining eye contact and responding politely",
                "rubrik": {
                    "BM": "Ignores others or responds rudely.",
                    "MM": "Responds politely after being corrected.",
                    "B": "Generally responds politely but sometimes makes little eye contact or gives brief answers.",
                    "M": "Always maintains eye contact, responds respectfully, and listens until the speaker has finished."
                }
            },
            "B4": {
                "nama": "Expressing gratitude and apologizing",
                "rubrik": {
                    "BM": "Rarely expresses gratitude or apologizes.",
                    "MM": "Expresses gratitude or apologizes when reminded.",
                    "B": "Does so spontaneously but is not always timely or sincere.",
                    "M": "Expresses gratitude and apologizes spontaneously, appropriately, and sincerely; is also willing to admit mistakes."
                }
            },
            "B5": {
                "nama": "Listening respectfully to instructions",
                "rubrik": {
                    "BM": "Often interrupts others or pays attention to unrelated activities.",
                    "MM": "Listens when corrected or reminded.",
                    "B": "Generally listens but is occasionally distracted.",
                    "M": "Listens attentively, follows instructions correctly, and asks questions politely."
                }
            }
        }
    },

    "C": {
        "nama": "Moral Conduct toward Oneself",
        "indikator": {
            "C1": {
                "nama": "Maintaining personal hygiene and neat clothing",
                "rubrik": {
                    "BM": "Often appears untidy or unclean despite being corrected.",
                    "MM": "Maintains a neat appearance after being reminded.",
                    "B": "Generally maintains a neat appearance but occasionally overlooks certain details.",
                    "M": "Always maintains personal cleanliness and a neat appearance through personal awareness."
                }
            },
            "C2": {
                "nama": "Being punctual and preparing learning materials",
                "rubrik": {
                    "BM": "Often arrives late and does not bring complete learning materials.",
                    "MM": "Arrives on time or brings complete learning materials when reminded.",
                    "B": "Generally arrives on time and brings complete materials but occasionally forgets.",
                    "M": "Always arrives on time and prepares learning materials without being reminded."
                }
            },
            "C3": {
                "nama": "Managing emotions",
                "rubrik": {
                    "BM": "Often loses control, such as shouting, hitting, or throwing objects, and is difficult to calm down.",
                    "MM": "Can calm down with the help of a teacher or friend.",
                    "B": "Usually manages to calm down but still struggles under significant pressure.",
                    "M": "Can calm oneself, express feelings appropriately, and help calm others."
                }
            },
            "C4": {
                "nama": "Improving oneself after receiving feedback",
                "rubrik": {
                    "BM": "Rejects or ignores feedback.",
                    "MM": "Makes improvements only after repeated reminders.",
                    "B": "Accepts feedback and begins to make changes but is not yet consistent.",
                    "M": "Accepts feedback openly and demonstrates meaningful, lasting improvement."
                }
            },
            "C5": {
                "nama": "Demonstrating independence",
                "rubrik": {
                    "BM": "Always depends on assistance from others.",
                    "MM": "Completes tasks only when accompanied or supervised.",
                    "B": "Completes routine tasks independently but remains hesitant when facing new tasks.",
                    "M": "Acts independently, takes initiative, and completes tasks without being instructed."
                }
            },
            "C6": {
                "nama": "Reading non-academic books independently",
                "rubrik": {
                    "BM": "Has not yet developed the habit of reading non-academic books despite being reminded or guided.",
                    "MM": "Reads non-academic books when reminded or given guidance.",
                    "B": "Begins reading non-academic books on personal initiative but does not yet do so regularly.",
                    "M": "Regularly reads non-academic books independently and demonstrates an interest in broadening knowledge."
                }
            }
        }
    },

    "D": {
        "nama": "Moral Conduct toward Others",
        "indikator": {
            "D1": {
                "nama": "Speaking politely and not making fun of friends",
                "rubrik": {
                    "BM": "Often makes fun of others or uses offensive language.",
                    "MM": "Stops the behavior after being corrected.",
                    "B": "Generally speaks politely but occasionally makes excessive jokes.",
                    "M": "Always speaks politely and discourages or reminds others to stop making fun of people."
                }
            },
            "D2": {
                "nama": "Helping friends without being asked",
                "rubrik": {
                    "BM": "Shows little concern when friends are experiencing difficulties.",
                    "MM": "Helps others only when asked.",
                    "B": "Occasionally offers help, especially to close friends.",
                    "M": "Shows concern and frequently offers help to anyone in need."
                }
            },
            "D3": {
                "nama": "Refraining from bullying",
                "rubrik": {
                    "BM": "Engages in bullying, whether physical, verbal, or cyberbullying.",
                    "MM": "Has been involved in bullying but stops after receiving guidance.",
                    "B": "Does not engage in bullying but remains silent when witnessing such incidents.",
                    "M": "Does not engage in bullying and stands up for victims or reports incidents to teachers."
                }
            },
            "D4": {
                "nama": "Working cooperatively in groups",
                "rubrik": {
                    "BM": "Refuses to participate in or disrupts group activities.",
                    "MM": "Participates in group work when assigned or directed.",
                    "B": "Contributes to group work but still tends to be selective about group members.",
                    "M": "Actively contributes, listens to other members, and helps the group complete its tasks."
                }
            },
            "D5": {
                "nama": "Respecting differences",
                "rubrik": {
                    "BM": "Disregards or looks down on the opinions or habits of others.",
                    "MM": "Accepts differences after being reminded.",
                    "B": "Generally respects differences but sometimes still insists on personal opinions.",
                    "M": "Respects and responds to differences with openness and courtesy."
                }
            }
        }
    },

    "E": {
        "nama": "Moral Conduct toward the Environment",
        "indikator": {
            "E1": {
                "nama": "Disposing of waste in the proper place",
                "rubrik": {
                    "BM": "Often disposes of waste carelessly.",
                    "MM": "Disposes of waste properly after being reminded.",
                    "B": "Generally disposes of waste properly through personal awareness.",
                    "M": "Always disposes of waste properly, picks up litter left by others, and reminds friends to do the same."
                }
            },
            "E2": {
                "nama": "Carrying out classroom cleaning duties",
                "rubrik": {
                    "BM": "Ignores the assigned classroom cleaning schedule.",
                    "MM": "Carries out cleaning duties when reminded.",
                    "B": "Carries out cleaning duties according to the schedule but the results are sometimes inadequate.",
                    "M": "Completes cleaning duties thoroughly and carefully, and helps when friends are unable to attend."
                }
            },
            "E3": {
                "nama": "Taking care of school facilities",
                "rubrik": {
                    "BM": "Damages or defaces school facilities.",
                    "MM": "Takes care of school facilities after being corrected.",
                    "B": "Generally takes care of school facilities but is occasionally careless.",
                    "M": "Takes good care of school facilities and reports or helps repair any damage."
                }
            },
            "E4": {
                "nama": "Conserving water, electricity, and paper",
                "rubrik": {
                    "BM": "Wastes resources and shows little concern for the use of water, electricity, or paper.",
                    "MM": "Uses resources carefully after being reminded.",
                    "B": "Generally conserves resources but occasionally forgets.",
                    "M": "Consistently conserves resources and reminds friends to do the same."
                }
            },
            "E5": {
                "nama": "Caring for plants and the surrounding environment",
                "rubrik": {
                    "BM": "Shows little concern for or damages the environment.",
                    "MM": "Participates in environmental care activities when assigned.",
                    "B": "Participates in environmental care activities but does not yet take initiative.",
                    "M": "Takes the initiative to care for the environment and encourages friends to do the same."
                }
            }
        }
    }
}


# =========================================================
# MENAMBAHKAN TERJEMAHAN KE DATA ASLI
# =========================================================

for aspek in ASPEK_KARAKTER:
    terjemahan_aspek = TERJEMAHAN_KARAKTER.get(aspek["kode"], {})

    aspek["nama_en"] = terjemahan_aspek.get("nama", "")

    for indikator in aspek["indikator"]:
        terjemahan_indikator = (
            terjemahan_aspek
            .get("indikator", {})
            .get(indikator["kode"], {})
        )

        indikator["nama_en"] = terjemahan_indikator.get("nama", "")

        indikator["rubrik_en"] = terjemahan_indikator.get(
            "rubrik",
            {}
        )

# =========================================================
# FUNGSI BANTU
# =========================================================

def daftar_semua_indikator():
    """
    Menghasilkan seluruh indikator dalam satu daftar,
    termasuk nama aspek dan terjemahan bahasa Inggris.
    """
    hasil = []

    for aspek in ASPEK_KARAKTER:
        for indikator in aspek["indikator"]:
            hasil.append({
                **indikator,
                "kode_aspek": aspek["kode"],
                "nama_aspek": aspek["nama"],
                "nama_aspek_en": aspek["nama_en"]
            })

    return hasil


def cari_indikator(kode):
    """
    Mengambil satu indikator berdasarkan kode,
    termasuk data terjemahan bahasa Inggris.
    """
    for aspek in ASPEK_KARAKTER:
        for indikator in aspek["indikator"]:
            if indikator["kode"] == kode:
                return {
                    **indikator,
                    "kode_aspek": aspek["kode"],
                    "nama_aspek": aspek["nama"],
                    "nama_aspek_en": aspek["nama_en"]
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
