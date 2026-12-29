// Layered procedural sets. World origin is the centre of the stage floor.
// Every layer is drawn far wider than the frame so camera moves never expose an edge.
(function (root) {
  const P = root.Parallax;
  const SPAN = 2600;

  const SKY = {
    dawn: ['#8fb3e0', '#f7c9b6', '#ffe7c7'],
    day: ['#5fb0e6', '#a9d8f2', '#e8f5f7'],
    sunset: ['#4b4a8f', '#e07a6a', '#ffc47a'],
    night: ['#0b1026', '#1c2547', '#34406b'],
  };

  const GROUND = {
    meadow: '#7fbf5a', forest: '#5f9a4f', city: '#8d8f9c', village: '#a8c46a', desert: '#e2b878',
    beach: '#f0d9a0', sea: '#1d6f96', mountains: '#8aa37a', snow: '#eef4fa', space: '#5b5878', underwater: '#d8c48e',
    jungle: '#4f8a45', ruins: '#b9a47e', home: '#c49a6c', kitchen: '#d9d2c4', bedroom: '#b98f6a',
    office: '#9aa3b2', classroom: '#c8a77e', lab: '#c9d6dc', shop: '#c7b299', cafe: '#a87b56',
    castle: '#8f8a86', factory: '#7d838c', hospital: '#d6e4e6', stage: '#7a4a32', studio: '#c9c3d6', cave: '#5d5560',
    farm: '#b99a5a', harbor: '#a88a68', gym: '#4e5563', library: '#8a5e42',
  };
  const WALL = {
    home: '#efd9bd', kitchen: '#f3e6c8', bedroom: '#d9d3ec', office: '#dfe5ec', classroom: '#e9e2c4',
    lab: '#e4eef2', shop: '#f1dcc8', cafe: '#e8cfb0', castle: '#a9a39c', factory: '#9aa2ab',
    hospital: '#e3f1ef', stage: '#3a2340', studio: '#dcd6ea', cave: '#3f3946', gym: '#d5d9e0', library: '#d9c3a0',
  };

  function hsvOf(c) {
    const [r, g, b] = P.rgb(c).map((v) => v / 255);
    const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
    let h = 0;
    if (d) h = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
    return [(h / 6 + 1) % 1, mx ? d / mx : 0, mx];
  }
  function fromHsv(h, s, v) {
    const f = (n) => { const k = (n + h * 6) % 6; return (v - v * s * Math.max(0, Math.min(k, 4 - k, 1))) * 255; };
    return P.hex(f(5), f(3), f(1));
  }
  // Pulls a colour toward a palette hue without greying it out.
  function hueToward(c, base, amt) {
    const [h, s, v] = hsvOf(c), [bh, bs, bv] = hsvOf(base);
    const d = ((h - bh + 1.5) % 1) - 0.5;
    // Every set colour joins the base's hue family; a little of its own hue remains for variety.
    const family = (bh + P.clamp(d, -0.5, 0.5) * (1 - amt) * 0.4 + 1) % 1;
    const sat = P.clamp(P.lerp(s, bs, amt), 0.08, 0.62);
    const val = P.lerp(v, P.clamp(bv + 0.25 + (v - 0.6) * 0.45, 0.2, 0.88), amt);
    return fromHsv(family, sat, val);
  }

  function outdoorTint(c, base) {
    const [h, s, v] = hsvOf(c), [bh, , bv] = hsvOf(base);
    const d = ((bh - h + 1.5) % 1) - 0.5;
    return fromHsv((h + P.clamp(d, -0.04, 0.04) + 1) % 1, Math.min(0.75, s * 1.05), P.lerp(v, P.clamp(bv * 1.3 + (v - 0.6) * 0.5, 0.2, 0.9), 0.35));
  }

  function composed(set, film, time, sky, indoor) {
    const C = film.compose.palette, mode = film.compose.lighting;
    const night = time === 'night', dusk = time === 'sunset' || time === 'dawn';
    const dark = mode === 'glow' ? 0.42 : mode === 'contrast' ? 0.18 : 0.04;
    let base = P.mix(C.base, C.shade, dark);
    if (night) base = P.mix(base, C.shade, indoor ? 0.35 : 0.5);
    else if (time === 'day' && mode === 'soft') base = P.mix(base, '#ffffff', 0.12);
    const light = (c) => {
      // Indoors the room takes the palette; outdoors nature keeps its own hues and is only cooled or warmed.
      let v = indoor ? hueToward(c, C.base, 0.4) : outdoorTint(c, C.base);
      if (night) v = P.mix(v, C.shade, indoor ? 0.28 : 0.45);
      else if (dusk) v = P.mix(v, C.light, 0.12);
      if (dark && !night) v = P.mix(v, C.shade, dark * 0.7);
      if (film.look === 'noir' || P.look.name === 'noir') v = P.mix(v, '#20222e', 0.4);
      return v;
    };
    let top = P.mix(sky[0], C.shade, night ? 0.5 : 0.35 + dark * 0.5);
    let mid = night ? P.mix(sky[1], base, 0.55) : outdoorTint(sky[1], C.base);
    let low = P.mix(sky[2], night ? base : C.light, night ? 0.6 : 0.55);
    if (set.kind === 'space') { top = P.mix('#05060f', C.shade, 0.4); mid = C.shade; low = P.mix(C.shade, C.base, 0.5); }
    if (set.kind === 'underwater') { top = P.mix(base, C.light, 0.3); mid = base; low = C.shade; }
    const wall = P.mix(hueToward(light(WALL[set.kind] || '#e8dcc8'), C.base, 0.4), base, 0.25);
    const ground = indoor ? P.shade(light(GROUND[set.kind] || '#8fbf6a'), -0.12) : light(GROUND[set.kind] || '#8fbf6a');
    const glowLight = C.light;
    return { time, night, indoor, top, mid, low, light, ground, wall, accent: C.secondary, haze: indoor ? wall : low, key: glowLight };
  }

  function palette(set, film) {
    if (film.compose) {
      const time = set.time || 'day';
      return composed(set, film, time, SKY[time] || SKY.day, P.vocab.sets[set.kind] === 'indoor');
    }
    const time = set.time || 'day';
    const sky = SKY[time] || SKY.day;
    const tint = set.tint || film.palette.primary;
    const night = time === 'night';
    const dusk = time === 'sunset' || time === 'dawn';
    const light = (c) => {
      let v = P.mix(c, tint, 0.12);
      // Backgrounds stay a little muted so characters and props stand out.
      const [r, gg, b] = P.rgb(v), grey = (r + gg + b) / 3;
      v = P.mix(v, P.hex(grey, grey, grey), film.look === 'stickman' ? 0.08 : 0.14);
      if (night) v = P.mix(v, '#1a2140', P.vocab.sets[set.kind] === 'indoor' ? 0.3 : 0.5);
      else if (dusk) v = P.mix(v, sky[1], 0.18);
      if (film.look === 'noir') v = P.mix(v, '#20222e', 0.45);
      return v;
    };
    const indoor = P.vocab.sets[set.kind] === 'indoor';
    let top = sky[0], mid = sky[1], low = sky[2];
    if (set.kind === 'space') { top = '#05060f'; mid = '#141433'; low = '#2a1f4d'; }
    if (set.kind === 'underwater') { top = '#3fb6d8'; mid = '#1d7fae'; low = '#0f4c75'; }
    if (film.look === 'noir') { top = P.mix(top, '#0d0f18', 0.6); mid = P.mix(mid, '#1b1e2c', 0.6); low = P.mix(low, '#2c3040', 0.55); }
    return {
      time, night, indoor, top, mid, low, light,
      ground: light(GROUND[set.kind] || '#8fbf6a'),
      wall: light(WALL[set.kind] || '#e8dcc8'),
      accent: film.palette.accent,
      haze: indoor ? light(WALL[set.kind] || '#e8dcc8') : low,
    };
  }

  // Set outlines are thinner and softer than character outlines.
  let setInk = 0;
  function inkPath(g, color) {
    if (!setInk) return;
    g.lineJoin = 'round'; g.lineCap = 'round'; g.lineWidth = setInk;
    g.strokeStyle = P.mix(color, P.look.inkColor, 0.7); g.stroke();
  }
  function inkRect(g, x, y, w, h, color) {
    if (!setInk) return;
    g.beginPath(); g.rect(x, y, w, h); inkPath(g, color);
  }

  const far = (c, pal, k) => P.mix(c, pal.haze, P.clamp(k * (P.look.haze || 0.5) * 1.6));

  function ridge(g, base, amp, color, seed, freq = 260, sharp = false) {
    g.fillStyle = color;
    g.beginPath();
    g.moveTo(-SPAN, 1400);
    for (let x = -SPAN; x <= SPAN; x += 40) {
      let n = Math.sin(x / freq + seed) * 0.6 + Math.sin(x / (freq * 0.43) + seed * 2.1) * 0.3 + Math.sin(x / (freq * 0.21) + seed * 3.7) * 0.1;
      if (sharp) n = 1 - Math.abs(((x / freq + seed) % 2 + 2) % 2 - 1) * 2 + n * 0.25;
      g.lineTo(x, base - amp * (0.5 + 0.5 * n));
    }
    g.lineTo(SPAN, 1400);
    g.closePath();
    g.fill();
    inkPath(g, color);
  }

  function cloud(g, x, y, s, color) {
    g.fillStyle = color;
    g.beginPath();
    for (const [dx, dy, r] of [[0, 0, 50], [55, -22, 62], [115, 0, 48], [60, 14, 50]]) {
      g.moveTo(x + (dx + r) * s, y + dy * s);
      g.arc(x + dx * s, y + dy * s, r * s, 0, Math.PI * 2);
    }
    g.fill();
  }

  function tree(g, x, y, s, leaf, trunk, kind = 'round') {
    g.fillStyle = trunk;
    g.fillRect(x - 12 * s, y - 150 * s, 24 * s, 150 * s);
    inkRect(g, x - 12 * s, y - 150 * s, 24 * s, 150 * s, trunk);
    g.fillStyle = leaf;
    if (kind === 'pine') {
      for (let i = 0; i < 3; i++) {
        const w = (95 - i * 22) * s, by = y - (70 + i * 70) * s;
        g.beginPath(); g.moveTo(x - w, by); g.lineTo(x, by - 130 * s); g.lineTo(x + w, by); g.closePath(); g.fill(); inkPath(g, leaf);
      }
      return;
    }
    if (kind === 'palm') {
      g.fillStyle = leaf;
      for (let i = 0; i < 6; i++) {
        const a = -Math.PI + (i / 5) * Math.PI;
        g.beginPath();
        g.ellipse(x + Math.cos(a) * 60 * s, y - 160 * s + Math.sin(a) * 30 * s + 20 * s, 70 * s, 16 * s, a + 0.3, 0, Math.PI * 2);
        g.fill(); inkPath(g, leaf);
      }
      return;
    }
    const lobes = [[0, -220, 85], [-60, -175, 62], [60, -175, 62], [0, -160, 70]];
    if (setInk) {
      g.fillStyle = P.mix(leaf, P.look.inkColor, 0.7);
      for (const [dx, dy, r] of lobes) { g.beginPath(); g.arc(x + dx * s, y + dy * s, r * s + setInk / 2, 0, Math.PI * 2); g.fill(); }
      g.fillStyle = leaf;
    }
    g.beginPath();
    for (const [dx, dy, r] of lobes) {
      g.moveTo(x + (dx + r) * s, y + dy * s);
      g.arc(x + dx * s, y + dy * s, r * s, 0, Math.PI * 2);
    }
    g.fill();
    g.fillStyle = P.alpha('#ffffff', 0.1);
    g.beginPath(); g.arc(x - 25 * s, y - 245 * s, 40 * s, 0, Math.PI * 2); g.fill();
  }

  function building(g, x, y, w, h, color, win, seed, lit) {
    g.fillStyle = color;
    g.fillRect(x, y - h, w, h + 20);
    g.fillStyle = P.shade(color, -0.12);
    g.fillRect(x + w * 0.78, y - h, w * 0.22, h + 20);
    const cols = Math.max(2, Math.floor(w / 46));
    const rows = Math.floor(h / 60);
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
      const on = P.hash(seed + r * 13 + c * 7) > (lit ? 0.45 : 0.2);
      g.fillStyle = on ? win : P.shade(color, -0.2);
      g.fillRect(x + 14 + c * ((w - 28) / cols), y - h + 20 + r * 60, (w - 28) / cols - 14, 32);
    }
    inkRect(g, x, y - h, w, h + 20, color);
  }

  function house(g, x, y, s, wall, roof, win) {
    g.fillStyle = wall; g.fillRect(x - 90 * s, y - 140 * s, 180 * s, 140 * s); inkRect(g, x - 90 * s, y - 140 * s, 180 * s, 140 * s, wall);
    g.fillStyle = roof; g.beginPath(); g.moveTo(x - 115 * s, y - 135 * s); g.lineTo(x, y - 240 * s); g.lineTo(x + 115 * s, y - 135 * s); g.closePath(); g.fill(); inkPath(g, roof);
    g.fillStyle = P.shade(wall, -0.35); g.fillRect(x - 18 * s, y - 80 * s, 36 * s, 80 * s);
    g.fillStyle = win; g.fillRect(x - 70 * s, y - 110 * s, 34 * s, 34 * s); g.fillRect(x + 36 * s, y - 110 * s, 34 * s, 34 * s);
  }

  function cactus(g, x, y, s, c) {
    P.line(g, [x, y, x, y - 200 * s], c, 34 * s);
    P.line(g, [x, y - 90 * s, x - 50 * s, y - 90 * s, x - 50 * s, y - 150 * s], c, 24 * s);
    P.line(g, [x, y - 120 * s, x + 48 * s, y - 120 * s, x + 48 * s, y - 170 * s], c, 24 * s);
  }

  function column(g, x, y, h, c, broken) {
    g.fillStyle = c;
    g.fillRect(x - 30, y - h, 60, h); inkRect(g, x - 30, y - h, 60, h, c);
    g.fillStyle = P.shade(c, -0.12);
    for (let i = -18; i <= 18; i += 12) g.fillRect(x + i, y - h, 4, h);
    g.fillStyle = P.shade(c, 0.1);
    g.fillRect(x - 44, y - 24, 88, 24);
    if (!broken) g.fillRect(x - 44, y - h - 20, 88, 24);
  }

  function windowPane(g, x, y, w, h, pal, frame) {
    g.fillStyle = frame; g.fillRect(x - 12, y - 12, w + 24, h + 24); inkRect(g, x - 12, y - 12, w + 24, h + 24, frame);
    const gr = g.createLinearGradient(0, y, 0, y + h);
    gr.addColorStop(0, pal.top); gr.addColorStop(1, pal.low);
    g.fillStyle = gr; g.fillRect(x, y, w, h);
    g.save(); g.beginPath(); g.rect(x, y, w, h); g.clip();
    if (pal.key) {
      g.fillStyle = P.alpha(pal.key, 0.55); g.fillRect(x, y, w, h);
      P.disc(g, x + w * 0.72, y + h * 0.3, 26, P.shade(pal.key, 0.6));
    }
    if (pal.night && !pal.key) { P.disc(g, x + w * 0.7, y + h * 0.3, 22, '#f4efd8'); }
    else if (!pal.key) cloud(g, x + w * 0.15, y + h * 0.35, 0.5, 'rgba(255,255,255,0.8)');
    g.fillStyle = pal.light('#7fae7a'); g.beginPath(); g.ellipse(x + w / 2, y + h + 20, w * 0.7, 60, 0, 0, Math.PI * 2); g.fill();
    g.restore();
    g.fillStyle = frame; g.fillRect(x + w / 2 - 5, y, 10, h); g.fillRect(x, y + h / 2 - 5, w, 10);
  }

  function shelfUnit(g, x, y, w, h, wood, seed, items) {
    g.fillStyle = wood; g.fillRect(x, y - h, w, h); inkRect(g, x, y - h, w, h, wood);
    const rows = 4;
    for (let r = 0; r < rows; r++) {
      const ry = y - h + 12 + r * (h / rows);
      g.fillStyle = P.shade(wood, -0.3); g.fillRect(x + 10, ry, w - 20, h / rows - 14);
      let cx = x + 16, i = 0;
      while (cx < x + w - 40) {
        const iw = 16 + P.hash(seed + r * 31 + i) * 22;
        const ih = (h / rows - 24) * (0.55 + P.hash(seed + r * 17 + i * 3) * 0.45);
        g.fillStyle = items[(i + r) % items.length];
        g.fillRect(cx, ry + h / rows - 14 - ih, iw, ih);
        cx += iw + 4; i++;
      }
    }
  }

  function picture(g, x, y, w, h, frame, a, b) {
    g.fillStyle = frame; g.fillRect(x - 8, y - 8, w + 16, h + 16); inkRect(g, x - 8, y - 8, w + 16, h + 16, frame);
    g.fillStyle = a; g.fillRect(x, y, w, h);
    g.fillStyle = b; g.beginPath(); g.moveTo(x, y + h); g.lineTo(x + w * 0.4, y + h * 0.4); g.lineTo(x + w * 0.7, y + h * 0.75); g.lineTo(x + w, y + h * 0.5); g.lineTo(x + w, y + h); g.fill();
  }

  // Returns the static layers for a set. z is depth; 1 is the stage plane.
  function build(set, film) {
    const pal = palette(set, film);
    const seed = P.strSeed((set.base || set.id) + set.kind + ':' + (film.seed || 0)) % 1000;
    const R = P.rng(seed + film.seed);
    const layout = seed % 3;
    const L = pal.light;
    const kind = set.kind;
    const layers = [];
    // Outlines thin out with distance.
    const base = P.look.setInk || 0;
    const add = (z, draw, live) => layers.push({ z, live, draw: draw && ((g) => {
      setInk = z > 3 ? base * 0.6 : z > 1.8 ? base : base * 1.2;
      draw(g); setInk = 0;
    }) });
    const horizon = -150;
    const C = film.compose && film.compose.palette;
    const items = (C ? [C.base, C.secondary, P.mix(C.base, C.light, 0.4), C.light, P.mix(C.secondary, C.shade, 0.3)]
      : [film.palette.primary, film.palette.accent, film.palette.secondary, '#e9c46a', '#8ab17d']).map(L);
    const win = pal.night ? (C ? C.light : '#ffd27a') : L('#cfe6f5');

    if (!pal.indoor) {
      add(8, (g) => {
        const gr = g.createLinearGradient(0, -1700, 0, horizon + 100);
        gr.addColorStop(0, pal.top); gr.addColorStop(0.6, pal.mid); gr.addColorStop(1, pal.low);
        g.fillStyle = gr; g.fillRect(-SPAN, -3000, SPAN * 2, 4400);
        if (pal.night || kind === 'space') {
          for (let i = 0; i < 420; i++) {
            const x = (R() * 2 - 1) * SPAN, y = -2600 + R() * 2500;
            P.disc(g, x, y, 0.8 + R() * 2.2, `rgba(255,255,255,${0.3 + R() * 0.7})`);
          }
        }
        if (kind === 'space') {
          P.glow(g, -500, -900, 700, '#7b4fd1', 0.35);
          P.glow(g, 600, -600, 600, '#2fa7c9', 0.25);
          P.disc(g, 380, -820, 170, '#d98c5f');
          g.strokeStyle = '#f1d3a8'; g.lineWidth = 14; g.beginPath(); g.ellipse(380, -820, 280, 50, -0.3, 0, Math.PI * 2); g.stroke();
        } else if (kind === 'underwater') {
          for (let i = -6; i <= 6; i++) {
            g.fillStyle = 'rgba(255,255,255,0.07)';
            g.beginPath(); g.moveTo(i * 300, -2600); g.lineTo(i * 300 + 120, -2600); g.lineTo(i * 300 + 400, 0); g.lineTo(i * 300 + 100, 0); g.fill();
          }
        } else {
          const sx = (pal.time === 'sunset' ? -260 : 300) * (seed % 2 ? -1 : 1) + (seed % 120);
          const sy = pal.time === 'sunset' || pal.time === 'dawn' ? -420 : -900;
          const sc = pal.night ? '#f3eed6' : pal.time === 'day' ? '#fff4c2' : '#ffd59a';
          P.glow(g, sx, sy, 320, sc, 0.45);
          P.disc(g, sx, sy, pal.night ? 60 : 80, sc);
        }
      });
      if (kind !== 'space' && kind !== 'underwater') {
        const clouds = Array.from({ length: 14 }, (_, i) => [-SPAN + i * 380 + R() * 200, -1250 + R() * 650, 0.7 + R() * 0.9]);
        const cc = pal.night ? 'rgba(120,130,180,0.25)' : pal.time === 'sunset' ? 'rgba(255,200,170,0.75)' : 'rgba(255,255,255,0.85)';
        add(5, null, (g, t) => { for (const [x, y, s] of clouds) cloud(g, x + t * 6 * s, y, s, cc); });
      }

      const F = (c) => far(L(c), pal, 1);
      const M = (c) => far(L(c), pal, 0.45);
      const N = (c) => far(L(c), pal, 0.12);
      const trunk = L('#7a5236');
      const spots = (n, gap, jitter = 0.6) => Array.from({ length: n }, (_, i) => ({ x: -SPAN + (i + R() * jitter) * gap, s: 0.7 + R() * 0.6, r: R() }));

      const farSpots = spots(30, 175), midSpots = spots(18, 290), nearSpots = spots(12, 440);
      add(3.2, (g) => {
        switch (kind) {
          case 'city': for (const s of farSpots) building(g, s.x, horizon, 160, 300 + s.r * 600, F('#7d8aa6'), far(win, pal, 0.8), s.x, pal.night); break;
          case 'mountains': case 'snow': ridge(g, horizon, 900, F(kind === 'snow' ? '#b8c8de' : '#7f8fb0'), seed, 420, true); ridge(g, horizon, 500, F('#9aa8c4'), seed + 2, 300, true); break;
          case 'desert': ridge(g, horizon, 260, F('#d9a066'), seed, 500); break;
          case 'beach': g.fillStyle = F('#3d9cc9'); g.fillRect(-SPAN, horizon - 220, SPAN * 2, 600); ridge(g, horizon - 220, 80, F('#7aa58a'), seed, 600); break;
          case 'harbor': g.fillStyle = F('#3d8cb9'); g.fillRect(-SPAN, horizon - 240, SPAN * 2, 600); for (const s of nearSpots) house(g, s.x, horizon - 230, 0.8, F('#e8e0d0'), F('#b05a4a'), win); break;
          case 'farm': ridge(g, horizon, 220, F('#a9c47a'), seed, 460); for (const s of midSpots) { g.fillStyle = F('#c9b060'); g.fillRect(s.x, horizon - 90 - s.r * 40, 220, 120); } break;
          case 'sea': g.fillStyle = F('#1a628c'); g.fillRect(-SPAN, horizon - 280, SPAN * 2, 700); ridge(g, horizon - 280, 70, F('#24556e'), seed, 520); break;
          case 'space': ridge(g, horizon, 300, '#3a3560', seed, 400, true); break;
          case 'underwater': ridge(g, horizon, 500, '#1a6a94', seed, 300, true); break;
          case 'ruins': ridge(g, horizon, 300, F('#b8a07a'), seed, 400); for (const s of midSpots) column(g, s.x, horizon, 200 + s.r * 300, F('#d8c8a8'), s.r > 0.5); break;
          case 'forest': case 'jungle': ridge(g, horizon, 420, F('#4f8a6a'), seed, 300); for (const s of farSpots) tree(g, s.x, horizon + 10, s.s * 1.4, F('#3f7a5a'), F('#6a5040'), kind === 'forest' ? 'pine' : 'round'); break;
          default: ridge(g, horizon, 380, F('#7fa6b8'), seed, 380); ridge(g, horizon, 200, F('#86b48a'), seed + 1, 260);
        }
      });
      add(2.0, (g) => {
        switch (kind) {
          case 'city': for (const s of midSpots) building(g, s.x, horizon + 20, 240, 260 + s.r * 420, M(items[Math.floor(s.r * items.length)]), win, s.x + 9, pal.night); break;
          case 'village': ridge(g, horizon + 20, 120, M('#8fbf6a'), seed + 4, 300); for (const s of midSpots) house(g, s.x, horizon + 20, s.s * 1.2, M('#f1e2c8'), M(items[Math.floor(s.r * 3)]), win); break;
          case 'desert': ridge(g, horizon + 20, 140, M('#d8a060'), seed + 5, 380); for (const s of nearSpots) cactus(g, s.x, horizon + 20, s.s, M('#5f9a5a')); break;
          case 'beach': for (const s of nearSpots) tree(g, s.x, horizon + 20, s.s * 1.8, M('#4f9a5a'), M('#8a6a4a'), 'palm'); break;
          case 'sea': for (let i = -8; i <= 8; i++) { g.strokeStyle = M('#d7f3ff'); g.lineWidth = 8; g.beginPath(); g.moveTo(i * 280, horizon - 40); g.quadraticCurveTo(i * 280 + 70, horizon - 78, i * 280 + 140, horizon - 40); g.stroke(); } break;
          case 'farm':
            for (const s of nearSpots) {
              if (s.r > 0.5) house(g, s.x, horizon + 20, 1.5, M('#b8523e'), M('#6a4a40'), win);
              else { g.fillStyle = M('#c8ccd2'); g.fillRect(s.x - 50, horizon - 420, 100, 440); P.disc(g, s.x, horizon - 420, 50, M('#9aa0aa')); }
            }
            g.fillStyle = M('#8a6a48'); g.fillRect(-SPAN, horizon - 70, SPAN * 2, 12);
            for (let x = -SPAN; x < SPAN; x += 110) g.fillRect(x, horizon - 110, 16, 130);
            break;
          case 'harbor':
            g.fillStyle = M('#2f7aa8'); g.fillRect(-SPAN, horizon - 160, SPAN * 2, 200);
            for (const s of nearSpots) {
              g.fillStyle = M(items[Math.floor(s.r * 3)]); g.beginPath(); g.moveTo(s.x - 140, horizon - 130); g.lineTo(s.x + 150, horizon - 130); g.lineTo(s.x + 100, horizon - 50); g.lineTo(s.x - 100, horizon - 50); g.fill();
              P.line(g, [s.x, horizon - 130, s.x, horizon - 520], M('#6a5040'), 12);
              g.fillStyle = M('#f4efe4'); g.beginPath(); g.moveTo(s.x + 10, horizon - 500); g.lineTo(s.x + 130, horizon - 170); g.lineTo(s.x + 10, horizon - 170); g.fill();
            }
            break;
          case 'snow': ridge(g, horizon + 20, 160, M('#dfe8f4'), seed + 3, 300); for (const s of midSpots) tree(g, s.x, horizon + 20, s.s * 1.3, M('#4f7a70'), trunk, 'pine'); break;
          case 'space': ridge(g, horizon + 20, 120, '#4a4670', seed + 6, 260); break;
          case 'underwater': ridge(g, horizon + 20, 160, '#2a7a9a', seed + 6, 260); for (const s of midSpots) P.line(g, [s.x, horizon + 20, s.x + 20, horizon - 200 * s.s, s.x - 10, horizon - 320 * s.s], '#3f9a7a', 18); break;
          case 'ruins': for (const s of nearSpots) column(g, s.x, horizon + 20, 300 + s.r * 250, M('#d8c8a8'), s.r > 0.6); break;
          case 'mountains': ridge(g, horizon + 20, 220, M('#6f8f7a'), seed + 7, 300); for (const s of midSpots) tree(g, s.x, horizon + 20, s.s, M('#3f6f55'), trunk, 'pine'); break;
          default: ridge(g, horizon + 20, 110, M('#6fae5a'), seed + 8, 280); for (const s of midSpots) tree(g, s.x, horizon + 20, s.s * (kind === 'meadow' ? 1 : 1.6), M(kind === 'jungle' ? '#2f7a45' : '#4f9a55'), M('#7a5236'), kind === 'forest' ? 'pine' : 'round');
        }
      });
      add(1.35, (g) => {
        for (const s of nearSpots) {
          if (Math.abs(s.x) < 330) continue;
          if (kind === 'city') { P.line(g, [s.x, horizon + 40, s.x, horizon - 420], N('#3a3f4a'), 12); P.disc(g, s.x, horizon - 430, 22, pal.night ? '#ffe08a' : N('#e8e8e8')); if (pal.night) P.glow(g, s.x, horizon - 430, 160, '#ffd27a', 0.4); }
          else if (kind === 'desert') cactus(g, s.x, horizon + 40, 1.3, N('#4f8a4a'));
          else if (kind === 'space' || kind === 'ruins') P.blob(g, [s.x - 80, horizon + 40, s.x - 50, horizon - 60, s.x + 40, horizon - 80, s.x + 90, horizon + 40], N(kind === 'space' ? '#6a6688' : '#a89878'), { ink: 0 });
          else if (kind === 'underwater') P.blob(g, [s.x - 60, horizon + 40, s.x - 30, horizon - 120, s.x + 30, horizon - 100, s.x + 70, horizon + 40], '#e07a8a', { ink: 0 });
          else if (kind === 'farm') { P.disc(g, s.x, horizon - 30, 70, N('#e0b85a')); P.disc(g, s.x, horizon - 30, 34, N('#c9a04a')); }
          else if (kind === 'harbor') { g.fillStyle = N('#6a4a34'); g.fillRect(s.x - 24, horizon - 90, 48, 130); P.disc(g, s.x, horizon - 90, 30, N('#4a3424')); }
          else if (kind === 'beach') tree(g, s.x, horizon + 40, 2.2, N('#3f8a4a'), trunk, 'palm');
          else if (kind === 'sea') { g.strokeStyle = 'rgba(255,255,255,0.55)'; g.lineWidth = 6; g.beginPath(); g.moveTo(s.x, horizon + 30); g.quadraticCurveTo(s.x + 40, horizon, s.x + 90, horizon + 30); g.stroke(); }
          else tree(g, s.x, horizon + 40, 1.5 + s.r * 0.6, N(kind === 'snow' ? '#3f6a60' : '#3f8a50'), trunk, kind === 'forest' || kind === 'snow' || kind === 'mountains' ? 'pine' : 'round');
        }
      });
    } else {
      const wall = pal.wall;
      const trim = P.shade(wall, -0.18);
      const wood = L('#8a5a3a');
      add(2.4, (g) => {
        const gr = g.createLinearGradient(0, -1600, 0, horizon);
        gr.addColorStop(0, P.shade(wall, -0.15)); gr.addColorStop(1, wall);
        g.fillStyle = gr; g.fillRect(-SPAN, -3000, SPAN * 2, 4400);
        if (kind === 'castle' || kind === 'cave' || kind === 'factory') {
          g.strokeStyle = P.alpha(trim, 0.6); g.lineWidth = 3;
          for (let y = -2000, r = 0; y < horizon; y += 70, r++) {
            g.beginPath(); g.moveTo(-SPAN, y); g.lineTo(SPAN, y); g.stroke();
            for (let x = -SPAN + (r % 2) * 70; x < SPAN; x += 140) { g.beginPath(); g.moveTo(x, y); g.lineTo(x, y + 70); g.stroke(); }
          }
        } else if (kind === 'stage') {
          for (let x = -SPAN; x < SPAN; x += 90) { g.fillStyle = (x / 90) % 2 ? '#7a1f3a' : '#8f2a48'; g.fillRect(x, -3000, 90, 3000); }
        } else if (kind !== 'studio') {
          g.fillStyle = P.alpha(trim, 0.18);
          for (let x = -SPAN; x < SPAN; x += 120) g.fillRect(x, -3000, 40, 3000);
        }
        g.fillStyle = trim; g.fillRect(-SPAN, horizon - 40, SPAN * 2, 60);
        const pitch = [420, 470, 390][layout], shift = ((seed % 7) - 3) * 55;
        for (let i = -7; i <= 7; i++) {
          const x = i * pitch + shift;
          const r = P.hash(seed + i * 3.3);
          if (kind !== 'studio' && kind !== 'stage' && kind !== 'cave' && r < 0.12) {
            // An occasional door breaks up the wall.
            g.fillStyle = trim; g.fillRect(x - 120, -640, 240, 490);
            g.fillStyle = wood; g.fillRect(x - 105, -625, 210, 475);
            P.disc(g, x + 75, -380, 10, L('#e8c46a'));
            continue;
          }
          switch (kind) {
            case 'gym':
              if (i % 2 === 0) {
                g.fillStyle = L('#3a404c'); g.fillRect(x - 180, -900, 360, 600); g.fillStyle = L('#b8cfe0'); g.fillRect(x - 168, -888, 336, 576);
              } else {
                g.fillStyle = L('#3a404c'); g.fillRect(x - 150, -820, 18, 670); g.fillRect(x + 132, -820, 18, 670); g.fillRect(x - 150, -820, 300, 16);
                P.line(g, [x - 180, -620, x + 180, -620], L('#8a909a'), 10); P.disc(g, x - 160, -620, 46, L('#2a2e38')); P.disc(g, x + 160, -620, 46, L('#2a2e38'));
              }
              break;
            case 'library':
              if (r < 0.25) windowPane(g, x - 110, -900, 220, 420, pal, wood);
              else shelfUnit(g, x - pitch / 2 + 6, horizon - 10, pitch - 12, 900, wood, seed + i, items);
              break;
            case 'classroom':
              if (i % 2 === 0) { g.fillStyle = wood; g.fillRect(x - 200, -760, 400, 280); g.fillStyle = L('#2f5a48'); g.fillRect(x - 188, -748, 376, 256); g.strokeStyle = 'rgba(255,255,255,0.6)'; g.lineWidth = 4; for (let k = 0; k < 4; k++) { g.beginPath(); g.moveTo(x - 150, -700 + k * 50); g.lineTo(x + 40 + k * 20, -700 + k * 50); g.stroke(); } }
              else windowPane(g, x - 110, -820, 220, 320, pal, L('#ffffff'));
              break;
            case 'lab': case 'hospital':
              g.fillStyle = L('#f4f8fa'); g.fillRect(x - 170, -900, 340, 200);
              g.fillStyle = trim; g.fillRect(x - 2, -900, 4, 200);
              g.fillStyle = L('#ffffff'); g.fillRect(x - 190, -420, 380, 270);
              g.fillStyle = L('#7fa8b8'); g.fillRect(x - 200, -440, 400, 24);
              for (let k = 0; k < 4; k++) { g.fillStyle = items[k]; g.fillRect(x - 150 + k * 80, -520, 30, 80); }
              break;
            case 'shop': case 'cafe': case 'kitchen':
              if (kind === 'kitchen') { g.fillStyle = L('#e8f0f0'); g.fillRect(x - 200, -900, 400, 220); g.fillStyle = trim; g.fillRect(x - 2, -900, 4, 220); g.fillStyle = L('#b98a60'); g.fillRect(x - 210, -430, 420, 280); g.fillStyle = L('#f0ece4'); g.fillRect(x - 210, -450, 420, 24); }
              else shelfUnit(g, x - 180, horizon - 20, 360, 560, wood, seed + i, items);
              break;
            case 'office':
              windowPane(g, x - pitch * 0.42, -1000 - layout * 40, pitch * 0.84, 560, pal, L('#5a6474'));
              break;
            case 'factory':
              g.fillStyle = L('#5a6270'); g.fillRect(x - 20, -2400, 40, 2250); g.fillRect(x - 210, -900, 420, 30);
              g.fillStyle = L('#c9a227'); g.fillRect(x - 120, -600, 240, 160);
              break;
            case 'castle':
              g.fillStyle = pal.top; g.beginPath(); g.moveTo(x - 70, -500); g.lineTo(x - 70, -820); g.arc(x, -820, 70, Math.PI, 0); g.lineTo(x + 70, -500); g.fill();
              g.fillStyle = items[Math.abs(i) % 3]; g.fillRect(x + 150, -1000, 80, 360);
              break;
            case 'cave':
              g.fillStyle = P.shade(wall, -0.3); g.beginPath(); g.moveTo(x - 100, -1500); g.lineTo(x, -1000 - r * 200); g.lineTo(x + 100, -1500); g.fill();
              P.glow(g, x + 150, -400, 120, '#6ad0ff', 0.35);
              break;
            case 'studio':
              P.glow(g, x, -700, 400, items[Math.abs(i) % 3], 0.18);
              break;
            case 'stage':
              P.glow(g, x, -600, 300, '#ffd27a', 0.12);
              break;
            default:
              if ((i + layout) % 2 === 0) windowPane(g, x - 130, -860 - layout * 30, 260, 340, pal, L('#fffaf0'));
              else picture(g, x - 100, -800, 200, 150, wood, items[Math.abs(i) % 3], items[(Math.abs(i) + 1) % 3]);
          }
        }
      });
      add(1.5, (g) => {
        for (let i = -5; i <= 5; i++) {
          const x = i * 520 + 260;
          if (Math.abs(x) < 300) continue;
          switch (kind) {
            case 'office': case 'lab': case 'classroom': case 'library':
              g.fillStyle = L('#b08a64'); g.fillRect(x - 150, -330, 300, 24); g.fillRect(x - 140, -310, 16, 200); g.fillRect(x + 124, -310, 16, 200);
              g.fillStyle = L('#2f3440'); g.fillRect(x - 70, -450, 140, 100); g.fillStyle = L('#7fc4e8'); g.fillRect(x - 60, -440, 120, 80);
              break;
            case 'bedroom':
              g.fillStyle = wood; g.fillRect(x - 200, -420, 30, 300); g.fillStyle = L('#f4f0e8'); g.fillRect(x - 180, -300, 360, 120); g.fillStyle = items[1]; g.fillRect(x - 60, -310, 240, 130);
              break;
            case 'factory':
              g.fillStyle = L('#6a7280'); g.fillRect(x - 140, -520, 280, 400); P.disc(g, x, -380, 60, L('#c9a227'));
              break;
            case 'castle': column(g, x, horizon + 30, 1400, L('#b8b0a6'), false); break;
            case 'cave': P.blob(g, [x - 120, horizon + 40, x - 60, horizon - 200, x + 60, horizon - 160, x + 130, horizon + 40], P.shade(wall, 0.1), { ink: 0 }); break;
            case 'gym':
              g.fillStyle = L('#2f3440'); g.fillRect(x - 150, -280, 300, 24); g.fillRect(x - 130, -260, 18, 140); g.fillRect(x + 112, -260, 18, 140);
              break;
            case 'stage': case 'studio': break;
            case 'hospital':
              g.fillStyle = L('#ffffff'); g.fillRect(x - 180, -320, 360, 80); g.fillStyle = L('#9ab8c0'); g.fillRect(x - 170, -240, 14, 120); g.fillRect(x + 156, -240, 14, 120);
              break;
            default:
              shelfUnit(g, x - 120, horizon + 30, 240, 420, wood, seed + i * 7, items);
              g.fillStyle = L('#c46a4a'); g.fillRect(x + 160, -260, 70, 140);
              tree(g, x + 195, -250, 0.6, L('#4f9a55'), L('#4f9a55'));
          }
        }
      });
    }

    // A little ambient life keeps every set from feeling frozen.
    add(1.3, null, ambient(kind, pal, seed, horizon, film.world.halfWidth));

    // Stage floor: the same plane the characters stand on.
    add(1.0, (g) => {
      const gr = g.createLinearGradient(0, horizon, 0, 900);
      gr.addColorStop(0, P.shade(pal.ground, -0.08)); gr.addColorStop(0.3, pal.ground); gr.addColorStop(1, P.shade(pal.ground, -0.18));
      g.fillStyle = gr; g.fillRect(-SPAN, horizon, SPAN * 2, 1600);
      g.fillStyle = P.alpha('#000000', 0.08); g.fillRect(-SPAN, horizon, SPAN * 2, 18);
      if (setInk) P.line(g, [-SPAN, horizon + 1, SPAN, horizon + 1], P.mix(pal.ground, P.look.inkColor, 0.6), setInk);
      if (kind === 'harbor') {
        g.fillStyle = L('#2f7aa8'); g.fillRect(-SPAN, horizon, SPAN * 2, 80);
        g.strokeStyle = P.alpha('#4a3424', 0.4); g.lineWidth = 4;
        for (let y = horizon + 80; y < 1400; y += 60 + (y - horizon) * 0.12) { g.beginPath(); g.moveTo(-SPAN, y); g.lineTo(SPAN, y); g.stroke(); }
      } else if (kind === 'gym') {
        g.fillStyle = P.alpha(C ? C.secondary : film.palette.accent, 0.5); g.fillRect(-film.world.halfWidth * 0.8, -40, film.world.halfWidth * 1.6, 220);
      } else if (pal.indoor) {
        g.strokeStyle = P.alpha(P.shade(pal.ground, -0.3), 0.35); g.lineWidth = 3;
        for (let i = -20; i <= 20; i++) { g.beginPath(); g.moveTo(i * 110, horizon); g.lineTo(i * 260, 1400); g.stroke(); }
        if (kind === 'home' || kind === 'bedroom') { g.fillStyle = C ? P.alpha(P.mix(C.secondary, C.base, 0.45), 0.6) : P.alpha(film.palette.accent, 0.45); g.beginPath(); g.ellipse(0, 60, 520, 110, 0, 0, Math.PI * 2); g.fill(); }
      } else if (kind === 'city') {
        g.fillStyle = L('#5a5d68'); g.fillRect(-SPAN, horizon, SPAN * 2, 70);
        g.fillStyle = L('#e8e0c0'); for (let x = -SPAN; x < SPAN; x += 160) g.fillRect(x, horizon + 30, 80, 8);
      } else if (kind === 'beach') {
        g.fillStyle = L('#4fb0d8'); g.fillRect(-SPAN, horizon, SPAN * 2, 50);
        g.fillStyle = 'rgba(255,255,255,0.7)'; g.fillRect(-SPAN, horizon + 46, SPAN * 2, 8);
      } else if (kind === 'sea') {
        g.fillStyle = L('#1f7eaa'); g.fillRect(-SPAN, horizon, SPAN * 2, 900);
        for (let i = 0; i < 18; i++) {
          const y = horizon + 30 + i * 36;
          g.strokeStyle = i % 2 ? 'rgba(255,255,255,0.35)' : 'rgba(8,40,70,0.28)';
          g.lineWidth = 7; g.beginPath(); g.moveTo(-SPAN, y);
          for (let x = -SPAN; x <= SPAN; x += 80) g.quadraticCurveTo(x + 20, y - 14, x + 40, y);
          g.stroke();
        }
      } else {
        if (kind === 'farm') {
          g.fillStyle = P.alpha(L('#6f9a45'), 0.7);
          for (let i = -12; i <= 12; i++) { if (Math.abs(i) < 2) continue; g.beginPath(); g.moveTo(i * 160, horizon); g.lineTo(i * 160 + 60, horizon); g.lineTo(i * 480 + 160, 1400); g.lineTo(i * 480, 1400); g.fill(); }
        } else if ((kind === 'meadow' || kind === 'village' || kind === 'forest') && layout !== 2) {
          g.fillStyle = L('#e6d2a4'); g.beginPath(); g.moveTo(-60, horizon); g.lineTo(60, horizon); g.lineTo(700, 1400); g.lineTo(-700, 1400); g.fill();
        }
        for (let i = 0; i < 160; i++) {
          const x = (R() * 2 - 1) * SPAN, y = horizon + 20 + R() * 900;
          g.fillStyle = P.alpha(P.shade(pal.ground, R() > 0.5 ? -0.25 : 0.25), 0.5);
          g.beginPath(); g.ellipse(x, y, 10 + R() * 24, 3 + R() * 5, 0, 0, Math.PI * 2); g.fill();
        }
      }
    });

    // Foreground framing elements sit at the frame edges.
    const fgColor = P.shade(pal.indoor ? P.mix(pal.wall, '#2a2030', 0.6) : L(kind === 'snow' ? '#c8d6e8' : kind === 'desert' ? '#b88a50' : kind === 'space' ? '#2a2640' : kind === 'city' ? '#3a3f4a' : '#2f6a40'), 0.1 * -1);
    const edge = film.world.halfWidth;
    add(0.62, (g) => {
      for (const side of [-1, 1]) {
        const x = side * (edge + 40);
        g.fillStyle = fgColor;
        if (pal.indoor) {
          g.fillRect(side < 0 ? x - 400 : x - 10, -3000, 410, 4400);
          g.fillStyle = P.shade(fgColor, 0.12); g.fillRect(side < 0 ? x - 10 : x - 10, -3000, 20, 4400);
        } else if (kind === 'city') {
          g.fillRect(x - 14, -3000, 28, 4400);
        } else {
          for (let i = 0; i < 6; i++) { g.beginPath(); g.arc(x + side * (i * 50 - 60), 520 - (i % 2) * 50, 130, 0, Math.PI * 2); g.fill(); }
          g.fillRect(side < 0 ? -SPAN : x, 520, SPAN, 900);
        }
      }
    });
    return { pal, layers, horizon };
  }

  function ambient(kind, pal, seed, horizon, half) {
    const span = half * 2 + 600;
    const wrap = (v) => ((((v % span) + span) % span) - span / 2);
    if (!pal.indoor) {
      if (kind === 'space') return (g, t) => { for (let i = 0; i < 14; i++) P.disc(g, (P.hash(seed + i) - 0.5) * span, -400 - P.hash(i * 3) * 900, 2 + 2 * Math.abs(Math.sin(t * 2 + i)), 'rgba(255,255,255,0.7)'); };
      if (kind === 'underwater') return (g, t) => {
        for (let i = 0; i < 5; i++) {
          const x = wrap(i * 400 + t * (30 + i * 6)), y = -380 - P.hash(seed + i) * 500 + Math.sin(t + i) * 12;
          g.fillStyle = 'rgba(20,70,110,0.45)';
          g.beginPath(); g.ellipse(x, y, 22, 10, 0, 0, Math.PI * 2); g.fill();
          g.beginPath(); g.moveTo(x - 18, y); g.lineTo(x - 34, y - 10); g.lineTo(x - 34, y + 10); g.fill();
        }
      };
      if (pal.night) return (g, t) => { for (let i = 0; i < 8; i++) { const a = 0.3 + 0.5 * Math.abs(Math.sin(t * 1.5 + i * 2)); P.glow(g, (P.hash(seed + i) - 0.5) * span + Math.sin(t * 0.5 + i) * 30, horizon - 80 - P.hash(i * 5) * 300, 14, '#f4ffb0', a); } };
      const bird = P.mix(pal.mid, '#1e2433', 0.6);
      return (g, t) => {
        for (let i = 0; i < 3; i++) {
          const x = wrap(i * 160 + t * 40 + seed), y = -620 - i * 50 + Math.sin(t * 0.8 + i) * 14;
          const f = Math.sin(t * 7 + i * 1.3) * 10;
          g.strokeStyle = bird; g.lineWidth = 3.5; g.lineCap = 'round';
          g.beginPath(); g.moveTo(x - 18, y - f); g.quadraticCurveTo(x - 8, y - 8, x, y); g.quadraticCurveTo(x + 8, y - 8, x + 18, y - f); g.stroke();
        }
      };
    }
    if (kind === 'factory' || kind === 'lab') return (g, t) => {
      for (const sd of [-1, 1]) for (let i = 0; i < 4; i++) {
        const q = (t * 0.25 + i / 4 + (sd > 0 ? 0.5 : 0)) % 1;
        P.disc(g, sd * half * 0.8 + Math.sin(q * 5 + i) * 20, -560 - q * 320, 18 + q * 40, `rgba(255,255,255,${0.22 * (1 - q)})`);
      }
    };
    if (kind === 'castle' || kind === 'cave' || kind === 'stage') return (g, t) => {
      for (const sd of [-1, 1]) P.glow(g, sd * half * 0.75, -520, 150 + Math.sin(t * 9 + sd) * 10, kind === 'cave' ? '#6ad0ff' : '#ffb85a', 0.22 + 0.06 * Math.sin(t * 13 + sd));
    };
    if (kind === 'studio') return (g, t) => { P.glow(g, Math.sin(t * 0.3) * half * 0.5, -650, 380, pal.accent, 0.1); };
    // A slow wall clock and a swaying lamp.
    const cx = half * 0.62, cy = -980;
    return (g, t) => {
      P.circ(g, cx, cy, 34, '#fbf7ef', { ink: 3, inkColor: P.shade(pal.wall, -0.5) });
      const a = t * 0.6;
      P.line(g, [cx, cy, cx + Math.cos(a) * 24, cy + Math.sin(a) * 24], '#3a3040', 3);
      P.line(g, [cx, cy, cx - 14, cy - 8], '#3a3040', 4);
      const lx = -half * 0.62, sw = Math.sin(t * 0.9) * 0.03;
      g.save(); g.translate(lx, -1500); g.rotate(sw);
      P.line(g, [0, 0, 0, 420], P.shade(pal.wall, -0.5), 3);
      P.poly(g, [-20, 410, 20, 410, 44, 450, -44, 450], P.mix(pal.accent, pal.wall, 0.4), { ink: 2.5 });
      if (pal.night) P.glow(g, 0, 470, 160, '#ffd98a', 0.3);
      g.restore();
    };
  }

  function weather(g, set, t, W, H, pal) {
    const w = set.weather;
    if (!w || w === 'clear') return;
    const n = w === 'rain' ? 120 : w === 'snow' ? 90 : 40;
    g.save();
    for (let i = 0; i < n; i++) {
      const a = P.hash(i * 1.7), b = P.hash(i * 3.1 + 4), c = P.hash(i * 5.3 + 9);
      let x, y;
      switch (w) {
        case 'rain':
          x = ((a * W + t * 120) % W); y = ((b * H + t * (900 + c * 400)) % H);
          P.line(g, [x, y, x - 6, y + 26], 'rgba(200,220,255,0.45)', 2); break;
        case 'snow':
          x = (a * W + Math.sin(t + i) * 20 + W) % W; y = (b * H + t * (50 + c * 60)) % H;
          P.disc(g, x, y, 2 + c * 4, 'rgba(255,255,255,0.85)'); break;
        case 'wind':
          x = ((a * W + t * 700) % (W + 300)) - 150; y = b * H;
          P.line(g, [x, y, x + 80 + c * 80, y], 'rgba(255,255,255,0.25)', 2); break;
        case 'fog':
          if (i < 6) P.glow(g, ((a * W + t * 20) % (W + 600)) - 300, H * (0.4 + b * 0.4), 400, '#ffffff', 0.18); break;
        case 'embers': case 'fireflies': case 'sparkles': case 'dust': case 'bubbles': {
          const up = w === 'embers' || w === 'bubbles' ? 60 : 10;
          x = (a * W + Math.sin(t * 0.8 + i) * 30 + W) % W; y = (((b * H - t * up * (0.5 + c)) % H) + H) % H;
          const tw = 0.4 + 0.6 * Math.abs(Math.sin(t * 2 + i));
          if (w === 'bubbles') { g.strokeStyle = 'rgba(255,255,255,0.5)'; g.lineWidth = 2; g.beginPath(); g.arc(x, y, 4 + c * 8, 0, Math.PI * 2); g.stroke(); }
          else {
            const col = w === 'embers' ? '#ff9a4a' : w === 'fireflies' ? '#e8ff8a' : w === 'sparkles' ? '#fff6c8' : '#fff0d8';
            P.glow(g, x, y, 10 + c * 10, col, 0.5 * tw); P.disc(g, x, y, 1.5 + c * 2, P.alpha(col, tw));
          }
          break;
        }
        case 'leaves':
          x = (a * W + t * 60 + Math.sin(t + i) * 30) % W; y = (b * H + t * (70 + c * 50)) % H;
          g.fillStyle = c > 0.5 ? '#d98a3a' : '#c9b04a'; g.beginPath(); g.ellipse(x, y, 9, 5, t * 2 + i, 0, Math.PI * 2); g.fill(); break;
      }
    }
    g.restore();
  }

  P.sets = { build, weather, SPAN };
})(typeof window !== 'undefined' ? window : globalThis);
