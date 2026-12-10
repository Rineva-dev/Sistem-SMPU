
/* =========================================================
   SMPU HAMZANWADI
   PEMINATAN — PAGE CONTROLLER
   Bootstrap 5 | SPA Compatible
========================================================= */

(() => {
    "use strict";

    const PAGE_SELECTOR = ".peminatan-page";

    let activePage = null;
    let modalInstances = {};
    let semuaSiswaAwal = [];
    let anggotaTerpilih = [];
    let anggotaController = null;

    // =====================================================
    // HELPER
    // =====================================================

    function getPage() {
        return document.querySelector(PAGE_SELECTOR);
    }

    function isActivePage(page = activePage) {
        return Boolean(
            page &&
            page.isConnected &&
            page === getPage()
        );
    }

    function getElement(selector, root = document) {
        return root.querySelector(selector);
    }

    function getModal(id) {
        const element = document.getElementById(id);

        if (!element || !window.bootstrap?.Modal) {
            return null;
        }

        if (!modalInstances[id] ||
            modalInstances[id]._element !== element) {

            modalInstances[id] =
                bootstrap.Modal.getOrCreateInstance(element);
        }

        return modalInstances[id];
    }

    function showModal(id) {
        getModal(id)?.show();
    }

    function hideModal(id) {
        getModal(id)?.hide();
    }

    function setText(element, value) {
        if (element) {
            element.textContent = value ?? "";
        }
    }

    function notifyError(message, error = null) {
        console.error("[PEMINATAN]", message, error || "");

        alert(message);
    }

    // =====================================================
    // PAGE CLEANUP
    // =====================================================

    function cleanupPage() {
        if (anggotaController) {
            anggotaController.abort();
            anggotaController = null;
        }

        Object.entries(modalInstances).forEach(([id, instance]) => {
            const element = document.getElementById(id);

            if (
                element &&
                bootstrap.Modal.getInstance(element)
            ) {
                instance.hide();
            }
        });

        modalInstances = {};
        semuaSiswaAwal = [];
        anggotaTerpilih = [];
        activePage = null;
    }

    // =====================================================
    // INITIALIZATION
    // =====================================================

    function initPeminatanPage() {
        const page = getPage();

        if (!page || page.dataset.initialized === "true") {
            return;
        }

        cleanupPage();

        activePage = page;
        page.dataset.initialized = "true";

        // Simpan data awal siswa sebelum tabel dimodifikasi.
        semuaSiswaAwal = bacaSemuaSiswa(
            getElement("#daftarBelum")
        );

        console.log(
            "[SMPU PEMINATAN] Halaman berhasil diinisialisasi."
        );

        initSearch(page);
    }

    // =====================================================
    // SEARCH PEMINATAN
    // =====================================================

    function initSearch(page) {
        const search = getElement("#searchPeminatan", page);
        const tbody = getElement("#tabelPeminatan", page);

        if (!search || !tbody) return;

        search.addEventListener("input", () => {
            if (!isActivePage(page)) return;

            const keyword = search.value
                .trim()
                .toLowerCase();

            const rows = tbody.querySelectorAll(
                "tr.peminatan-data-row"
            );

            let jumlahTampil = 0;

            rows.forEach(row => {
                const cocok = row.textContent
                    .toLowerCase()
                    .includes(keyword);

                row.hidden = !cocok;

                if (cocok) jumlahTampil++;
            });

            const jumlah = getElement(
                "#jumlahPeminatan",
                page
            );

            setText(
                jumlah,
                `${jumlahTampil} Program`
            );
        });
    }

    // =====================================================
    // EDIT PEMINATAN
    // =====================================================

    function bukaModalEdit(button) {
        const id = button.dataset.id;

        if (!id) return;

        const form = getElement("#formEdit");

        if (!form) return;

        form.action =
            `/data-peminatan/ubah/${encodeURIComponent(id)}`;

        const fields = {
            "#editNama": button.dataset.nama || "",
            "#editPembina": button.dataset.pembina || "",
            "#editKeterangan": button.dataset.keterangan || "",
            "#editTglMulai": button.dataset.tgl_mulai || "",
            "#editTglSelesai": button.dataset.tgl_selesai || ""
        };

        Object.entries(fields).forEach(([selector, value]) => {
            const input = getElement(selector);

            if (input) {
                input.value = value;
            }
        });

        showModal("modalEdit");
    }

    // =====================================================
    // HAPUS PEMINATAN
    // =====================================================

    function bukaModalHapus(button) {
        const id = button.dataset.id;

        if (!id) return;

        const form = getElement("#formHapus");

        if (!form) return;

        form.action =
            `/data-peminatan/hapus/${encodeURIComponent(id)}`;

        showModal("modalHapus");
    }

    // =====================================================
    // BACA DATA SISWA
    // =====================================================

    function bacaSemuaSiswa(container) {
        if (!container) return [];

        return Array.from(
            container.querySelectorAll("tr[data-id]")
        ).map(row => ({
            id: row.dataset.id,
            nisn: row.cells[0]?.textContent.trim() || "-",
            nama: row.cells[1]?.textContent.trim() || "-",
            kelas: row.cells[2]?.textContent.trim() || "-",
            rombel: row.cells[3]?.textContent.trim() || "-"
        }));
    }

    // =====================================================
    // BUKA MODAL ANGGOTA
    // =====================================================

    async function bukaModalAnggota(button) {
        if (!isActivePage()) return;

        const id = button.dataset.id;

        if (!id) return;

        const form = getElement("#formAnggota");
        const nama = getElement("#namaPeminatan");
        const daftarBelum = getElement("#daftarBelum");
        const daftarSudah = getElement("#daftarSudah");

        if (!form || !daftarBelum || !daftarSudah) {
            notifyError(
                "Komponen pengelolaan anggota tidak ditemukan."
            );
            return;
        }

        // Batalkan permintaan sebelumnya.
        if (anggotaController) {
            anggotaController.abort();
        }

        anggotaController = new AbortController();

        const signal = anggotaController.signal;

        anggotaTerpilih = [];

        form.action =
            `/data-peminatan/anggota/${encodeURIComponent(id)}`;

        setText(
            nama,
            button.dataset.nama || "Program Peminatan"
        );

        daftarBelum.innerHTML = `
            <tr>
                <td colspan="4" class="text-center">
                    Memuat data peserta didik...
                </td>
            </tr>
        `;

        daftarSudah.innerHTML = `
            <tr>
                <td colspan="4" class="text-center">
                    Memuat data anggota...
                </td>
            </tr>
        `;

        showModal("modalAnggota");

        try {
            const response = await fetch(
                `/data-peminatan/${encodeURIComponent(id)}/anggota`,
                {
                    method: "GET",
                    credentials: "same-origin",
                    headers: {
                        "Accept": "application/json",
                        "X-Requested-With": "XMLHttpRequest"
                    },
                    signal
                }
            );

            if (!response.ok) {
                throw new Error(
                    `Server memberikan respons ${response.status}`
                );
            }

            const data = await response.json();

            if (!isActivePage() || signal.aborted) {
                return;
            }

            if (!Array.isArray(data.anggota)) {
                throw new Error(
                    "Format data anggota tidak sesuai."
                );
            }

            anggotaTerpilih = data.anggota.map(item => ({
                id: String(item.id)
            }));

            tampilkanDaftar();

        } catch (error) {
            if (error.name === "AbortError") return;

            console.error(
                "[SMPU PEMINATAN] Gagal mengambil anggota:",
                error
            );

            notifyError(
                "Gagal memuat data anggota peminatan. Silakan coba kembali."
            );
        }
    }

    // =====================================================
    // BUAT BARIS SISWA
    // =====================================================

    function buatBarisSiswa(siswa) {
        const tr = document.createElement("tr");

        tr.dataset.id = siswa.id;
        tr.classList.add("pilih-siswa");

        tr.setAttribute("role", "button");
        tr.setAttribute("tabindex", "0");

        const values = [
            siswa.nisn,
            siswa.nama,
            siswa.kelas,
            siswa.rombel
        ];

        values.forEach((value, index) => {
            const td = document.createElement("td");

            td.textContent = value ?? "-";

            if (index === 0) {
                td.classList.add(
                    "font-monospace",
                    "text-muted"
                );
            }

            if (index === 1) {
                td.classList.add("fw-medium");
            }

            tr.appendChild(td);
        });

        return tr;
    }

    // =====================================================
    // TAMPILKAN DAFTAR ANGGOTA
    // =====================================================

    function tampilkanDaftar() {
        if (!isActivePage()) return;

        const daftarBelum = getElement("#daftarBelum");
        const daftarSudah = getElement("#daftarSudah");

        if (!daftarBelum || !daftarSudah) return;

        daftarBelum.replaceChildren();
        daftarSudah.replaceChildren();

        semuaSiswaAwal.forEach(siswa => {
            const sudahAda = anggotaTerpilih.some(
                anggota =>
                    String(anggota.id) === String(siswa.id)
            );

            const baris = buatBarisSiswa(siswa);

            if (sudahAda) {
                daftarSudah.appendChild(baris);
            } else {
                daftarBelum.appendChild(baris);
            }
        });

        updateJumlahAnggota();
        filterAnggota();
    }

    // =====================================================
    // UPDATE JUMLAH ANGGOTA
    // =====================================================

    function updateJumlahAnggota() {
        const belum = getElement("#daftarBelum");
        const sudah = getElement("#daftarSudah");

        const jumlahBelum = getElement("#jmlBelum");
        const jumlahSudah = getElement("#jmlSudah");

        setText(
            jumlahBelum,
            `${belum?.querySelectorAll("tr[data-id]").length || 0} siswa`
        );

        setText(
            jumlahSudah,
            `${sudah?.querySelectorAll("tr[data-id]").length || 0} siswa`
        );
    }

    // =====================================================
    // PILIH / BATAL PILIH BARIS
    // =====================================================

    function togglePilihan(row) {
        if (!row || row.hidden) return;

        row.classList.toggle("table-primary");
        row.classList.toggle("is-selected");
    }

    // =====================================================
    // TAMBAH SISWA
    // =====================================================

    function tambahSiswaTerpilih() {
        const daftarBelum = getElement("#daftarBelum");

        if (!daftarBelum) return;

        daftarBelum.querySelectorAll(
            "tr.table-primary, tr.is-selected"
        ).forEach(row => {
            const id = String(row.dataset.id);

            const siswa = semuaSiswaAwal.find(
                item => String(item.id) === id
            );

            const sudahAda = anggotaTerpilih.some(
                item => String(item.id) === id
            );

            if (siswa && !sudahAda) {
                anggotaTerpilih.push({
                    id: siswa.id
                });
            }
        });

        tampilkanDaftar();
    }

    // =====================================================
    // KELUARKAN SISWA
    // =====================================================

    function keluarkanSiswaTerpilih() {
        const daftarSudah = getElement("#daftarSudah");

        if (!daftarSudah) return;

        const ids = Array.from(
            daftarSudah.querySelectorAll(
                "tr.table-primary, tr.is-selected"
            )
        ).map(row => String(row.dataset.id));

        anggotaTerpilih = anggotaTerpilih.filter(
            siswa => !ids.includes(String(siswa.id))
        );

        tampilkanDaftar();
    }

    // =====================================================
    // PENCARIAN ANGGOTA
    // =====================================================

    function filterAnggota() {
        const searchBelum = getElement("#cariBelum");
        const searchSudah = getElement("#cariSudah");

        const daftarBelum = getElement("#daftarBelum");
        const daftarSudah = getElement("#daftarSudah");

        const keywordBelum =
            searchBelum?.value.trim().toLowerCase() || "";

        const keywordSudah =
            searchSudah?.value.trim().toLowerCase() || "";

        [
            [daftarBelum, keywordBelum],
            [daftarSudah, keywordSudah]
        ].forEach(([container, keyword]) => {
            if (!container) return;

            container.querySelectorAll("tr[data-id]").forEach(row => {
                row.hidden = !row.textContent
                    .toLowerCase()
                    .includes(keyword);
            });
        });
    }

    // =====================================================
    // EVENT DELEGATION — CLICK
    // =====================================================

    document.addEventListener("click", event => {
        const target = event.target instanceof Element
            ? event.target
            : event.target?.parentElement;

        if (!target || !isActivePage()) return;

        const page = target.closest(PAGE_SELECTOR);
        const modalAnggota = target.closest("#modalAnggota");

        // ---------------------------------------------
        // TOMBOL PADA HALAMAN UTAMA
        // ---------------------------------------------

        if (page && page === activePage) {
            const editButton = target.closest(".btn-edit");

            if (editButton) {
                event.preventDefault();
                bukaModalEdit(editButton);
                return;
            }

            const hapusButton = target.closest(".btn-hapus");

            if (hapusButton) {
                event.preventDefault();
                bukaModalHapus(hapusButton);
                return;
            }

            const anggotaButton = target.closest(".btn-anggota");

            if (anggotaButton) {
                event.preventDefault();
                bukaModalAnggota(anggotaButton);
                return;
            }

            const jurnalButton = target.closest(".btn-jurnal");

            if (jurnalButton) {
                event.preventDefault();

                const id = jurnalButton.dataset.id;

                if (id) {
                    window.location.href =
                        `/data-peminatan/${encodeURIComponent(id)}/jurnal`;
                }

                return;
            }
        }

        // ---------------------------------------------
        // TOMBOL DI DALAM MODAL ANGGOTA
        // ---------------------------------------------

        if (!modalAnggota) return;

        const studentRow = target.closest(
            "#daftarBelum tr[data-id], #daftarSudah tr[data-id]"
        );

        if (studentRow) {
            event.preventDefault();
            togglePilihan(studentRow);
            return;
        }

        if (target.closest("#btnTambahSiswa")) {
            event.preventDefault();
            tambahSiswaTerpilih();
            return;
        }

        if (target.closest("#btnKeluarkanSiswa")) {
            event.preventDefault();
            keluarkanSiswaTerpilih();
        }
    });

    // =====================================================
    // EVENT INPUT — PENCARIAN ANGGOTA
    // =====================================================

    document.addEventListener("input", event => {
        const target = event.target;

        if (!(target instanceof HTMLInputElement)) return;

        if (!isActivePage()) return;

        if (
            target.id === "cariBelum" ||
            target.id === "cariSudah"
        ) {
            filterAnggota();
        }
    });

    // =====================================================
    // KEYBOARD ACCESSIBILITY
    // =====================================================

    document.addEventListener("keydown", event => {
        if (event.key !== "Enter" && event.key !== " ") {
            return;
        }

        const target = event.target;

        if (!(target instanceof Element)) return;

        const row = target.closest(
            "#daftarBelum tr[data-id], #daftarSudah tr[data-id]"
        );

        if (!row || target !== row || !isActivePage()) {
            return;
        }

        event.preventDefault();
        togglePilihan(row);
    });

    // =====================================================
    // SIMPAN ANGGOTA
    // =====================================================

    document.addEventListener("submit", event => {
        const form = event.target;

        if (
            !(form instanceof HTMLFormElement) ||
            form.id !== "formAnggota" ||
            !isActivePage()
        ) {
            return;
        }

        event.preventDefault();

        form.querySelectorAll(
            'input[name="anggota_id[]"]'
        ).forEach(input => input.remove());

        anggotaTerpilih.forEach(siswa => {
            const input = document.createElement("input");

            input.type = "hidden";
            input.name = "anggota_id[]";
            input.value = siswa.id;

            form.appendChild(input);
        });

        // Submit native, tanpa memicu event submit kembali.
        HTMLFormElement.prototype.submit.call(form);
    });

    // =====================================================
    // RESET SAAT MODAL DITUTUP
    // =====================================================

    document.addEventListener("hidden.bs.modal", event => {
        if (event.target?.id !== "modalAnggota") return;

        anggotaTerpilih = [];

        if (anggotaController) {
            anggotaController.abort();
            anggotaController = null;
        }
    });

    // =====================================================
    // SPA LIFECYCLE
    // =====================================================

    document.addEventListener(
        "spa:before-page-unload",
        cleanupPage
    );

    document.addEventListener(
        "spa:page-loaded",
        initPeminatanPage
    );

    // =====================================================
    // INITIAL PAGE LOAD
    // =====================================================

    if (document.readyState === "loading") {
        document.addEventListener(
            "DOMContentLoaded",
            initPeminatanPage,
            { once: true }
        );
    } else {
        initPeminatanPage();
    }

    console.log("[SMPU PEMINATAN] Controller siap.");

})();
