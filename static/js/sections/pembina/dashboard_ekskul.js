
(() => {
    'use strict';

    // Hindari pemasangan listener global berulang.
    if (window.smpuPembinaEkskulDashboardReady) {
        return;
    }

    window.smpuPembinaEkskulDashboardReady = true;

    function initPembinaEkskulDashboard() {
        const root = document.getElementById('pembinaDashboard');

        if (!root || root.dataset.initialized === 'true') {
            return;
        }

        root.dataset.initialized = 'true';

        const prefersReducedMotion = window.matchMedia(
            '(prefers-reduced-motion: reduce)'
        ).matches;

        // =================================================
        // PENCARIAN DAN FILTER PROGRAM
        // =================================================

        const searchInput = root.querySelector('#pdbProgramSearch');
        const filterButtons = root.querySelectorAll('[data-filter]');
        const programCards = root.querySelectorAll('.pdb-program-card');
        const emptyState = root.querySelector('#pdbSearchEmpty');

        let activeFilter = 'all';
        let searchKeyword = '';

        function normalizeText(value) {
            return String(value || '')
                .toLocaleLowerCase('id')
                .normalize('NFD')
                .replace(/[\u0300-\u036f]/g, '')
                .trim();
        }

        function filterPrograms() {
            let visibleCount = 0;

            programCards.forEach(card => {
                const category = card.dataset.category || '';
                const name = normalizeText(card.dataset.name);

                const matchesCategory =
                    activeFilter === 'all' ||
                    category === activeFilter;

                const matchesSearch =
                    name.includes(searchKeyword);

                const visible = matchesCategory && matchesSearch;

                card.hidden = !visible;

                if (visible) {
                    visibleCount++;
                }
            });

            if (emptyState) {
                emptyState.hidden = visibleCount > 0;
            }
        }

        if (searchInput) {
            searchInput.addEventListener('input', event => {
                searchKeyword = normalizeText(event.target.value);
                filterPrograms();
            });
        }

        filterButtons.forEach(button => {
            button.addEventListener('click', () => {
                activeFilter = button.dataset.filter || 'all';

                filterButtons.forEach(item => {
                    const isActive = item === button;

                    item.classList.toggle('active', isActive);
                    item.setAttribute(
                        'aria-pressed',
                        isActive ? 'true' : 'false'
                    );
                });

                filterPrograms();
            });
        });

        // =================================================
        // ANIMASI ANGKA STATISTIK
        // =================================================

        function animateCounter(element) {
            if (prefersReducedMotion) return;

            const target = Number(element.dataset.count);

            if (!Number.isFinite(target) || target <= 0) return;

            const duration = 850;
            const startTime = performance.now();

            function update(currentTime) {
                const progress = Math.min(
                    (currentTime - startTime) / duration,
                    1
                );

                // Ease out cubic.
                const eased = 1 - Math.pow(1 - progress, 3);

                element.textContent = Math.round(target * eased)
                    .toLocaleString('id-ID');

                if (progress < 1) {
                    requestAnimationFrame(update);
                } else {
                    element.textContent = target.toLocaleString('id-ID');
                }
            }

            requestAnimationFrame(update);
        }

        root.querySelectorAll('.pdb-stat-number[data-count]')
            .forEach(animateCounter);

        // =================================================
        // ANIMASI PROGRESS KEHADIRAN
        // =================================================

        root.querySelectorAll('.pdb-attendance-track span')
            .forEach(bar => {
                const target = Math.min(
                    100,
                    Math.max(0, Number(bar.dataset.progress) || 0)
                );

                if (prefersReducedMotion) {
                    bar.style.width = `${target}%`;
                    return;
                }

                bar.style.width = '0%';

                requestAnimationFrame(() => {
                    requestAnimationFrame(() => {
                        bar.style.width = `${target}%`;
                    });
                });
            });

        // =================================================
        // ANIMASI KARTU
        // =================================================

        const cards = root.querySelectorAll(
            '.pdb-stat-card, ' +
            '.pdb-program-card, ' +
            '.pdb-attendance-card, ' +
            '.pdb-assessment-card'
        );

        cards.forEach((card, index) => {
            card.style.setProperty(
                '--pdb-animation-delay',
                `${Math.min(index * 55, 440)}ms`
            );

            if (!prefersReducedMotion) {
                card.classList.add('pdb-animate-in');
            }
        });

        // =================================================
        // AKSESIBILITAS FILTER
        // =================================================

        filterButtons.forEach(button => {
            if (!button.hasAttribute('aria-pressed')) {
                button.setAttribute(
                    'aria-pressed',
                    button.classList.contains('active') ? 'true' : 'false'
                );
            }
        });
    }

    // =====================================================
    // INITIAL LOAD
    // =====================================================

    if (document.readyState === 'loading') {
        document.addEventListener(
            'DOMContentLoaded',
            initPembinaEkskulDashboard,
            { once: true }
        );
    } else {
        initPembinaEkskulDashboard();
    }

    // =====================================================
    // SPA NAVIGATION
    // =====================================================

    document.addEventListener(
        'spa:page-loaded',
        initPembinaEkskulDashboard
    );

})();
