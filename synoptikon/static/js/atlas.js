// Atlas op de hoofdpagina (_bibliotheek.html): de wereldkaart van de bibliotheek, interactief gemaakt.
// Zonder dit script is de kaart een plaat met links per stelsel; hiermee:
// - zoomen (knoppen, dubbeltik, knijpen, ctrl/⌘ + scrollen) en slepen als er ingezoomd is;
// - tikken op een land opent het paneel ernaast (wetten, artikelen, grootste wetten, link naar het stelsel);
// - een familie in de legenda, of een deel in de Kast (hairline:kies), licht die familie op de kaart op.
(function () {
  var fig = document.querySelector('[data-atlas]');
  var dataEl = document.getElementById('atlas-data');
  if (!fig || !dataEl) return;
  var svg = fig.querySelector('svg');
  var data = JSON.parse(dataEl.textContent);
  var T = data.tekst;
  var paneel = document.querySelector('[data-atlas-paneel]');
  var legendaHTML = paneel.innerHTML;
  var onder = fig.querySelector('[data-atlas-onder]');
  var onderTekst = onder.textContent;
  // Zoals de server ze schrijft (27.505): een punt als duizendtalscheiding, in elke taal.
  var getal = function (n) { return String(Math.round(Number(n))).replace(/\B(?=(\d{3})+(?!\d))/g, '.'); };

  // --- het beeldvlak ------------------------------------------------------------------------------------------
  var vol = svg.getAttribute('data-vak').split(' ').map(Number);   // x, y, b, h van de hele wereld
  var vak = vol.slice();
  var MAX = 12;

  function zet(v) {
    var z = vol[2] / v[2];
    // Niet verder uit dan de wereld, en het vak binnen de wereld houden.
    if (z < 1) { v = vol.slice(); z = 1; }
    if (z > MAX) { var c = [v[0] + v[2] / 2, v[1] + v[3] / 2]; v[2] = vol[2] / MAX; v[3] = vol[3] / MAX; v[0] = c[0] - v[2] / 2; v[1] = c[1] - v[3] / 2; z = MAX; }
    v[0] = Math.min(Math.max(v[0], vol[0]), vol[0] + vol[2] - v[2]);
    v[1] = Math.min(Math.max(v[1], vol[1]), vol[1] + vol[3] - v[3]);
    vak = v;
    svg.setAttribute('viewBox', v.map(function (n) { return n.toFixed(4); }).join(' '));
    svg.style.setProperty('--z', z.toFixed(3));
    fig.classList.toggle('is-ingezoomd', z > 1.01);
    fig.classList.toggle('toon-codes', z >= 2.2);
  }

  // Een schermpunt naar kaarteenheden.
  function kaartpunt(cx, cy) {
    var r = svg.getBoundingClientRect();
    return [vak[0] + (cx - r.left) / r.width * vak[2], vak[1] + (cy - r.top) / r.height * vak[3]];
  }

  function zoom(factor, punt, zacht) {
    var p = punt || [vak[0] + vak[2] / 2, vak[1] + vak[3] / 2];
    var b = vak[2] / factor, h = vak[3] / factor;
    var doel = [p[0] - (p[0] - vak[0]) / factor, p[1] - (p[1] - vak[1]) / factor, b, h];
    if (zacht) beweeg(doel); else zet(doel);
  }

  // Zacht naar een nieuw vak (700 ms, dezelfde curve als de Kast), tenzij minder beweging gevraagd is.
  var anim = null;
  var rustig = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  function beweeg(doel) {
    if (anim) cancelAnimationFrame(anim);
    if (rustig) return zet(doel);
    var van = vak.slice(), t0 = performance.now();
    (function stap(nu) {
      var t = Math.min(1, (nu - t0) / 700), e = 1 - Math.pow(1 - t, 3);
      zet(van.map(function (a, i) { return a + (doel[i] - a) * e; }));
      if (t < 1) anim = requestAnimationFrame(stap); else anim = null;
    })(t0);
  }

  // Naar een land: het vak om het grootste deel ervan, met ruimte eromheen.
  function naarLand(code) {
    var el = svg.querySelector('.wereld-land[data-code="' + code + '"] path');
    if (!el) return;
    var a = svg.querySelector('.wereld-codes text[data-code="' + code + '"]');
    var bb = el.getBBox();
    var c = a ? [Number(a.getAttribute('x')), Number(a.getAttribute('y'))] : [bb.x + bb.width / 2, bb.y + bb.height / 2];
    // Landen met verre gebiedsdelen (Frankrijk, de VS) hebben een te groot vak: dan het anker met een vaste maat.
    var b = Math.min(Math.max(bb.width, bb.height * vol[2] / vol[3]) * 2.2, vol[2] / 2.5);
    b = Math.max(b, vol[2] / MAX * 1.5);
    var h = b * vol[3] / vol[2];
    beweeg([c[0] - b / 2, c[1] - h / 2, b, h]);
  }

  // --- invoer: knoppen, slepen, knijpen, scrollen -----------------------------------------------------------
  var knoppen = fig.querySelector('.atlas-knoppen');
  knoppen.hidden = false;
  knoppen.addEventListener('click', function (e) {
    var k = e.target.closest('[data-zoom]');
    if (!k) return;
    var w = k.getAttribute('data-zoom');
    if (w === 'in') zoom(2, null, true);
    else if (w === 'uit') zoom(0.5, null, true);
    else beweeg(vol.slice());
  });

  var wijzers = new Map(), sleep = null, knijp = null, verschoven = 0;
  svg.addEventListener('pointerdown', function (e) {
    wijzers.set(e.pointerId, [e.clientX, e.clientY]);
    verschoven = 0;
    if (wijzers.size === 1) sleep = { x: e.clientX, y: e.clientY, vak: vak.slice() };
    if (wijzers.size === 2) {
      var p = Array.from(wijzers.values());
      knijp = { d: Math.hypot(p[0][0] - p[1][0], p[0][1] - p[1][1]), vak: vak.slice(),
        m: kaartpunt((p[0][0] + p[1][0]) / 2, (p[0][1] + p[1][1]) / 2) };
      sleep = null;
    }
  });
  svg.addEventListener('pointermove', function (e) {
    if (!wijzers.has(e.pointerId)) return;
    wijzers.set(e.pointerId, [e.clientX, e.clientY]);
    var r = svg.getBoundingClientRect();
    if (knijp && wijzers.size === 2) {
      var p = Array.from(wijzers.values());
      var f = Math.hypot(p[0][0] - p[1][0], p[0][1] - p[1][1]) / knijp.d;
      var v = knijp.vak, b = v[2] / f, h = v[3] / f, m = knijp.m;
      zet([m[0] - (m[0] - v[0]) / f, m[1] - (m[1] - v[1]) / f, b, h]);
      verschoven = 99;
    } else if (sleep && vak[2] < vol[2] - 1e-6) {
      var dx = e.clientX - sleep.x, dy = e.clientY - sleep.y;
      verschoven = Math.max(verschoven, Math.hypot(dx, dy));
      if (verschoven > 4) {
        if (!svg.hasPointerCapture(e.pointerId)) svg.setPointerCapture(e.pointerId);
        zet([sleep.vak[0] - dx / r.width * sleep.vak[2], sleep.vak[1] - dy / r.height * sleep.vak[3], sleep.vak[2], sleep.vak[3]]);
      }
    }
  });
  function los(e) { wijzers.delete(e.pointerId); if (wijzers.size < 2) knijp = null; if (!wijzers.size) sleep = null; }
  svg.addEventListener('pointerup', los);
  svg.addEventListener('pointercancel', los);
  svg.addEventListener('wheel', function (e) {
    // Gewoon scrollen blijft de pagina scrollen; met ctrl/⌘ (of knijpen op een trackpad) zoomt de kaart.
    if (!e.ctrlKey && !e.metaKey) return;
    e.preventDefault();
    zoom(Math.exp(-e.deltaY * 0.01), kaartpunt(e.clientX, e.clientY));
  }, { passive: false });
  svg.addEventListener('dblclick', function (e) {
    e.preventDefault();
    zoom(e.shiftKey ? 0.5 : 2, kaartpunt(e.clientX, e.clientY), true);
  });

  // --- het paneel ---------------------------------------------------------------------------------------------
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  var gekozen = null;
  function kiesLand(code, ook_zoomen) {
    var l = data.stelsels[code];
    if (!l) return;
    gekozen = code;
    svg.querySelectorAll('.wereld-land.is-gekozen').forEach(function (a) { a.classList.remove('is-gekozen'); });
    var a = svg.querySelector('.wereld-land[data-code="' + code + '"]');
    if (a) { a.classList.add('is-gekozen'); a.parentNode.insertBefore(a, svg.querySelector('.wereld-rand') || null); }
    var h = '<button type="button" class="atlas-terug" data-terug>← ' + esc(T.terug) + '</button>' +
      '<p class="atlas-paneel-kop fam-' + esc(l.familie) + '"><span class="atlas-staal"></span>' + esc(l.familie_naam) + '</p>' +
      '<h3 class="atlas-land">' + esc(l.naam) + ' <span class="atlas-code">' + esc(code) + '</span></h3>';
    if (!l.artikelen) {
      h += '<p class="stil">' + esc(T.leeg) + '</p>';
    } else {
      h += '<p class="atlas-cijfers"><b>' + getal(l.wetten) + '</b> ' + esc(T.wetten) + ' · <b>' + getal(l.artikelen) + '</b> ' + esc(T.artikelen) + '</p>';
      var max = l.top.length ? l.top[0].artikelen : 1;
      h += '<p class="atlas-paneel-kop">' + esc(T.grootste) + '</p><ol class="atlas-wetten">' + l.top.map(function (r) {
        return '<li><a href="' + esc(r.url) + '" title="' + esc(r.titel) + '"><span class="atlas-wet">' + esc(r.naam) + '</span>' +
          '<span class="atlas-balk" style="--deel:' + Math.max(0.04, Math.sqrt(r.artikelen / max)).toFixed(3) + '"></span>' +
          '<span class="atlas-getal">' + getal(r.artikelen) + '</span></a></li>';
      }).join('') + '</ol>';
    }
    h += '<a class="knop klein" href="/stelsels/' + esc(code) + '">' + esc(T.naar) + ' →</a>';
    paneel.innerHTML = h;
    familie(null, true);
    if (ook_zoomen) naarLand(code);
  }

  function legenda() {
    gekozen = null;
    svg.querySelectorAll('.wereld-land.is-gekozen').forEach(function (a) { a.classList.remove('is-gekozen'); });
    paneel.innerHTML = legendaHTML;
    var hint = paneel.querySelector('.atlas-hint');
    if (hint) hint.hidden = false;
  }

  // Een familie uitlichten: `vast` uit de legenda blijft staan, de Kast toont alleen zolang je wijst.
  var vasteFamilie = null;
  function familie(sleutel, vast) {
    if (vast) vasteFamilie = sleutel;
    var f = sleutel || vasteFamilie;
    if (f) svg.setAttribute('data-familie', f); else svg.removeAttribute('data-familie');
    paneel.querySelectorAll('.atlas-legenda [data-familie]').forEach(function (b) {
      b.setAttribute('aria-pressed', String(b.getAttribute('data-familie') === vasteFamilie));
      b.classList.toggle('is-aangewezen', b.getAttribute('data-familie') === f);
    });
    if (f && data.families[f]) {
      var lijst = data.families[f].stelsels.filter(function (c) { return data.stelsels[c] && data.stelsels[c].artikelen; });
      onder.textContent = data.families[f].naam + ' — ' + lijst.join(' · ');
    } else if (!gekozen) {
      onder.textContent = onderTekst;
    }
  }

  paneel.addEventListener('click', function (e) {
    if (e.target.closest('[data-terug]')) { legenda(); familie(null, true); beweeg(vol.slice()); return; }
    var b = e.target.closest('.atlas-legenda [data-familie]');
    if (b) { var f = b.getAttribute('data-familie'); familie(vasteFamilie === f ? null : f, true); }
  });

  // Tikken op een land: het paneel in plaats van wegnavigeren; slepen is geen tik.
  svg.addEventListener('click', function (e) {
    var a = e.target.closest('.wereld-land');
    if (!a) return;
    e.preventDefault();
    if (verschoven > 4) return;
    kiesLand(a.getAttribute('data-code'), true);
  });
  svg.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') { legenda(); familie(null, true); beweeg(vol.slice()); }
  });

  // Wijzen boven een land: de onderregel zegt welk land het is (op een telefoon doet het paneel dat).
  svg.addEventListener('pointerover', function (e) {
    var a = e.target.closest('.wereld-land');
    if (!a || e.pointerType === 'touch') return;
    var l = data.stelsels[a.getAttribute('data-code')];
    if (l) onder.textContent = l.naam + ' (' + a.getAttribute('data-code') + ') — ' + (l.artikelen ? getal(l.artikelen) + ' ' + T.artikelen : T.leeg);
  });
  svg.addEventListener('pointerout', function (e) {
    if (e.target.closest('.wereld-land') && !gekozen) familie(null);
  });

  // De Kast-figuur ernaast meldt welke familie aangewezen wordt.
  document.addEventListener('hairline:kies', function (e) { familie(e.detail || null); });

  zet(vol.slice());
  var hint = paneel.querySelector('.atlas-hint');
  if (hint) hint.hidden = false;
  legendaHTML = paneel.innerHTML;
})();
