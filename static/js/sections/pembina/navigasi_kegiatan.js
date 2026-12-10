
(function () {
    'use strict';

    const root = document.querySelector('.pk-detail-page');

    if (!root || root.dataset.navigationReady === 'true') {
        return;
    }

    root.dataset.navigationReady = 'true';

    const nav = root.querySelector('#pkLocalNav');
    const content = root.querySelector('#pkDetailContent');

    if (!nav || !content) return;

    const summaryHTML = content.innerHTML;

    let controller = null;

    function setActive(page) {
        nav.querySelectorAll('[data-page]').forEach(link => {
            const active = link.dataset.page === page;

            link.classList.toggle('active', active);

            if (active) {
                link.setAttribute('aria-current', 'page');
            } else {
                link.removeAttribute('aria-current');
            }
        });
    }

    function initAnggotaSearch() {
        const search = content.querySelector('#pkaSearch');
        const rows = [...content.querySelectorAll('.pka-student-row')];
        const visibleCount = content.querySelector('#pkaVisibleCount');
        const noResult = content.querySelector('#pkaNoResult');

        if (!search || search.dataset.ready === 'true') return;

        search.dataset.ready = 'true';

        function filterRows() {
            const keyword = search.value.trim().toLowerCase();
            let visible = 0;

            rows.forEach(row => {
                const cocok = (row.dataset.search || '').includes(keyword);

                row.hidden = !cocok;

                if (cocok) visible++;
            });

            if (visibleCount) {
                visibleCount.textContent = visible;
            }

            if (noResult) {
                noResult.hidden = visible > 0;
            }
        }

        search.addEventListener('input', filterRows);
    }

    function showLoading() {
        content.classList.add('pk-content-loading');

        content.innerHTML = `
            <div class="pk-content-loader">
                <span class="pk-loader-spinner"></span>
                <strong>Memuat halaman</strong>
                <small>Mohon tunggu sebentar...</small>
            </div>
        `;
    }

    function showError(url, page) {
        content.classList.remove('pk-content-loading');

        content.innerHTML = `
            <div class="pk-content-error">
                <i class="fas fa-circle-exclamation"></i>
                <strong>Halaman gagal dimuat</strong>
                <span>Periksa koneksi atau coba kembali.</span>
                <button type="button" id="pkRetryLoad">
                    <i class="fas fa-rotate-right"></i>
                    Coba Lagi
                </button>
            </div>
        `;

        content.querySelector('#pkRetryLoad')
            ?.addEventListener('click', () => {
                loadPage(url, page, false);
            });
    }

    
        function initPenilaianEditor() {
        const form = content.querySelector('#pkeAssessmentForm');

        if (!form || form.dataset.ready === 'true') return;

        form.dataset.ready = 'true';

        const rows = [
            ...form.querySelectorAll('[data-student-row]')
        ];

        const pendingRows = rows.filter(row => {
            return row.dataset.locked !== 'true';
        });

        const submitButton = form.querySelector(
            '.pke-submit-button'
        );

        const validPredicates = [
            'Berkembang Sangat Baik',
            'Berkembang Sesuai Harapan',
            'Mulai Berkembang',
            'Perlu Bimbingan'
        ];

        // =========================================
        // VALIDASI PILIHAN PREDIKAT
        // =========================================

        function validateRow(row) {
            const indicatorSelects = [
                ...row.querySelectorAll('.pke-predicate-select')
            ];

            const finalSelect = row.querySelector(
                '.pke-final-predicate-select'
            );

            if (!finalSelect || indicatorSelects.length === 0) {
                return false;
            }

            const indicatorsComplete = indicatorSelects.every(select => {
                return validPredicates.includes(select.value);
            });

            const finalComplete = validPredicates.includes(
                finalSelect.value
            );

            return indicatorsComplete && finalComplete;
        }

        // =========================================
        // STATUS KELENGKAPAN PER SISWA
        // =========================================

        pendingRows.forEach(row => {
            const selects = row.querySelectorAll(
                '.pke-predicate-select, .pke-final-predicate-select'
            );

            selects.forEach(select => {
                if (select.dataset.ready === 'true') return;

                select.dataset.ready = 'true';

                select.addEventListener('change', () => {
                    const complete = validateRow(row);

                    row.classList.toggle(
                        'pke-row-complete',
                        complete
                    );

                    row.classList.toggle(
                        'pke-row-incomplete',
                        !complete
                    );
                });
            });
        });

        // =========================================
        // VALIDASI SEBELUM PENETAPAN
        // =========================================

        if (form.dataset.submitReady === 'true') return;

        form.dataset.submitReady = 'true';

        form.addEventListener('submit', event => {
            if (form.dataset.submitting === 'true') {
                event.preventDefault();
                return;
            }

            if (pendingRows.length === 0) {
                event.preventDefault();

                alert(
                    'Seluruh anggota sudah memiliki penilaian yang ditetapkan.'
                );

                return;
            }

            const incompleteRows = pendingRows.filter(row => {
                return !validateRow(row);
            });

            if (incompleteRows.length > 0) {
                event.preventDefault();

                incompleteRows.forEach(row => {
                    row.classList.add('pke-row-incomplete');
                    row.classList.remove('pke-row-complete');
                });

                incompleteRows[0].scrollIntoView({
                    behavior: 'smooth',
                    block: 'center'
                });

                alert(
                    `Masih ada ${incompleteRows.length} peserta didik ` +
                    'yang penilaiannya belum lengkap. ' +
                    'Lengkapi seluruh indikator dan predikat akhir sebelum menetapkan penilaian.'
                );

                return;
            }

            const confirmed = window.confirm(
                'Apakah Anda yakin ingin menetapkan penilaian seluruh anggota yang belum ditetapkan?\n\n' +
                'Pastikan seluruh predikat sudah benar. ' +
                'Penilaian yang telah ditetapkan akan terkunci dan tidak dapat diubah melalui halaman ini.'
            );

            if (!confirmed) {
                event.preventDefault();
                return;
            }

            // Cegah pengiriman form berulang kali.
            form.dataset.submitting = 'true';

            if (submitButton) {
                submitButton.disabled = true;

                const label = submitButton.querySelector(
                    'strong'
                );

                const sublabel = submitButton.querySelector(
                    'small'
                );

                if (label) {
                    label.textContent = 'Memproses Penetapan...';
                }

                if (sublabel) {
                    sublabel.textContent = 'Mohon tunggu';
                }
            }
        });
    }

    function pkeEditIndicator(button) {
        const form = button.closest('form');

        if (!form) return;

        const id = form.querySelector('[name="indikator_id"]').value;
        const nama = form.querySelector('[name="nama_indikator"]').value;
        const bobot = form.querySelector('[name="bobot"]').value;

        const idInput = content.querySelector('#pkeIndicatorId');
        const nameInput = content.querySelector('#pkeIndicatorName');
        const weightInput = content.querySelector('#pkeIndicatorWeight');
        const title = content.querySelector('#pkeEditorTitle');

        if (!idInput || !nameInput || !weightInput) return;

        idInput.value = id;
        nameInput.value = nama;
        weightInput.value = bobot;

        if (title) title.textContent = 'Ubah Indikator';

        content.querySelector('#pkeIndicatorEditor')
            ?.scrollIntoView({ behavior: 'smooth', block: 'center' });

        nameInput.focus();
    }


    async function loadPage(url, page, updateHistory = true) {
        if (!url) return;

        if (controller) {
            controller.abort();
        }

        controller = new AbortController();

        setActive(page);
        showLoading();

        try {

            // =====================================
            // RINGKASAN
            // =====================================

            if (page === 'ringkasan') {

                // Kembalikan HTML ringkasan yang disimpan
                content.innerHTML = summaryHTML;

                content.classList.remove('pk-content-loading');

                // =================================
                // UPDATE URL
                // =================================

                if (updateHistory) {
                    const target = new URL(url, window.location.origin);
                    target.searchParams.delete('tab');

                    history.pushState(
                        {
                            page: 'ringkasan',
                            url: url
                        },
                        '',
                        target.pathname + target.search
                    );
                }

                document.dispatchEvent(
                    new CustomEvent('pk:content-loaded', {
                        detail: {
                            page: 'ringkasan',
                            content: content
                        }
                    })
                );

                return;
            }

            // =====================================
            // ANGGOTA
            // =====================================

            if (page === 'anggota_kegiatan') {

                const response = await fetch(url, {
                    method: 'GET',
                    credentials: 'same-origin',
                    headers: {
                        'X-Requested-With': 'XMLHttpRequest',
                        'Accept': 'text/html'
                    },
                    signal: controller.signal
                });

                if (!response.ok) {
                    throw new Error(`HTTP ${response.status}`);
                }

                const html = await response.text();

                const parser = new DOMParser();

                const documentHTML = parser.parseFromString(
                    html,
                    'text/html'
                );

                const partial = documentHTML.querySelector(
                    '.pk-anggota-content'
                );

                if (!partial) {
                    throw new Error(
                        'Partial .pk-anggota-content tidak ditemukan.'
                    );
                }

                content.innerHTML = partial.outerHTML;

                initAnggotaSearch();
            }

            if (page === 'penilaian_ekskul' || page === 'rekap_penilaian_ekskul') {
                const response = await fetch(url, {
                    method: 'GET',
                    credentials: 'same-origin',
                    headers: {
                        'X-Requested-With': 'XMLHttpRequest',
                        'Accept': 'text/html'
                    },
                    signal: controller.signal
                });

                if (!response.ok) {
                    throw new Error(`HTTP ${response.status}`);
                }

                const html = await response.text();
                const parser = new DOMParser();
                const documentHTML = parser.parseFromString(html, 'text/html');

                const selector = page === 'penilaian_ekskul'
                    ? '.pk-penilaian-content'
                    : '.pk-rekap-content';

                const partial = documentHTML.querySelector(selector);

                if (!partial) {
                    throw new Error(`Partial ${selector} tidak ditemukan.`);
                }

                content.innerHTML = partial.outerHTML;

                if (page === 'penilaian_ekskul') {
                    initPenilaianEditor();
                }
            }

            
            content.classList.remove('pk-content-loading');

            // =====================================
            // UPDATE URL
            // =====================================

            if (updateHistory) {

                const target = new URL(url, window.location.origin);

                target.searchParams.set('tab', page);

                history.pushState(
                    {
                        page: page,
                        url: url
                    },
                    '',
                    target.pathname + target.search
                );
            }

            // =====================================
            // EVENT CONTENT LOADED
            // =====================================

            document.dispatchEvent(
                new CustomEvent('pk:content-loaded', {
                    detail: {
                        page: page,
                        content: content
                    }
                })
            );

        } catch (error) {

            if (error.name === 'AbortError') return;

            console.error(
                'Navigasi kegiatan gagal:',
                error
            );

            showError(url, page);
        }
    }

    nav.addEventListener('click', function (event) {
        const link = event.target.closest('a[data-page]');

        if (!link) return;

        event.preventDefault();

        if (link.classList.contains('active')) return;

        loadPage(
            link.dataset.url,
            link.dataset.page,
            true
        );
    });

    window.addEventListener('popstate', function (event) {
        const page = event.state?.page ||
            new URLSearchParams(window.location.search).get('tab') ||
            'ringkasan';

        const link = nav.querySelector(`[data-page="${page}"]`);

        if (!link) {
            content.innerHTML = summaryHTML;
            setActive('ringkasan');
            return;
        }

        if (page === 'ringkasan') {
            content.innerHTML = summaryHTML;
            content.classList.remove('pk-content-loading');
            setActive('ringkasan');
            return;
        }

        loadPage(link.dataset.url, page, false);
    });

    // Mendukung URL yang dibuka langsung dengan ?tab=anggota_kegiatan.
    const initialTab = new URLSearchParams(window.location.search).get('tab');

    if (initialTab && nav.querySelector(`[data-page="${initialTab}"]`)) {
        const link = nav.querySelector(`[data-page="${initialTab}"]`);
        loadPage(link.dataset.url, initialTab, false);
    } else {
        history.replaceState(
            {
                page: 'ringkasan',
                url: content.dataset.defaultUrl
            },
            '',
            window.location.href
        );
    }

    console.info('Pembina Ekskul — Navigasi konten aktif.');
})();
