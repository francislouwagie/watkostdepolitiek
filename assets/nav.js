// Navigatiebalk: schuif bij het laden automatisch mee, zodat het actieve
// item links in de balk staat (op de plek van het eerste item) en de
// volgende items ernaast in beeld komen. Zo is op smalle schermen, waar
// de balk horizontaal schuift, meteen duidelijk dat er nog meer keuzes
// achter zitten. Op brede schermen, waar alles past, gebeurt er niets.
// Geen tracking, geen externe verzoeken.
(function () {
  var nav = document.querySelector(".main-nav");
  if (!nav) return;
  var active = nav.querySelector(".nav-link.active");
  if (!active) return;
  // Alleen schuiven als de balk echt overloopt.
  if (nav.scrollWidth <= nav.clientWidth) return;
  var delta = active.getBoundingClientRect().left -
    nav.getBoundingClientRect().left;
  if (delta > 0) nav.scrollLeft += delta;
})();

// Hoofdstukmenu's: er staat hoogstens één paneel tegelijk open. Zodra een
// hoofdstuk opent, sluiten de andere; een klik buiten de navigatie of de
// Escape-toets sluit alles. De panelen zelf hangen via CSS aan de balk
// (volle breedte, recht eronder), niet meer aan hun eigen knop.
(function () {
  var groups = document.querySelectorAll(".nav-group");
  if (!groups.length) return;
  function closeOthers(openGroup) {
    groups.forEach(function (g) {
      if (g !== openGroup) g.removeAttribute("open");
    });
  }
  function closeAll() {
    groups.forEach(function (g) { g.removeAttribute("open"); });
  }
  groups.forEach(function (g) {
    g.addEventListener("toggle", function () {
      if (g.open) closeOthers(g);
    });
  });
  document.addEventListener("click", function (e) {
    if (!e.target.closest(".main-nav")) closeAll();
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") closeAll();
  });
})();
