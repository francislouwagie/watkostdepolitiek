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
