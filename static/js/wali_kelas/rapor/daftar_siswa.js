
/* =========================================================
   RAPOR WALI KELAS — DAFTAR PESERTA DIDIK
   PREMIUM DOCUMENT WORKSPACE
   SPA SAFE VERSION
========================================================= */

(function () {
    "use strict";

    // Hindari pemasangan event global berulang.
    if (window.__rpsStudentScriptReady) return;
    window.__rpsStudentScriptReady = true;

    let pageController = null;

    // =====================================================
    // HTML ESCAPE
    // =====================================================

    function escapeHTML(value) {
        return String(value ?? "").replace(/[&<>"']/g, function (char) {
            return {
                "&": "&amp;",
                "<": "&lt;",
                ">": "&gt;",
                '"': "&quot;",
                "'": "&#39;"
            }[char];
        });
    }

    // =====================================================
    // INITIALIZATION
    // =====================================================

    function initRpsPrintModal() {

        const page = document.querySelector(".rps-page");
        const modalElement = document.getElementById("rpsPrintModal");

        // Halaman ini bukan halaman aktif.
        if (!page || !modalElement) return;

        // Hentikan listener halaman sebelumnya.
        if (pageController) {
            pageController.abort();
        }

        pageController = new AbortController();

        const signal = pageController.signal;

        // =================================================
        // DATA DARI HTML
        // =================================================

        const tableBody = document.getElementById("rpsTableBody");
        const searchInput = document.getElementById("rpsSearch");
        const noResult = document.getElementById("rpsNoResult");

        const kelasNama = modalElement.dataset.kelasNama || "—";
        const tahunPelajaran = modalElement.dataset.tahunPelajaran || "—";
        const semester = modalElement.dataset.semester || "—";

        const allStudents = [];

        if (tableBody) {
            tableBody.querySelectorAll(".rps-student-row").forEach(function (row) {

                const checkbox = row.querySelector(".rps-select-student");

                allStudents.push({
                    id: checkbox ? checkbox.value : "",
                    nomor: row.dataset.nomor || "",
                    nama: row.dataset.nama || "",
                    nisn: row.dataset.nisn || "",
                    row: row
                });

            });
        }

        // =================================================
        // BOOTSTRAP MODAL
        // =================================================

        if (!window.bootstrap || !bootstrap.Modal) {
            console.error("Bootstrap Modal belum tersedia.");
            return;
        }

        const printModal = bootstrap.Modal.getOrCreateInstance(modalElement);

        // =================================================
        // ELEMENT MODAL
        // =================================================

        const modalName = document.getElementById("rpsModalStudentName");
        const modalMeta = document.getElementById("rpsModalStudentMeta");
        const modalAvatar = document.getElementById("rpsModalAvatar");
        const modalCounter = document.getElementById("rpsModalCounter");
        const modalScope = document.getElementById("rpsModalScope");

        const previewTitle = document.getElementById("rpsPreviewTitle");
        const previewDescription = document.getElementById("rpsPreviewDescription");
        const previewInfo = document.getElementById("rpsPreviewInfo");
        const previewIcon = document.getElementById("rpsPreviewIcon");

        const modalSearch = document.getElementById("rpsModalSearch");
        const searchResults = document.getElementById("rpsModalSearchResults");

        const prevButton = document.getElementById("rpsPrevStudent");
        const nextButton = document.getElementById("rpsNextStudent");
        const navigationElement = document.querySelector(
            ".rps-modal-navigation"
        );
        const modalPrintButton = document.getElementById("rpsModalPrintButton");

        const previewFrameWrap = document.getElementById("rpsPreviewFrameWrap");
        const previewFrame = document.getElementById("rpsPreviewFrame");
        const previewPlaceholder = document.getElementById("rpsPreviewPlaceholder");

        const paperSizeSelect = document.getElementById("rpsPaperSize");

        // =================================================
        // ZOOM CONTROL
        // =================================================

        const zoomInButton = document.getElementById("rpsZoomIn");
        const zoomOutButton = document.getElementById("rpsZoomOut");
        const zoomFitButton = document.getElementById("rpsZoomFit");
        const zoomValueLabel = document.getElementById("rpsZoomValue");

        const zoomStage = document.getElementById("rpsPreviewZoomStage");

        let previewZoom = 100;
        let originalFrameWidth = 0;
        let originalFrameHeight = 0;

        const MIN_ZOOM = 40;
        const MAX_ZOOM = 200;
        const ZOOM_STEP = 10;

        function updatePreviewZoom() {

            if (!previewFrame || !zoomStage || !previewFrameWrap) {
                return;
            }

            const zoomRatio = previewZoom / 100;

            if (zoomValueLabel) {
                zoomValueLabel.textContent = previewZoom + "%";
            }

            if (!originalFrameWidth || !originalFrameHeight) {
                return;
            }

            const scaledWidth = originalFrameWidth * zoomRatio;
            const scaledHeight = originalFrameHeight * zoomRatio;

            zoomStage.style.width = scaledWidth + "px";
            zoomStage.style.height = scaledHeight + "px";

            const availableWidth = Math.max(
                100,
                previewFrameWrap.clientWidth - 34
            );

            zoomStage.style.marginLeft =
                scaledWidth <= availableWidth ? "auto" : "0";

            zoomStage.style.marginRight =
                scaledWidth <= availableWidth ? "auto" : "0";

            previewFrame.style.width = originalFrameWidth + "px";
            previewFrame.style.height = originalFrameHeight + "px";

            previewFrame.style.transform = `scale(${zoomRatio})`;
            previewFrame.style.transformOrigin = "top left";
        }

        function setPreviewZoom(value) {

            previewZoom = Math.max(
                MIN_ZOOM,
                Math.min(
                    MAX_ZOOM,
                    Math.round(value / 10) * 10
                )
            );

            updatePreviewZoom();
        }

        if (zoomInButton) {
            zoomInButton.addEventListener("click", function () {
                setPreviewZoom(previewZoom + ZOOM_STEP);
            }, { signal });
        }

        if (zoomOutButton) {
            zoomOutButton.addEventListener("click", function () {
                setPreviewZoom(previewZoom - ZOOM_STEP);
            }, { signal });
        }

        if (zoomFitButton) {
            zoomFitButton.addEventListener("click", function () {

                if (!originalFrameWidth || !previewFrameWrap) return;

                const availableWidth = Math.max(
                    100,
                    previewFrameWrap.clientWidth - 34
                );

                const fitZoom = Math.floor(
                    (availableWidth / originalFrameWidth) * 100
                );

                setPreviewZoom(Math.min(100, fitZoom));

                previewFrameWrap.scrollLeft = 0;
                previewFrameWrap.scrollTop = 0;

            }, { signal });
        }

        // =================================================
        // PREVIEW STATE
        // =================================================

        const previewBaseUrl = modalElement.dataset.previewUrl || "";

        let previewFrameLoaded = false;
        let currentPreviewUrl = "";

        let currentDocument = "cover";
        let currentScope = "single";
        let currentStudents = [];
        let currentIndex = 0;

        // =================================================
        // DOCUMENT CONFIGURATION
        // =================================================

        const documentTypes = {

            cover: {
                title: "Cover Rapor",
                description: "Sampul rapor untuk peserta didik yang sedang dipilih.",
                icon: "fa-book-open"
            },

            identitas_siswa: {
                title: "Identitas Siswa",
                description: "Halaman identitas pribadi peserta didik.",
                icon: "fa-user-graduate"
            },

            identitas_sekolah: {
                title: "Identitas Sekolah",
                description: "Halaman identitas satuan pendidikan.",
                icon: "fa-school"
            },

            isi_rapor: {
                title: "Isi Rapor",
                description: "Nilai, predikat, dan deskripsi capaian pembelajaran.",
                icon: "fa-file-alt"
            },

            karakter: {
                title: "Rapor Karakter",
                description: "Laporan perkembangan karakter peserta didik selama satu tahun pelajaran, mencakup penilaian semester 1 dan semester 2.",
                icon: "fa-award"
            },

            paket_lengkap: {
                title: "Paket Lengkap",
                description: "Cover, identitas siswa, identitas sekolah, dan seluruh isi rapor.",
                icon: "fa-layer-group"
            }

        };

        // =================================================
        // PREVIEW DOCUMENT
        // =================================================
        function updateDocumentPreview(student) {

            if (
                !previewFrame ||
                !previewFrameWrap ||
                !previewPlaceholder
            ) {
                return;
            }

            const ukuran = paperSizeSelect
                ? paperSizeSelect.value
                : "a4";

            let params;

            // =============================================
            // IDENTITAS SEKOLAH: DOKUMEN UMUM
            // Tidak bergantung pada siswa yang dipilih.
            // =============================================

            if (currentDocument === "identitas_sekolah") {

                params = new URLSearchParams({
                    mode: "single",
                    jenis: "identitas_sekolah",
                    ukuran: ukuran
                });

            } else {

                // =============================================
                // MODE MASSAL DOKUMEN PER SISWA
                // =============================================

                const isMassal =
                    currentScope !== "single" &&
                    [
                        "cover",
                        "identitas_siswa",
                        "isi_rapor",
                        "karakter",
                        "paket_lengkap"
                    ].includes(currentDocument);

                if (isMassal) {

                    const siswaIds = currentStudents
                        .map(item => item.id)
                        .filter(Boolean);

                    if (!siswaIds.length) {

                        previewFrameWrap.hidden = true;
                        previewPlaceholder.hidden = false;

                        previewFrame.removeAttribute("src");

                        previewFrameLoaded = false;
                        currentPreviewUrl = "";

                        return;
                    }

                    params = new URLSearchParams({
                        mode: "massal",
                        siswa_ids: siswaIds.join(","),
                        jenis: currentDocument,
                        ukuran: ukuran
                    });

                } else {

                    // =========================================
                    // MODE SATU SISWA
                    // =========================================

                    const supportedDocuments = [
                        "cover",
                        "identitas_siswa",
                        "isi_rapor",
                        "karakter",
                        "paket_lengkap"
                    ];

                    if (
                        !student ||
                        !supportedDocuments.includes(currentDocument) ||
                        currentScope !== "single"
                    ) {

                        previewFrameWrap.hidden = true;
                        previewPlaceholder.hidden = false;

                        previewFrameLoaded = false;
                        currentPreviewUrl = "";

                        previewFrame.removeAttribute("src");

                        originalFrameWidth = 0;
                        originalFrameHeight = 0;

                        return;
                    }

                    params = new URLSearchParams({
                        siswa_id: student.id,
                        jenis: currentDocument,
                        ukuran: ukuran
                    });
                }
            }

            // =============================================
            // MUAT PREVIEW
            // =============================================

            const previewUrl =
                previewBaseUrl + "?" + params.toString();

            previewPlaceholder.hidden = true;
            previewFrameWrap.hidden = false;

            if (currentPreviewUrl !== previewUrl) {

                currentPreviewUrl = previewUrl;
                previewFrameLoaded = false;

                originalFrameWidth = 0;
                originalFrameHeight = 0;

                previewFrame.src = previewUrl;
            }
        }

        // =================================================
        // SCOPE LABEL
        // =================================================

        function getScopeLabel() {

            if (currentDocument === "identitas_sekolah") {
                return "Cetak satu dokumen identitas sekolah";
            }

            if (currentScope === "all") {
                return "Cetak massal seluruh siswa · " +
                    currentStudents.length + " siswa";
            }

            if (currentScope === "selected") {
                return "Cetak siswa terpilih · " +
                    currentStudents.length + " siswa";
            }

            return "Mode cetak satu siswa";
        }

        // =================================================
        // RENDER MODAL
        // =================================================
        
        function renderModal() {

            const student = currentStudents[currentIndex];

            const documentConfig = documentTypes[currentDocument];

            const isMassal =
                currentScope !== "single" &&
                [
                    "cover",
                    "identitas_siswa",
                    "isi_rapor",
                    "karakter",
                    "paket_lengkap"
                ].includes(currentDocument);

            const namaDokumenMassal = {
                cover: "Cover Rapor",
                identitas_siswa: "Identitas Peserta Didik",
                isi_rapor: "Isi Rapor",
                karakter: "Rapor Karakter",
                paket_lengkap: "Paket Lengkap"
            }[currentDocument] || "Dokumen";

            const modalSearchContainer = document.querySelector(
                ".rps-modal-search"
            );

            // =============================================
            // VALIDASI SISWA / DOKUMEN UMUM
            // =============================================

            const isIdentitasSekolah =
                currentDocument === "identitas_sekolah";

            if (!student && !isIdentitasSekolah) {

                modalName.textContent = "Belum ada siswa";
                modalMeta.textContent = "Tidak ada peserta didik yang dipilih";
                modalAvatar.textContent = "?";
                modalCounter.textContent = "0 / 0";

                if (navigationElement) {
                    navigationElement.style.display = "none";
                }

                if (modalSearchContainer) {
                    modalSearchContainer.style.display = "";
                }

                prevButton.disabled = true;
                nextButton.disabled = true;

                updateDocumentPreview(null);

                modalPrintButton.disabled = true;

                modalPrintButton.innerHTML =
                    '<i class="fas fa-info-circle"></i> Siswa Belum Dipilih';

                if (modalScope) {
                    modalScope.innerHTML =
                        '<i class="fas fa-user"></i> ' +
                        escapeHTML(getScopeLabel());
                }

                return;
            }

            // =============================================
            // INFORMASI SISWA / DOKUMEN UMUM / MASSAL
            // =============================================

            if (isIdentitasSekolah) {

                modalName.textContent = "Identitas Sekolah";
                modalMeta.textContent = "Dokumen umum satuan pendidikan";
                modalAvatar.textContent = "S";
                modalCounter.textContent = "1 Dokumen";

                if (navigationElement) {
                    navigationElement.style.display = "none";
                }

                if (modalSearchContainer) {
                    modalSearchContainer.style.display = "none";
                }

            } else if (isMassal) {

                modalName.textContent =
                    currentScope === "all"
                        ? "Seluruh Peserta Didik"
                        : "Peserta Didik Terpilih";

                modalMeta.textContent =
                    "Kelas " + kelasNama +
                    " · " + currentStudents.length + " siswa";

                modalAvatar.textContent = "ALL";

                modalCounter.textContent =
                    currentStudents.length + " Siswa";

                if (navigationElement) {
                    navigationElement.style.display = "none";
                }

                if (modalSearchContainer) {
                    modalSearchContainer.style.display = "none";
                }

            } else {

                modalName.textContent =
                    student.nama || "Tanpa Nama";

                modalMeta.textContent =
                    "NISN: " + (student.nisn || "—");

                modalAvatar.textContent =
                    (student.nama || "?").charAt(0).toUpperCase();

                modalCounter.textContent =
                    (currentIndex + 1) + " / " +
                    currentStudents.length;

                if (navigationElement) {
                    navigationElement.style.display =
                        currentScope === "single" ? "" : "none";
                }

                if (modalSearchContainer) {
                    modalSearchContainer.style.display = "";
                }
            }

            // =============================================
            // INFORMASI DOKUMEN
            // =============================================

            previewTitle.textContent =
                documentConfig.title;

            previewDescription.textContent = isMassal
                ? "Pratinjau seluruh " + namaDokumenMassal.toLowerCase() +
                ". Setiap siswa dimulai pada halaman tersendiri."
                : documentConfig.description;

            previewIcon.className =
                "fas " + documentConfig.icon;

            // =============================================
            // PREVIEW DOKUMEN
            // =============================================

            updateDocumentPreview(student);

            // =============================================
            // STATUS TOMBOL CETAK
            // =============================================

            const printableDocuments = [
                "cover",
                "identitas_siswa",
                "isi_rapor",
                "karakter",
                "paket_lengkap"
            ];

            const canPrintSchoolIdentity =
                currentDocument === "identitas_sekolah";

            const canPrintSingle =
                currentScope === "single" &&
                printableDocuments.includes(currentDocument);

            const canPrintMassal = isMassal;

            const canPrint =
                canPrintSchoolIdentity ||
                canPrintSingle ||
                canPrintMassal;

            modalPrintButton.disabled = !canPrint;

            if (canPrintSchoolIdentity) {

                modalPrintButton.innerHTML =
                    '<i class="fas fa-print"></i> Cetak Identitas Sekolah';

            } else if (canPrintMassal) {

                modalPrintButton.innerHTML =
                    '<i class="fas fa-print"></i> Cetak Semua ' +
                    namaDokumenMassal + ' (' +
                    currentStudents.length + ' Siswa)';

            } else if (canPrintSingle) {

                modalPrintButton.innerHTML =
                    '<i class="fas fa-print"></i> Cetak ' +
                    documentConfig.title;

            } else {

                modalPrintButton.innerHTML =
                    '<i class="fas fa-info-circle"></i> Cetak Belum Tersedia';
            }

            // =============================================
            // INFORMASI PREVIEW
            // =============================================

            if (isIdentitasSekolah) {

                previewInfo.innerHTML = `
                    <strong>Dokumen:</strong> Identitas Sekolah
                    <br>
                    <strong>Kategori:</strong> Dokumen Umum
                    <br>
                    <strong>Kelas:</strong> ${escapeHTML(kelasNama)}
                    <br>
                    <strong>Tahun Pelajaran:</strong> ${escapeHTML(tahunPelajaran)}
                    <br>
                    <strong>Semester:</strong> ${escapeHTML(semester)}
                    <br>
                    <strong>Jumlah:</strong> 1 lembar identitas sekolah
                `;

            } else if (isMassal) {

                previewInfo.innerHTML = `
                    <strong>Dokumen:</strong> ${escapeHTML(namaDokumenMassal)} Massal
                    <br>
                    <strong>Kelas:</strong> ${escapeHTML(kelasNama)}
                    <br>
                    <strong>Jumlah Siswa:</strong> ${currentStudents.length}
                    <br>
                    <strong>Tahun Pelajaran:</strong> ${escapeHTML(tahunPelajaran)}
                    <br>
                    <strong>Semester:</strong> ${escapeHTML(semester)}
                    <br>
                    <strong>Susunan:</strong> Satu siswa dimulai pada halaman baru
                `;

            } else {

                previewInfo.innerHTML = `
                    <strong>Nama:</strong> ${escapeHTML(student.nama || "—")}
                    <br>
                    <strong>NISN:</strong> ${escapeHTML(student.nisn || "—")}
                    <br>
                    <strong>Nomor Urut:</strong> ${escapeHTML(student.nomor)}
                    <br>
                    <strong>Kelas:</strong> ${escapeHTML(kelasNama)}
                    <br>
                    <strong>Tahun Pelajaran:</strong> ${escapeHTML(tahunPelajaran)}
                    <br>
                    <strong>Semester:</strong> ${escapeHTML(semester)}
                `;
            }

            // =============================================
            // NAVIGASI
            // =============================================

            prevButton.disabled =
                currentScope !== "single" ||
                currentIndex <= 0;

            nextButton.disabled =
                currentScope !== "single" ||
                currentIndex >= currentStudents.length - 1;

            // =============================================
            // LABEL SCOPE
            // =============================================

            if (modalScope) {

                modalScope.innerHTML =
                    '<i class="fas fa-user"></i> ' +
                    escapeHTML(getScopeLabel());
            }
        }


        // =================================================
        // SELECT DOCUMENT
        // =================================================

        function selectDocument(type) {

            if (!documentTypes[type]) {
                type = "cover";
            }

            currentDocument = type;

            document.querySelectorAll(".rps-document-option").forEach(
                function (button) {

                    button.classList.toggle(
                        "active",
                        button.dataset.document === type
                    );

                }
            );
        }

        document.querySelectorAll(".rps-document-option").forEach(
            function (button) {

                button.addEventListener("click", function () {

                    selectDocument(this.dataset.document);

                    renderModal();

                }, { signal });

            }
        );

        // =================================================
        // OPEN PRINT MODAL
        // =================================================

        function openPrintModal(
            scope,
            students,
            documentType,
            initialStudentId = null
        ) {

            currentScope = scope;
            currentStudents = students.slice();
            currentIndex = 0;

            if (initialStudentId !== null) {

                const index = currentStudents.findIndex(
                    function (student) {
                        return student.id === initialStudentId;
                    }
                );

                if (index !== -1) {
                    currentIndex = index;
                }
            }

            selectDocument(documentType || "cover");

            modalSearch.value = "";

            searchResults.classList.remove("show");
            searchResults.innerHTML = "";

            renderModal();

            printModal.show();
        }

        // =================================================
        // SINGLE STUDENT PRINT
        // =================================================

        document.querySelectorAll(".rps-row-action").forEach(
            function (button) {

                button.addEventListener("click", function () {

                    const studentId = this.dataset.siswaId;

                    const student = allStudents.find(
                        function (item) {
                            return item.id === studentId;
                        }
                    );

                    if (!student) return;

                    openPrintModal(
                        "single",
                        allStudents,
                        "cover",
                        student.id
                    );

                }, { signal });

            }
        );

        // =================================================
        // BULK PRINT
        // =================================================

        document.querySelectorAll(".rps-bulk-btn").forEach(
            function (button) {

                button.addEventListener("click", function () {

                    const type = this.dataset.printType;

                    openPrintModal(
                        "all",
                        allStudents,
                        type
                    );

                }, { signal });

            }
        );

        // =================================================
        // STUDENT NAVIGATION
        // =================================================

        prevButton.addEventListener("click", function () {

            if (currentIndex > 0) {

                currentIndex--;

                renderModal();
            }

        }, { signal });

        nextButton.addEventListener("click", function () {

            if (currentIndex < currentStudents.length - 1) {

                currentIndex++;

                renderModal();
            }

        }, { signal });

        // =================================================
        // MODAL STUDENT SEARCH
        // =================================================

        modalSearch.addEventListener("input", function () {

            const keyword = this.value.trim().toLowerCase();

            searchResults.innerHTML = "";

            if (!keyword) {

                searchResults.classList.remove("show");

                return;
            }

            const results = currentScope === "single"
                ? allStudents
                : currentStudents;

            const matches = results.filter(function (student) {

                return (
                    student.nama.toLowerCase().includes(keyword) ||
                    student.nisn.toLowerCase().includes(keyword) ||
                    String(student.nomor).includes(keyword)
                );

            }).slice(0, 12);

            if (!matches.length) {

                const empty = document.createElement("div");

                empty.style.padding = "13px";
                empty.style.fontSize = "10px";
                empty.style.color = "#87958c";
                empty.textContent = "Siswa tidak ditemukan.";

                searchResults.appendChild(empty);

            } else {

                matches.forEach(function (student) {

                    const button = document.createElement("button");

                    button.type = "button";
                    button.className = "rps-modal-search-item";

                    button.innerHTML = `
                        <span>
                            <strong>${escapeHTML(student.nama)}</strong>
                            <br>
                            <small>NISN: ${escapeHTML(student.nisn || "—")}</small>
                        </span>
                        <small>No. ${escapeHTML(student.nomor)}</small>
                    `;

                    button.addEventListener("click", function () {

                        const index = currentStudents.findIndex(
                            function (item) {
                                return item.id === student.id;
                            }
                        );

                        if (index !== -1) {

                            currentIndex = index;

                            modalSearch.value = "";

                            searchResults.classList.remove("show");

                            renderModal();

                        }

                    }, { signal });

                    searchResults.appendChild(button);

                });

            }

            searchResults.classList.add("show");

        }, { signal });

        // Tutup hasil pencarian saat klik di luar area.
        document.addEventListener("click", function (event) {

            if (
                !modalSearch.contains(event.target) &&
                !searchResults.contains(event.target)
            ) {
                searchResults.classList.remove("show");
            }

        }, { signal });

        // =================================================
        // SELECT ALL STUDENTS
        // =================================================

        const selectAll = document.getElementById("rpsSelectAll");
        const selectedBar = document.getElementById("rpsSelectedBar");
        const selectedCount = document.getElementById("rpsSelectedCount");
        const printSelected = document.getElementById("rpsPrintSelected");

        function updateSelectedStudents() {

            const selected = document.querySelectorAll(
                ".rps-select-student:checked"
            );

            const count = selected.length;

            if (selectedCount) {
                selectedCount.textContent = count + " siswa dipilih";
            }

            if (selectedBar) {
                selectedBar.classList.toggle("active", count > 0);
            }

            if (selectAll) {

                selectAll.checked =
                    allStudents.length > 0 &&
                    count === allStudents.length;

                selectAll.indeterminate =
                    count > 0 &&
                    count < allStudents.length;

            }
        }

        if (selectAll) {

            selectAll.addEventListener("change", function () {

                const checked = this.checked;

                document.querySelectorAll(".rps-select-student").forEach(
                    function (checkbox) {
                        checkbox.checked = checked;
                    }
                );

                updateSelectedStudents();

            }, { signal });

        }

        document.querySelectorAll(".rps-select-student").forEach(
            function (checkbox) {

                checkbox.addEventListener(
                    "change",
                    updateSelectedStudents,
                    { signal }
                );

            }
        );

        // =================================================
        // PRINT SELECTED STUDENTS
        // =================================================

        if (printSelected) {

            printSelected.addEventListener("click", function () {

                const selectedIds = Array.from(
                    document.querySelectorAll(".rps-select-student:checked")
                ).map(function (checkbox) {
                    return checkbox.value;
                });

                const selectedStudents = allStudents.filter(
                    function (student) {
                        return selectedIds.includes(student.id);
                    }
                );

                if (!selectedStudents.length) return;

                openPrintModal(
                    "selected",
                    selectedStudents,
                    "paket_lengkap"
                );

            }, { signal });

        }

        // =================================================
        // PRINT DOCUMENT
        // =================================================

        modalPrintButton.addEventListener("click", function () {

            const isSchoolIdentity =
                currentDocument === "identitas_sekolah";

            const isMassal =
                currentScope !== "single" &&
                [
                    "cover",
                    "identitas_siswa",
                    "isi_rapor",
                    "karakter",
                    "paket_lengkap"
                ].includes(currentDocument);

            const supportedDocuments = [
                "cover",
                "identitas_siswa",
                "isi_rapor",
                "karakter",
                "paket_lengkap"
            ];

            const canPrint =
                isSchoolIdentity ||
                (
                    currentScope === "single" &&
                    supportedDocuments.includes(currentDocument)
                ) ||
                isMassal;

            if (!canPrint) {
                return;
            }

            if (
                !isMassal &&
                !isSchoolIdentity &&
                (
                    currentScope !== "single" ||
                    !supportedDocuments.includes(currentDocument)
                )
            ) {
                return;
            }

            if (!previewFrame || !previewFrameLoaded) {

                alert(
                    "Pratinjau dokumen belum selesai dimuat. Silakan tunggu sebentar."
                );

                return;
            }

            try {

                previewFrame.contentWindow.focus();

                // Mode massal akan mencetak seluruh halaman
                // dalam satu dokumen, bukan hanya siswa pertama.
                previewFrame.contentWindow.print();

            } catch (error) {

                console.error("Gagal membuka dialog cetak:", error);

                alert(
                    "Dokumen tidak dapat dicetak. Silakan muat ulang halaman."
                );

            }

        }, { signal });

        // =================================================
        // PAPER SIZE
        // =================================================

        if (paperSizeSelect) {

            paperSizeSelect.addEventListener("change", function () {

                const student = currentStudents[currentIndex];

                if (currentDocument === "identitas_sekolah") {
                    updateDocumentPreview(null);
                } else if (student) {
                    updateDocumentPreview(student);
                }
            }, { signal });

        }

        // =================================================
        // PREVIEW IFRAME LOAD
        // =================================================

        if (previewFrame) {

            previewFrame.addEventListener("load", async function () {

                const loadedUrl = currentPreviewUrl;

                previewFrameLoaded = false;

                try {

                    const frameWindow = previewFrame.contentWindow;
                    const frameDocument = previewFrame.contentDocument;

                    if (!frameWindow || !frameDocument) {
                        throw new Error(
                            "Dokumen preview tidak dapat diakses."
                        );
                    }

                    // -------------------------------------
                    // DETEKSI COVER
                    // -------------------------------------
                    const coverElements = frameDocument.querySelectorAll(".cover");

                    if (coverElements.length) {

                        if (
                            frameDocument.fonts &&
                            frameDocument.fonts.ready
                        ) {
                            await frameDocument.fonts.ready;
                        }

                        await Promise.all(
                            Array.from(frameDocument.images).map(function (img) {

                                if (img.complete) {
                                    return Promise.resolve();
                                }

                                return new Promise(function (resolve) {
                                    img.onload = resolve;
                                    img.onerror = resolve;
                                });

                            })
                        );

                        await new Promise(function (resolve) {

                            frameWindow.requestAnimationFrame(function () {
                                frameWindow.requestAnimationFrame(resolve);
                            });

                        });

                        if (loadedUrl !== currentPreviewUrl) return;

                        const firstCover = coverElements[0];
                        const coverRect = firstCover.getBoundingClientRect();

                        originalFrameWidth = Math.ceil(
                            coverRect.width + 40
                        );

                        // Massal: ukur keseluruhan dokumen, bukan cover pertama.
                        if (coverElements.length > 1) {

                            const tinggiDokumen = Math.max(
                                frameDocument.body.scrollHeight,
                                frameDocument.documentElement.scrollHeight,
                                frameDocument.body.offsetHeight
                            );

                            originalFrameHeight = Math.ceil(
                                tinggiDokumen + 40
                            );

                        } else {

                            originalFrameHeight = Math.ceil(
                                coverRect.height + 40
                            );

                        }

                        previewZoom = 100;

                        updatePreviewZoom();

                        previewFrameLoaded = true;

                        console.log(
                            "Preview Cover siap:",
                            coverElements.length,
                            "cover",
                            originalFrameWidth,
                            "x",
                            originalFrameHeight
                        );

                        return;
                    }

                    
                    // -------------------------------------
                    // PAGED.JS DOCUMENT
                    // TUNGGU SAMPAI PAGINATION BENAR-BENAR SELESAI
                    // -------------------------------------

                    const paginationTimeout = 20000;
                    const paginationStart = Date.now();

                    while (!frameWindow.__rpsPaginationReady) {

                        // Pastikan URL preview belum berubah.
                        if (loadedUrl !== currentPreviewUrl) {
                            return;
                        }

                        // Jika pagination melaporkan error, hentikan.
                        if (frameWindow.__rpsPaginationError) {

                            throw new Error(
                                "Pagination gagal: " +
                                frameWindow.__rpsPaginationError
                            );

                        }

                        // Jika proses terlalu lama, hentikan dengan pesan jelas.
                        if (Date.now() - paginationStart > paginationTimeout) {

                            throw new Error(
                                "Waktu tunggu pagination habis. " +
                                "Paged.js belum menyelesaikan dokumen dalam 20 detik."
                            );

                        }

                        // Tunggu sebentar sebelum memeriksa kembali.
                        await new Promise(function (resolve) {
                            frameWindow.setTimeout(resolve, 100);
                        });

                    }

                    // Pastikan preview masih merupakan dokumen yang diminta.
                    if (loadedUrl !== currentPreviewUrl) {
                        return;
                    }

                    console.log(
                        "Pagination berhasil diselesaikan:",
                        frameDocument.querySelectorAll(".pagedjs_page").length,
                        "halaman."
                    );


                    // -------------------------------------
                    // FORCE PAPER SPACING
                    // -------------------------------------

                    let previewStyle = frameDocument.getElementById(
                        "rps-force-paper-spacing"
                    );

                    if (!previewStyle) {

                        previewStyle = frameDocument.createElement("style");

                        previewStyle.id = "rps-force-paper-spacing";

                        frameDocument.head.appendChild(previewStyle);

                    }

                    previewStyle.textContent = `

                        html,
                        body {
                            margin: 0 !important;
                            padding: 0 !important;
                            min-height: 100% !important;
                            background: #dfe4e8 !important;
                        }

                        .pagedjs_pages {
                            display: flex !important;
                            flex-direction: column !important;
                            align-items: center !important;
                            justify-content: flex-start !important;
                            width: 100% !important;
                            height: auto !important;
                            min-height: 100% !important;
                            margin: 0 !important;
                            padding: 28px 20px 36px !important;
                            gap: 0 !important;
                            row-gap: 0 !important;
                            background: #dfe4e8 !important;
                            box-sizing: border-box !important;
                        }

                        .pagedjs_pages .pagedjs_page {
                            position: relative !important;
                            display: block !important;
                            flex: 0 0 auto !important;
                            flex-shrink: 0 !important;
                            margin: 0 auto 36px !important;
                            background-color: #ffffff !important;
                            border: 1px solid #c5cdd5 !important;
                            box-shadow:
                                0 2px 5px rgba(15, 23, 42, .08),
                                0 8px 22px rgba(15, 23, 42, .13) !important;
                        }

                        .pagedjs_pages .pagedjs_page:last-child {
                            margin-bottom: 0 !important;
                        }

                        @media print {

                            html,
                            body {
                                background: #ffffff !important;
                            }

                            .pagedjs_pages {
                                display: block !important;
                                margin: 0 !important;
                                padding: 0 !important;
                                background: #ffffff !important;
                            }

                            .pagedjs_pages .pagedjs_page {
                                margin: 0 !important;
                                border: none !important;
                                box-shadow: none !important;
                            }

                        }

                    `;

                    // -------------------------------------
                    // WAIT LAYOUT
                    // -------------------------------------

                    await new Promise(function (resolve) {

                        frameWindow.requestAnimationFrame(function () {

                            frameWindow.requestAnimationFrame(resolve);

                        });

                    });

                    if (loadedUrl !== currentPreviewUrl) return;

                    // -------------------------------------
                    // GET PAGED PAGES
                    // -------------------------------------

                    const pages = frameDocument.querySelector(
                        ".pagedjs_pages"
                    );

                    const pageElements = frameDocument.querySelectorAll(
                        ".pagedjs_pages .pagedjs_page"
                    );

                    if (!pages || !pageElements.length) {

                        throw new Error(
                            "Halaman hasil pagination tidak ditemukan."
                        );

                    }

                    const tinggiDokumen = Math.max(
                        pages.scrollHeight,
                        pages.getBoundingClientRect().height,
                        pages.offsetHeight
                    );

                    const pageWidth =
                        pageElements[0].getBoundingClientRect().width;

                    originalFrameWidth = Math.ceil(pageWidth + 40);

                    originalFrameHeight = Math.ceil(
                        tinggiDokumen + 70
                    );

                    previewZoom = 100;

                    updatePreviewZoom();

                    previewFrameLoaded = true;

                    console.log(
                        "Preview siap:",
                        pageElements.length,
                        "halaman. Tinggi:",
                        tinggiDokumen
                    );

                } catch (error) {

                    console.error(
                        "Gagal menyiapkan preview:",
                        error
                    );

                    previewFrameLoaded = false;

                }

            }, { signal });

        }

        // =================================================
        // MAIN TABLE SEARCH
        // =================================================

        if (searchInput && tableBody) {

            searchInput.addEventListener("input", function () {

                const keyword = this.value.toLowerCase().trim();

                let visibleCount = 0;

                allStudents.forEach(function (student) {

                    const text = (
                        student.nama + " " +
                        student.nisn + " " +
                        student.nomor
                    ).toLowerCase();

                    const match = text.includes(keyword);

                    student.row.style.display = match ? "" : "none";

                    if (!match) {

                        const checkbox = student.row.querySelector(
                            ".rps-select-student"
                        );

                        if (checkbox) {
                            checkbox.checked = false;
                        }

                    }

                    if (match) {
                        visibleCount++;
                    }

                });

                if (noResult) {

                    noResult.classList.toggle(
                        "visible",
                        visibleCount === 0
                    );

                }

                updateSelectedStudents();

            }, { signal });

        }

        // =================================================
        // INITIAL STATE
        // =================================================

        updateSelectedStudents();

        console.log(
            "Rapor Wali Kelas — Daftar Peserta Didik berhasil diinisialisasi.",
            allStudents.length,
            "siswa."
        );

    }

    // =====================================================
    // SPA LIFECYCLE
    // =====================================================

    function cleanupRpsPage() {

        if (pageController) {

            pageController.abort();

            pageController = null;

        }

    }

    // Halaman pertama.
    if (document.readyState === "loading") {

        document.addEventListener(
            "DOMContentLoaded",
            initRpsPrintModal,
            { once: true }
        );

    } else {

        initRpsPrintModal();

    }

    // Saat navigasi SPA selesai.
    window.addEventListener(
        "spa:page-loaded",
        initRpsPrintModal
    );

    // Saat halaman SPA akan diganti.
    window.addEventListener(
        "spa:before-page-unload",
        cleanupRpsPage
    );

})();
