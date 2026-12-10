
/* =========================================================
   SMPU HAMZANWADI
   EKSTRAKURIKULER — PAGE CONTROLLER
   Bootstrap 5 | SPA Compatible
========================================================= */

(() => {
    "use strict";

    const PAGE_SELECTOR = ".ekskul-page";

    const SELECTORS = {
        modalTambah: "#modalTambah",
        modalEdit: "#modalEdit",
        modalAnggota: "#modalAnggota",
        modalHapus: "#modalHapus",
        formEdit: "#formEdit",
        formAnggota: "#formAnggota",
        formHapus: "#formHapus",
        daftarBelum: "#daftarBelum",
        daftarSudah: "#daftarSudah"
    };

    // =====================================================
    // HELPER
    // =====================================================

    function getElement(selector, parent = document) {
        return parent.querySelector(selector);
    }

    function getModal(selector) {
        const element = getElement(selector);

        if (!element || !window.bootstrap?.Modal) {
            return null;
        }

        return bootstrap.Modal.getOrCreateInstance(element, {
            backdrop: "static",
            keyboard: false
        });
    }

    function openModal(selector) {
        const modal = getModal(selector);

        if (modal) {
            modal.show();
        }
    }

    function closeModal(selector) {
        const modal = getModal(selector);

        if (modal) {
            modal.hide();
        }
    }

    function setText(selector, value) {
        const element = getElement(selector);

        if (element) {
            element.textContent = value ?? "";
        }
    }

    function escapeSelector(value) {
        if (window.CSS?.escape) {
            return CSS.escape(String(value));
        }

        return String(value).replace(/["\\]/g, "\\$&");
    }

    // =====================================================
    // INISIALISASI HALAMAN
    // =====================================================

    function initEkstrakurikulerPage() {
        const page = getElement(PAGE_SELECTOR);

        if (!page) return;

        // Mencegah event halaman dipasang berulang.
        if (page.dataset.initialized === "true") {
            return;
        }

        page.dataset.initialized = "true";

        console.log("[EKSKUL] Halaman berhasil diinisialisasi.");

        initMainSearch(page);
        initMemberSearch(page);
        initMemberCounters();
    }

    
    // =====================================================
    // PENCARIAN + PAGINATION TABEL UTAMA
    // =====================================================

    function initMainSearch(page) {
        const searchInput = getElement("#ekskulSearch", page);
        const table = page.querySelector("table");
        const tbody = table?.querySelector("tbody");

        if (!tbody) return;

        const rows = Array.from(
            tbody.querySelectorAll(".ekskul-data-row")
        );

        const emptyData = getElement("#ekskulEmptySearch", page);
        const noResult = getElement("#ekskulNoSearch", page);

        const pagination = getElement("#ekskulPagination", page);
        const pageSizeSelect = getElement("#ekskulPageSize", page);
        const pageNumbers = getElement("#ekskulPageNumbers", page);

        const prevButton = getElement("#ekskulPrevPage", page);
        const nextButton = getElement("#ekskulNextPage", page);

        const startInfo = getElement("#ekskulStart", page);
        const endInfo = getElement("#ekskulEnd", page);
        const totalInfo = getElement("#ekskulTotal", page);

        if (!pagination || !pageSizeSelect || !pageNumbers) {
            return;
        }

        // Hindari inisialisasi berulang pada elemen yang sama.
        if (pagination.dataset.initialized === "true") return;
        pagination.dataset.initialized = "true";

        let currentPage = 1;
        let pageSize = 10;

        let filteredRows = [...rows];

        function getTotalPages() {
            if (pageSize === "all") {
                return filteredRows.length > 0 ? 1 : 0;
            }

            return Math.ceil(filteredRows.length / pageSize);
        }

        function renderPagination() {
            const total = filteredRows.length;
            const totalPages = getTotalPages();

            if (currentPage > totalPages) {
                currentPage = Math.max(1, totalPages);
            }

            const startIndex = pageSize === "all"
                ? 0
                : (currentPage - 1) * pageSize;

            const endIndex = pageSize === "all"
                ? total
                : Math.min(startIndex + pageSize, total);

            // Sembunyikan seluruh baris terlebih dahulu.
            rows.forEach(row => {
                row.hidden = true;
            });

            // Tampilkan baris sesuai halaman.
            filteredRows.slice(startIndex, endIndex).forEach(row => {
                row.hidden = false;
            });

            // Nomor urut mengikuti halaman.
            filteredRows.forEach((row, index) => {
                const numberCell = row.querySelector("td:first-child");
                const numberText = numberCell?.querySelector(".ekskul-row-number");

                if (numberText) {
                    numberText.textContent = String(index + 1).padStart(2, "0");
                } else if (numberCell) {
                    numberCell.textContent = index + 1;
                }
            });

            // Informasi footer.
            if (startInfo) {
                startInfo.textContent = total ? startIndex + 1 : 0;
            }

            if (endInfo) {
                endInfo.textContent = endIndex;
            }

            if (totalInfo) {
                totalInfo.textContent = total;
            }

            // Status data kosong.
            if (emptyData) {
                emptyData.hidden = rows.length !== 0;
            }

            if (noResult) {
                noResult.hidden = !searchInput?.value.trim() || total > 0;
            }

            // Tombol navigasi.
            if (prevButton) {
                prevButton.disabled =
                    currentPage <= 1 || totalPages === 0;
            }

            if (nextButton) {
                nextButton.disabled =
                    currentPage >= totalPages || totalPages === 0;
            }

            renderPageNumbers(totalPages);

            pagination.hidden = rows.length === 0;
        }

        function renderPageNumbers(totalPages) {
            pageNumbers.innerHTML = "";

            if (totalPages <= 1) return;

            const maxButtons = 5;

            let start = Math.max(
                1,
                currentPage - Math.floor(maxButtons / 2)
            );

            let end = Math.min(
                totalPages,
                start + maxButtons - 1
            );

            start = Math.max(1, end - maxButtons + 1);

            function addButton(number) {
                const button = document.createElement("button");

                button.type = "button";
                button.className =
                    "ekskul-page-number" +
                    (number === currentPage ? " active" : "");

                button.textContent = number;
                button.setAttribute(
                    "aria-label",
                    `Halaman ${number}`
                );

                if (number === currentPage) {
                    button.setAttribute("aria-current", "page");
                }

                button.addEventListener("click", () => {
                    currentPage = number;
                    renderPagination();
                });

                pageNumbers.appendChild(button);
            }

            if (start > 1) {
                addButton(1);

                if (start > 2) {
                    const dots = document.createElement("span");
                    dots.className = "ekskul-page-dots";
                    dots.textContent = "…";
                    pageNumbers.appendChild(dots);
                }
            }

            for (let number = start; number <= end; number++) {
                addButton(number);
            }

            if (end < totalPages) {
                if (end < totalPages - 1) {
                    const dots = document.createElement("span");
                    dots.className = "ekskul-page-dots";
                    dots.textContent = "…";
                    pageNumbers.appendChild(dots);
                }

                addButton(totalPages);
            }
        }

        function filterRows() {
            const keyword = (searchInput?.value || "")
                .trim()
                .toLowerCase();

            filteredRows = rows.filter(row => {
                const searchable = (
                    row.dataset.search ||
                    row.textContent ||
                    ""
                ).toLowerCase();

                return searchable.includes(keyword);
            });

            currentPage = 1;
            renderPagination();
        }

        // Pencarian.
        if (searchInput) {
            searchInput.addEventListener("input", filterRows);

            searchInput.addEventListener("keydown", event => {
                if (event.key === "Escape") {
                    searchInput.value = "";
                    filterRows();
                    searchInput.blur();
                }
            });
        }

        // Pilihan jumlah baris.
        pageSizeSelect.addEventListener("change", () => {
            pageSize = pageSizeSelect.value === "all"
                ? "all"
                : Number(pageSizeSelect.value);

            currentPage = 1;
            renderPagination();
        });

        // Halaman sebelumnya.
        prevButton?.addEventListener("click", () => {
            if (currentPage > 1) {
                currentPage--;
                renderPagination();
            }
        });

        // Halaman berikutnya.
        nextButton?.addEventListener("click", () => {
            if (currentPage < getTotalPages()) {
                currentPage++;
                renderPagination();
            }
        });

        // Render awal.
        renderPagination();
    }

    // =====================================================
    // PENCARIAN ANGGOTA
    // =====================================================

    function initMemberSearch(page) {
        const searchBelum = getElement("#cariBelum", page);
        const searchSudah = getElement("#cariSudah", page);

        if (searchBelum) {
            searchBelum.addEventListener("input", () => {
                filterMemberRows("#daftarBelum", searchBelum.value);
            });
        }

        if (searchSudah) {
            searchSudah.addEventListener("input", () => {
                filterMemberRows("#daftarSudah", searchSudah.value);
            });
        }
    }

    function filterMemberRows(tbodySelector, keyword) {
        const tbody = getElement(tbodySelector);

        if (!tbody) return;

        const query = String(keyword || "")
            .trim()
            .toLowerCase();

        tbody.querySelectorAll("tr").forEach(row => {
            const searchable = (
                row.dataset.search ||
                row.textContent ||
                ""
            ).toLowerCase();

            row.hidden = !searchable.includes(query);
        });
    }

    // =====================================================
    // HITUNG JUMLAH ANGGOTA
    // =====================================================

    function hitungJumlahAnggota() {
        const belum = getElement(SELECTORS.daftarBelum);
        const sudah = getElement(SELECTORS.daftarSudah);

        if (!belum || !sudah) return;

        const jumlahBelum = belum.querySelectorAll("tr").length;
        const jumlahSudah = sudah.querySelectorAll("tr").length;

        setText("#jmlBelum", jumlahBelum);
        setText("#jmlSudah", jumlahSudah);

        const tombolTambah = getElement("#btnTambahSiswa");
        const tombolKeluarkan = getElement("#btnKeluarkanSiswa");

        if (tombolTambah) {
            tombolTambah.disabled = !belum.querySelector(".table-active");
        }

        if (tombolKeluarkan) {
            tombolKeluarkan.disabled = !sudah.querySelector(".table-active");
        }
    }

    function initMemberCounters() {
        hitungJumlahAnggota();
    }

    // =====================================================
    // PILIH / BATAL PILIH SISWA
    // =====================================================

    function toggleStudentSelection(row) {
        if (!row || row.hidden) return;

        row.classList.toggle("table-active");

        hitungJumlahAnggota();
    }

    // =====================================================
    // PINDAHKAN SISWA
    // =====================================================

    function pindahkanSiswa(dariSelector, keSelector) {
        const dari = getElement(dariSelector);
        const ke = getElement(keSelector);

        if (!dari || !ke) return;

        const selectedRows = Array.from(
            dari.querySelectorAll("tr.table-active")
        );

        selectedRows.forEach(row => {
            row.classList.remove("table-active");
            row.hidden = false;

            ke.appendChild(row);
        });

        // Reset pencarian agar semua anggota terlihat setelah dipindahkan.
        const searchBelum = getElement("#cariBelum");
        const searchSudah = getElement("#cariSudah");

        if (searchBelum) {
            filterMemberRows("#daftarBelum", searchBelum.value);
        }

        if (searchSudah) {
            filterMemberRows("#daftarSudah", searchSudah.value);
        }

        hitungJumlahAnggota();
    }

    // =====================================================
    // RESET DAFTAR ANGGOTA
    // =====================================================

    function resetDaftarAnggota() {
        const belum = getElement(SELECTORS.daftarBelum);
        const sudah = getElement(SELECTORS.daftarSudah);

        if (!belum || !sudah) return;

        // Kembalikan seluruh siswa ke kolom kiri.
        Array.from(sudah.querySelectorAll("tr")).forEach(row => {
            row.classList.remove("table-active");
            row.hidden = false;

            belum.appendChild(row);
        });

        // Bersihkan pencarian.
        const searchBelum = getElement("#cariBelum");
        const searchSudah = getElement("#cariSudah");

        if (searchBelum) searchBelum.value = "";
        if (searchSudah) searchSudah.value = "";

        filterMemberRows("#daftarBelum", "");
        filterMemberRows("#daftarSudah", "");

        hitungJumlahAnggota();
    }

    // =====================================================
    // BUKA MODAL EDIT
    // =====================================================

    function bukaModalEdit(button) {
        const id = button.dataset.id;

        const form = getElement("#formEdit");
        const nama = getElement("#editNama");
        const pembina = getElement("#editPembina");
        const keterangan = getElement("#editKeterangan");
        const tanggalMulai = getElement("#editTglMulai");
        const tanggalSelesai = getElement("#editTglSelesai");

        if (!form || !id) return;

        form.action = `/data-ekskul/ubah/${encodeURIComponent(id)}`;

        if (nama) nama.value = button.dataset.nama || "";
        if (pembina) pembina.value = button.dataset.pembina || "";
        if (keterangan) keterangan.value = button.dataset.keterangan || "";

        if (tanggalMulai) {
            tanggalMulai.value = button.dataset.tgl_mulai || "";
        }

        if (tanggalSelesai) {
            tanggalSelesai.value = button.dataset.tgl_selesai || "";
        }

        openModal(SELECTORS.modalEdit);
    }

    // =====================================================
    // BUKA MODAL HAPUS
    // =====================================================

    function bukaModalHapus(button) {
        const id = button.dataset.id;
        const nama = button.dataset.nama;

        const form = getElement("#formHapus");

        if (!form || !id) return;

        form.action = `/data-ekskul/hapus/${encodeURIComponent(id)}`;

        setText("#namaHapus", nama || "ini");

        openModal(SELECTORS.modalHapus);
    }

    // =====================================================
    // BUKA MODAL ANGGOTA
    // =====================================================

    async function bukaModalAnggota(button) {
        const idEkskul = button.dataset.id;
        const namaEkskul = button.dataset.nama || "Ekstrakurikuler";

        const form = getElement("#formAnggota");
        const tbodyBelum = getElement(SELECTORS.daftarBelum);
        const tbodySudah = getElement(SELECTORS.daftarSudah);

        if (!idEkskul || !form || !tbodyBelum || !tbodySudah) {
            return;
        }

        const endpoint = `/data-ekskul/${encodeURIComponent(idEkskul)}/anggota`;

        form.action = `/data-ekskul/anggota/${encodeURIComponent(idEkskul)}`;

        setText("#namaEkskul", namaEkskul);

        // Selalu bersihkan status pilihan sebelumnya.
        resetDaftarAnggota();

        const tombolSimpan = getElement("#btnSimpanAnggota");

        if (tombolSimpan) {
            tombolSimpan.disabled = true;
            tombolSimpan.innerHTML =
                '<i class="fas fa-spinner fa-spin"></i> Memuat Anggota...';
        }

        openModal(SELECTORS.modalAnggota);

        try {
            const response = await fetch(endpoint, {
                method: "GET",
                credentials: "same-origin",
                headers: {
                    "Accept": "application/json",
                    "X-Requested-With": "XMLHttpRequest"
                }
            });

            if (!response.ok) {
                throw new Error(
                    `Server memberikan respons ${response.status}`
                );
            }

            const anggotaTerdaftar = await response.json();

            if (!Array.isArray(anggotaTerdaftar)) {
                throw new Error("Format data anggota tidak sesuai.");
            }

            // Pastikan seluruh siswa berada di kiri sebelum pemetaan.
            resetDaftarAnggota();

            anggotaTerdaftar.forEach(item => {
                const selector = `tr[data-id="${escapeSelector(item.id)}"]`;

                const row = tbodyBelum.querySelector(selector);

                if (row) {
                    row.classList.remove("table-active");
                    row.hidden = false;

                    tbodySudah.appendChild(row);
                }
            });

            hitungJumlahAnggota();

        } catch (error) {
            console.error("[EKSKUL] Gagal memuat anggota:", error);

            alert(
                "Data anggota tidak berhasil dimuat. " +
                "Silakan tutup modal dan coba kembali."
            );

        } finally {
            if (tombolSimpan) {
                tombolSimpan.disabled = false;
                tombolSimpan.innerHTML =
                    '<i class="fas fa-save"></i> Simpan Keanggotaan';
            }
        }
    }

    // =====================================================
    // PERSIAPAN DATA FORM ANGGOTA
    // =====================================================

    function siapkanDataAnggota(form) {
        if (!form) return;

        // Hapus input lama agar tidak terkirim ganda.
        form.querySelectorAll(
            'input[name="anggota_id[]"]'
        ).forEach(input => input.remove());

        const tbodySudah = getElement(SELECTORS.daftarSudah);

        if (!tbodySudah) return;

        tbodySudah.querySelectorAll("tr").forEach(row => {
            const id = row.dataset.id;

            if (!id) return;

            const input = document.createElement("input");

            input.type = "hidden";
            input.name = "anggota_id[]";
            input.value = id;

            form.appendChild(input);
        });
    }

    // =====================================================
    // EVENT DELEGATION — KLIK
    // Tetap berfungsi meskipun konten diganti oleh SPA.
    // =====================================================

    document.addEventListener("click", event => {
        const target = event.target instanceof Element
            ? event.target
            : event.target?.parentElement;

        if (!target) return;

        // Pilih siswa.
        const studentRow = target.closest(".pilih-siswa");

        if (studentRow) {
            toggleStudentSelection(studentRow);
            return;
        }

        // Edit.
        const editButton = target.closest(".btn-edit");

        if (editButton) {
            bukaModalEdit(editButton);
            return;
        }

        // Hapus.
        const deleteButton = target.closest(".btn-hapus");

        if (deleteButton) {
            bukaModalHapus(deleteButton);
            return;
        }

        // Kelola anggota.
        const memberButton = target.closest(".btn-anggota");

        if (memberButton) {
            bukaModalAnggota(memberButton);
            return;
        }

        // Jurnal kegiatan.
        const journalButton = target.closest(".btn-jurnal");

        if (journalButton) {
            const id = journalButton.dataset.id;

            if (id) {
                window.location.href =
                    `/data-ekskul/${encodeURIComponent(id)}/jurnal`;
            }

            return;
        }

        // Pindahkan ke kanan.
        if (target.closest("#btnTambahSiswa")) {
            pindahkanSiswa(
                "#daftarBelum",
                "#daftarSudah"
            );

            return;
        }

        // Pindahkan ke kiri.
        if (target.closest("#btnKeluarkanSiswa")) {
            pindahkanSiswa(
                "#daftarSudah",
                "#daftarBelum"
            );
        }
    });

    // =====================================================
    // KEYBOARD ACCESSIBILITY
    // =====================================================

    document.addEventListener("keydown", event => {
        const target = event.target;

        if (
            !(target instanceof Element) ||
            !target.matches(".pilih-siswa")
        ) {
            return;
        }

        if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            toggleStudentSelection(target);
        }
    });

    // =====================================================
    // EVENT SUBMIT
    // =====================================================

    document.addEventListener("submit", event => {
        const form = event.target;

        if (!(form instanceof HTMLFormElement)) return;

        if (form.id === "formAnggota") {
            siapkanDataAnggota(form);
        }
    });

    // =====================================================
    // SHORTCUT PENCARIAN
    // Tekan "/" saat tidak sedang mengetik.
    // =====================================================

    document.addEventListener("keydown", event => {
        if (
            event.key !== "/" ||
            event.ctrlKey ||
            event.altKey ||
            event.metaKey
        ) {
            return;
        }

        const target = event.target;

        if (
            target instanceof HTMLInputElement ||
            target instanceof HTMLTextAreaElement ||
            target?.isContentEditable
        ) {
            return;
        }

        const search = getElement("#ekskulSearch");

        if (search) {
            event.preventDefault();
            search.focus();
        }
    });

    // =====================================================
    // RESET PILIHAN SAAT MODAL DITUTUP
    // =====================================================

    document.addEventListener("hidden.bs.modal", event => {
        if (event.target?.id !== "modalAnggota") return;

        const rows = document.querySelectorAll(
            "#daftarBelum tr.table-active, #daftarSudah tr.table-active"
        );

        rows.forEach(row => {
            row.classList.remove("table-active");
        });

        hitungJumlahAnggota();
    });

    // =====================================================
    // SPA LIFECYCLE
    // =====================================================

    document.addEventListener(
        "spa:page-loaded",
        initEkstrakurikulerPage
    );

    document.addEventListener(
        "DOMContentLoaded",
        initEkstrakurikulerPage,
        { once: true }
    );

    // Jika script dijalankan setelah DOMContentLoaded,
    // inisialisasi langsung.
    if (document.readyState !== "loading") {
        initEkstrakurikulerPage();
    }

    console.log("[EKSKUL] Controller siap.");

})();
