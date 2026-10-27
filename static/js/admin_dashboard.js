(function () {
  "use strict";

  // Filter klasifikasi langsung dikirim saat dipilih
  document.querySelectorAll("select[data-autosubmit]").forEach(function (el) {
    el.addEventListener("change", function () { el.form.submit(); });
  });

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