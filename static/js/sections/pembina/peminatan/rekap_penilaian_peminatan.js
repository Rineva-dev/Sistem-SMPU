
(function () {
    'use strict';

    const CONTROLLER_KEY = '__pprRekapPenilaianController';
    const PAGE_ID = 'pprPage';

    function initRekapPenilaianPeminatan() {
        const root = document.getElementById(PAGE_ID);

        if (!root) return;

        if (root[CONTROLLER_KEY]) {
            root[CONTROLLER_KEY].destroy();
        }

        const searchInput = root.querySelector('#pprSearch');
        const filterSelect = root.querySelector('#pprFilter');
        const clearButton = root.querySelector('#pprClearSearch');
        const resetButton = root.querySelector('#pprResetFilter');
        const noResult = root.querySelector('#pprNoResult');
        const tableBody = root.querySelector('#pprTableBody');
        const printButton = root.querySelector('#pprPrint');

        let destroyed = false;

        const rows = tableBody
            ? Array.from(tableBody.querySelectorAll('.ppr-row'))
            : [];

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

            const keyword = normalizeText(
                searchInput ? searchInput.value : ''
            );

            const selectedStatus = filterSelect
                ? filterSelect.value
                : 'semua';

            let visibleCount = 0;

            rows.forEach(row => {
                const searchableText = normalizeText(
                    row.dataset.search || row.textContent
                );

                const rowStatus = row.dataset.status || '';

                const matchesKeyword =
                    !keyword || searchableText.includes(keyword);

                const matchesStatus =
                    selectedStatus === 'semua' ||
                    rowStatus === selectedStatus;

                const visible = matchesKeyword && matchesStatus;

                row.hidden = !visible;

                if (visible) visibleCount++;
            });

            if (clearButton && searchInput) {
                clearButton.hidden = searchInput.value.length === 0;
            }

            const hasNoMatch =
                rows.length > 0 && visibleCount === 0;

            if (noResult) {
                noResult.hidden = !hasNoMatch;
            }
        }

        function resetFilter(focusSearch) {
            if (searchInput) searchInput.value = '';
            if (filterSelect) filterSelect.value = 'semua';

            applyFilter();

            if (focusSearch && searchInput) {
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

        function handlePrint() {
            if (destroyed) return;
            window.print();
        }

        function handleKeydown(event) {
            if (event.key !== 'Escape') return;

            const hasSearch =
                searchInput && searchInput.value.length > 0;

            const hasFilter =
                filterSelect && filterSelect.value !== 'semua';

            if (hasSearch || hasFilter) {
                resetFilter(false);
            }
        }

        if (searchInput) {
            searchInput.addEventListener('input', handleSearch);
            searchInput.addEventListener('keydown', handleKeydown);
        }

        if (filterSelect) {
            filterSelect.addEventListener('change', handleFilter);
        }

        if (clearButton) {
            clearButton.addEventListener('click', handleClear);
        }

        if (resetButton) {
            resetButton.addEventListener('click', handleReset);
        }

        if (printButton) {
            printButton.addEventListener('click', handlePrint);
        }

        const controller = {
            destroy() {
                if (destroyed) return;

                destroyed = true;

                if (searchInput) {
                    searchInput.removeEventListener('input', handleSearch);
                    searchInput.removeEventListener('keydown', handleKeydown);
                }

                if (filterSelect) {
                    filterSelect.removeEventListener('change', handleFilter);
                }

                if (clearButton) {
                    clearButton.removeEventListener('click', handleClear);
                }

                if (resetButton) {
                    resetButton.removeEventListener('click', handleReset);
                }

                if (printButton) {
                    printButton.removeEventListener('click', handlePrint);
                }

                if (root[CONTROLLER_KEY] === controller) {
                    delete root[CONTROLLER_KEY];
                }
            }
        };

        root[CONTROLLER_KEY] = controller;

        applyFilter();
    }

    function cleanupRekapPenilaianPeminatan() {
        const root = document.getElementById(PAGE_ID);

        if (root && root[CONTROLLER_KEY]) {
            root[CONTROLLER_KEY].destroy();
        }
    }

    document.addEventListener(
        'DOMContentLoaded',
        initRekapPenilaianPeminatan
    );

    document.addEventListener(
        'spa:page-loaded',
        initRekapPenilaianPeminatan
    );

    document.addEventListener(
        'spa:before-page-unload',
        cleanupRekapPenilaianPeminatan
    );

})();
