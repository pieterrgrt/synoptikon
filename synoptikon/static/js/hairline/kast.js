/**
 * Kast: one shelf, one volume per legal family. A volume's height follows the
 * articles stored for that family (square root, so the long tail still stands),
 * its thickness the number of systems in it. Each has a spine with raised bands
 * and a page block set into its top. The volume under the pointer is drawn up
 * out of the row; its neighbours follow a little, staggered outwards. A bookend
 * closes the row at the near end. The slider is the lift, in world units.
 *
 * Data comes from the page (window.SYNOPTIKON_KAST); without it, a sample row.
 * The family under the pointer goes to the read-out and, as a `hairline:kies`
 * event on the stage, to the world map beside it.
 */
const { Cam, clamp, facing, fit, prism, proj, rings, seg, tween, tset, tval, tdone, mk, pointer, put, register, disposer, solid } = HL;

const VOORBEELD = [
  { sleutel: "romaans", naam: "romaans", artikelen: 31000, stelsels: 6 },
  { sleutel: "germaans", naam: "germaans", artikelen: 108000, stelsels: 4 },
  { sleutel: "nordisch", naam: "nordisch", artikelen: 2100, stelsels: 3 },
  { sleutel: "gemengd", naam: "gemengd", artikelen: 9800, stelsels: 4 },
  { sleutel: "common_law", naam: "common law", artikelen: 1400, stelsels: 5 },
  { sleutel: "supranationaal", naam: "europees", artikelen: 152000, stelsels: 2 },
];
const D = 21, GAP = 1.2, HMIN = 34, HMAX = 84, SHELF = 4, EDGE = 5, BOOKEND = 2.4;

function mount({ stage, svg, read }, value) {
  const bag = disposer();
  const rij = (globalThis.SYNOPTIKON_KAST || VOORBEELD).slice(0, 9);
  const grootste = Math.max(1, ...rij.map((f) => f.artikelen));
  let lift = value;

  // Lay the volumes out along y, from the far end.
  let y = 0;
  const boeken = rij.map((f, i) => {
    const T = clamp(6 + 1.5 * (f.stelsels || 1), 7, 16);
    // Volumes alternate a little in depth, as books on a real shelf never line up.
    const x0 = i % 3 === 1 ? 2 : i % 3 === 2 ? 0.8 : 0, h = HMIN + (HMAX - HMIN) * Math.sqrt(f.artikelen / grootste);
    const b = { f, i, y0: y, y1: y + T, x0, h, ring: null, inner: null };
    y += T + GAP;
    return b;
  });
  const Y = y - GAP, eindY = Y + 2;

  // The scale follows the row: a short row stands larger. Fitted with the tallest volume lifted.
  const S = clamp(Math.min(310 / ((Y + D + 2 * EDGE) * 0.71), 268 / ((HMAX + 26) * 0.87 + (Y + D) * 0.36)), 1.3, 2.6);
  const C = Cam(45, 0.5, S);
  fit(C, [[-EDGE, -EDGE, -SHELF], [D + EDGE, eindY + BOOKEND + EDGE, -SHELF], [D + EDGE, -EDGE, -SHELF],
    [-EDGE, eindY + BOOKEND + EDGE, -SHELF], [0, 0, HMAX + 26], [D, Y, HMAX * 0.6]], 200, 166);
  const P = proj(C), front = facing(C);

  const g = mk("g", {}, svg);
  const [pr, pi] = rings(-EDGE, -EDGE, D + EDGE, eindY + BOOKEND + EDGE, 4, 1.4);
  put(solid(g), prism(P, front, pr, pi, -SHELF, 0));

  // The tallest volume carries the rest mark: its upper band is bright until the pointer chooses.
  const hoogste = boeken.reduce((a, b) => (b.h > a.h ? b : a));
  for (const b of boeken) {
    [b.ring, b.inner] = rings(b.x0, b.y0, b.x0 + D, b.y1, 1.8, 1);
    b.el = solid(g);
    b.banden = mk("path", { class: "nf lo" }, b.el.g);
    b.z = tween(0);
    b.drawn = NaN;
  }
  // The bookend: an upright plate at the near end of the row.
  const [er, ei] = rings(3, eindY, D - 3, eindY + BOOKEND, 1, 0.8);
  put(solid(g), prism(P, front, er, ei, 0, HMIN));

  function teken(b, z) {
    if (z === b.drawn) return;
    b.drawn = z;
    put(b.el, prism(P, front, b.ring, b.inner, z, z + b.h));
    // Raised bands across the spine (the face at x0 + D): two near the head, one near the foot.
    const xs = b.x0 + D, band = (v) => seg(P(xs, b.y0 + 1, z + v), P(xs, b.y1 - 1, z + v));
    b.banden.setAttribute("d", band(b.h - 8) + band(b.h - 12) + band(7));
  }

  const B = register(stage, (_dt, now) => {
    let bezig = false;
    for (const b of boeken) { teken(b, tval(b.z, now)); if (!tdone(b.z, now)) bezig = true; }
    return bezig;
  });
  bag.add(B.unregister);

  // Hit test on the rest pose only: the volume whose resting spine is nearest the pointer's x,
  // within the band from its resting top to the shelf.
  const rust = boeken.map((b) => ({
    x: P(b.x0 + D / 2, (b.y0 + b.y1) / 2, b.h / 2)[0],
    top: P(b.x0, b.y0, b.h)[1], voet: P(b.x0 + D, b.y1, 0)[1],
  }));
  function raak([sx, sy]) {
    let beste = -1, afstand = Infinity;
    rust.forEach((r, i) => {
      const d = Math.abs(sx - r.x);
      if (sy > r.top - 14 && sy < r.voet + 10 && d < afstand) { beste = i; afstand = d; }
    });
    return afstand < 40 ? beste : -1;
  }

  let act = -2;
  function kies(a) {
    if (a === act) return;
    const now = performance.now(), van = a >= 0 ? a : Math.max(act, 0);
    act = a;
    boeken.forEach((b, i) => {
      const doel = a < 0 ? 0 : i === a ? lift : Math.abs(i - a) === 1 ? lift * 0.16 : 0;
      tset(b.z, doel, now, Math.abs(i - van) * 45);
      b.el.sil.classList.toggle("hi", i === a);
      b.banden.classList.toggle("hi", i === a || (a < 0 && b === hoogste));
      b.banden.classList.toggle("lo", !(i === a || (a < 0 && b === hoogste)));
    });
    const f = a >= 0 ? boeken[a].f : null;
    read.textContent = f ? f.naam + " · " + String(f.artikelen).replace(/\B(?=(\d{3})+(?!\d))/g, ".") : "rest";
    stage.dispatchEvent(new CustomEvent("hairline:kies", { bubbles: true, detail: f ? f.sleutel : null }));
    B.wake();
  }
  kies(-1);

  bag.add(pointer(stage, { move: (p) => kies(raak(p)), down: (p) => kies(raak(p)), leave: () => kies(-1) }));
  bag.add(() => svg.replaceChildren());
  return {
    set: (v) => { lift = v; if (act >= 0) { const a = act; act = -2; kies(a); } },
    destroy: bag.dispose,
  };
}

hairline({
  name: "kast",
  means: "One volume per legal family, as tall as what is stored of it: the one under the pointer is drawn from the shelf.",
  rules: [1, 2, 5, 9],
  range: [10, 20, 30],
  tour: [[150, 150], [215, 120], [265, 170], null],
  mount,
});
