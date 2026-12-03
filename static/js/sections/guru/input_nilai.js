(function () {
    "use strict";

    function filterPenugasan(input) {
        const container = document.getElementById("daftarPenugasan");
        const hasilKosong = document.getElementById("hasilKosong");

        if (!container || !input) return;

        const keyword = (input.value || "")
            .trim()
            .toLocaleLowerCase("id");

        const cards = container.querySelectorAll(".nilai-assignment-card");
        let jumlahTampil = 0;

        cards.forEach(function (card) {
            const teks = (
                card.dataset.search || card.textContent || ""
            ).toLocaleLowerCase("id");

            const cocok = teks.includes(keyword);

            card.hidden = !cocok;

            if (cocok) {
                jumlahTampil++;
            }
        });

        if (hasilKosong) {
            hasilKosong.hidden = jumlahTampil > 0;
        }
    }

    // Event delegation: cukup dipasang sekali.
    document.addEventListener("input", function (event) {
        if (event.target && event.target.id === "cariPenugasan") {
            filterPenugasan(event.target);
        }
    });

    // Inisialisasi halaman pertama.
    function initPenugasan() {
        const input = document.getElementById("cariPenugasan");

        if (input) {
            filterPenugasan(input);
        }
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initPenugasan);
    } else {
        initPenugasan();
    }

    // Inisialisasi ulang setiap halaman diganti oleh SPA.
    document.addEventListener("spa:page-loaded", initPenugasan);

})();