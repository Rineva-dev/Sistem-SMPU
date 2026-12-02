
(function () {
    "use strict";

    // Hindari inisialisasi berulang ketika navigasi SPA.
    if (window.__profilSekolahInitialized) {
        return;
    }

    window.__profilSekolahInitialized = true;

    function initProfilSekolah() {

        const page = document.querySelector(".ps-page");

        if (!page) {
            return;
        }

        // =========================================
        // NAVIGASI TAB
        // =========================================

        const navItems = page.querySelectorAll(".ps-nav-item");
        const tabPanels = page.querySelectorAll(".ps-tab-panel");

        function activateTab(tabName) {

            navItems.forEach(function (item) {
                item.classList.toggle(
                    "active",
                    item.dataset.tab === tabName
                );
            });

            tabPanels.forEach(function (panel) {
                panel.classList.toggle(
                    "active",
                    panel.id === "tab-" + tabName
                );
            });
        }

        navItems.forEach(function (item) {

            item.addEventListener("click", function () {

                const tabName = item.dataset.tab;

                if (!tabName) {
                    return;
                }

                activateTab(tabName);

                // Simpan tab aktif selama halaman masih terbuka.
                page.dataset.activeTab = tabName;
            });

        });

        // =========================================
        // TUTUP FLASH MESSAGE
        // =========================================

        page.querySelectorAll(".ps-flash-close").forEach(function (button) {

            button.addEventListener("click", function () {

                const flash = button.closest(".ps-flash");

                if (flash) {
                    flash.remove();
                }

            });

        });

        // =========================================
        // PREVIEW LOGO BERDASARKAN PATH
        // =========================================

        const logoInputs = [
            {
                name: "logo_sekolah",
                preview: page.querySelector(
                    ".ps-logo-card:nth-child(1) .ps-logo-preview"
                )
            },
            {
                name: "logo_yayasan",
                preview: page.querySelector(
                    ".ps-logo-card:nth-child(2) .ps-logo-preview"
                )
            }
        ];

        logoInputs.forEach(function (item) {

            const input = page.querySelector(
                '[name="' + item.name + '"]'
            );

            if (!input || !item.preview) {
                return;
            }

            input.addEventListener("change", function () {

                const path = input.value.trim();

                if (!path) {
                    return;
                }

                // Path yang disimpan adalah path relatif terhadap static.
                const imageUrl = "/static/" +
                    path.replace(/^\/+/, "");

                let image = item.preview.querySelector("img");

                if (!image) {

                    item.preview.innerHTML = "";

                    image = document.createElement("img");
                    image.alt = item.name;

                    item.preview.appendChild(image);
                }

                image.onerror = function () {
                    item.preview.innerHTML =
                        '<i class="fas fa-image"></i>';
                };

                image.src = imageUrl;

            });

        });

        // =========================================
        // FORM SIMPAN
        // =========================================

        const form = page.querySelector("#profilSekolahForm");
        const saveButton = page.querySelector("#psSaveButton");

        if (form && saveButton) {

            form.addEventListener("submit", function (event) {

                if (!form.checkValidity()) {
                    event.preventDefault();
                    form.reportValidity();
                    return;
                }

                saveButton.disabled = true;

                saveButton.innerHTML =
                    '<i class="fas fa-spinner fa-spin"></i> Menyimpan...';

            });

        }

    }

    // Inisialisasi saat pertama kali dimuat.
    if (document.readyState === "loading") {

        document.addEventListener(
            "DOMContentLoaded",
            initProfilSekolah,
            { once: true }
        );

    } else {

        initProfilSekolah();

    }

    // Inisialisasi kembali setelah halaman SPA dimuat.
    document.addEventListener("spa:page-loaded", function () {
        initProfilSekolah();
    });

})();
