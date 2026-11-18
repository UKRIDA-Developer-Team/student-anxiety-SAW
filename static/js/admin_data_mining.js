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

  var miningUrlsEl = document.getElementById('mining-urls');
  var miningUrls = miningUrlsEl ? JSON.parse(miningUrlsEl.textContent) : {};

  // Upload
  var pickBtn = document.getElementById('pick-file');
  var fileInput = document.getElementById('dataset-file');
  var uploadForm = document.getElementById('upload-form');
  var uploadFilename = document.getElementById('upload-filename');
  if (pickBtn && fileInput) {
    pickBtn.addEventListener('click', function () { fileInput.click(); });
  }
  if (fileInput && uploadFilename) {
    fileInput.addEventListener('change', function () {
      if (fileInput.files && fileInput.files[0]) {
        uploadFilename.textContent = fileInput.files[0].name + ' (' + Math.round(fileInput.files[0].size/1024) + ' KB)';
      }
    });
  }
  if (uploadForm && fileInput) {
    uploadForm.addEventListener('submit', function (e) {
      e.preventDefault();
      if (!fileInput.files || !fileInput.files[0]) { alert('Pilih file CSV terlebih dahulu'); return; }
      var file = fileInput.files[0];
      if (!file.name.toLowerCase().endsWith('.csv')) { alert('Hanya file .csv'); return; }
      if (file.size > 10 * 1024 * 1024) { alert('Ukuran file terlalu besar (maks 10 MB)'); return; }
      var fd = new FormData();
      fd.append('file', file);
      var btn = uploadForm.querySelector('button[type="submit"]');
      if (btn) btn.disabled = true;
      fetch(miningUrls.upload || '/api/v1/analysis/mining/datasets/', {
        method: 'POST',
        headers: { 'X-CSRFToken': csrftoken },
        body: fd,
        credentials: 'same-origin'
      }).then(function(r){ return r.json().then(function(j){ return {ok:r.ok, data:j}; }); })
        .then(function(res){
          if (!res.ok) { alert(res.data.detail || 'Gagal mengunggah'); return; }
          window.location.reload();
        }).catch(function(){ alert('Gagal mengunggah'); })
        .finally(function(){ if (btn) btn.disabled = false; });
    });
  }

  // ------------------------------------------------------------------
  // Delegated actions (buttons may be re-rendered dynamically, so bind
  // via a single document listener instead of per-element handlers).
  // ------------------------------------------------------------------
  document.addEventListener('click', function (e) {
    var el = e.target && e.target.closest ? e.target.closest('[data-action]') : null;
    if (!el) return;
    var action = el.getAttribute('data-action');
    if (action === 'delete-dataset') { doDeleteDataset(el); }
    else if (action === 'activate-param') { doActivate(el); }
    else if (action === 'recompute-expert') { doRecomputeExpert(el); }
  });

  function doDeleteDataset(btn) {
    if (!confirm('Hapus dataset ini?')) return;
    var id = btn.getAttribute('data-dataset-id');
    fetch((miningUrls.datasets || '/api/v1/analysis/mining/datasets/') + id + '/', {
      method: 'DELETE',
      headers: { 'X-CSRFToken': csrftoken },
      credentials: 'same-origin'
    }).then(function(r){
      if (r.ok || r.status === 204) { window.location.reload(); }
      else { alert('Gagal menghapus'); }
    }).catch(function(){ alert('Gagal menghapus'); });
  }

  function doActivate(btn) {
    var paramId = btn.getAttribute('data-param-id');
    var url = (miningUrls.activate || '/api/v1/analysis/mining/parameters/{id}/activate/').replace('{id}', paramId);
    if (!confirm('Aktifkan versi parameter ini? Hanya satu versi yang dapat aktif.')) return;
    btn.disabled = true;
    fetch(url, {
      method: 'POST',
      headers: { 'X-CSRFToken': csrftoken },
      credentials: 'same-origin'
    }).then(function(r){ return r.json().then(function(j){ return {ok:r.ok, data:j}; }); })
      .then(function(res){
        if (!res.ok) { alert(res.data.detail || 'Gagal mengaktifkan'); return; }
        window.location.reload();
      }).catch(function(){ alert('Gagal mengaktifkan'); })
      .finally(function(){ btn.disabled = false; });
  }

  function doRecomputeExpert(btn) {
    var paramId = btn.getAttribute('data-param-id');
    var weights = {};
    document.querySelectorAll('[data-expert-key]').forEach(function(inp){
      weights[inp.getAttribute('data-expert-key')] = parseFloat(inp.value || '0');
    });
    var url = (miningUrls.expert_weights || '/api/v1/analysis/mining/parameters/{id}/expert-weights/').replace('{id}', paramId);
    btn.disabled = true;
    fetch(url, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrftoken },
      body: JSON.stringify({ weights: weights }),
      credentials: 'same-origin'
    }).then(function(r){ return r.json().then(function(j){ return {ok:r.ok, data:j}; }); })
      .then(function(res){
        if (!res.ok) { alert(res.data.detail || 'Gagal memperbarui'); return; }
        // Update in place, no page reload.
        if (res.data && res.data.is_legacy) { window.location.reload(); return; }
        renderParam(res.data);
        setParamOption(res.data, false);
      }).catch(function(){ alert('Gagal memperbarui'); })
      .finally(function(){ btn.disabled = false; });
  }

  // ------------------------------------------------------------------
  // Training (async, background) with progress bar + polling
  // ------------------------------------------------------------------
  var trainBtn = document.getElementById('train-btn');
  var trainLoading = document.getElementById('train-loading');
  var trainProgress = document.getElementById('train-progress');
  var trainStatusText = document.getElementById('train-status-text');
  var trainProgressTimer = null;

  function startTrainingProgress() {
    if (!trainLoading) return;
    trainProgress.style.width = '5%';
    trainStatusText.textContent = 'Melatih model…';
    trainLoading.classList.remove('hidden');
    if (trainProgressTimer) clearInterval(trainProgressTimer);
    trainProgressTimer = setInterval(function () {
      var w = parseFloat(trainProgress.style.width) || 5;
      if (w < 90) {
        trainProgress.style.width = (w + (90 - w) * 0.04).toFixed(1) + '%';
      }
    }, 600);
  }

  function stopTrainingProgress() {
    if (trainProgressTimer) {
      clearInterval(trainProgressTimer);
      trainProgressTimer = null;
    }
    if (trainProgress) trainProgress.style.width = '5%';
    if (trainLoading) trainLoading.classList.add('hidden');
  }

  function pollParam(paramId, cb, attempt) {
    attempt = attempt || 0;
    var url = (miningUrls.param_detail || '/api/v1/analysis/mining/parameters/{id}/').replace('{id}', paramId);
    fetch(url, {
      method: 'GET',
      headers: { 'X-CSRFToken': csrftoken },
      credentials: 'same-origin'
    }).then(function (r) {
      return r.json().then(function (j) { return { ok: r.ok, data: j }; });
    }).then(function (res) {
      if (!res.ok) { cb(null); return; }
      var st = res.data.training_status;
      if (st === 'done') { cb(res.data); return; }
      if (st === 'failed') { cb(res.data); return; }
      if (attempt > 200) { cb(null); return; } // ~5 minutes max
      setTimeout(function () { pollParam(paramId, cb, attempt + 1); }, 1500);
    }).catch(function () {
      if (attempt > 200) { cb(null); return; }
      setTimeout(function () { pollParam(paramId, cb, attempt + 1); }, 1500);
    });
  }

  if (trainBtn) {
    trainBtn.addEventListener('click', function () {
      var dsId = trainBtn.getAttribute('data-dataset-id');
      var alpha = (document.getElementById('alpha-select') || {}).value;
      var nEst = (document.getElementById('n-estimators') || {}).value;
      var url = (miningUrls.train || '/api/v1/analysis/mining/datasets/{id}/train/').replace('{id}', dsId);
      trainBtn.disabled = true;
      startTrainingProgress();
      fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrftoken },
        body: JSON.stringify({ alpha: alpha, n_estimators: nEst }),
        credentials: 'same-origin'
      }).then(function (r) {
        return r.json().then(function (j) { return { ok: r.ok, data: j }; });
      }).then(function (res) {
        if (!res.ok) {
          stopTrainingProgress();
          trainBtn.disabled = false;
          alert(res.data.detail || 'Gagal melatih');
          return;
        }
        // 202 Accepted: training runs in the background; poll until done.
        var param = res.data;
        if (!param || !param.id) {
          stopTrainingProgress();
          trainBtn.disabled = false;
          alert('Gagal melatih');
          return;
        }
        setParamOption(param, false);
        pollParam(param.id, function (doneParam) {
          stopTrainingProgress();
          trainBtn.disabled = false;
          if (!doneParam) { alert('Gagal mengambil status pelatihan.'); return; }
          if (doneParam.training_status === 'failed') {
            setParamOption(doneParam, false);
            alert('Pelatihan gagal: ' + (doneParam.training_error || 'Gagal melatih model.'));
            return;
          }
          setParamOption(doneParam);
          if (!renderParam(doneParam)) { return; } // fallback: reloaded within renderParam
          var baseUrl = new URL(window.location.href);
          baseUrl.searchParams.set('dataset', dsId);
          baseUrl.searchParams.set('param', doneParam.id);
          window.history.replaceState({}, '', baseUrl.toString());
        });
      }).catch(function () {
        stopTrainingProgress();
        trainBtn.disabled = false;
        alert('Gagal melatih');
      });
    });
  }

  // ------------------------------------------------------------------
  // Version-select dropdown helpers
  // ------------------------------------------------------------------
  function paramOptionLabel(p) {
    var label = p.version + ' ' + (p.is_legacy ? '(Legacy)' : '(RF)');
    if (p.is_active) label += ' - Aktif';
    if (p.training_status === 'pending') label += ' - Melatih…';
    if (p.training_status === 'failed') label += ' - Gagal';
    return label;
  }

  function setParamOption(p, selectIt) {
    var sel = document.getElementById('param-select');
    if (!sel) return;
    var opt = sel.querySelector('option[value="' + p.id + '"]');
    if (!opt) {
      opt = document.createElement('option');
      opt.value = p.id;
      sel.appendChild(opt);
    }
    opt.textContent = paramOptionLabel(p);
    if (selectIt !== false) opt.selected = true;
  }

  // ------------------------------------------------------------------
  // In-place rendering of the trained parameter (Random Forest)
  // ------------------------------------------------------------------
  function fmtVal(v, dp) {
    var n = parseFloat(v);
    if (isNaN(n)) n = 0;
    return n.toFixed(dp);
  }
  function badge(text, cls) {
    return '<span class="' + cls + '">' + esc(text) + '</span>';
  }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function renderParam(p) {
    var fiSection = document.getElementById('fi-section');
    var metricsSection = document.getElementById('metrics-section');
    var paramCard = fiSection ? fiSection.closest('.rounded-xl') : null;
    // If this page was rendered for a Legacy parameter (without the RF
    // sections), fall back to a full load once the new result arrives.
    if (!fiSection || !metricsSection || !paramCard) { window.location.reload(); return false; }

    // Badges
    var badges = document.getElementById('param-badges');
    if (badges) {
      var html = badge(p.version, 'rounded-full bg-brand-100 px-3 py-1 text-xs font-semibold text-brand-700');
      if (p.is_legacy) {
        html += badge('Versi lama (Pearson)', 'rounded-full bg-amber-100 px-3 py-1 text-xs font-semibold text-amber-800');
      } else {
        html += badge('Random Forest', 'rounded-full bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-700');
      }
      html += badge('n=' + (p.n_samples == null ? 0 : p.n_samples), 'rounded-full bg-white px-3 py-1 text-xs text-brand-900/80 border border-brand-100 dark:text-black');
      html += badge('alpha=' + (p.alpha == null ? '-' : p.alpha), 'rounded-full bg-white px-3 py-1 text-xs text-brand-900/80 border border-brand-100 dark:text-black');
      html += badge('method=' + (p.method || ''), 'rounded-full bg-white px-3 py-1 text-xs text-brand-900/80 border border-brand-100 dark:text-black');
      badges.innerHTML = html;
    }

    // Feature importances
    var fiBars = document.getElementById('fi-bars');
    if (fiBars) {
      var imp = (p.model_report && p.model_report.feature_importances) || {};
      var fiHtml = '';
      Object.keys(imp).forEach(function (k) {
        fiHtml += '<div class="flex items-center gap-3">'
          + '<div class="w-40 text-xs text-brand-900">' + esc(k) + '</div>'
          + '<progress value="' + fmtVal(imp[k], 4) + '" max="1" class="h-2 flex-1 accent-brand-700"></progress>'
          + '<div class="w-16 text-xs text-right text-brand-900">' + fmtVal(imp[k], 4) + '</div>'
          + '</div>';
      });
      fiBars.innerHTML = fiHtml;
    }

    // Validation metrics
    var metricsCards = document.getElementById('metrics-cards');
    if (metricsCards) {
      var m = (p.model_report && p.model_report.metrics) || {};
      var rf = m.random_forest || {};
      var sp = m.spearman_v_anxiety || {};
      var cardCls = 'rounded-xl border border-brand-100 p-3';
      var desCls = 'text-xs text-brand-900/70 mt-2';
      metricsCards.innerHTML =
        '<div class="' + cardCls + '">'
        + '<p class="text-xs font-semibold text-brand-700">Random Forest</p>'
        + '<p class="text-xs text-brand-900">R²: ' + fmtVal(rf.r2, 4) + ' | MAE: ' + fmtVal(rf.mae, 4) + ' | RMSE: ' + fmtVal(rf.rmse, 4) + '</p>'
        + '<p class="' + desCls + '">Seberapa akurat model Random Forest memprediksi skor kecemasan. R² makin dekat ke 1 makin baik; MAE &amp; RMSE (rata-rata selisih prediksi) makin kecil makin baik.</p>'
        + '</div>'
        + '<div class="' + cardCls + '">'
        + '<p class="text-xs font-semibold text-brand-700">Spearman V vs anxiety_score</p>'
        + '<p class="text-xs text-brand-900">rho: ' + fmtVal(sp.rho, 4) + ' | p: ' + fmtVal(sp.p_value, 4) + '</p>'
        + '<p class="' + desCls + '">Uji kecocokan: korelasi antara urutan hasil peringkat dari model (skor V) dengan urutan skor kecemasan asli. Rho makin dekat ke 1 makin baik; p &lt; 0.05 berarti korelasinya bermakna.</p>'
        + '</div>'
        + '<div class="' + cardCls + '">'
        + '<p class="text-xs font-semibold text-brand-700">Sensitivitas (min rank corr)</p>'
        + '<p class="text-xs text-brand-900">' + fmtVal(m.sensitivity_min_rank_corr, 4) + '</p>'
        + '<p class="' + desCls + '">Uji kestabilan: jika bobot faktor digeser ±10%, seberapa konsisten urutan peringkatnya. Makin dekat ke 1, semakin stabil model.</p>'
        + '</div>';
    }

    // Warnings
    var warnWrap = document.getElementById('param-warnings-wrap');
    var warnBox = document.getElementById('param-warnings');
    if (warnWrap && warnBox) {
      var warns = p.warnings || [];
      var wHtml = '';
      warns.forEach(function (w) {
        wHtml += '<span class="rounded-full bg-amber-100 px-2 py-0.5 text-xs text-amber-800">' + esc(w) + '</span>';
      });
      warnBox.innerHTML = wHtml;
      warnWrap.hidden = warns.length === 0;
    }

    // Editing version badge
    var editBadge = document.getElementById('editing-version');
    if (editBadge) {
      editBadge.textContent = p.version + ' ' + (p.is_legacy ? '(Legacy)' : '(RF)');
    }

    // Expert weights inputs
    var inputsBox = document.getElementById('expert-inputs');
    var exp = p.weights_expert || {};
    if (inputsBox) {
      var inpHtml = '';
      Object.keys(exp).forEach(function (k) {
        inpHtml += '<div class="rounded-xl border border-brand-100 p-3">'
          + '<label class="text-xs text-brand-900">' + esc(k) + '</label>'
          + '<input type="number" step="0.01" min="0" data-expert-key="' + esc(k) + '" value="' + fmtVal(exp[k], 3)
          + '" class="mt-1 w-full rounded-xl border border-brand-300/60 bg-white px-3 py-2 text-sm dark:text-black">'
          + '</div>';
      });
      inputsBox.innerHTML = inpHtml;
      updateExpertSum();
    }

    // Final weights table
    var tbody = document.getElementById('weights-table-body');
    if (tbody) {
      var wd = p.weights_data || {};
      var we = p.weights_expert || {};
      var wf = p.weights_final || {};
      var rowsHtml = '';
      Object.keys(wf).forEach(function (k) {
        rowsHtml += '<tr>'
          + '<td class="px-3 py-1.5">' + esc(k) + '</td>'
          + '<td class="px-3 py-1.5">' + fmtVal(wd[k], 4) + '</td>'
          + '<td class="px-3 py-1.5">' + fmtVal(we[k], 4) + '</td>'
          + '<td class="px-3 py-1.5">' + fmtVal(wf[k], 4) + '</td>'
          + '</tr>';
      });
      tbody.innerHTML = rowsHtml;
    }

    // Recompute button target
    var recomputeBtn = document.getElementById('recompute-btn');
    if (recomputeBtn) recomputeBtn.setAttribute('data-param-id', p.id);

    // Activation area (bottom of this section)
    var area = document.getElementById('activate-area');
    if (area) {
      if (p.is_active) {
        area.innerHTML = '<span class="rounded-full bg-brand-100 px-4 py-2 text-sm font-semibold text-brand-700">Sudah Aktif</span>';
      } else {
        area.innerHTML = '<button type="button" data-action="activate-param" data-param-id="' + esc(p.id)
          + '" class="rounded-full bg-brand-300 px-5 py-2.5 text-sm font-bold text-brand-900 shadow-soft">Aktifkan</button>';
      }
    }

    return true;
  }

  // ------------------------------------------------------------------
  // Expert weights sum (delegated so re-rendered inputs stay wired)
  // ------------------------------------------------------------------
  function updateExpertSum() {
    var sum = 0;
    document.querySelectorAll('[data-expert-key]').forEach(function (inp) {
      sum += parseFloat(inp.value || '0');
    });
    var el = document.getElementById('expert-sum');
    if (el) el.textContent = sum.toFixed(3);
  }
  document.addEventListener('input', function (e) {
    if (e.target && e.target.hasAttribute && e.target.hasAttribute('data-expert-key')) {
      updateExpertSum();
    }
  });
  updateExpertSum();

  // Param select
  var paramSelect = document.getElementById('param-select');
  if (paramSelect) {
    paramSelect.addEventListener('change', function () {
      var v = paramSelect.value;
      var url = new URL(window.location.href);
      url.searchParams.set('param', v);
      window.location.href = url.toString();
    });
  }
})();
