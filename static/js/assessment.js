(function ($) {
  "use strict";
  var $form = $("#assessment-form");
  if (!$form.length) return;

  var $cards = $(".question-card");
  var total = $cards.length;
  var $msg = $("#form-message");

  function showMessage(text, kind) {
    var cls = {
      error: "bg-red-50 text-red-700",
      info: "bg-brand-100 text-brand-900",
    }[kind || "info"];
    $msg.attr("class", "mt-4 rounded-lg px-4 py-3 text-sm " + cls).text(text);
  }
  function clearMessage() { $msg.attr("class", "hidden").text(""); }

  function getCookie(name) {
    var match = document.cookie.match(new RegExp("(^|;\\s*)" + name + "=([^;]*)"));
    return match ? decodeURIComponent(match[2]) : "";
  }

  function updateProgress() {
    var answered = $cards.filter(function () {
      return $(this).find("input:checked").length > 0;
    }).length;
    $("#answered-count").text(answered);
    $("#progress-bar").css("width", (total ? (answered / total) * 100 : 0) + "%");
    $("#progress-track").attr("aria-valuenow", answered);
  }

  $form.on("change", "input[type=radio]", function () {
    $(this).closest(".question-card").removeClass("border-red-400 ring-2 ring-red-200");
    clearMessage();
    updateProgress();
  });

  $("#reset-btn").on("click", function () {
    $form[0].reset();
    $cards.removeClass("border-red-400 ring-2 ring-red-200");
    clearMessage();
    updateProgress();
  });

  $form.on("submit", function (e) {
    e.preventDefault();
    clearMessage();

    var answers = {};
    var missing = [];
    $cards.each(function () {
      var value = $(this).find("input:checked").val();
      if (value === undefined) { missing.push(this); }
      else { answers[$(this).data("question")] = Number(value); }
    });

    if (missing.length) {
      $(missing).addClass("border-red-400 ring-2 ring-red-200");
      showMessage("Masih ada " + missing.length + " pertanyaan yang belum dijawab.", "error");
      missing[0].scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }

    var url = $form.data("submit-url");
    if (!url) {
      // Mode pratinjau: endpoint submit belum ditetapkan (lihat ASSESSMENT_SUBMIT_URL di settings).
      showMessage("Mode pratinjau: semua pertanyaan terjawab, tetapi endpoint pengiriman belum dihubungkan.", "info");
      return;
    }

    var $btn = $("#submit-btn").prop("disabled", true).text("Memproses...");
    $.ajax({
      url: url,
      method: "POST",
      contentType: "application/json",
      dataType: "json",
      headers: { "X-CSRFToken": getCookie("csrftoken") },
      data: JSON.stringify({ answers: answers }),
    })
      .done(function (res) {
        // Backend mengembalikan redirect_url atau run_id; hanya satu yang perlu didukung nanti.
        if (res.redirect_url) { window.location.href = res.redirect_url; }
        else if (res.run_id) { window.location.href = "/result/" + res.run_id + "/"; }
        else { showMessage("Jawaban terkirim.", "info"); $btn.prop("disabled", false).text("Lihat Hasil Analisis"); }
      })
      .fail(function (xhr) {
        var d = xhr.responseJSON && (xhr.responseJSON.detail || JSON.stringify(xhr.responseJSON));
        showMessage(d || "Terjadi kesalahan. Silakan coba lagi.", "error");
        $btn.prop("disabled", false).text("Lihat Hasil Analisis");
      });
  });

  updateProgress();
})(jQuery);
