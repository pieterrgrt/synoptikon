// Thema vóór het renderen zetten om flikkeren te voorkomen (extern i.v.m. CSP). De adresbalk volgt een eigen keuze.
try {
  var t = localStorage.getItem('thema');
  if (t) {
    document.documentElement.dataset.theme = t;
    if (t !== 'auto') kleurAdresbalk(t);
  }
} catch (e) {}
function kleurAdresbalk(thema) {
  document.querySelectorAll('meta[name="theme-color"]').forEach(function (m) { m.content = thema === 'dark' ? '#111111' : '#ffffff'; });
}
