
(function () {
    'use strict';

    if (window.__editJurnalStudioController) return;
    window.__editJurnalStudioController = true;

    function initEditJurnalStudio() {
        const modal = document.getElementById('editJurnalModal');
        if (!modal || modal.dataset.initialized === 'true') return;

        modal.dataset.initialized = 'true';

        const form = modal.querySelector('#editJurnalForm');
        const jamMulai = modal.querySelector('#editJournalJamMulai');
        const jamSelesai = modal.querySelector('#editJournalJamSelesai');
        const durasi = modal.querySelector('#editJournalDuration');
        const timeError = modal.querySelector('#editJournalTimeError');

        const materi = modal.querySelector('#editJournalMateri');
        const materiCount = modal.querySelector('#editJournalMateriCount');

        const taskFields = modal.querySelector('#editJournalTaskFields');
        const taskRadios = modal.querySelectorAll('input[name="ada_tugas"]');

        const taskJudul = modal.querySelector('#editJournalTaskJudul');
        const taskJenis = modal.querySelector('#editJournalTaskJenis');
        const taskBentuk = modal.querySelector('#editJournalTaskBentuk');
        const taskDeskripsi = modal.querySelector('#editJournalTaskDeskripsi');

        const submitButton = modal.querySelector('#editJournalSubmit');

        function hitungDurasi() {
            if (!jamMulai || !jamSelesai || !durasi) return;

            if (!jamMulai.value || !jamSelesai.value) {
                durasi.textContent = '-';
                return;
            }

            const [jamAwal, menitAwal] = jamMulai.value.split(':').map(Number);
            const [jamAkhir, menitAkhir] = jamSelesai.value.split(':').map(Number);

            const awal = jamAwal * 60 + menitAwal;
            const akhir = jamAkhir * 60 + menitAkhir;
            const selisih = akhir - awal;

            if (selisih <= 0) {
                durasi.textContent = 'Tidak valid';
                if (timeError) timeError.hidden = false;
                return;
            }

            if (timeError) timeError.hidden = true;

            const jam = Math.floor(selisih / 60);
            const menit = selisih % 60;

            durasi.textContent =
                (jam ? jam + ' jam ' : '') +
                (menit ? menit + ' menit' : (jam ? '' : '0 menit'));
        }

        function hitungKarakter() {
            if (materi && materiCount) {
                materiCount.textContent = materi.value.length;
            }
        }

        function sinkronisasiTugas() {
            const pilihan = modal.querySelector(
                'input[name="ada_tugas"]:checked'
            );

            const adaTugas = pilihan && pilihan.value === 'ya';

            if (taskFields) {
                taskFields.hidden = !adaTugas;
            }

            [
                taskJudul,
                taskJenis,
                taskBentuk,
                taskDeskripsi
            ].forEach(function (field) {
                if (field) field.disabled = !adaTugas;
            });

            if (taskJudul) {
                taskJudul.required = !!adaTugas;
            }

            if (taskJenis) {
                taskJenis.required = !!adaTugas;
            }

            if (taskBentuk) {
                taskBentuk.required = !!adaTugas;
            }
        }

        jamMulai?.addEventListener('input', hitungDurasi);
        jamSelesai?.addEventListener('input', hitungDurasi);
        materi?.addEventListener('input', hitungKarakter);

        taskRadios.forEach(function (radio) {
            radio.addEventListener('change', sinkronisasiTugas);
        });

        form?.addEventListener('submit', function (event) {
            hitungDurasi();

            if (
                jamMulai?.value &&
                jamSelesai?.value &&
                jamSelesai.value <= jamMulai.value
            ) {
                event.preventDefault();

                if (timeError) {
                    timeError.hidden = false;
                    timeError.scrollIntoView({
                        behavior: 'smooth',
                        block: 'center'
                    });
                }

                return;
            }

            const pilihan = modal.querySelector(
                'input[name="ada_tugas"]:checked'
            );

            if (pilihan?.value === 'ya' && !taskJudul?.value.trim()) {
                event.preventDefault();
                taskJudul?.focus();
                taskJudul?.reportValidity();
                return;
            }

            if (submitButton) {
                submitButton.disabled = true;

                const label = submitButton.querySelector(
                    'span:not(.tjm-studio-submit-icon)'
                );

                if (label) label.textContent = 'Menyimpan...';
            }
        });

        hitungDurasi();
        hitungKarakter();
        sinkronisasiTugas();
    }

    document.addEventListener('DOMContentLoaded', initEditJurnalStudio);
    document.addEventListener('spa:page-loaded', initEditJurnalStudio);

    initEditJurnalStudio();
})();
