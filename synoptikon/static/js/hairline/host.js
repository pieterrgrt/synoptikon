// Zet een Hairline-figuur in een pagina van Synoptikon, zoals de bench van het pakket dat doet:
// een svg van 400 × 320 in `.hl-stage`, en de uitlezing in `.hl-lees`. In rust staat daar de tekst uit `data-rust`.
// De figuur zelf (bv. kast.js) roept `hairline({...})` aan; zonder plek op de pagina gebeurt er niets.
(function () {
  // Gegevens voor de figuur staan als JSON in de pagina (geen inline script: de CSP staat dat niet toe).
  var k = document.getElementById('kast-data');
  if (k) { try { window.SYNOPTIKON_KAST = JSON.parse(k.textContent); } catch (e) {} }
  window.hairline = function (figuur) {
    var plek = document.querySelector('[data-hairline-host="' + figuur.name + '"]');
    if (!plek || !window.HL) return;
    var stage = plek.querySelector('.hl-stage'), uit = plek.querySelector('.hl-lees');
    HL.inject(document);
    stage.setAttribute('data-hairline', figuur.name);
    stage.setAttribute('role', 'img');
    if (!stage.getAttribute('aria-label')) stage.setAttribute('aria-label', figuur.means);
    var svg = HL.mk('svg', { viewBox: '0 0 400 320', 'aria-hidden': 'true' }, stage);
    var tekst = null;
    var read = {
      get textContent() { return tekst; },
      set textContent(v) {
        tekst = v == null ? '' : String(v);
        if (uit) uit.textContent = tekst === 'rest' ? (plek.getAttribute('data-rust') || '') : tekst;
      },
    };
    figuur.mount({ stage: stage, svg: svg, read: read }, figuur.range[1]);
    if (tekst === null) read.textContent = 'rest';
  };
})();
