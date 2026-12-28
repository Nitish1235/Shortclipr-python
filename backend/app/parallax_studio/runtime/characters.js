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
    P.props.draw(g, st.held, 0, size / 2, size, { t: st.t, on: h.on, fill: h.fill });
    g.restore();
  }


  const LOOKS = { storybook: 'painterly_soft', bold_comic: 'cel_ink', flat_modern: 'editorial_flat', paper_cut: 'paper', noir: 'noir' };
  const HATS = { cap: 'cap', hat: 'fedora', crown: 'crown', helmet: 'helmet' };
  const rigCache = new WeakMap();

  function rigSpec(spec) {
    const look = P.look.name || 'storybook';
    const hit = rigCache.get(spec);
    if (hit && hit.look === look) return hit.r;
    const dna = Object.assign({}, spec.dna || {});
    dna.renderStyle = LOOKS[look] || 'cel_ink';
    const acc = spec.accessory;
    if (HATS[acc]) { dna.hat = HATS[acc]; dna.hatColor = acc === 'crown' ? '#f2c14e' : spec.accent; }
    if (acc === 'glasses') { dna.glasses = dna.glasses && dna.glasses !== 'none' ? dna.glasses : 'round'; }
    if (acc === 'beard') dna.beard = dna.beard && dna.beard !== 'none' ? dna.beard : 'full';
    const ink = P.look.inkColor;
    const r = {
      skin: spec.skin, hair: spec.hair, hairStyle: spec.hairStyle, iris: spec.iris, outfit: spec.outfit,
      shirt: spec.shirt, pants: spec.pants, accent: spec.accent, shoe: spec.shoes, ink, phase: spec.phase,
      inkWidth: look === 'bold_comic' ? 5.4 : look === 'storybook' ? 4.2 : 4.6,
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

  function robot(g, spec, st) {
    const j = st.j, t = st.t;
    const body = spec.shirt, metal = spec.metal || '#c8d0dc', dark = P.shade(metal, -0.4);
    const v = spec.variant || 0;
    const drop = Math.min(70, j.drop * 0.8);
    const sitW = st.seat ? j.seatW : 0;
    const hipY = lerp(-130 + drop, -(st.seat || 0) - 6, sitW);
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

  function creature(g, spec, st) {
    const t = st.t, j = st.j;
    const c = spec.shirt;
    const sitW = st.seat ? j.seatW : 0;
    const lift = (st.seat || 0) * sitW;
    const sq = 1 + Math.sin(t * 3 + spec.phase) * 0.025 - (j.drop / 150) * 0.3 * (1 - sitW);
    const animal = spec.kind === 'animal';
    const sp = spec.species;
    const fur = animal ? spec.skin : c;
    const belly = P.shade(fur, 0.45);
    g.save();
    g.translate(0, -lift);
    g.scale(1 / Math.sqrt(sq), sq);
    g.rotate(j.lean * 0.6);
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
      const v = spec.variant || 0;
      if (v === 1) { line(g, [0, earY + 10, 0, earY - 60], P.shade(fur, -0.3), 7); circ(g, 0, earY - 66, 15, spec.accent); }
      else if (v === 2) for (const sd of [-1, 1]) poly(g, [sd * 30, earY + 20, sd * 70, earY - 50, sd * 70, earY + 30], spec.accent);
      else if (v === 3) for (const sd of [-1, 1]) ell(g, sd * 80, earY + 10, 26, 46, P.shade(fur, -0.15), { rot: sd * 0.6 });
      else for (const sd of [-1, 1]) { line(g, [sd * 30, earY + 10, sd * 50, earY - 50], P.shade(fur, -0.3), 6); circ(g, sd * 50, earY - 54, 12, spec.accent); }
    }
    ell(g, 0, by, R, R * 1.05, fur, { shadeBox: [-R, by - R, R * 2, R * 2] });
    ell(g, 0, by + 45, R * 0.6, R * 0.5, belly, { ink: 0, paper: false });
    const arm = (sd) => jointArm(g, sd, sd * R * 0.86, by + 24, 34, 30, st.j, P.shade(fur, -0.08), P.shade(fur, -0.12), 24, st, true);
    const fspec = Object.assign({}, spec, { skin: fur, hair: P.shade(fur, -0.4) });
    face(g, fspec, st.headShift, by - 30, 78, st, st.turn + (j.turn || 0));
    if (animal && sp === 'bird') poly(g, [-14, by - 18, 14, by - 18, 0, by + 4], '#f6a945');
    if (animal && sp !== 'bird') { rect(g, -60, by + 40, 120, 14, 7, spec.accent); circ(g, 0, by + 58, 9, '#f2c14e'); }
    if (animal && (sp === 'cat' || sp === 'mouse' || sp === 'rabbit')) for (const sd of [-1, 1]) for (const k of [-1, 1]) line(g, [sd * 30, by - 10 + k * 4, sd * 70, by - 12 + k * 10], P.shade(fur, -0.5), 2.5);
    if (!animal && (spec.variant || 0) % 2) for (const [sx, sy, sr] of [[-60, by - 70, 12], [62, by - 60, 9], [-70, by + 30, 8]]) circ(g, sx, sy, sr, P.shade(fur, -0.18), { ink: 0, paper: false });
    arm(-1);
    const hand = arm(1);
    g.restore();
    return { hand: [hand[0] / Math.sqrt(sq), hand[1] * sq - lift], head: [0, (by - 30) * sq - lift], top: (by - R) * sq - lift };
  }

  const HUMAN_K = 0.92;

  // Draw a character with feet at (x, y). Returns anchor points in world space.
  function draw(g, spec, x, y, scale, st) {
    st.j = joints(st);
    const isHuman = spec.kind === 'human';
    const k = isHuman ? HUMAN_K : 1;
    const lift = isHuman ? st.air : st.air + st.j.lift;
    g.save();
    g.translate(x, y);
    g.fillStyle = 'rgba(20,10,30,0.22)';
    g.beginPath(); g.ellipse(0, 0, 80 * scale * (1 - Math.min(0.5, (lift + (isHuman ? st.j.lift : 0)) / 300)), 16 * scale, 0, 0, 7); g.fill();
    const sq = isHuman ? 0 : st.squash || 0;
    if (!isHuman) g.translate(0, -lift * scale);
    g.scale(scale * k * st.facing * (1 + sq), scale * k * (1 - sq));
    st.rigK = k;
    const fn = spec.kind === 'robot' ? robot : isHuman ? human : creature;
    const a = fn(g, spec, st);
    g.restore();
    const off = isHuman ? 0 : lift;
    const w = (p) => [x + p[0] * k * scale * st.facing, y + (p[1] * k - off) * scale];
    return { hand: w(a.hand), head: w(a.head), top: y + (a.top * k - off) * scale };
  }

  P.characters = { draw, height: (spec) => (spec.kind === 'human' ? 420 : spec.kind === 'robot' ? 400 : 280) };
})(typeof window !== 'undefined' ? window : globalThis);
