(function () {
  "use strict";

  // Filter klasifikasi langsung dikirim saat dipilih
  document.querySelectorAll("select[data-autosubmit]").forEach(function (el) {
    el.addEventListener("change", function () { el.form.submit(); });
  });

  // ------------------------------------------------------------------
  // Popup detail evaluasi respons: skor per pertanyaan, peringkat faktor,
  // dan rekomendasi dibaca murni dari API; tidak ada perhitungan SAW di sini.
  // ------------------------------------------------------------------
  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text); // aman injeksi
    return node;
  }
  function fmt(n) {
    return typeof n === "number" && isFinite(n) ? Number(n).toFixed(4) : "-";
  }

  var modal = document.getElementById("response-detail-modal");
  if (modal) {
    var detailBody = document.getElementById("response-detail-body");
    var detailMeta = document.getElementById("response-detail-meta");
    var urlTemplate = modal.getAttribute("data-url-template") || "";
    var PLACEHOLDER = "00000000-0000-0000-0000-000000000000";

    function showModal() {
      modal.classList.remove("hidden");
      modal.classList.add("flex");
    }
    function hideModal() {
      modal.classList.add("hidden");
      modal.classList.remove("flex");
    }

    function ringkasan(detail) {
      var badge = detail.kategori && detail.kategori.badge
        ? detail.kategori.badge
        : "bg-brand-100 text-brand-900";
      var label = detail.kategori && detail.kategori.label ? detail.kategori.label : "-";

      var skorText = "Belum terukur";
      if (typeof detail.skor === "number" && isFinite(detail.skor)) {
        skorText = "Skor: " + fmt(detail.skor) + " / " + (detail.max_skor || 21);
      }

      var card = el("div", "grid grid-cols-2 gap-3 sm:grid-cols-4");
      [
        ["ID", detail.resp_id || detail.id],
        ["Waktu", detail.waktu || "-"],
        ["Skor Kecemasan", skorText],
        ["Kategori", label],
      ].forEach(function (item, i) {
        var cell = el("div", "rounded-xl border border-brand-100 bg-brand-50/60 p-3");
        cell.append(el("p", "text-[10px] font-bold uppercase tracking-wide text-brand-700", item[0]));
        if (i === 3) {
          cell.append(el("p", "mt-1 inline-flex rounded-full px-3 py-1 text-xs font-semibold " + badge, item[1]));
        } else {
          cell.append(el("p", "mt-1 truncate text-sm font-extrabold text-brand-900", item[1]));
        }
        card.append(cell);
      });
      return card;
    }

    function skorPertanyaan(jawaban) {
      if (!Array.isArray(jawaban) || !jawaban.length) return null;

      var card = el("div", "mt-6");
      card.append(el("h3", "text-sm font-extrabold uppercase tracking-wide text-brand-700", "Skor Tiap Pertanyaan"));
      var table = el("table", "mt-3 w-full text-left text-sm");

      var thead = el("thead", "text-xs font-bold uppercase text-brand-700");
      var headerRow = el("tr");
      headerRow.append(el("th", "px-2 py-2", "Pertanyaan"));
      headerRow.append(el("th", "px-2 py-2", "Jawaban"));
      headerRow.append(el("th", "px-2 py-2 text-center", "Skor"));
      headerRow.append(el("th", "px-2 py-2", "Section"));
      thead.append(headerRow);
      table.append(thead);

      var tbody = el("tbody");
      jawaban.forEach(function (item) {
        var row = el("tr", "border-t border-brand-100");
        row.append(el("td", "max-w-[16rem] px-2 py-2 font-medium", item.pertanyaan || "-"));
        row.append(el("td", "px-2 py-2", item.jawaban || "-"));
        row.append(el("td", "px-2 py-2 text-center font-bold text-brand-700",
          typeof item.bobot === "number" ? item.bobot : "-"));
        row.append(el("td", "px-2 py-2 text-xs text-brand-900/70",
          item.section || (item.tipe === "symptom" ? "Gejala" : "Faktor") || "-"));
        tbody.append(row);
      });
      table.append(tbody);
      card.append(table);
      return card;
    }

    function peringkatFaktor(peringkat) {
      if (!Array.isArray(peringkat) || !peringkat.length) return null;

      var card = el("div", "mt-6");
      card.append(el("h3", "text-sm font-extrabold uppercase tracking-wide text-brand-700", "Rank Faktor (SAW)"));
      var table = el("table", "mt-3 w-full text-left text-sm");

      var thead = el("thead", "text-xs font-bold uppercase text-brand-700");
      var headerRow = el("tr");
      headerRow.append(el("th", "px-2 py-2 text-center", "Rank"));
      headerRow.append(el("th", "px-2 py-2", "Faktor"));
      headerRow.append(el("th", "px-2 py-2 text-center", "Skor (r)"));
      headerRow.append(el("th", "px-2 py-2 text-center", "Kontribusi (w×r)"));
      thead.append(headerRow);
      table.append(thead);

      var tbody = el("tbody");
      peringkat.forEach(function (item) {
        var factorLabel = item.faktor + (item.dominan ? " (dominan)" : "")
          + (item.fallback ? " (fallback)" : "");
        var scoreText = item.fallback ? "tidak diukur" : fmt(item.skor);
        var contributionText = item.fallback
          ? fmt(item.kontribusi) + " (netral)"
          : fmt(item.kontribusi);

        var row = el("tr", "border-t border-brand-100");
        row.append(el("td", "px-2 py-2 text-center font-bold", "#" + item.peringkat));
        row.append(el("td", "px-2 py-2 font-medium", factorLabel));
        row.append(el("td", "px-2 py-2 text-center", scoreText));
        row.append(el("td", "px-2 py-2 text-center", contributionText));
        tbody.append(row);
      });
      table.append(tbody);
      card.append(table);
      return card;
    }

    function rekomendasi(recs) {
      if (!Array.isArray(recs) || !recs.length) return null;

      var card = el("div", "mt-6");
      card.append(el("h3", "text-sm font-extrabold uppercase tracking-wide text-brand-700", "Rekomendasi"));
      var list = el("ul", "mt-2 list-disc space-y-1 pl-5 text-brand-900/85");
      recs.forEach(function (rec) {
        list.append(el("li", null, rec.teks));
      });
      card.append(list);
      return card;
    }

    function tampilkanGagal(pesan) {
      detailBody.textContent = "";
      detailBody.append(el("p", "rounded-xl bg-red-50 px-4 py-3 text-sm font-semibold text-red-700", pesan));
      detailMeta.textContent = "";
    }

    function muatDetail(responseId) {
      detailBody.textContent = "";
      detailBody.append(el("p", "text-brand-900/70", "Memuat data respons…"));
      detailMeta.textContent = "";
      showModal();

      var url = urlTemplate.replace(PLACEHOLDER, encodeURIComponent(responseId));
      fetch(url, { headers: { "Accept": "application/json" }, credentials: "same-origin" })
        .then(function (res) {
          if (!res.ok) {
            var httpError = new Error("HTTP " + res.status);
            httpError.status = res.status;
            throw httpError;
          }
          // Bila sesi berakhir, server bisa mengembalikan halaman HTML
          // (login) dengan status 200; jangan laporkan itu sebagai sukses.
          return res.json().catch(function () {
            var parseError = new Error("Respons bukan JSON (HTTP " + res.status + ")");
            parseError.status = res.status;
            parseError.notJson = true;
            throw parseError;
          });
        })
        .then(function (detail) {
          try {
            detailBody.textContent = "";
            detailMeta.textContent = (detail.resp_id || detail.id || "") +
              " · " + (detail.waktu || "-") + " · " + (detail.relatif || "");

            detailBody.append(ringkasan(detail));
            var s = skorPertanyaan(detail.jawaban);
            if (s) detailBody.append(s);
            var p = peringkatFaktor(detail.peringkat);
            if (p) detailBody.append(p);
            var r = rekomendasi(detail.rekomendasi);
            if (r) detailBody.append(r);

            if (detail.override_reason) {
              detailBody.append(el("p",
                "mt-6 rounded-lg bg-brand-100 px-4 py-3 text-xs font-semibold text-brand-900",
                "Hasil ini tersimpan dari versi sebelumnya dan memakai aturan khusus (" +
                  detail.override_reason + ")."));
            }
          } catch (err) {
            // Data berhasil diambil; jangan tampilkan pesan "gagal memuat".
            console.error("Gagal menampilkan detail evaluasi", err);
            tampilkanGagal("Detail evaluasi berhasil dimuat, tetapi gagal ditampilkan.");
          }
        })
        .catch(function (err) {
          console.error("Gagal memuat detail evaluasi", err);
          var detail;
          if (err && err.notJson) {
            detail = "Server mengirim halaman non-JSON (kode " + err.status +
              "). Muat ulang halaman lalu masuk kembali.";
          } else if (err && err.status === 404) {
            detail = "Data respons tidak ditemukan.";
          } else if (err && err.status) {
            detail = "Gagal memuat detail evaluasi (kode " + err.status + ").";
          } else {
            detail = "Gagal memuat detail evaluasi: koneksi ke server terputus.";
          }
          tampilkanGagal(detail);
        });
    }

    // Tombol "Detail Evaluasi" pada tabel
    document.querySelectorAll("[data-action='detail']").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var id = btn.getAttribute("data-response-id");
        if (id) muatDetail(id);
      });
    });

    modal.querySelectorAll(".js-response-detail-close").forEach(function (btn) {
      btn.addEventListener("click", hideModal);
    });
    modal.addEventListener("click", function (event) {
      if (event.target === modal) hideModal();
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && !modal.classList.contains("hidden")) hideModal();
    });
  }

  // Grafik tren: data hanya dibaca dari json_script, tidak dihitung di sini
  var dataEl = document.getElementById("trend-data");
  var canvas = document.getElementById("trend-chart");
  if (!dataEl || !canvas || typeof Chart === "undefined") return;

  var trend = JSON.parse(dataEl.textContent);
  var ctx = canvas.getContext("2d");

  var fill = ctx.createLinearGradient(0, 0, 0, 288);
  fill.addColorStop(0, "rgba(61, 92, 46, 0.22)");
  fill.addColorStop(1, "rgba(61, 92, 46, 0)");

  var maxValue = Math.max.apply(null, trend.values);
  // Beri ruang di atas titik tertinggi agar label tidak terpotong
  var yMax = Math.ceil((maxValue * 1.25) / 10) * 10;

  // Label bubble di titik tertinggi, seperti "184 Responden" di Figma
  var peakPlugin = {
    id: "peakLabel",
    afterDatasetsDraw: function (chart) {
      var idx = trend.peak_index;
      var point = chart.getDatasetMeta(0).data[idx];
      if (!point) return;

      var c = chart.ctx;
      var text = trend.values[idx] + " Responden";
      c.save();
      c.font = "600 13px 'Plus Jakarta Sans', sans-serif";
      var w = c.measureText(text).width + 24;
      var h = 30;
      var x = point.x - w / 2;
      var y = point.y - h - 18;

      // Jangan keluar dari kiri/kanan canvas
      x = Math.max(4, Math.min(x, chart.width - w - 4));
      y = Math.max(4, y);

      c.fillStyle = "#3D5C2E";
      c.beginPath();
      c.roundRect(x, y, w, h, 15);
      c.fill();

      c.fillStyle = "#FFFFFF";
      c.textAlign = "center";
      c.textBaseline = "middle";
      c.fillText(text, x + w / 2, y + h / 2);
      c.restore();
    }
  };

  new Chart(canvas, {
    type: "line",
    data: {
      labels: trend.labels,
      datasets: [{
        data: trend.values,
        borderColor: "#3D5C2E",
        borderWidth: 3,
        backgroundColor: fill,
        fill: true,
        tension: 0.4,
        pointRadius: 6,
        pointHoverRadius: 8,
        pointBackgroundColor: "#FFFFFF",
        pointBorderColor: "#3D5C2E",
        pointBorderWidth: 3
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      // Ruang kosong di atas grafik untuk label bubble
      layout: { padding: { top: 56, right: 8 } },
      plugins: { legend: { display: false } },
      scales: {
        x: {
          grid: { display: false },
          ticks: { color: "#3D5C2E", font: { weight: "600" } }
        },
        y: {
          beginAtZero: false,
          suggestedMin: 0,
          suggestedMax: yMax,
          grid: { color: "rgba(61, 92, 46, 0.08)" },
          ticks: { color: "#3D5C2E" }
        }
      }
    },
    plugins: [peakPlugin]
  });
})();