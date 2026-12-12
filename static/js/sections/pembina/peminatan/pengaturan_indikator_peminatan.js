
(function () {
    'use strict';

    const page = document.getElementById('ipiPage');

    if (!page || page.dataset.ipiInitialized === 'true') {
        return;
    }

    page.dataset.ipiInitialized = 'true';

    const modal = document.getElementById('ipiIndicatorModal');

    // Tidak ada modal pada halaman terkunci atau program tidak ditemukan.
    if (!modal) {
        return;
    }

    const form = document.getElementById('ipiIndicatorForm');
    const title = document.getElementById('ipiModalTitle');
    const nameInput = document.getElementById('ipiIndicatorName');
    const orderInput = document.getElementById('ipiIndicatorOrder');
    const idInput = document.getElementById('ipiIndicatorId');
    const actionInput = document.getElementById('ipiAction');
    const saveButton = document.getElementById('ipiSaveButton');

    if (
        !form ||
        !title ||
        !nameInput ||
        !orderInput ||
        !idInput ||
        !actionInput ||
        !saveButton
    ) {
        return;
    }

    // =====================================================
    // URUTAN INDIKATOR BERIKUTNYA
    // =====================================================

    function ambilUrutanBerikutnya() {
        const daftarUrutan = Array.from(
            page.querySelectorAll('.ipi-order')
        )
        .map(element => parseInt(element.textContent.trim(), 10))
        .filter(value => Number.isInteger(value) && value > 0);

        const urutanTerbesar = daftarUrutan.length
            ? Math.max(...daftarUrutan)
            : 0;

        return urutanTerbesar + 1;
    }

    // =====================================================
    // BUKA MODAL
    // =====================================================

    function bukaModal(mode, data = {}) {

        saveButton.disabled = false;

        if (mode === 'edit') {

            title.textContent = 'Ubah Indikator';

            actionInput.value = 'ubah';
            idInput.value = data.id || '';
            nameInput.value = data.name || '';
            orderInput.value = data.order || 1;

            saveButton.innerHTML = `
                <i class="fas fa-check"></i>
                <span>Simpan Perubahan</span>
            `;

        } else {

            title.textContent = 'Tambah Indikator';

            actionInput.value = 'tambah';
            idInput.value = '';
            nameInput.value = '';

            orderInput.value = ambilUrutanBerikutnya();

            saveButton.innerHTML = `
                <i class="fas fa-check"></i>
                <span>Simpan Indikator</span>
            `;
        }

        modal.classList.add('is-open');
        modal.setAttribute('aria-hidden', 'false');

        document.body.style.overflow = 'hidden';

        window.setTimeout(function () {
            nameInput.focus();
        }, 100);
    }

    // =====================================================
    // TUTUP MODAL
    // =====================================================

    function tutupModal() {

        modal.classList.remove('is-open');
        modal.setAttribute('aria-hidden', 'true');

        document.body.style.overflow = '';
    }

    // =====================================================
    // EVENT TOMBOL HALAMAN
    // =====================================================

    function handlePageClick(event) {

        const addButton = event.target.closest('#ipiAddButton');

        if (addButton) {
            bukaModal('tambah');
            return;
        }

        const editButton = event.target.closest('.ipi-edit-button');

        if (editButton) {

            bukaModal('edit', {
                id: editButton.dataset.id,
                name: editButton.dataset.name,
                order: editButton.dataset.order
            });
        }
    }

    // =====================================================
    // EVENT MODAL
    // =====================================================

    function handleModalClick(event) {

        if (event.target.closest('[data-ipi-close]')) {
            tutupModal();
        }
    }

    function handleKeydown(event) {

        if (
            event.key === 'Escape' &&
            modal.classList.contains('is-open')
        ) {
            tutupModal();
        }
    }

    // =====================================================
    // VALIDASI FORM
    // =====================================================

    function handleFormSubmit(event) {

        const nama = nameInput.value.trim();
        const urutan = Number(orderInput.value);

        if (!nama) {
            event.preventDefault();
            nameInput.focus();
            return;
        }

        if (
            !Number.isInteger(urutan) ||
            urutan < 1
        ) {
            event.preventDefault();
            orderInput.focus();
            return;
        }

        saveButton.disabled = true;

        saveButton.innerHTML = `
            <i class="fas fa-spinner fa-spin"></i>
            <span>Menyimpan...</span>
        `;
    }

    // =====================================================
    // PEMBERSIHAN SPA
    // =====================================================

    function cleanup() {

        tutupModal();

        page.removeEventListener('click', handlePageClick);
        modal.removeEventListener('click', handleModalClick);
        form.removeEventListener('submit', handleFormSubmit);

        document.removeEventListener('keydown', handleKeydown);
        document.removeEventListener(
            'spa:before-page-unload',
            cleanup
        );
    }

    // =====================================================
    // DAFTARKAN EVENT
    // =====================================================

    page.addEventListener('click', handlePageClick);
    modal.addEventListener('click', handleModalClick);

    form.addEventListener('submit', handleFormSubmit);

    document.addEventListener('keydown', handleKeydown);

    document.addEventListener(
        'spa:before-page-unload',
        cleanup
    );

})();
