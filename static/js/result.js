/* Hanya MENAMPILKAN data dari API (CONTRACT §2, §3.3). Tidak ada perhitungan SAW di sini. */
(function ($) {
  "use strict";
  var $root = $("#result-root");
  var runUrl = $root.data("run-url");
  var resultsUrl = $root.data("results-url");
  if (!resultsUrl) return;

  var $state = $("#result-state");
  var $ranking = $("#ranking");

  function el(tag, cls, text) {
    var $e = $("<" + tag + ">");
    if (cls) $e.addClass(cls);
    if (text !== undefined) $e.text(text);   // .text() agar aman dari injeksi HTML
    return $e;
  }
  function fmt(n) { return typeof n === "number" ? n.toFixed(4) : "-"; }
  function failMessage(xhr) {
    return (xhr.responseJSON && xhr.responseJSON.detail) || "Gagal memuat hasil (kode " + xhr.status + ").";
  }

  function render(results, criteriaNames) {
    var ranking = results.ranking || [];
    if (!ranking.length) {
      $state.text("Hasil belum tersedia untuk analisis ini.");
      return;
    }
    // Skala batang hanya untuk tampilan: dibandingkan dengan nilai tertinggi yang diberikan API.
    var maxScore = Math.max.apply(null, ranking.map(function (r) { return r.final_score; })) || 1;

    ranking.forEach(function (item) {
      var $card = el("article", "rounded-2xl border border-brand-100 bg-surface p-6 shadow-soft");
      if (item.rank === 1) $card.addClass("ring-2 ring-brand-500");

      var $head = el("div", "flex items-center justify-between gap-4");
      var $title = el("div", "flex items-center gap-3");
      $title.append(el("span", "flex h-9 w-9 items-center justify-center rounded-full bg-brand-300 font-bold", item.rank));
      $title.append(el("h2", "text-lg font-bold text-brand-700", item.label));
      $head.append($title).append(el("p", "text-xl font-extrabold", fmt(item.final_score)));
      $card.append($head);

      var $track = el("div", "mt-4 h-3 w-full overflow-hidden rounded-full bg-brand-100");
      $track.append(el("div", "h-3 rounded-full bg-brand-500").css("width", (item.final_score / maxScore) * 100 + "%"));
      $card.append($track);

      var $details = $("<details>").addClass("mt-4");
      $details.append(el("summary", "cursor-pointer text-sm font-semibold text-brand-700", "Rincian per kriteria"));
      var $table = el("table", "mt-3 w-full text-left text-sm");
      var $thead = $("<thead>").append($("<tr>")
        .append(el("th", "py-1 pr-4 font-semibold", "Kriteria"))
        .append(el("th", "py-1 pr-4 font-semibold", "Nilai ternormalisasi"))
        .append(el("th", "py-1 font-semibold", "Nilai terbobot")));
      var $tbody = $("<tbody>");
      var weighted = {};
      (item.weighted_values || []).forEach(function (w) { weighted[w.criterion] = w.value; });
      (item.normalized_values || []).forEach(function (n) {
        $tbody.append($("<tr>").addClass("border-t border-brand-100")
          .append(el("td", "py-1 pr-4", criteriaNames[n.criterion] || n.criterion))
          .append(el("td", "py-1 pr-4", fmt(n.value)))
          .append(el("td", "py-1", fmt(weighted[n.criterion]))));
      });
      $table.append($thead).append($tbody);
      $details.append($("<div>").addClass("overflow-x-auto").append($table));
      $card.append($details);

      $ranking.append($card);
    });

    $state.addClass("hidden");
    $ranking.removeClass("hidden");
    if (results.generated_at) {
      $("#result-meta").text("Dibuat: " + new Date(results.generated_at).toLocaleString("id-ID"));
    }
  }

  // 1) detail run (status + project) -> 2) nama kriteria -> 3) hasil
  $.getJSON(runUrl).then(function (run) {
    $("#run-status").text(run.status);
    var names = {};
    return $.getJSON("/api/v1/projects/" + run.project + "/criteria/")
      .then(function (list) {
        (list.results || list).forEach(function (c) { names[c.id] = c.name; });
      }, function () { /* nama kriteria opsional: pakai id jika gagal */ })
      .then(function () {
        if (run.status !== "completed") {
          $state.text("Analisis berstatus \"" + run.status + "\". Hasil akan tampil setelah selesai.");
          return null;
        }
        return $.getJSON(resultsUrl).then(function (res) { render(res, names); });
      });
  }).fail(function (xhr) {
    $state.text(failMessage(xhr));
  });
})(jQuery);
