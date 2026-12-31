/* WatKostDePolitiek.be — zoekbalk burgemeesters.
   Eigen script, alleen op de burgemeesterspagina's. De index is een
   lokaal bestand van de site zelf; er gaat niets naar een server. */
(function () {
  "use strict";
  var STR = {"nl": {"mayor_search_none": "Geen burgemeester of gemeente gevonden."}, "fr": {"mayor_search_none": "Aucun bourgmestre ni commune trouvé."}, "de": {"mayor_search_none": "Kein Bürgermeister und keine Gemeinde gefunden."}, "en": {"mayor_search_none": "No mayor or municipality found."}};
  var LANG = document.documentElement.lang || "nl";
  var S = STR[LANG] || STR.nl || {};
  var scriptEl = document.currentScript;
  var ASSETS = scriptEl ? scriptEl.src.replace(/mayor-search\.js.*$/, "") : "assets/";
  var box = document.querySelector("[data-mayor-search]");
  if (!box) return;
  var input = box.querySelector("[data-mayor-input]");
  var results = box.querySelector("[data-mayor-results]");
  var prefix = box.getAttribute("data-href-prefix") || "";
  if (prefix && prefix.slice(-1) !== "/") prefix += "/";
  var index = null, loading = false;

  function esc(s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }
  function norm(s) {
    return String(s).toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
  }
  function loadIndex() {
    if (index || loading) return;
    loading = true;
    fetch(ASSETS + "mayors-index.json").then(function (r) { return r.json(); })
      .then(function (d) { index = d; loading = false; render(); })
      .catch(function () { loading = false; });
  }
  function render() {
    var q = norm(input.value.trim());
    if (!index || q.length < 2) { results.hidden = true; results.innerHTML = ""; return; }
    var hits = [];
    for (var i = 0; i < index.length && hits.length < 8; i++) {
      var e = index[i];
      var pc = String(e.p || "").split(",");
      var pcHit = pc.some(function (c) { return c.indexOf(q) === 0; });
      if (norm(e.n).indexOf(q) >= 0 || norm(e.m).indexOf(q) >= 0 || pcHit) hits.push(e);
    }
    if (!hits.length) {
      results.innerHTML = '<div class="mr-none">' + esc(S.mayor_search_none) + "</div>";
    } else {
      results.innerHTML = hits.map(function (e) {
        var sub = esc(e.m) + (e.p ? " · " + esc(String(e.p).replace(/,/g, ", ")) : "");
        return '<a href="' + esc(prefix + e.r + "/" + e.s + ".html") + '">'
          + '<span class="mr-name">' + esc(e.n) + "</span> "
          + '<span class="mr-sub">' + sub + "</span></a>";
      }).join("");
    }
    results.hidden = false;
  }
  input.addEventListener("focus", loadIndex);
  input.addEventListener("input", function () { loadIndex(); render(); });
  input.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape") { results.hidden = true; }
  });
  document.addEventListener("click", function (ev) {
    if (!box.contains(ev.target)) results.hidden = true;
  });
})();
