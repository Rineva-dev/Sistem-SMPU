
(function () {
    'use strict';

    function initPenilaianEkskul() {
        const root = document.getElementById('pkePage');

        if (!root || root.dataset.initialized === 'true') return;

        const form = root.querySelector('#formPenilaianEkskul');
        const studentItems = Array.from(root.querySelectorAll('[data-student-target]'));
        const studentForms = Array.from(root.querySelectorAll('[data-student-form]'));

        if (!form || !studentItems.length || !studentForms.length) return;

        root.dataset.initialized = 'true';

        const $ = selector => root.querySelector(selector);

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
                String(section.dataset.studentForm),
                section
            ])
        );

        const itemById = new Map(
            studentItems.map(item => [
                String(item.dataset.studentTarget),
                item
            ])
        );

        function getSection(studentId) {
            return formById.get(String(studentId));
        }

        function getItem(studentId) {
            return itemById.get(String(studentId));
        }

        function getFields(studentId) {
            const section = getSection(studentId);
            if (!section) return [];

            return Array.from(
                section.querySelectorAll('[data-pke-value]')
            );
        }

        function getDescriptionInput(studentId) {
            return getSection(studentId)
                ?.querySelector('[data-description-input]') || null;
        }

        function isPreviouslySet(studentId) {
            return getItem(studentId)?.dataset.locked === 'true';
        }

        function getFilledCount(studentId) {
            return getFields(studentId).filter(
                field => field.value.trim() !== ''
            ).length;
        }

        function isComplete(studentId) {
            const fields = getFields(studentId);

            return fields.length === 6 &&
                fields.every(field => field.value.trim() !== '');
        }

        function getStudentState(studentId) {
            const filled = getFilledCount(studentId);

            if (filled === 0) return 'belum';
            if (filled === 6) return 'siap';

            return 'draft';
        }

        function gabungkanKalimat(items) {
            if (items.length === 0) return '';
            if (items.length === 1) return items[0];
            if (items.length === 2) {
                return `${items[0]} serta ${items[1]}`;
            }

            return `${items.slice(0, -1).join(', ')}, serta ${items[items.length - 1]}`;
        }

        function generateDescription(studentId) {
            const section = getSection(studentId);
            if (!section) return '';

            const kelompok = {
                baik: [],
                berkembang: [],
                bimbingan: []
            };

            const frasa = {
                'Keaktifan': {
                    baik: 'aktif dan antusias dalam mengikuti kegiatan',
                    berkembang: 'keaktifan dan partisipasi dalam kegiatan',
                    bimbingan: 'keaktifan dan partisipasi dalam kegiatan'
                },
                'Kedisiplinan': {
                    baik: 'disiplin dan tertib dalam mengikuti kegiatan',
                    berkembang: 'kedisiplinan dan kepatuhan terhadap aturan',
                    bimbingan: 'kedisiplinan dan kepatuhan terhadap aturan'
                },
                'Tanggung Jawab': {
                    baik: 'bertanggung jawab dalam melaksanakan tugas',
                    berkembang: 'tanggung jawab dalam melaksanakan tugas',
                    bimbingan: 'tanggung jawab dalam melaksanakan tugas'
                },
                'Keterampilan': {
                    baik: 'terampil dalam melaksanakan kegiatan',
                    berkembang: 'keterampilan dalam melaksanakan kegiatan',
                    bimbingan: 'keterampilan dalam melaksanakan kegiatan'
                }
            };

            const groups = section.querySelectorAll('[data-predicate-group]');

            groups.forEach(group => {
                const label = (group.dataset.fieldLabel || '').trim();
                const input = group.querySelector('[data-pke-value]');

                if (!input || label === 'Predikat Akhir') return;
                if (label.toLowerCase() === 'kehadiran') return;

                const nilai = input.value.trim();
                const aspek = frasa[label];

                if (!aspek || !nilai) return;

                if (
                    nilai === 'Berkembang Sangat Baik' ||
                    nilai === 'Berkembang Sesuai Harapan'
                ) {
                    kelompok.baik.push(aspek.baik);
                } else if (nilai === 'Mulai Berkembang') {
                    kelompok.berkembang.push(aspek.berkembang);
                } else if (nilai === 'Perlu Bimbingan') {
                    kelompok.bimbingan.push(aspek.bimbingan);
                }
            });

            // Narasi hanya dibuat jika empat aspek non-kehadiran lengkap.
            const jumlahAspek =
                kelompok.baik.length +
                kelompok.berkembang.length +
                kelompok.bimbingan.length;

            if (jumlahAspek !== 4) return '';

            const kalimat = [];

            if (kelompok.baik.length) {
                kalimat.push(
                    `Peserta didik menunjukkan sikap ${gabungkanKalimat(kelompok.baik)}.`
                );
            }

            const perluDikembangkan = [
                ...kelompok.berkembang,
                ...kelompok.bimbingan
            ];

            if (perluDikembangkan.length) {
                kalimat.push(
                    `Aspek ${gabungkanKalimat(perluDikembangkan)} masih perlu dikembangkan melalui latihan dan pendampingan.`
                );
            }

            return kalimat.join(' ');
        }

        function updateDescriptionCounter(studentId) {
            const section = getSection(studentId);
            const input = getDescriptionInput(studentId);
            const counter = section?.querySelector('[data-description-counter]');

            if (input && counter) {
                counter.textContent = `${input.value.length} / 1000`;
            }
        }

        function updateDescriptionStatus(studentId, manual = false) {
            const section = getSection(studentId);
            const status = section?.querySelector('[data-description-status]');

            if (!status) return;

            if (manual) {
                status.innerHTML =
                    '<i class="fas fa-pen"></i> Deskripsi disunting Pembina';
            } else {
                status.innerHTML =
                    '<i class="fas fa-magic"></i> Deskripsi otomatis · Dapat disunting';
            }
        }

        function updateDescription(studentId) {
            const input = getDescriptionInput(studentId);

            if (!input || input.dataset.manualEdited === 'true') return;

            if (isComplete(studentId)) {
                const hasil = generateDescription(studentId);

                if (hasil) {
                    input.value = hasil;
                    updateDescriptionStatus(studentId);
                }
            } else {
                input.value = '';
                updateDescriptionStatus(studentId);
            }

            updateDescriptionCounter(studentId);
        }

        function updateStudentStatus(studentId) {
            const item = getItem(studentId);
            const section = getSection(studentId);

            if (!item || !section) return;

            const state = getStudentState(studentId);
            const filled = getFilledCount(studentId);
            const sebelumnyaDitetapkan = isPreviouslySet(studentId);

            const status = item.querySelector('.pke-student-status');
            const completion = section.querySelector('[data-completion]');

            if (status) {
                status.classList.remove('is-complete', 'is-partial');

                if (state === 'siap') {
                    status.innerHTML = sebelumnyaDitetapkan
                        ? '<i class="fas fa-check-circle"></i> Siap Diperbarui'
                        : '<i class="fas fa-check-circle"></i> Siap Ditetapkan';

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

                if (state === 'siap') {
                    completion.textContent = sebelumnyaDitetapkan
                        ? 'Lengkap · Siap diperbarui'
                        : 'Lengkap · Siap ditetapkan';

                    completion.classList.add('is-complete');

                } else if (state === 'draft') {
                    completion.textContent =
                        `${filled} dari 6 pilihan terisi · Belum lengkap`;

                    completion.classList.add('is-partial');

                } else {
                    completion.textContent =
                        'Belum ada pilihan predikat';
                }
            }
        }

        function updateProgress() {
            let completed = 0;
            let draft = 0;
            let empty = 0;

            studentItems.forEach(item => {
                const studentId = item.dataset.studentTarget;
                const state = getStudentState(studentId);

                if (state === 'siap') {
                    completed++;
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
                    `${completed} dari ${total} anggota lengkap`;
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

            root.dataset.completed = completed;
            root.dataset.draft = draft;
            root.dataset.empty = empty;
        }

        function activateStudent(studentId) {
            const id = String(studentId);
            const item = getItem(id);
            const section = getSection(id);

            if (!item || !section) return;

            activeId = id;

            studentItems.forEach(studentItem => {
                const active =
                    String(studentItem.dataset.studentTarget) === id;

                studentItem.classList.toggle('is-active', active);
                studentItem.setAttribute(
                    'aria-current',
                    active ? 'true' : 'false'
                );
            });

            studentForms.forEach(studentForm => {
                studentForm.hidden =
                    String(studentForm.dataset.studentForm) !== id;
            });

            const index = studentItems.indexOf(item);
            const name = item.dataset.studentName || 'Peserta Didik';

            if (editorTitle) {
                editorTitle.textContent = name;
            }

            if (editorSubtitle) {
                editorSubtitle.textContent = isPreviouslySet(id)
                    ? 'Penilaian ini sudah pernah ditetapkan. Anda tetap dapat mengubah dan menyimpan ulang seluruh nilainya.'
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
                item => String(item.dataset.studentTarget) === activeId
            );

            const nextIndex = index + direction;

            if (nextIndex < 0 || nextIndex >= total) return;

            activateStudent(
                studentItems[nextIndex].dataset.studentTarget
            );
        }

        // Pilihan predikat indikator dan predikat akhir.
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

            updateDescription(studentId);
            updateStudentStatus(studentId);
            updateProgress();
        });

        // Penyuntingan deskripsi manual.
        root.addEventListener('input', function (event) {
            const input = event.target.closest('[data-description-input]');

            if (!input || !root.contains(input)) return;

            input.dataset.manualEdited = 'true';

            const studentId = input.dataset.studentField;

            updateDescriptionStatus(studentId, true);
            updateDescriptionCounter(studentId);
        });

        // Navigasi daftar peserta.
        studentItems.forEach(item => {
            item.addEventListener('click', function () {
                activateStudent(this.dataset.studentTarget);
            });
        });

        previousButton?.addEventListener('click', () => moveStudent(-1));
        nextButton?.addEventListener('click', () => moveStudent(1));

        // Pencarian anggota.
        searchInput?.addEventListener('input', function () {
            const keyword = this.value.trim().toLocaleLowerCase('id');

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

            const activeItem = getItem(activeId);

            if (activeItem?.hidden && visible.length) {
                activateStudent(visible[0].dataset.studentTarget);
            }
        });

        // Shortcut "/" untuk pencarian.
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

        // Validasi dan konfirmasi penyimpanan.
        form.addEventListener('submit', function (event) {
            const jumlahSiap = studentItems.filter(item => {
                return getStudentState(item.dataset.studentTarget) === 'siap';
            }).length;

            const jumlahDraft = studentItems.filter(item => {
                return getStudentState(item.dataset.studentTarget) === 'draft';
            }).length;

            const jumlahBelum = studentItems.filter(item => {
                return getStudentState(item.dataset.studentTarget) === 'belum';
            }).length;

            if (jumlahSiap === 0 && jumlahDraft === 0) {
                event.preventDefault();

                window.alert(
                    'Belum ada perubahan penilaian yang dapat disimpan.\n\n' +
                    'Silakan isi atau perbarui minimal satu penilaian.'
                );

                return;
            }

            let pesan =
                'Apakah Anda yakin ingin menyimpan penilaian ini?\n\n';

            pesan += `${jumlahSiap} siswa memiliki penilaian lengkap.\n`;
            pesan += `${jumlahDraft} siswa memiliki penilaian sebagian.\n`;
            pesan += `${jumlahBelum} siswa belum memiliki penilaian.\n\n`;

            pesan +=
                'Penilaian yang sudah pernah ditetapkan dapat diperbarui. ' +
                'Perubahan akan menggantikan data penilaian sebelumnya.';

            if (!window.confirm(pesan)) {
                event.preventDefault();
                return;
            }

            if (submitButton) {
                submitButton.disabled = true;
                submitButton.innerHTML =
                    '<i class="fas fa-spinner fa-spin"></i> Menyimpan Penilaian...';
            }
        });

        // Inisialisasi tampilan.
        studentForms.forEach(section => {
            const studentId = section.dataset.studentForm;
            updateDescriptionCounter(studentId);
        });

        activateStudent(studentItems[0].dataset.studentTarget);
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

    document.addEventListener('spa:page-loaded', initPenilaianEkskul);
})();
