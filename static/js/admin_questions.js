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

  // Data lengkap pertanyaan (teks, section, faktor, kriteria, opsi) dipasang
  // oleh template lewat json_script. Tanpa ini modal edit hanya bisa menebak
  // isi form dari atribut baris tabel, yang tidak memuat semua field.
  var questionsById = {};
  var questionsDataEl = document.getElementById('questions-data');
  if (questionsDataEl) {
    try {
      var parsedQuestions = JSON.parse(questionsDataEl.textContent);
      (parsedQuestions || []).forEach(function (q) {
        if (q && q.id !== undefined && q.id !== null) {
          questionsById[String(q.id)] = q;
        }
      });
    } catch (err) {
      questionsById = {};
    }
  }

  function setSelectValue(select, value) {
    if (!select) return;
    var next = value === undefined || value === null ? '' : String(value);
    if (next && !Array.prototype.some.call(select.options, function (opt) {
      return opt.value === next;
    })) {
      var fallback = document.createElement('option');
      fallback.value = next;
      fallback.textContent = next;
      select.appendChild(fallback);
    }
    select.value = next;
  }

  function setOptionFields(opsi) {
    var byCode = {};
    (opsi || []).forEach(function (opt) {
      if (opt && opt.kode) byCode[String(opt.kode).toUpperCase()] = opt;
    });
    ['A', 'B', 'C', 'D'].forEach(function (kode) {
      var opt = byCode[kode];
      var label = document.querySelector('input[name="label_' + kode + '"]');
      var bobot = document.querySelector('input[name="bobot_' + kode + '"]');
      if (label) label.value = opt ? (opt.label || opt.teks || '') : '';
      if (bobot) {
        bobot.value = opt && opt.bobot !== undefined && opt.bobot !== null
          ? opt.bobot
          : '';
      }
    });
  }

  function fillForm(data) {
    var form = document.getElementById('question-form');
    if (!form) return;
    // Reset dulu supaya nilai dari edit/tambah sebelumnya tidak tertinggal.
    form.reset();

    setSelectValue(document.getElementById('question-section'), data.section_code || '');
    setSelectValue(document.getElementById('question-type'), data.tipe || data.question_type || '');
    setSelectValue(document.getElementById('question-factor'), data.factor_key || data.faktor || '');

    var teksInput = document.getElementById('question-teks');
    if (teksInput) teksInput.value = data.teks || '';
    var catatanInput = document.getElementById('question-catatan');
    if (catatanInput) catatanInput.value = data.catatan || '';
    var judulInput = document.getElementById('question-judul');
    if (judulInput) judulInput.value = '';

    setOptionFields(data.opsi);

    updateCriterionUI();
    if ((data.tipe || data.question_type) === 'factor') {
      setSelectValue(
        document.getElementById('question-criterion'),
        data.criterion_type === 'cost' ? 'cost' : 'benefit'
      );
    }
  }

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
      var judul = document.getElementById('question-judul');
      if (judul) judul.value = '';
      setOptionFields([]);
      updateCriterionUI();
      openModal();
    });
  });

  document.querySelectorAll('button[data-action="edit"]').forEach(function (btn) {
    btn.addEventListener('click', function (e) {
      e.stopPropagation();
      var id = btn.getAttribute('data-question-id');
      var form = document.getElementById('question-form');
      if (!form) return;
      form.dataset.mode = 'edit';
      form.dataset.id = id;
      document.getElementById('question-modal-title').textContent = 'Edit Pertanyaan';
      document.getElementById('question-modal-submit').querySelector('span').textContent = 'Simpan Perubahan';

      var data = questionsById[String(id)];
      if (data) {
        fillForm(data);
      } else {
        // Fallback bila data JSON tidak tersedia: minimal isi teks dari baris.
        var row = document.querySelector('tr[data-question-id="' + id + '"]');
        var teks = row ? row.querySelector('.line-clamp-2') : null;
        var teksInput = document.getElementById('question-teks');
        if (teksInput && teks) teksInput.value = teks.textContent.trim();
        setOptionFields([]);
        updateCriterionUI();
      }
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
