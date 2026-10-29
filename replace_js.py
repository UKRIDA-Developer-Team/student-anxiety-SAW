path = 'static/js/admin_questions.js'
with open(path, encoding='utf-8') as f:
    s = f.read()

old = """  // Validasi sisi klien. Validasi resmi tetap di server.
  function collect() {
    var errors = [];
    var section = field("section").value;
    var tipe = field("type").value;
    var judul = field("judul").value.trim();
    var teks = field("teks").value.trim();
    var catatan = field("catatan").value.trim();
    var aktifEl = form.querySelector('input[name="aktif"]:checked');

    if (!section) errors.push("Pilih section terlebih dahulu.");
    if (!tipe) errors.push("Pilih tipe kriteria (Benefit atau Cost).");
    else if (TIPE.indexOf(tipe) === -1) errors.push("Tipe kriteria tidak valid.");
    if (!judul) errors.push("Judul section wajib diisi.");
    if (!teks) errors.push("Teks pertanyaan utama wajib diisi.");

    var opsi = KODE.map(function (k) {
      var label = field("label_" + k).value.trim();
      var raw = field("bobot_" + k).value;
      var bobot = Number(raw);
      if (!label) errors.push("Teks pilihan " + k + " wajib diisi.");
      if (raw === "" || !Number.isInteger(bobot) || bobot < 0 || bobot > 3) {
        errors.push("Skor pilihan " + k + " harus bilangan bulat 0 sampai 3.");
      }
      return { kode: k, label: label, bobot: bobot };
    });

    return {
      errors: errors,
      payload: {
        section: section,
        type: tipe,            // sesuai Criterion.type di CONTRACT.md A3.1
        judul: judul,
        teks: teks,
        catatan: catatan,
        aktif: !!aktifEl && aktifEl.value === "true",
        opsi: opsi
      }
    };"""

new = """  // Validasi sisi klien. Validasi resmi tetap di server.
  function collect() {
    var errors = [];
    var section_code = (field("section_code") ? field("section_code").value : (field("section") ? field("section").value : "")).trim();
    var question_type = (field("question_type") ? field("question_type").value : (field("type") ? field("type").value : "")).trim();
    var factor_key = (field("factor_key") ? field("factor_key").value : "").trim();
    var judul = field("judul").value.trim();
    var teks = field("teks").value.trim();
    var catatan = field("catatan").value.trim();
    var aktifEl = form.querySelector('input[name="aktif"]:checked');

    if (!section_code && !judul) errors.push("Pilih section atau isi judul section baru.");
    if (!question_type) errors.push("Pilih jenis pertanyaan (Faktor Risiko atau Gejala).");
    else if (TIPE.indexOf(question_type) === -1) errors.push("Jenis pertanyaan tidak valid.");
    if (!factor_key) errors.push("Pilih faktor atau gejala.");
    if (!teks) errors.push("Teks pertanyaan utama wajib diisi.");

    var opsi = KODE.map(function (k) {
      var label = (field("label_" + k) ? field("label_" + k).value : "").trim();
      var raw = field("bobot_" + k) ? field("bobot_" + k).value : "";
      var bobot = Number(raw);
      if (!label) errors.push("Teks pilihan " + k + " wajib diisi.");
      if (raw === "" || !Number.isInteger(bobot) || bobot < 0 || bobot > 3) {
        errors.push("Skor pilihan " + k + " harus bilangan bulat 0 sampai 3.");
      }
      return { kode: k, label: label, bobot: bobot };
    });

    return {
      errors: errors,
      payload: {
        section_code: section_code,
        judul: judul,
        question_type: question_type,
        factor_key: factor_key,
        teks: teks,
        catatan: catatan,
        aktif: !!aktifEl && aktifEl.value === "true",
        opsi: opsi
      }
    };"""

if old not in s:
    print('not found')
else:
    s2 = s.replace(old, new)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(s2)
    print('ok')
