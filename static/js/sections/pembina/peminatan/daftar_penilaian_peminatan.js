
(function () {
    'use strict';

    const CONTROLLER_KEY = '__ppdDaftarPenilaianController';
    const PAGE_ID = 'ppdPage';

    function initDaftarPenilaianPeminatan() {
        const root = document.getElementById(PAGE_ID);

        if (!root) return;

        // Hindari listener ganda saat halaman SPA dimuat ulang.
        if (root[CONTROLLER_KEY]) {
            root[CONTROLLER_KEY].destroy();
        }

        const searchInput = root.querySelector('#ppdSearch');
        const filterSelect = root.querySelector('#ppdFilter');
        const clearButton = root.querySelector('#ppdClearSearch');
        const resetButton = root.querySelector('#ppdResetFilter');
        const noResult = root.querySelector('#ppdNoResult');
        const programList = root.querySelector('#ppdProgramList');

        if (!searchInput || !filterSelect || !programList) return;

        const rows = Array.from(
            programList.querySelectorAll('.ppd-program-row')
        );

        let destroyed = false;

        // Normalisasi teks agar pencarian lebih fleksibel.
        function normalizeText(value) {
            return String(value || '')
                .toLowerCase()
                .normalize('NFD')
                .replace(/[\u0300-\u036f]/g, '')
                .replace(/\s+/g, ' ')
                .trim();
        }

        function applyFilter() {
            if (destroyed) return;

            const keyword = normalizeText(searchInput.value);
            const selectedStatus = filterSelect.value;

            let visibleCount = 0;

            rows.forEach(function (row) {
                const searchableText = normalizeText(
                    row.dataset.search || row.textContent
                );

                const rowStatus = row.dataset.status || 'belum_dinilai';

                const matchesKeyword =
                    !keyword || searchableText.includes(keyword);

                const matchesStatus =
                    selectedStatus === 'semua' ||
                    rowStatus === selectedStatus;

                const visible = matchesKeyword && matchesStatus;

                row.hidden = !visible;

                if (visible) {
                    visibleCount++;
                }
            });

            // Tombol hapus pencarian.
            if (clearButton) {
                clearButton.hidden = searchInput.value.length === 0;
            }

            // Pesan hanya muncul jika memang ada data,
            // tetapi tidak ada yang cocok dengan pencarian/filter.
            const hasNoMatch =
                rows.length > 0 && visibleCount === 0;

            if (noResult) {
                noResult.hidden = !hasNoMatch;
            }

            // Sembunyikan panel daftar saat hasil pencarian kosong.
            programList.hidden = hasNoMatch;
        }

        function resetFilter(focusSearch) {
            searchInput.value = '';
            filterSelect.value = 'semua';

            applyFilter();

            if (focusSearch) {
                searchInput.focus();
            }
        }

        function handleSearch() {
            applyFilter();
        }

        function handleFilter() {
            applyFilter();
        }

        function handleClear() {
            resetFilter(true);
        }

        function handleReset() {
            resetFilter(true);
        }

        function handleKeydown(event) {
            if (event.key !== 'Escape') return;

            if (searchInput.value || filterSelect.value !== 'semua') {
                resetFilter(false);
            }
        }

        // Event listeners.
        searchInput.addEventListener('input', handleSearch);
        searchInput.addEventListener('keydown', handleKeydown);
        filterSelect.addEventListener('change', handleFilter);

        if (clearButton) {
            clearButton.addEventListener('click', handleClear);
        }

        if (resetButton) {
            resetButton.addEventListener('click', handleReset);
        }

        // Controller untuk lifecycle SPA.
        const controller = {
            destroy: function () {
                if (destroyed) return;

                destroyed = true;

                searchInput.removeEventListener('input', handleSearch);
                searchInput.removeEventListener('keydown', handleKeydown);
                filterSelect.removeEventListener('change', handleFilter);

                if (clearButton) {
                    clearButton.removeEventListener('click', handleClear);
                }

                if (resetButton) {
                    resetButton.removeEventListener('click', handleReset);
                }

                delete root[CONTROLLER_KEY];
            }
        };

        root[CONTROLLER_KEY] = controller;

        // Kondisi awal halaman.
        applyFilter();
    }

    function cleanupDaftarPenilaianPeminatan() {
        const root = document.getElementById(PAGE_ID);

        if (root && root[CONTROLLER_KEY]) {
            root[CONTROLLER_KEY].destroy();
        }
    }

    // Initial page load.
    document.addEventListener(
        'DOMContentLoaded',
        initDaftarPenilaianPeminatan
    );

    // SPA navigation.
    document.addEventListener(
        'spa:page-loaded',
        initDaftarPenilaianPeminatan
    );

    document.addEventListener(
        'spa:before-page-unload',
        cleanupDaftarPenilaianPeminatan
    );

})();
