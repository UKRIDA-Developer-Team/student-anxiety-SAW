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
  function warningText(warning) {
    var code = String(warning);
    var parts = code.split(":");
    var key = parts[1] || "";
    var label = factorLabel(key);
    if (code.indexOf("MISSING_FACTOR:") === 0) {
      return "Faktor " + label + " belum diukur; skor memakai nilai netral (fallback).";
    }
    if (code.indexOf("MISSING_SYMPTOM:") === 0) {
      return "Gejala " + label + " belum diukur dan tidak dihitung dalam status gejala.";
    }
    if (code.indexOf("NO_SYMPTOM_DATA") === 0) {
      return "Status gejala belum dapat dihitung karena tidak ada jawaban gejala.";
    }
    if (code.indexOf("NO_QUESTIONS_FOR_FACTOR:") === 0) {
      return "Bank pertanyaan belum memiliki pertanyaan untuk faktor " + label + ".";
    }
    if (code.indexOf("NO_QUESTIONS_FOR_SYMPTOM:") === 0) {
      return "Bank pertanyaan belum memiliki pertanyaan untuk gejala " + label + ".";
    }
    if (code.indexOf("UNMAPPED_QUESTION:") === 0) {
      return "Pertanyaan " + key + " belum dipetakan ke faktor/gejala; jawabannya tidak dipakai.";
    }
    if (code.indexOf("UNKNOWN_FACTOR:") === 0) {
      return "Pertanyaan " + key + " memetakan faktor yang tidak dikenal (" + (parts[2] || "-") + ").";
    }
    if (code.indexOf("UNKNOWN_SYMPTOM_KEY:") === 0) {
      return "Pertanyaan " + key + " memetakan gejala yang tidak dikenal (" + (parts[2] || "-") + ").";
    }
    if (code.indexOf("QUESTION_WITHOUT_OPTIONS:") === 0) {
      return "Pertanyaan " + key + " belum memiliki opsi jawaban.";
    }
    if (code.indexOf("DEGENERATE_QUESTION:") === 0) {
      return "Pertanyaan " + key + " memiliki opsi tanpa pembeda; dipakai nilai netral.";
    }
    if (code.indexOf("WEIGHTS_NOT_NORMALIZED") === 0) {
      return "Bobot parameter tidak berjumlah 1; bobot dinormalisasi sebelum dipakai.";
    }
    if (code.indexOf("NO_ACTIVE_PARAMS") === 0) {
      return "Belum ada parameter aktif; hasil memakai bobot pakar sementara.";
    }
    if (code.indexOf("INVALID_ACTIVE_PARAMS") === 0) {
      return "Parameter aktif tidak valid; hasil memakai bobot pakar sementara.";
    }
    if (code.indexOf("FACTOR_FALLBACK:") === 0) {
      return null; // already summarised by MISSING_FACTOR
    }
    return code;
  }
  function failMessage(xhr) {
    if (xhr.status === 404) {
      return "Hasil untuk sesi ini tidak ditemukan. Silakan ulangi asesmen.";
    }
    return (xhr.responseJSON && xhr.responseJSON.detail) || "Gagal memuat hasil (kode " + xhr.status + ").";
  }

  function vLevelLabel(level) {
    var labels = { high: "Tinggi", medium: "Sedang", low: "Rendah" };
    return labels[level] || "-";
  }

  function renderSummary(res) {
    var $card = el("article", "rounded-2xl border border-brand-100 bg-surface p-6 shadow-soft");
    $card.append(el("h2", "text-lg font-bold text-brand-700", "Ringkasan Hasil"));

    var $grid = el("div", "mt-4 grid gap-4 sm:grid-cols-3");
    [
      ["Skor Faktor (V)", fmt(res.V)],
      ["Tingkat Risiko", vLevelLabel(res.v_level)],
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
        "Hasil ini tersimpan dari versi sebelumnya dan memakai aturan khusus (" +
          res.override_reason + ")."
      ));
    }
    $ranking.append($card);
  }

  function renderSymptoms(res) {
    var symptoms = res.symptom_scores || {};
    var status = res.symptom_status || {};
    var keys = Object.keys(status);
    if (!keys.length) keys = Object.keys(symptoms);
    if (!keys.length) return;

    var $card = el("article", "rounded-2xl border border-brand-100 bg-surface p-6 shadow-soft");
    $card.append(el("h2", "text-lg font-bold text-brand-700", "Status Gejala"));
    var $list = el("ul", "mt-3 list-disc space-y-1 pl-5 text-sm text-brand-900/80");
    keys.forEach(function (key) {
      var shortKey = String(key).replace(/_score$/, "").replace(/_level$/, "");
      var measured = status[key] === "measured" || status[shortKey] === "measured";
      var value = symptoms[key] !== undefined ? symptoms[key] : symptoms[shortKey];
      var valueText = measured ? pct(value) : "tidak diukur";
      $list.append(el("li", null, (SYMPTOM_LABELS[key] || factorLabel(key)) + ": " + valueText));
    });
    $card.append($list);
    $ranking.append($card);
  }

  function renderFactors(res) {
    var scores = res.factor_scores || {};
    var contributions = res.factor_contributions || {};
    var status = res.factor_status || {};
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
      var fallback = status[key] === "fallback";
      var $row = $("<tr>").addClass("border-t border-brand-100");
      if (fallback) $row.addClass("text-brand-900/50");
      $row.append(el("td", "py-1 pr-4", factorLabel(key) + (fallback ? " (fallback)" : "")));
      $row.append(el("td", "py-1 pr-4", fallback ? "tidak diukur" : fmt(scores[key])));
      $row.append(el("td", "py-1", fmt(contributions[key]) + (fallback ? " (netral)" : "")));
      $tbody.append($row);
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
    var seen = {};
    warnings.forEach(function (warning) {
      var text = warningText(warning);
      if (!text || seen[text]) return;
      seen[text] = true;
      $list.append(el("li", null, text));
    });
    if (!$list.children().length) return;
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
