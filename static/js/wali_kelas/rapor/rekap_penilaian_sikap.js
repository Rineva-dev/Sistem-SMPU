
(function () {
    'use strict';

    const page = document.getElementById('psRekapPage');

    if (!page || page.dataset.initialized === 'true') return;

    page.dataset.initialized = 'true';

    const content = document.getElementById('psRekapContent');
    const tabs = document.getElementById('psRekapTabs');

    const totalTetap = document.getElementById('psRekapTetap');
    const totalBelum = document.getElementById('psRekapBelum');

    const openImportButton = document.getElementById('psOpenImport');

    if (!content || !tabs) return;

    let activeController = null;
    let activeTabName = 'spiritual';

    let importRows = [];
    let importJenis = null;
    let importPreviewValid = false;

    const urls = {
        spiritual: page.dataset.urlSpiritual,
        sosial: page.dataset.urlSosial
    };

    const importUrls = {
        spiritual: {
            template: page.dataset.urlTemplateSpiritual,
            preview: page.dataset.urlPreviewSpiritual,
            confirm: page.dataset.urlConfirmSpiritual
        },
        sosial: {
            template: page.dataset.urlTemplateSosial,
            preview: page.dataset.urlPreviewSosial,
            confirm: page.dataset.urlConfirmSosial
        }
    };

    // =====================================================
    // UTILITAS
    // =====================================================

    function escapeHtml(value) {
        return String(value ?? '').replace(/[&<>"']/g, char => ({
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#039;'
        })[char]);
    }

    function setActiveTab(name) {
        activeTabName = name;

        tabs.querySelectorAll('[data-page]').forEach(tab => {
            const active = tab.dataset.page === name;

            tab.classList.toggle('active', active);
            tab.setAttribute('aria-current', active ? 'page' : 'false');
        });
    }

    function updateSummary() {
        const table = content.querySelector('.ps-rekap-table-page');

        if (!table) return;

        if (totalTetap) {
            totalTetap.textContent = table.dataset.totalSudah || '0';
        }

        if (totalBelum) {
            totalBelum.textContent = table.dataset.totalBelum || '0';
        }
    }

    // =====================================================
    // LOADING REKAP
    // =====================================================

    function showLoading() {
        const existingTable = content.querySelector(
            '.ps-rekap-table-page'
        );

        if (existingTable) {
            content.classList.add('is-loading');
            content.setAttribute('aria-busy', 'true');
            return;
        }

        content.innerHTML = `
            <div class="ps-rekap-loading">
                <i class="fas fa-circle-notch fa-spin"></i>
                <span>Memuat data rekapitulasi...</span>
            </div>
        `;

        content.classList.add('is-loading');
        content.setAttribute('aria-busy', 'true');
    }

    function showError() {
        content.classList.remove('is-loading');
        content.removeAttribute('aria-busy');

        content.innerHTML = `
            <div class="ps-rekap-error">
                <i class="fas fa-exclamation-circle"></i>
                <h3>Rekapitulasi gagal dimuat</h3>
                <p>Silakan periksa koneksi dan coba kembali.</p>
                <button type="button" id="psRekapRetry">
                    <i class="fas fa-sync-alt"></i>
                    Coba Lagi
                </button>
            </div>
        `;

        document.getElementById('psRekapRetry')
            ?.addEventListener('click', () => {
                loadPage(activeTabName, urls[activeTabName], false);
            });
    }

    // =====================================================
    // LOAD TAB
    // =====================================================

    async function loadPage(name, url, updateHistory = true) {
        if (!urls[name] || !url) return;

        if (activeController) {
            activeController.abort();
        }

        const controller = new AbortController();
        activeController = controller;

        setActiveTab(name);
        showLoading();

        try {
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
                throw new Error('Gagal mengambil data rekapitulasi.');
            }

            const html = await response.text();

            if (controller.signal.aborted) return;

            const parser = new DOMParser();

            const documentHTML = parser.parseFromString(
                html,
                'text/html'
            );

            const partial = documentHTML.querySelector(
                '.ps-rekap-table-page'
            );

            if (!partial) {
                throw new Error('Struktur tabel tidak ditemukan.');
            }

            content.innerHTML = partial.outerHTML;

            content.classList.remove('is-loading');
            content.removeAttribute('aria-busy');

            updateSummary();

            if (updateHistory) {
                const target = new URL(window.location.href);

                target.searchParams.set('tab', name);

                window.history.pushState(
                    {
                        psRekap: true,
                        tab: name
                    },
                    '',
                    target.pathname + target.search + target.hash
                );
            }

            document.dispatchEvent(
                new CustomEvent('ps:rekap-content-loaded', {
                    detail: {
                        tab: name,
                        content: content
                    }
                })
            );

        } catch (error) {
            if (error.name === 'AbortError') return;

            console.error(
                '[PENILAIAN SIKAP] Gagal memuat rekap:',
                error
            );

            showError();

        } finally {
            if (activeController === controller) {
                activeController = null;

                content.classList.remove('is-loading');
                content.removeAttribute('aria-busy');
            }
        }
    }

    // =====================================================
    // MODAL IMPORT
    // =====================================================

    function buatModalImport() {
        if (document.getElementById('psImportModal')) return;

        const modal = document.createElement('div');

        modal.id = 'psImportModal';
        modal.className = 'ps-import-modal';

        modal.innerHTML = `
            <div class="ps-import-backdrop" data-import-close></div>

            <section
                class="ps-import-dialog"
                role="dialog"
                aria-modal="true"
                aria-labelledby="psImportTitle"
            >

                <header class="ps-import-header">

                    <div class="ps-import-header-icon">
                        <i class="fas fa-file-excel"></i>
                    </div>

                    <div class="ps-import-header-text">
                        <span>DATA MANAGEMENT</span>
                        <h2 id="psImportTitle">Import Penilaian Sikap</h2>
                        <p>Unggah hasil pengisian template Excel.</p>
                    </div>

                    <button
                        type="button"
                        class="ps-import-close"
                        data-import-close
                        aria-label="Tutup"
                    >
                        <i class="fas fa-times"></i>
                    </button>

                </header>

                <div class="ps-import-body">

                    <div class="ps-import-context">

                        <div>
                            <span>JENIS PENILAIAN</span>
                            <strong id="psImportJenis">SPIRITUAL</strong>
                        </div>

                        <div>
                            <span>KELAS</span>
                            <strong id="psImportKelas">-</strong>
                        </div>

                    </div>

                    <div class="ps-import-step">

                        <div class="ps-import-step-heading">
                            <span class="ps-import-step-number">01</span>

                            <div>
                                <strong>Unduh template Excel</strong>
                                <small>
                                    Gunakan template resmi sesuai jenis penilaian.
                                </small>
                            </div>
                        </div>

                        <a
                            href="#"
                            class="ps-import-download"
                            id="psImportDownload"
                        >
                            <i class="fas fa-file-excel"></i>

                            <span>
                                <strong>Unduh Template Excel</strong>
                                <small>Format .xlsx · 2 Sheet</small>
                            </span>

                            <i class="fas fa-download"></i>
                        </a>

                    </div>

                    <div class="ps-import-step">

                        <div class="ps-import-step-heading">
                            <span class="ps-import-step-number">02</span>

                            <div>
                                <strong>Unggah file yang sudah diisi</strong>
                                <small>
                                    Pilih file Excel hasil pengisian.
                                </small>
                            </div>
                        </div>

                        <label
                            class="ps-import-upload"
                            for="psImportFile"
                            id="psImportDropzone"
                        >
                            <input
                                type="file"
                                id="psImportFile"
                                accept=".xlsx"
                            >

                            <span class="ps-import-upload-icon">
                                <i class="fas fa-cloud-upload-alt"></i>
                            </span>

                            <strong id="psImportFileName">
                                Pilih file Excel
                            </strong>

                            <small id="psImportFileInfo">
                                Klik untuk memilih file .xlsx (maksimal 5 MB)
                            </small>
                        </label>

                        <button
                            type="button"
                            class="ps-import-check-btn"
                            id="psImportCheck"
                            disabled
                        >
                            <i class="fas fa-search"></i>
                            Periksa File Excel
                        </button>

                    </div>

                    <div
                        class="ps-import-feedback"
                        id="psImportFeedback"
                        hidden
                    ></div>

                    <div
                        class="ps-import-preview"
                        id="psImportPreview"
                        hidden
                    >

                        <div class="ps-import-preview-heading">
                            <div>
                                <span>03 · HASIL PEMERIKSAAN</span>
                                <h3>Pratinjau Data Import</h3>
                            </div>

                            <span
                                class="ps-import-preview-count"
                                id="psImportCount"
                            >0 Siswa</span>
                        </div>

                        <div
                            class="ps-import-errors"
                            id="psImportErrors"
                            hidden
                        ></div>

                        <div class="ps-import-table-wrap">
                            <table class="ps-import-table">
                                <thead>
                                    <tr id="psImportTableHead"></tr>
                                </thead>

                                <tbody id="psImportTableBody"></tbody>
                            </table>
                        </div>

                        <div class="ps-import-legend">
                            <span><strong>MB</strong> Mulai Berkembang</span>
                            <span><strong>SB</strong> Sedang Berkembang</span>
                            <span><strong>BSH</strong> Berkembang Sesuai Harapan</span>
                            <span><strong>SAB</strong> Sangat Berkembang</span>
                        </div>

                    </div>

                </div>

                <footer class="ps-import-footer">

                    <button
                        type="button"
                        class="ps-import-cancel"
                        data-import-close
                    >
                        Batal
                    </button>

                    <button
                        type="button"
                        class="ps-import-confirm"
                        id="psImportConfirm"
                        disabled
                    >
                        <i class="fas fa-check-circle"></i>
                        Konfirmasi Import
                    </button>

                </footer>

            </section>
        `;

        document.body.appendChild(modal);

        modal.addEventListener('click', function (event) {
            if (event.target.closest('[data-import-close]')) {
                tutupModalImport();
            }
        });
    }

    function bukaModalImport() {
        buatModalImport();

        const modal = document.getElementById('psImportModal');

        const jenis = activeTabName;
        const konfigurasi = importUrls[jenis];

        importJenis = jenis;
        importRows = [];
        importPreviewValid = false;

        document.getElementById('psImportJenis').textContent =
            jenis.toUpperCase();

        document.getElementById('psImportKelas').textContent =
            page.querySelector('.ps-rekap-metadata span')
                ?.textContent.replace(/\s+/g, ' ').trim() || '-';

        const download = document.getElementById('psImportDownload');

        download.href = konfigurasi.template;
        download.download = '';

        document.getElementById('psImportFile').value = '';
        document.getElementById('psImportFileName').textContent =
            'Pilih file Excel';

        document.getElementById('psImportFileInfo').textContent =
            'Klik untuk memilih file .xlsx (maksimal 5 MB)';

        document.getElementById('psImportCheck').disabled = true;
        document.getElementById('psImportConfirm').disabled = true;

        document.getElementById('psImportPreview').hidden = true;
        document.getElementById('psImportFeedback').hidden = true;

        modal.classList.add('is-open');
        document.body.classList.add('ps-import-open');

        setTimeout(() => {
            document.getElementById('psImportFile')?.focus();
        }, 100);
    }

    function tutupModalImport() {
        const modal = document.getElementById('psImportModal');

        if (!modal) return;

        modal.classList.remove('is-open');
        document.body.classList.remove('ps-import-open');
    }

    // =====================================================
    // PILIH FILE
    // =====================================================

    function pilihFile(file) {
        const checkButton = document.getElementById('psImportCheck');
        const confirmButton = document.getElementById('psImportConfirm');

        importRows = [];
        importPreviewValid = false;

        confirmButton.disabled = true;
        document.getElementById('psImportPreview').hidden = true;
        document.getElementById('psImportFeedback').hidden = true;

        if (!file) {
            checkButton.disabled = true;
            return;
        }

        document.getElementById('psImportFileName').textContent =
            file.name;

        document.getElementById('psImportFileInfo').textContent =
            `${(file.size / 1024).toFixed(1)} KB`;

        if (!file.name.toLowerCase().endsWith('.xlsx')) {
            tampilkanFeedback(
                'error',
                'Format file tidak sesuai. Gunakan file .xlsx.'
            );

            checkButton.disabled = true;
            return;
        }

        if (file.size > 5 * 1024 * 1024) {
            tampilkanFeedback(
                'error',
                'Ukuran file melebihi batas maksimal 5 MB.'
            );

            checkButton.disabled = true;
            return;
        }

        checkButton.disabled = false;
    }

    function tampilkanFeedback(jenis, pesan) {
        const feedback = document.getElementById('psImportFeedback');

        feedback.hidden = false;
        feedback.className = `ps-import-feedback is-${jenis}`;

        feedback.innerHTML = `
            <i class="fas ${
                jenis === 'error'
                    ? 'fa-exclamation-circle'
                    : 'fa-check-circle'
            }"></i>
            <span>${escapeHtml(pesan)}</span>
        `;
    }

    // =====================================================
    // PREVIEW
    // =====================================================

    async function periksaFileImport() {
        const fileInput = document.getElementById('psImportFile');
        const file = fileInput.files[0];

        if (!file || !importJenis) return;

        const button = document.getElementById('psImportCheck');
        const confirmButton = document.getElementById('psImportConfirm');

        button.disabled = true;
        confirmButton.disabled = true;

        button.innerHTML = `
            <i class="fas fa-circle-notch fa-spin"></i>
            Memeriksa file...
        `;

        document.getElementById('psImportPreview').hidden = true;
        document.getElementById('psImportFeedback').hidden = true;

        const formData = new FormData();
        formData.append('file', file);

        try {
            const response = await fetch(
                importUrls[importJenis].preview,
                {
                    method: 'POST',
                    credentials: 'same-origin',
                    headers: {
                        'X-Requested-With': 'XMLHttpRequest',
                        'Accept': 'application/json'
                    },
                    body: formData
                }
            );

            const result = await response.json();

            if (!response.ok || !result.success) {
                throw new Error(
                    result.message || 'File gagal diperiksa.'
                );
            }

            importRows = result.rows || [];
            importPreviewValid = result.valid === true;

            tampilkanPreviewImport(result);

            if (importPreviewValid) {
                tampilkanFeedback(
                    'success',
                    'File valid. Periksa kembali data sebelum mengonfirmasi import.'
                );
            } else {
                tampilkanFeedback(
                    'error',
                    'Masih ditemukan kesalahan. Perbaiki file Excel dan unggah ulang.'
                );
            }

        } catch (error) {
            console.error('[IMPORT SIKAP]', error);

            tampilkanFeedback(
                'error',
                error.message || 'Terjadi kesalahan saat memeriksa file.'
            );

        } finally {
            button.disabled = !fileInput.files.length;

            button.innerHTML = `
                <i class="fas fa-search"></i>
                Periksa File Excel
            `;

            confirmButton.disabled = !importPreviewValid;
        }
    }

    function tampilkanPreviewImport(result) {
        const preview = document.getElementById('psImportPreview');
        const thead = document.getElementById('psImportTableHead');
        const tbody = document.getElementById('psImportTableBody');
        const errors = document.getElementById('psImportErrors');

        const jenis = importJenis;

        // =================================================
        // KONFIGURASI INDIKATOR
        // =================================================
        const konfigurasiIndikator = {
            spiritual: [
                {
                    kode: 'ketaatan_beribadah',
                    nama: 'Ketaatan menjalankan ibadah sesuai agama dan kepercayaan'
                },
                {
                    kode: 'berdoa',
                    nama: 'Membiasakan berdoa sebelum dan sesudah kegiatan'
                },
                {
                    kode: 'bersyukur',
                    nama: 'Menunjukkan rasa syukur'
                },
                {
                    kode: 'toleransi',
                    nama: 'Menghormati orang lain'
                }
            ],

            sosial: [
                {
                    kode: 'jujur',
                    nama: 'Menunjukkan perilaku jujur'
                },
                {
                    kode: 'disiplin',
                    nama: 'Menunjukkan sikap disiplin'
                },
                {
                    kode: 'tanggung_jawab',
                    nama: 'Melaksanakan tanggung jawab'
                },
                {
                    kode: 'peduli',
                    nama: 'Menunjukkan kepedulian dan sikap suka menolong'
                },
                {
                    kode: 'santun',
                    nama: 'Bersikap santun dalam berinteraksi'
                },
                {
                    kode: 'percaya_diri',
                    nama: 'Menunjukkan rasa percaya diri'
                },
                {
                    kode: 'gotong_royong',
                    nama: 'Bekerja sama dan bergotong royong'
                },
                {
                    kode: 'menghargai_perbedaan',
                    nama: 'Menghargai perbedaan'
                }
            ]
        };
        const daftarIndikator = konfigurasiIndikator[jenis] || [];

        const labelPredikat = {
            MB: 'Mulai Berkembang',
            SB: 'Sedang Berkembang',
            BSH: 'Berkembang Sesuai Harapan',
            SAB: 'Sangat Berkembang'
        };

        // =================================================
        // HEADER TABEL DINAMIS
        // =================================================

        thead.innerHTML = `
            <th>No</th>
            <th>NISN</th>
            <th class="ps-import-name-column">Nama Peserta Didik</th>

            ${daftarIndikator.map(indikator => `
                <th
                    class="ps-import-indicator-column"
                    title="${escapeHtml(indikator.nama)}"
                >
                    ${escapeHtml(indikator.nama)}
                </th>
            `).join('')}

            <th>Kesimpulan</th>
            <th class="ps-import-description-column">Deskripsi</th>
        `;

        // =================================================
        // ISI TABEL
        // =================================================

        tbody.innerHTML = '';

        (result.rows || []).forEach((row, index) => {
            const tr = document.createElement('tr');

            const indikator = row.indikator || {};

            const kolomIndikator = daftarIndikator.map(item => {
                const nilai = String(indikator[item.kode] || '').toUpperCase();
                const label = labelPredikat[nilai] || 'Belum valid';

                return `
                    <td class="ps-import-indicator-cell">
                        <span
                            class="ps-import-predikat ps-import-predikat-${escapeHtml(nilai.toLowerCase())}"
                            title="${escapeHtml(label)}"
                        >
                            ${escapeHtml(nilai || '-')}
                        </span>
                    </td>
                `;
            }).join('');

            const kesimpulan = String(row.kesimpulan || '').toUpperCase();
            const labelKesimpulan =
                labelPredikat[kesimpulan] || 'Belum valid';

            tr.innerHTML = `
                <td class="ps-import-number">${index + 1}</td>

                <td class="ps-import-nisn">
                    ${escapeHtml(row.nisn)}
                </td>

                <td class="ps-import-name">
                    ${escapeHtml(row.nama)}
                </td>

                ${kolomIndikator}

                <td>
                    <span
                        class="ps-import-predikat ps-import-conclusion"
                        title="${escapeHtml(labelKesimpulan)}"
                    >
                        ${escapeHtml(kesimpulan || '-')}
                    </span>
                </td>

                <td class="ps-import-description-cell">
                    <div class="ps-import-description">
                        ${escapeHtml(row.deskripsi)}
                    </div>
                </td>
            `;

            tbody.appendChild(tr);
        });

        // =================================================
        // JUMLAH DATA
        // =================================================

        document.getElementById('psImportCount').textContent =
            `${result.total || 0} Siswa`;

        // =================================================
        // DAFTAR KESALAHAN
        // =================================================

        errors.innerHTML = '';

        if (result.errors && result.errors.length) {
            errors.hidden = false;

            errors.innerHTML = `
                <strong>
                    <i class="fas fa-exclamation-triangle"></i>
                    Ditemukan ${result.errors.length} masalah
                </strong>

                <ul>
                    ${result.errors.map(error => `
                        <li>${escapeHtml(error)}</li>
                    `).join('')}
                </ul>
            `;
        } else {
            errors.hidden = true;
        }

        preview.hidden = false;
    }

    // =====================================================
    // KONFIRMASI IMPORT
    // =====================================================

    async function konfirmasiImport() {
        if (!importPreviewValid || !importRows.length || !importJenis) {
            return;
        }

        const button = document.getElementById('psImportConfirm');
        const checkButton = document.getElementById('psImportCheck');

        const setDisabled = true;

        button.disabled = setDisabled;
        checkButton.disabled = true;

        button.innerHTML = `
            <i class="fas fa-circle-notch fa-spin"></i>
            Menyimpan...
        `;

        try {
            const response = await fetch(
                importUrls[importJenis].confirm,
                {
                    method: 'POST',
                    credentials: 'same-origin',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-Requested-With': 'XMLHttpRequest',
                        'Accept': 'application/json'
                    },
                    body: JSON.stringify({
                        rows: importRows
                    })
                }
            );

            const result = await response.json();

            if (!response.ok || !result.success) {
                throw new Error(
                    result.message || 'Import gagal disimpan.'
                );
            }

            tampilkanFeedback('success', result.message);

            importPreviewValid = false;
            importRows = [];

            // Muat ulang tabel yang sedang dibuka.
            await loadPage(
                activeTabName,
                urls[activeTabName],
                false
            );

            setTimeout(() => {
                tutupModalImport();
            }, 900);

        } catch (error) {
            console.error('[IMPORT SIKAP]', error);

            tampilkanFeedback(
                'error',
                error.message || 'Import gagal disimpan.'
            );

        } finally {
            button.innerHTML = `
                <i class="fas fa-check-circle"></i>
                Konfirmasi Import
            `;

            button.disabled = !importPreviewValid;
            checkButton.disabled = !document.getElementById(
                'psImportFile'
            ).files.length;
        }
    }

    // =====================================================
    // EVENT IMPORT
    // =====================================================

    if (openImportButton) {
        openImportButton.addEventListener('click', bukaModalImport);
    }

    document.addEventListener('change', function (event) {
        if (event.target.id === 'psImportFile') {
            pilihFile(event.target.files[0]);
        }
    });

    document.addEventListener('click', function (event) {
        if (event.target.closest('#psImportCheck')) {
            periksaFileImport();
        }

        if (event.target.closest('#psImportConfirm')) {
            konfirmasiImport();
        }
    });

    document.addEventListener('keydown', function (event) {
        if (event.key === 'Escape') {
            tutupModalImport();
        }
    });

    // =====================================================
    // NAVIGASI TAB LOKAL
    // =====================================================

    tabs.addEventListener('click', function (event) {
        const tab = event.target.closest('a[data-page]');

        if (!tab) return;

        event.preventDefault();
        event.stopPropagation();

        if (tab.classList.contains('active')) return;

        loadPage(
            tab.dataset.page,
            tab.dataset.url,
            true
        );
    });

    // =====================================================
    // BACK / FORWARD
    // =====================================================

    window.addEventListener('popstate', function () {
        const url = new URL(window.location.href);

        const name = url.searchParams.get('tab') || 'spiritual';

        loadPage(
            name,
            urls[name] || urls.spiritual,
            false
        );
    });

    // =====================================================
    // INIT
    // =====================================================

    const currentUrl = new URL(window.location.href);

    const initialTab =
        currentUrl.searchParams.get('tab') || 'spiritual';

    loadPage(
        initialTab,
        urls[initialTab] || urls.spiritual,
        false
    );

})();
