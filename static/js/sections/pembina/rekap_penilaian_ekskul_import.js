
(function () {
    'use strict';

    function initImportPenilaianEkskul() {
        const button = document.getElementById('btnImportNilaiEkskul');
        const modal = document.getElementById('pkiImportModal');

        if (!button || !modal) return;

        if (modal.dataset.initialized === 'true') return;

        const form = modal.querySelector('#pkiUploadForm');
        const input = modal.querySelector('#pkiExcelFile');
        const fileName = modal.querySelector('#pkiFileName');
        const dropzone = modal.querySelector('#pkiDropzone');
        const submitButton = modal.querySelector('#pkiSubmitButton');
        const closeButton = modal.querySelector('.pki-close');

        if (!form || !input || !submitButton) return;

        modal.dataset.initialized = 'true';

        let previousBodyOverflow = '';
        let previousHtmlOverflow = '';

        function openModal() {
            previousBodyOverflow = document.body.style.overflow;
            previousHtmlOverflow = document.documentElement.style.overflow;

            modal.classList.add('is-open');
            modal.setAttribute('aria-hidden', 'false');

            document.body.style.overflow = 'hidden';
            document.documentElement.style.overflow = 'hidden';

            requestAnimationFrame(() => {
                closeButton?.focus();
            });
        }

        function closeModal() {
            modal.classList.remove('is-open');
            modal.setAttribute('aria-hidden', 'true');

            document.body.style.overflow = previousBodyOverflow;
            document.documentElement.style.overflow = previousHtmlOverflow;

            button.focus();
        }

        button.addEventListener('click', openModal);

        modal.querySelectorAll('[data-pki-close]').forEach(element => {
            element.addEventListener('click', closeModal);
        });

        document.addEventListener('keydown', function (event) {
            if (
                event.key === 'Escape' &&
                modal.classList.contains('is-open')
            ) {
                closeModal();
            }
        });

        // Tutup modal sebelum konten SPA diganti.
        document.addEventListener('spa:before-page-unload', function () {
            if (modal.classList.contains('is-open')) {
                modal.classList.remove('is-open');
                modal.setAttribute('aria-hidden', 'true');

                document.body.style.overflow = previousBodyOverflow;
                document.documentElement.style.overflow = previousHtmlOverflow;
            }
        });

        input.addEventListener('change', function () {
            const file = this.files && this.files[0];

            if (!file) {
                fileName.textContent = 'Belum ada file dipilih';
                dropzone.classList.remove('has-file');
                submitButton.disabled = true;
                return;
            }

            if (!file.name.toLowerCase().endsWith('.xlsx')) {
                window.alert('Format file harus .xlsx.');

                this.value = '';
                fileName.textContent = 'Belum ada file dipilih';
                dropzone.classList.remove('has-file');
                submitButton.disabled = true;
                return;
            }

            fileName.textContent = file.name;
            dropzone.classList.add('has-file');
            submitButton.disabled = false;
        });

        form.addEventListener('submit', function (event) {
            const file = input.files && input.files[0];

            if (!file) {
                event.preventDefault();
                window.alert('Pilih file Excel terlebih dahulu.');
                return;
            }

            const confirmed = window.confirm(
                'KONFIRMASI IMPORT PENILAIAN\n\n' +
                'Nilai akan diperbarui sesuai isi file Excel.\n\n' +
                'Penilaian yang sudah disahkan juga dapat ditimpa.\n' +
                'Sel kosong akan mengosongkan nilai lama.\n\n' +
                'Apakah Anda yakin ingin melanjutkan?'
            );

            if (!confirmed) {
                event.preventDefault();
                return;
            }

            submitButton.disabled = true;
            submitButton.innerHTML =
                '<i class="fas fa-spinner fa-spin"></i> Mengimpor...';
        });
    }

    document.addEventListener(
        'DOMContentLoaded',
        initImportPenilaianEkskul
    );

    document.addEventListener(
        'spa:page-loaded',
        initImportPenilaianEkskul
    );

    if (document.readyState !== 'loading') {
        initImportPenilaianEkskul();
    }
})();
