
(function () {
    "use strict";

    function initImportNilaiTP() {
        const modal = document.getElementById("tpImportModal");

        if (!modal) return;

        // Hindari pemasangan event listener berulang.
        if (modal.dataset.initialized === "true") return;

        modal.dataset.initialized = "true";

        const fileInput = modal.querySelector("#tpFileExcel");
        const filename = modal.querySelector("#tpUploadFilename");
        const form = modal.querySelector("#tpImportForm");

        // Fungsi modal harus tersedia secara global
        // karena tombol HTML menggunakan onclick.
        window.tpOpenImportModal = function () {
            const currentModal = document.getElementById("tpImportModal");
            if (!currentModal) return;

            currentModal.classList.add("is-active");
            document.body.classList.add("tp-import-open");
        };

        window.tpCloseImportModal = function () {
            const currentModal = document.getElementById("tpImportModal");
            if (!currentModal) return;

            currentModal.classList.remove("is-active");
            document.body.classList.remove("tp-import-open");
        };

        // Pilihan file Excel.
        if (fileInput) {
            fileInput.addEventListener("change", function () {
                const file = this.files && this.files[0];

                if (filename) {
                    filename.textContent = file
                        ? file.name
                        : "Belum ada file dipilih";
                }
            });
        }

        // Validasi sebelum upload.
        if (form) {
            form.addEventListener("submit", function (event) {
                const file = fileInput?.files?.[0];

                if (!file) {
                    event.preventDefault();
                    alert("Silakan pilih file Excel terlebih dahulu.");
                    return;
                }

                if (!file.name.toLowerCase().endsWith(".xlsx")) {
                    event.preventDefault();
                    alert("File harus menggunakan format .xlsx.");
                    return;
                }

                if (file.size > 5 * 1024 * 1024) {
                    event.preventDefault();
                    alert("Ukuran file maksimal 5 MB.");
                    return;
                }

                const button = document.getElementById("tpPreviewButton");

                if (button) {
                    button.disabled = true;
                    button.innerHTML =
                        '<i class="fas fa-spinner fa-spin"></i> Memeriksa...';
                }
            });
        }
    }

    // Inisialisasi ketika halaman pertama kali dibuka.
    if (document.readyState === "loading") {
        document.addEventListener(
            "DOMContentLoaded",
            initImportNilaiTP,
            { once: true }
        );
    } else {
        initImportNilaiTP();
    }

    // Inisialisasi ulang setiap kali halaman diganti oleh SPA.
    document.addEventListener(
        "spa:page-loaded",
        initImportNilaiTP
    );

})();
