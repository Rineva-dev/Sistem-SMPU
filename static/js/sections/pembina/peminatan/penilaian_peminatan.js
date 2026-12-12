
(function () {
    "use strict";

    function initPenilaianPeminatan() {
        const root = document.getElementById("pkePage");
        if (!root || root.dataset.initialized === "true") return;

        root.dataset.initialized = "true";

        const form = root.querySelector("#formPenilaianPeminatan");
        if (!form) return;

        const studentButtons = Array.from(
            root.querySelectorAll("[data-student-target]")
        );

        const studentForms = Array.from(
            root.querySelectorAll("[data-student-form]")
        );

        const searchInput = root.querySelector("#pkeStudentSearch");
        const searchEmpty = root.querySelector("#pkeSearchEmpty");

        const previousButton = root.querySelector("#pkePrevious");
        const nextButton = root.querySelector("#pkeNext");

        const editorTitle = root.querySelector("#pkeEditorTitle");
        const editorSubtitle = root.querySelector("#pkeEditorSubtitle");
        const editorCounter = root.querySelector("#pkeEditorCounter");
        const navPosition = root.querySelector("#pkeNavPosition");

        const progressText = root.querySelector("#pkeProgressText");
        const progressPercent = root.querySelector("#pkeProgressPercent");
        const progressBar = root.querySelector("#pkeProgressBar");
        const pendingCount = root.querySelector("#pkePendingCount");

        const submitButton = root.querySelector("#btnTetapkanPenilaian");

        let activeIndex = Math.max(
            0,
            studentButtons.findIndex(button =>
                button.classList.contains("is-active")
            )
        );

        const total = studentForms.length;

        function getFormById(id) {
            return studentForms.find(item =>
                item.dataset.studentForm === String(id)
            );
        }

        function getButtonById(id) {
            return studentButtons.find(item =>
                item.dataset.studentTarget === String(id)
            );
        }

        function isLocked(studentForm) {
            return studentForm?.querySelector(
                '[data-student-field][name^="predikat_akhir_"]'
            )?.closest("[data-student-form]")?.querySelector(
                ".pke-locked-badge"
            ) !== null;
        }

        function isStudentComplete(studentForm) {
            if (!studentForm) return false;

            if (studentForm.querySelector(".pke-locked-badge")) {
                return true;
            }

            const groups = Array.from(
                studentForm.querySelectorAll("[data-predicate-group]")
            );

            const values = groups.map(group =>
                group.querySelector("[data-pke-value]")
            ).filter(Boolean);

            const predikatAkhir = studentForm.querySelector(
                '[data-pke-value][name^="predikat_akhir_"]'
            );

            return (
                groups.length > 0 &&
                values.length === groups.length &&
                values.every(field => field.value.trim() !== "") &&
                Boolean(predikatAkhir && predikatAkhir.value.trim() !== "")
            );
        }

        function updateCompletion(studentForm) {
            const id = studentForm.dataset.studentForm;
            const button = getButtonById(id);
            const completion = studentForm.querySelector(
                "[data-completion]"
            );
            const status = button?.querySelector(".pke-student-status");

            const complete = isStudentComplete(studentForm);

            if (completion) {
                completion.textContent = complete
                    ? "Lengkap"
                    : "Belum lengkap";

                completion.classList.toggle("is-complete", complete);
            }

            if (status) {
                status.classList.toggle("is-complete", complete);
                status.innerHTML = complete
                    ? '<i class="fas fa-check-circle"></i> Lengkap'
                    : '<i class="far fa-circle"></i> Belum Lengkap';
            }
        }

        function updateProgress() {
            const completed = studentForms.filter(
                isStudentComplete
            ).length;

            const percentage = total
                ? Math.round((completed / total) * 100)
                : 0;

            if (progressText) {
                progressText.textContent =
                    `${completed} dari ${total} anggota lengkap`;
            }

            if (progressPercent) {
                progressPercent.textContent = `${percentage}%`;
            }

            if (progressBar) {
                progressBar.style.width = `${percentage}%`;
            }

            if (pendingCount) {
                pendingCount.textContent = Math.max(
                    0,
                    total - completed
                );
            }

            studentForms.forEach(updateCompletion);
        }

        function updateDescriptionCounter(studentForm) {
            const textarea = studentForm.querySelector(
                "[data-description-input]"
            );

            const counter = studentForm.querySelector(
                "[data-description-counter]"
            );

            if (!textarea || !counter) return;

            counter.textContent =
                `${textarea.value.length} / ${textarea.maxLength || 1000}`;
        }

        function showStudent(index) {
            if (!studentForms.length) return;

            activeIndex = Math.max(
                0,
                Math.min(index, studentForms.length - 1)
            );

            const activeForm = studentForms[activeIndex];
            const activeId = activeForm.dataset.studentForm;
            const activeButton = getButtonById(activeId);

            studentForms.forEach(item => {
                item.hidden = item !== activeForm;
            });

            studentButtons.forEach(button => {
                const selected =
                    button.dataset.studentTarget === activeId;

                button.classList.toggle("is-active", selected);

                if (selected) {
                    button.setAttribute("aria-current", "true");
                } else {
                    button.removeAttribute("aria-current");
                }
            });

            if (editorTitle) {
                editorTitle.textContent =
                    activeButton?.dataset.studentName || "Peserta Didik";
            }

            const locked = Boolean(
                activeForm.querySelector(".pke-locked-badge")
            );

            if (editorSubtitle) {
                editorSubtitle.textContent = locked
                    ? "Penilaian peserta didik ini telah disahkan dan dikunci."
                    : "Lengkapi seluruh indikator dan tentukan predikat akhir.";
            }

            const position = `${String(activeIndex + 1).padStart(2, "0")} / ${String(total).padStart(2, "0")}`;

            if (editorCounter) editorCounter.textContent = position;

            if (navPosition) {
                navPosition.textContent = `${activeIndex + 1} / ${total}`;
            }

            if (previousButton) {
                previousButton.disabled = activeIndex === 0;
            }

            if (nextButton) {
                nextButton.disabled = activeIndex === total - 1;
            }

            updateDescriptionCounter(activeForm);

            if (activeButton) {
                activeButton.scrollIntoView({
                    block: "nearest",
                    behavior: "smooth"
                });
            }
        }

        // Pilih peserta didik
        studentButtons.forEach(button => {
            button.addEventListener("click", function () {
                const index = studentForms.findIndex(item =>
                    item.dataset.studentForm ===
                    button.dataset.studentTarget
                );

                if (index >= 0) showStudent(index);
            });
        });

        // Navigasi peserta
        previousButton?.addEventListener("click", function () {
            showStudent(activeIndex - 1);
        });

        nextButton?.addEventListener("click", function () {
            showStudent(activeIndex + 1);
        });

        // Pencarian peserta
        searchInput?.addEventListener("input", function () {
            const keyword = this.value.trim().toLocaleLowerCase("id");
            let visible = 0;

            studentButtons.forEach(button => {
                const name = (
                    button.dataset.studentName || ""
                ).toLocaleLowerCase("id");

                const match = name.includes(keyword);

                button.hidden = !match;

                if (match) visible++;
            });

            if (searchEmpty) {
                searchEmpty.hidden = visible !== 0;
            }
        });

        // Pintasan "/" untuk pencarian
        root.addEventListener("keydown", function (event) {
            if (
                event.key === "/" &&
                !["INPUT", "TEXTAREA", "SELECT"].includes(
                    document.activeElement.tagName
                )
            ) {
                event.preventDefault();
                searchInput?.focus();
            }
        });

        // Pilihan predikat indikator dan predikat akhir
        root.querySelectorAll("[data-predicate-group]").forEach(group => {
            const hiddenInput = group.querySelector("[data-pke-value]");
            const choices = group.querySelectorAll(
                "[data-predicate-choice]"
            );

            choices.forEach(choice => {
                choice.addEventListener("click", function () {
                    if (choice.disabled || !hiddenInput) return;

                    hiddenInput.value = choice.dataset.value || "";

                    choices.forEach(item => {
                        const selected = item === choice;

                        item.classList.toggle("is-selected", selected);
                        item.setAttribute(
                            "aria-pressed",
                            selected ? "true" : "false"
                        );
                    });

                    group.classList.remove("is-invalid");

                    const studentForm = choice.closest(
                        "[data-student-form]"
                    );

                    if (studentForm) {
                        updateCompletion(studentForm);
                        updateProgress();
                    }
                });
            });
        });

        // Deskripsi dan penghitung karakter
        studentForms.forEach(studentForm => {
            const textarea = studentForm.querySelector(
                "[data-description-input]"
            );

            if (!textarea) return;

            updateDescriptionCounter(studentForm);

            textarea.addEventListener("input", function () {
                updateDescriptionCounter(studentForm);
                updateCompletion(studentForm);
                updateProgress();
            });
        });

        // Validasi seluruh anggota yang belum disahkan
        form.addEventListener("submit", function (event) {
            let firstInvalid = null;

            studentForms.forEach(studentForm => {
                if (studentForm.querySelector(".pke-locked-badge")) {
                    return;
                }

                studentForm.querySelectorAll(
                    "[data-predicate-group]"
                ).forEach(group => {
                    const hiddenInput = group.querySelector(
                        "[data-pke-value]"
                    );

                    if (!hiddenInput || !hiddenInput.value.trim()) {
                        group.classList.add("is-invalid");
                        firstInvalid ||= group;
                    } else {
                        group.classList.remove("is-invalid");
                    }
                });

            });

            if (firstInvalid) {
                event.preventDefault();

                const owner = firstInvalid.closest(
                    "[data-student-form]"
                );

                const index = studentForms.indexOf(owner);

                if (index >= 0) showStudent(index);

                firstInvalid.scrollIntoView({
                    behavior: "smooth",
                    block: "center"
                });

                firstInvalid.focus?.();

                alert(
                    "Pastikan seluruh indikator dan predikat akhir peserta yang belum disahkan sudah diisi."
                );

                return;
            }

            if (submitButton) {
                submitButton.disabled = true;
                submitButton.innerHTML =
                    '<i class="fas fa-spinner fa-spin"></i> Menyimpan Penilaian...';
            }
        });

        updateProgress();

        studentForms.forEach(updateDescriptionCounter);

        showStudent(activeIndex);
    }

    // Dukungan halaman biasa dan navigasi SPA
    if (document.readyState === "loading") {
        document.addEventListener(
            "DOMContentLoaded",
            initPenilaianPeminatan,
            { once: true }
        );
    } else {
        initPenilaianPeminatan();
    }

    document.addEventListener(
        "spa:page-loaded",
        initPenilaianPeminatan
    );
})();
