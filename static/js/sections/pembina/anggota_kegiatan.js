
(function () {
    'use strict';

    const root = document.querySelector('.pka-page');
    if (!root || root.dataset.initialized === 'true') return;

    root.dataset.initialized = 'true';

    const search = document.getElementById('pkaSearch');
    const rows = [...document.querySelectorAll('.pka-student-row')];
    const visibleCount = document.getElementById('pkaVisibleCount');
    const noResult = document.getElementById('pkaNoResult');

    if (!search) return;

    function filterRows() {
        const keyword = search.value.trim().toLowerCase();
        let visible = 0;

        rows.forEach(row => {
            const cocok = row.dataset.search.includes(keyword);

            row.hidden = !cocok;

            if (cocok) visible++;
        });

        visibleCount.textContent = visible;
        noResult.hidden = visible > 0;
    }

    search.addEventListener('input', filterRows);

    console.info('Pembina Ekskul — Daftar anggota berhasil dimuat.');
})();
