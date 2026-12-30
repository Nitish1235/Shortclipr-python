// Character rendering. Appearance comes from each film's cast spec; motion is shared.
(function (root) {
  const P = root.Parallax;
  const { rect, ell, circ, poly, line, limb, lerp, clamp } = P;
  const RIG = P.rig;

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


  function mouthShape(word, u) {
    if (!word) return 0;
    return RIG.speechAt([[0, 1, word]], clamp(u)).open;
  }
  P.mouthShape = mouthShape;
  P.lips = (word, t) => RIG.speechAt([[word.s, word.e, word.w]], t);

  // Blend two rig poses into one joint frame.
  function joints(st) {
    const cur = RIG.poseFrame(RIG.poseOf(st.poseName), st.t, st.poseT, st.poseDur || 1.0);
    if (!st.poseFrom || st.poseMix >= 1) return cur;
    const prev = RIG.poseFrame(RIG.poseOf(st.poseFrom), st.t, 99, 1.0);
    const out = Object.assign({}, cur);
    for (const k of Object.keys(cur)) if (typeof cur[k] === 'number') out[k] = lerp(prev[k], cur[k], st.poseMix);
    out.legL = cur.legL.map((v, i) => lerp(prev.legL[i], v, st.poseMix));
    out.legR = cur.legR.map((v, i) => lerp(prev.legR[i], v, st.poseMix));
    return out;
  }
  P.joints = joints;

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

  function drawHeld(g, st, hand) {
    const h = st.heldState || { scale: 1, on: 0, fill: 0.6, rot: 0, glow: 0 };
    const size = (st.heldSize / (st.rigK || 1)) * h.scale;
    if (size <= 0.5) return;
    const x = hand[0] + size * 0.12, y = hand[1] - size * 0.18;
    if (h.glow > 0) P.glow(g, x, y, size * 1.1, st.held.accent, 0.55 * h.glow * (0.85 + 0.15 * Math.sin(st.t * 5)));
    g.save();
    g.translate(x, y);
    if (st.facing < 0) g.scale(-1, 1);
    g.rotate(h.rot || 0);
    P.props.draw(g, st.held, 0, size / 2, size, { t: st.t, on: h.on, fill: h.fill, fillK: h.fillK });
    g.restore();
  }


  const LOOKS = { vivid_ink: 'cel_ink', storybook: 'painterly_soft', bold_comic: 'cel_ink', flat_modern: 'editorial_flat', paper_cut: 'paper', noir: 'noir' };
  const HATS = { cap: 'cap', hat: 'fedora', crown: 'crown', helmet: 'helmet' };
  const rigCache = new WeakMap();

  function rigSpec(spec) {
    const look = P.look.name || 'storybook';
    const hit = rigCache.get(spec);
    if (hit && hit.look === look) return hit.r;
    const dna = Object.assign({}, spec.dna || {});
    dna.renderStyle = LOOKS[look] || 'cel_ink';
    const acc = spec.accessory;
    const arch = (spec.identity && spec.identity.archetype) || '';
    if (HATS[acc]) {
      if (acc === 'hat' && (spec.outfit === 'apron' || /chef|baker|cook/i.test(arch))) { dna.hat = 'toque'; dna.hatColor = '#ffffff'; }
      else if (acc === 'hat' && /wizard|witch|mage|sorcerer/i.test(arch)) { dna.hat = 'wizard'; dna.hatColor = spec.accent; }
      else if (acc === 'hat' && /santa|winter|snow|skier/i.test(arch)) { dna.hat = 'beanie'; dna.hatColor = '#d62828'; }
      else { dna.hat = HATS[acc]; dna.hatColor = acc === 'crown' ? '#f2c14e' : spec.accent; }
    }
    if (acc === 'glasses') { dna.glasses = dna.glasses && dna.glasses !== 'none' ? dna.glasses : 'round'; }
    if (acc === 'beard') dna.beard = dna.beard && dna.beard !== 'none' ? dna.beard : 'full';
    const ink = P.look.inkColor;
    const r = {
      skin: spec.skin, hair: spec.hair, hairStyle: spec.hairStyle, iris: spec.iris, outfit: spec.outfit,
      shirt: spec.shirt, pants: spec.pants, accent: spec.accent, shoe: spec.shoes, ink, phase: spec.phase,
      inkWidth: look === 'bold_comic' || look === 'vivid_ink' ? 5.4 : look === 'storybook' ? 4.2 : 4.6,
      build: { slim: 0.84, average: 1, broad: 1.18, round: 1.24 }[spec.build] || 1,
      headScale: { child: 1.28, teen: 1.1, adult: 1, elder: 1 }[spec.age] || 1,
      dna,
    };
    if (acc === 'backpack') r.drawBackOverlay = (g, A) => rect(g, A.shoulderL[0] - 34, -132, 60, 112, 18, spec.accent);
    r.drawBodyOverlay = (g, A) => {
      if (acc === 'scarf') { rect(g, -40, -150, 80, 22, 10, spec.accent); rect(g, 10, -136, 20, 56, 8, P.shade(spec.accent, -0.12)); }
      if (acc === 'bowtie') poly(g, [-18, -138, 0, -130, 18, -138, 18, -118, 0, -126, -18, -118], spec.accent);
      if (acc === 'backpack') for (const sd of [-1, 1]) line(g, [sd * 30, -138, sd * 34, -40], P.shade(spec.accent, -0.2), 9);
      if (spec.outfit === 'tshirt' && spec.emblem) {
        if (spec.emblem === 1) circ(g, 0, -88, 15, spec.accent, { ink: 0, paper: false });
        if (spec.emblem === 2) P.star(g, 0, -88, 18, 8, 5, spec.accent, { ink: 0, paper: false });
        if (spec.emblem === 3) rect(g, -A.waistR[0] * 0.9, -96, A.waistR[0] * 1.8, 12, 0, spec.accent, { ink: 0, paper: false });
      }
    };
    r.drawOverlay = (g, A) => {
      const hw = A.headWidth / 2;
      if (acc === 'headband') {
        const y0 = A.crown[1] + 14;
        P.shape(g, (k) => { k.moveTo(-hw - 1, y0 + 12); k.quadraticCurveTo(0, y0 - 14, hw + 1, y0 + 12); k.lineTo(hw + 1, y0 + 2); k.quadraticCurveTo(0, y0 - 26, -hw - 1, y0 + 2); k.closePath(); }, spec.accent);
      }
      if (acc === 'headphones') {
        g.strokeStyle = '#2a2e38'; g.lineWidth = 8; g.lineCap = 'round';
        const top = A.crown[1] - 10, temple = -82 * (spec.dna && spec.dna.headHeight || 1), ctrl = temple + (top - temple) / 0.75;
        g.beginPath(); g.moveTo(A.earL[0] - 4, A.earL[1]); g.lineTo(-hw - 8, temple); g.bezierCurveTo(-hw - 8, ctrl, hw + 8, ctrl, hw + 8, temple); g.lineTo(A.earR[0] + 4, A.earR[1]); g.stroke();
        for (const e of [A.earL, A.earR]) rect(g, e[0] - 10, e[1] - 18, 20, 36, 9, spec.accent);
      }
      if (spec.dna && spec.dna.mole) P.disc(g, A.mouthCenter[0] + 24, A.mouthCenter[1] - 6, 2.6, P.shade(spec.skin, -0.55));
      if (spec.dna && spec.dna.earrings) for (const e of [A.earL, A.earR]) P.disc(g, e[0], e[1] + 16, 4, '#f2c14e');
    };
    rigCache.set(spec, { look, r });
    return r;
  }

  function human(g, spec, st) {
    const r = rigSpec(spec);
    let pose = st.poseName, from = st.poseFrom, mix = st.poseMix, pt = st.poseT;
    if (st.walk) { from = pose; pose = st.run ? 'run' : 'walk'; mix = st.walkMix; pt = 0; }
    const acting = {
      t: st.t, pose, _poseFrom: from && mix < 1 ? from : null, _poseMix: mix, _poseT: pt, _poseDur: st.poseDur || 1.0,
      expr: st.emoName, _exprFrom: st.emoFrom, _exprMix: st.emoMix, blink: st.blink,
      turn: st.turn, lookX: st.look, facing: 1, scale: 1, showShadow: false,
      stride: st.walkPhase, jumpY: st.air, squash: st.squash, headTilt: st.headTilt,
      lean: st.run ? 0.12 : st.walk ? 0.04 : 0,
      speaking: !!st.lips, lips: st.lips,
      seat: st.seat ? false : undefined, seatHeight: st.seat ? st.seat / HUMAN_K : undefined,
      bulk: st.bulk, regions: !!st.regions,
    };
    if (st.held) acting.drawHandProp = (k) => drawHeld(k, st, [0, 0]);
    else if (st.poseName === 'phone' && !st.walk) acting.drawHandProp = (k) => P.props.draw(k, { kind: 'phone', color: '#333333', accent: '#7fc4e8' }, 0, 14, 52, { t: st.t, on: 1 });
    return RIG.drawCharacter(g, 0, 0, r, acting);
  }

  // Forward-kinematics arm using the same joint angles as the human rig.
  function jointArm(g, sd, sx, sy, up, fore, j, color, handColor, w, st, paw) {
    let a = sd > 0 ? j.aR : j.aL, e = sd > 0 ? j.eR : j.eL;
    if (st.walk) a += Math.sin(st.walkPhase) * 0.22 * (sd > 0 ? -1 : 1);
    if (sd > 0 && st.held && (st.walk || ['idle', 'nod', 'shake_head', 'sad', 'talk', 'present'].includes(st.poseName))) { a = 0.92; e = -0.72; }
    a = clamp(a, -0.08, 3.0);
    const ua = -sd * a, fa = ua + e;
    const ex = sx - Math.sin(ua) * up, ey = sy + Math.cos(ua) * up;
    const hx = ex - Math.sin(fa) * fore, hy = ey + Math.cos(fa) * fore;
    limb(g, [sx, sy, ex, ey, hx, hy], color, w);
    if (sd > 0 && st.held) drawHeld(g, st, [hx, hy]);
    g.save();
    g.translate(hx, hy); g.rotate(fa); g.scale(w / 24, w / 24);
    const kind = sd > 0 && st.held ? 'grip' : sd > 0 ? j.handR : j.handL;
    if (paw) {
      ell(g, 0, 4, 15, 16, handColor);
      for (const fx of [-6, 0, 6]) line(g, [fx, 10, fx, 17], P.shade(handColor, -0.35), 2.5);
    } else RIG.drawHand(g, kind, handColor, P.shade(handColor, -0.18), P.look.inkColor, Math.max(1.5, (P.look.ink || 1.5) * 1.4), sd);
    g.restore();
    return [hx, hy];
  }

  // A plain stool under a seated character when the scene has no seat.
  function stool(g, h, w, half) {
    if (w < 0.5) return;
    g.save(); g.globalAlpha *= clamp((w - 0.5) * 2);
    for (const sd of [-1, 1]) rect(g, sd * (half - 14) - 7, -h + 10, 14, h - 10, 4, '#6e4630');
    rect(g, -half, -h, half * 2, 18, 6, '#8b5a3c');
    g.restore();
  }

  function robot(g, spec, st) {
    const j = st.j, t = st.t;
    const body = spec.shirt, metal = spec.metal || '#c8d0dc', dark = P.shade(metal, -0.4);
    const v = spec.variant || 0;
    const drop = Math.min(70, j.drop * 0.8);
    const sitW = j.seatW;
    const seat = st.seat || 70;
    if (!st.seat) stool(g, seat, sitW, 70);
    const hipY = lerp(-130 + drop, -seat - 6, sitW);
    for (const sd of [-1, 1]) {
      const ph = st.walkPhase + (sd > 0 ? Math.PI : 0);
      let fx = sd * 28 + (st.walk ? Math.sin(ph) * 12 : 0) + drop * 0.5;
      let fy = st.walk ? -Math.max(0, Math.cos(ph)) * 16 : 0;
      let kx = (sd * 28 + fx) / 2 + drop * 0.8, ky = (hipY + fy) / 2;
      if (sitW > 0) {
        kx = lerp(kx, sd * 18 + 62, sitW); ky = lerp(ky, hipY + 4, sitW);
        fx = lerp(fx, sd * 18 + 66, sitW); fy = lerp(fy, Math.min(0, hipY + 70), sitW);
      }
      limb(g, [sd * 28, hipY, kx, ky, fx, fy - 12], dark, 20);
      circ(g, kx, ky, 11, metal);
      rect(g, fx - 20, fy - 18, 48, 18, 6, '#4a5260');
    }
    g.save(); g.translate(0, hipY); g.rotate(j.lean);
    const top = -140 + Math.sin(t * 3 + spec.phase) * 2;
    const bw = [64, 56, 70, 60][v % 4];
    rect(g, -bw, top, bw * 2, 146, v % 2 ? 40 : 20, body, { shadeBox: [-bw, top, bw * 2, 146] });
    rect(g, -34, top + 30, 68, 50, 10, '#2a2e38');
    for (let i = 0; i < 3; i++) circ(g, -18 + i * 18, top + 55, 6, i === Math.floor(t * 3) % 3 ? '#ffffff' : spec.accent, { ink: 0 });
    rect(g, -14, top - 16, 28, 22, 4, dark);
    const hy = top - 62;
    g.save(); g.translate(st.headShift, top); g.rotate(j.tilt + st.headTilt); g.translate(0, -top);
    if (v % 2) for (const sd of [-1, 1]) { line(g, [sd * 36, hy - 46, sd * 46, hy - 80], dark, 5); circ(g, sd * 46, hy - 84, 8, spec.accent); }
    else { line(g, [0, hy - 50, 0, hy - 84], dark, 6); circ(g, 0, hy - 88, 10, spec.accent); }
    for (const sd of [-1, 1]) rect(g, sd * 70 - 8, hy - 18, 16, 36, 5, dark);
    rect(g, -66, hy - 52, 132, 104, [26, 48, 14, 34][v % 4], metal, { shadeBox: [-66, hy - 52, 132, 104] });
    rect(g, -52, hy - 36, 104, 72, 16, '#1e2430');
    const e = st.emo, ox = (st.turn + (j.turn || 0)) * 8;
    const gap = 16 + spec.face.eyeGap * 20, er = 6 + spec.face.eyeSize * 24;
    for (const sd of [-1, 1]) {
      const ry = Math.max(1.5, er * 1.1 * e[2] * (1 - st.blink));
      if (v === 2) rect(g, ox + sd * gap - er, hy - 8 - ry, er * 2, ry * 2, 3, spec.accent, { ink: 0 });
      else ell(g, ox + sd * gap, hy - 8, er, ry, spec.accent, { ink: 0 });
      line(g, [ox + sd * gap - sd * er, hy - 26 + e[1] * 6 - e[0] * 4, ox + sd * gap + sd * er, hy - 26 - e[0] * 4], spec.accent, 3);
    }
    const mo = Math.max(e[4] * 0.5, st.talk);
    if (mo > 0.08) rect(g, ox - 16, hy + 14, 32, 4 + mo * 12, 4, spec.accent, { ink: 0 });
    else { g.beginPath(); g.moveTo(ox - 16, hy + 18); g.quadraticCurveTo(ox, hy + 18 + e[3] * 10, ox + 16, hy + 18); g.strokeStyle = spec.accent; g.lineWidth = 4; g.stroke(); }
    g.restore();
    jointArm(g, -1, -bw - 4, top + 24, 58, 58, j, dark, metal, 17, st);
    const hand = jointArm(g, 1, bw + 4, top + 24, 58, 58, j, dark, metal, 17, st);
    for (const sd of [-1, 1]) circ(g, sd * (bw + 4), top + 24, 14, metal);
    g.restore();
    const c = Math.cos(j.lean), s = Math.sin(j.lean);
    const w = (p) => [p[0] * c - p[1] * s, hipY + p[0] * s + p[1] * c];
    return { hand: w(hand), head: w([0, hy]), top: hipY + hy - 90 };
  }

  function drawBird(g, spec, st, fur, belly, t, j, lift, sq) {
    const flap = Math.sin(t * (st.walk || st.air > 2 ? 18 : 5.5) + spec.phase) * (st.walk || st.air > 2 ? 0.65 : 0.16);
    const hop = st.walk ? Math.abs(Math.sin(st.walkPhase)) * 18 : 0;
    const by = -95 - hop;
    const accent = spec.accent || '#f6a945';
    g.save();
    g.translate(0, -lift);
    g.scale(1 / Math.sqrt(sq), sq);
    g.rotate(j.lean * 0.45);
    // Slender legs & 3-toe feet
    for (const sd of [-1, 1]) {
      const ph = st.walkPhase + (sd > 0 ? Math.PI : 0);
      const fx = sd * 18 + (st.walk ? Math.sin(ph) * 14 : 0);
      const fy = st.walk ? Math.max(0, Math.cos(ph)) * 8 : 0;
      line(g, [fx * 0.7, by + 42, fx, -4 - fy], '#e8932c', 6);
      line(g, [fx, -4 - fy, fx + 16, -2 - fy], '#e8932c', 5);
      line(g, [fx, -4 - fy, fx - 12, -2 - fy], '#e8932c', 5);
    }
    // Tail feathers behind body
    poly(g, [-48, by + 6, -124, by - 22, -112, by + 18, -50, by + 26], P.shade(fur, -0.22));
    poly(g, [-52, by + 14, -118, by + 2, -98, by + 34, -44, by + 30], P.shade(accent, -0.1));
    // Back wing
    g.save();
    g.translate(-6, by - 14);
    g.rotate(-0.4 - flap * 0.75);
    ell(g, -34, -14, 48, 22, P.shade(fur, -0.28), { rot: -0.2 });
    g.restore();
    // Tapered teardrop bird body
    ell(g, 0, by + 4, 62, 46, fur, { rot: -0.18, shadeBox: [-62, by - 46, 124, 96] });
    ell(g, 14, by + 22, 38, 26, belly, { rot: -0.12, ink: 0, paper: false });
    // Distinct smaller head perched forward
    const hx = 44, hy = by - 48;
    g.save();
    g.translate(hx, hy);
    g.rotate(j.tilt + st.headTilt);
    circ(g, 0, 0, 34, fur);
    // Crest feather
    poly(g, [-10, -30, -24, -52, 4, -32], accent);
    // Sharp triangular beak
    poly(g, [28, -4, 64, 4, 26, 16], '#f6a945');
    line(g, [29, 5, 58, 5], P.shade('#f6a945', -0.35), 2);
    // Expressive eye
    const open = clamp(st.emo[2], 0.3, 1.35) * (1 - st.blink);
    if (open < 0.15) line(g, [4, -8, 20, -8], P.look.inkColor, 3.5);
    else {
      circ(g, 12, -8, 9, '#ffffff', { ink: 2, paper: false });
      circ(g, 14, -8, 5, '#1a1420', { ink: 0, paper: false });
      circ(g, 15, -10, 2, '#ffffff', { ink: 0, paper: false });
    }
    g.restore();
    // Front layered flapping wing
    g.save();
    g.translate(-10, by - 4);
    g.rotate(0.18 + flap);
    ell(g, -28, 10, 52, 24, P.shade(fur, -0.14), { rot: 0.16 });
    line(g, [-64, 10, -14, 16], P.shade(accent, 0.1), 4);
    line(g, [-54, 20, -12, 22], P.shade(fur, -0.32), 3);
    g.restore();
    g.restore();
    return { hand: [40, (by - 10) * sq - lift], head: [hx, hy * sq - lift], top: (hy - 42) * sq - lift };
  }

  function creature(g, spec, st) {
    const t = st.t, j = st.j;
    const c = spec.shirt;
    const sitW = j.seatW;
    const seat = st.seat || 60;
    const animal = spec.kind === 'animal';
    const sp = spec.species;
    const fur = animal ? spec.skin : c;
    const belly = P.shade(fur, 0.45);
    const lift = seat * sitW;
    const sq = 1 + Math.sin(t * 3 + spec.phase) * 0.025 - (j.drop / 150) * 0.3 * (1 - sitW);
    if (animal && sp === 'bird') return drawBird(g, spec, st, fur, belly, t, j, lift, sq);
    if (!st.seat) stool(g, seat, sitW, 90);
    g.save();
    g.translate(0, -lift);
    g.scale(1 / Math.sqrt(sq), sq);
    g.rotate(j.lean * 0.6);
    // Distinct per-species proportions (no more identical circles)
    const PROPS = {
      rabbit: { bw: 76, bh: 92, hw: 62, hh: 58, hy: -210, snout: 'short', ear: 'rabbit' },
      fox:    { bw: 72, bh: 82, hw: 66, hh: 56, hy: -206, snout: 'long',  ear: 'pointed' },
      cat:    { bw: 66, bh: 86, hw: 62, hh: 56, hy: -208, snout: 'short', ear: 'pointed' },
      dog:    { bw: 82, bh: 88, hw: 68, hh: 62, hy: -212, snout: 'round', ear: 'floppy' },
      bear:   { bw: 108, bh: 112, hw: 80, hh: 72, hy: -238, snout: 'round', ear: 'round' },
      mouse:  { bw: 60, bh: 68, hw: 54, hh: 48, hy: -172, snout: 'long',  ear: 'mouse' },
    };
    const pr = (animal && PROPS[sp]) || { bw: 92, bh: 98, hw: 76, hh: 70, hy: -205, snout: null, ear: null };
    const by = -pr.bh - 18;
    // Tail matched to species
    if (animal) {
      const wag = Math.sin(t * (sp === 'dog' ? 11 : 5) + spec.phase) * 14;
      if (sp === 'rabbit') circ(g, -pr.bw * 0.85, by + pr.bh * 0.45, 24, '#f4f2ee');
      else if (sp === 'fox') {
        limb(g, [-pr.bw * 0.72, by + 28, -pr.bw * 1.45, by + 10 + wag, -pr.bw * 1.55, by - 48 + wag * 0.5], fur, 38);
        circ(g, -pr.bw * 1.55, by - 48 + wag * 0.5, 19, '#f6f2ea', { ink: 0, paper: false });
      } else if (sp === 'mouse') limb(g, [-pr.bw * 0.7, by + 34, -pr.bw * 1.45, by + 44 + wag * 0.6, -pr.bw * 1.85, by + 12], '#e89ca8', 8);
      else if (sp === 'cat') limb(g, [-pr.bw * 0.7, by + 32, -pr.bw * 1.32, by - 10 + wag, -pr.bw * 1.15, by - 78 + wag * 0.4], P.shade(fur, -0.1), 16);
      else if (sp === 'dog') limb(g, [-pr.bw * 0.78, by + 22, -pr.bw * 1.25, by - 12 + wag, -pr.bw * 1.35, by - 46 + wag], P.shade(fur, -0.12), 18);
      else if (sp === 'bear') circ(g, -pr.bw * 0.85, by + pr.bh * 0.4, 20, P.shade(fur, -0.15));
    }
    // Paws / feet
    for (const sd of [-1, 1]) {
      const ph = st.walkPhase + (sd > 0 ? Math.PI : 0);
      ell(g, sd * (pr.bw * 0.46) + (st.walk ? Math.sin(ph) * 20 : 0), -14 - (st.walk ? Math.max(0, Math.cos(ph)) * 12 : 0), sp === 'rabbit' ? 34 : sp === 'bear' ? 36 : 26, sp === 'bear' ? 20 : 15, P.shade(fur, -0.2));
    }
    // Separate torso & belly
    ell(g, 0, by, pr.bw, pr.bh, fur, { shadeBox: [-pr.bw, by - pr.bh, pr.bw * 2, pr.bh * 2] });
    ell(g, 0, by + pr.bh * 0.28, pr.bw * 0.56, pr.bh * 0.55, belly, { ink: 0, paper: false });
    if (animal) { rect(g, -pr.bw * 0.58, pr.hy + pr.hh * 0.76, pr.bw * 1.16, 13, 6, spec.accent); circ(g, 0, pr.hy + pr.hh * 0.76 + 18, 8, '#f2c14e'); }
    const arm = (sd) => jointArm(g, sd, sd * pr.bw * 0.84, by - pr.bh * 0.12, 34, 28, st.j, P.shade(fur, -0.08), P.shade(fur, -0.12), sp === 'bear' ? 28 : 20, st, true);
    // Distinct head + ears
    const hx = st.headShift, hy = pr.hy;
    g.save();
    g.translate(0, hy + pr.hh * 0.4); g.rotate(j.tilt + st.headTilt); g.translate(0, -(hy + pr.hh * 0.4));
    const earY = hy - pr.hh * 0.52;
    if (animal) {
      for (const sd of [-1, 1]) {
        if (pr.ear === 'rabbit') {
          ell(g, sd * 28, earY - 58, 17, 62, fur, { rot: sd * 0.14 });
          ell(g, sd * 28, earY - 54, 9, 44, '#f0a6b0', { rot: sd * 0.14, ink: 0, paper: false });
        } else if (pr.ear === 'pointed') {
          poly(g, [sd * 18, earY + 12, sd * 56, earY - 56, sd * 68, earY + 20], fur);
          poly(g, [sd * 28, earY + 10, sd * 52, earY - 36, sd * 58, earY + 14], sp === 'fox' ? '#2c2220' : '#f0a6b0', { ink: 0, paper: false });
        } else if (pr.ear === 'floppy') {
          ell(g, sd * (pr.hw + 8), hy + 8, 22, 50, P.shade(fur, -0.25), { rot: sd * 0.25 });
        } else if (pr.ear === 'mouse') {
          circ(g, sd * 52, earY + 2, 38, fur);
          circ(g, sd * 52, earY + 2, 24, '#f0a6b0', { ink: 0, paper: false });
        } else if (pr.ear === 'round') {
          circ(g, sd * 56, earY + 4, 24, fur);
          circ(g, sd * 56, earY + 4, 12, P.shade(fur, -0.25), { ink: 0, paper: false });
        }
      }
    } else {
      const v = spec.variant || 0;
      if (v === 1) { line(g, [0, earY + 10, 0, earY - 58], P.shade(fur, -0.3), 7); circ(g, 0, earY - 64, 14, spec.accent); }
      else if (v === 2) for (const sd of [-1, 1]) poly(g, [sd * 24, earY + 16, sd * 62, earY - 46, sd * 62, earY + 26], spec.accent);
      else if (v === 3) for (const sd of [-1, 1]) ell(g, sd * 68, earY + 10, 22, 42, P.shade(fur, -0.15), { rot: sd * 0.6 });
      else for (const sd of [-1, 1]) { line(g, [sd * 24, earY + 10, sd * 44, earY - 48], P.shade(fur, -0.3), 6); circ(g, sd * 44, earY - 52, 11, spec.accent); }
    }
    ell(g, hx, hy, pr.hw, pr.hh, fur, { shadeBox: [hx - pr.hw, hy - pr.hh, pr.hw * 2, pr.hh * 2] });
    const fspec = Object.assign({}, spec, { skin: fur, hair: P.shade(fur, -0.4) });
    face(g, fspec, hx, hy - (pr.snout ? 18 : 6), pr.hw * 0.72, st, st.turn + (j.turn || 0));
    // Draw muzzle / snout cleanly below eyes without overlapping the mouth
    if (pr.snout === 'long') {
      poly(g, [hx - 18, hy + 10, hx + 18, hy + 10, hx, hy + 42], '#f8f0e4', { ink: 2, paper: false });
      circ(g, hx, hy + 30, 6.5, '#221a1e', { ink: 0, paper: false });
    } else if (pr.snout === 'round') {
      ell(g, hx, hy + 20, pr.hw * 0.4, pr.hh * 0.28, belly, { ink: 0, paper: false });
      ell(g, hx, hy + 14, 10, 7, '#221a1e', { ink: 0, paper: false });
    } else if (pr.snout === 'short') {
      ell(g, hx, hy + 18, pr.hw * 0.28, pr.hh * 0.18, belly, { ink: 0, paper: false });
      poly(g, [hx - 6, hy + 12, hx + 6, hy + 12, hx, hy + 19], '#e88a96', { ink: 0, paper: false });
    }
    if (animal && (sp === 'cat' || sp === 'mouse' || sp === 'rabbit' || sp === 'fox')) {
      for (const sd of [-1, 1]) for (const k of [-1, 1]) line(g, [hx + sd * 22, hy + 14 + k * 4, hx + sd * 62, hy + 12 + k * 10], P.shade(fur, -0.5), 2.2);
    }
    g.restore();
    if (!animal && (spec.variant || 0) % 2) for (const [sx, sy, sr] of [[-48, by - 46, 11], [50, by - 36, 8], [-54, by + 26, 7]]) circ(g, sx, sy, sr, P.shade(fur, -0.18), { ink: 0, paper: false });
    arm(-1);
    const hand = arm(1);
    g.restore();
    return { hand: [hand[0] / Math.sqrt(sq), hand[1] * sq - lift], head: [hx, hy * sq - lift], top: (hy - pr.hh) * sq - lift };
  }

  // Stick figure families. Each film picks one family; each figure varies inside it.
  const STICKS = {
    classic: { limb: 11, head: 62, body: 'line', bw: 0.6, torso: 1.05, arm: 1.05 },
    bean: { limb: 14, head: 72, body: 'bean', bw: 1.15, torso: 0.95, arm: 0.95 },
    blocky: { limb: 13, head: 64, body: 'box', bw: 1.1, torso: 1, arm: 1 },
    doodle: { limb: 9, head: 66, body: 'sketch', bw: 1, torso: 1, arm: 1 },
    chunky: { limb: 20, head: 70, body: 'bean', bw: 1.35, torso: 0.95, arm: 0.95, outlined: true },
    noodle: { limb: 10, head: 60, body: 'tube', bw: 0.75, torso: 1.15, arm: 1.2, bendy: true },
  };
  const STICK_DEFAULT = { style: 'bean', head: 1, torso: 1, width: 1, limb: 1, arm: 1, eye: 'dot', eyeY: 2, brow: 'line', nose: 'none', pattern: 'plain', fringe: 0, volume: 1, hands: 'mitt', feet: 'line', tint: '#fffdf8', blush: false, wobble: 0 };

  function stickman(g, spec, st) {
    const j = st.j, t = st.t, ink = P.look.inkColor;
    const S = spec.stick || STICK_DEFAULT, F = STICKS[S.style] || STICKS.bean, D = spec.dna || {};
    const bulk = st.bulk || 1;
    const W = F.limb * S.limb * bulk;
    const o = { ink: S.style === 'doodle' ? 3.5 : 4.5 };
    const stroke = (pts, color) => {
      let q = pts;
      if (F.bendy && pts.length >= 6) {
        // Curve through the middle joint.
        const [x0, y0, x1, y1, x2, y2] = pts;
        q = [];
        for (let i = 0; i <= 8; i++) { const u = i / 8, a = 1 - u; q.push(a * a * x0 + 2 * a * u * x1 + u * u * x2, a * a * y0 + 2 * a * u * y1 + u * u * y2); }
        q.push(...pts.slice(6));
      } else if (S.style === 'doodle') {
        q = [];
        for (let i = 0; i < pts.length - 2; i += 2) {
          for (let k = 0; k < 4; k++) {
            const u = k / 4, w = Math.sin(S.wobble + i * 1.7 + k * 2.1) * 1.6;
            q.push(lerp(pts[i], pts[i + 2], u) + w, lerp(pts[i + 1], pts[i + 3], u) - w);
          }
        }
        q.push(pts[pts.length - 2], pts[pts.length - 1]);
      }
      if (st.dark) line(g, q, 'rgba(255,248,230,0.75)', W + 8);
      line(g, q, ink, W);
      if (F.outlined && color) line(g, q, color, W * 0.5);
    };
    const seatLift = st.seat ? clamp(st.seat - 72, -30, 110) * j.seatW : 0;
    const bob = st.walk ? Math.abs(Math.sin(st.walkPhase)) * 6 * st.walkMix : 0;
    const hipY = -150 + j.drop - seatLift - bob;
    const hipX = -30 * j.seatW;
    if (!st.seat) stool(g, 72, j.seatW, 50);
    for (const sd of [-1, 1]) {
      let [kx, ky, fx, fy] = sd < 0 ? j.legL : j.legR;
      ky -= seatLift; fy -= Math.max(0, seatLift) * 0.85;
      if (st.walk) {
        const ph = st.walkPhase + (sd > 0 ? Math.PI : 0), amp = (st.run ? 34 : 22) * st.walkMix;
        fx += Math.sin(ph) * amp; fy -= Math.max(0, Math.cos(ph)) * amp * 0.7;
        kx = (hipX + fx) / 2 + 14 * st.walkMix; ky = (hipY + fy) / 2;
      }
      const hx0 = hipX + sd * (F.body === 'line' ? 2 : 8);
      if (S.feet === 'shoe') { stroke([hx0, hipY, kx, ky, fx, fy - 8], spec.pants); ell(g, fx + 8, fy - 7, 17, 9, spec.shoes || ink, { ink: 3.5 }); }
      else stroke([hx0, hipY, kx, ky, fx, fy - 6, fx + 16, fy - 6], spec.pants);
    }
    const lean = j.lean + (st.run ? 0.12 : st.walk ? 0.04 : 0);
    g.save(); g.translate(hipX, hipY); g.rotate(lean);
    const breathe = Math.sin(t * 2.2 + spec.phase) * 1.5;
    const top = -120 * F.torso * S.torso + breathe;
    const bw = ({ slim: 20, average: 26, broad: 34, round: 36 }[spec.build] || 26) * F.bw * S.width * bulk;
    const L = 55 * F.arm * S.arm;
    const arm = (sd) => {
      let a = sd > 0 ? j.aR : j.aL, e = sd > 0 ? j.eR : j.eL;
      if (st.walk) a += Math.sin(st.walkPhase) * 0.25 * (sd > 0 ? -1 : 1);
      if (sd > 0 && st.held && (st.walk || ['idle', 'nod', 'shake_head', 'sad', 'talk', 'present'].includes(st.poseName))) { a = 0.92; e = -0.72; }
      a = clamp(a, -0.08, 3.0);
      const sx = sd * (F.body === 'line' ? 2 : bw - 4), sy = top + 22;
      let ua = -sd * a, fa = ua + e;
      // Keep raised arms clear of the big head.
      if (a > 1.7) {
        const k = clamp((a - 1.7) / 0.6);
        ua = lerp(ua, -sd * Math.min(a, 2.15), k);
        fa = lerp(fa, -sd * 2.75, k);
      }
      const ex = sx - Math.sin(ua) * L, ey = sy + Math.cos(ua) * L;
      const hx = ex - Math.sin(fa) * L, hy = ey + Math.cos(fa) * L;
      stroke([sx, sy, ex, ey, hx, hy], spec.shirt);
      if (sd > 0 && st.held) drawHeld(g, st, [hx, hy]);
      else if (sd > 0 && st.poseName === 'phone' && !st.walk) P.props.draw(g, { kind: 'phone', color: '#333333', accent: '#7fc4e8' }, hx, hy + 14, 52, { t, on: 1 });
      if (S.hands === 'dot') circ(g, hx, hy, W * 0.75, ink, { ink: 0 });
      else circ(g, hx, hy, Math.max(9, W * 0.8), S.tint, { ink: 4 });
      return [hx, hy];
    };
    const acc = spec.accessory;
    if (acc === 'backpack') rect(g, -bw - 22, top + 14, 30, 70, 10, spec.accent, o);
    arm(-1);
    stroke([0, 0, 0, top - 20]);
    const dress = spec.outfit === 'dress' || spec.outfit === 'robe';
    const bodyPath = (k) => {
      const y0 = top + 4, y1 = 0;
      if (dress) { k.moveTo(-bw * 0.7, y0); k.lineTo(bw * 0.7, y0); k.lineTo(bw * 1.6 + 8, y1 + 8); k.lineTo(-bw * 1.6 - 8, y1 + 8); k.closePath(); }
      else if (F.body === 'box') P.rr(k, -bw, y0, bw * 2, y1 - y0, 8);
      else if (F.body === 'tube') P.rr(k, -bw * 0.8, y0, bw * 1.6, y1 - y0, bw * 0.8);
      else if (F.body === 'sketch') { k.moveTo(-bw, y0 + 6); k.lineTo(bw, y0); k.lineTo(bw * 1.15, y1); k.lineTo(-bw * 1.1, y1 + 2); k.closePath(); }
      else if (F.body === 'line') { k.moveTo(-bw, y0 + 10); k.lineTo(bw, y0 + 10); k.lineTo(bw * 0.6, y1 - 30); k.lineTo(-bw * 0.6, y1 - 30); k.closePath(); }
      else { k.moveTo(-bw * 0.75, y0 + 8); k.quadraticCurveTo(0, y0 - 6, bw * 0.75, y0 + 8); k.quadraticCurveTo(bw * 1.35, y1 - 10, bw * 0.8, y1); k.lineTo(-bw * 0.8, y1); k.quadraticCurveTo(-bw * 1.35, y1 - 10, -bw * 0.75, y0 + 8); k.closePath(); }
    };
    const shirt = spec.outfit === 'labcoat' ? '#f4f6f8' : spec.outfit === 'armor' ? '#aab2bf' : spec.shirt;
    P.shape(g, bodyPath, shirt, o);
    g.save(); g.beginPath(); bodyPath(g); g.clip();
    const by0 = top + 4, bh = -by0, A = spec.accent, dk = P.shade(shirt, -0.25);
    const outfit = spec.outfit;
    if (outfit === 'suit' || outfit === 'jacket' || outfit === 'labcoat') {
      poly(g, [-12, by0, 12, by0, 0, by0 + bh * 0.45], outfit === 'labcoat' ? spec.shirt : '#f4f4f4', { ink: 0 });
      if (outfit === 'suit') poly(g, [-4, by0 + 6, 4, by0 + 6, 6, by0 + bh * 0.45, 0, by0 + bh * 0.55, -6, by0 + bh * 0.45], A, { ink: 0 });
      line(g, [0, by0 + bh * 0.45, 0, 0], dk, 3);
    } else if (outfit === 'overalls' || outfit === 'apron') {
      rect(g, -bw * 0.65, by0 + bh * 0.3, bw * 1.3, bh, 4, outfit === 'apron' ? '#fbf7ef' : spec.pants, { ink: 0 });
      for (const sd of [-1, 1]) line(g, [sd * bw * 0.5, by0, sd * bw * 0.5, by0 + bh * 0.32], outfit === 'apron' ? '#fbf7ef' : spec.pants, 6);
    } else if (outfit === 'hoodie') {
      rect(g, -bw * 0.6, by0 + bh * 0.6, bw * 1.2, bh * 0.25, 8, dk, { ink: 0 });
      for (const sd of [-1, 1]) line(g, [sd * 6, by0 + 4, sd * 6, by0 + 28], '#ffffff', 3);
    } else if (outfit === 'armor') {
      for (let i = 1; i < 4; i++) line(g, [-bw * 2, by0 + bh * i / 4, bw * 2, by0 + bh * i / 4], dk, 3);
      rect(g, -6, by0, 12, bh, 0, spec.shirt, { ink: 0 });
    } else if (outfit === 'uniform') {
      for (let i = 0; i < 3; i++) circ(g, 0, by0 + 22 + i * 24, 3.5, '#f2c14e', { ink: 0 });
      rect(g, -bw * 2, -16, bw * 4, 10, 0, dk, { ink: 0 });
    } else {
      switch (S.pattern) {
        case 'stripe': for (let i = 1; i < 4; i++) rect(g, -bw * 2, by0 + bh * i / 4.5, bw * 4, 9, 0, A, { ink: 0 }); break;
        case 'buttons': for (let i = 0; i < 3; i++) circ(g, 0, by0 + 24 + i * 24, 4, dk, { ink: 0 }); break;
        case 'tie': poly(g, [-5, by0 + 8, 5, by0 + 8, 7, by0 + bh * 0.55, 0, by0 + bh * 0.65, -7, by0 + bh * 0.55], A, { ink: 0 }); break;
        case 'collar': poly(g, [-bw, by0, 0, by0 + 22, bw, by0], '#ffffff', { ink: 0 }); break;
        case 'pocket': rect(g, bw * 0.1, by0 + 28, bw * 0.55, 16, 3, dk, { ink: 0 }); break;
        case 'badge': P.star(g, 0, by0 + bh * 0.42, Math.min(14, bw * 0.6), Math.min(6, bw * 0.26), 5, A, { ink: 0 }); break;
        case 'belt': rect(g, -bw * 2, -22, bw * 4, 10, 0, dk, { ink: 0 }); rect(g, -6, -23, 12, 12, 2, A, { ink: 0 }); break;
        case 'dots': for (let i = 0; i < 6; i++) circ(g, ((i % 2) - 0.5) * bw, by0 + 20 + i * 16, 4, A, { ink: 0 }); break;
      }
    }
    g.restore();
    P.shape(g, bodyPath, 'rgba(0,0,0,0)', o);
    if (acc === 'scarf') { rect(g, -bw - 4, top, bw * 2 + 8, 16, 8, A, { ink: 4 }); rect(g, 6, top + 10, 14, 36, 6, A, { ink: 4 }); }
    if (acc === 'bowtie') poly(g, [-16, top + 14, 0, top + 22, 16, top + 14, 16, top + 30, 0, top + 22, -16, top + 30], A, { ink: 3.5 });

    const R = F.head * S.head * ({ child: 1.15, teen: 1.05 }[spec.age] || 1);
    const rx = R * clamp(D.headWidth || 1, 0.82, 1.18), ry = R * clamp(D.headHeight || 1, 0.88, 1.2);
    const hy = top - ry + 6;
    g.save(); g.translate(st.headShift, top); g.rotate(j.tilt + st.headTilt); g.translate(0, -top);
    const jaw = clamp(D.jawWidth || 0.8, 0.4, 1.05);
    const headPath = (k, pad = 0) => {
      const X = rx + pad, Y = ry + pad;
      if (S.style === 'blocky') { P.rr(k, -X, hy - Y, X * 2, Y * 2, X * 0.35); return; }
      const jw = 0.55 + jaw * 0.45;
      k.moveTo(0, hy - Y);
      k.bezierCurveTo(X * 0.62, hy - Y, X, hy - Y * 0.58, X, hy);
      k.bezierCurveTo(X, hy + Y * 0.55 * jw + Y * 0.1, X * 0.6 * jw, hy + Y, 0, hy + Y);
      k.bezierCurveTo(-X * 0.6 * jw, hy + Y, -X, hy + Y * 0.55 * jw + Y * 0.1, -X, hy);
      k.bezierCurveTo(-X, hy - Y * 0.58, -X * 0.62, hy - Y, 0, hy - Y);
      k.closePath();
    };
    const hs = spec.hairStyle, hc = spec.hair, vol = S.volume;
    const longHair = hs === 'long' || hs === 'long_straight' || hs === 'long_wavy' || hs === 'wavy' || hs === 'bob';
    if (longHair) {
      const len = ry * (hs === 'bob' ? 1.25 : 1.8 * vol);
      if (hs === 'long_wavy' || hs === 'wavy') for (const sd of [-1, 1]) for (let i = 0; i < 3; i++) circ(g, sd * (rx * 0.85 + (i % 2) * 8), hy + i * len * 0.3, 24 * vol, hc, o);
      rect(g, -rx - 6, hy - ry * 0.5, rx * 2 + 12, len, 30, hc, o);
    }
    if (hs === 'bun' || hs === 'bun_bangs') circ(g, -rx * 0.2 * spec.face.part, hy - ry - 10, 24 * vol, hc, o);
    if (hs === 'ponytail') ell(g, -rx - 14, hy - 6, 20, 46 * vol, hc, { ink: o.ink, rot: 0.4 });
    if (hs === 'afro') circ(g, 0, hy - 16, Math.max(rx, ry) * (1.1 + 0.12 * vol), hc, o);
    if (hs === 'braids') for (const sd of [-1, 1]) rect(g, sd * rx - 10, hy, 20, ry * 1.3 * vol, 10, hc, o);
    if (hs === 'pompadour') ell(g, rx * 0.2, hy - ry + 4, rx * 0.7, 26 * vol, hc, { ink: o.ink, rot: -0.15 });
    if (D.earScale && S.style !== 'classic' && S.style !== 'doodle') for (const sd of [-1, 1]) ell(g, sd * rx, hy + 6, 9 * D.earScale, 13 * D.earScale, S.tint, { ink: 4 });
    if (st.dark) P.shape(g, (k) => headPath(k, 6), 'rgba(255,248,230,0.75)', { ink: 0 });
    P.shape(g, headPath, S.tint, { ink: S.style === 'doodle' ? 4 : 5.5 });
    const hat = ['cap', 'hat', 'crown', 'helmet'].includes(acc);
    if (hs !== 'bald' && !hat) {
      g.save(); g.beginPath(); headPath(g); g.clip();
      g.fillStyle = hc; g.beginPath(); g.moveTo(-rx - 6, hy - ry * 0.15);
      const fr = hs === 'bun_bangs' || hs === 'bob' ? 1 : hs === 'swept' ? 2 : S.fringe;
      const lift = hy - ry * (0.75 + 0.2 * (1.25 - vol));
      if (fr === 1) { g.lineTo(-rx - 6, hy - ry * 0.55); g.lineTo(rx + 6, hy - ry * 0.55); g.lineTo(rx + 6, hy - ry * 0.15); }
      else if (fr === 2) { g.quadraticCurveTo(-rx * 0.2, hy - ry * 0.35, rx * 0.5, hy - ry * 0.8); g.lineTo(rx + 6, hy - ry * 0.15); }
      else if (fr === 3) { for (let i = 0; i <= 6; i++) g.lineTo(-rx + (i / 6) * rx * 2, hy - ry * (i % 2 ? 0.5 : 0.68)); g.lineTo(rx + 6, hy - ry * 0.15); }
      else g.quadraticCurveTo(0, lift - ry * 0.2, rx + 6, hy - ry * 0.15);
      g.lineTo(rx + 6, hy - ry - 12); g.lineTo(-rx - 6, hy - ry - 12); g.fill(); g.restore();
      P.shape(g, headPath, 'rgba(0,0,0,0)', { ink: S.style === 'doodle' ? 4 : 5.5 });
      if (hs === 'curly' || hs === 'afro') for (let i = -2; i <= 2; i++) circ(g, i * rx * 0.36, hy - ry * 0.9 + Math.abs(i) * 8, 17 * vol, hc, o);
      if (hs === 'spiky' || hs === 'short_messy') for (let i = -1; i <= 1; i++) poly(g, [i * 26 - 14, hy - ry + 12, i * 26 + 6, hy - ry - (hs === 'spiky' ? 22 : 10) * vol, i * 26 + 14, hy - ry + 12], hc, o);
    }
    // Face
    const e = st.emo, turn = st.turn + (j.turn || 0);
    const fx = turn * R * 0.2, sp = R * 0.34 * (D.eyeSpacing || 1), ey = hy + S.eyeY;
    const er = R * (0.08 + spec.face.eyeSize * 0.25);
    const exs = D.eyeScaleX || 1, eys = D.eyeScaleY || 1;
    const open = clamp(e[2], 0.3, 1.35) * (1 - st.blink);
    const eye = e[2] > 1.2 && S.eye !== 'dot' ? 'big' : S.eye;
    for (const sd of [-1, 1]) {
      const ex = fx + sd * sp + st.look * 3;
      if (open < 0.15) line(g, [ex - er, ey, ex + er, ey], ink, 4);
      else if (eye === 'white' || eye === 'big') {
        const k = eye === 'big' ? 1.6 : 1.3;
        ell(g, ex, ey, er * k * exs, er * (k + 0.2) * eys * open, '#ffffff', { ink: 3.5, rot: sd * (D.eyeTilt || 0) });
        circ(g, ex + st.look * 3, ey, er * 0.6, ink, { ink: 0 });
      } else if (eye === 'sleepy') {
        ell(g, ex, ey + 2, er * 1.1 * exs, er * 0.6 * eys * open, ink, { ink: 0 });
        line(g, [ex - er * 1.3, ey - er * 0.3, ex + er * 1.3, ey - er * 0.3], ink, 3.5);
      } else {
        const k = eye === 'oval' ? 1.45 : 1.1;
        ell(g, ex, ey, er * 0.8 * exs, er * k * eys * open, ink, { ink: 0, rot: sd * (D.eyeTilt || 0) });
        if (eye === 'lash') line(g, [ex + sd * er * 0.6, ey - er, ex + sd * er * 1.4, ey - er * 1.5], ink, 3);
      }
      if (S.brow !== 'none' || Math.abs(e[1]) > 0.3 || e[0] > 0.5) {
        const by = ey - er * 2.3 - e[0] * 5, tl = e[1] * 7, w = (S.brow === 'thick' ? 6 : 3.5) * clamp(D.browWeight || 1, 0.7, 1.3);
        if (S.brow === 'arch') { g.beginPath(); g.moveTo(ex - sd * 10, by + tl); g.quadraticCurveTo(ex, by - 7, ex + sd * 11, by - tl * 0.4); g.strokeStyle = ink; g.lineWidth = w; g.lineCap = 'round'; g.stroke(); }
        else line(g, [ex - sd * 10, by + tl, ex + sd * 11, by - tl * 0.4], ink, w);
      }
      const gl = acc === 'glasses' ? (D.glasses && D.glasses !== 'none' ? D.glasses : 'round') : D.glasses;
      if (gl && gl !== 'none') {
        g.strokeStyle = ink; g.lineWidth = 3.5; g.beginPath();
        if (gl === 'square') g.rect(ex - er * 1.9, ey - er * 1.5, er * 3.8, er * 3); else g.arc(ex, ey, er * 2, 0, Math.PI * 2);
        g.stroke();
      }
      if (D.freckles) for (let i = 0; i < 3; i++) P.disc(g, fx + sd * (sp + i * 5 - 4), hy + R * 0.3 + (i % 2) * 4, 2, '#c98a6a');
      if (S.blush || e[3] > 0.5) ell(g, fx + sd * sp * 1.35, hy + R * 0.32, 9, 5, 'rgba(255,110,110,0.35)', { ink: 0 });
      if (D.earrings) P.disc(g, sd * rx, hy + 22, 4, '#f2c14e');
      if (D.wrinkles > 0.4) line(g, [ex + sd * er * 1.6, ey, ex + sd * er * 2.3, ey + 3], 'rgba(42,31,45,0.4)', 2);
    }
    const nx = fx + turn * 4;
    if (S.nose === 'dot') P.disc(g, nx, hy + R * 0.24, 3.5, ink);
    else if (S.nose === 'line') line(g, [nx, hy + R * 0.12, nx + 6, hy + R * 0.28, nx, hy + R * 0.3], ink, 3.5);
    else if (S.nose === 'round') ell(g, nx, hy + R * 0.24, 7, 5, P.shade(S.tint, -0.12), { ink: 3 });
    const beard = acc === 'beard' && (!D.beard || D.beard === 'none') ? 'full' : D.beard;
    if (beard === 'full') P.shape(g, (k) => { k.moveTo(-rx * 0.8, hy + ry * 0.35); k.quadraticCurveTo(0, hy + ry * 1.7, rx * 0.8, hy + ry * 0.35); k.quadraticCurveTo(0, hy + ry * 0.6, -rx * 0.8, hy + ry * 0.35); }, hc, o);
    else if (beard === 'goatee') ell(g, fx, hy + ry * 0.88, 12, 14, hc, { ink: 3.5 });
    else if (beard === 'stubble') { g.save(); g.beginPath(); headPath(g); g.clip(); g.fillStyle = P.alpha(hc, 0.18); g.fillRect(-rx, hy + ry * 0.4, rx * 2, ry); g.restore(); }
    const my = hy + R * 0.52, mw = R * 0.2 * (D.mouthWidth || 1) * (0.8 + spec.face.mouth), mo = Math.max(e[4] * 0.6, st.talk);
    if (mo > 0.08) ell(g, fx, my, mw * 0.8 * (st.lips ? st.lips.width || 1 : 1), 3 + mo * 13, '#4a1a24', { ink: 3.5 });
    else { g.beginPath(); g.moveTo(fx - mw, my); g.quadraticCurveTo(fx, my + e[3] * 16, fx + mw, my); g.strokeStyle = ink; g.lineWidth = 4.5; g.lineCap = 'round'; g.stroke(); }
    if (D.mustache && D.mustache !== 'none') {
      const mwid = D.mustache === 'thin' ? 4 : 8;
      line(g, [fx - mw * 1.2, my - 8 + (D.mustache === 'handlebar' ? -6 : 2), fx, my - 12, fx + mw * 1.2, my - 8 + (D.mustache === 'handlebar' ? -6 : 2)], hc, mwid);
    }
    if (D.mole) P.disc(g, fx + mw + 8, my - 4, 2.5, ink);
    if (acc === 'cap' || acc === 'helmet') {
      P.shape(g, (k) => { k.ellipse(0, hy - ry * 0.35, rx + 3, ry * 0.75, 0, Math.PI, 0); k.closePath(); }, A, o);
      if (acc === 'cap') rect(g, 0, hy - ry * 0.4, rx + 30, 12, 6, P.shade(A, -0.15), o);
    }
    if (acc === 'hat') { rect(g, -rx * 0.65, hy - ry - 40, rx * 1.3, 56, 10, A, o); rect(g, -rx - 18, hy - ry * 0.72, rx * 2 + 36, 12, 6, P.shade(A, -0.15), o); }
    if (acc === 'crown') poly(g, [-40, hy - ry + 14, -46, hy - ry - 34, -20, hy - ry - 10, 0, hy - ry - 42, 20, hy - ry - 10, 46, hy - ry - 34, 40, hy - ry + 14], '#f2c14e', o);
    if (acc === 'headband') rect(g, -rx + 4, hy - ry * 0.62, rx * 2 - 8, 13, 6, A, { ink: 3.5 });
    if (acc === 'headphones') {
      g.strokeStyle = ink; g.lineWidth = 7; g.beginPath(); g.ellipse(0, hy, rx + 6, ry + 6, 0, Math.PI, 0); g.stroke();
      for (const sd of [-1, 1]) rect(g, sd * (rx + 4) - 9, hy - 16, 18, 32, 8, A, { ink: 3.5 });
    }
    g.restore();
    const hand = arm(1);
    g.restore();
    const c = Math.cos(lean), s = Math.sin(lean);
    const w = (p) => [hipX + p[0] * c - p[1] * s, hipY + p[0] * s + p[1] * c];
    return { hand: w(hand), head: w([0, hy]), top: hipY + hy - ry - 10 };
  }

  const HUMAN_K = 0.92;

  // Draw a character with feet at (x, y). Returns anchor points in world space.
  function draw(g, spec, x, y, scale, st) {
    st.j = joints(st);
    const stick = spec.kind === 'human' && P.look.name === 'stickman';
    const isHuman = spec.kind === 'human' && !stick;
    const k = isHuman ? HUMAN_K : 1;
    const lift = isHuman ? st.air : st.air + st.j.lift;
    g.save();
    g.translate(x, y);
    if (!st.noShadow) {
      g.fillStyle = 'rgba(20,10,30,0.22)';
      g.beginPath(); g.ellipse(0, 0, 80 * scale * (1 - Math.min(0.5, (lift + (isHuman ? st.j.lift : 0)) / 300)), 16 * scale, 0, 0, 7); g.fill();
    }
    const sq = isHuman ? 0 : st.squash || 0;
    if (!isHuman) g.translate(0, -lift * scale);
    const wide = !isHuman && !stick && st.bulk ? st.bulk : 1;
    g.scale(scale * k * wide * st.facing * (1 + sq), scale * k * (1 - sq));
    st.rigK = k;
    const fn = stick ? stickman : spec.kind === 'robot' ? robot : isHuman ? human : creature;
    const a = fn(g, spec, st);
    g.restore();
    const off = isHuman ? 0 : lift;
    const w = (p) => [x + p[0] * k * wide * scale * st.facing, y + (p[1] * k - off) * scale];
    const res = { hand: w(a.hand), head: w(a.head), top: y + (a.top * k - off) * scale };
    if (a.regions) res.regions = Object.fromEntries(Object.entries(a.regions).map(([n, p]) => [n, w(p)]));
    return res;
  }

  P.characters = { draw, height: (spec) => (spec.kind === 'human' ? 420 : spec.kind === 'robot' ? 400 : 280) };
})(typeof window !== 'undefined' ? window : globalThis);
