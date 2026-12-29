/* WatKostDePolitiek.be — "Rapport op maat".
   Het enige script van de site; het laadt alleen op de profielpagina's,
   de shoppagina (rapport.html) en de voorbeeldrapportpagina.
   De selectie staat uitsluitend in de browser van de bezoeker
   (localStorage, sleutel "wkdp-cart-v1") en gaat nooit naar een server.
   Betalen is nog niet actief (prototype). */
(function () {
  "use strict";
  var STR = {"nl": {"nav_shop": "Rapport op maat", "shop_empty": "Je mandje is nog leeg. Vink op een profiel een blok aan om te beginnen.", "shop_subtotal": "Subtotaal", "shop_total": "Totaal", "shop_min_note": "Minimum van € 4,95 per rapport toegepast", "shop_max_note": "Maximum van € 19,95 per rapport toegepast", "shop_remove": "Verwijder", "shop_size_compact": "Compact stuk", "shop_size_extended": "Uitgebreid stuk", "shop_full_profile": "Volledige profiel", "report_toc": "Inhoud", "report_prices": "Prijsopbouw", "report_prototype": "Voorbeeldrapport — prototype, nog niet betaald", "report_empty": "Er is nog geen selectie. Ga naar een profiel en vink de blokken aan die je in je rapport wil.", "report_generated": "Samengesteld op"}, "fr": {"nav_shop": "Rapport sur mesure", "shop_empty": "Votre panier est encore vide. Cochez un bloc sur un profil pour commencer.", "shop_subtotal": "Sous-total", "shop_total": "Total", "shop_min_note": "Minimum de 4,95 € par rapport appliqué", "shop_max_note": "Maximum de 19,95 € par rapport appliqué", "shop_remove": "Retirer", "shop_size_compact": "Pièce compacte", "shop_size_extended": "Pièce détaillée", "shop_full_profile": "Profil complet", "report_toc": "Contenu", "report_prices": "Détail du prix", "report_prototype": "Rapport d'exemple — prototype, non payé", "report_empty": "Aucune sélection pour le moment. Allez sur un profil et cochez les blocs que vous voulez dans votre rapport.", "report_generated": "Composé le"}, "de": {"nav_shop": "Bericht nach Maß", "shop_empty": "Ihr Warenkorb ist noch leer. Haken Sie auf einem Profil einen Block an, um zu beginnen.", "shop_subtotal": "Zwischensumme", "shop_total": "Gesamt", "shop_min_note": "Minimum von 4,95 € pro Bericht angewendet", "shop_max_note": "Maximum von 19,95 € pro Bericht angewendet", "shop_remove": "Entfernen", "shop_size_compact": "Kompaktes Stück", "shop_size_extended": "Ausführliches Stück", "shop_full_profile": "Vollständiges Profil", "report_toc": "Inhalt", "report_prices": "Preisaufstellung", "report_prototype": "Beispielbericht — Prototyp, nicht bezahlt", "report_empty": "Noch keine Auswahl. Gehen Sie zu einem Profil und haken Sie die Blöcke an, die Sie in Ihrem Bericht wollen.", "report_generated": "Zusammengestellt am"}, "en": {"nav_shop": "Tailored report", "shop_empty": "Your cart is still empty. Tick a block on a profile to get started.", "shop_subtotal": "Subtotal", "shop_total": "Total", "shop_min_note": "Minimum of € 4.95 per report applied", "shop_max_note": "Maximum of € 19.95 per report applied", "shop_remove": "Remove", "shop_size_compact": "Compact item", "shop_size_extended": "Detailed item", "shop_full_profile": "Full profile", "report_toc": "Contents", "report_prices": "Price breakdown", "report_prototype": "Sample report — prototype, not paid", "report_empty": "No selection yet. Go to a profile and tick the blocks you want in your report.", "report_generated": "Compiled on"}};
  var LANG = document.documentElement.lang || "nl";
  var S = STR[LANG] || STR.nl || {};
  var MIN = 495, MAX = 1995;
  var KEY = "wkdp-cart-v1";
  var scriptEl = document.currentScript;
  var ASSETS = scriptEl ? scriptEl.src.replace(/shop\.js.*$/, "") : "assets/";
  var catalog = null;

  function esc(s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }
  function loadCart() {
    try {
      var v = JSON.parse(localStorage.getItem(KEY) || "[]");
      if (!Array.isArray(v)) return [];
      var seen = {}, out = [];
      v.forEach(function (id) {
        if (typeof id === "string" && !seen[id]) { seen[id] = 1; out.push(id); }
      });
      return out;
    } catch (e) { return []; }
  }
  function saveCart() {
    try { localStorage.setItem(KEY, JSON.stringify(cart)); } catch (e) {}
  }
  var cart = loadCart();

  function money(cents) {
    var neg = cents < 0; cents = Math.abs(cents);
    var euros = Math.floor(cents / 100), rest = cents % 100;
    var e = String(euros).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    return (neg ? "-" : "") + "€ " + e + "," + (rest < 10 ? "0" : "") + rest;
  }
  function totals(ids) {
    var sub = 0;
    ids.forEach(function (id) {
      var it = catalog && catalog.items[id];
      if (it) sub += it.price_cents;
    });
    var total = sub, note = "";
    if (sub > 0 && sub < MIN) { total = MIN; note = "min"; }
    if (sub > MAX) { total = MAX; note = "max"; }
    return { subtotal: sub, total: total, note: note };
  }
  function slugOf(id) { return id.split(":")[0]; }
  function updateBadge() {
    document.querySelectorAll("[data-cart-count]").forEach(function (el) {
      el.textContent = String(cart.length);
      el.hidden = cart.length === 0;
    });
  }
  function syncChecks() {
    document.querySelectorAll(".shop-check").forEach(function (cb) {
      cb.checked = cart.indexOf(cb.getAttribute("data-shop-id")) >= 0;
    });
  }
  function setItem(id, on) {
    var slug = slugOf(id), isFull = id.slice(-5) === ":full";
    if (on) {
      if (isFull) {
        cart = cart.filter(function (x) { return slugOf(x) !== slug; });
      } else {
        cart = cart.filter(function (x) { return x !== slug + ":full"; });
      }
      if (cart.indexOf(id) < 0) cart.push(id);
    } else {
      cart = cart.filter(function (x) { return x !== id; });
    }
    saveCart(); updateBadge(); syncChecks();
  }
  function fetchJson(url) {
    return fetch(url).then(function (r) {
      if (!r.ok) throw new Error(url);
      return r.json();
    });
  }
  function hideJsNote() {
    var note = document.querySelector("[data-shop-js-note]");
    if (note) note.hidden = true;
  }

  /* Profielpagina's: de vinkjes bij de blokken. */
  if (document.querySelector(".shop-check")) {
    syncChecks();
    document.querySelectorAll(".shop-check").forEach(function (cb) {
      cb.addEventListener("change", function () {
        setItem(cb.getAttribute("data-shop-id"), cb.checked);
      });
    });
  }
  updateBadge();

  /* Shoppagina: het mandje. */
  var cartItems = document.getElementById("cart-items");
  if (cartItems) {
    hideJsNote();
    fetchJson(ASSETS + "shop/catalog.json").then(function (cat) {
      catalog = cat; MIN = cat.min_cents; MAX = cat.max_cents;
      renderCart();
    }).catch(function () {});
    var clearBtn = document.getElementById("cart-clear");
    if (clearBtn) clearBtn.addEventListener("click", function () {
      cart = []; saveCart(); updateBadge(); renderCart();
    });
  }
  function sizeLabel(it) {
    if (it.size === "full") return S.shop_full_profile;
    return it.size === "compact" ? S.shop_size_compact : S.shop_size_extended;
  }
  function renderCart() {
    if (!catalog || !cartItems) return;
    var totalsEl = document.getElementById("cart-totals");
    cartItems.innerHTML = "";
    if (cart.length === 0) {
      var p = document.createElement("p");
      p.className = "note"; p.textContent = S.shop_empty;
      cartItems.appendChild(p);
      if (totalsEl) totalsEl.innerHTML = "";
      return;
    }
    cart.forEach(function (id) {
      var it = catalog.items[id]; if (!it) return;
      var row = document.createElement("div"); row.className = "cart-item";
      var main = document.createElement("div"); main.className = "cart-item-main";
      var title = document.createElement("p"); title.className = "cart-item-title";
      title.textContent = it.person + " — " + (it.titles[LANG] || it.titles.nl || "");
      var sub = document.createElement("p"); sub.className = "note";
      sub.textContent = sizeLabel(it) + " · " + money(it.price_cents);
      main.appendChild(title); main.appendChild(sub);
      var btn = document.createElement("button");
      btn.type = "button"; btn.className = "btn-remove"; btn.textContent = S.shop_remove;
      btn.addEventListener("click", function () {
        cart = cart.filter(function (x) { return x !== id; });
        saveCart(); updateBadge(); renderCart();
      });
      row.appendChild(main); row.appendChild(btn);
      cartItems.appendChild(row);
    });
    var tt = totals(cart);
    var h = '<div class="cart-totals-box">'
      + '<p><span>' + esc(S.shop_subtotal) + "</span><strong>" + money(tt.subtotal) + "</strong></p>";
    if (tt.note === "min") h += '<p class="note">' + esc(S.shop_min_note) + "</p>";
    if (tt.note === "max") h += '<p class="note">' + esc(S.shop_max_note) + "</p>";
    h += '<p class="cart-grand"><span>' + esc(S.shop_total) + "</span><strong>"
      + money(tt.total) + "</strong></p></div>";
    if (totalsEl) totalsEl.innerHTML = h;
  }

  /* Voorbeeldrapportpagina: het rapport uit de selectie samenstellen. */
  var reportRoot = document.getElementById("report-root");
  if (reportRoot) {
    hideJsNote();
    var printBtn = document.getElementById("report-print");
    if (printBtn) printBtn.addEventListener("click", function () { window.print(); });
    fetchJson(ASSETS + "shop/catalog.json").then(function (cat) {
      catalog = cat; MIN = cat.min_cents; MAX = cat.max_cents;
      if (cart.length === 0) {
        reportRoot.innerHTML = '<p class="note">' + esc(S.report_empty) + "</p>";
        return null;
      }
      var slugs = [];
      cart.forEach(function (id) {
        var s = slugOf(id);
        if (slugs.indexOf(s) < 0) slugs.push(s);
      });
      var files = {};
      return Promise.all(slugs.map(function (s) {
        return fetchJson(ASSETS + "shop/" + LANG + "/" + s + ".json")
          .then(function (d) { files[s] = d; });
      })).then(function () { renderReport(files); });
    }).catch(function () {
      reportRoot.innerHTML = '<p class="note">' + esc(S.report_empty) + "</p>";
    });
  }
  function renderReport(files) {
    var chosen = [];
    cart.forEach(function (id) {
      var slug = slugOf(id), data = files[slug];
      if (!data) return;
      if (id.slice(-5) === ":full") {
        Object.keys(data.blocks).forEach(function (key) {
          var b = data.blocks[key];
          chosen.push({ person: data.name, title: b.title, html: b.html });
        });
      } else {
        var b = data.blocks[id.slice(slug.length + 1)];
        if (b) chosen.push({ person: data.name, title: b.title, html: b.html });
      }
    });
    var locales = { nl: "nl-BE", fr: "fr-BE", de: "de-BE", en: "en-GB" };
    var dateStr = new Date().toLocaleDateString(locales[LANG] || "nl-BE");
    var h = '<div class="report-cover"><h1>' + esc(S.nav_shop) + "</h1>"
      + '<p class="report-proto">' + esc(S.report_prototype) + "</p>"
      + "<p>" + esc(S.report_generated) + ": " + esc(dateStr) + "</p></div>";
    h += '<section class="report-toc"><h2>' + esc(S.report_toc) + "</h2><ol>";
    chosen.forEach(function (c) {
      h += "<li>" + esc(c.person) + " — " + esc(c.title) + "</li>";
    });
    h += "</ol></section>";
    chosen.forEach(function (c) {
      h += '<section class="report-block"><h2>' + esc(c.person) + " — "
        + esc(c.title) + "</h2>" + c.html + "</section>";
    });
    var tt = totals(cart);
    h += '<section class="report-prices"><h2>' + esc(S.report_prices) + "</h2><table><tbody>";
    cart.forEach(function (id) {
      var it = catalog.items[id]; if (!it) return;
      h += "<tr><td>" + esc(it.person) + " — " + esc(it.titles[LANG] || it.titles.nl || "")
        + "</td><td class='num'>" + money(it.price_cents) + "</td></tr>";
    });
    h += "<tr><td>" + esc(S.shop_subtotal) + "</td><td class='num'>" + money(tt.subtotal) + "</td></tr>";
    if (tt.note === "min") h += '<tr><td colspan="2" class="note">' + esc(S.shop_min_note) + "</td></tr>";
    if (tt.note === "max") h += '<tr><td colspan="2" class="note">' + esc(S.shop_max_note) + "</td></tr>";
    h += '<tr class="sum"><td>' + esc(S.shop_total) + "</td><td class='num'>" + money(tt.total) + "</td></tr>";
    h += "</tbody></table></section>";
    reportRoot.innerHTML = h;
    reportRoot.querySelectorAll("table").forEach(function (tbl) {
      var wrap = document.createElement("div");
      wrap.className = "table-scroll";
      tbl.parentNode.insertBefore(wrap, tbl);
      wrap.appendChild(tbl);
    });
  }
})();
