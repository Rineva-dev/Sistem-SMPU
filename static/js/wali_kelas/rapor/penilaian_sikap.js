(function () {
    'use strict';

    // ==========================================
    // PAGE INITIALIZATION — SPA SUPPORT
    // ==========================================

    function initPenilaianSikapPage() {

        const page = document.getElementById(
            'penilaianSikapPage'
        );

        if (!page) return;

        // Cegah inisialisasi ganda pada elemen halaman yang sama.
        if (page.dataset.initialized === 'true') return;

        page.dataset.initialized = 'true';

    const initialData = JSON.parse(
        document.getElementById('psInitialData')?.textContent || '{}'
    );

    const config = JSON.parse(
        document.getElementById('psIndicatorData')?.textContent || '{}'
    );

    const students = [...document.querySelectorAll('.ps-student-item')];
    if (!students.length) return;

    const saveUrl = page.dataset.simpanUrl;
    const reopenUrl = page.dataset.bukaUrl;
    const $ = (id) => document.getElementById(id);

    const kategori = config.predikat || {};

    // Urutan predikat berdasarkan tingkat perkembangan.
    const URUTAN_PREDIKAT = ['MB', 'SB', 'BSH', 'SAB'];

    const daftarKategori = URUTAN_PREDIKAT
        .filter((kode) =>
            Object.prototype.hasOwnProperty.call(kategori, kode)
        )
        .map((kode) => [kode, kategori[kode]]);

    const state = {};

    let currentId = students[0].dataset.studentId;
    let currentTab = 'spiritual';
    let locked = false;
    let dirty = false;

    const domainConfig = {
        spiritual: {
            indikator: config.spiritual || {},
            container: 'psIndicatorsSpiritual',
            conclusionContainer: 'psConclusionSpiritual',
            recommendation: 'psRecommendationSpiritual',
            note: 'psNoteSpiritual',
            description: 'psDescriptionSpiritual'
        },
        sosial: {
            indikator: config.sosial || {},
            container: 'psIndicatorsSosial',
            conclusionContainer: 'psConclusionSosial',
            recommendation: 'psRecommendationSosial',
            note: 'psNoteSosial',
            description: 'psDescriptionSosial'
        }
    };

    students.forEach((student) => {
        const id = student.dataset.studentId;
        const saved = initialData[id] || {};

        state[id] = {
            spiritual: saved.spiritual || {},
            sosial: saved.sosial || {},

            catatan_spiritual: saved.catatan_spiritual || '',
            catatan_sosial: saved.catatan_sosial || '',

            deskripsi_spiritual: saved.deskripsi_spiritual || '',
            deskripsi_sosial: saved.deskripsi_sosial || '',

            manual_deskripsi_spiritual: Boolean(saved.deskripsi_spiritual),
            manual_deskripsi_sosial: Boolean(saved.deskripsi_sosial),

            kesimpulan_spiritual: saved.kesimpulan_spiritual || '',
            kesimpulan_sosial: saved.kesimpulan_sosial || '',

            // Kesimpulan tersimpan diperlakukan sebagai pilihan Wali Kelas.
            manual_kesimpulan_spiritual: Boolean(saved.kesimpulan_spiritual),
            manual_kesimpulan_sosial: Boolean(saved.kesimpulan_sosial),

            status: saved.status || 'belum'
        };
    });

    function escapeHtml(value) {
        return String(value ?? '').replace(/[&<>"']/g, (char) => ({
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#039;'
        })[char]);
    }

    function getStudentName(id) {
        return students.find(
            (item) => item.dataset.studentId === String(id)
        )?.dataset.studentName || '';
    }

    function getDomainState(type) {
        return state[currentId][type];
    }

    function getRecommendation(type) {
        const indikator = getDomainState(type);
        const jumlah = {};

        Object.keys(kategori).forEach((kode) => {
            jumlah[kode] = 0;
        });

        Object.values(indikator).forEach((nilai) => {
            if (Object.prototype.hasOwnProperty.call(jumlah, nilai)) {
                jumlah[nilai]++;
            }
        });

        const total = Object.values(jumlah).reduce(
            (sum, value) => sum + value,
            0
        );

        if (!total) return null;

        const tertinggi = Math.max(...Object.values(jumlah));

        const kandidat = Object.entries(jumlah)
            .filter(([, value]) => value === tertinggi)
            .map(([kode]) => kode);

        return kandidat.length === 1 ? kandidat[0] : null;
    }

    function getRecommendationText(type) {
        const recommendation = getRecommendation(type);

        if (!recommendation) {
            const total = Object.keys(getDomainState(type)).length;

            return total
                ? 'Belum ada rekomendasi yang dominan'
                : 'Belum ada penilaian';
        }

        return `Rekomendasi: ${recommendation} — ${kategori[recommendation]}`;
    }

    function updateRecommendation(type) {
        const item = state[currentId];
        const recommendation = getRecommendation(type);

        const conclusionKey = `kesimpulan_${type}`;
        const manualKey = `manual_kesimpulan_${type}`;

        // Rekomendasi otomatis hanya mengisi kesimpulan
        // jika Wali Kelas belum memilihnya secara manual.
        if (!item[manualKey]) {
            item[conclusionKey] = recommendation || '';
        }

        const target = $(domainConfig[type].recommendation);

        if (target) {
            target.textContent = getRecommendationText(type);
            target.classList.toggle('is-tied', !recommendation);
        }

        renderConclusion(type);
    }

    function renderIndicators(type) {
        const target = $(domainConfig[type].container);
        const values = domainConfig[type].indikator;
        const selected = getDomainState(type);

        target.innerHTML = Object.entries(values).map(([key, label]) => `
            <div class="ps-indicator-row">
                <div class="ps-indicator-label">
                    <strong>${escapeHtml(label)}</strong>
                </div>

                <div class="ps-rating-options">
                    ${daftarKategori.map(([value, text]) => `
                        <label class="ps-rating-option">
                            <input
                                type="radio"
                                name="${type}_${key}"
                                value="${escapeHtml(value)}"
                                data-type="${type}"
                                data-key="${escapeHtml(key)}"
                                ${selected[key] === value ? 'checked' : ''}
                                ${locked ? 'disabled' : ''}
                            >
                            <span>
                                <strong>${escapeHtml(value)}</strong>
                                <small>${escapeHtml(text)}</small>
                            </span>
                        </label>
                    `).join('')}
                </div>
            </div>
        `).join('');
    }

    function renderConclusion(type) {
        const target = $(domainConfig[type].conclusionContainer);
        const item = state[currentId];
        const selected = item[`kesimpulan_${type}`] || '';

        target.innerHTML = daftarKategori.map(([value, text]) => `
            <label class="ps-conclusion-option">
                <input
                    type="radio"
                    name="kesimpulan_${type}"
                    value="${escapeHtml(value)}"
                    data-conclusion="${type}"
                    ${selected === value ? 'checked' : ''}
                    ${locked ? 'disabled' : ''}
                >
                <span class="ps-conclusion-code">${escapeHtml(value)}</span>
                <span class="ps-conclusion-label">${escapeHtml(text)}</span>
            </label>
        `).join('');
    }

    function updateSummary() {
        const finalized = Object.values(state).filter(
            (item) => item.status === 'ditetapkan'
        ).length;

        $('psTotalTetap').textContent = finalized;
        $('psTotalBelum').textContent = students.length - finalized;

        students.forEach((student) => {
            const item = state[student.dataset.studentId];

            const badge = student.querySelector(
                `[data-status-for="${student.dataset.studentId}"]`
            );

            if (!badge) return;

            badge.textContent =
                item.status === 'ditetapkan' ? 'Ditetapkan' :
                item.status === 'draf' ? 'Draf' : 'Belum';

            badge.classList.toggle(
                'is-final',
                item.status === 'ditetapkan'
            );

            badge.classList.toggle(
                'is-draft',
                item.status === 'draf'
            );
        });
    }

    function renderStudent() {
        const item = state[currentId];
        if (!item) return;

        $('psCurrentStudent').textContent = getStudentName(currentId);

        locked = item.status === 'ditetapkan';

        $('psCurrentStatus').textContent =
            locked ? 'Status: Sudah ditetapkan' :
            item.status === 'draf' ? 'Status: Draf' :
            'Status: Belum dinilai';

        $('psLockIndicator').innerHTML = locked
            ? '<i class="fas fa-lock"></i> Penilaian terkunci'
            : '<i class="fas fa-pen"></i> Mode pengisian';

        $('psSaveDraft').hidden = locked;
        $('psFinalize').hidden = locked;
        $('psReopen').hidden = !locked;

        $('psNoteSpiritual').value = item.catatan_spiritual;
        $('psNoteSosial').value = item.catatan_sosial;

        $('psDescriptionSpiritual').value = item.deskripsi_spiritual;
        $('psDescriptionSosial').value = item.deskripsi_sosial;

        [
            'psNoteSpiritual',
            'psNoteSosial',
            'psDescriptionSpiritual',
            'psDescriptionSosial'
        ].forEach((id) => {
            $(id).disabled = locked;
        });

        document.querySelectorAll('[data-generate]').forEach((button) => {
            button.disabled = locked;
        });

        renderIndicators('spiritual');
        renderIndicators('sosial');

        updateRecommendation('spiritual');
        updateRecommendation('sosial');

        refreshAutoDescription('spiritual');
        refreshAutoDescription('sosial');

        updateSummary();
        setDirty(false);
    }

    function setDirty(value) {
        dirty = value;

        $('psSaveInfo').textContent = value
            ? 'Ada perubahan yang belum disimpan'
            : 'Semua perubahan telah tersimpan';
    }

    function switchStudent(id) {
        if (dirty && !confirm(
            'Perubahan belum disimpan. Beralih peserta didik?'
        )) {
            return;
        }

        currentId = String(id);

        students.forEach((student) => {
            student.classList.toggle(
                'active',
                student.dataset.studentId === currentId
            );
        });

        renderStudent();
    }

    function switchTab(tab) {
        currentTab = tab;

        document.querySelectorAll('.ps-tabs button').forEach((button) => {
            button.classList.toggle(
                'active',
                button.dataset.tab === tab
            );
        });

        document.querySelectorAll('.ps-tab-content').forEach((section) => {
            section.classList.toggle(
                'active',
                section.id === `psTab-${tab}`
            );
        });
    }

    function buatDeskripsi(type) {
        const selected = getDomainState(type);
        const item = state[currentId];

        const konfigurasi = {
            spiritual: {
                nama: 'sikap spiritual',
                indikator: {
                    ketaatan_beribadah: 'ketaatan menjalankan ibadah sesuai agama dan kepercayaan',
                    berdoa: 'kebiasaan berdoa sebelum dan sesudah kegiatan',
                    bersyukur: 'pembiasaan bersyukur',
                    toleransi: 'sikap menghormati orang lain'
                }
            },
            sosial: {
                nama: 'sikap sosial',
                indikator: {
                    jujur: 'perilaku jujur',
                    disiplin: 'kedisiplinan',
                    tanggung_jawab: 'tanggung jawab dalam melaksanakan tugas',
                    peduli: 'kepedulian dan kesediaan membantu orang lain',
                    santun: 'kesantunan dalam berinteraksi',
                    percaya_diri: 'rasa percaya diri',
                    gotong_royong: 'kemampuan bekerja sama dan bergotong royong',
                    menghargai_perbedaan: 'sikap menghargai perbedaan'
                }
            }
        };

        const pengaturan = konfigurasi[type];

        if (!pengaturan) return '';

        const kelompok = {
            positif: [],
            pengembangan: []
        };

        Object.entries(pengaturan.indikator).forEach(([key, frasa]) => {
            const nilai = selected[key];

            if (nilai === 'SAB' || nilai === 'BSH') {
                kelompok.positif.push(frasa);
            } else if (nilai === 'SB' || nilai === 'MB') {
                kelompok.pengembangan.push(frasa);
            }
        });

        function gabung(daftar) {
            const data = daftar
                .map((item) => item.trim())
                .filter(Boolean);

            if (!data.length) return '';
            if (data.length === 1) return data[0];

            if (data.length === 2) {
                return `${data[0]} dan ${data[1]}`;
            }

            return `${data.slice(0, -1).join(', ')}, dan ${data[data.length - 1]}`;
        }

        const kesimpulan =
            item[`kesimpulan_${type}`] || getRecommendation(type);

        const namaAspek = pengaturan.nama;

        const pembuka = {
            SAB: `Peserta didik menunjukkan perkembangan ${namaAspek} yang sangat baik.`,
            BSH: `Peserta didik telah menunjukkan perkembangan ${namaAspek} sesuai harapan.`,
            SB: `Peserta didik sedang mengembangkan ${namaAspek} secara bertahap.`,
            MB: `Peserta didik mulai menunjukkan perkembangan ${namaAspek}.`
        };

        const kalimat = [];

        if (pembuka[kesimpulan]) {
            kalimat.push(pembuka[kesimpulan]);
        }

        const capaian = gabung(kelompok.positif);

        if (capaian) {
            kalimat.push(`Capaian positif terlihat pada ${capaian}.`);
        }

        const pengembangan = gabung(kelompok.pengembangan);

        if (pengembangan) {
            kalimat.push(
                `Sementara itu, ${pengembangan} masih perlu dikembangkan melalui pembiasaan dan pendampingan secara berkelanjutan.`
            );
        }

        let hasil = kalimat.join(' ');

        const catatan = (item[`catatan_${type}`] || '').trim();

        if (catatan) {
            let catatanRapi = catatan;

            if (hasil && /^[a-z]/.test(catatanRapi)) {
                catatanRapi =
                    catatanRapi.charAt(0).toUpperCase() +
                    catatanRapi.slice(1);
            }

            if (hasil && !/[.!?]$/.test(hasil)) {
                hasil += '.';
            }

            hasil = hasil
                ? `${hasil} ${catatanRapi}`
                : catatanRapi;
        }

        return hasil.trim();
    }

    function refreshAutoDescription(type) {
        const item = state[currentId];
        const manualKey = `manual_deskripsi_${type}`;

        // Jangan menimpa deskripsi yang sudah diedit manual.
        if (item[manualKey]) return;

        const hasil = buatDeskripsi(type);
        const descriptionId = domainConfig[type].description;

        item[`deskripsi_${type}`] = hasil;
        $(descriptionId).value = hasil;
    }

    function generateDescription(type) {
        if (locked) return;

        const hasil = buatDeskripsi(type);

        if (!hasil) {
            alert('Pilih kategori indikator terlebih dahulu.');
            return;
        }

        const descriptionId = domainConfig[type].description;

        $(descriptionId).value = hasil;
        state[currentId][`deskripsi_${type}`] = hasil;
        state[currentId][`manual_deskripsi_${type}`] = false;

        setDirty(true);
    }

    function collectPayload(aksi) {
        const item = state[currentId];

        return {
            siswa_id: Number(currentId),

            spiritual: item.spiritual,
            sosial: item.sosial,

            catatan_spiritual: $('psNoteSpiritual').value.trim(),
            catatan_sosial: $('psNoteSosial').value.trim(),

            deskripsi_spiritual: $('psDescriptionSpiritual').value.trim(),
            deskripsi_sosial: $('psDescriptionSosial').value.trim(),

            kesimpulan_spiritual: item.kesimpulan_spiritual,
            kesimpulan_sosial: item.kesimpulan_sosial,

            aksi
        };
    }

    async function save(aksi) {
        if (locked) return;

        const payload = collectPayload(aksi);

        if (aksi === 'tetapkan') {
            const lengkapSpiritual = Object.keys(config.spiritual).every(
                (key) => payload.spiritual[key]
            );

            const lengkapSosial = Object.keys(config.sosial).every(
                (key) => payload.sosial[key]
            );

            if (!lengkapSpiritual || !lengkapSosial) {
                alert(
                    'Lengkapi seluruh indikator Spiritual dan Sosial terlebih dahulu.'
                );
                return;
            }

            if (!payload.kesimpulan_spiritual || !payload.kesimpulan_sosial) {
                alert(
                    'Tentukan kesimpulan akhir Sikap Spiritual dan Sikap Sosial.'
                );
                return;
            }

            if (!payload.deskripsi_spiritual || !payload.deskripsi_sosial) {
                alert('Pastikan deskripsi kedua aspek sudah tersedia.');
                return;
            }

            if (!confirm(
                `Tetapkan penilaian sikap untuk ${getStudentName(currentId)}? Setelah ditetapkan, penilaian akan terkunci.`
            )) {
                return;
            }
        }

        const button = aksi === 'tetapkan'
            ? $('psFinalize')
            : $('psSaveDraft');

        button.disabled = true;

        try {
            const response = await fetch(saveUrl, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-Requested-With': 'XMLHttpRequest'
                },
                body: JSON.stringify(payload)
            });

            const result = await response.json();

            if (!response.ok || !result.success) {
                throw new Error(
                    result.message || 'Gagal menyimpan penilaian.'
                );
            }

            const item = state[currentId];

            item.catatan_spiritual = payload.catatan_spiritual;
            item.catatan_sosial = payload.catatan_sosial;

            item.deskripsi_spiritual =
                result.deskripsi_spiritual || payload.deskripsi_spiritual;

            item.deskripsi_sosial =
                result.deskripsi_sosial || payload.deskripsi_sosial;

            item.kesimpulan_spiritual =
                result.kesimpulan_spiritual || payload.kesimpulan_spiritual;

            item.kesimpulan_sosial =
                result.kesimpulan_sosial || payload.kesimpulan_sosial;

            item.status = result.status;

            renderStudent();
            alert(result.message);

        } catch (error) {
            alert(error.message);
        } finally {
            button.disabled = false;
        }
    }

    async function reopen() {
        if (!confirm(
            `Buka kembali penilaian ${getStudentName(currentId)}?`
        )) {
            return;
        }

        try {
            const response = await fetch(reopenUrl, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-Requested-With': 'XMLHttpRequest'
                },
                body: JSON.stringify({
                    siswa_id: Number(currentId)
                })
            });

            const result = await response.json();

            if (!response.ok || !result.success) {
                throw new Error(
                    result.message || 'Gagal membuka kembali penilaian.'
                );
            }

            state[currentId].status = 'draf';
            renderStudent();

            alert(result.message);

        } catch (error) {
            alert(error.message);
        }
    }

    // Pilih peserta didik
    $('psStudentList').addEventListener('click', (event) => {
        const button = event.target.closest('.ps-student-item');

        if (button) {
            switchStudent(button.dataset.studentId);
        }
    });

    // Cari peserta didik
    $('psSearchStudent').addEventListener('input', (event) => {
        const query = event.target.value.toLowerCase();

        students.forEach((student) => {
            student.hidden = !student.dataset.studentName
                .toLowerCase()
                .includes(query);
        });
    });

    // Tab Spiritual dan Sosial
    document.querySelector('.ps-tabs')?.addEventListener('click', (event) => {
        const button = event.target.closest('[data-tab]');

        if (button) {
            switchTab(button.dataset.tab);
        }
    });

    // Perubahan indikator
    page.addEventListener('change', (event) => {
        const input = event.target;

        if (locked) return;

        if (input.matches('[data-type][data-key]')) {
            const type = input.dataset.type;
            const key = input.dataset.key;

            state[currentId][type][key] = input.value;

            updateRecommendation(type);
            refreshAutoDescription(type);

            setDirty(true);
            return;
        }

        // Pilihan kesimpulan akhir
        if (input.matches('[data-conclusion]')) {
            const type = input.dataset.conclusion;

            state[currentId][`kesimpulan_${type}`] = input.value;
            state[currentId][`manual_kesimpulan_${type}`] = true;

            setDirty(true);
        }
    });

    // Catatan dan deskripsi manual
    [
        ['psNoteSpiritual', 'catatan_spiritual', 'spiritual'],
        ['psNoteSosial', 'catatan_sosial', 'sosial']
    ].forEach(([id, key, type]) => {
        $(id)?.addEventListener('input', (event) => {
            if (locked) return;

            state[currentId][key] = event.target.value;

            refreshAutoDescription(type);
            setDirty(true);
        });
    });

    [
        ['psDescriptionSpiritual', 'deskripsi_spiritual', 'spiritual'],
        ['psDescriptionSosial', 'deskripsi_sosial', 'sosial']
    ].forEach(([id, key, type]) => {
        $(id)?.addEventListener('input', (event) => {
            if (locked) return;

            state[currentId][key] = event.target.value;
            state[currentId][`manual_deskripsi_${type}`] =
                Boolean(event.target.value.trim());

            setDirty(true);
        });
    });

    // Perbarui deskripsi otomatis secara eksplisit
    page.querySelectorAll('[data-generate]').forEach((button) => {
        button.addEventListener('click', () => {
            generateDescription(button.dataset.generate);
        });
    });

    $('psSaveDraft')?.addEventListener('click', () => save('draf'));
    $('psFinalize')?.addEventListener('click', () => save('tetapkan'));
    $('psReopen')?.addEventListener('click', reopen);

    // Data lama yang memiliki isian indikator dianggap sebagai draf.
    students.forEach((student) => {
        const item = state[student.dataset.studentId];

        if (
            item.status === 'belum' &&
            (
                Object.keys(item.spiritual).length ||
                Object.keys(item.sosial).length
            )
        ) {
            item.status = 'draf';
        }
    });

        renderStudent();
    }

    // ==========================================
    // SPA PAGE LIFECYCLE
    // ==========================================

    // Pasang listener global hanya satu kali.
    if (!window.__psSpaLifecycleBound) {

        window.__psSpaLifecycleBound = true;

        // Halaman pertama kali dibuka.
        document.addEventListener(
            'DOMContentLoaded',
            initPenilaianSikapPage
        );

        // Halaman dibuka kembali melalui navigasi SPA.
        document.addEventListener(
            'spa:page-loaded',
            initPenilaianSikapPage
        );
    }

    // Antisipasi ketika file dimuat setelah DOMContentLoaded.
    if (document.readyState !== 'loading') {
        initPenilaianSikapPage();
    }

})();
