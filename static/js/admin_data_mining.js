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

  // Delete dataset
  document.querySelectorAll('[data-action="delete-dataset"]').forEach(function(btn){
    btn.addEventListener('click', function(){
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
    });
  });

  // Train
  var trainBtn = document.getElementById('train-btn');
  if (trainBtn) {
    trainBtn.addEventListener('click', function(){
      var dsId = trainBtn.getAttribute('data-dataset-id');
      var alpha = document.getElementById('alpha-select').value;
      var nEst = document.getElementById('n-estimators').value;
      var url = (miningUrls.train || '/api/v1/analysis/mining/datasets/{id}/train/').replace('{id}', dsId);
      trainBtn.disabled = true;
      fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrftoken },
        body: JSON.stringify({ alpha: alpha, n_estimators: nEst }),
        credentials: 'same-origin'
      }).then(function(r){ return r.json().then(function(j){ return {ok:r.ok, data:j}; }); })
        .then(function(res){
          if (!res.ok) { alert(res.data.detail || 'Gagal melatih'); return; }
          window.location.href = '?dataset=' + dsId + '&param=' + res.data.id;
        }).catch(function(){ alert('Gagal melatih'); })
        .finally(function(){ trainBtn.disabled = false; });
    });
  }

  // Activate
  var activateBtn = document.getElementById('activate-btn');
  if (activateBtn) {
    activateBtn.addEventListener('click', function(){
      var paramId = activateBtn.getAttribute('data-param-id');
      var url = (miningUrls.activate || '/api/v1/analysis/mining/parameters/{id}/activate/').replace('{id}', paramId);
      if (!confirm('Aktifkan versi parameter ini? Hanya satu versi yang dapat aktif.')) return;
      activateBtn.disabled = true;
      fetch(url, {
        method: 'POST',
        headers: { 'X-CSRFToken': csrftoken },
        credentials: 'same-origin'
      }).then(function(r){ return r.json().then(function(j){ return {ok:r.ok, data:j}; }); })
        .then(function(res){
          if (!res.ok) { alert(res.data.detail || 'Gagal mengaktifkan'); return; }
          window.location.reload();
        }).catch(function(){ alert('Gagal mengaktifkan'); })
        .finally(function(){ activateBtn.disabled = false; });
    });
  }

  // Recompute expert weights
  var recomputeBtn = document.getElementById('recompute-btn');
  if (recomputeBtn) {
    recomputeBtn.addEventListener('click', function(){
      var paramId = recomputeBtn.getAttribute('data-param-id');
      var weights = {};
      document.querySelectorAll('[data-expert-key]').forEach(function(inp){
        weights[inp.getAttribute('data-expert-key')] = parseFloat(inp.value || '0');
      });
      var url = (miningUrls.expert_weights || '/api/v1/analysis/mining/parameters/{id}/expert-weights/').replace('{id}', paramId);
      recomputeBtn.disabled = true;
      fetch(url, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrftoken },
        body: JSON.stringify({ weights: weights }),
        credentials: 'same-origin'
      }).then(function(r){ return r.json().then(function(j){ return {ok:r.ok, data:j}; }); })
        .then(function(res){
          if (!res.ok) { alert(res.data.detail || 'Gagal memperbarui'); return; }
          window.location.href = '?param=' + paramId;
        }).catch(function(){ alert('Gagal memperbarui'); })
        .finally(function(){ recomputeBtn.disabled = false; });
    });
  }

  // Expert sum
  function updateExpertSum(){
    var sum = 0;
    document.querySelectorAll('[data-expert-key]').forEach(function(inp){
      sum += parseFloat(inp.value || '0');
    });
    var el = document.getElementById('expert-sum');
    if (el) el.textContent = sum.toFixed(3);
  }
  document.querySelectorAll('[data-expert-key]').forEach(function(inp){
    inp.addEventListener('input', updateExpertSum);
  });
  updateExpertSum();

  // Param select
  var paramSelect = document.getElementById('param-select');
  if (paramSelect) {
    paramSelect.addEventListener('change', function(){
      var v = paramSelect.value;
      var url = new URL(window.location.href);
      url.searchParams.set('param', v);
      window.location.href = url.toString();
    });
  }
})();
