(function () {
  'use strict';

  function getCookie(name) {
    var cookieValue = null;
    if (document.cookie && document.cookie !== '') {
      var cookies = document.cookie.split(';');
      for (var i = 0; i < cookies.length; i++) {
        var cookie = cookies[i].trim();
        if (cookie.substring(0, name.length + 1) === (name + '=')) {
          cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
          break;
        }
      }
    }
    return cookieValue;
  }
  var csrftoken = getCookie('csrftoken');

  function openModal() {
    var modal = document.getElementById('question-modal');
    if (!modal) return;
    modal.classList.remove('hidden');
    modal.classList.add('flex');
  }
  function closeModal() {
    var modal = document.getElementById('question-modal');
    if (!modal) return;
    modal.classList.add('hidden');
    modal.classList.remove('flex');
  }

  document.querySelectorAll('.js-modal-close').forEach(function (btn) {
    btn.addEventListener('click', closeModal);
  });
  var modal = document.getElementById('question-modal');
  if (modal) {
    modal.addEventListener('click', function (e) {
      if (e.target === modal) closeModal();
    });
  }

  document.querySelectorAll('button[data-action="create"]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var form = document.getElementById('question-form');
      if (!form) return;
      form.reset();
      form.dataset.mode = 'create';
      form.dataset.id = '';
      document.getElementById('question-modal-title').textContent = 'Tambah Pertanyaan';
      document.getElementById('question-modal-submit').querySelector('span').textContent = 'Tambah Pertanyaan';
      // Hide section new input if needed
      var judul = document.getElementById('question-judul');
      if (judul) judul.value = '';
      updateCriterionUI();
      openModal();
    });
  });

  document.querySelectorAll('button[data-action="edit"]').forEach(function (btn) {
    btn.addEventListener('click', function (e) {
      e.stopPropagation();
      var id = btn.getAttribute('data-question-id');
      var row = document.querySelector('tr[data-question-id="' + id + '"]');
      var form = document.getElementById('question-form');
      if (!form) return;
      form.dataset.mode = 'edit';
      form.dataset.id = id;
      document.getElementById('question-modal-title').textContent = 'Edit Pertanyaan';
      document.getElementById('question-modal-submit').querySelector('span').textContent = 'Simpan Perubahan';
      // Try to fill from row data attributes if available
      if (row) {
        // section
        var sectionCode = row.getAttribute('data-section-code') || '';
        var sectionSel = document.getElementById('question-section');
        if (sectionSel) sectionSel.value = sectionCode;
        // type
        var type = row.getAttribute('data-type') || '';
        var typeSel = document.getElementById('question-type');
        if (typeSel) typeSel.value = type;
        // factor
        var factor = row.getAttribute('data-factor-key') || row.getAttribute('data-faktor') || '';
        var factorSel = document.getElementById('question-factor');
        if (factorSel) factorSel.value = factor;
        // criterion
        var crit = row.getAttribute('data-criterion-type') || 'benefit';
        var critSel = document.getElementById('question-criterion');
        if (critSel) critSel.value = crit;
        // teks
        var teks = row.querySelector('.line-clamp-2');
        var teksInput = document.getElementById('question-teks');
        if (teksInput && teks) teksInput.value = teks.textContent.trim();
      }
      updateCriterionUI();
      openModal();
    });
  });

  document.querySelectorAll('tr[data-question-id]').forEach(function (tr) {
    tr.addEventListener('click', function (e) {
      if (e.target.closest('button')) return;
      var editBtn = tr.querySelector('button[data-action="edit"]');
      if (editBtn) editBtn.click();
    });
  });

  document.querySelectorAll('button[data-action="delete"]').forEach(function (btn) {
    btn.addEventListener('click', function (e) {
      e.stopPropagation();
      if (!confirm('Hapus pertanyaan ini?')) return;
      var id = btn.getAttribute('data-question-id');
      fetch('/api/v1/core/questions/' + id + '/', {
        method: 'DELETE',
        headers: { 'X-CSRFToken': csrftoken },
        credentials: 'same-origin'
      }).then(function (r) {
        if (r.ok || r.status === 204) { window.location.reload(); }
        else { alert('Gagal menghapus'); }
      }).catch(function () { alert('Gagal menghapus'); });
    });
  });

  // Toggle criterion
  document.querySelectorAll('button[data-action="toggle-criterion"]').forEach(function (btn) {
    btn.addEventListener('click', function (e) {
      e.stopPropagation();
      var factorKey = btn.getAttribute('data-factor-key');
      if (!factorKey) return;
      var current = btn.getAttribute('aria-checked') === 'true' ? 'cost' : 'benefit';
      var next = current === 'cost' ? 'benefit' : 'cost';
      btn.disabled = true;
      fetch('/api/v1/core/factors/' + factorKey + '/', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrftoken },
        body: JSON.stringify({ criterion_type: next }),
        credentials: 'same-origin'
      }).then(function (r) {
        return r.json().then(function (j) { return { ok: r.ok, data: j }; });
      }).then(function (res) {
        if (!res.ok) { alert(res.data.detail || 'Gagal mengubah kriteria'); return; }
        // Update all buttons with same factor
        document.querySelectorAll('button[data-action="toggle-criterion"][data-factor-key="' + factorKey + '"]').forEach(function (b) {
          b.setAttribute('aria-checked', next === 'cost' ? 'true' : 'false');
          if (next === 'cost') {
            b.classList.remove('bg-brand-100', 'ring-1', 'ring-brand-300');
            b.classList.add('bg-brand-700');
            b.querySelector('span').classList.remove('translate-x-0.5');
            b.querySelector('span').classList.add('translate-x-5');
          } else {
            b.classList.remove('bg-brand-700');
            b.classList.add('bg-brand-100', 'ring-1', 'ring-brand-300');
            b.querySelector('span').classList.remove('translate-x-5');
            b.querySelector('span').classList.add('translate-x-0.5');
          }
          var p = b.parentElement.querySelector('p');
          if (p) { p.textContent = next === 'cost' ? 'Cost' : 'Benefit'; p.classList.toggle('text-brand-700', next === 'cost'); p.classList.toggle('text-brand-900/70', next === 'benefit'); }
        });
        // Update rows
        document.querySelectorAll('tr[data-factor-key="' + factorKey + '"]').forEach(function (tr) {
          tr.setAttribute('data-criterion-type', next);
        });
      }).catch(function () { alert('Gagal mengubah kriteria'); })
        .finally(function () { btn.disabled = false; });
    });
  });

  function updateCriterionUI() {
    var typeSel = document.getElementById('question-type');
    var critSel = document.getElementById('question-criterion');
    var hint = document.getElementById('question-criterion-hint');
    if (!typeSel) return;
    if (typeSel.value === 'symptom') {
      if (critSel) { critSel.disabled = true; critSel.value = 'benefit'; }
      if (hint) hint.textContent = 'Tidak berlaku (gejala)';
    } else {
      if (critSel) { critSel.disabled = false; }
      if (hint) hint.textContent = 'Berlaku untuk faktor';
    }
  }
  var typeSel2 = document.getElementById('question-type');
  if (typeSel2) {
    typeSel2.addEventListener('change', updateCriterionUI);
  }
  updateCriterionUI();

  // Form submit
  var form = document.getElementById('question-form');
  if (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var mode = form.dataset.mode || 'create';
      var id = form.dataset.id || '';
      var payload = {};
      var formData = new FormData(form);
      formData.forEach(function (value, key) {
        payload[key] = value;
      });
      // Map fields
      var body = {
        teks: payload.teks || payload.text,
        text: payload.teks || payload.text,
        section_code: payload.section_code || payload.section,
        question_type: payload.question_type || payload.tipe,
        tipe: payload.question_type || payload.tipe,
        factor_key: payload.factor_key || payload.faktor,
        faktor: payload.factor_key || payload.faktor,
        criterion_type: payload.criterion_type,
        catatan: payload.catatan || payload.hint || '',
        hint: payload.catatan || payload.hint || '',
        judul: payload.judul || ''
      };
      // Build options from form
      var options = [];
      ['A','B','C','D'].forEach(function (kode) {
        var label = form.querySelector('input[name="label_' + kode + '"]');
        var bobot = form.querySelector('input[name="bobot_' + kode + '"]');
        options.push({
          kode: kode,
          label: label ? label.value : '',
          bobot: bobot ? bobot.value : 0
        });
      });
      body.opsi = options;

      var url = form.dataset.submitUrl || '/api/v1/core/questions/';
      var method = 'POST';
      if (mode === 'edit' && id) {
        url = '/api/v1/core/questions/' + id + '/';
        method = 'PATCH';
      }
      var submitBtn = document.getElementById('question-modal-submit');
      if (submitBtn) submitBtn.disabled = true;
      fetch(url, {
        method: method,
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrftoken },
        body: JSON.stringify(body),
        credentials: 'same-origin'
      }).then(function (r) {
        return r.json().then(function (j) { return { ok: r.ok, data: j }; });
      }).then(function (res) {
        if (!res.ok) {
          alert(res.data.detail || 'Gagal menyimpan');
          return;
        }
        window.location.reload();
      }).catch(function () { alert('Gagal menyimpan'); })
        .finally(function () { if (submitBtn) submitBtn.disabled = false; });
    });
  }
})();
