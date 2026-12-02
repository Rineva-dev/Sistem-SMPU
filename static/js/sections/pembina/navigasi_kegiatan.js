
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
        // =========================================
        // EDITOR NILAI PER SISWA
        // =========================================

        content.querySelectorAll('.pke-score-input').forEach(input => {
            if (input.dataset.ready === 'true') return;

            input.dataset.ready = 'true';

            input.addEventListener('input', () => {
                const row = input.closest('tr');

                if (!row) return;

                let total = 0;
                let lengkap = true;
                let adaNilai = false;

                row.querySelectorAll('.pke-score-input').forEach(field => {
                    const value = field.value.trim();
                    const weight = parseFloat(field.dataset.weight || 0);

                    // Kolom kosong diperbolehkan.
                    // Tidak dianggap sebagai nilai 0.
                    if (value === '') {
                        lengkap = false;
                        return;
                    }

                    const score = Number(value);

                    // Nilai harus angka antara 0 sampai 100.
                    if (
                        !Number.isFinite(score) ||
                        score < 0 ||
                        score > 100
                    ) {
                        lengkap = false;
                        return;
                    }

                    adaNilai = true;
                    total += score * weight / 100;
                });

                const output = row.querySelector('.pke-final-score');

                if (output) {
                    if (lengkap && adaNilai) {
                        output.textContent = total.toFixed(2);
                    } else {
                        output.textContent = '—';
                    }
                }
            });
        });

        // =========================================
        // VALIDASI FORM PENILAIAN
        // =========================================

        const form = content.querySelector('#pkeAssessmentForm');

        if (form && form.dataset.ready !== 'true') {
            form.dataset.ready = 'true';

            form.addEventListener('submit', event => {
                const inputs = [
                    ...form.querySelectorAll('.pke-score-input')
                ];

                const nilaiTidakValid = inputs.some(input => {
                    const value = input.value.trim();

                    // Nilai kosong diperbolehkan.
                    if (value === '') {
                        return false;
                    }

                    const number = Number(value);

                    // Jika diisi, harus berupa angka 0–100.
                    return (
                        !Number.isFinite(number) ||
                        number < 0 ||
                        number > 100
                    );
                });

                if (nilaiTidakValid) {
                    event.preventDefault();

                    alert(
                        'Ada nilai yang tidak valid. ' +
                        'Pastikan setiap nilai yang diisi berada pada rentang 0 sampai 100.'
                    );

                    return;
                }

                // Semua nilai kosong juga tidak menghalangi
                // pengiriman form. Backend akan menangani
                // penyimpanan progres dan status draft.
            });
        }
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
