// Voorstellen bij een net geplakte tekst: elke paar seconden kijken of Claude klaar is, dan de pagina opnieuw laden.
(function () {
  if (!document.querySelector('[data-wachten]')) return;
  var tot = Date.now() + 15 * 60 * 1000;
  function kijk() {
    if (Date.now() > tot) return;
    if (document.hidden) { setTimeout(kijk, 5000); return; }
    fetch(location.href, { credentials: 'same-origin' }).then(function (r) { return r.ok ? r.text() : null; }).then(function (html) {
      if (html && html.indexOf('data-wachten') < 0) location.reload(); else setTimeout(kijk, 5000);
    }).catch(function () { setTimeout(kijk, 10000); });
  }
  setTimeout(kijk, 4000);
})();
