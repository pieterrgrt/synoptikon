// De wereldbol op de hoofdpagina (_bibliotheek.html): elk stelsel in inkt, donkerder naarmate er meer van is
// opgeslagen; het gekozen land krijgt een rode rand. Orthografische projectie op een canvas; de vormen (in graden) komen uit /static/kaart/bol.json.
// - slepen draait de bol (met naloop); knijpen, ctrl/⌘ + scrollen, dubbeltik en de knoppen zoomen;
// - tikken op een land opent het paneel (wetten, artikelen, grootste wetten) en draait het land naar voren;
// - een familie in de legenda, of een deel in de Kast (hairline:kies), licht die familie op;
// - zolang niemand iets doet draait de bol langzaam, behalve bij 'minder beweging' of buiten beeld.
(function () {
  var fig = document.querySelector('[data-bol]');
  var dataEl = document.getElementById('atlas-data');
  if (!fig || !dataEl || !window.HTMLCanvasElement) return;
  var doek = fig.querySelector('canvas');
  var ctx = doek.getContext('2d');
  var data = JSON.parse(dataEl.textContent);
  var T = data.tekst;
  var paneel = document.querySelector('[data-atlas-paneel]');
  var legendaHTML = paneel.innerHTML;
  var onder = fig.querySelector('[data-atlas-onder]');
  var onderTekst = onder.textContent;
  var getal = function (n) { return String(Math.round(Number(n))).replace(/\B(?=(\d{3})+(?!\d))/g, '.'); };
  var RAD = Math.PI / 180;
  var rustig = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;

  var vormen = null, eu = {}, ankers = {};
  // Stand: lengte en breedte in het midden, zoom (1 = de hele bol in het vlak).
  var lam0 = 8, phi0 = 24, zoomf = 1;
  var gekozen = null, wijs = null, vasteFamilie = null, tijdelijkeFamilie = null;

  // --- kleuren uit de CSS, opnieuw bij een themawissel -------------------------------------------------------
  var K = {};
  function kleuren() {
    var s = getComputedStyle(fig);
    ['papier', 'papier-2', 'papier-3', 'inkt', 'inkt-2', 'inkt-3', 'lijn', 'accent'].forEach(function (n) { K[n] = s.getPropertyValue('--' + n).trim(); });
    K.fam = {};
    ['romaans', 'germaans', 'nordisch', 'gemengd', 'common_law', 'supranationaal', 'oost_aziatisch', 'post_sovjet', 'islamitisch', 'overig']
      .forEach(function (f) { K.fam[f] = s.getPropertyValue('--fam-' + f).trim(); });
    vraag();
  }
  new MutationObserver(kleuren).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  if (window.matchMedia) matchMedia('(prefers-color-scheme: dark)').addEventListener('change', kleuren);

  // --- maat -------------------------------------------------------------------------------------------------
  var B = 0, H = 0, dpr = 1, R = 0, cx = 0, cy = 0;
  var laatsteBasis = 0, laatsteCx = 0;
  function maat() {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    B = doek.clientWidth; H = doek.clientHeight;  // zonder de schaal van de scrollregie
    doek.width = Math.round(B * dpr); doek.height = Math.round(H * dpr);
    cx = B / 2; cy = H / 2;
    vraag();
  }
  new ResizeObserver(maat).observe(doek);

  // --- projectie --------------------------------------------------------------------------------------------
  var sl, cl, sp, cp;   // sin/cos van de stand, per beeld berekend
  function stand() { sl = Math.sin(lam0 * RAD); cl = Math.cos(lam0 * RAD); sp = Math.sin(phi0 * RAD); cp = Math.cos(phi0 * RAD); }
  // Graden → [x, y, z] op de eenheidsbol gezien vanuit de kijker; z < 0 is de achterkant.
  function proj(lon, lat, uit) {
    var l = lon * RAD, p = lat * RAD, cosp = Math.cos(p), sinp = Math.sin(p);
    var dl = l - lam0 * RAD, cdl = Math.cos(dl);
    uit[0] = cosp * Math.sin(dl);
    uit[1] = cp * sinp - sp * cosp * cdl;
    uit[2] = sp * sinp + cp * cosp * cdl;
    return uit;
  }
  // Schermpunt → [lon, lat], of null naast de bol.
  function terug(px, py) {
    var x = (px - cx) / R, y = -(py - cy) / R, rho = Math.hypot(x, y);
    if (rho > 1) return null;
    if (rho < 1e-9) return [lam0, phi0];
    var c = Math.asin(rho), sc = Math.sin(c), cc = Math.cos(c);
    var lat = Math.asin(cc * sp + y * sc * cp / rho) / RAD;
    var lon = lam0 + Math.atan2(x * sc, rho * cc * cp - y * sc * sp) / RAD;
    return [((lon + 540) % 360) - 180, lat];
  }

  // Een ring tekenen: punten achter de horizon schuiven naar de rand, zodat de vorm netjes langs de bol loopt.
  var q = [0, 0, 0];
  function ring(plat, rugzijde) {
    var n = plat.length / 2, zicht = 0, i;
    for (i = 0; i < n; i++) { proj(plat[2 * i], plat[2 * i + 1], q); if ((q[2] > 0) !== !!rugzijde) zicht++; }
    if (!zicht) return false;
    for (i = 0; i < n; i++) {
      proj(plat[2 * i], plat[2 * i + 1], q);
      var x = q[0], y = q[1];
      if ((q[2] < 0) !== !!rugzijde) { var d = Math.hypot(x, y) || 1; x /= d; y /= d; }
      if (rugzijde) x = -x;   // de achterkant gespiegeld, alsof je door de bol kijkt
      if (i) ctx.lineTo(cx + x * R, cy - y * R); else ctx.moveTo(cx + x * R, cy - y * R);
    }
    ctx.closePath();
    return true;
  }
  function vorm(code, rugzijde) {
    var delen = vormen[code], iets = false;
    ctx.beginPath();
    for (var i = 0; i < delen.length; i++) iets = ring(delen[i], rugzijde) || iets;
    return iets;
  }
  function lijn(punten) {   // gradennet: een open lijn, alleen de voorkant
    var aan = false;
    for (var i = 0; i < punten.length; i += 2) {
      proj(punten[i], punten[i + 1], q);
      if (q[2] < 0) { aan = false; continue; }
      if (aan) ctx.lineTo(cx + q[0] * R, cy - q[1] * R); else { ctx.moveTo(cx + q[0] * R, cy - q[1] * R); aan = true; }
    }
  }
  var net = [];
  (function () {
    var lon, lat, p;
    for (lon = -180; lon < 180; lon += 30) { p = []; for (lat = -90; lat <= 90; lat += 3) p.push(lon, lat); net.push(p); }
    for (lat = -60; lat <= 60; lat += 30) { p = []; for (lon = -180; lon <= 180; lon += 3) p.push(lon, lat); net.push(p); }
  })();

  function rgb(hex) {
    var m = /^#?([\da-f]{2})([\da-f]{2})([\da-f]{2})$/i.exec(hex);
    return m ? [parseInt(m[1], 16), parseInt(m[2], 16), parseInt(m[3], 16)] : [128, 128, 128];
  }
  // Dekkend mengen in plaats van doorschijnend: anders schemeren randen en de EU-ring door de vlakken heen.
  function meng(a, b, t) {
    var x = rgb(a), y = rgb(b);
    return 'rgb(' + x.map(function (v, i) { return Math.round(v + (y[i] - v) * t); }).join(',') + ')';
  }
  function alfa(hex, a) {
    var m = /^#?([\da-f]{2})([\da-f]{2})([\da-f]{2})$/i.exec(hex);
    return m ? 'rgba(' + parseInt(m[1], 16) + ',' + parseInt(m[2], 16) + ',' + parseInt(m[3], 16) + ',' + a + ')' : hex;
  }

  // --- tekenen ----------------------------------------------------------------------------------------------
  function teken() {
    if (!vormen || !B) return;
    stand();
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, B, H);
    var basis = Math.min(B, H) / 2 * (parseFloat(getComputedStyle(fig).getPropertyValue('--bol-maat')) || 0.94);
    R = basis * zoomf;
    if (basis !== laatsteBasis || cx !== laatsteCx) {  // de ringen op de voorkant (ringen.js) volgen de maat van de bol
      laatsteBasis = basis; laatsteCx = cx;
      fig.dispatchEvent(new CustomEvent('bol:maat', { detail: { cx: cx, cy: cy, R: basis } }));
    }
    fig.classList.toggle('is-ingezoomd', zoomf > 1.02);
    var fam = tijdelijkeFamilie || vasteFamilie;

    ctx.save();
    // de bol
    ctx.beginPath(); ctx.arc(cx, cy, R, 0, 2 * Math.PI);
    ctx.fillStyle = K['papier-2']; ctx.fill();
    ctx.save(); ctx.clip();

    // achterkant, doorschijnend: geeft diepte zonder te storen
    ctx.fillStyle = alfa(K['inkt-3'], 0.07);
    for (var c in vormen) if (vorm(c, true)) ctx.fill();

    // gradennet
    ctx.beginPath(); for (var n = 0; n < net.length; n++) lijn(net[n]);
    ctx.strokeStyle = alfa(K['inkt-3'], 0.35); ctx.lineWidth = 0.6; ctx.stroke();

    // 1. de rest van de wereld
    var land = meng(K['papier-2'], K['inkt-3'], 0.3), zee = K['papier-2'];
    ctx.fillStyle = land; ctx.strokeStyle = zee; ctx.lineWidth = 0.6;
    for (c in vormen) if (!data.stelsels[c] && !eu[c] && vorm(c)) { ctx.fill(); ctx.stroke(); }
    // 2. de EU als ring: een brede rand om de lidstaten, waarvan de binnenkant onder de vlakken verdwijnt. Lidstaten
    //    die zelf geen stelsel zijn blijven licht, want donker betekent opgeslagen; de rand zegt dat daar EU-recht geldt.
    var euKl = K.fam.supranationaal, euUit = fam && fam !== 'supranationaal';
    if (data.stelsels.EU) {
      ctx.strokeStyle = euKl; ctx.lineJoin = 'round';
      ctx.globalAlpha = euUit ? 0.2 : 1;
      ctx.lineWidth = fam === 'supranationaal' ? 5 : 3.4;
      for (c in eu) if (vorm(c)) ctx.stroke();
      ctx.globalAlpha = 1;
    }
    ctx.lineWidth = 0.7;
    for (c in eu) if (!data.stelsels[c] && vorm(c)) {
      ctx.fillStyle = data.stelsels.EU && fam === 'supranationaal' ? meng(land, euKl, 0.55) : land;
      ctx.fill(); ctx.strokeStyle = zee; ctx.stroke();
    }
    // 3. de stelsels: hoe meer opgeslagen, hoe donkerder
    for (c in vormen) {
      var l = data.stelsels[c];
      if (!l || c === 'EU' || !vorm(c)) continue;
      var kl = K.fam[l.familie] || K.fam.overig, uit = fam && l.familie !== fam;
      if (l.artikelen) {
        // volledig: gevuld naar tint; kernwetten: lichte vulling met arcering en een ononderbroken omtrek (ook zonder kleur te zien)
        var kern = l.stand === 'kernwetten';
        ctx.fillStyle = uit ? land : meng(zee, kl, kern ? (fam ? 0.5 : 0.25) : (fam ? 1 : 0.4 + 0.6 * (l.tint || 0.2))); ctx.fill();
        if (kern && !uit) {
          ctx.save(); ctx.clip(); ctx.strokeStyle = kl; ctx.lineWidth = 0.8; ctx.globalAlpha = 0.8;
          ctx.beginPath();
          for (var x = cx - 2 * R; x < cx + 2 * R; x += 4) { ctx.moveTo(x, cy - R); ctx.lineTo(x - 2 * R, cy + R); }
          ctx.stroke(); ctx.restore();
          vorm(c);
        }
        ctx.strokeStyle = kern ? kl : zee; ctx.lineWidth = kern ? 1.2 : 0.7; ctx.stroke();
      } else {
        ctx.fillStyle = land; ctx.fill();
        ctx.strokeStyle = uit ? zee : kl; ctx.lineWidth = 1.1; ctx.setLineDash([2.5, 2]); ctx.stroke(); ctx.setLineDash([]);
      }
    }
    ctx.globalAlpha = 1;
    [wijs, gekozen].forEach(function (c2, i) {
      if (!c2 || !vormen[c2] || !vorm(c2)) return;
      var l2 = data.stelsels[c2];
      if (l2 && l2.artikelen) { ctx.fillStyle = K.fam[l2.familie] || K.fam.overig; ctx.fill(); }
      ctx.strokeStyle = i ? K.accent : K.inkt; ctx.lineWidth = i ? 2.4 : 1.2; ctx.stroke();
    });

    // codes bij inzoomen, en altijd voor het gekozen land
    ctx.font = '600 ' + (zoomf > 1.8 ? 11 : 10) + 'px ui-monospace, "SF Mono", Menlo, monospace';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round';
    for (c in data.stelsels) {
      var a = ankers[c];
      if (!a || c === 'EU' || (zoomf < 2 && c !== gekozen && c !== wijs)) continue;
      proj(a[0], a[1], q);
      if (q[2] < 0.25) continue;
      var x = cx + q[0] * R, y = cy - q[1] * R;
      ctx.lineWidth = 3; ctx.strokeStyle = K['papier-2']; ctx.strokeText(c, x, y);
      ctx.fillStyle = data.stelsels[c].artikelen ? K.inkt : K['inkt-3']; ctx.fillText(c, x, y);
    }
    ctx.restore();

    ctx.beginPath(); ctx.arc(cx, cy, R, 0, 2 * Math.PI);
    ctx.strokeStyle = K.inkt; ctx.lineWidth = 1.2; ctx.stroke();
    ctx.restore();
  }

  // --- beweging ---------------------------------------------------------------------------------------------
  var gevraagd = false, zichtbaar = true;
  function vraag() { if (!gevraagd) { gevraagd = true; requestAnimationFrame(beeld); } }
  var draait = !rustig, rustTot = 0, vaart = [0, 0], vorigBeeld = 0, doel = null;
  function beeld(nu) {
    gevraagd = false;
    var dt = vorigBeeld ? Math.min(0.05, (nu - vorigBeeld) / 1000) : 0;
    vorigBeeld = nu;
    var meer = false;
    if (doel) {   // naar een land of terug naar de wereld
      var t = Math.min(1, (nu - doel.t0) / 900), e = 1 - Math.pow(1 - t, 3);
      lam0 = doel.van[0] + doel.dl * e; phi0 = doel.van[1] + (doel.naar[1] - doel.van[1]) * e;
      zoomf = doel.van[2] + (doel.naar[2] - doel.van[2]) * e;
      if (t < 1) meer = true; else doel = null;
    } else if (Math.abs(vaart[0]) + Math.abs(vaart[1]) > 0.5 && !wijzers.size) {   // naloop na slepen
      lam0 -= vaart[0] * dt; phi0 = klem(phi0 + vaart[1] * dt);
      var demp = Math.pow(0.04, dt); vaart[0] *= demp; vaart[1] *= demp;
      meer = true;
    } else if (draait && zichtbaar && !document.hidden && !wijzers.size && !gekozen && nu > rustTot) {
      lam0 -= 5 * dt; meer = true;
    }
    teken();
    if (meer) vraag(); else vorigBeeld = 0;
  }
  function klem(p) { return Math.max(-75, Math.min(75, p)); }
  var rustKlok = null;
  function rust(ms) {
    rustTot = performance.now() + (ms || 6000);
    clearTimeout(rustKlok);
    rustKlok = setTimeout(function () { vorigBeeld = 0; vraag(); }, (ms || 6000) + 20);
    vraag();
  }
  function beweegNaar(lon, lat, z) {
    var dl = (((lon - lam0) % 360) + 540) % 360 - 180;
    if (rustig) { lam0 = lon; phi0 = klem(lat); zoomf = z; vraag(); return; }
    doel = { t0: performance.now(), van: [lam0, phi0, zoomf], naar: [lon, klem(lat), z], dl: dl };
    vaart = [0, 0]; vorigBeeld = 0; vraag();
  }
  function zoom(f) {
    zoomf = Math.max(1, Math.min(8, zoomf * f));
    fig.classList.toggle('is-ingezoomd', zoomf > 1.02);
    rust(); vraag();
  }
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(function (e) { zichtbaar = e[0].isIntersecting; if (zichtbaar) vraag(); }).observe(doek);
  }
  document.addEventListener('visibilitychange', function () { if (!document.hidden) { vorigBeeld = 0; vraag(); } });

  // --- invoer -----------------------------------------------------------------------------------------------
  var wijzers = new Map(), sleep = null, knijp = null, verschoven = 0;
  function lokaal(e) { var r = doek.getBoundingClientRect(); return [(e.clientX - r.left) * B / r.width, (e.clientY - r.top) * H / r.height]; }
  doek.addEventListener('pointerdown', function (e) {
    wijzers.set(e.pointerId, [e.clientX, e.clientY]);
    doel = null; vaart = [0, 0];
    if (wijzers.size === 1) { verschoven = 0; sleep = { x: e.clientX, y: e.clientY, t: performance.now() }; }
    if (wijzers.size === 2) {
      var p = Array.from(wijzers.values());
      knijp = { d: Math.hypot(p[0][0] - p[1][0], p[0][1] - p[1][1]), z: zoomf };
      sleep = null; verschoven = 99;
    }
    fig.classList.add('is-aangeraakt');
  });
  doek.addEventListener('pointermove', function (e) {
    if (!wijzers.has(e.pointerId)) { if (e.pointerType !== 'touch') zweef(e); return; }
    wijzers.set(e.pointerId, [e.clientX, e.clientY]);
    if (knijp && wijzers.size === 2) {
      var p = Array.from(wijzers.values());
      zoomf = Math.max(1, Math.min(8, knijp.z * Math.hypot(p[0][0] - p[1][0], p[0][1] - p[1][1]) / knijp.d));
      fig.classList.toggle('is-ingezoomd', zoomf > 1.02);
      vraag(); return;
    }
    if (!sleep) return;
    var dx = e.clientX - sleep.x, dy = e.clientY - sleep.y, nu = performance.now();
    verschoven += Math.hypot(dx, dy);
    if (verschoven < 4) return;
    if (!doek.hasPointerCapture(e.pointerId)) doek.setPointerCapture(e.pointerId);
    var graad = 180 / Math.PI / R;   // één pixel op de rand ≈ zoveel graden in het midden
    lam0 -= dx * graad; phi0 = klem(phi0 + dy * graad);
    var dt = Math.max(1, nu - sleep.t) / 1000;
    vaart = [dx * graad / dt, dy * graad / dt];
    sleep.x = e.clientX; sleep.y = e.clientY; sleep.t = nu;
    rust(); vraag();
  });
  function los(e) {
    wijzers.delete(e.pointerId);
    if (wijzers.size < 2) knijp = null;
    if (!wijzers.size) { sleep = null; if (performance.now() - (rustTot - 6000) > 80) vaart = [0, 0]; rust(); }
  }
  doek.addEventListener('pointerup', los);
  doek.addEventListener('pointercancel', los);
  doek.addEventListener('pointerleave', function () { if (wijs) { wijs = null; if (!gekozen) familie(null); vraag(); } });
  doek.addEventListener('wheel', function (e) {
    if (!e.ctrlKey && !e.metaKey) return;   // gewoon scrollen blijft de pagina scrollen
    e.preventDefault();
    zoom(Math.exp(-e.deltaY * 0.01));
  }, { passive: false });
  doek.addEventListener('dblclick', function (e) { e.preventDefault(); zoom(e.shiftKey ? 0.5 : 2); });
  fig.querySelector('.atlas-knoppen').addEventListener('click', function (e) {
    var k = e.target.closest('[data-zoom]');
    if (!k) return;
    var w = k.getAttribute('data-zoom');
    if (w === 'in') zoom(2); else if (w === 'uit') zoom(0.5);
    else { legenda(); familie(null, true); beweegNaar(lam0, 20, 1); fig.classList.remove('is-ingezoomd'); }
  });

  // Welk stelsel ligt onder dit punt? Het kleinste dat raakt: EN vóór GB, QC vóór CA, HK vóór CN.
  var vakken = {};
  function binnen(plat, lon, lat) {
    var in_ = false, n = plat.length / 2;
    for (var i = 0, j = n - 1; i < n; j = i++) {
      var xi = plat[2 * i], yi = plat[2 * i + 1], xj = plat[2 * j], yj = plat[2 * j + 1];
      if ((yi > lat) !== (yj > lat) && lon < (xj - xi) * (lat - yi) / (yj - yi) + xi) in_ = !in_;
    }
    return in_;
  }
  function landOp(px, py) {
    var ll = terug(px, py);
    if (!ll) return null;
    var beste = null, opp = Infinity, lid = false;
    for (var c in vormen) {
      if (c === 'EU' || !(data.stelsels[c] || eu[c])) continue;
      var v = vakken[c];
      if (ll[0] < v[0] || ll[0] > v[2] || ll[1] < v[1] || ll[1] > v[3]) continue;
      for (var i = 0; i < vormen[c].length; i++) {
        if (!binnen(vormen[c][i], ll[0], ll[1])) continue;
        if (!data.stelsels[c]) { lid = true; break; }
        var o = (v[2] - v[0]) * (v[3] - v[1]);
        if (o < opp) { opp = o; beste = c; }
        break;
      }
    }
    return beste || (lid && data.stelsels.EU ? 'EU' : null);
  }

  function zweef(e) {
    var p = lokaal(e), c = vormen ? landOp(p[0], p[1]) : null;
    doek.style.cursor = c ? 'pointer' : 'grab';
    if (c === wijs) return;
    wijs = c; vraag();
    if (gekozen) return;
    var l = c && data.stelsels[c];
    if (l) onder.textContent = l.naam + ' (' + c + ') — ' + (l.artikelen ? getal(l.artikelen) + ' ' + T.artikelen + ' · ' + standTekst(l) : T.leeg);
    else familie(null);
  }

  doek.addEventListener('click', function (e) {
    if (verschoven > 6 || !vormen) return;
    var p = lokaal(e), c = landOp(p[0], p[1]);
    if (c) kiesLand(c); else if (gekozen) { legenda(); familie(null, true); vraag(); }
  });
  doek.addEventListener('keydown', function (e) {
    var stap = e.shiftKey ? 30 : 10;
    if (e.key === 'ArrowLeft') lam0 -= stap; else if (e.key === 'ArrowRight') lam0 += stap;
    else if (e.key === 'ArrowUp') phi0 = klem(phi0 + stap); else if (e.key === 'ArrowDown') phi0 = klem(phi0 - stap);
    else if (e.key === '+' || e.key === '=') zoom(1.5); else if (e.key === '-') zoom(1 / 1.5);
    else if (e.key === 'Escape') { legenda(); familie(null, true); }
    else return;
    e.preventDefault(); rust(); vraag();
  });

  // --- het paneel -------------------------------------------------------------------------------------------
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  function standTekst(l) {
    if (l.stand === 'volledig') return (T.volledig || '') + (l.procent != null ? ' · ' + String(l.procent).replace('.', ',') + ' %' : '');
    if (l.totaal) return getal(l.aanwezig) + ' ' + (T.van || '/') + ' ' + getal(l.totaal) + ' ' + T.registerwetten;
    return (T.kern || '') + ' · ' + T.eigen;
  }

  function kiesLand(code) {
    var l = data.stelsels[code];
    if (!l) return;
    gekozen = code;
    var h = '<button type="button" class="atlas-terug" data-terug>← ' + esc(T.terug) + '</button>' +
      '<p class="atlas-paneel-kop fam-' + esc(l.familie) + '">' + esc(l.familie_naam) + '</p>' +
      '<h3 class="atlas-land">' + esc(l.naam) + ' <span class="atlas-code">' + esc(code) + '</span></h3>';
    if (!l.artikelen) {
      h += '<p class="stil">' + esc(T.leeg) + '</p>';
    } else {
      h += '<p class="atlas-stand">' + esc(standTekst(l)) + '</p>';
      h += '<p class="atlas-cijfers"><b>' + getal(l.wetten) + '</b> ' + esc(T.wetten) + ' · <b>' + getal(l.artikelen) + '</b> ' + esc(T.artikelen) + '</p>';
      var max = l.top.length ? l.top[0].artikelen : 1;
      h += '<p class="atlas-paneel-kop">' + esc(T.grootste) + '</p><ol class="atlas-wetten">' + l.top.map(function (r) {
        return '<li><a href="' + esc(r.url) + '" title="' + esc(r.titel) + '"><span class="atlas-wet">' + esc(r.naam) + '</span>' +
          '<span class="atlas-balk" style="--deel:' + Math.max(0.04, Math.sqrt(r.artikelen / max)).toFixed(3) + '"></span>' +
          '<span class="atlas-getal">' + getal(r.artikelen) + '</span></a></li>';
      }).join('') + '</ol>';
    }
    if (T.naar) h += '<a class="knop klein" href="/stelsels/' + esc(code) + '">' + esc(T.naar) + ' →</a>';
    paneel.innerHTML = h;
    familie(null, true);
    onder.textContent = l.naam + ' (' + code + ')';
    var a = code === 'EU' ? [10, 50] : ankers[code];
    if (a) beweegNaar(a[0], a[1] - 4, Math.max(zoomf, code === 'EU' ? 1.6 : 1.9));
    // Op een telefoon staat het paneel onder de bol: even laten zien dat er iets opengaat.
    var r = paneel.getBoundingClientRect();
    if (r.top > window.innerHeight - 80) paneel.scrollIntoView({ behavior: rustig ? 'auto' : 'smooth', block: 'nearest' });
  }

  function legenda() {
    gekozen = null;
    paneel.innerHTML = legendaHTML;
    onder.textContent = onderTekst;
    vraag();
  }

  function familie(sleutel, vast) {
    if (vast) vasteFamilie = sleutel;
    tijdelijkeFamilie = vast ? null : sleutel;
    var f = tijdelijkeFamilie || vasteFamilie;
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
    vraag();
  }

  paneel.addEventListener('click', function (e) {
    if (e.target.closest('[data-terug]')) { legenda(); familie(null, true); beweegNaar(lam0, 20, 1); return; }
    var b = e.target.closest('.atlas-legenda [data-familie]');
    if (b) { var f = b.getAttribute('data-familie'); familie(vasteFamilie === f ? null : f, true); }
  });
  document.addEventListener('hairline:kies', function (e) { familie(e.detail || null); });

  // --- laden ------------------------------------------------------------------------------------------------
  kleuren();
  fetch(fig.getAttribute('data-bol')).then(function (r) { return r.json(); }).then(function (d) {
    vormen = d.landen; ankers = d.ankers || {};
    (d.eu || []).forEach(function (c) { eu[c] = true; });
    for (var c in vormen) {
      var v = [180, 90, -180, -90];
      vormen[c].forEach(function (p) {
        for (var i = 0; i < p.length; i += 2) {
          v[0] = Math.min(v[0], p[i]); v[2] = Math.max(v[2], p[i]); v[1] = Math.min(v[1], p[i + 1]); v[3] = Math.max(v[3], p[i + 1]);
        }
      });
      vakken[c] = v;
    }
    fig.classList.add('is-geladen');
    maat();
  });
})();
