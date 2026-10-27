(function () {
  "use strict";

  var KEY = "portal-scroll";

  // Mencegah browser mengembalikan scroll ke atas dengan caranya sendiri
  if ("scrollRestoration" in history) {
    history.scrollRestoration = "manual";
  }

  function save() {
    try {
      sessionStorage.setItem(KEY, JSON.stringify({
        path: location.pathname,
        y: window.scrollY
      }));
    } catch (e) { /* storage tidak tersedia: lewati */ }
  }

  // Link yang memuat ulang halaman yang sama: link ber-data-keep-scroll, atau link query (?...)
  document.addEventListener("click", function (e) {
    var a = e.target.closest("a[href]");
    if (!a) return;
    var href = a.getAttribute("href");
    if (a.hasAttribute("data-keep-scroll") || href.charAt(0) === "?") {
      save();
    }
  }, true);

  // Filter select yang langsung mengirim form
  document.addEventListener("change", function (e) {
    if (e.target.matches && e.target.matches("select[data-autosubmit]")) {
      save();
    }
  }, true);

  // Pulihkan posisi scroll setelah halaman siap, lalu hapus agar tidak terulang
  window.addEventListener("load", function () {
    var raw;
    try {
      raw = sessionStorage.getItem(KEY);
      sessionStorage.removeItem(KEY);
    } catch (e) { return; }
    if (!raw) return;

    var state;
    try { state = JSON.parse(raw); } catch (e) { return; }
    if (state.path !== location.pathname) return;

    window.scrollTo(0, state.y);
  });
})();