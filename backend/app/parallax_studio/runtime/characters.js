// Procedural character rig. Appearance comes from each film's cast spec; motion is shared.
(function (root) {
  const P = root.Parallax;
  const { rect, ell, circ, poly, blob, line, limb, lerp, clamp } = P;

  // brow: raise, tilt: inner brow down, eye: openness, mouth: curve, open: mouth open
  const EMO = {
    neutral: [0, 0, 1, 0.15, 0], happy: [0.3, -0.1, 0.95, 1, 0.25], excited: [0.8, -0.2, 1.15, 1, 0.7],
    sad: [0.2, -0.9, 0.75, -0.9, 0], angry: [-0.5, 1, 0.8, -0.7, 0.1], surprised: [1, -0.2, 1.3, 0, 0.8],
    scared: [0.8, -0.8, 1.25, -0.6, 0.5], confused: [0.4, -0.3, 1, -0.2, 0.1], proud: [0.2, 0.2, 0.8, 0.8, 0],
    worried: [0.4, -0.8, 1.05, -0.5, 0.1], determined: [-0.3, 0.6, 0.9, 0.1, 0], tired: [-0.2, -0.3, 0.45, -0.2, 0.1],
    smug: [0.1, 0.3, 0.7, 0.7, 0],
  };
  P.emotion = (name) => EMO[name] || EMO.neutral;
  P.blendEmotion = (a, b, t) => a.map((v, i) => lerp(v, b[i], t));

  // Pose: hand targets relative to shoulder (in arm lengths), body lean, drop, leg spread.
  // [lx, ly, rx, ry, lean, drop, head, legs]
  const POSE = {
    idle: [-0.28, 0.92, 0.28, 0.92, 0, 0, 0, 0],
    talk: [-0.2, 0.92, 0.55, 0.35, 0.02, 0, 0.03, 0],
    point: [-0.18, 0.95, 1.0, -0.05, 0.04, 0, 0.02, 0.1],
    wave: [-0.18, 0.95, 0.55, -0.8, 0, 0, 0.05, 0],
    cheer: [-0.7, -0.75, 0.7, -0.75, 0, 0, 0, 0.15],
    think: [-0.1, 0.7, -0.25, -0.25, 0, 0, 0.1, 0],
    shrug: [-0.75, 0.15, 0.75, 0.15, 0, 0, 0.12, 0],
    surprised: [-0.6, -0.4, 0.6, -0.4, -0.08, 0, -0.05, 0.2],
    sad: [-0.08, 0.98, 0.08, 0.98, 0.06, 0.04, 0.15, 0],
    angry: [-0.35, 0.75, 0.35, 0.75, 0.08, 0, 0, 0.2],
    scared: [0.15, -0.2, -0.15, -0.2, -0.1, 0.08, -0.05, 0],
    laugh: [-0.05, 0.6, 0.05, 0.6, -0.06, 0, -0.1, 0],
    present: [-0.18, 0.95, 0.85, 0.25, 0.02, 0, 0.03, 0],
    hold: [0.2, 0.55, 0.1, 0.5, 0, 0, 0, 0],
    reach: [-0.18, 0.95, 0.95, 0.3, 0.1, 0, 0.05, 0.1],
    sit: [-0.1, 0.8, 0.2, 0.75, 0, 0.42, 0, 0],
    kneel: [-0.15, 0.9, 0.3, 0.8, 0.05, 0.45, 0.05, 0],
    crouch: [0.1, 0.7, 0.3, 0.7, 0.15, 0.5, 0.1, 0.2],
    jump: [-0.55, -0.7, 0.55, -0.7, 0, 0, 0, 0.25],
    clap: [0.32, 0.35, -0.32, 0.35, 0, 0, 0, 0],
    arms_crossed: [0.55, 0.45, -0.55, 0.45, 0, 0, 0.03, 0],
    push: [0.6, 0.15, 0.95, 0.1, 0.15, 0.05, 0, 0.3],
    work: [0.25, 0.55, 0.35, 0.55, 0.08, 0, 0.12, 0],
    phone: [-0.18, 0.95, 0.05, 0.2, 0, 0, 0.12, 0],
    bow: [-0.1, 0.95, 0.1, 0.95, 0.35, 0.05, 0.25, 0],
    dance: [-0.7, -0.5, 0.7, 0.2, 0, 0, 0.1, 0.2],
    facepalm: [-0.18, 0.95, -0.35, -0.45, 0.05, 0, 0.12, 0],
    listen: [-0.18, 0.95, 0.0, -0.45, 0.08, 0, 0.12, 0],
    throw: [-0.3, 0.8, 0.9, -0.3, 0.1, 0, 0, 0.3],
    nod: [-0.18, 0.95, 0.18, 0.95, 0, 0, 0, 0],
    shake_head: [-0.18, 0.95, 0.18, 0.95, 0, 0, 0, 0],
  };
  P.pose = (n) => POSE[n] || POSE.idle;

  function ik(sx, sy, tx, ty, a, b, bend) {
    let dx = tx - sx, dy = ty - sy;
    let d = Math.hypot(dx, dy) || 1;
    const max = (a + b) * 0.999;
    if (d > max) { dx *= max / d; dy *= max / d; d = max; }
    const ang = Math.atan2(dy, dx);
    const cosA = clamp((a * a + d * d - b * b) / (2 * a * d), -1, 1);
    const off = Math.acos(cosA) * bend;
    return [sx + Math.cos(ang + off) * a, sy + Math.sin(ang + off) * a, sx + dx, sy + dy];
  }

  function mouthShape(word, u) {
    if (!word) return 0;
    const clean = word.toLowerCase().replace(/[^a-z]/g, '') || 'a';
    const ch = clean[Math.min(clean.length - 1, Math.floor(u * clean.length))];
    const env = Math.sin(Math.PI * clamp(u));
    const v = 'aeiou'.includes(ch) ? 1 : 'mbp'.includes(ch) ? 0.1 : 0.5;
    return v * (0.35 + 0.65 * env);
  }
  P.mouthShape = mouthShape;

  function face(g, spec, hx, hy, r, st, turn) {
    const e = st.emo;
    const fx = hx + turn * r * 0.22;
    const sp = r * spec.face.eyeGap;
    const ey = hy - r * 0.02;
    const blink = st.blink;
    const open = clamp(e[2], 0.3, 1.35) * (1 - blink);
    const ink = P.look.inkColor;
    for (const sd of [-1, 1]) {
      const ex = fx + sd * sp;
      const er = r * spec.face.eyeSize;
      if (open < 0.15) line(g, [ex - er, ey, ex + er, ey], ink, r * 0.06);
      else if (spec.eyes === 'dot') ell(g, ex + st.look * er * 0.3, ey, er * 0.55, er * 0.7 * open, ink, { ink: 0 });
      else {
        const ry = er * (spec.eyes === 'almond' ? 0.8 : spec.eyes === 'wide' ? 1.25 : 1.05) * open;
        ell(g, ex, ey, er, ry, '#ffffff', { ink: Math.max(1.2, r * 0.035), paper: false });
        circ(g, ex + st.look * er * 0.35 + turn * er * 0.2, ey + er * 0.05, Math.min(er * 0.58, ry * 0.9), spec.iris, { ink: 0, paper: false });
        circ(g, ex + st.look * er * 0.35 + turn * er * 0.2, ey + er * 0.05, Math.min(er * 0.3, ry * 0.6), '#1a1420', { ink: 0, paper: false });
        circ(g, ex + st.look * er * 0.35 + er * 0.2, ey - er * 0.18, er * 0.14, '#ffffff', { ink: 0, paper: false });
      }
      const by = ey - er * 1.55 - e[0] * r * 0.1;
      const tilt = e[1] * r * 0.12;
      line(g, [ex - sd * er * 0.9, by + tilt, ex + sd * er * 1.0, by - tilt * 0.4], P.shade(spec.hair, -0.2), r * spec.face.brow);
    }
    // nose
    const nx = fx + turn * r * 0.08;
    if (spec.face.nose > 0.5) line(g, [nx, hy + r * 0.08, nx + r * 0.08, hy + r * 0.24, nx - r * 0.02, hy + r * 0.27], P.shade(spec.skin, -0.3), r * 0.05);
    else ell(g, nx, hy + r * 0.22, r * 0.08, r * 0.06, P.shade(spec.skin, -0.18), { ink: 0, paper: false });
    // cheeks
    if (e[3] > 0.5) for (const sd of [-1, 1]) ell(g, fx + sd * sp * 1.25, hy + r * 0.3, r * 0.13, r * 0.08, 'rgba(255,110,110,0.25)', { ink: 0, paper: false });
    // mouth
    const my = hy + r * 0.5, mw = r * spec.face.mouth;
    const mo = Math.max(e[4] * 0.6, st.talk);
    if (mo > 0.08) {
      const h = r * 0.05 + mo * r * 0.2;
      P.shape(g, (k) => { k.moveTo(fx - mw, my - e[3] * r * 0.05); k.quadraticCurveTo(fx, my - h * 0.4 + e[3] * r * 0.06, fx + mw, my - e[3] * r * 0.05); k.quadraticCurveTo(fx, my + h * 1.6 + e[3] * r * 0.08, fx - mw, my - e[3] * r * 0.05); }, '#5a1f2a', { ink: r * 0.035, paper: false });
      ell(g, fx, my + h * 0.55, mw * 0.45, h * 0.3, '#e8707a', { ink: 0, paper: false });
    } else {
      g.beginPath(); g.moveTo(fx - mw, my); g.quadraticCurveTo(fx, my + e[3] * r * 0.22, fx + mw, my);
      g.strokeStyle = ink; g.lineWidth = r * 0.055; g.lineCap = 'round'; g.stroke();
    }
  }

  function hairBack(g, spec, hx, hy, r) {
    const c = spec.hair, s = spec.hairStyle;
    if (s === 'long' || s === 'wavy') rect(g, hx - r * 1.08, hy - r * 0.4, r * 2.16, r * (s === 'long' ? 2.1 : 1.7), r * 0.5, c);
    if (s === 'bob') rect(g, hx - r * 1.12, hy - r * 0.5, r * 2.24, r * 1.35, r * 0.45, c);
    if (s === 'afro') circ(g, hx, hy - r * 0.25, r * 1.4, c);
    if (s === 'curly') for (let i = 0; i < 9; i++) { const a = Math.PI + (i / 8) * Math.PI; circ(g, hx + Math.cos(a) * r * 0.95, hy + Math.sin(a) * r * 0.9, r * 0.38, c); }
    if (s === 'bun') circ(g, hx, hy - r * 1.15, r * 0.42, c);
    if (s === 'ponytail') ell(g, hx - r * 1.05, hy + r * 0.2, r * 0.3, r * 0.75, c, { rot: 0.3 });
    if (s === 'braids') for (const sd of [-1, 1]) for (let i = 0; i < 4; i++) circ(g, hx + sd * r * 0.95, hy + r * (0.4 + i * 0.32), r * 0.2, c);
  }
  function hairFront(g, spec, hx, hy, r) {
    const c = spec.hair, s = spec.hairStyle;
    if (s === 'bald') return;
    if (s === 'spiky') {
      const pts = [hx - r * 1.02, hy - r * 0.1];
      for (let i = 0; i <= 8; i++) { const a = Math.PI + (i / 8) * Math.PI; const rr = i % 2 ? r * 1.45 : r * 1.05; pts.push(hx + Math.cos(a) * rr, hy + Math.sin(a) * rr); }
      pts.push(hx + r * 1.02, hy - r * 0.1, hx, hy - r * 0.55);
      poly(g, pts, c); return;
    }
    P.shape(g, (k) => {
      k.moveTo(hx - r * 1.04, hy + r * 0.05);
      k.bezierCurveTo(hx - r * 1.2, hy - r * 1.45, hx + r * 1.2, hy - r * 1.45, hx + r * 1.04, hy + r * 0.05);
      k.quadraticCurveTo(hx + r * 0.8, hy - r * 0.55, hx + r * (spec.face.part * 0.6), hy - r * 0.62);
      k.quadraticCurveTo(hx - r * 0.5, hy - r * 0.3, hx - r * 1.04, hy + r * 0.05);
    }, c, { shadeBox: [hx - r, hy - r * 1.1, r * 2, r] });
  }

  function accessory(g, spec, hx, hy, r, turn) {
    const a = spec.accessory, c = spec.accent;
    const fx = hx + turn * r * 0.22, sp = r * spec.face.eyeGap;
    if (a === 'glasses') { g.strokeStyle = '#2a2030'; g.lineWidth = r * 0.06; for (const sd of [-1, 1]) { g.beginPath(); g.arc(fx + sd * sp, hy, r * 0.24, 0, 7); g.stroke(); } line(g, [fx - sp + r * 0.24, hy, fx + sp - r * 0.24, hy], '#2a2030', r * 0.05); }
    if (a === 'cap') { P.shape(g, (k) => { k.arc(hx, hy - r * 0.35, r * 1.02, Math.PI, 0); k.closePath(); }, c); ell(g, hx + r * 0.6, hy - r * 0.35, r * 0.7, r * 0.13, P.shade(c, -0.15)); }
    if (a === 'hat') { ell(g, hx, hy - r * 0.7, r * 1.45, r * 0.22, c); rect(g, hx - r * 0.7, hy - r * 1.55, r * 1.4, r * 0.9, r * 0.2, c); }
    if (a === 'crown') poly(g, [hx - r * 0.6, hy - r * 0.8, hx - r * 0.7, hy - r * 1.5, hx - r * 0.3, hy - r * 1.15, hx, hy - r * 1.6, hx + r * 0.3, hy - r * 1.15, hx + r * 0.7, hy - r * 1.5, hx + r * 0.6, hy - r * 0.8], '#f2c14e');
    if (a === 'headband') rect(g, hx - r * 1.0, hy - r * 0.62, r * 2, r * 0.2, r * 0.08, c);
    if (a === 'headphones') { g.strokeStyle = '#2a2e38'; g.lineWidth = r * 0.12; g.beginPath(); g.arc(hx, hy, r * 1.08, Math.PI, 0); g.stroke(); for (const sd of [-1, 1]) rect(g, hx + sd * r * 1.05 - r * 0.15, hy - r * 0.25, r * 0.3, r * 0.55, r * 0.12, c); }
    if (a === 'helmet') P.shape(g, (k) => { k.arc(hx, hy - r * 0.2, r * 1.12, Math.PI, 0); k.closePath(); }, c);
    if (a === 'beard') P.shape(g, (k) => { k.moveTo(hx - r * 0.95, hy + r * 0.15); k.quadraticCurveTo(hx - r * 0.8, hy + r * 1.35, hx, hy + r * 1.3); k.quadraticCurveTo(hx + r * 0.8, hy + r * 1.35, hx + r * 0.95, hy + r * 0.15); k.quadraticCurveTo(hx, hy + r * 0.55, hx - r * 0.95, hy + r * 0.15); }, spec.hair);
  }

  function human(g, spec, st) {
    const H = 400;
    const age = spec.age;
    const headR = age === 'child' ? 78 : age === 'teen' ? 66 : 60;
    const bw = { slim: 0.82, average: 1, broad: 1.22, round: 1.3 }[spec.build] || 1;
    const pose = st.pose;
    const t = st.t;
    const legLen = age === 'child' ? 120 : 160;
    const torso = age === 'child' ? 110 : 135;
    const drop = pose[5] * legLen;
    const breathe = Math.sin(t * 2.2 + spec.phase) * 2;
    const walk = st.walk;
    const hipY = -legLen + drop + (walk ? -Math.abs(Math.sin(st.walkPhase)) * 8 : 0);
    const tw = 52 * bw;
    const turn = st.turn;

    // legs
    const legC = spec.pants;
    for (const sd of [-1, 1]) {
      const hx = sd * tw * 0.45;
      let fx = hx + sd * pose[7] * 40, fy = 0;
      if (walk) { const ph = st.walkPhase + (sd > 0 ? Math.PI : 0); fx = hx + Math.sin(ph) * 34; fy = -Math.max(0, Math.cos(ph)) * 18; }
      let kx = (hx + fx) / 2, ky = (hipY + fy) / 2;
      if (st.poseName === 'sit' && drop > 20) { kx = hx + 70 * (drop / (0.42 * legLen)); ky = hipY + 6; fx = kx + 6; }
      else if (drop > 10) { const j = ik(hx, hipY, fx, fy, legLen * 0.52, legLen * 0.52, -1); kx = j[0]; ky = j[1]; }
      if (st.air > 0) { fy = -st.air * 0.3; ky = (hipY + fy) / 2; }
      limb(g, [hx, hipY, kx, ky, fx, fy - 10], legC, 30 * Math.min(1.15, bw));
      ell(g, fx + 10, fy - 8, 24, 12, spec.shoes);
    }

    g.save();
    g.translate(0, hipY);
    g.rotate(pose[4] + (walk ? 0.06 : 0));
    const top = -torso + breathe;
    const sh = top + 18;
    const armL = torso * 0.92;
    const sleeve = spec.outfit === 'tshirt' || spec.outfit === 'dress' ? spec.skin : spec.shirt;
    const arm = (sd, ax, ay) => {
      const sx = sd * tw * 0.92;
      let tx = sx + ax * armL, ty = sh + ay * armL;
      if (st.reach && sd > 0) { tx = st.reach[0]; ty = st.reach[1] - hipY; }
      const j = ik(sx, sh, tx, ty, armL * 0.5, armL * 0.5, sd > 0 ? 1 : -1);
      limb(g, [sx, sh, j[0], j[1], j[2], j[3]], sleeve, 22);
      if (sleeve === spec.skin) limb(g, [sx, sh, lerp(sx, j[0], 0.6), lerp(sh, j[1], 0.6)], spec.shirt, 25);
      circ(g, j[2], j[3], 13, spec.skin);
      return [j[2], j[3]];
    };
    if (spec.accessory === 'backpack') rect(g, -tw - 26, top + 10, 40, torso * 0.7, 14, spec.accent);
    const lx = pose[0] + (walk ? Math.sin(st.walkPhase) * 0.25 : 0);
    const rx = pose[2] - (walk ? Math.sin(st.walkPhase) * 0.25 : 0);
    const front = lx > 0.05 || pose[1] < 0.3;
    if (!front) arm(-1, lx, pose[1]);

    // torso
    const o = spec.outfit;
    if (o === 'dress' || o === 'robe') poly(g, [-tw * 0.8, top, tw * 0.8, top, tw * 1.35, o === 'robe' ? legLen * 0.85 : legLen * 0.45, -tw * 1.35, o === 'robe' ? legLen * 0.85 : legLen * 0.45], spec.shirt, { shadeBox: [-tw, top, tw * 2, torso + 60] });
    rect(g, -tw, top, tw * 2, torso + 8, 26, o === 'labcoat' ? '#f4f6f8' : spec.shirt, { shadeBox: [-tw, top, tw * 2, torso] });
    if (o === 'suit' || o === 'jacket' || o === 'labcoat') { poly(g, [-16, top, 16, top, 0, top + 50], o === 'labcoat' ? spec.shirt : '#ffffff'); if (o === 'suit') poly(g, [-5, top + 8, 5, top + 8, 7, top + 60, 0, top + 70, -7, top + 60], spec.accent, { ink: 0 }); line(g, [0, top + 50, 0, 0], P.shade(spec.shirt, -0.3), 2); }
    if (o === 'hoodie') { rect(g, -tw * 0.5, -40, tw, 26, 10, P.shade(spec.shirt, -0.12)); line(g, [-8, top + 6, -8, top + 36], '#ffffff', 3); line(g, [8, top + 6, 8, top + 36], '#ffffff', 3); }
    if (o === 'overalls') rect(g, -tw * 0.6, top + 40, tw * 1.2, torso - 32, 8, spec.pants);
    if (o === 'apron') rect(g, -tw * 0.6, top + 30, tw * 1.2, torso, 8, '#fbf7ee');
    if (o === 'armor') { rect(g, -tw * 0.8, top + 12, tw * 1.6, torso * 0.55, 14, '#c0c8d4'); for (const sd of [-1, 1]) ell(g, sd * tw, top + 14, 26, 18, '#a8b0bc'); }
    if (o === 'sweater') rect(g, -tw, top + torso * 0.4, tw * 2, 16, 0, spec.accent, { ink: 0 });
    if (o === 'uniform') { rect(g, -tw, -14, tw * 2, 12, 0, '#2a2030', { ink: 0 }); circ(g, tw * 0.45, top + 40, 8, spec.accent); }
    if (o === 'tshirt') circ(g, 0, top + 50, 14, spec.accent, { ink: 0 });
    if (spec.accessory === 'scarf') rect(g, -tw * 0.7, top - 6, tw * 1.4, 20, 10, spec.accent);
    if (spec.accessory === 'bowtie') poly(g, [-16, top + 2, 0, top + 10, 16, top + 2, 16, top + 20, 0, top + 12, -16, top + 20], spec.accent);

    // head
    const hy = top - headR * 0.85;
    rect(g, -12, top - 20, 24, 28, 6, P.shade(spec.skin, -0.1));
    g.save();
    g.translate(0, top);
    g.rotate(pose[6] + st.headTilt);
    g.translate(st.headShift, -top);
    hairBack(g, spec, 0, hy, headR);
    const fs = { round: [1.05, 1], oval: [0.92, 1.08], square: [1.02, 1], heart: [1.04, 1.02], long: [0.86, 1.14] }[spec.faceShape] || [1, 1];
    for (const sd of [-1, 1]) circ(g, sd * headR * fs[0], hy + 4, headR * 0.18, spec.skin);
    if (spec.faceShape === 'square') rect(g, -headR * fs[0], hy - headR, headR * 2 * fs[0], headR * 2, headR * 0.55, spec.skin, { shadeBox: [-headR, hy - headR, headR * 2, headR * 2] });
    else if (spec.faceShape === 'heart') blob(g, [-headR, hy - headR * 0.6, 0, hy - headR * 1.1, headR, hy - headR * 0.6, headR * 0.8, hy + headR * 0.5, 0, hy + headR * 1.1, -headR * 0.8, hy + headR * 0.5], spec.skin, { shadeBox: [-headR, hy - headR, headR * 2, headR * 2] });
    else ell(g, 0, hy, headR * fs[0], headR * fs[1], spec.skin, { shadeBox: [-headR, hy - headR, headR * 2, headR * 2] });
    if (spec.accessory === 'beard') accessory(g, spec, 0, hy, headR, turn);
    face(g, spec, 0, hy, headR, st, turn);
    hairFront(g, spec, 0, hy, headR);
    if (spec.accessory !== 'beard') accessory(g, spec, 0, hy, headR, turn);
    g.restore();

    if (front) arm(-1, lx, pose[1]);
    const hand = arm(1, rx, pose[3]);
    if (st.held) P.props.draw(g, st.held, hand[0] + 6, hand[1] + 30, st.heldSize, { t, on: st.heldOn || 0, fill: 0.6 });
    else if (st.poseName === 'phone') P.props.draw(g, { kind: 'phone', color: '#333333', accent: '#7fc4e8' }, hand[0], hand[1] + 16, 46, { t, on: 1 });
    g.restore();
    return { hand: [hand[0], hand[1] + hipY], head: [0, hipY + hy], top: hipY + hy - headR };
  }

  function robot(g, spec, st) {
    const pose = st.pose, t = st.t;
    const body = spec.shirt, metal = '#c8d0dc';
    const drop = pose[5] * 120;
    const hipY = -120 + drop;
    for (const sd of [-1, 1]) {
      const ph = st.walkPhase + (sd > 0 ? Math.PI : 0);
      const fx = sd * 28 + (st.walk ? Math.sin(ph) * 26 : 0);
      limb(g, [sd * 28, hipY, fx, -12], '#7a8494', 20);
      rect(g, fx - 22, -18, 44, 18, 6, '#4a5260');
    }
    g.save(); g.translate(0, hipY); g.rotate(pose[4]);
    const top = -140 + Math.sin(t * 3 + spec.phase) * 2;
    const arm = (sd, ax, ay) => {
      const sx = sd * 62, sy = top + 24;
      let tx = sx + ax * 120, ty = sy + ay * 120;
      if (st.reach && sd > 0) { tx = st.reach[0]; ty = st.reach[1] - hipY; }
      const j = ik(sx, sy, tx, ty, 60, 60, sd > 0 ? 1 : -1);
      limb(g, [sx, sy, j[0], j[1], j[2], j[3]], '#7a8494', 16);
      circ(g, j[2], j[3], 14, metal);
      return [j[2], j[3]];
    };
    const front = pose[0] > 0.05 || pose[1] < 0.3;
    if (!front) arm(-1, pose[0], pose[1]);
    rect(g, -64, top, 128, 146, 24, body, { shadeBox: [-64, top, 128, 146] });
    rect(g, -34, top + 30, 68, 50, 10, '#2a2e38');
    for (let i = 0; i < 3; i++) circ(g, -18 + i * 18, top + 55, 6, i === Math.floor(t * 3) % 3 ? '#ffffff' : spec.accent, { ink: 0 });
    const hy = top - 62;
    g.save(); g.translate(st.headShift, 0);
    line(g, [0, hy - 50, 0, hy - 84], '#7a8494', 6); circ(g, 0, hy - 88, 10, spec.accent);
    rect(g, -66, hy - 52, 132, 104, 26, metal, { shadeBox: [-66, hy - 52, 132, 104] });
    rect(g, -52, hy - 36, 104, 72, 16, '#1e2430');
    const e = st.emo, ox = st.turn * 8;
    for (const sd of [-1, 1]) ell(g, ox + sd * 22, hy - 8, 10, Math.max(1.5, 11 * e[2] * (1 - st.blink)), spec.accent, { ink: 0 });
    const mo = Math.max(e[4] * 0.5, st.talk);
    if (mo > 0.08) rect(g, ox - 16, hy + 14, 32, 4 + mo * 12, 4, spec.accent, { ink: 0 });
    else { g.beginPath(); g.moveTo(ox - 16, hy + 18); g.quadraticCurveTo(ox, hy + 18 + e[3] * 10, ox + 16, hy + 18); g.strokeStyle = spec.accent; g.lineWidth = 4; g.stroke(); }
    g.restore();
    if (front) arm(-1, pose[0], pose[1]);
    const hand = arm(1, pose[2], pose[3]);
    if (st.held) P.props.draw(g, st.held, hand[0] + 6, hand[1] + 30, st.heldSize, { t, on: st.heldOn || 0, fill: 0.6 });
    g.restore();
    return { hand: [hand[0], hand[1] + hipY], head: [0, hipY + hy], top: hipY + hy - 90 };
  }

  function creature(g, spec, st) {
    const t = st.t, pose = st.pose;
    const c = spec.shirt;
    const sq = 1 + Math.sin(t * 3 + spec.phase) * 0.025 - pose[5] * 0.3;
    const animal = spec.kind === 'animal';
    const sp = spec.species;
    const fur = animal ? spec.skin : c;
    const belly = P.shade(fur, 0.45);
    g.save();
    g.scale(1 / Math.sqrt(sq), sq);
    g.rotate(pose[4] * 0.6);
    const R = 110;
    const by = -R - 20;
    if (animal && sp !== 'bird') limb(g, [-R * 0.8, by + 40, -R * 1.3, by + 10 + Math.sin(t * 6) * 12, -R * 1.4, by - 40], P.shade(fur, -0.1), sp === 'fox' ? 34 : 16);
    for (const sd of [-1, 1]) {
      const ph = st.walkPhase + (sd > 0 ? Math.PI : 0);
      ell(g, sd * 46 + (st.walk ? Math.sin(ph) * 20 : 0), -14 - (st.walk ? Math.max(0, Math.cos(ph)) * 12 : 0), 30, 16, animal && sp === 'bird' ? '#f6a945' : P.shade(fur, -0.2));
    }
    // ears
    const earY = by - R * 0.75;
    if (animal) {
      for (const sd of [-1, 1]) {
        if (sp === 'rabbit') ell(g, sd * 40, earY - 70, 20, 70, fur, { rot: sd * 0.15 });
        else if (sp === 'cat' || sp === 'fox') poly(g, [sd * 30, earY + 10, sd * 80, earY - 60, sd * 90, earY + 30], fur);
        else if (sp === 'dog') ell(g, sd * 95, earY + 50, 24, 55, P.shade(fur, -0.25), { rot: sd * 0.3 });
        else if (sp === 'bear' || sp === 'mouse') circ(g, sd * 75, earY + 5, sp === 'mouse' ? 44 : 30, fur);
      }
    } else {
      for (const sd of [-1, 1]) { line(g, [sd * 30, earY + 10, sd * 50, earY - 50], P.shade(fur, -0.3), 6); circ(g, sd * 50, earY - 54, 12, spec.accent); }
    }
    ell(g, 0, by, R, R * 1.05, fur, { shadeBox: [-R, by - R, R * 2, R * 2] });
    ell(g, 0, by + 45, R * 0.6, R * 0.5, belly, { ink: 0, paper: false });
    const arm = (sd, ax, ay) => {
      const sx = sd * R * 0.85, sy = by + 10;
      let tx = sx + ax * 80, ty = sy + ay * 80;
      if (st.reach && sd > 0) { tx = st.reach[0]; ty = st.reach[1]; }
      const j = ik(sx, sy, tx, ty, 42, 42, sd > 0 ? 1 : -1);
      limb(g, [sx, sy, j[0], j[1], j[2], j[3]], P.shade(fur, -0.08), 24);
      return [j[2], j[3]];
    };
    const front = pose[0] > 0.05 || pose[1] < 0.3;
    if (!front) arm(-1, pose[0], pose[1]);
    const fspec = Object.assign({}, spec, { skin: fur, hair: P.shade(fur, -0.4) });
    face(g, fspec, st.headShift, by - 30, 78, st, st.turn);
    if (animal && sp === 'bird') poly(g, [-14, by - 18, 14, by - 18, 0, by + 4], '#f6a945');
    if (animal && sp !== 'bird') rect(g, -60, by + 40, 120, 14, 7, spec.accent);
    if (front) arm(-1, pose[0], pose[1]);
    const hand = arm(1, pose[2], pose[3]);
    if (st.held) P.props.draw(g, st.held, hand[0] + 6, hand[1] + 30, st.heldSize, { t, on: st.heldOn || 0, fill: 0.6 });
    g.restore();
    return { hand, head: [0, by - 30], top: by - R };
  }

  // Draw a character with feet at (x, y). Returns anchor points in world space.
  function draw(g, spec, x, y, scale, st) {
    g.save();
    g.translate(x, y);
    g.fillStyle = 'rgba(20,10,30,0.22)';
    g.beginPath(); g.ellipse(0, 0, 80 * scale * (1 - Math.min(0.5, st.air / 300)), 16 * scale, 0, 0, 7); g.fill();
    g.translate(0, -st.air * scale);
    const sq = st.squash || 0;
    g.scale(scale * st.facing * (1 + sq), scale * (1 - sq));
    const fn = spec.kind === 'robot' ? robot : spec.kind === 'human' ? human : creature;
    const a = fn(g, spec, st);
    g.restore();
    const w = (p) => [x + p[0] * scale * st.facing, y + (p[1] - st.air) * scale];
    return { hand: w(a.hand), head: w(a.head), top: y + (a.top - st.air) * scale };
  }

  P.characters = { draw, height: (spec) => (spec.kind === 'human' ? (spec.age === 'child' ? 400 : 420) : spec.kind === 'robot' ? 400 : 280) };
})(typeof window !== 'undefined' ? window : globalThis);
