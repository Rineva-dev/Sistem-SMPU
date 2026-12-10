
(function () {
    'use strict';

    function initPenilaianEkskul() {
        const root = document.getElementById('pkePage');

        if (!root || root.dataset.initialized === 'true') return;

        const form = root.querySelector('#formPenilaianEkskul');
        const studentItems = Array.from(
            root.querySelectorAll('[data-student-target]')
        );
        const studentForms = Array.from(
            root.querySelectorAll('[data-student-form]')
        );

        if (!form || !studentItems.length || !studentForms.length) return;

        root.dataset.initialized = 'true';

        const $ = (selector) => root.querySelector(selector);

        const searchInput = $('#pkeStudentSearch');
        const searchEmpty = $('#pkeSearchEmpty');
        const editorTitle = $('#pkeEditorTitle');
        const editorSubtitle = $('#pkeEditorSubtitle');
        const editorCounter = $('#pkeEditorCounter');
        const previousButton = $('#pkePrevious');
        const nextButton = $('#pkeNext');
        const navPosition = $('#pkeNavPosition');
        const progressText = $('#pkeProgressText');
        const progressPercent = $('#pkeProgressPercent');
        const progressBar = $('#pkeProgressBar');
        const pendingCount = $('#pkePendingCount');
        const submitButton = $('#btnTetapkanPenilaian');

        const total = studentItems.length;
        let activeId = null;

        const formById = new Map(
            studentForms.map(section => [
                section.dataset.studentForm,
                section
            ])
        );

        const itemById = new Map(
            studentItems.map(item => [
                item.dataset.studentTarget,
                item
            ])
        );

        function getFields(studentId) {
            const section = formById.get(String(studentId));
            if (!section) return [];

            return Array.from(
                section.querySelectorAll('[data-pke-value]')
            );
        }

        function isLocked(studentId) {
            return itemById.get(String(studentId))
                ?.dataset.locked === 'true';
        }

        function isComplete(studentId) {
            if (isLocked(studentId)) return true;

            const fields = getFields(studentId);

            return fields.length === 6 &&
                fields.every(field => field.value.trim() !== '');
        }

        function getFilledCount(studentId) {
            return getFields(studentId).filter(
                field => field.value.trim() !== ''
            ).length;
        }

        function getStudentState(studentId) {
            if (isLocked(studentId)) return 'disahkan';

            const filled = getFilledCount(studentId);

            if (filled === 0) return 'belum';

            if (filled === 6) return 'siap';

            return 'draft';
        }

        function updateStudentStatus(studentId) {
            const item = itemById.get(String(studentId));
            const section = formById.get(String(studentId));

            if (!item || !section) return;

            const state = getStudentState(studentId);
            const filled = getFilledCount(studentId);

            const status = item.querySelector('.pke-student-status');
            const completion = section.querySelector('[data-completion]');

            if (status) {
                status.classList.remove('is-complete', 'is-partial');

                if (state === 'disahkan') {
                    status.innerHTML =
                        '<i class="fas fa-check-circle"></i> Ditetapkan';
                    status.classList.add('is-complete');

                } else if (state === 'siap') {
                    status.innerHTML =
                        '<i class="fas fa-check-circle"></i> Siap Ditetapkan';
                    status.classList.add('is-complete');

                } else if (state === 'draft') {
                    status.innerHTML =
                        `<i class="fas fa-pen-circle"></i> ${filled}/6 terisi`;
                    status.classList.add('is-partial');

                } else {
                    status.innerHTML =
                        '<i class="far fa-circle"></i> Belum Diisi';
                }
            }

            if (completion) {
                completion.classList.remove('is-complete', 'is-partial');

                if (state === 'disahkan') {
                    completion.textContent = 'Telah ditetapkan';
                    completion.classList.add('is-complete');

                } else if (state === 'siap') {
                    completion.textContent = 'Lengkap · Siap ditetapkan';
                    completion.classList.add('is-complete');

                } else if (state === 'draft') {
                    completion.textContent =
                        `${filled} dari 6 pilihan terisi · Belum lengkap`;
                    completion.classList.add('is-partial');

                } else {
                    completion.textContent = 'Belum ada pilihan predikat';
                }
            }
        }

        function updateProgress() {
            let completed = 0;
            let ready = 0;
            let draft = 0;
            let empty = 0;

            studentItems.forEach(item => {
                const studentId = item.dataset.studentTarget;
                const state = getStudentState(studentId);

                if (state === 'disahkan') {
                    completed++;
                } else if (state === 'siap') {
                    ready++;
                } else if (state === 'draft') {
                    draft++;
                } else {
                    empty++;
                }

                updateStudentStatus(studentId);
            });

            const percent = total
                ? Math.round((completed / total) * 100)
                : 0;

            if (progressText) {
                progressText.textContent =
                    `${completed} dari ${total} anggota ditetapkan`;
            }

            if (progressPercent) {
                progressPercent.textContent = `${percent}%`;
            }

            if (progressBar) {
                progressBar.style.width = `${percent}%`;
            }

            if (pendingCount) {
                pendingCount.textContent = total - completed;
            }

            // Simpan ringkasan status agar dapat digunakan UI lain.
            root.dataset.completed = completed;
            root.dataset.ready = ready;
            root.dataset.draft = draft;
            root.dataset.empty = empty;
        }

        function activateStudent(studentId) {
            const id = String(studentId);
            const item = itemById.get(id);
            const section = formById.get(id);

            if (!item || !section) return;

            activeId = id;

            studentItems.forEach(studentItem => {
                const active =
                    studentItem.dataset.studentTarget === id;

                studentItem.classList.toggle('is-active', active);
                studentItem.setAttribute(
                    'aria-current',
                    active ? 'true' : 'false'
                );
            });

            studentForms.forEach(studentForm => {
                studentForm.hidden =
                    studentForm.dataset.studentForm !== id;
            });

            const index = studentItems.indexOf(item);
            const name = item.dataset.studentName || 'Peserta Didik';

            if (editorTitle) editorTitle.textContent = name;

            if (editorSubtitle) {
                editorSubtitle.textContent = isLocked(id)
                    ? 'Penilaian peserta didik ini telah ditetapkan dan dikunci.'
                    : 'Pilih satu predikat pada setiap indikator dan tentukan predikat akhir.';
            }

            if (editorCounter) {
                editorCounter.textContent =
                    `${String(index + 1).padStart(2, '0')} / ${String(total).padStart(2, '0')}`;
            }

            if (navPosition) {
                navPosition.textContent = `${index + 1} / ${total}`;
            }

            if (previousButton) previousButton.disabled = index <= 0;
            if (nextButton) nextButton.disabled = index >= total - 1;
        }

        function moveStudent(direction) {
            const index = studentItems.findIndex(
                item => item.dataset.studentTarget === activeId
            );

            const nextIndex = index + direction;

            if (nextIndex < 0 || nextIndex >= total) return;

            activateStudent(
                studentItems[nextIndex].dataset.studentTarget
            );
        }

        // Pilih predikat melalui tombol.
        root.addEventListener('click', function (event) {
            const button = event.target.closest('[data-predicate-choice]');

            if (!button || !root.contains(button)) return;

            const group = button.closest('[data-predicate-group]');
            if (!group) return;

            const hiddenInput = group.querySelector('[data-pke-value]');
            if (!hiddenInput) return;

            hiddenInput.value = button.dataset.value || '';

            group.querySelectorAll('[data-predicate-choice]').forEach(option => {
                const selected = option === button;

                option.classList.toggle('is-selected', selected);
                option.setAttribute(
                    'aria-pressed',
                    selected ? 'true' : 'false'
                );
            });

            group.classList.remove('is-invalid');

            const studentId = hiddenInput.dataset.studentField;

            updateStudentStatus(studentId);
            updateProgress();
        });

        studentItems.forEach(item => {
            item.addEventListener('click', function () {
                activateStudent(this.dataset.studentTarget);
            });
        });

        previousButton?.addEventListener('click', () => moveStudent(-1));
        nextButton?.addEventListener('click', () => moveStudent(1));

        // Pencarian anggota.
        searchInput?.addEventListener('input', function () {
            const keyword = this.value
                .trim()
                .toLocaleLowerCase('id');

            studentItems.forEach(item => {
                const name = (
                    item.dataset.studentName || ''
                ).toLocaleLowerCase('id');

                item.hidden = !name.includes(keyword);
            });

            const visible = studentItems.filter(item => !item.hidden);

            if (searchEmpty) {
                searchEmpty.hidden = visible.length > 0;
            }

            const activeItem = itemById.get(activeId);

            if (activeItem?.hidden && visible.length) {
                activateStudent(visible[0].dataset.studentTarget);
            }
        });

        // Shortcut "/" untuk membuka pencarian.
        root.addEventListener('keydown', function (event) {
            if (
                event.key === '/' &&
                !['INPUT', 'TEXTAREA', 'SELECT'].includes(
                    document.activeElement?.tagName
                )
            ) {
                event.preventDefault();
                searchInput?.focus();
            }
        });

        // Simpan penilaian secara bertahap.
        form.addEventListener('submit', function (event) {

            const jumlahSiap = studentItems.filter(item => {
                return getStudentState(
                    item.dataset.studentTarget
                ) === 'siap';
            }).length;

            const jumlahDraft = studentItems.filter(item => {
                return getStudentState(
                    item.dataset.studentTarget
                ) === 'draft';
            }).length;

            const jumlahBelum = studentItems.filter(item => {
                return getStudentState(
                    item.dataset.studentTarget
                ) === 'belum';
            }).length;

            if (jumlahSiap === 0 && jumlahDraft === 0) {
                event.preventDefault();

                window.alert(
                    'Belum ada perubahan penilaian yang dapat disimpan.\n\n' +
                    'Silakan pilih predikat minimal pada satu siswa.'
                );

                return;
            }

            let pesan =
                'Apakah Anda yakin ingin menyimpan penilaian ini?\n\n';

            pesan += `${jumlahSiap} siswa siap ditetapkan.\n`;
            pesan += `${jumlahDraft} siswa disimpan sebagai draf.\n`;
            pesan += `${jumlahBelum} siswa tetap belum diisi.\n\n`;

            pesan +=
                'Siswa yang sudah lengkap akan langsung ditetapkan dan dikunci. ' +
                'Siswa yang belum lengkap masih dapat dilanjutkan nanti.';

            const confirmed = window.confirm(pesan);

            if (!confirmed) {
                event.preventDefault();
                return;
            }

            if (submitButton) {
                submitButton.disabled = true;
                submitButton.innerHTML =
                    '<i class="fas fa-spinner fa-spin"></i> Menyimpan Penilaian...';
            }

            // Jangan panggil form.submit() di sini.
            // Browser akan mengirim seluruh input form secara normal.
        });

        // Awali dari anggota pertama yang belum dikunci.
        const firstEditable = studentItems.find(
            item => item.dataset.locked !== 'true'
        );

        activateStudent(
            (firstEditable || studentItems[0]).dataset.studentTarget
        );

        updateProgress();
    }

    if (document.readyState === 'loading') {
        document.addEventListener(
            'DOMContentLoaded',
            initPenilaianEkskul,
            { once: true }
        );
    } else {
        initPenilaianEkskul();
    }

    document.addEventListener(
        'spa:page-loaded',
        initPenilaianEkskul
    );
})();
