
/* =========================================================
   PKI — IMPORT PENILAIAN PEMINATAN
   SPA Compatible
========================================================= */

(function () {
    'use strict';

    // Mencegah listener global dipasang berulang kali.
    if (window.__pkiImportSpaInitialized) {
        return;
    }

    window.__pkiImportSpaInitialized = true;

    const MODAL_ID = 'pkiImportModal';

    let downloadController = null;

    // =====================================================
    // ELEMENT
    // =====================================================

    function getModal() {
        return document.getElementById(MODAL_ID);
    }

    function getDialog(modal) {
        return modal?.querySelector('.pki-modal-dialog');
    }

    function getInputFile(modal) {
        return modal?.querySelector('#pkiExcelFile');
    }

    function getNamaFile(modal) {
        return modal?.querySelector('#pkiFileName');
    }

    function getUploadArea(modal) {
        return modal?.querySelector('#pkiUploadArea');
    }

    function getTombolDownload(modal) {
        return modal?.querySelector('#pkiDownloadTemplate');
    }

    function getStatusDownload(modal) {
        return modal?.querySelector('#pkiDownloadStatus');
    }

    // =====================================================
    // MODAL
    // =====================================================

    function bukaModal() {
        const modal = getModal();

        if (!modal) return;

        modal.classList.add('is-open');
        modal.setAttribute('aria-hidden', 'false');
        modal.removeAttribute('inert');

        document.body.classList.add('pki-modal-open');

        const dialog = getDialog(modal);

        requestAnimationFrame(function () {
            if (dialog) {
                dialog.focus();
            }
        });
    }

    function resetFile(modal) {
        if (!modal) return;

        const input = getInputFile(modal);
        const namaFile = getNamaFile(modal);
        const uploadArea = getUploadArea(modal);
        const formStatus = modal.querySelector('#pkiFormStatus');

        if (input) {
            input.value = '';
        }

        if (namaFile) {
            namaFile.innerHTML =
                '<i class="fas fa-file-circle-plus"></i>' +
                ' Belum ada file dipilih';

            namaFile.classList.remove('has-file');
        }

        if (uploadArea) {
            uploadArea.classList.remove(
                'has-file',
                'is-invalid'
            );
        }

        if (formStatus) {
            formStatus.textContent = '';
        }
    }

    function tutupModal() {
        const modal = getModal();

        if (!modal) return;

        // Jangan tutup modal ketika proses import sedang berjalan.
        if (modal.dataset.submitting === 'true') {
            return;
        }

        modal.classList.remove('is-open');
        modal.setAttribute('aria-hidden', 'true');
        modal.setAttribute('inert', '');

        document.body.classList.remove('pki-modal-open');

        resetFile(modal);
    }

    // =====================================================
    // FILE INPUT
    // =====================================================

    function tampilkanFile(modal, file) {
        const namaFile = getNamaFile(modal);
        const uploadArea = getUploadArea(modal);

        if (!namaFile || !uploadArea) return;

        namaFile.classList.remove('has-file');
        uploadArea.classList.remove('is-invalid');

        if (!file) {
            namaFile.innerHTML =
                '<i class="fas fa-file-circle-plus"></i>' +
                ' Belum ada file dipilih';

            uploadArea.classList.remove('has-file');

            return;
        }

        if (!file.name.toLowerCase().endsWith('.xlsx')) {
            namaFile.innerHTML =
                '<i class="fas fa-circle-exclamation"></i>' +
                ' Format file harus .xlsx';

            uploadArea.classList.add('is-invalid');
            uploadArea.classList.remove('has-file');

            return;
        }

        namaFile.innerHTML =
            '<i class="fas fa-file-excel"></i>' +
            ' ' + escapeHtml(file.name);

        namaFile.classList.add('has-file');
        uploadArea.classList.add('has-file');
    }

    function escapeHtml(value) {
        return String(value).replace(
            /[&<>"']/g,
            function (char) {
                const entities = {
                    '&': '&amp;',
                    '<': '&lt;',
                    '>': '&gt;',
                    '"': '&quot;',
                    "'": '&#039;'
                };

                return entities[char];
            }
        );
    }

    // =====================================================
    // DOWNLOAD TEMPLATE TANPA RELOAD
    // =====================================================

    function setStatusDownload(modal, pesan, tipe) {
        const status = getStatusDownload(modal);

        if (!status) return;

        status.textContent = pesan || '';

        status.classList.remove(
            'is-success',
            'is-error'
        );

        if (tipe) {
            status.classList.add('is-' + tipe);
        }
    }

    function ambilNamaFile(response) {
        const disposition = response.headers.get(
            'Content-Disposition'
        );

        if (disposition) {
            const utf8Match = disposition.match(
                /filename\*=UTF-8''([^;]+)/i
            );

            if (utf8Match && utf8Match[1]) {
                try {
                    return decodeURIComponent(utf8Match[1]);
                } catch (error) {
                    // Lanjutkan ke filename biasa.
                }
            }

            const normalMatch = disposition.match(
                /filename="?([^";]+)"?/i
            );

            if (normalMatch && normalMatch[1]) {
                return normalMatch[1];
            }
        }

        return 'Template_Penilaian_Peminatan.xlsx';
    }

    async function unduhTemplate(button) {
        const modal = getModal();

        if (!modal || !button) return;

        const url = button.dataset.downloadUrl;

        if (!url) {
            setStatusDownload(
                modal,
                'Alamat unduhan template tidak ditemukan.',
                'error'
            );

            return;
        }

        if (button.disabled) return;

        button.disabled = true;

        const isiTombol = button.innerHTML;

        button.innerHTML =
            '<span class="pki-download-icon">' +
                '<i class="fas fa-spinner fa-spin"></i>' +
            '</span>' +
            '<span class="pki-download-copy">' +
                '<strong>Menyiapkan template...</strong>' +
                '<small>Mohon tunggu sebentar</small>' +
            '</span>';

        setStatusDownload(
            modal,
            'Sedang menyiapkan file Excel...',
            null
        );

        downloadController = new AbortController();

        try {
            const response = await fetch(url, {
                method: 'GET',
                credentials: 'same-origin',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest',
                    'X-SPA-Request': 'true'
                },
                signal: downloadController.signal
            });

            if (!response.ok) {
                throw new Error(
                    'Server gagal menyiapkan template. HTTP ' +
                    response.status
                );
            }

            const contentType = (
                response.headers.get('Content-Type') || ''
            ).toLowerCase();

            if (
                contentType.includes('text/html') ||
                contentType.includes('application/json')
            ) {
                throw new Error(
                    'Server tidak mengirim file Excel. ' +
                    'Periksa sesi login atau respons endpoint unduhan.'
                );
            }

            const blob = await response.blob();

            if (!blob.size) {
                throw new Error(
                    'File template yang diterima kosong.'
                );
            }

            const nama = ambilNamaFile(response);
            const objectUrl = URL.createObjectURL(blob);

            const link = document.createElement('a');

            link.href = objectUrl;
            link.download = nama;
            link.style.display = 'none';

            document.body.appendChild(link);
            link.click();
            link.remove();

            window.setTimeout(function () {
                URL.revokeObjectURL(objectUrl);
            }, 1500);

            setStatusDownload(
                modal,
                'Template berhasil diunduh. Silakan isi file Excel tersebut.',
                'success'
            );

        } catch (error) {
            if (error.name === 'AbortError') {
                return;
            }

            console.error(
                '[PKI] Gagal mengunduh template:',
                error
            );

            setStatusDownload(
                modal,
                error.message || 'Gagal mengunduh template.',
                'error'
            );

        } finally {
            downloadController = null;

            if (button.isConnected) {
                button.disabled = false;
                button.innerHTML = isiTombol;
            }
        }
    }

    // =====================================================
    // IMPORT FORM
    // =====================================================

    function prosesImport(form) {
        const modal = getModal();

        if (!modal || !form) return;

        const input = getInputFile(modal);
        const button = modal.querySelector('#pkiImportSubmit');
        const status = modal.querySelector('#pkiFormStatus');

        if (!input || !input.files || !input.files.length) {
            if (status) {
                status.textContent =
                    'Silakan pilih file Excel terlebih dahulu.';
            }

            if (input) {
                input.focus();
            }

            return;
        }

        const file = input.files[0];

        if (!file.name.toLowerCase().endsWith('.xlsx')) {
            if (status) {
                status.textContent =
                    'Format file harus menggunakan .xlsx.';
            }

            return;
        }

        const konfirmasi = window.confirm(
            'Import akan mengganti penilaian yang sudah tersimpan, ' +
            'termasuk penilaian yang telah disahkan. ' +
            'Apakah Anda yakin ingin melanjutkan?'
        );

        if (!konfirmasi) {
            return;
        }

        modal.dataset.submitting = 'true';

        if (button) {
            button.disabled = true;
            button.innerHTML =
                '<i class="fas fa-spinner fa-spin"></i>' +
                '<span>Mengimpor...</span>';
        }

        // Form tetap dikirim melalui mekanisme POST Flask.
        // Tidak diubah menjadi navigasi GET SPA.
        // Browser akan menangani respons redirect/flash dari server.
        form.submit();
    }

    // =====================================================
    // EVENT DELEGATION — OPEN / CLOSE / DOWNLOAD
    // =====================================================

    document.addEventListener('click', function (event) {
        const target = event.target instanceof Element
            ? event.target
            : event.target?.parentElement;

        if (!target) return;

        // Buka modal.
        const tombolBuka = target.closest(
            '#btnImportNilaiPeminatan'
        );

        if (tombolBuka) {
            event.preventDefault();
            bukaModal();
            return;
        }

        // Tutup hanya melalui tombol X dan Batal.
        const tombolTutup = target.closest(
            '#pkiImportModal [data-pki-close]'
        );

        if (tombolTutup) {
            event.preventDefault();
            tutupModal();
            return;
        }

        // Unduh template tanpa navigasi SPA.
        const tombolDownload = target.closest(
            '#pkiDownloadTemplate'
        );

        if (tombolDownload) {
            event.preventDefault();
            unduhTemplate(tombolDownload);
        }
    });

    // =====================================================
    // FILE CHANGE
    // =====================================================

    document.addEventListener('change', function (event) {
        if (!event.target.matches('#pkiExcelFile')) {
            return;
        }

        const modal = getModal();

        if (!modal) return;

        const file = event.target.files?.[0] || null;

        tampilkanFile(modal, file);
    });

    // =====================================================
    // FORM SUBMIT
    // =====================================================

    document.addEventListener('submit', function (event) {
        if (!event.target.matches('#pkiImportForm')) {
            return;
        }

        event.preventDefault();

        prosesImport(event.target);
    });

    // =====================================================
    // KEYBOARD
    // =====================================================

    document.addEventListener('keydown', function (event) {
        const modal = getModal();

        if (!modal || !modal.classList.contains('is-open')) {
            return;
        }

        // Escape sengaja tidak menutup modal.
        if (event.key === 'Escape') {
            event.preventDefault();
            return;
        }

        // Jaga fokus tetap di dalam modal.
        if (event.key === 'Tab') {
            const elemenFokus = Array.from(
                modal.querySelectorAll(
                    'button:not(:disabled), ' +
                    'input:not(:disabled), ' +
                    'a[href], ' +
                    '[tabindex]:not([tabindex="-1"])'
                )
            ).filter(function (element) {
                return element.offsetParent !== null;
            });

            if (!elemenFokus.length) return;

            const pertama = elemenFokus[0];
            const terakhir = elemenFokus[elemenFokus.length - 1];

            if (
                event.shiftKey &&
                document.activeElement === pertama
            ) {
                event.preventDefault();
                terakhir.focus();

            } else if (
                !event.shiftKey &&
                document.activeElement === terakhir
            ) {
                event.preventDefault();
                pertama.focus();
            }
        }
    });

    // =====================================================
    // SPA LIFECYCLE
    // =====================================================

    document.addEventListener(
        'spa:before-page-unload',
        function () {
            const modal = getModal();

            if (modal) {
                modal.classList.remove('is-open');
                modal.setAttribute('aria-hidden', 'true');
                modal.setAttribute('inert', '');
                delete modal.dataset.submitting;
            }

            document.body.classList.remove('pki-modal-open');

            if (downloadController) {
                downloadController.abort();
                downloadController = null;
            }
        }
    );

    document.addEventListener(
        'spa:page-loaded',
        function () {
            const modal = getModal();

            if (!modal) {
                document.body.classList.remove('pki-modal-open');
                return;
            }

            modal.classList.remove('is-open');
            modal.setAttribute('aria-hidden', 'true');
            modal.setAttribute('inert', '');
        }
    );

})();
