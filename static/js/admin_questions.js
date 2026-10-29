(function () {
  "use strict";

  var form = document.getElementById("question-form");
  var modal = document.getElementById("question-modal");
  if (!form || !modal) return;

  // Modal edit / tambah
  var titleEl = document.getElementById("question-modal-title");
  var submitBtn = document.getElementById("question-modal-submit");
  var msgEl = document.getElementById("question-form-message");

  // Modal hapus
  var delModal = document.getElementById("question-delete-modal");
  var delConfirm = document.getElementById("question-delete-confirm");
  var delMsg = document.getElementById("question-delete-message");

  var dataEl = document.getElementById("questions-data");
  var questions = dataEl ? JSON.parse(dataEl.textContent) : [];
  var submitUrl = form.dataset.submitUrl || "";

  var KODE = ["A", "B", "C", "D"];
  var TIPE = ["factor", "symptom"];
  var TITLES = { create: "Tambah Pertanyaan", edit: "Edit Pertanyaan" };

  var lastFocus = null;
  var openEl = null;
  var pendingDeleteId = null;

  /* ---------- Utilitas ---------- */

  function field(name) {
    return form.querySelector('[name="' + name + '"]');
  }

  function csrfToken() {
    var el = document.querySelector('input[name="csrfmiddlewaretoken"]');
    return el ? el.value : "";
  }

  function setMsg(el, text, kind) {
    el.textContent = text;
    el.classList.remove("hidden", "bg-red-50", "text-red-700", "bg-brand-100", "text-brand-900");
    el.classList.add("rounded-xl", "px-4", "py-3", "text-sm");
    el.classList.add(kind === "error" ? "bg-red-50" : "bg-brand-100");
    el.classList.add(kind === "error" ? "text-red-700" : "text-brand-900");
  }

  function clearMsg(el) {
    el.textContent = "";
    el.classList.add("hidden");
    el.classList.remove("bg-red-50", "text-red-700", "bg-brand-100", "text-brand-900");
  }

  function readError(err) {
    if (err && typeof err.detail === "string") return err.detail;
    if (err && typeof err === "object") {
      var parts = Object.keys(err).map(function (k) {
        var v = err[k];
        return Array.isArray(v) ? v.join(" ") : String(v);
      });
      if (parts.length) return parts.join(" ");
    }
    return "Terjadi kesalahan. Coba lagi.";
  }

  function show(el, focusEl) {
    lastFocus = document.activeElement;
    el.classList.remove("hidden");
    el.classList.add("flex");
    document.body.classList.add("overflow-hidden");
    openEl = el;
    if (focusEl) focusEl.focus();
  }

  function hide(el) {
    el.classList.add("hidden");
    el.classList.remove("flex");
    document.body.classList.remove("overflow-hidden");
    openEl = null;
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }

  /* ---------- Modal edit / tambah ---------- */

  function setSubmitting(on) {
    submitBtn.disabled = on;
    submitBtn.classList.toggle("opacity-60", on);
  }

  function fillForm(q) {
    if (field("section_code")) field("section_code").value = q.section_code || "";
    if (field("question_type")) field("question_type").value = q.tipe || q.question_type || "";
    else if (field("type")) field("type").value = q.tipe || q.question_type || "";
    if (field("factor_key")) field("factor_key").value = q.faktor || q.factor_key || "";
    field("judul").value = q.judul || "";
    field("teks").value = q.teks || "";
    field("catatan").value = q.catatan || "";
    var radio = form.querySelector('input[name="aktif"][value="' + (q.aktif ? "true" : "false") + '"]');
    if (radio) radio.checked = true;
    if (Array.isArray(q.opsi)) {
      q.opsi.forEach(function (o) {
        if (field("label_" + o.kode)) field("label_" + o.kode).value = o.label || o.teks || "";
        if (field("bobot_" + o.kode)) field("bobot_" + o.kode).value = o.bobot;
      });
    }
  }

  function openModal(mode, id) {
    var q = null;
    if (mode === "edit") {
      q = questions.find(function (x) { return x.id === id; });
      if (!q) return;
    }

    form.dataset.mode = mode;
    form.dataset.questionId = q ? q.id : "";
    titleEl.textContent = TITLES[mode];

    form.reset();          // mode tambah: semua kosong kembali ke "Pilih tipe"
    clearMsg(msgEl);
    setSubmitting(false);
    if (q) fillForm(q);

    show(modal, field("section_code") || field("section"));
  }

  function closeModal() {
    hide(modal);
  }

  // Validasi sisi klien. Validasi resmi tetap di server.
  function collect() {
    var errors = [];
    var section_code = (field("section_code") ? field("section_code").value : (field("section") ? field("section").value : "")).trim();
    var question_type = (field("question_type") ? field("question_type").value : (field("type") ? field("type").value : "")).trim();
    var judul = field("judul").value.trim();
    var teks = field("teks").value.trim();
    var catatan = field("catatan").value.trim();
    var aktifEl = form.querySelector('input[name="aktif"]:checked');

    var factor_key = (field("factor_key") ? field("factor_key").value : "").trim();
    if (!section_code && !judul) errors.push("Pilih section atau isi judul section baru.");
    if (!question_type) errors.push("Pilih jenis pertanyaan (Faktor Risiko atau Gejala)."); else if (TIPE.indexOf(question_type) === -1) errors.push("Jenis pertanyaan tidak valid.");
    if (!factor_key) errors.push("Pilih faktor atau gejala.");
    if (!teks) errors.push("Teks pertanyaan utama wajib diisi.");

    var opsi = KODE.map(function (k) {
      var label = (field("label_" + k) ? field("label_" + k).value : "").trim();
      var raw = (field("bobot_" + k) ? field("bobot_" + k).value : "");
      var bobot = Number(raw);
      if (!label) errors.push("Teks pilihan " + k + " wajib diisi.");
      if (raw === "" || !Number.isInteger(bobot) || bobot < 0 || bobot > 3) {
        errors.push("Skor pilihan " + k + " harus bilangan bulat 0 sampai 3.");
      }
      return { kode: k, label: label, bobot: bobot };
    });

    return {
      errors: errors,
      payload: { section_code: section_code, judul: judul, question_type: question_type, factor_key: factor_key,
                    // sesuai Criterion.type di CONTRACT.md Â§3.1
        judul: judul,
        teks: teks,
        catatan: catatan,
        aktif: !!aktifEl && aktifEl.value === "true",
        opsi: opsi
      }
    };
  }

  function saveQuestion(payload) {
    if (!submitUrl) {
      setMsg(msgEl, "Mode pratinjau: formulir valid, tetapi endpoint penyimpanan belum dihubungkan.", "info");
      return;
    }

    var isEdit = form.dataset.mode === "edit";
    var url = isEdit ? submitUrl + form.dataset.questionId + "/" : submitUrl;

    setSubmitting(true);
    fetch(url, {
      method: isEdit ? "PATCH" : "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken() },
      credentials: "same-origin",
      body: JSON.stringify(payload)
    })
      .then(function (res) {
        if (res.ok) return;
        return res.json().catch(function () { return {}; }).then(function (data) {
          throw data;
        });
      })
      .then(function () {
        closeModal();
        window.location.reload();
      })
      .catch(function (err) {
        setSubmitting(false);
        setMsg(msgEl, readError(err), "error");
      });
  }

  /* ---------- Modal hapus ---------- */

  function setDeleting(on) {
    delConfirm.disabled = on;
    delConfirm.classList.toggle("opacity-60", on);
  }

  function openDelete(id) {
    if (!delModal) return;
    pendingDeleteId = id;
    clearMsg(delMsg);
    setDeleting(false);
    show(delModal, delConfirm);
  }

  function closeDelete() {
    pendingDeleteId = null;
    if (delModal) hide(delModal);
  }

  function confirmDelete() {
    if (!pendingDeleteId) return;

    if (!submitUrl) {
      setMsg(delMsg, "Mode pratinjau: penghapusan belum dihubungkan ke endpoint.", "info");
      return;
    }

    setDeleting(true);
    fetch(submitUrl + pendingDeleteId + "/", {
      method: "DELETE",
      headers: { "X-CSRFToken": csrfToken() },
      credentials: "same-origin"
    })
      .then(function (res) {
        if (res.ok) return;
        return res.json().catch(function () { return {}; }).then(function (data) {
          throw data;
        });
      })
      .then(function () {
        closeDelete();
        window.location.reload();
      })
      .catch(function (err) {
        setDeleting(false);
        setMsg(delMsg, readError(err), "error");
      });
  }

  /* ---------- Event ---------- */

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    clearMsg(msgEl);
    var result = collect();
    if (result.errors.length) {
      setMsg(msgEl, result.errors.join(" "), "error");
      return;
    }
    saveQuestion(result.payload);
  });

  document.addEventListener("click", function (e) {
    var t = e.target;
    console.log('click', t.tagName, t.closest('[data-action]')?.dataset?.action);

    // Konfirmasi hapus
    if (t.closest("#question-delete-confirm")) { confirmDelete(); return; }
    if (t.closest(".js-delete-cancel")) { closeDelete(); return; }

    // Tutup modal edit / tambah
    if (t.closest(".js-modal-close")) { closeModal(); return; }

    // Tombol aksi di tabel
    var actionBtn = t.closest("[data-action]");
    if (actionBtn) {
      var act = actionBtn.dataset.action;
      var id = actionBtn.dataset.questionId;
      console.log('action', act, id);
      if (act === "create") openModal("create");
      else if (act === "edit") openModal("edit", id);
      else if (act === "delete") openDelete(id);
      return;
    }

    // Klik baris untuk edit cepat
    var row = t.closest("tr[data-question-id]");
    if (row && !t.closest("button, a, input, select, label")) {
      openModal("edit", row.dataset.questionId);
    }
  });

  // Klik latar belakang menutup modal
  modal.addEventListener("click", function (e) {
    if (e.target === modal) closeModal();
  });
  if (delModal) {
    delModal.addEventListener("click", function (e) {
      if (e.target === delModal) closeDelete();
    });
  }

  // Escape menutup modal yang sedang terbuka
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape" || !openEl) return;
    if (openEl === delModal) closeDelete();
    else closeModal();
  });

  // Direct listeners as backup
  document.querySelectorAll('[data-action]').forEach(function(btn){
    btn.addEventListener('click', function(e){
      var act = btn.dataset.action;
      var id = btn.dataset.questionId;
      if (act === 'create') { openModal('create'); return; }
      if (act === 'edit') { openModal('edit', id); return; }
      if (act === 'delete') { openDelete(id); return; }
    });
  });
})();










