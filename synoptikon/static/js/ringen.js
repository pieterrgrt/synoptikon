// Ringen rond de wereldbol op de openbare voorkant (wachtlijst.html): artikelen uit de database op schuine banen,
// één ring per laag van het recht (services/voorkant.py). Kaartjes aan de voorkant liggen boven het canvas van de
// bol, kaartjes aan de achterkant eronder, zodat de bol ze afdekt. De maat komt van bol.js ('bol:maat').
// - tikken op een kaartje zet de ringen stil en toont het artikel; nog eens tikken of 'Sluiten' laat ze verder draaien;
// - bij 'minder beweging' staan de ringen stil, alles blijft aan te tikken.
(function () {
  var fig = document.querySelector('[data-ringen]');
  var dataEl = document.getElementById('ringen-data');
  if (!fig || !dataEl) return;
  var data = JSON.parse(dataEl.textContent);
  var achter = fig.querySelector('.ringen-achter'), voor = fig.querySelector('.ringen-voor');
  var paneel = document.querySelector('[data-ring-paneel]');
  var rustig = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  var NS = 'http://www.w3.org/2000/svg';
  var KANTEL = -10 * Math.PI / 180, PLAT = 0.22;
  // Per laag: straal (× R van de bol), snelheid (rad/s), hoeveel kaartjes op een smal en een breed scherm.
  var LAGEN = {
    nationaal: { straal: 1.4, vaart: 0.045, smal: 4, breed: 6 },
    europees: { straal: 1.75, vaart: -0.03, smal: 3, breed: 5 },
    internationaal: { straal: 2.1, vaart: 0.02, smal: 3, breed: 4 }
  };
  var geom = { cx: 0, cy: 0, R: 0 }, banen = [], stil = false, gekozen = null;

  function svg(laag) {
    var s = document.createElementNS(NS, 'svg'); s.setAttribute('class', 'ring-lijnen'); s.setAttribute('aria-hidden', 'true');
    laag.appendChild(s); return s;
  }
  var lijnAchter = svg(achter), lijnVoor = svg(voor);

  function bouw() {
    banen.forEach(function (b) { b.kaarten.forEach(function (k) { k.el.remove(); }); b.pA.remove(); b.pV.remove(); });
    banen = [];
    var breed = fig.clientWidth >= 720;
    Object.keys(LAGEN).forEach(function (naam) {
      var lijst = data[naam]; if (!lijst || !lijst.length) return;
      var L = LAGEN[naam], n = Math.min(lijst.length, breed ? L.breed : L.smal);
      var b = { naam: naam, L: L, hoek: Math.random() * 6.28, kaarten: [] };
      b.pA = document.createElementNS(NS, 'path'); b.pA.setAttribute('class', 'ring-lijn ring-' + naam); lijnAchter.appendChild(b.pA);
      b.pV = document.createElementNS(NS, 'path'); b.pV.setAttribute('class', 'ring-lijn ring-' + naam); lijnVoor.appendChild(b.pV);
      for (var i = 0; i < n; i++) {
        var a = lijst[i], el = document.createElement('button');
        el.type = 'button'; el.className = 'ring-kaart ring-' + naam;
        el.setAttribute('aria-label', a.ref + ': ' + a.regel);
        el.innerHTML = '<span class="ring-ref"><span class="ring-code">' + esc(a.code) + '</span> ' + esc(a.ref) + '</span>' +
          '<span class="ring-regel" lang="' + esc(a.taal || '') + '">' + esc(a.regel) + '</span>';
        (function (a, el) { el.addEventListener('click', function () { kies(a, el); }); })(a, el);
        b.kaarten.push({ el: el, fase: i / n * 2 * Math.PI, a: a });
      }
      banen.push(b);
    });
    plaats();
  }

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  // Punt op de baan bij hoek t: [x, y, diepte]; diepte > 0 = voor de bol.
  function punt(r, t) {
    var x = r * Math.cos(t), y = r * PLAT * Math.sin(t);
    return [geom.cx + x * Math.cos(KANTEL) - y * Math.sin(KANTEL), geom.cy + x * Math.sin(KANTEL) + y * Math.cos(KANTEL), Math.sin(t)];
  }
  function boog(r, van, tot) {
    var d = '', stap = (tot - van) / 48;
    for (var i = 0; i <= 48; i++) { var p = punt(r, van + i * stap); d += (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1); }
    return d;
  }

  function plaats() {
    if (!geom.R) return;
    banen.forEach(function (b) {
      var r = geom.R * b.L.straal;
      b.pV.setAttribute('d', boog(r, 0, Math.PI));          // onderste helft: naar de kijker toe
      b.pA.setAttribute('d', boog(r, Math.PI, 2 * Math.PI)); // bovenste helft: achter de bol langs
      b.kaarten.forEach(function (k) {
        var p = punt(r, b.hoek + k.fase), diep = p[2];
        var laag = diep >= 0 ? voor : achter;
        if (k.el.parentNode !== laag) laag.appendChild(k.el);
        var s = 0.78 + 0.22 * (diep + 1) / 2;
        // binnen het beeld houden: op een smal scherm loopt de buitenste baan anders over de rand
        var half = (k.el.offsetWidth || 0) * s / 2 + 4, x = Math.max(half, Math.min(fig.clientWidth - half, p[0]));
        k.el.style.transform = 'translate(' + x.toFixed(1) + 'px,' + p[1].toFixed(1) + 'px) translate(-50%,-50%) scale(' + s.toFixed(3) + ')';
        k.el.style.opacity = (0.55 + 0.45 * (diep + 1) / 2).toFixed(2);
        k.el.style.zIndex = Math.round((diep + 1) * 50);
      });
    });
  }

  var vorig = 0, zichtbaar = true;
  function beeld(nu) {
    var dt = vorig ? Math.min(0.05, (nu - vorig) / 1000) : 0; vorig = nu;
    if (!stil && !rustig && zichtbaar && !document.hidden) {
      banen.forEach(function (b) { b.hoek += b.L.vaart * dt; });
      plaats();
    }
    requestAnimationFrame(beeld);
  }

  function kies(a, el) {
    if (gekozen === el) return sluit();
    if (gekozen) gekozen.classList.remove('is-gekozen');
    gekozen = el; el.classList.add('is-gekozen'); stil = true;
    var T = data.tekst;
    paneel.hidden = false;
    paneel.innerHTML = '<p class="ring-paneel-kop"><span class="ring-code">' + esc(a.code) + '</span> <b>' + esc(a.ref) + '</b>' +
      (a.thema ? ' <span class="stil">· ' + esc(a.thema) + '</span>' : '') + '</p>' +
      '<p class="ring-paneel-tekst" lang="' + esc(a.taal || '') + '">' + esc(a.tekst).replace(/\n+/g, '<br>') + '</p>' +
      '<p class="ring-paneel-voet">' + (a.url ? '<a href="' + esc(a.url) + '" target="_blank" rel="noopener">' + esc(T.bron) + '</a> · ' : '') +
      '<button type="button" class="knop-tekst" data-sluit>' + esc(T.sluiten) + '</button></p>';
  }
  function sluit() {
    if (gekozen) gekozen.classList.remove('is-gekozen');
    gekozen = null; stil = false; paneel.hidden = true; paneel.innerHTML = '';
  }
  paneel.addEventListener('click', function (e) { if (e.target.closest('[data-sluit]')) sluit(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && gekozen) sluit(); });

  fig.addEventListener('bol:maat', function (e) { geom = e.detail; plaats(); });
  var breedNu = null;
  new ResizeObserver(function () { var b = fig.clientWidth >= 720; if (b !== breedNu) { breedNu = b; bouw(); } }).observe(fig);
  if ('IntersectionObserver' in window) new IntersectionObserver(function (e) { zichtbaar = e[0].isIntersecting; }).observe(fig);
  requestAnimationFrame(beeld);
})();
