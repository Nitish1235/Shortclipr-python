// Parallax Studio runtime core: math, colour, easing and styled shapes.
(function (root) {
  const P = (root.Parallax = root.Parallax || {});

  P.clamp = (v, a = 0, b = 1) => (v < a ? a : v > b ? b : v);
  P.lerp = (a, b, t) => a + (b - a) * t;
  P.seg = (t, a, b) => P.clamp((t - a) / Math.max(1e-6, b - a));
  P.smooth = (t) => { t = P.clamp(t); return t * t * (3 - 2 * t); };
  P.inOut = (t) => { t = P.clamp(t); return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };
  P.out = (t) => 1 - Math.pow(1 - P.clamp(t), 3);
  P.in = (t) => Math.pow(P.clamp(t), 3);
  P.back = (t) => { t = P.clamp(t); const c = 1.70158; return 1 + (c + 1) * Math.pow(t - 1, 3) + c * Math.pow(t - 1, 2); };

  // Closed-form damped spring, so any frame can be evaluated on its own.
  P.spring = (x, damping = 0.7, freq = 11) => {
    if (x <= 0) return 0;
    if (x >= 1) return 1;
    const z = P.clamp(damping, 0.2, 0.99);
    const wd = freq * Math.sqrt(1 - z * z);
    const f = (u) => 1 - Math.exp(-z * freq * u) * (Math.cos(wd * u) + ((z * freq) / wd) * Math.sin(wd * u));
    return f(x) / f(1);
  };

  P.hash = (n) => {
    const s = Math.sin(n * 127.1 + 311.7) * 43758.5453;
    return s - Math.floor(s);
  };
  P.rng = (seed) => {
    let a = (seed >>> 0) || 1;
    return () => {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  };
  P.strSeed = (s) => {
    let h = 2166136261;
    for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
    return h >>> 0;
  };

  const cache = new Map();
  P.rgb = (hex) => {
    let v = cache.get(hex);
    if (v) return v;
    const h = /^#[0-9a-f]{6}$/i.test(hex) ? hex : '#888888';
    v = [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];
    cache.set(hex, v);
    return v;
  };
  P.hex = (r, g, b) => '#' + [r, g, b].map((c) => Math.round(P.clamp(c, 0, 255)).toString(16).padStart(2, '0')).join('');
  P.mix = (a, b, t) => {
    const A = P.rgb(a), B = P.rgb(b);
    return P.hex(P.lerp(A[0], B[0], t), P.lerp(A[1], B[1], t), P.lerp(A[2], B[2], t));
  };
  P.shade = (c, amt) => (amt < 0 ? P.mix(c, '#140c1c', -amt) : P.mix(c, '#fffaf0', amt));
  P.alpha = (c, a) => { const [r, g, b] = P.rgb(c); return `rgba(${r},${g},${b},${a})`; };
  P.luma = (c) => { const [r, g, b] = P.rgb(c); return (0.299 * r + 0.587 * g + 0.114 * b) / 255; };

  // Current look, set once per film.
  P.look = { ink: 2.2, shade: 0.16, inkColor: '#2a1f2d', paper: false };

  // Fill a path with the look's shading and outline. `path` builds the path.
  P.shape = (g, path, fill, o = {}) => {
    const L = P.look;
    if (L.paper && o.paper !== false) {
      g.save();
      g.translate(o.paperOffset || 3, (o.paperOffset || 3) * 1.3);
      g.beginPath();
      path(g);
      g.fillStyle = 'rgba(30,20,40,0.16)';
      g.fill();
      g.restore();
    }
    g.beginPath();
    path(g);
    g.fillStyle = fill;
    g.fill();
    if (o.shadeBox && L.shade > 0 && typeof fill === 'string' && fill[0] === '#') {
      const [x, y, w, h] = o.shadeBox;
      g.save();
      g.clip();
      g.fillStyle = P.shade(fill, -L.shade);
      g.beginPath();
      g.ellipse(x + w * 1.05, y + h * 0.75, w * 0.42, h * 0.95, 0, 0, Math.PI * 2);
      g.fill();
      g.fillStyle = P.alpha(P.shade(fill, 0.5), 0.35);
      g.beginPath();
      g.ellipse(x + w * 0.25, y + h * 0.2, w * 0.18, h * 0.1, -0.5, 0, Math.PI * 2);
      g.fill();
      g.restore();
      g.beginPath();
      path(g);
    }
    const ink = o.ink === undefined ? L.ink : o.ink;
    if (ink > 0) {
      g.lineJoin = 'round';
      g.lineCap = 'round';
      g.lineWidth = ink * (o.inkScale || 1);
      g.strokeStyle = o.inkColor || L.inkColor;
      g.stroke();
    }
  };

  P.rr = (g, x, y, w, h, r) => {
    r = Math.max(0, Math.min(r, w / 2, h / 2));
    g.moveTo(x + r, y);
    g.arcTo(x + w, y, x + w, y + h, r);
    g.arcTo(x + w, y + h, x, y + h, r);
    g.arcTo(x, y + h, x, y, r);
    g.arcTo(x, y, x + w, y, r);
    g.closePath();
  };
  P.rect = (g, x, y, w, h, r, fill, o) => P.shape(g, (c) => P.rr(c, x, y, w, h, r), fill, o);
  P.ell = (g, x, y, rx, ry, fill, o) => P.shape(g, (c) => c.ellipse(x, y, Math.max(0.1, rx), Math.max(0.1, ry), (o && o.rot) || 0, 0, Math.PI * 2), fill, o);
  P.circ = (g, x, y, r, fill, o) => P.ell(g, x, y, r, r, fill, o);
  P.poly = (g, pts, fill, o) => P.shape(g, (c) => {
    c.moveTo(pts[0], pts[1]);
    for (let i = 2; i < pts.length; i += 2) c.lineTo(pts[i], pts[i + 1]);
    c.closePath();
  }, fill, o);
  P.blob = (g, pts, fill, o) => P.shape(g, (c) => {
    const n = pts.length / 2;
    const mx = (i) => (pts[(i % n) * 2] + pts[((i + 1) % n) * 2]) / 2;
    const my = (i) => (pts[(i % n) * 2 + 1] + pts[((i + 1) % n) * 2 + 1]) / 2;
    c.moveTo(mx(n - 1), my(n - 1));
    for (let i = 0; i < n; i++) c.quadraticCurveTo(pts[i * 2], pts[i * 2 + 1], mx(i), my(i));
    c.closePath();
  }, fill, o);
  P.line = (g, pts, color, w) => {
    g.beginPath();
    g.moveTo(pts[0], pts[1]);
    for (let i = 2; i < pts.length; i += 2) g.lineTo(pts[i], pts[i + 1]);
    g.strokeStyle = color;
    g.lineWidth = w;
    g.lineCap = 'round';
    g.lineJoin = 'round';
    g.stroke();
  };
  P.limb = (g, pts, color, w) => {
    const L = P.look;
    if (L.ink > 0) P.line(g, pts, L.inkColor, w + L.ink * 2);
    P.line(g, pts, color, w);
  };
  P.flat = (g, x, y, w, h, fill) => { g.fillStyle = fill; g.fillRect(x, y, w, h); };
  P.disc = (g, x, y, r, fill) => { g.fillStyle = fill; g.beginPath(); g.arc(x, y, Math.max(0.1, r), 0, Math.PI * 2); g.fill(); };
  P.glow = (g, x, y, r, color, a) => {
    const gr = g.createRadialGradient(x, y, 0, x, y, r);
    gr.addColorStop(0, P.alpha(color, a));
    gr.addColorStop(1, P.alpha(color, 0));
    g.fillStyle = gr;
    g.fillRect(x - r, y - r, r * 2, r * 2);
  };
  P.star = (g, x, y, r, inner, n, fill, o) => {
    const pts = [];
    for (let i = 0; i < n * 2; i++) {
      const a = -Math.PI / 2 + (i * Math.PI) / n;
      const rr = i % 2 ? inner : r;
      pts.push(x + Math.cos(a) * rr, y + Math.sin(a) * rr);
    }
    P.poly(g, pts, fill, o);
  };
  P.font = (size, weight = 800) => `${weight} ${Math.round(size)}px "Noto Sans", "Liberation Sans", Arial, sans-serif`;
})(typeof window !== 'undefined' ? window : globalThis);
