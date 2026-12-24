// Markeren: selecteer tekst in een [data-markeerbaar] en kies een soort in het kleine menu; tik een markering aan om haar
// notitie, vak of soort te zien en te wijzigen, of haar weg te halen. Geen afhankelijkheden.
// Luistert op document, zodat ook artikelen werken die later in de boom worden geladen (app.js, laadTekst).
// Met data-inplaats (pagina's met veel artikelen) kleurt de tekst ter plekke; anders herlaadt de pagina, met haar lijst.
(function () {
  if (!document.querySelector('[data-l-kern]')) return;
  var SOORTEN = ['kern', 'voorwaarde', 'let_op'], menu = null;

  function sluit() { if (menu) { menu.remove(); menu = null; } }
  function doelVan(knoop) {
    var el = knoop && (knoop.nodeType === 1 ? knoop : knoop.parentElement);
    return el ? el.closest('[data-markeerbaar]') : null;
  }
  function labels(doel) { return doel.closest('[data-l-kern]').dataset; }

  function context(doel, range) {
    var voor = document.createRange();
    voor.selectNodeContents(doel);
    voor.setEnd(range.startContainer, range.startOffset);
    var begin = voor.toString().length, tekst = doel.textContent, eind = begin + range.toString().length;
    return { voor: tekst.slice(Math.max(0, begin - 40), begin), na: tekst.slice(eind, eind + 40) };
  }

  function stuur(url, velden) {
    var f = new FormData();
    Object.keys(velden).forEach(function (k) { f.append(k, velden[k]); });
    return fetch(url, { method: 'POST', body: f, credentials: 'same-origin' }).then(function (r) {
      // Een verlopen sessie stuurt door naar de loginpagina: ook dat is niet bewaard.
      if (!r.ok || r.redirected) throw new Error(r.status);
      return r.json();
    });
  }

  function klaar(doel, terPlekke) {
    window.getSelection().removeAllRanges();
    sluit();
    if (doel.hasAttribute('data-inplaats')) terPlekke();
    else { window.bewaarPositie(); location.reload(); }
  }

  function zetMark(mark, soort, notitie, vak) {
    mark.className = 'markering m-' + soort;
    mark.dataset.vak = vak;
    if (notitie) mark.title = notitie; else mark.removeAttribute('title');
  }

  // <mark> om elk stuk tekst in de selectie, zoals services/markeringen.py dat bij het laden doet.
  function kleur(doel, range, id, soort, notitie, vak) {
    var loper = document.createTreeWalker(doel, NodeFilter.SHOW_TEXT), stukken = [], t;
    while ((t = loper.nextNode())) {
      if (!range.intersectsNode(t)) continue;
      var a = t === range.startContainer ? range.startOffset : 0, b = t === range.endContainer ? range.endOffset : t.length;
      if (t.data.slice(a, b).trim() && !t.parentElement.closest('mark')) stukken.push([t, a, b]);
    }
    stukken.forEach(function (s) {
      var stuk = s[0].splitText(s[1]);
      stuk.splitText(s[2] - s[1]);
      var mark = document.createElement('mark');
      mark.dataset.id = id; mark.tabIndex = 0;
      zetMark(mark, soort, notitie, vak);
      stuk.parentNode.insertBefore(mark, stuk);
      mark.appendChild(stuk);
    });
  }

  // Het menu: drie soorten, vak, notitie. `kies(soort, notitie, vak)` geeft een promise; `nu` is de bestaande markering.
  function open(doel, rect, nu, kies) {
    sluit();
    var l = labels(doel);
    menu = document.createElement('div');
    menu.className = 'markeer-menu';
    menu.setAttribute('role', 'dialog');
    menu.setAttribute('aria-label', l.lNotitie);
    var notitie = document.createElement('textarea'), vak = document.createElement('select'), soortNu = nu && nu.soort;
    notitie.rows = 2; notitie.placeholder = l.lNotitie; notitie.setAttribute('aria-label', l.lNotitie);
    vak.setAttribute('aria-label', l.lVak);
    var gekozen = nu ? nu.vak : l.vak, vakken = l.vakken ? l.vakken.split(',') : [];
    if (!gekozen) vakken.unshift('');
    else if (vakken.indexOf(gekozen) < 0) vakken.push(gekozen);
    vakken.forEach(function (v) {
      var o = document.createElement('option'); o.value = v; o.textContent = v || '–'; o.selected = v === gekozen; vak.appendChild(o);
    });
    if (nu) notitie.value = nu.notitie;
    function doe(belofte) {
      belofte.catch(function (e) {
        if (!menu || menu.querySelector('.fout')) return;
        var p = document.createElement('p');
        p.className = 'fout klein'; p.setAttribute('role', 'alert'); p.textContent = e.message === '422' ? l.lLang : l.lFout;
        menu.appendChild(p);
      });
    }
    function knop(tekst, klasse, actie) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'knop klein ' + klasse; b.textContent = tekst;
      b.addEventListener('click', actie);
      menu.appendChild(b);
      return b;
    }
    SOORTEN.forEach(function (soort) {
      var b = knop(l['l' + soort.charAt(0).toUpperCase() + soort.slice(1)], 'm-' + soort, function () {
        if (!nu) return doe(kies(soort, notitie.value, vak.value));
        soortNu = soort;
        menu.querySelectorAll('[aria-pressed]').forEach(function (x) { x.setAttribute('aria-pressed', x === b); });
      });
      if (nu) b.setAttribute('aria-pressed', soort === soortNu);
    });
    menu.appendChild(vak); menu.appendChild(notitie);
    if (nu) {
      knop(l.lBewaar, '', function () { doe(kies(soortNu, notitie.value, vak.value)); });
      knop(l.lWeg, '', function () { doe(nu.weg()); });
    }
    // mousedown in het menu mag de selectie niet opheffen
    menu.addEventListener('mousedown', function (e) { if (e.target.tagName === 'BUTTON') e.preventDefault(); });
    document.body.appendChild(menu);
    menu.style.top = rect.bottom + window.scrollY + 6 + 'px';
    menu.style.left = Math.max(8, Math.min(rect.left + window.scrollX, window.innerWidth - menu.offsetWidth - 8)) + 'px';
  }

  function nieuw(doel, range) {
    var quote = range.toString().trim(), ctx = context(doel, range), d = doel.dataset;
    open(doel, range.getBoundingClientRect(), null, function (soort, notitie, vak) {
      var velden = { quote: quote, voor: ctx.voor, na: ctx.na, soort: soort, notitie: notitie, vak: vak };
      if (d.bron) velden.bron_id = d.bron;
      else if (d.uitspraak) velden.uitspraak_id = d.uitspraak;
      else if (d.wetId) { velden.wet_id = d.wetId; velden.nummer = d.nummer; }
      else { velden.stelsel = d.stelsel; velden.wet = d.wet || ''; velden.nummer = d.nummer; }
      return stuur('/markeringen', velden).then(function (r) {
        klaar(doel, function () { kleur(doel, range, r.id, soort, notitie.trim(), vak); });
      });
    });
    menu.dataset.quote = quote;
  }

  function bestaand(doel, mark) {
    var id = mark.dataset.id, stukken = doel.querySelectorAll('mark[data-id="' + id + '"]');
    var soort = SOORTEN.filter(function (s) { return mark.classList.contains('m-' + s); })[0] || 'kern';
    open(doel, mark.getBoundingClientRect(), {
      soort: soort, notitie: mark.title, vak: mark.dataset.vak || '',
      weg: function () {
        return stuur('/markeringen/' + id + '/verwijder', {}).then(function () {
          klaar(doel, function () {
            stukken.forEach(function (m) { var p = m.parentNode; m.replaceWith.apply(m, Array.from(m.childNodes)); p.normalize(); });
          });
        });
      }
    }, function (s, notitie, vak) {
      return stuur('/markeringen/' + id, { soort: s, notitie: notitie, vak: vak }).then(function () {
        klaar(doel, function () { stukken.forEach(function (m) { zetMark(m, s, notitie.trim(), vak); }); });
      });
    });
  }

  function bekijk() {
    var sel = window.getSelection();
    if (!sel || sel.isCollapsed || !sel.rangeCount) return;
    var range = sel.getRangeAt(0).cloneRange(), doel = doelVan(range.commonAncestorContainer);
    if (!doel || range.toString().trim().length < 3) return;
    if (menu && menu.dataset.quote === range.toString().trim()) return;
    var in_ = range.commonAncestorContainer, binnen = (in_.nodeType === 1 ? in_ : in_.parentElement).closest('mark.markering[data-id]');
    if (binnen) { if (!menu) bestaand(doel, binnen); }  // binnen een markering: die wijzigen, niet een onzichtbare erbij
    else nieuw(doel, range);
  }

  document.addEventListener('mouseup', function (e) { if (doelVan(e.target)) setTimeout(bekijk, 0); });
  document.addEventListener('keyup', function (e) { if (e.shiftKey) bekijk(); });
  // Op de telefoon versleep je de grepen van de selectie; die geven geen touchend op de tekst. Dus de selectie zelf volgen,
  // en pas tonen als ze even stilstaat (anders springt het menu mee met elke stap). Staat het menu al voor deze selectie,
  // dan blijft het (met wat je in de notitie typte) staan.
  var wacht;
  document.addEventListener('selectionchange', function () { clearTimeout(wacht); wacht = setTimeout(bekijk, 500); });
  document.addEventListener('mousedown', function (e) { if (menu && !menu.contains(e.target)) sluit(); });

  function opMark(e) {
    var mark = e.target.closest && e.target.closest('mark.markering[data-id]'), doel = mark && doelVan(mark);
    if (!doel || !window.getSelection().isCollapsed) return false;
    bestaand(doel, mark);
    return true;
  }
  document.addEventListener('click', opMark);
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') sluit();
    else if (e.key === 'Enter' && opMark(e)) { e.preventDefault(); menu.querySelector('textarea').focus(); }
  });
})();
