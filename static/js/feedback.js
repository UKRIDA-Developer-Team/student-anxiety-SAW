(function ($) {
  "use strict";
  var $form = $("#feedback-form");
  if (!$form.length) return;
  var $msg = $("#form-message");

  function show(text, kind) {
    var cls = kind === "error" ? "bg-red-50 text-red-700" : "bg-brand-100 text-brand-900";
    $msg.attr("class", "mt-4 rounded-lg px-4 py-3 text-sm " + cls).text(text);
  }

  $("#message").on("input", function () { $("#char-count").text(this.value.length); });

  $("#reset-btn").on("click", function () {
    $form[0].reset();
    $("#char-count").text(0);
    $msg.attr("class", "hidden").text("");
  });

  $form.on("submit", function (e) {
    e.preventDefault();
    var data = {
      name: $.trim($form.find("[name=name]").val()),
      email: $.trim($form.find("[name=email]").val()),
      category: $form.find("[name=category]:checked").val(),
      rating: $form.find("[name=rating]:checked").val(),
      message: $.trim($("#message").val()),
    };
    if (!data.category || !data.rating || !data.message) {
      show("Mohon pilih kategori, tingkat kepuasan, dan tuliskan masukan Anda.", "error");
      return;
    }
    var url = $form.data("submit-url");
    if (!url) {
      show("Mode pratinjau: formulir valid, tetapi endpoint pengiriman belum dihubungkan.", "info");
      return;
    }
    var $btn = $("#submit-btn").prop("disabled", true).text("Mengirim...");
    $.ajax({ url: url, method: "POST", contentType: "application/json", dataType: "json", data: JSON.stringify(data) })
      .done(function () { $form[0].reset(); $("#char-count").text(0); show("Terima kasih, masukan Anda telah terkirim.", "info"); })
      .fail(function (xhr) {
        show((xhr.responseJSON && xhr.responseJSON.detail) || "Gagal mengirim. Silakan coba lagi.", "error");
      })
      .always(function () { $btn.prop("disabled", false).text("Kirim Umpan Balik"); });
  });
})(jQuery);
