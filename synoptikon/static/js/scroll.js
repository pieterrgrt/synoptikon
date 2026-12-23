// Scrollregie: onderdelen komen op hun plek terwijl je scrolt, heen en terug, met een lichte naloop.
// De scroll zelf blijft van de browser. Elk onderdeel krijgt --p (0 onderaan het scherm, 1 op zijn plek);
// app.css bepaalt wat het ermee doet. Zonder JavaScript of met minder beweging staat alles op zijn plek.
// Wettekst doet niet mee: die staat stil.
(function () {
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches || !('IntersectionObserver' in window)) return;
  var WAT = '.vraaglijst > li, .ruggen, .voorkant, .voorkant-getallen > div, .dekking-raster > li, .dekking-balken > li';
  var dichtbij = new Set(), doel = window.scrollY, y = doel, vorig = -1, loopt = false;
  function klem(x) { return Math.max(0, Math.min(1, x)); }
  function zacht(x) { x = klem(x); return x * x * (3 - 2 * x); }

  function stap() {
    y += (doel - y) * .24;
    if (Math.abs(doel - y) < .4) y = doel;
    if (y !== vorig) {
      vorig = y;
      var vh = window.innerHeight, vw = window.innerWidth, na = doel - y;
      var rest = document.documentElement.scrollHeight - vh - y;  // onderaan de pagina staat alles op zijn plek
      // eerst alles meten, dan pas schrijven; gemeten wordt steeds iets dat zelf niet verschuift
      var rij = [];
      dichtbij.forEach(function (el) {
        var boven = el.getBoundingClientRect().top + na;
        if (!el.classList.contains('ruggen')) { rij.push([el, boven]); return; }
        // Een plank: de ruggen komen van links naar rechts omhoog. Wat buiten beeld staat, blijft staan.
        for (var i = 0; i < el.children.length; i++) {
          var links = el.children[i].getBoundingClientRect().left;
          if (links > vw) break;
          rij.push([el.children[i], boven + klem(links / vw) * vh * .12]);
        }
      });
      rij.forEach(function (x) {
        var p = Math.max(zacht((vh - x[1]) / (vh * .3)), klem(1 - rest / 90)).toFixed(3);
        if (x[0].style.getPropertyValue('--p') !== p) x[0].style.setProperty('--p', p);
      });
    }
    loopt = y !== doel;
    if (loopt) requestAnimationFrame(stap);
  }
  function wek() {
    doel = window.scrollY;
    if (!loopt) { loopt = true; requestAnimationFrame(stap); }
  }
  function opnieuw() { vorig = -1; wek(); }

  var kijk = new IntersectionObserver(function (gezien) {
    gezien.forEach(function (g) {
      if (g.isIntersecting) dichtbij.add(g.target);
      else { dichtbij.delete(g.target); g.target.style.removeProperty('--p'); }
    });
    opnieuw();
  }, { rootMargin: '120px 0px' });
  document.querySelectorAll(WAT).forEach(function (el) { kijk.observe(el); });
  window.addEventListener('scroll', wek, { passive: true });
  window.addEventListener('resize', opnieuw);

  // Sprongen binnen de pagina lopen vloeiend, behalve over grote afstand (een heel wetboek).
  // Alleen tijdens de sprong: positie.js en app.js zetten de scrollstand juist in één keer.
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[href^="#"]');
    if (!a || e.defaultPrevented || a.hash.length < 2) return;
    var naar = document.getElementById(decodeURIComponent(a.hash.slice(1)));
    if (!naar || Math.abs(naar.getBoundingClientRect().top) > 6 * window.innerHeight) return;
    var html = document.documentElement;
    html.style.scrollBehavior = 'smooth';
    setTimeout(function () { html.style.scrollBehavior = ''; }, 1000);
  });
})();
