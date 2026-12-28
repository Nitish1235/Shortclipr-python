// Film playback: evaluates compiled tracks and draws them through a depth camera.
(function (root) {
  const P = root.Parallax;
  const { clamp, lerp, seg, smooth, inOut, out, back } = P;
  const HORIZON = -150;

  function makeCanvas(w, h) {
    const c = document.createElement('canvas');
    c.width = Math.max(1, Math.ceil(w));
    c.height = Math.max(1, Math.ceil(h));
    return c;
  }

  // Depth camera. At rest every layer lines up exactly; moving the camera
  // shifts and scales nearer layers more than far ones.
  function layerTransform(film, cam, z) {
    const { width: W, world } = film;
    const base = world.base;
    const dolly = 1 - 1 / cam.zoom;
    const dist = Math.max(0.15, z - dolly);
    const s = z / dist;
    const k = base * s;
    const stageK = base * cam.zoom;
    const horizonY = world.anchorY + (HORIZON - cam.y) * stageK;
    const ox = W / 2 - (cam.x / z) * k + (cam.shakeX || 0);
    const lift = z < 1 ? (cam.y * 0.25) * base : 0;
    const oy = horizonY - HORIZON * k + lift + (cam.shakeY || 0);
    return { k, ox, oy };
  }
  const apply = (g, T) => g.setTransform(T.k, 0, 0, T.k, T.ox, T.oy);

  function cacheLayer(film, layer) {
    const { width: W, height: H, world } = film;
    const z = layer.z;
    // Visible extent in layer units across the allowed camera range.
    const res = world.base * (z === 1 ? 1.0 : z < 1 ? 0.6 : z < 2 ? 0.8 : 0.55);
    const halfW = Math.min(P.sets.SPAN, W / 2 / world.base + world.panRange / z + 60);
    const top = z === 1 ? HORIZON - 2 : HORIZON - world.anchorY / world.base - world.tiltRange - 60;
    const below = (H - world.anchorY) / world.base - HORIZON;
    const bottom = z === 1 ? below + world.tiltRange * 0.5 + 60 : z < 1 ? below + world.tiltRange + 60 : HORIZON + 120;
    const c = makeCanvas(halfW * 2 * res, (bottom - top) * res);
    const g = c.getContext('2d');
    g.setTransform(res, 0, 0, res, halfW * res, -top * res);
    layer.draw(g);
    return { c, x: -halfW, y: top, w: halfW * 2, h: bottom - top };
  }

  // Only the sets in use stay cached, which bounds memory on long films.
  function ensureSet(film, set) {
    if (set.built) return set.built;
    if (film.liveSets.length >= 2) {
      const old = film.liveSets.shift();
      for (const L of old.built.layers) if (L.cache) { L.cache.c.width = 0; L.cache.c.height = 0; }
      old.built = null;
    }
    set.built = P.sets.build(set, film);
    for (const L of set.built.layers) if (L.draw) L.cache = cacheLayer(film, L);
    film.liveSets.push(set);
    return set.built;
  }

  // ---- tracks ----
  function evalActor(film, id, t) {
    const tr = film.actors[id];
    const spec = film.castById[id];
    const st = { x: tr.x, y: tr.y, s: tr.s, facing: tr.facing, vis: tr.visible ? 1 : 0, walk: false, walkPhase: 0,
      air: 0, squash: 0, held: null, heldSize: 0, heldOn: 0, look: 0, reach: null, headTilt: 0, headShift: 0, t, turn: 0.35 };
    let pose = P.pose(tr.pose), prev = pose, poseT = -10, poseName = tr.pose;
    let emo = P.emotion(tr.emotion), prevEmo = emo, emoT = -10;
    for (const e of tr.events) {
      if (e.t > t) break;
      const u = seg(t, e.t, e.t + (e.d || 0.001));
      switch (e.k) {
        case 'move': {
          const fx = st.x, fy = st.y, fs = st.s;
          const q = e.ease === 'linear' ? u : inOut(u);
          st.x = lerp(fx, e.x, q); st.y = lerp(fy, e.y ?? fy, q); st.s = lerp(fs, e.s ?? fs, q);
          if (Math.abs(e.x - fx) > 1) st.facing = e.x > fx ? 1 : -1;
          if (u < 1 && !e.instant) { st.walk = true; st.walkPhase = (t - e.t) * (e.run ? 16 : 10); }
          break;
        }
        case 'place': st.x = e.x; st.y = e.y; st.s = e.s; st.facing = e.facing ?? st.facing; break;
        case 'face': st.facing = e.facing; break;
        case 'pose': prev = blendPose(prev, pose, seg(e.t, poseT, poseT + 0.35)); pose = P.pose(e.pose); poseName = e.pose; poseT = e.t; break;
        case 'emotion': prevEmo = P.blendEmotion(prevEmo, emo, seg(e.t, emoT, emoT + 0.3)); emo = P.emotion(e.emotion); emoT = e.t; break;
        case 'hold': st.held = film.propsById[e.prop]; st.heldSize = Math.min(110, st.held.size); break;
        case 'release': st.held = null; break;
        case 'show': st.vis = e.on ? out(u) : 1 - out(u); break;
      }
    }
    const bounce = P.look.bounce || 0.7;
    const pu = seg(t, poseT, poseT + 0.4);
    st.pose = blendPose(prev, pose, P.spring(pu, bounce, 12));
    st.poseName = poseName;
    st.emo = P.blendEmotion(prevEmo, emo, smooth(seg(t, emoT, emoT + 0.3)));
    animatePose(st, poseName, t - poseT);
    if (st.walk) st.pose = blendPose(st.pose, P.pose('idle'), 0.7);
    const bt = (t + spec.phase * 1.7) % 3.6;
    st.blink = bt < 0.14 ? Math.sin((bt / 0.14) * Math.PI) : 0;
    st.talk = 0;
    st.look = 0.4;
    return st;
  }
  const blendPose = (a, b, u) => a.map((v, i) => lerp(v, b[i], u));

  function animatePose(st, name, dt) {
    const p = st.pose;
    const t = st.t;
    switch (name) {
      case 'wave': p[2] += Math.sin(t * 10) * 0.18; break;
      case 'cheer': p[1] += Math.sin(t * 9) * 0.08; p[3] -= Math.sin(t * 9) * 0.08; st.air = Math.abs(Math.sin(t * 6)) * 10; break;
      case 'talk': p[3] += Math.sin(t * 3.2) * 0.1; p[2] += Math.sin(t * 2.1) * 0.08; st.headTilt = Math.sin(t * 2.4) * 0.04; break;
      case 'clap': { const c = Math.abs(Math.sin(t * 10)) * 0.25; p[0] -= c; p[2] += c; break; }
      case 'laugh': st.air = Math.abs(Math.sin(t * 14)) * 5; st.headTilt = Math.sin(t * 14) * 0.04; break;
      case 'dance': { const w = Math.sin(t * 6); p[1] = -0.2 + w * 0.5; p[3] = -0.2 - w * 0.5; p[4] = w * 0.1; st.air = Math.abs(w) * 12; break; }
      case 'work': p[1] += Math.sin(t * 8) * 0.1; p[3] -= Math.sin(t * 8) * 0.1; break;
      case 'push': p[4] += Math.sin(t * 5) * 0.03; break;
      case 'nod': st.headTilt = Math.sin(dt * 10) * 0.12 * (1 - seg(dt, 0.6, 1.2)); break;
      case 'shake_head': st.headShift = Math.sin(dt * 14) * 10 * (1 - seg(dt, 0.6, 1.2)); break;
      case 'jump': {
        const u = seg(dt, 0, 0.7);
        if (u < 0.15) st.squash = 0.12 * (u / 0.15);
        else if (u < 0.85) { st.air = Math.sin(((u - 0.15) / 0.7) * Math.PI) * 110; st.squash = -0.05; }
        else if (u < 1) st.squash = 0.1 * (1 - (u - 0.85) / 0.15);
        if (dt > 0.7) st.pose = blendPose(p, P.pose('idle'), seg(dt, 0.7, 1.0));
        break;
      }
      case 'throw': {
        const u = seg(dt, 0, 0.5);
        if (u < 0.4) { p[2] = lerp(0.2, -0.3, u / 0.4); p[3] = -0.8; }
        if (dt > 0.6) st.pose = blendPose(p, P.pose('idle'), seg(dt, 0.6, 1.0));
        break;
      }
      case 'angry': st.x += Math.sin(t * 40) * 1.5; break;
      case 'scared': st.x += Math.sin(t * 50) * 2; break;
      case 'surprised': if (dt < 0.3) st.air = Math.sin((dt / 0.3) * Math.PI) * 20; break;
      case 'reach': if (dt > 1.0) st.pose = blendPose(p, P.pose('idle'), seg(dt, 1.0, 1.4)); break;
      case 'bow': if (dt > 1.0) st.pose = blendPose(p, P.pose('idle'), seg(dt, 1.0, 1.4)); break;
    }
  }

  function evalProp(film, id, t) {
    const tr = film.objects[id];
    const spec = film.propsById[id];
    const st = { x: tr.x, y: tr.y, s: tr.s, scale: 1, vis: tr.visible ? 1 : 0, on: tr.on || 0, fill: tr.fill || 0.3,
      lift: tr.lift || 0, rot: 0, glow: 0, broken: 0, held: false, flip: tr.flip || 1, t };
    for (const e of tr.events) {
      if (e.t > t) break;
      const d = e.d || 0.6;
      const u = seg(t, e.t, e.t + d);
      const dt = t - e.t;
      switch (e.k) {
        case 'place': st.x = e.x; st.y = e.y; st.s = e.s; st.lift = e.lift || 0; break;
        case 'appear': st.vis = back(u); break;
        case 'disappear': st.vis = 1 - P.in(u); break;
        case 'move': st.x = lerp(st.x, e.x, inOut(u)); st.y = lerp(st.y, e.y ?? st.y, inOut(u)); st.s = lerp(st.s, e.s ?? st.s, inOut(u)); if (e.arc) st.lift += Math.sin(u * Math.PI) * e.arc; break;
        case 'grow': st.scale = lerp(st.scale, st.scale * 1.45, back(u)); break;
        case 'shrink': st.scale = lerp(st.scale, st.scale * 0.65, out(u)); break;
        case 'spin': st.rot += inOut(u) * Math.PI * 2; break;
        case 'shake': if (u < 1) st.x += Math.sin(dt * 50) * 10 * (1 - u); break;
        case 'bounce': if (u < 1) st.lift += Math.abs(Math.sin(u * Math.PI * 3)) * 60 * (1 - u); break;
        case 'float': st.lift = lerp(st.lift, e.lift ?? 160, out(u)) + (u >= 1 ? Math.sin(t * 2) * 10 : 0); break;
        case 'fall': st.lift = lerp(st.lift, 0, P.in(u)); if (u >= 1 && dt < d + 0.2) st.scale *= 1 + Math.sin(((dt - d) / 0.2) * Math.PI) * 0.06; break;
        case 'glow': st.glow = out(u); break;
        case 'activate': st.on = lerp(st.on, 1, out(u)); break;
        case 'deactivate': st.on = lerp(st.on, 0, out(u)); st.glow = lerp(st.glow, 0, out(u)); break;
        case 'break': st.broken = out(u); break;
        case 'fill': st.fill = lerp(st.fill, 1, inOut(u)); break;
        case 'pulse': if (u < 1) st.scale *= 1 + Math.sin(u * Math.PI * 2) * 0.12; break;
        case 'wobble': if (u < 1) st.rot += Math.sin(dt * 18) * 0.15 * (1 - u); break;
        case 'held': st.held = e.on; if (!e.on && e.x !== undefined) { st.x = e.x; st.y = e.y; st.s = e.s; st.lift = e.lift || 0; } break;
      }
    }
    st.size = spec.size * st.s * st.scale * Math.max(0, st.vis);
    return st;
  }

  function wordAt(film, t) {
    const ws = film.words;
    let lo = 0, hi = ws.length - 1;
    while (lo <= hi) {
      const m = (lo + hi) >> 1;
      if (ws[m].e < t) lo = m + 1; else if (ws[m].s > t) hi = m - 1; else return ws[m];
    }
    return null;
  }

  function cameraAt(film, shot, t) {
    const c = shot.camera;
    const u = seg(t, shot.start, shot.end);
    let q = c.ease === 'snap' ? out(seg(t, shot.start, shot.start + 0.35)) : c.ease === 'linear' ? u : smooth(u);
    const cam = { x: lerp(c.from.x, c.to.x, q), y: lerp(c.from.y, c.to.y, q), zoom: lerp(c.from.zoom, c.to.zoom, q) };
    if (c.follow) {
      const isActor = !!film.actors[c.follow];
      const s = isActor ? evalActor(film, c.follow, t) : evalProp(film, c.follow, t);
      cam.x = clamp(s.x + (c.followOffset || 0), -film.world.panRange, film.world.panRange);
    }
    // A touch of handheld life keeps held frames from freezing.
    cam.x += Math.sin(t * 0.7) * 3;
    cam.y += Math.sin(t * 0.9 + 1) * 2;
    for (const fx of film.effects) {
      if (fx.kind === 'impact' && t >= fx.t && t < fx.t + 0.4) {
        const a = (1 - (t - fx.t) / 0.4) * 14;
        cam.shakeX = Math.sin(t * 90) * a; cam.shakeY = Math.cos(t * 70) * a;
      }
    }
    return cam;
  }

  function drawShot(film, g, shot, t) {
    const W = film.width, H = film.height;
    const set = film.setsById[shot.set];
    const built = ensureSet(film, set);
    const cam = cameraAt(film, shot, t);
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.fillStyle = built.pal.indoor ? built.pal.wall : built.pal.mid;
    g.fillRect(0, 0, W, H);
    const anchors = {};
    for (const L of built.layers) {
      if (L.z < 1) {
        // Foreground framing fades out as the camera closes in or pans away.
        const k = clamp(1 - (cam.zoom - 1.15) / 0.35) * clamp(1 - Math.abs(cam.x) / (film.world.halfWidth * 0.6));
        if (k <= 0.01) continue;
        g.globalAlpha = k;
        apply(g, layerTransform(film, cam, L.z));
        g.drawImage(L.cache.c, L.cache.x, L.cache.y, L.cache.w, L.cache.h);
        g.globalAlpha = 1;
        continue;
      }
      const T = layerTransform(film, cam, L.z);
      apply(g, T);
      if (L.cache) g.drawImage(L.cache.c, L.cache.x, L.cache.y, L.cache.w, L.cache.h);
      if (L.live) L.live(g, t);
      if (L.z === 1.0) drawStage(film, g, shot, t, anchors);
    }
    // Effects live on the stage plane but draw over the foreground.
    const T = layerTransform(film, cam, 1.0);
    apply(g, T);
    for (const fx of film.effects) if (t >= fx.t && t < fx.t + fx.d && fx.set === shot.set) drawEffect(film, g, fx, t, anchors);
    g.setTransform(1, 0, 0, 1, 0, 0);
    P.sets.weather(g, set, t, W, H, built.pal);
    for (const fx of film.effects) {
      if (fx.kind === 'spotlight' && t >= fx.t && t < fx.t + fx.d && fx.set === shot.set) {
        const a = anchors[fx.target];
        if (!a) continue;
        const sx = T.ox + a.c[0] * T.k, sy = T.oy + a.c[1] * T.k;
        const r = Math.max(160, a.h * T.k * 0.8);
        const k = Math.min(seg(t, fx.t, fx.t + 0.3), 1 - seg(t, fx.t + fx.d - 0.3, fx.t + fx.d));
        const gr = g.createRadialGradient(sx, sy, r * 0.6, sx, sy, r * 1.4);
        gr.addColorStop(0, 'rgba(10,8,20,0)'); gr.addColorStop(1, `rgba(10,8,20,${0.55 * k})`);
        g.fillStyle = gr; g.fillRect(0, 0, W, H);
      }
    }
    if (built.pal.night && !built.pal.indoor) { g.fillStyle = 'rgba(20,30,80,0.12)'; g.fillRect(0, 0, W, H); }
    drawLabels(film, g, shot, t, anchors, T);
  }

  function drawStage(film, g, shot, t, anchors) {
    const items = [];
    const word = wordAt(film, t);
    for (const id of shot.cast) {
      const st = evalActor(film, id, t);
      if (st.vis <= 0.01) continue;
      if (shot.speaker === id && word) st.talk = P.mouthShape(word.w, seg(t, word.s, word.e));
      items.push({ y: st.y, actor: id, st });
    }
    for (const id of shot.props) {
      const st = evalProp(film, id, t);
      if (st.held || st.size <= 0.5) continue;
      items.push({ y: st.y + (film.objects[id].order || 0), prop: id, st });
    }
    items.sort((a, b) => a.y - b.y);
    for (const it of items) {
      const st = it.st;
      if (it.actor) {
        const spec = film.castById[it.actor];
        if (st.held) st.heldOn = evalProp(film, st.held.id, t).on;
        g.save();
        if (st.vis < 1) g.globalAlpha = st.vis;
        const a = P.characters.draw(g, spec, st.x, st.y, st.s * spec.scale, st);
        g.restore();
        const h = st.y - a.top;
        anchors[it.actor] = { c: [st.x, st.y - h / 2], top: [st.x, a.top], head: a.head, hand: a.hand, h };
        if (st.held) anchors[st.held.id] = { c: a.hand, top: [a.hand[0], a.hand[1] - 50], h: 80 };
      } else {
        const spec = film.propsById[it.prop];
        const size = st.size;
        const by = st.y - st.lift * st.s;
        g.fillStyle = 'rgba(20,10,30,0.18)';
        g.beginPath(); g.ellipse(st.x, st.y, size * 0.42, Math.max(3, size * 0.07), 0, 0, 7); g.fill();
        if (st.glow > 0) P.glow(g, st.x, by - size / 2, size * 1.1, spec.accent, 0.55 * st.glow * (0.85 + 0.15 * Math.sin(t * 5)));
        g.save();
        g.translate(st.x, by - size / 2);
        g.rotate(st.rot);
        if (st.broken > 0) {
          for (let i = 0; i < 4; i++) {
            g.save();
            const dx = (i % 2 ? 1 : -1) * st.broken * size * 0.25, dy = (i < 2 ? -0.1 : 0.15) * st.broken * size;
            g.translate(dx, dy); g.rotate((i - 1.5) * 0.3 * st.broken);
            g.beginPath(); g.rect(i % 2 ? 0 : -size, i < 2 ? -size : 0, size, size); g.clip();
            g.globalAlpha = 1 - st.broken * 0.35;
            P.props.draw(g, spec, 0, size / 2, size, st);
            g.restore();
          }
        } else P.props.draw(g, spec, 0, size / 2, size, st);
        g.restore();
        anchors[it.prop] = { c: [st.x, by - size / 2], top: [st.x, by - size], h: size };
      }
    }
  }

  function drawEffect(film, g, fx, t, anchors) {
    const a = anchors[fx.target];
    if (!a) return;
    const u = seg(t, fx.t, fx.t + fx.d);
    const dt = t - fx.t;
    const [x, y] = a.c;
    const R = clamp(a.h * 0.6, 70, 260);
    const col = fx.color || film.palette.accent;
    const fade = Math.min(seg(u, 0, 0.12), 1 - seg(u, 0.8, 1));
    g.save();
    g.globalAlpha = fade;
    const above = [a.top[0], a.top[1] - 50];
    const src = fx.from && anchors[fx.from] ? anchors[fx.from] : null;
    switch (fx.kind) {
      case 'sparkle':
        for (let i = 0; i < 8; i++) { const an = i * 0.785 + dt; const r = R * (0.8 + 0.2 * Math.sin(dt * 5 + i)); const s = 8 + 8 * Math.abs(Math.sin(dt * 6 + i)); P.star(g, x + Math.cos(an) * r, y + Math.sin(an) * r, s, s / 3, 4, '#fff3b0', { ink: 0 }); }
        break;
      case 'burst': case 'impact': {
        const r0 = R * (0.6 + out(u) * 0.6);
        for (let i = 0; i < 12; i++) { const an = (i / 12) * Math.PI * 2; P.line(g, [x + Math.cos(an) * r0, y + Math.sin(an) * r0, x + Math.cos(an) * (r0 + 40), y + Math.sin(an) * (r0 + 40)], fx.kind === 'impact' ? '#ffffff' : col, 7); }
        if (fx.kind === 'impact' && u < 0.3) P.star(g, x, y, R * 0.8, R * 0.4, 8, '#ffe066');
        break;
      }
      case 'smoke':
        for (let i = 0; i < 6; i++) P.disc(g, x + (i - 2.5) * 30 * (1 + u), y - u * 80 - (i % 2) * 20, 30 + u * 40, 'rgba(220,220,230,0.6)');
        break;
      case 'rings':
        for (let i = 0; i < 3; i++) { const q = (dt * 1.2 + i / 3) % 1; g.strokeStyle = P.alpha(col, 1 - q); g.lineWidth = 6; g.beginPath(); g.arc(x, y, R * (0.5 + q), 0, 7); g.stroke(); }
        break;
      case 'highlight':
        g.strokeStyle = col; g.lineWidth = 7; g.setLineDash([18, 12]); g.lineDashOffset = -dt * 60;
        g.beginPath(); g.arc(x, y, R * (1.1 + 0.05 * Math.sin(dt * 6)), 0, 7); g.stroke(); g.setLineDash([]);
        break;
      case 'flow': case 'connect': {
        if (!src) break;
        const [sx, sy] = src.hand || src.c;
        const mx = (sx + x) / 2, my = Math.min(sy, y) - 80;
        const pt = (q) => [lerp(lerp(sx, mx, q), lerp(mx, x, q), q), lerp(lerp(sy, my, q), lerp(my, y, q), q)];
        if (fx.kind === 'connect') {
          const n = Math.floor(24 * out(seg(u, 0, 0.4)));
          const pts = [];
          for (let i = 0; i <= n; i++) pts.push(...pt(i / 24));
          if (pts.length >= 4) P.line(g, pts, col, 8);
        } else for (let i = 0; i < 7; i++) { const [px, py] = pt((dt * 0.9 + i / 7) % 1); P.circ(g, px, py, 10, col, { ink: 0 }); }
        break;
      }
      case 'confetti':
        for (let i = 0; i < 40; i++) {
          const hx = P.hash(i), hy = P.hash(i + 50);
          const px = x + (hx - 0.5) * 700 + Math.sin(dt * 3 + i) * 20, py = y - 500 + ((hy * 400 + dt * 260) % 700);
          g.save(); g.translate(px, py); g.rotate(dt * 5 + i);
          g.fillStyle = [film.palette.primary, film.palette.accent, film.palette.secondary, '#ffd166'][i % 4]; g.fillRect(-6, -4, 12, 8); g.restore();
        }
        break;
      case 'question': case 'exclaim': {
        const s = back(seg(dt, 0, 0.3));
        g.translate(above[0], above[1]); g.scale(s, s);
        g.font = P.font(90, 900); g.textAlign = 'center'; g.lineJoin = 'round';
        const ch = fx.kind === 'question' ? '?' : '!';
        g.lineWidth = 10; g.strokeStyle = '#2a1f2d'; g.strokeText(ch, 0, 0); g.fillStyle = fx.kind === 'question' ? '#ffffff' : '#ffcf3f'; g.fillText(ch, 0, 0);
        break;
      }
      case 'hearts':
        for (let i = 0; i < 4; i++) { const q = (dt * 0.8 + i / 4) % 1; P.props.draw(g, { kind: 'heart', color: '#ff5a7a', accent: '#ffffff' }, above[0] + (i - 1.5) * 40, above[1] + 40 - q * 140, 40 * (1 - q * 0.5), { t, on: 0 }); }
        break;
      case 'sweat': {
        const h = a.head || a.c;
        P.props.draw(g, { kind: 'water_drop', color: '#7fc8f8', accent: '#ffffff' }, h[0] + 70, h[1] - 20 + (dt % 1) * 20, 36, { t, on: 0 });
        break;
      }
      case 'idea': {
        const s = back(seg(dt, 0, 0.3));
        P.glow(g, above[0], above[1] - 30, 90, '#ffe066', 0.6);
        P.props.draw(g, { kind: 'lightbulb', color: '#ffe066', accent: '#ffffff' }, above[0], above[1] + 10, 80 * s, { t, on: 1 });
        break;
      }
      case 'zzz':
        g.font = P.font(44, 900); g.fillStyle = '#ffffff'; g.strokeStyle = '#2a1f2d'; g.lineWidth = 6;
        for (let i = 0; i < 3; i++) { const q = (dt * 0.7 + i / 3) % 1; g.strokeText('z', above[0] + 40 + q * 50, above[1] + 40 - q * 100); g.fillText('z', above[0] + 40 + q * 50, above[1] + 40 - q * 100); }
        break;
      case 'speed':
        for (let i = 0; i < 8; i++) { const yy = y + (P.hash(i) - 0.5) * a.h; const off = ((dt * 900 + i * 70) % 300); P.line(g, [x - 120 - off, yy, x - 220 - off, yy], 'rgba(255,255,255,0.7)', 5); }
        break;
    }
    g.restore();
  }

  function drawLabels(film, g, shot, t, anchors, T) {
    const W = film.width, H = film.height;
    const unit = Math.min(W, H) / 1080;
    for (const lb of film.labels) {
      if (t < lb.t || t >= lb.t + lb.d || lb.set !== shot.set) continue;
      const a = anchors[lb.target];
      const k = Math.min(back(seg(t, lb.t, lb.t + 0.3)), 1 - seg(t, lb.t + lb.d - 0.2, lb.t + lb.d));
      if (k <= 0.01) continue;
      g.font = P.font(52 * unit, 800);
      const tw = g.measureText(lb.text).width;
      const bw = tw + 56 * unit, bh = 82 * unit;
      let x = W / 2, y = H * 0.16;
      if (a) { x = T.ox + a.top[0] * T.k; y = T.oy + a.top[1] * T.k - 50 * unit; }
      x = clamp(x, bw / 2 + 24 * unit, W - bw / 2 - 24 * unit);
      y = clamp(y, H * 0.1, H * 0.62);
      g.save(); g.translate(x, y); g.scale(k, k);
      g.beginPath(); P.rr(g, -bw / 2, -bh / 2, bw, bh, bh / 2);
      g.fillStyle = 'rgba(255,252,245,0.95)'; g.fill();
      g.lineWidth = 4 * unit; g.strokeStyle = film.palette.primary; g.stroke();
      g.fillStyle = '#221a28'; g.textAlign = 'center'; g.textBaseline = 'middle';
      g.fillText(lb.text, 0, 2 * unit);
      g.restore();
    }
  }

  function drawCaptions(film, g, t) {
    if (!film.captions.length) return;
    const cap = film.captions.find((c) => t >= c.s && t < c.e);
    if (!cap) return;
    const W = film.width, H = film.height;
    const unit = Math.min(W, H) / 1080;
    const size = (H > W ? 62 : 52) * unit;
    g.save();
    g.font = P.font(size, 900);
    g.textBaseline = 'middle';
    const maxW = W * 0.84;
    const space = g.measureText(' ').width;
    const lines = [[]];
    let lw = 0;
    for (const w of cap.words) {
      const ww = g.measureText(w.w).width;
      if (lw + ww > maxW && lines[lines.length - 1].length) { lines.push([]); lw = 0; }
      lines[lines.length - 1].push({ ...w, ww });
      lw += ww + space;
    }
    const pop = 0.92 + 0.08 * out(seg(t, cap.s, cap.s + 0.12));
    const cy = H * film.captionY;
    g.translate(W / 2, cy); g.scale(pop, pop);
    const lh = size * 1.22;
    lines.forEach((ln, i) => {
      const total = ln.reduce((s, w) => s + w.ww, 0) + space * (ln.length - 1);
      let x = -total / 2;
      const y = (i - (lines.length - 1) / 2) * lh;
      for (const w of ln) {
        const active = t >= w.s && t < w.e + 0.05;
        g.lineJoin = 'round'; g.lineWidth = size * 0.2; g.strokeStyle = 'rgba(15,10,20,0.92)';
        g.strokeText(w.w, x, y);
        g.fillStyle = active ? film.captionAccent : '#ffffff';
        g.fillText(w.w, x, y);
        x += w.ww + space;
      }
    });
    g.restore();
  }

  function prepare(film, vocab) {
    P.vocab = vocab;
    const look = vocab.looks[film.look] || vocab.looks.storybook;
    P.look = { ...look, inkColor: film.look === 'noir' ? '#0c0c12' : '#2a1f2d', paper: !!look.paper };
    film.castById = Object.fromEntries(film.cast.map((c) => [c.id, c]));
    film.propsById = Object.fromEntries(film.props.map((p) => [p.id, p]));
    film.setsById = Object.fromEntries(film.sets.map((s) => [s.id, s]));
    film.liveSets = [];
    film.captionAccent = P.luma(film.palette.accent) > 0.55 ? film.palette.accent : '#ffd84d';
    film.buf = makeCanvas(film.width, film.height);
    // Static finishing layers.
    const W = film.width, H = film.height;
    const fin = makeCanvas(W, H), fg = fin.getContext('2d');
    const gr = fg.createRadialGradient(W / 2, H / 2, Math.min(W, H) * 0.35, W / 2, H / 2, Math.hypot(W, H) / 2);
    gr.addColorStop(0, 'rgba(0,0,0,0)'); gr.addColorStop(1, `rgba(10,5,20,${look.vignette})`);
    fg.fillStyle = gr; fg.fillRect(0, 0, W, H);
    if (look.grain > 0) {
      const n = makeCanvas(256, 256), ng = n.getContext('2d'), img = ng.createImageData(256, 256), R = P.rng(film.seed);
      for (let i = 0; i < img.data.length; i += 4) { const v = R() * 255; img.data[i] = img.data[i + 1] = img.data[i + 2] = v; img.data[i + 3] = 255 * look.grain; }
      ng.putImageData(img, 0, 0);
      fg.fillStyle = fg.createPattern(n, 'repeat'); fg.fillRect(0, 0, W, H);
    }
    film.finish = fin;
    return film;
  }

  function shotIndex(film, t) {
    const s = film.shots;
    for (let i = 0; i < s.length; i++) if (t < s[i].end) return i;
    return s.length - 1;
  }

  function render(film, g, t) {
    const W = film.width, H = film.height;
    const i = shotIndex(film, t);
    const shot = film.shots[i];
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.globalAlpha = 1;
    drawShot(film, g, shot, t);
    const tr = shot.transition;
    const td = tr === 'flash' ? 0.25 : 0.4;
    if (i > 0 && tr && tr !== 'cut' && t < shot.start + td) {
      const u = seg(t, shot.start, shot.start + td);
      const prev = film.shots[i - 1];
      const b = film.buf.getContext('2d');
      if (tr === 'flash') { g.fillStyle = `rgba(255,255,255,${1 - u})`; g.fillRect(0, 0, W, H); }
      else {
        drawShot(film, b, prev, Math.min(t, prev.end - 0.001));
        g.save();
        if (tr === 'fade') { g.globalAlpha = 1 - u; g.drawImage(film.buf, 0, 0); }
        else if (tr === 'slide') g.drawImage(film.buf, -inOut(u) * W, 0);
        else if (tr === 'whip') {
          const q = inOut(u);
          g.globalAlpha = 1 - q;
          for (let k = 0; k < 4; k++) g.drawImage(film.buf, -q * W - k * 30, 0);
        } else if (tr === 'iris') {
          g.beginPath(); g.rect(0, 0, W, H); g.arc(W / 2, H / 2, Math.max(1, out(u) * Math.hypot(W, H) / 2), 0, Math.PI * 2, true);
          g.clip('evenodd'); g.drawImage(film.buf, 0, 0);
        } else if (tr === 'zoom') {
          const s = 1 + u * 0.6; g.globalAlpha = 1 - u;
          g.translate(W / 2, H / 2); g.scale(s, s); g.drawImage(film.buf, -W / 2, -H / 2);
        }
        g.restore();
      }
    }
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.globalAlpha = 1;
    g.drawImage(film.finish, 0, 0);
    drawCaptions(film, g, t);
  }

  P.film = { prepare, render, layerTransform, cameraAt, evalActor, evalProp };
})(typeof window !== 'undefined' ? window : globalThis);
