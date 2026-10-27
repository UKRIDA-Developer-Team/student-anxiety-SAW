(function () {
  "use strict";

  // Filter kategori dan kepuasan langsung diterapkan saat dipilih
  var form = document.getElementById("feedback-filter");
  if (!form) return;

  form.querySelectorAll("select[data-autosubmit]").forEach(function (el) {
    el.addEventListener("change", function () { form.submit(); });
  });
})();