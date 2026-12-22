// Thema vóór het renderen zetten om flikkeren te voorkomen (extern i.v.m. CSP). De adresbalk volgt een eigen keuze.
try {
  var t = localStorage.getItem('thema');
  if (t) {
    document.documentElement.dataset.theme = t;
    if (t !== 'auto') document.querySelectorAll('meta[name="theme-color"]').forEach(function (m) { m.content = t === 'dark' ? '#111111' : '#ffffff'; });
  }
} catch (e) {}
