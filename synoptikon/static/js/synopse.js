// Synopse: kolommen aan/uit, verslepen, vertaling kiezen. Voorkeuren in localStorage.
(function () {
  var balk = document.getElementById('synopse-balk');
  var synopse = document.getElementById('synopse');
  if (!balk || !synopse) return;
  var sleutel = 'synopse:' + (balk.dataset.vraag || '');
  var algemeen = 'synopse:*';

  function lees(k) { try { return JSON.parse(localStorage.getItem(k) || 'null'); } catch (e) { return null; } }
  function schrijf(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }

  var kolommen = function () { return Array.prototype.slice.call(synopse.querySelectorAll('.kolom')); };
  var schakels = Array.prototype.slice.call(balk.querySelectorAll('input[data-kolom]'));

  // Herstel: volgorde en zichtbaarheid (eerst per vraag, anders algemeen). Wat je bij deze vraag zelf aanzette, blijft
  // aan, ook een kolom die de server als leeg uit liet staan; een algemene voorkeur zet alleen kolommen uit.
  var eigen = lees(sleutel);
  var staat = eigen || lees(algemeen) || {};
  if (eigen && eigen.verborgen) {
    kolommen().forEach(function (k) {
      if (k.hasAttribute('data-leeg') && eigen.verborgen.indexOf(k.dataset.kolom) < 0) {
        k.hidden = false;
        schakels.forEach(function (s) { if (s.dataset.kolom === k.dataset.kolom) s.checked = true; });
      }
    });
  }
  if (staat.volgorde) {
    staat.volgorde.forEach(function (code) {
      var k = synopse.querySelector('.kolom[data-kolom="' + code + '"]');
      if (k) synopse.appendChild(k);
    });
  }
  if (staat.verborgen) {
    staat.verborgen.forEach(function (code) {
      var k = synopse.querySelector('.kolom[data-kolom="' + code + '"]');
      if (k) k.hidden = true;
      schakels.forEach(function (s) { if (s.dataset.kolom === code) s.checked = false; });
    });
  }
  if (staat.analyse === false) {
    document.body.classList.add('toon-analyse-uit');
    var ta = document.getElementById('toon-analyse'); if (ta) ta.checked = false;
  }

  // Stelselrij boven de synopse: zelfde volgorde en zichtbaarheid als de kolommen.
  var rij = document.getElementById('stelselrij');
  function volgRij() {
    if (!rij) return;
    kolommen().forEach(function (k) {
      var cel = rij.querySelector('a[data-kolom="' + k.dataset.kolom + '"]');
      if (cel) { cel.hidden = k.hidden; rij.appendChild(cel); }
    });
  }
  volgRij();

  function bewaar() {
    volgRij();
    var s = {
      volgorde: kolommen().map(function (k) { return k.dataset.kolom; }),
      verborgen: kolommen().filter(function (k) { return k.hidden; }).map(function (k) { return k.dataset.kolom; }),
      analyse: !document.body.classList.contains('toon-analyse-uit')
    };
    schrijf(sleutel, s); schrijf(algemeen, s);
  }

  schakels.forEach(function (s) {
    s.addEventListener('change', function () {
      var k = synopse.querySelector('.kolom[data-kolom="' + s.dataset.kolom + '"]');
      if (k) k.hidden = !s.checked;
      bewaar();
    });
  });
  // Rechtsfamilie: alle kolommen van de familie tegelijk aan of uit.
  Array.prototype.slice.call(balk.querySelectorAll('.familie-knop')).forEach(function (knop) {
    knop.addEventListener('click', function () {
      var leden = schakels.filter(function (s) { return s.dataset.familie === knop.dataset.familie; });
      var aan = !leden.every(function (s) { return s.checked; });
      leden.forEach(function (s) {
        s.checked = aan;
        var k = synopse.querySelector('.kolom[data-kolom="' + s.dataset.kolom + '"]');
        if (k) k.hidden = !aan;
      });
      bewaar();
    });
  });
  var toonAnalyse = document.getElementById('toon-analyse');
  if (toonAnalyse) toonAnalyse.addEventListener('change', function () {
    document.body.classList.toggle('toon-analyse-uit', !toonAnalyse.checked); bewaar();
  });

  var vertaal = document.getElementById('vertaal-keuze');
  if (vertaal) vertaal.addEventListener('change', function () {
    var url = new URL(window.location.href);
    if (vertaal.value) url.searchParams.set('vertaling', vertaal.value); else url.searchParams.delete('vertaling');
    window.bewaarPositie();
    window.location.href = url.toString();
  });

  // Het synopsisblad krijgt de eerste drie kolommen die hier aan staan, in deze volgorde en met deze vertaling.
  var blad = document.getElementById('synopsisblad');
  if (blad) blad.addEventListener('click', function () {
    var codes = kolommen().filter(function (k) { return !k.hidden && !k.hasAttribute('data-leeg'); }).slice(0, 3)
      .map(function (k) { return k.dataset.kolom; });
    blad.search = '?' + new URLSearchParams({ stelsels: codes.join(','), vertaling: vertaal ? vertaal.value : 'nl' });
  });

  // Slepen van kolomkoppen (HTML5 drag & drop; op touch valt dit weg, daar staat de volgorde vast).
  var gesleept = null;
  synopse.addEventListener('dragstart', function (e) {
    var kop = e.target.closest('.kolomkop'); if (!kop) return;
    gesleept = kop.closest('.kolom'); gesleept.classList.add('sleept');
    e.dataTransfer.effectAllowed = 'move';
    try { e.dataTransfer.setData('text/plain', gesleept.dataset.kolom); } catch (err) {}
  });
  synopse.addEventListener('dragover', function (e) {
    var doel = e.target.closest('.kolom'); if (!doel || !gesleept || doel === gesleept) return;
    e.preventDefault();
    kolommen().forEach(function (k) { k.classList.remove('doel'); });
    doel.classList.add('doel');
  });
  synopse.addEventListener('dragleave', function (e) { var k = e.target.closest('.kolom'); if (k) k.classList.remove('doel'); });
  synopse.addEventListener('drop', function (e) {
    var doel = e.target.closest('.kolom'); if (!doel || !gesleept || doel === gesleept) return;
    e.preventDefault();
    var alle = kolommen();
    if (alle.indexOf(gesleept) < alle.indexOf(doel)) doel.after(gesleept); else doel.before(gesleept);
    bewaar();
  });
  synopse.addEventListener('dragend', function () {
    kolommen().forEach(function (k) { k.classList.remove('doel', 'sleept'); }); gesleept = null;
  });
})();

// Begrippen onderstreept in de kern en analyse van hun eigen stelsel; een tik opent direct
// onder de alinea een kader met de tegenhangers in de andere stelsels.
(function () {
  var dataEl = document.getElementById('synopse-begrippen');
  var synopse = document.getElementById('synopse');
  if (!dataEl || !synopse) return;
  var begrippen = [];
  try { begrippen = JSON.parse(dataEl.textContent) || []; } catch (e) { return; }
  if (!begrippen.length) return;
  var T = {};
  var i18nEl = document.getElementById('synopse-begrippen-i18n');
  if (i18nEl) { try { T = JSON.parse(i18nEl.textContent) || {}; } catch (e) {} }
  function t(s) { return T[s] || s; }

  var openPerKolom = [];

  function escapeRe(s) {
    return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  }

  // Een term met '/ ' of ' (' valt in de tekst vaak uiteen: probeer eerst de hele term,
  // daarna het deel vóór ' / ' of ' ('.
  function varianten(term) {
    var lijst = [term];
    [' / ', ' ('].forEach(function (scheiding) {
      var i = term.indexOf(scheiding);
      if (i > 0) {
        var deel = term.slice(0, i).trim();
        if (deel && lijst.indexOf(deel) < 0) lijst.push(deel);
      }
    });
    return lijst;
  }

  function tekstKnopen(el) {
    var uit = [];
    var walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, null, false);
    var n;
    while ((n = walker.nextNode())) {
      if (!n.nodeValue || !/\S/.test(n.nodeValue)) continue;
      var ouder = n.parentElement;
      if (ouder && ouder.closest('a, button, code, h3')) continue;
      uit.push(n);
    }
    return uit;
  }

  function maakKader(g) {
    var kader = document.createElement('div');
    kader.className = 'begrip-kader';
    kader.setAttribute('role', 'region');
    kader.setAttribute('aria-label', g.term);
    if (!g.tegen || !g.tegen.length) {
      var leeg = document.createElement('span');
      leeg.className = 'stil';
      leeg.textContent = t('geen');
      kader.appendChild(leeg);
    } else {
      g.tegen.forEach(function (tegen) {
        var regel = document.createElement('div');
        var code = document.createElement('span');
        code.className = 'stelsel-code';
        code.textContent = tegen.stelsel;
        regel.appendChild(code);
        regel.appendChild(document.createTextNode(' '));
        var a = document.createElement('a');
        a.setAttribute('href', '/begrippen/' + tegen.id);
        a.setAttribute('lang', tegen.taal || '');
        a.textContent = tegen.term;
        regel.appendChild(a);
        regel.appendChild(document.createTextNode(' '));
        var label = document.createElement('span');
        label.className = 'stil';
        label.textContent = tegen.label || '';
        regel.appendChild(label);
        if (tegen.toelichting) {
          regel.appendChild(document.createTextNode(' '));
          var toe = document.createElement('span');
          toe.className = 'stil';
          toe.textContent = tegen.toelichting;
          regel.appendChild(toe);
        }
        kader.appendChild(regel);
      });
    }
    var sluit = document.createElement('button');
    sluit.type = 'button';
    sluit.className = 'knop-tekst';
    sluit.textContent = t('sluiten');
    kader.appendChild(sluit);
    return { kader: kader, sluit: sluit };
  }

  function sluitEntry(entry, focusTerug) {
    if (entry.kader.parentNode) entry.kader.parentNode.removeChild(entry.kader);
    entry.knop.setAttribute('aria-expanded', 'false');
    openPerKolom = openPerKolom.filter(function (e) { return e !== entry; });
    if (focusTerug) { try { entry.knop.focus(); } catch (e) {} }
  }

  function sluitKolom(kolom) {
    openPerKolom.slice().forEach(function (e) {
      if (e.kolom === kolom) sluitEntry(e, false);
    });
  }

  function zetKnop(knoop, m, g, kolom) {
    var start = m.index + m[1].length;
    var rest = knoop.splitText(start);
    rest.splitText(m[2].length);
    var knop = document.createElement('button');
    knop.type = 'button';
    knop.className = 'begrip-term';
    knop.setAttribute('aria-expanded', 'false');
    knop.setAttribute('data-begrip', String(g.id));
    knop.setAttribute('lang', g.taal || '');
    knop.setAttribute('aria-label', t('open') + ': ' + g.term);
    knop.textContent = rest.nodeValue;
    rest.parentNode.replaceChild(knop, rest);

    knop.addEventListener('click', function () {
      var open = null;
      openPerKolom.forEach(function (e) { if (e.knop === knop) open = e; });
      if (open) { sluitEntry(open, true); return; }
      sluitKolom(kolom);
      var blok = knop.closest('p, li, .kern') || knop.closest('.analyse') || kolom;
      var gebouwd = maakKader(g);
      if (blok && blok.parentNode && blok !== kolom) blok.parentNode.insertBefore(gebouwd.kader, blok.nextSibling);
      else kolom.appendChild(gebouwd.kader);
      knop.setAttribute('aria-expanded', 'true');
      var entry = { kolom: kolom, kader: gebouwd.kader, knop: knop };
      openPerKolom.push(entry);
      gebouwd.sluit.addEventListener('click', function () { sluitEntry(entry, true); });
    });
  }

  begrippen.forEach(function (g) {
    var kolom = synopse.querySelector('.kolom[data-kolom="' + g.stelsel + '"]');
    if (!kolom) return;
    var blokken = kolom.querySelectorAll('.kern, .analyse');
    if (!blokken.length) return;
    var knopen = [];
    Array.prototype.forEach.call(blokken, function (b) { knopen = knopen.concat(tekstKnopen(b)); });
    if (!knopen.length) return;
    var vars = varianten(g.term);
    for (var vi = 0; vi < vars.length; vi++) {
      var term = vars[vi];
      if (!term) continue;
      var re = new RegExp('(^|[^\\p{L}])(' + escapeRe(term) + ')(?![\\p{L}])', 'iu');
      for (var ki = 0; ki < knopen.length; ki++) {
        var knoop = knopen[ki];
        if (!knoop.parentNode) continue;
        var m = re.exec(knoop.nodeValue);
        if (!m) continue;
        zetKnop(knoop, m, g, kolom);
        return;
      }
    }
  });

  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape' && e.key !== 'Esc' && e.keyCode !== 27) return;
    if (!openPerKolom.length) return;
    var laatste = openPerKolom[openPerKolom.length - 1];
    openPerKolom.slice().forEach(function (entry) { sluitEntry(entry, false); });
    try { laatste.knop.focus(); } catch (err) {}
  });
})();
