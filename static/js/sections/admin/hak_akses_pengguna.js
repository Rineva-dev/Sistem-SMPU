
(function () {
    const modal = document.getElementById('hauAccessModal');

    if (!modal || modal.dataset.initialized === 'true') return;

    modal.dataset.initialized = 'true';

    const userIdInput = document.getElementById('hauModalUserId');
    const userNameLabel = document.getElementById('hauModalUser');

    const checkboxes = modal.querySelectorAll(
        'input[name="kode_akses"]'
    );

    function bukaModal(button) {
        const userId = button.dataset.userId;
        const userName = button.dataset.userName || 'Pengguna';

        const akses = (button.dataset.akses || '')
            .split(',')
            .map(item => item.trim())
            .filter(Boolean);

        userIdInput.value = userId;

        userNameLabel.textContent =
            'Pengaturan hak akses untuk ' + userName;

        checkboxes.forEach(checkbox => {
            checkbox.checked = akses.includes(checkbox.value);
        });

        modal.classList.add('is-open');
        modal.setAttribute('aria-hidden', 'false');
        document.body.style.overflow = 'hidden';

        const firstCheckbox = checkboxes[0];

        if (firstCheckbox) {
            firstCheckbox.focus();
        }
    }

    function tutupModal() {
        modal.classList.remove('is-open');
        modal.setAttribute('aria-hidden', 'true');
        document.body.style.overflow = '';
    }

    // Delegasi event agar tetap bekerja pada navigasi SPA.
    document.addEventListener('click', function (event) {
        const button = event.target.closest('.hau-open-access');

        if (button) {
            bukaModal(button);
            return;
        }

        if (event.target.closest('[data-hau-close]')) {
            tutupModal();
        }
    });

    document.addEventListener('keydown', function (event) {
        if (
            event.key === 'Escape' &&
            modal.classList.contains('is-open')
        ) {
            tutupModal();
        }
    });

})();
