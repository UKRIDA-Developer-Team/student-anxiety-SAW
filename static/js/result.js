/* Hanya MENAMPILKAN data dari API (CONTRACT §2, §3.3). Tidak ada perhitungan SAW di sini. */
(function ($) {
  "use strict";
  var $root = $("#result-root");
  var resultsUrl = $root.data("results-url");
  if (!resultsUrl) return;

  var $state = $("#result-state");
  var $ranking = $("#ranking");

  var SYMPTOM_LABELS = {
    anxiety: "Kecemasan",
    burnout: "Kelelahan (burnout)",
    stress: "Stres",
  };

  function el(tag, cls, text) {
    var $e = $("<" + tag + ">");
    if (cls) $e.addClass(cls);
    if (text !== undefined) $e.text(text);   // .text() agar aman dari injeksi HTML
    return $e;
  }
  function fmt(n) { return typeof n === "number" ? n.toFixed(4) : "-"; }
  function pct(n) { return typeof n === "number" ? (n * 100).toFixed(1) + "%" : "-"; }
  function factorLabel(key) {
    return String(key).replace(/_/g, " ").replace(/\b\w/g, function (c) { return c.toUpperCase(); });
  }
  function failMessage(xhr) {
    if (xhr.status === 404) {
      return "Hasil untuk sesi ini tidak ditemukan. Silakan ulangi asesmen.";
    }
    return (xhr.responseJSON && xhr.responseJSON.detail) || "Gagal memuat hasil (kode " + xhr.status + ").";
  }

  function renderSummary(res) {
    var $card = el("article", "rounded-2xl border border-brand-100 bg-surface p-6 shadow-soft");
    $card.append(el("h2", "text-lg font-bold text-brand-700", "Ringkasan Hasil"));

    var $grid = el("div", "mt-4 grid gap-4 sm:grid-cols-3");
    [
      ["Skor Faktor (V)", fmt(res.V)],
      ["Skor Gejala (S)", fmt(res.S)],
      ["Kategori", res.category_label || res.category || "-"],
    ].forEach(function (item) {
      var $cell = el("div", "rounded-xl border border-brand-100 bg-brand-50/60 p-4");
      $cell.append(el("p", "text-xs font-bold uppercase text-brand-700", item[0]));
      $cell.append(el("p", "mt-1 text-xl font-extrabold", item[1]));
      $grid.append($cell);
    });
    $card.append($grid);

    if (res.override_reason) {
      $card.append(el(
        "p",
        "mt-4 rounded-lg bg-brand-100 px-4 py-3 text-sm font-semibold text-brand-900",
        "Perhatian: hasil ini memakai aturan khusus (" + res.override_reason + ")."
      ));
    }
    $ranking.append($card);
  }

  function renderSymptoms(res) {
    var symptoms = res.symptom_scores || {};
    var keys = Object.keys(symptoms);
    if (!keys.length) return;

    var $card = el("article", "rounded-2xl border border-brand-100 bg-surface p-6 shadow-soft");
    $card.append(el("h2", "text-lg font-bold text-brand-700", "Status Gejala"));
    var $list = el("ul", "mt-3 list-disc space-y-1 pl-5 text-sm text-brand-900/80");
    keys.forEach(function (key) {
      $list.append(el("li", null, (SYMPTOM_LABELS[key] || factorLabel(key)) + ": " + pct(symptoms[key])));
    });
    $card.append($list);
    $ranking.append($card);
  }

  function renderFactors(res) {
    var scores = res.factor_scores || {};
    var contributions = res.factor_contributions || {};
    var keys = Object.keys(scores);
    if (!keys.length) return;

    var $card = el("article", "rounded-2xl border border-brand-100 bg-surface p-6 shadow-soft");
    $card.append(el("h2", "text-lg font-bold text-brand-700", "Rincian Faktor"));
    var $wrap = el("div", "mt-3 overflow-x-auto");
    var $table = el("table", "w-full text-left text-sm");
    $table.append($("<thead>").append($("<tr>")
      .append(el("th", "py-1 pr-4 font-semibold", "Faktor"))
      .append(el("th", "py-1 pr-4 font-semibold", "Nilai normalisasi (r)"))
      .append(el("th", "py-1 font-semibold", "Kontribusi (w × r)"))));
    var $tbody = $("<tbody>");
    keys.forEach(function (key) {
      $tbody.append($("<tr>").addClass("border-t border-brand-100")
        .append(el("td", "py-1 pr-4", factorLabel(key)))
        .append(el("td", "py-1 pr-4", fmt(scores[key])))
        .append(el("td", "py-1", fmt(contributions[key]))));
    });
    $table.append($tbody);
    $wrap.append($table);
    $card.append($wrap);
    $ranking.append($card);
  }

  function renderRecommendations(res) {
    var recs = (res.recommendations || []).filter(function (rec) {
      return rec.for_student !== false;
    });
    if (!recs.length) return;

    var $card = el("article", "rounded-2xl border border-brand-100 bg-surface p-6 shadow-soft");
    $card.append(el("h2", "text-lg font-bold text-brand-700", "Saran Tindak Lanjut"));
    var $list = el("ul", "mt-3 list-disc space-y-2 pl-5 text-sm text-brand-900/80");
    recs.sort(function (a, b) { return (a.priority || 0) - (b.priority || 0); });
    recs.forEach(function (rec) {
      $list.append(el("li", null, rec.text));
    });
    $card.append($list);
    $ranking.append($card);
  }

  function renderWarnings(res) {
    var warnings = res.warnings || [];
    if (!warnings.length) return;

    var $card = el("article", "rounded-2xl border border-brand-100 bg-surface p-6 shadow-soft");
    $card.append(el("h2", "text-lg font-bold text-brand-700", "Catatan Sistem"));
    var $list = el("ul", "mt-3 list-disc space-y-1 pl-5 text-sm text-brand-900/80");
    warnings.forEach(function (warning) {
      $list.append(el("li", null, String(warning)));
    });
    $card.append($list);
    $ranking.append($card);
  }

  $.getJSON(resultsUrl)
    .done(function (res) {
      if (res.generated_at) {
        $("#result-meta").text("Dibuat: " + new Date(res.generated_at).toLocaleString("id-ID"));
      }
      $("#run-status").text(res.category_label || res.category || "-");

      renderSummary(res);
      renderSymptoms(res);
      renderFactors(res);
      renderRecommendations(res);
      renderWarnings(res);

      $state.addClass("hidden");
      $ranking.removeClass("hidden");
    })
    .fail(function (xhr) {
      $state.text(failMessage(xhr));
    });
})(jQuery);
