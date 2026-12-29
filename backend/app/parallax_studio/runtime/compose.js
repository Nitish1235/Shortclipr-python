// Composition blocks: lighting, layered worlds, panes, cutaways, highlights and overlays.
(function (root) {
  const P = root.Parallax;
  const { clamp, lerp, seg, out, back, mix, shade, alpha } = P;

  const canvas = (w, h) => {
    const c = document.createElement('canvas');
    c.width = Math.max(1, Math.ceil(w)); c.height = Math.max(1, Math.ceil(h));
    return c;
  };
  const unitOf = (film) => Math.min(film.width, film.height) / 1080;
  const INK = '#14101c';

  function keyed(keys, t, field = 'v', dur = 0.6) {
    if (!keys || !keys.length) return 0;
    let v = keys[0][field] || 0;
    for (let i = 1; i < keys.length; i++) {
      const k = keys[i];
      if (t < k.t) break;
      v = lerp(v, k[field] || 0, out(seg(t, k.t, k.t + dur)));
    }
    return v;
  }

  function prepare(film) {
    const X = film.compose;
    const flat = X.layout === 'lanes' || X.world === 'section';
    const panes = X.layout === 'split' && X.panes && X.panes.length === 2;
    let reach = film.width / 2 / film.world.base, top = -1400, bottom = 600, pan = film.world.panRange;
    for (const s of film.shots) {
      for (const c of [s.camera.from, s.camera.to]) {
        const k = film.world.base * c.zoom;
        reach = Math.max(reach, film.width / 2 / k);
        top = Math.min(top, c.y - film.world.anchorY / k);
        bottom = Math.max(bottom, c.y + (film.height - film.world.anchorY) / k);
      }
    }
    film.ext = { reach, pan, top, bottom, flat: flat || panes || X.travel === 'scroll', noFloor: flat };
    film.faces = [];
    film.captionAccent = X.palette.keyword || '#ffd23f';
    if (panes) {
      const rows = X.split === 'rows';
      const pw = rows ? film.width : film.width / 2, ph = rows ? film.height / 2 : film.height;
      // Fit a standing character into roughly two thirds of a pane.
      const base = Math.min(film.world.base, (ph * 0.62) / 470, pw / 760);
      film.paneViews = X.panes.map((pane, i) => {
        const v = Object.create(film);
        Object.assign(v, {
          paneOf: film, paneIndex: i, width: pw, height: ph, paneWeather: pane.weather,
          world: { ...film.world, base, anchorY: ph * 0.78 },
        });
        const c = canvas(pw, ph);
        return { v, c, x: rows ? 0 : i * pw, y: rows ? i * ph : 0 };
      });
    }
  }

  // ---- frames and panes ----
  function cutawayAt(film, t) {
    return film.compose.cutaways.find((c) => t >= c.t && t < c.end);
  }

  function frame(film, g, shot, t) {
    const X = film.compose;
    const cut = cutawayAt(film, t);
    const useCut = cut && cut.beat === shot.beat ? cut : null;
    if (film.paneViews) {
      const U = unitOf(film);
      film.faces = [];
      film.paneViews.forEach((pv, i) => {
        const pane = X.panes[i];
        const ps = (shot.panes || [])[i] || { caption: '', state: 'calm' };
        const v = pv.v, pg = pv.c.getContext('2d');
        v.paneState = ps.state;
        v.panePose = ps.pose; v.panePoseAt = beatStart(film, shot); v.paneAuto = !!ps.auto;
        v.faces = [];
        pg.setTransform(1, 0, 0, 1, 0, 0); pg.globalAlpha = 1;
        if (useCut) cutaway(film, pg, v.width, v.height, useCut, t, useCut.states[i] || useCut.state, pane.color);
        else {
          const mem = new Set(pane.members);
          const vs = Object.create(shot);
          vs.cast = shot.cast.filter((id) => mem.has(id));
          vs.props = shot.props.filter((id) => mem.has(id));
          if (!vs.cast.length && !vs.props.length) { vs.cast = shot.cast; vs.props = shot.props; }
          vs.transition = 'cut';
          vs.paneCam = paneCamera(v, vs);
          P.film.drawShot(v, pg, vs, t);
          for (const f of v.faces) film.faces.push({ x: f.x + pv.x, y: f.y + pv.y, r: f.r });
        }
        pg.setTransform(1, 0, 0, 1, 0, 0); pg.globalAlpha = 1;
        tint(pg, v.width, v.height, pane.color);
        g.setTransform(1, 0, 0, 1, 0, 0);
        g.drawImage(pv.c, pv.x, pv.y);
        cornerTag(g, pv.x + 34 * U, pv.y + 34 * U, pane.tag, pane.color, U, v.width * 0.6);
        if (ps.caption) paneCaption(film, g, pv, ps.caption, t, shot, U);
      });
      // Thick divider.
      g.setTransform(1, 0, 0, 1, 0, 0);
      const d = 16 * U;
      g.fillStyle = INK;
      if (X.split === 'rows') g.fillRect(0, film.height / 2 - d / 2, film.width, d);
      else g.fillRect(film.width / 2 - d / 2, 0, d, film.height);
      return;
    }
    if (useCut) {
      cutaway(film, g, film.width, film.height, useCut, t, useCut.state, null);
      g.setTransform(1, 0, 0, 1, 0, 0);
      inset(film, g, useCut, t);
      film.faces = [];
      return;
    }
    P.film.drawShot(film, g, shot, t);
  }

  // Frame everything visible in a pane, between its tag and its caption.
  const paneCams = new WeakMap();
  function paneCamera(v, vs) {
    const src = Object.getPrototypeOf(vs);
    let m = paneCams.get(src);
    if (!m) paneCams.set(src, (m = []));
    if (m[v.paneIndex]) return m[v.paneIndex];
    const at = Math.min(src.end - 0.01, src.start + Math.min(1, (src.end - src.start) / 2));
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    const ps = (src.panes || [])[v.paneIndex] || {};
    const framing = ps.frame || 'wide';
    const whole = [...vs.cast, ...vs.props];
    // Tighter pane framings centre on one subject, skipping idle furniture.
    let solo = null;
    if (framing !== 'wide') {
      const shown = whole.filter((id) => {
        if (v.castById[id]) return P.film.evalActor(v, id, at).vis >= 0.5;
        const s = P.film.evalProp(v, id, at);
        return !s.held && s.size >= 1;
      });
      const live = shown.filter((id) => (v.propsById[id] || {}).cls !== 'furniture');
      solo = shown.includes(ps.focus) ? ps.focus : [live.find((id) => id === v.compose.hero), live.find((id) => v.castById[id]), live[0]].find(Boolean);
    }
    for (const id of vs.cast) {
      if (solo && id !== solo) continue;
      const s = P.film.evalActor(v, id, at);
      if (s.vis < 0.5) continue;
      const h = P.characters.height(v.castById[id]) * s.s * v.castById[id].scale * 1.08;
      x0 = Math.min(x0, s.x - 110 * s.s); x1 = Math.max(x1, s.x + 110 * s.s); y0 = Math.min(y0, s.y - h); y1 = Math.max(y1, s.y);
    }
    for (const id of vs.props) {
      if (solo && id !== solo) continue;
      const s = P.film.evalProp(v, id, at);
      if (s.held || s.size < 1) continue;
      const h = s.size * 1.25 * paneProp(v, id), by = s.y - s.lift * s.s;
      x0 = Math.min(x0, s.x - h / 2); x1 = Math.max(x1, s.x + h / 2); y0 = Math.min(y0, by - h); y1 = Math.max(y1, s.y);
    }
    if (x0 === Infinity) { x0 = -200; x1 = 200; y0 = -420; y1 = 0; }
    const W = v.width, H = v.height, base = v.world.base;
    const top = 0.16, bot = 0.82;
    const k = Math.min((W * 0.84) / Math.max(260, x1 - x0), (H * (bot - top)) / Math.max(260, y1 - y0));
    let zoom = clamp(k / base, 0.4, 2.2);
    let x = (x0 + x1) / 2;
    if (solo && framing === 'close' && v.castById[solo]) {
      zoom = clamp(zoom * 1.45, 0.4, 3);
      const head = y0 + (y1 - y0) * 0.3;
      const y = head - (H * 0.45 - v.world.anchorY) / (base * zoom);
      return (m[v.paneIndex] = { x, y, zoom });
    }
    if (framing === 'close') zoom = clamp(zoom * 1.2, 0.4, 2.6);
    if (solo && framing === 'medium') x += (v.paneIndex ? 1 : -1) * (W * 0.06) / (base * zoom);
    const kk = base * zoom;
    const y = y1 - (H * bot - v.world.anchorY) / kk;
    return (m[v.paneIndex] = { x, y, zoom });
  }

  function tint(g, W, H, color) {
    g.save();
    g.globalCompositeOperation = 'soft-light';
    g.fillStyle = alpha(color, 0.7); g.fillRect(0, 0, W, H);
    g.globalCompositeOperation = 'source-over';
    const gr = g.createLinearGradient(0, 0, 0, H);
    gr.addColorStop(0, alpha(color, 0.32)); gr.addColorStop(0.5, alpha(color, 0.08)); gr.addColorStop(1, alpha(color, 0.2));
    g.fillStyle = gr; g.fillRect(0, 0, W, H);
    g.restore();
  }

  function cornerTag(g, x, y, text, color, U, maxW) {
    const label = String(text || '').toUpperCase();
    g.save();
    let size = 46 * U;
    g.font = P.font(size, 900);
    let w = g.measureText(label).width;
    if (w > maxW) { size *= maxW / w; g.font = P.font(size, 900); w = g.measureText(label).width; }
    const pad = size * 0.5, h = size * 1.6;
    g.fillStyle = 'rgba(0,0,0,0.35)'; g.beginPath(); P.rr(g, x + 4 * U, y + 6 * U, w + pad * 2, h, 14 * U); g.fill();
    g.fillStyle = color; g.beginPath(); P.rr(g, x, y, w + pad * 2, h, 14 * U); g.fill();
    g.lineWidth = 5 * U; g.strokeStyle = INK; g.stroke();
    g.fillStyle = P.luma(color) > 0.62 ? INK : '#ffffff';
    g.textAlign = 'left'; g.textBaseline = 'middle';
    g.fillText(label, x + pad, y + h / 2 + size * 0.04);
    g.restore();
  }

  function paneCaption(film, g, pv, text, t, shot, U) {
    const v = pv.v;
    const W = v.width;
    const y = pv.y + v.height * 0.91;
    const k = 0.9 + 0.1 * back(seg(t, beatStart(film, shot), beatStart(film, shot) + 0.25));
    heavy(g, text.toUpperCase(), pv.x + W / 2, y, 70 * U * (film.compose.split === 'rows' ? 1 : 0.9), W * 0.86, film.captionAccent, k);
  }

  function beatStart(film, shot) {
    const first = film.shots.find((s) => s.beat === shot.beat);
    return first ? first.start : shot.start;
  }

  // One line of heavy outlined text, shrunk to fit.
  function heavy(g, text, x, y, size, maxW, color, k = 1, outline = 0.24) {
    g.save();
    g.font = P.font(size, 900);
    const squeeze = 0.92;
    let w = g.measureText(text).width * squeeze;
    if (w > maxW) { size *= maxW / w; g.font = P.font(size, 900); }
    g.translate(x, y); g.scale(k * squeeze, k);
    g.textAlign = 'center'; g.textBaseline = 'middle'; g.lineJoin = 'round'; g.miterLimit = 2;
    g.fillStyle = 'rgba(0,0,0,0.45)'; g.fillText(text, size * 0.04, size * 0.09);
    g.lineWidth = size * outline; g.strokeStyle = INK; g.strokeText(text, 0, 0);
    g.lineWidth = size * 0.03; g.strokeStyle = color; g.strokeText(text, 0, 0);
    g.fillStyle = color; g.fillText(text, 0, 0);
    g.restore();
    return size;
  }

  // ---- progression and pane states ----
  function progressFor(film, id, t) {
    const pr = film.compose.progression;
    if (!pr || pr.target !== id) return null;
    let v = keyed(pr.keys, t, 'v', 0.7);
    if (film.paneOf) {
      const s = film.paneState;
      if (s === 'weak' || s === 'broken') v *= 0.25;
      else if (s === 'strong' || s === 'active') v = Math.max(v, 0.35);
    }
    return { kind: pr.kind, v };
  }

  function actorState(film, id, st, t) {
    st.regions = true;
    const p = progressFor(film, id, t);
    const C = film.compose.palette;
    if (p) {
      const v = p.v;
      if (p.kind === 'build') { st.bulk = lerp(0.72, 1.5, v); st.grow = lerp(0.94, 1.08, v); }
      if (p.kind === 'slim') { st.bulk = lerp(1.45, 0.75, v); }
      if (p.kind === 'grow') st.grow = lerp(0.7, 1.25, v);
      if (p.kind === 'shrink') st.grow = lerp(1.25, 0.7, v);
      if (p.kind === 'charge' || p.kind === 'fill') st.aura = [C.focus, 0.12 + 0.5 * v];
      if (p.kind === 'wear') { st.bulk = lerp(1.05, 0.85, v); st.wear = v; }
    }
    if (film.paneOf) {
      const s = film.paneState;
      if (s === 'strong') st.grow = (st.grow || 1) * 1.06;
      if ((s === 'weak' || s === 'broken') && st.emoName === 'neutral') { st.emoName = 'tired'; st.emo = P.emotion('tired'); }
      if ((s === 'strong' || s === 'active') && st.emoName === 'neutral') { st.emoName = s === 'strong' ? 'proud' : 'determined'; st.emo = P.emotion(st.emoName); }
      const pose = film.panePose;
      const own = !['pick_up', 'put_down', 'give', 'throw', 'sit'].includes(st.poseName);
      if (pose && !st.walk && own && !(film.paneAuto && st.held && pose !== 'lift' && pose !== 'cheer')) {
        const dt = Math.max(0, t - film.panePoseAt);
        st.poseFrom = st.poseName; st.poseName = pose; st.poseT = dt; st.poseDur = 1.0; st.poseMix = P.smooth(seg(dt, 0, 0.3));
        if (pose === 'workout') st.air += Math.abs(Math.sin(t * 5)) * 14;
      }
    }
  }

  // Small props are drawn larger in panes so the comparison reads.
  function paneProp(film, id) {
    const p = film.propsById[id];
    return p.cls === 'handheld' || p.cls === 'small' ? clamp(190 / p.size, 1, 1.8) : 1;
  }

  function propState(film, id, st, t) {
    const spec = film.propsById[id];
    const p = progressFor(film, id, t);
    let k = 1;
    if (p) {
      const v = p.v;
      if (p.kind === 'grow' || p.kind === 'build') k = lerp(0.55, 1.5, v);
      if (p.kind === 'shrink' || p.kind === 'slim') k = lerp(1.4, 0.6, v);
      if (p.kind === 'charge') { st.glow = Math.max(st.glow, v); st.on = Math.max(st.on, v); }
      if (p.kind === 'fill') { st.fill = v; k = lerp(0.85, 1.15, v); }
      if (p.kind === 'wear') { st.tint = mix(spec.color, '#6b6670', v * 0.75); st.tint2 = mix(spec.accent, '#6b6670', v * 0.7); k = lerp(1, 0.85, v); }
    }
    if (film.paneOf && (id === film.compose.hero || (film.compose.progression && film.compose.progression.target === id) || !film.compose.progression)) {
      const s = film.paneState;
      if (spec.cls !== 'furniture') {
        if (s === 'active') { st.on = Math.max(st.on, 1); st.glow = Math.max(st.glow, 0.6); k *= 1 + 0.04 * Math.sin(t * 5); }
        if (s === 'strong') { k *= 1.25; st.glow = Math.max(st.glow, 0.7); st.on = 1; }
        if (s === 'weak') { k *= 0.72; st.tint = mix(spec.color, '#6b6670', 0.5); st.rot += Math.sin(t * 1.5) * 0.08; }
        if (s === 'broken') { st.broken = Math.max(st.broken, 0.7); }
      }
    }
    if (film.paneOf) k *= paneProp(film, id);
    st.scale *= k;
    st.size = spec.size * st.s * st.scale * Math.max(0, st.vis);
  }

  // ---- lighting ----
  function windowLight(film, g, pal, t) {
    if (!pal.indoor) return;
    const X = film.compose, C = X.palette;
    const a = X.lighting === 'soft' ? 0.14 : 0.26;
    g.save(); g.globalCompositeOperation = 'lighter';
    for (let i = -4; i <= 4; i += 2) {
      const x = i * 420;
      P.glow(g, x, -690, 420 + Math.sin(t * 0.8 + i) * 10, C.light, a);
    }
    g.restore();
  }

  function subjectAt(film, shot, t) {
    const ids = shot.cast.length ? shot.cast : shot.props;
    if (!ids.length) return null;
    const pts = [];
    for (const id of ids) {
      const s = film.actors[id] ? P.film.evalActor(film, id, t) : P.film.evalProp(film, id, t);
      if (s.vis > 0.05) pts.push([s.x, s.y, id]);
    }
    return pts.length ? pts : null;
  }

  function backLight(film, g, shot, t) {
    const X = film.compose, C = X.palette;
    const mode = X.lighting;
    g.save();
    g.globalCompositeOperation = 'lighter';
    const pts = subjectAt(film, shot, t);
    if (mode === 'glow' && pts) {
      const fig = X.figure || 1;
      for (const [x, y] of pts.slice(0, 3)) P.glow(g, x, y - 230 * fig, 460 * fig, C.light, 0.34);
    } else {
      const half = film.world.halfWidth;
      const cx = pts ? pts[0][0] : 0;
      // A key pool from one side and a faint fill from the other.
      const side = (film.seed || 0) % 2 ? -1 : 1;
      const lx = Math.round(cx / (half * 2)) * half * 2 - side * half * 0.55;
      P.glow(g, lx, -620, 720, C.light, mode === 'soft' ? 0.16 : 0.3);
      P.glow(g, lx + side * half * 1.2, -300, 500, C.secondary, mode === 'soft' ? 0.06 : 0.1);
      if (mode === 'contrast') {
        const gr = g.createLinearGradient(lx, -1500, lx + 400, 0);
        gr.addColorStop(0, alpha(C.light, 0.2)); gr.addColorStop(1, alpha(C.light, 0));
        g.fillStyle = gr;
        g.beginPath(); g.moveTo(lx - 120, -1600); g.lineTo(lx + 80, -1600); g.lineTo(lx + 700, 100); g.lineTo(lx + 100, 100); g.fill();
      }
    }
    g.restore();
  }

  // Rim light is drawn as an offset silhouette behind each figure's lit side.
  let rimBuf = null;
  function silhouette(film, size, draw) {
    // Draws an entity into a scratch canvas and returns it with its origin.
    const S = 512;
    if (!rimBuf || rimBuf.canvas.width !== S * 1.5) rimBuf = canvas(S * 1.5, S * 1.5).getContext('2d');
    const b = rimBuf, W = b.canvas.width;
    b.setTransform(1, 0, 0, 1, 0, 0);
    b.globalCompositeOperation = 'source-over'; b.globalAlpha = 1;
    b.clearRect(0, 0, W, W);
    const k = S / Math.max(1, size);
    b.setTransform(k, 0, 0, k, W / 2, W * 0.8);
    draw(b);
    return { b, W, k, ox: W / 2, oy: W * 0.8 };
  }
  function colorize(sil, color) {
    const b = sil.b;
    b.setTransform(1, 0, 0, 1, 0, 0);
    b.globalCompositeOperation = 'source-in';
    b.fillStyle = color; b.fillRect(0, 0, sil.W, sil.W);
    b.globalCompositeOperation = 'source-over';
  }
  function stamp(g, sil, x, y, dx = 0, dy = 0) {
    g.drawImage(sil.b.canvas, x - sil.ox / sil.k + dx, y - sil.oy / sil.k + dy, sil.W / sil.k, sil.W / sil.k);
  }
  function entitySil(film, a) {
    if (a.actor) {
      const spec = film.castById[a.actor];
      const st = { ...a.st, regions: false, noShadow: true };
      return silhouette(film, a.h * 1.05, (b) => P.characters.draw(b, spec, 0, 0, a.sc, st));
    }
    const spec = film.propsById[a.prop];
    const st = a.st;
    return silhouette(film, a.h, (b) => {
      b.save(); b.translate(0, -a.h / 2); b.rotate(st.rot); if (st.flip < 0) b.scale(-1, 1);
      P.props.draw(b, spec, 0, a.h / 2, a.h, st); b.restore();
    });
  }
  const baseOf = (a) => (a.actor ? a.feet : [a.st.x, a.by]);

  let edgeBuf = null;
  function edgeBufFor(sil) {
    if (!edgeBuf) edgeBuf = canvas(sil.W, sil.W).getContext('2d');
    return edgeBuf;
  }

  function frontLight(film, g, shot, t, anchors) {
    const X = film.compose, C = X.palette;
    if (X.lighting === 'soft') return;
    const ids = [X.hero, ...shot.cast].filter((id, i, arr) => arr.indexOf(id) === i && anchors[id] && anchors[id].actor).slice(0, 2);
    for (const id of ids) {
      const a = anchors[id];
      const sil = entitySil(film, a);
      const e = edgeBufFor(sil);
      e.setTransform(1, 0, 0, 1, 0, 0);
      e.globalCompositeOperation = 'source-over';
      e.clearRect(0, 0, sil.W, sil.W);
      e.drawImage(sil.b.canvas, 0, 0);
      colorize(sil, C.light);
      const b = sil.b;
      b.globalCompositeOperation = 'destination-out';
      b.drawImage(e.canvas, 7 + 3 * sil.k, 5 + 2 * sil.k);
      b.globalCompositeOperation = 'source-over';
      const [x, y] = baseOf(a);
      g.save(); g.globalAlpha = X.lighting === 'glow' ? 0.55 : 0.42;
      stamp(g, sil, x, y);
      g.restore();
    }
    for (const id of shot.cast) {
      const a = anchors[id];
      if (a && a.actor && a.st.wear) {
        const sil = entitySil(film, a);
        colorize(sil, '#5b5866');
        g.save(); g.globalAlpha = 0.5 * a.st.wear; stamp(g, sil, ...baseOf(a)); g.restore();
      }
    }
  }

  function grade(film, g, shot, t, anchors, T) {
    const X = film.compose, C = X.palette, W = film.width, H = film.height;
    const mode = X.lighting;
    g.save();
    g.globalCompositeOperation = 'soft-light';
    const gr = g.createLinearGradient(0, 0, W * 0.6, H);
    gr.addColorStop(0, alpha(C.light, mode === 'soft' ? 0.25 : 0.4));
    gr.addColorStop(0.55, alpha(C.base, 0.25));
    gr.addColorStop(1, alpha(C.shade, mode === 'soft' ? 0.3 : 0.55));
    g.fillStyle = gr; g.fillRect(0, 0, W, H);
    g.restore();
    if (mode === 'glow') {
      const a = anchors[X.hero] || anchors[shot.cast[0]] || anchors[shot.props[0]];
      if (a) {
        const [sx, sy] = P.film.toScreen(T, a.c[0], a.c[1]);
        const r = Math.max(W, H) * 0.75;
        const rg = g.createRadialGradient(sx, sy, r * 0.15, sx, sy, r);
        rg.addColorStop(0, 'rgba(0,0,0,0)'); rg.addColorStop(1, alpha(C.shade, 0.45));
        g.fillStyle = rg; g.fillRect(0, 0, W, H);
      }
    }
  }

  // ---- focus highlights ----
  function regionPoint(a, region) {
    if (!a.actor) return { p: a.c, r: Math.max(40, a.h * 0.55) };
    const h = a.h, [fx, fy] = a.feet;
    const R = {
      head: [a.head, 0.2], hand: [a.hand, 0.11], body: [a.c, 0.4],
      chest: [[lerp(fx, a.head[0], 0.6), fy - h * 0.58], 0.17], belly: [[fx, fy - h * 0.44], 0.15],
      back: [[fx - a.facing * h * 0.08, fy - h * 0.55], 0.18], arm: [[lerp(fx, a.hand[0], 0.6), lerp(fy - h * 0.64, a.hand[1], 0.45)], 0.13],
      legs: [[fx, fy - h * 0.22], 0.17], knee: [[fx + a.facing * h * 0.05, fy - h * 0.2], 0.12], feet: [[fx, fy - h * 0.04], 0.13],
    };
    const [def, rr] = R[region] || R.body;
    const p = (a.regions && a.regions[region]) || def;
    return { p, r: h * rr };
  }

  let maskBuf = null;
  function focus(film, g, shot, t, anchors) {
    const C = film.compose.palette;
    for (const f of film.compose.focus) {
      if (t < f.t || t >= f.t + f.d || f.set !== shot.set) continue;
      const a = anchors[f.target];
      if (!a) continue;
      const u = seg(t, f.t, f.t + f.d);
      const k = Math.min(out(seg(u, 0, 0.12)), 1 - seg(u, 0.85, 1));
      const pulse = 0.85 + 0.15 * Math.sin((t - f.t) * 9);
      const { p, r } = regionPoint(a, f.region);
      if (!a.actor && !a.prop) { P.glow(g, p[0], p[1], r * 1.4, C.focus, 0.7 * k); continue; }
      const sil = entitySil(film, a);
      if (!maskBuf) maskBuf = canvas(sil.W, sil.W).getContext('2d');
      const m = maskBuf, b = sil.b, W = sil.W;
      m.setTransform(1, 0, 0, 1, 0, 0); m.globalCompositeOperation = 'source-over'; m.globalAlpha = 1;
      m.clearRect(0, 0, W, W); m.drawImage(b.canvas, 0, 0);
      const [bx, by] = baseOf(a);
      const sx = sil.ox + (p[0] - bx) * sil.k, sy = sil.oy + (p[1] - by) * sil.k, sr = r * sil.k;
      if (f.style === 'xray' || f.style === 'outline') {
        const col = f.style === 'xray' ? C.scan : C.focus;
        colorize(sil, col);
        g.save(); g.globalAlpha = 0.9 * k;
        const o = Math.max(4, a.h * 0.018);
        for (let i = 0; i < 8; i++) { const an = (i / 8) * Math.PI * 2; stamp(g, sil, bx, by, Math.cos(an) * o, Math.sin(an) * o); }
        g.restore();
        g.drawImage(m.canvas, bx - sil.ox / sil.k, by - sil.oy / sil.k, W / sil.k, W / sil.k);
        if (f.style === 'xray') {
          b.setTransform(1, 0, 0, 1, 0, 0); b.clearRect(0, 0, W, W);
          b.drawImage(m.canvas, 0, 0);
          b.globalCompositeOperation = 'source-atop';
          b.fillStyle = alpha(mix(col, INK, 0.55), 0.62); b.fillRect(0, 0, W, W);
          b.fillStyle = alpha(col, 0.18);
          for (let y = (t * 40) % 14; y < W; y += 14) b.fillRect(0, y, W, 3);
          b.globalCompositeOperation = 'source-over';
          g.save(); g.globalAlpha = k; stamp(g, sil, bx, by); g.restore();
        }
      }
      if (f.style !== 'outline') {
        // The region glows inside the figure's own shape.
        b.setTransform(1, 0, 0, 1, 0, 0); b.globalCompositeOperation = 'source-over';
        b.clearRect(0, 0, W, W); b.drawImage(m.canvas, 0, 0);
        b.globalCompositeOperation = 'source-in';
        const gr = b.createRadialGradient(sx, sy, 0, sx, sy, sr * 1.15);
        gr.addColorStop(0, alpha(shade(C.focus, 0.35), 0.95)); gr.addColorStop(0.45, alpha(C.focus, 0.85)); gr.addColorStop(1, alpha(C.focus, 0));
        b.fillStyle = gr; b.fillRect(0, 0, W, W);
        b.globalCompositeOperation = 'source-over';
        g.save(); g.globalAlpha = k * pulse; stamp(g, sil, bx, by); g.restore();
      }
      g.save(); g.globalCompositeOperation = 'lighter';
      P.glow(g, p[0], p[1], r * 1.7 * pulse, C.focus, 0.45 * k);
      g.restore();
    }
  }

  // ---- layered worlds ----
  function extendLayer(film, g, L, T) {
    const c = L.cache;
    // Cover any area the cached layer does not reach.
    const W = film.width / T.k + 200;
    const vx0 = -T.ox / T.k - 100, vx1 = vx0 + W, vy0 = -T.oy / T.k - 100;
    if (vx0 >= c.x && vx1 <= c.x + c.w && vy0 >= c.y) return;
    const cw = c.c.width, chh = c.c.height;
    if (vx0 < c.x) g.drawImage(c.c, 1, 0, 2, chh, vx0, c.y, c.x - vx0 + 1, c.h);
    const right = c.x + c.w;
    if (vx1 > right) g.drawImage(c.c, cw - 3, 0, 2, chh, right - 1, c.y, vx1 - right + 1, c.h);
    if (vy0 < c.y && L.z >= 2.4) g.drawImage(c.c, 0, 1, cw, 2, c.x, vy0, c.w, c.y - vy0 + 1);
  }

  const MATS = {
    earth: ['#8a5a34', '#5a3820', '#c08a5a'], rock: ['#6e6a78', '#3a3846', '#a8a4b4'], water: ['#1f6f9a', '#0b2e4a', '#7fd0f0'],
    structure: ['#7d7f8c', '#3a3c48', '#b8bac6'], organic: ['#b0606a', '#5c2a3a', '#f0a0a0'], machine: ['#56687a', '#232c38', '#9fb4c8'],
  };

  function viewRange(film, T) {
    return { x0: -T.ox / T.k - 80, x1: (film.width - T.ox) / T.k + 80, y0: -T.oy / T.k - 80, y1: (film.height - T.oy) / T.k + 80 };
  }

  function tiles(x0, x1, step, fn) {
    for (let i = Math.floor(x0 / step); i * step < x1 + step; i++) fn(i * step, i);
  }

  function world(film, g, shot, t, pal, T) {
    const X = film.compose, R = viewRange(film, T);
    if (X.layout === 'lanes') lanes(film, g, shot, t, R);
    else if (X.world === 'section') section(film, g, t, pal, R, film.setsById[shot.look_set || shot.set].weather, T);
    else if (X.lighting !== 'soft') {
      g.save(); g.globalCompositeOperation = 'lighter';
      const pts = subjectAt(film, shot, t);
      if (pts) { g.translate(pts[0][0], pts[0][1]); g.scale(1, 0.25); P.glow(g, 0, 0, 420, X.palette.light, 0.22); }
      g.restore();
    }
    for (const s of X.signs) {
      if (s.set !== shot.set) continue;
      const [sx] = P.film.toScreen(T, s.x, 0);
      const hw = 85 * (X.world === 'section' || X.layout === 'lanes' ? Math.max(X.figure, 0.6) * 0.8 : 1) * T.k;
      // Signs that the camera crops are left out of the shot.
      const edge = Math.min(sx - hw, film.width - sx - hw);
      if (edge > -hw * 0.25 || X.travel === 'scroll') sign(film, g, s, t);
    }
  }

  function lanes(film, g, shot, t, R) {
    const X = film.compose, C = X.palette, fig = X.figure;
    const top = -X.gap, thick = 54 * Math.max(fig, 0.6);
    const slab = mix(C.base, C.secondary, 0.25), edge = shade(slab, 0.3), under = mix(C.shade, C.base, 0.2);
    // The lower lane is a dimmed recess beneath the upper path.
    const gr = g.createLinearGradient(0, top, 0, 0);
    gr.addColorStop(0, alpha(C.shade, 0.92)); gr.addColorStop(1, alpha(mix(C.shade, C.base, 0.45), 0.86));
    g.fillStyle = gr; g.fillRect(R.x0, top, R.x1 - R.x0, -top + 10);
    tiles(R.x0, R.x1, 380 * fig, (x) => {
      g.fillStyle = alpha(slab, 0.35); g.fillRect(x, top, 36 * fig, -top);
      P.disc(g, x + 190 * fig, top + thick + 30 * fig, 9 * fig, C.light);
      const lg = g.createLinearGradient(0, top + thick, 0, 0);
      lg.addColorStop(0, alpha(C.light, 0.22)); lg.addColorStop(1, alpha(C.light, 0));
      g.fillStyle = lg; g.beginPath();
      g.moveTo(x + 180 * fig, top + thick + 30 * fig); g.lineTo(x + 200 * fig, top + thick + 30 * fig);
      g.lineTo(x + 320 * fig, 0); g.lineTo(x + 60 * fig, 0); g.fill();
    });
    // Upper and lower walkways.
    const floor = (y, h) => {
      g.fillStyle = slab; g.fillRect(R.x0, y, R.x1 - R.x0, h);
      g.fillStyle = edge; g.fillRect(R.x0, y, R.x1 - R.x0, 10 * fig);
      g.fillStyle = alpha(INK, 0.25);
      tiles(R.x0, R.x1, 120, (x) => g.fillRect(x, y + 10 * fig, 4, h - 10 * fig));
      P.line(g, [R.x0, y, R.x1, y], INK, 4);
    };
    g.fillStyle = under; g.fillRect(R.x0, 0, R.x1 - R.x0, Math.max(10, R.y1));
    floor(0, thick);
    floor(top, thick);
    P.line(g, [R.x0, top + thick, R.x1, top + thick], INK, 4);
    for (const b of X.bridges) {
      if (b.set !== shot.set || t < b.t) continue;
      const u = out(seg(t, b.t, b.t + 0.3));
      const ex = lerp(b.x0, b.x1, u), ey = lerp(b.y0, b.y1, u);
      const th = 34 * fig;
      // A ramp that the crossing character walks along.
      P.poly(g, [b.x0, b.y0, ex, ey, ex, ey + th, b.x0, b.y0 + th], mix(edge, C.light, 0.25), { ink: 4, inkColor: INK });
      P.line(g, [b.x0, b.y0 + 3 * fig, ex, ey + 3 * fig], C.light, 6 * fig);
      P.line(g, [b.x0, b.y0 - 80 * fig, ex, ey - 80 * fig], alpha(C.light, 0.8), 5 * fig);
      for (let q = 0; q <= u + 0.001; q += 0.25) {
        const x = lerp(b.x0, b.x1, q), y = lerp(b.y0, b.y1, q);
        P.line(g, [x, y, x, y - 80 * fig], alpha(C.light, 0.6), 4 * fig);
      }
    }
  }

  function section(film, g, t, pal, R, weather, T) {
    const X = film.compose, fig = X.figure, top = X.surface || 0;
    const [m0, m1, m2] = MATS[X.material] || MATS.earth;
    // Distant ground between the horizon and the cut surface.
    g.fillStyle = shade(pal.ground, -0.08); g.fillRect(R.x0, -152, R.x1 - R.x0, top + 156);
    const dim = (c, a) => (pal.night ? mix(c, '#141a30', a) : c);
    const mat = dim(m0, 0.45);
    const deep = dim(m1, 0.5), fleck = dim(mix(m2, m0, 0.35), 0.45);
    const gr = g.createLinearGradient(0, top, 0, top + 1600);
    gr.addColorStop(0, mat); gr.addColorStop(1, deep);
    g.fillStyle = gr; g.fillRect(R.x0, top, R.x1 - R.x0, Math.max(10, R.y1 - top + 10));
    // Strata bands.
    for (let i = 1; i < 8; i++) {
      const y = top + i * 300 * Math.max(fig, 0.6);
      if (y > R.y1) break;
      g.fillStyle = alpha(deep, 0.5);
      g.beginPath(); g.moveTo(R.x0, y);
      tiles(R.x0, R.x1, 100, (x) => g.lineTo(x, y + Math.sin(x / 180 + i) * 14));
      g.lineTo(R.x1 + 100, y); g.lineWidth = 18; g.strokeStyle = alpha(deep, 0.35); g.stroke();
    }
    const rows = Math.ceil((R.y1 - top) / 170);
    tiles(R.x0, R.x1, 110, (x, i) => {
      for (let j = Math.max(0, Math.floor((R.y0 - top) / 170) - 1); j < rows; j++) {
        const h = P.hash(i * 13.1 + j * 7.7), y = top + 50 + j * 170 + P.hash(i + j * 3.3) * 120, xx = x + h * 100;
        if (X.material === 'structure' || X.material === 'machine') {
          if (j % 2 === 0) { g.fillStyle = alpha(deep, 0.35); g.fillRect(x, y, 100, 6); g.fillRect(x, y, 6, 120); }
        } else if (X.material === 'water') {
          g.strokeStyle = alpha(fleck, 0.25); g.lineWidth = 4; g.beginPath(); g.moveTo(xx, y); g.quadraticCurveTo(xx + 20, y - 10, xx + 40, y); g.stroke();
        } else if (h > 0.35) {
          g.fillStyle = alpha(h > 0.7 ? fleck : deep, 0.7);
          g.beginPath(); g.ellipse(xx, y, 6 + h * 14, 4 + h * 8, h * 3, 0, 7); g.fill();
        }
      }
    });
    // Surface crust.
    const crust = pal.ground;
    g.fillStyle = shade(crust, -0.3); g.fillRect(R.x0, top - 4, R.x1 - R.x0, 36 * fig + 6);
    g.fillStyle = shade(crust, -0.1); g.fillRect(R.x0, top - 4, R.x1 - R.x0, 24 * fig + 4);
    P.line(g, [R.x0, top - 4, R.x1, top - 4], INK, 4);
    // Shafts connect each chamber to the one before it.
    const chs = X.chambers.filter((c) => t >= c.t);
    const wall = mix(deep, INK, 0.3);
    g.save(); g.beginPath(); g.rect(R.x0, top + 18 * fig, R.x1 - R.x0, Math.max(0, R.y1 - top)); g.clip();
    chs.forEach((c, i) => {
      const prev = i ? chs[i - 1] : null;
      const u = out(seg(t, c.t, c.t + 0.6));
      let from, to;
      if (!prev) {
        const sx = c.x + c.w * 0.3;
        from = [sx, top - 60]; to = [sx, c.floor - c.h + 20];
      } else if (Math.abs(prev.floor - c.floor) < c.h * 0.5) {
        const d = c.x > prev.x ? 1 : -1;
        from = [prev.x + d * (prev.w / 2 - 20), prev.floor - 80 * fig]; to = [c.x - d * (c.w / 2 - 20), c.floor - 80 * fig];
      } else {
        const up = prev.floor < c.floor ? prev : c, dn = up === c ? prev : c;
        const lo = Math.max(up.x - up.w / 2, dn.x - dn.w / 2) + 60 * fig, hi = Math.min(up.x + up.w / 2, dn.x + dn.w / 2) - 60 * fig;
        const sx = lo < hi ? hi : (up.x + dn.x) / 2;
        from = [sx, up.floor - 20]; to = [sx, dn.floor - dn.h + 20];
        if (up === c) [from, to] = [to, from];
      }
      const ex = lerp(from[0], to[0], u), ey = lerp(from[1], to[1], u);
      P.line(g, [from[0], from[1], ex, ey], INK, 100 * fig);
      P.line(g, [from[0], from[1], ex, ey], wall, 88 * fig);
      if (Math.abs(from[0] - to[0]) < 1) {
        for (let y = Math.min(from[1], to[1]) + 20; y < Math.max(from[1], to[1]); y += 34 * fig) {
          if (y < top + 30 || (to[1] > from[1] ? y > ey : y < ey)) continue;
          P.line(g, [from[0] - 30 * fig, y, from[0] + 30 * fig, y], shade(wall, 0.35), 5 * fig);
        }
      }
    });
    g.restore();
    for (const c of chs) {
      if (c.x + c.w < R.x0 || c.x - c.w > R.x1) continue;
      chamber(film, g, c, out(seg(t, c.t, c.t + 0.55)), t, deep, T);
      if (weather === 'rain') {
        // Rain seeps in from above.
        for (let i = 0; i < 3; i++) {
          const q = (t * 0.9 + i * 0.37) % 1, x = c.x + (i - 1) * c.w * 0.3;
          P.disc(g, x, lerp(c.floor - c.h + 10, c.floor - 10, q * q), 7 * fig, alpha('#9fd4ff', 1 - q * 0.6));
        }
      }
    }
  }

  function chamber(film, g, c, u, t, deep, T) {
    const C = film.compose.palette, fig = film.compose.figure;
    const w = c.w * (0.3 + 0.7 * u), h = c.h * (0.3 + 0.7 * u);
    const x = c.x - w / 2, y = c.floor - h;
    g.save();
    g.globalAlpha = clamp(u * 2);
    g.beginPath();
    if (c.kind === 'cave') {
      g.moveTo(x, c.floor); g.bezierCurveTo(x - 30, y + h * 0.3, x + w * 0.15, y - 20, x + w / 2, y);
      g.bezierCurveTo(x + w * 0.85, y - 20, x + w + 30, y + h * 0.3, x + w, c.floor); g.closePath();
    } else P.rr(g, x, y, w, h, c.kind === 'tunnel' ? h * 0.4 : 12);
    const room = c.kind === 'vault' ? mix(C.secondary, deep, 0.5) : c.kind === 'tunnel' || c.kind === 'cave' ? mix(deep, C.light, 0.08) : mix(mix('#e9c99a', C.light, 0.3), deep, 0.45);
    const gr = g.createRadialGradient(c.x, y + h * 0.3, 10, c.x, y + h * 0.4, w * 0.7);
    gr.addColorStop(0, mix(room, C.light, 0.35)); gr.addColorStop(1, shade(room, -0.35));
    g.fillStyle = gr; g.fill();
    g.lineWidth = 10 * fig; g.strokeStyle = INK; g.stroke();
    g.save(); g.clip();
    if (c.kind === 'room') {
      g.fillStyle = alpha(INK, 0.12);
      for (let k = x + 40; k < x + w; k += 60 * fig) g.fillRect(k, y, 5, h);
      g.fillStyle = shade(room, -0.3); g.fillRect(x, c.floor - 18 * fig, w, 18 * fig);
      P.line(g, [c.x, y, c.x, y + 40 * fig], INK, 3);
      P.disc(g, c.x, y + 44 * fig, 12 * fig, C.light);
      P.glow(g, c.x, y + 50 * fig, 200 * fig, C.light, 0.3 + 0.03 * Math.sin(t * 3));
    } else if (c.kind === 'vault') {
      g.strokeStyle = alpha('#ffffff', 0.12); g.lineWidth = 6;
      g.strokeRect(x + 24, y + 24, w - 48, h - 48);
      P.glow(g, c.x, y + 30, 220 * fig, C.scan, 0.25);
    } else P.glow(g, c.x + w * 0.25, c.floor - h * 0.3, 200 * fig, C.light, 0.25);
    g.restore();
    // Keep chamber labels clear of the caption band.
    const capY = film.height * (film.captionY || 0.8), band = Math.min(film.width, film.height) * 0.12;
    const labelY = T ? T.oy + (c.floor + 30) * T.k : -1e9;
    if (c.label && u > 0.8 && Math.abs(labelY - capY) > band) {
      const size = 34 * Math.max(fig, 0.65);
      g.font = P.font(size, 900);
      const label = c.label.toUpperCase();
      const tw = Math.min(g.measureText(label).width, c.w * 0.8);
      const pw = tw + size, ph = size * 1.5;
      // Labels sit below the floor so they never cover a name tag.
      g.fillStyle = alpha(INK, 0.85); g.beginPath(); P.rr(g, c.x - pw / 2, c.floor + 10, pw, ph, ph / 2); g.fill();
      g.fillStyle = '#ffffff'; g.textAlign = 'center'; g.textBaseline = 'middle';
      g.fillText(label, c.x, c.floor + 10 + ph / 2, c.w * 0.8);
    }
    g.restore();
  }

  function sign(film, g, s, t) {
    const X = film.compose, C = X.palette, f = Math.max(X.figure || 1, 0.6);
    const flat = X.world === 'section' || X.layout === 'lanes';
    const sz = flat ? f * 0.8 : f;
    const w = 170 * sz, h = s.style === 'grid' ? w * 1.1 : w * 0.55;
    const ground = X.layout === 'lanes' ? -X.gap : X.world === 'section' ? X.surface || 0 : 0;
    const y = ground + s.y;
    const x = s.x;
    g.save();
    if (flat || P.vocab.sets[film.setsById[s.set].kind] !== 'indoor') P.line(g, [x, y + h / 2, x, ground], INK, 12 * sz);
    P.rect(g, x - w / 2, y - h / 2, w, h, 12 * f, s.style === 'plaque' ? '#3a2a20' : '#fbf6ec', { ink: 5, inkColor: INK });
    const head = s.style === 'grid' ? h * 0.24 : h;
    if (s.style === 'grid') {
      P.rect(g, x - w / 2, y - h / 2, w, head, 10 * f, C.focus, { ink: 5, inkColor: INK });
      const pr = X.progression ? keyed(X.progression.keys, t) : X.tracker ? keyed(X.tracker.keys, t) / Math.max(1, X.tracker.max) : 0.4;
      const cells = 20, cw = (w - 30 * sz) / 5, chh = (h - head - 24 * sz) / 4;
      for (let i = 0; i < cells; i++) {
        const cx = x - w / 2 + 15 * sz + (i % 5) * cw, cy = y - h / 2 + head + 12 * sz + Math.floor(i / 5) * chh;
        g.fillStyle = i < Math.round(pr * cells) ? C.focus : 'rgba(20,16,28,0.12)';
        g.fillRect(cx + 3, cy + 3, cw - 6, chh - 6);
      }
    }
    const label = s.text.toUpperCase();
    let size = 30 * sz;
    g.font = P.font(size, 900);
    const tw = g.measureText(label).width;
    if (tw > w * 0.86) { size *= (w * 0.86) / tw; g.font = P.font(size, 900); }
    g.fillStyle = s.style === 'board' ? INK : '#ffffff';
    g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText(label, x, y - h / 2 + head / 2);
    g.restore();
  }

  // ---- overlays ----
  function faces(film, anchors, T) {
    const outF = [];
    for (const id in anchors) {
      const a = anchors[id];
      if (!a.actor) continue;
      const [x, y] = P.film.toScreen(T, a.head[0], a.head[1]);
      const r = a.h * 0.17 * T.k;
      if (x > -r && x < film.width + r && y > -r && y < film.height + r) outF.push({ x, y, r });
    }
    return outF;
  }

  function tags(film, g, shot, t, anchors, T) {
    const X = film.compose;
    if (!X.tags.length) return;
    const U = film.paneOf ? unitOf(film.paneOf) * 0.8 : unitOf(film);
    const W = film.width, H = film.height;
    const placed = [];
    const lab = film.labels.find((l) => t >= l.t && t < l.t + l.d && l.set === shot.set);
    for (const tag of X.tags) {
      const a = anchors[tag.id];
      if (!a || (lab && lab.target === tag.id)) continue;
      if (!(shot.cast.includes(tag.id) || shot.props.includes(tag.id))) continue;
      let [x, y] = P.film.toScreen(T, a.top[0], a.top[1]);
      if (x < 0 || x > W || y < 0 || y > H) continue;
      const size = 34 * U, text = tag.text.toUpperCase();
      g.font = P.font(size, 900);
      const w = g.measureText(text).width + size, h = size * 1.45;
      x = clamp(x, w / 2 + 16 * U, W - w / 2 - 16 * U);
      y = Math.max(h, y - h * 0.9);
      for (const p of placed) if (Math.abs(p.x - x) < (p.w + w) / 2 && Math.abs(p.y - y) < h * 1.1) y = p.y - h * 1.15;
      placed.push({ x, y, w });
      film.faces.push({ x, y, r: h * 0.6 });
      g.save();
      g.fillStyle = 'rgba(16,12,24,0.78)'; g.beginPath(); P.rr(g, x - w / 2, y - h / 2, w, h, h / 2); g.fill();
      g.lineWidth = 3 * U; g.strokeStyle = P.luma(tag.color) < 0.3 ? shade(tag.color, 0.5) : tag.color; g.stroke();
      g.fillStyle = '#ffffff'; g.textAlign = 'center'; g.textBaseline = 'middle';
      g.fillText(text, x, y + size * 0.04);
      g.restore();
    }
  }

  function fmtNum(v) {
    const n = Math.round(v);
    return Math.abs(n) >= 10000 ? n.toLocaleString('en-US') : String(n);
  }

  function hud(film, g, shot, t) {
    const tr = film.compose.tracker;
    if (!tr || !tr.keys.length) return;
    const C = film.compose.palette;
    const U = unitOf(film), W = film.width, H = film.height;
    let last = tr.keys[0], prev = null;
    for (let i = 1; i < tr.keys.length; i++) { if (t < tr.keys[i].t) break; prev = tr.keys[i - 1]; last = tr.keys[i]; }
    const v = keyed(tr.keys, t, 'v', 0.7);
    const bump = prev && prev.v !== last.v ? 1 + 0.08 * (1 - seg(t, last.t, last.t + 0.35)) : 1;
    const sec = tr.secondary;
    const cw = (sec ? 620 : 380) * U, ch = 150 * U;
    const cx = W / 2, cy = H > W ? H * 0.9 : H * 0.9;
    const big = (H > W ? 1.3 : 1) * bump;
    g.save();
    g.translate(cx, cy); g.scale(big, big);
    g.fillStyle = 'rgba(0,0,0,0.35)'; g.beginPath(); P.rr(g, -cw / 2 + 6 * U, -ch / 2 + 10 * U, cw, ch, 26 * U); g.fill();
    g.fillStyle = 'rgba(18,14,26,0.92)'; g.beginPath(); P.rr(g, -cw / 2, -ch / 2, cw, ch, 26 * U); g.fill();
    g.lineWidth = 4 * U; g.strokeStyle = C.focus; g.stroke();
    const cell = (x0, w0, label, val, max, start, color) => {
      const pad = 26 * U;
      g.textAlign = 'left'; g.textBaseline = 'alphabetic';
      g.font = P.font(26 * U, 900); g.fillStyle = 'rgba(255,255,255,0.72)';
      g.fillText(String(label || '').toUpperCase(), x0 + pad, -ch / 2 + 40 * U, w0 - pad * 2);
      const num = fmtNum(val);
      let size = 56 * U;
      g.font = P.font(size, 900);
      const tail = ` / ${fmtNum(max)}`;
      const nw = g.measureText(num).width;
      g.font = P.font(30 * U, 800);
      const tw = g.measureText(tail).width;
      if (nw + tw > w0 - pad * 2) size *= (w0 - pad * 2) / (nw + tw);
      g.font = P.font(size, 900); g.fillStyle = '#ffffff';
      const yb = ch / 2 - 36 * U;
      g.fillText(num, x0 + pad, yb);
      const nw2 = g.measureText(num).width;
      g.font = P.font(30 * U * (size / (56 * U)), 800); g.fillStyle = 'rgba(255,255,255,0.6)';
      g.fillText(tail, x0 + pad + nw2, yb);
      const bw = w0 - pad * 2, by = ch / 2 - 22 * U;
      g.fillStyle = 'rgba(255,255,255,0.14)'; g.beginPath(); P.rr(g, x0 + pad, by, bw, 10 * U, 5 * U); g.fill();
      g.fillStyle = color; g.beginPath(); P.rr(g, x0 + pad, by, Math.max(10 * U, bw * clamp((val - start) / Math.max(1e-6, max - start))), 10 * U, 5 * U); g.fill();
    };
    const half = sec ? cw * 0.52 : cw;
    cell(-cw / 2, half, tr.label, v, tr.max, tr.start, C.focus);
    if (sec) {
      g.fillStyle = 'rgba(255,255,255,0.15)'; g.fillRect(-cw / 2 + half, -ch / 2 + 22 * U, 2 * U, ch - 44 * U);
      cell(-cw / 2 + half, cw - half, sec.label, keyed(tr.keys, t, 'v2', 0.7), sec.max, sec.start, C.scan);
    }
    g.restore();
  }

  // ---- captions ----
  function words(cap) {
    return cap.words.map((w) => ({ text: w.w.toUpperCase(), k: !!w.k }));
  }
  function strip(s) { return s.replace(/[.,;:。、]+$/, ''); }

  function captionBlock(g, tokens, size, maxW) {
    g.font = P.font(size, 900);
    const sp = g.measureText(' ').width;
    const lines = [[]]; let lw = 0;
    for (const tk of tokens) {
      const w = g.measureText(tk.text).width;
      if (lw && lw + sp + w > maxW) { lines.push([]); lw = 0; }
      lines[lines.length - 1].push({ ...tk, w });
      lw += (lw ? sp : 0) + w;
    }
    const widths = lines.map((l) => l.reduce((s, t) => s + t.w, 0) + sp * (l.length - 1));
    return { lines, widths, sp, widest: Math.max(...widths) };
  }

  function drawBlock(g, tokens, x, y, size, maxW, color, key) {
    let B = captionBlock(g, tokens, size, maxW);
    if (B.widest > maxW) { size *= maxW / B.widest; B = captionBlock(g, tokens, size, maxW); }
    const lh = size * 1.12;
    g.font = P.font(size, 900);
    g.textAlign = 'left'; g.textBaseline = 'middle'; g.lineJoin = 'round';
    B.lines.forEach((ln, i) => {
      let cx = x - B.widths[i] / 2;
      const cy = y + (i - (B.lines.length - 1) / 2) * lh;
      for (const tk of ln) {
        const col = tk.k ? key : color;
        g.fillStyle = 'rgba(0,0,0,0.4)'; g.fillText(tk.text, cx + size * 0.03, cy + size * 0.08);
        g.lineWidth = size * 0.24; g.strokeStyle = INK; g.strokeText(tk.text, cx, cy);
        g.lineWidth = size * 0.025; g.strokeStyle = col; g.strokeText(tk.text, cx, cy);
        g.fillStyle = col; g.fillText(tk.text, cx, cy);
        cx += tk.w + B.sp;
      }
    });
    return { h: B.lines.length * lh, size };
  }

  function measureH(g, tokens, size, maxW) {
    const B = captionBlock(g, tokens, size, maxW);
    const f = B.widest > maxW ? maxW / B.widest : 1;
    return B.lines.length * size * f * 1.12;
  }

  function clearY(film, y, h) {
    const H = film.height;
    const hits = (yy) => film.faces.filter((f) => Math.abs(f.y - yy) < f.r * 0.9 + h / 2 && Math.abs(f.x - film.width / 2) < film.width * 0.42).length;
    if (!hits(y)) return y;
    const lo = H * 0.08 + h / 2, hi = H * (film.compose.tracker ? 0.8 : 0.9) - h / 2;
    let best = y, score = hits(y);
    for (let d = 0.04; d <= 0.6; d += 0.04) {
      for (const c of [y - d * H, y + d * H]) {
        if (c < lo || c > hi) continue;
        const s = hits(c);
        if (s === 0) return c;
        if (s < score) { best = c; score = s; }
      }
    }
    return best;
  }

  // A soft dark band under captions in a busy cross-section.
  function backing(film, g, y, h) {
    if (film.compose.world !== 'section' || film.paneViews) return;
    const W = film.width, r = h * 0.95;
    const gr = g.createLinearGradient(0, y - r, 0, y + r);
    gr.addColorStop(0, 'rgba(12,10,16,0)'); gr.addColorStop(0.3, 'rgba(12,10,16,0.5)');
    gr.addColorStop(0.7, 'rgba(12,10,16,0.5)'); gr.addColorStop(1, 'rgba(12,10,16,0)');
    g.fillStyle = gr; g.fillRect(0, y - r, W, r * 2);
  }

  function captions(film, g, cap, t, shot) {
    const X = film.compose, W = film.width, H = film.height, U = unitOf(film);
    const style = X.captions, key = film.captionAccent;
    // Pane captions replace the shared caption while they are shown.
    if (film.paneViews && shot.panes && shot.panes.some((p) => p.caption)) return;
    const toks = words(cap);
    if (!toks.length) return;
    toks[toks.length - 1].text = strip(toks[toks.length - 1].text) || toks[toks.length - 1].text;
    const k = 0.86 + 0.14 * back(seg(t, cap.s, cap.s + 0.18));
    const maxW = W * 0.86;
    g.save();
    let y = H * film.captionY;
    if (film.paneViews && X.split === 'rows') y = H / 2;
    let total;
    const tall = H > W;
    if (style === 'punch') {
      const size = (tall ? 150 : 120) * U;
      const text = toks.map((q) => q.text).join(' ');
      const color = shot.role === 'turn' || shot.role === 'payoff' || (shot.beat % 2 === 0 && shot.role !== 'ending') ? key : '#ffffff';
      if (toks.length > 4) {
        total = measureH(g, toks, size * 0.7, maxW);
        y = clearY(film, y, total);
        g.translate(W / 2, y); g.scale(k, k);
        drawBlock(g, toks.map((q) => ({ ...q, k: false })), 0, 0, size * 0.7, maxW, color, key);
      } else {
        total = size * 1.1;
        y = shot.camera.framed ? y : clearY(film, y, total);
        heavy(g, text, W / 2, y, size, maxW, color, k, 0.26);
      }
    } else if (style === 'lead_in') {
      const sp = cap.split || 0;
      const lead = toks.slice(0, sp).map((q) => ({ ...q, k: false }));
      const big = toks.slice(sp).map((q) => ({ ...q, k: true }));
      const s1 = (tall ? 44 : 40) * U, s2 = (tall ? 120 : 100) * U;
      const h1 = lead.length ? measureH(g, lead, s1, maxW) : 0;
      const h2 = s2 * 1.12;
      total = h1 + h2 + 8 * U;
      y = clearY(film, y, total);
      backing(film, g, y, total);
      const top = y - total / 2;
      if (lead.length) drawBlock(g, lead, W / 2, top + h1 / 2, s1, maxW, '#ffffff', key);
      heavy(g, big.map((q) => q.text).join(' '), W / 2, top + h1 + 8 * U + h2 / 2, s2, maxW, key, k, 0.24);
    } else {
      const size = (tall ? 76 : 64) * U;
      total = measureH(g, toks, size, maxW);
      y = clearY(film, y, total);
      backing(film, g, y, total);
      g.translate(W / 2, y); g.scale(k, k);
      drawBlock(g, toks, 0, 0, size, maxW, '#ffffff', key);
    }
    g.restore();
  }

  // ---- cutaways ----
  function targetColor(film, id) {
    const c = film.castById[id], p = film.propsById[id];
    return c ? (c.kind === 'human' ? c.skin : c.shirt) : p ? p.color : film.compose.palette.secondary;
  }

  const STATE = { active: 1, idle: 0.45, strained: 0.2 };

  function cutaway(film, g, W, H, cut, t, state, pane) {
    const C = film.compose.palette;
    const u = seg(t, cut.t, cut.end);
    const dt = t - cut.t;
    const U = Math.min(W, H) / 1080;
    const raw = pane || targetColor(film, cut.target);
    const tone = pane || (P.luma(raw) > 0.7 || P.luma(raw) < 0.2 ? C.secondary : raw);
    const main = mix(tone, C.base, pane ? 0.25 : 0.15), soft = mix(tone, '#fff4e6', 0.45), deep = mix(tone, C.shade, 0.6);
    const hot = pane ? shade(pane, 0.25) : C.focus;
    const lvl = STATE[state] ?? 0.5;
    const strained = state === 'strained';
    const speed = 0.4 + lvl * 1.4;
    g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1;
    const bg = g.createRadialGradient(W / 2, H / 2, 10, W / 2, H / 2, Math.hypot(W, H) / 2);
    bg.addColorStop(0, mix(C.base, tone, 0.35)); bg.addColorStop(1, C.shade);
    g.fillStyle = bg; g.fillRect(0, 0, W, H);
    const z = 1.18 - 0.18 * out(seg(dt, 0, 0.35)) + 0.06 * u;
    g.save();
    g.translate(W / 2, H / 2); g.scale(z, z); g.translate(-W / 2, -H / 2);
    const ink = { ink: 5 * U, inkColor: INK };
    const anchors = [];
    const S = Math.min(W, H);
    // Each film and each return to a cutaway looks from a different angle.
    const V = ((film.seed || 0) % 997) + (cut.beat || 0) * 13;
    const step = (cut.step || 0) % 3;
    const flipX = (V % 2) === 1 && cut.kind !== 'flow';
    const bleeds = !['cells', 'gears', 'circuit', 'core'].includes(cut.kind);
    const mag = [1, 1.35, 1.6][step] * ((bleeds ? 1.25 : 0.95) + P.hash(V) * 0.15);
    const ox = step ? (step === 1 ? -0.12 : 0.12) * W : 0, oy = step ? (step === 1 ? -0.08 : 0.08) * H : 0;
    const tilt = cut.kind === 'fibers' || (cut.kind === 'flow' && H > W) ? (P.hash(V + 3) - 0.5) * 0.4 : (P.hash(V + 5) - 0.5) * 0.12;
    const view = (x, y) => {
      let dx = (x - W / 2) * (flipX ? -1 : 1) * mag - ox, dy = (y - H / 2) * mag - oy;
      const c = Math.cos(tilt), s = Math.sin(tilt);
      return [W / 2 + dx * c - dy * s, H / 2 + dx * s + dy * c];
    };
    g.save();
    g.translate(W / 2, H / 2); g.rotate(tilt); g.translate(-ox, -oy); g.scale((flipX ? -1 : 1) * mag, mag); g.translate(-W / 2, -H / 2);
    switch (cut.kind) {
      case 'cells': {
        const n = 16 + Math.round(lvl * 14);
        for (let i = 0; i < n; i++) {
          const a = P.hash(i * 3.1 + V), b = P.hash(i * 7.9 + 1 + V);
          const x = a * W + Math.sin(t * 0.8 + i) * 20 * U, y = H * 0.15 + b * H * 0.7 + Math.cos(t * 0.7 + i) * 16 * U;
          const r = (70 + 60 * P.hash(i) ) * U * (strained ? 0.7 : 1) * (1 + 0.06 * Math.sin(t * 3 * speed + i));
          P.ell(g, x, y, r * (strained ? 1.25 : 1), r * (strained ? 0.7 : 1), soft, ink);
          P.circ(g, x + r * 0.15, y, r * (strained ? 0.22 : 0.38), i % 3 ? main : hot, ink);
        }
        anchors.push([W * 0.3, H * 0.35], [W * 0.65, H * 0.5], [W * 0.4, H * 0.65]);
        break;
      }
      case 'gears': {
        const gear = (x, y, r, rot, col, n) => {
          g.save(); g.translate(x, y); g.rotate(rot);
          const pts = [];
          for (let i = 0; i < n; i++) {
            const a0 = (i / n) * Math.PI * 2, da = Math.PI / n;
            for (const [aa, rr] of [[0, 0.84], [0.3, 1], [0.9, 1], [1.2, 0.84]]) pts.push(Math.cos(a0 + da * aa) * r * rr, Math.sin(a0 + da * aa) * r * rr);
          }
          P.poly(g, pts, col, ink);
          P.circ(g, 0, 0, r * 0.5, shade(col, -0.25), ink);
          P.circ(g, 0, 0, r * 0.16, soft, ink);
          g.restore();
        };
        const r1 = S * 0.28, r2 = S * 0.19, r3 = S * 0.14;
        const jitter = strained ? Math.sin(t * 30) * 4 * U : 0;
        const x1 = W * (0.36 + P.hash(V) * 0.12), y1 = H * (0.44 + P.hash(V + 1) * 0.08);
        const rot = t * speed + (strained ? Math.sin(t * 8) * 0.03 : 0);
        gear(x1 + jitter, y1, r1, rot, main, 14);
        gear(x1 + (r1 + r2) * 0.8, y1 - (r1 + r2) * 0.48, r2, -rot * (r1 / r2), soft, 10);
        gear(x1 - (r1 + r3) * 0.55 + jitter, y1 + (r1 + r3) * 0.75, r3, -rot * (r1 / r3), hot, 8);
        anchors.push([x1, y1], [x1 + (r1 + r2) * 0.8, y1 - (r1 + r2) * 0.48], [x1 - (r1 + r3) * 0.55, y1 + (r1 + r3) * 0.75]);
        break;
      }
      case 'flow': {
        const vert = H > W;
        const L = vert ? H : W, D = vert ? W : H;
        g.save();
        if (vert) { g.translate(W, 0); g.rotate(Math.PI / 2); }
        const mid = D / 2, rad = D * (0.14 + 0.1 * lvl);
        const path = (off) => {
          for (let x = -40; x <= L + 40; x += 40) {
            const squeeze = strained ? Math.exp(-Math.pow((x - L / 2) / (L * 0.12), 2)) * 0.55 : 0;
            g.lineTo(x, mid + Math.sin(x / (L / 4)) * D * 0.06 + off * rad * (1 - squeeze));
          }
        };
        g.beginPath(); g.moveTo(-40, mid); path(-1);
        for (let x = L + 40; x >= -40; x -= 40) {
          const squeeze = strained ? Math.exp(-Math.pow((x - L / 2) / (L * 0.12), 2)) * 0.55 : 0;
          g.lineTo(x, mid + Math.sin(x / (L / 4)) * D * 0.06 + rad * (1 - squeeze));
        }
        g.closePath();
        g.fillStyle = deep; g.fill(); g.lineWidth = 22 * U; g.strokeStyle = main; g.stroke();
        const count = Math.round(8 + lvl * 20);
        for (let i = 0; i < count; i++) {
          const q = (P.hash(i * 1.3) + t * 0.18 * speed) % 1;
          if (strained && q > 0.45) continue;
          const x = q * L, off = (P.hash(i * 9.1) - 0.5) * rad * 1.2;
          P.ell(g, x, mid + Math.sin(x / (L / 4)) * D * 0.06 + off, 26 * U, 16 * U, i % 4 ? hot : soft, { ink: 3 * U, inkColor: INK });
        }
        g.restore();
        anchors.push(vert ? [W / 2, H * 0.35] : [W * 0.3, H / 2], [W / 2, H / 2], vert ? [W / 2 + rad, H * 0.62] : [W * 0.7, H / 2 + rad]);
        break;
      }
      case 'fibers': {
        const n = 5 + (V % 4);
        for (let i = 0; i < n; i++) {
          const y = H * (0.2 + 0.6 * (i / (n - 1)));
          const th = (H * 0.6 / n) * (0.45 + 0.5 * lvl);
          const sag = strained ? 30 * U : 0;
          g.beginPath(); g.moveTo(-40, y);
          g.quadraticCurveTo(W / 2, y + sag + Math.sin(t * 2 * speed + i) * 10 * U, W + 40, y);
          const body = pane ? mix(main, soft, i % 2 ? 0.1 : 0.35) : mix(C.focus, '#f2b8a8', i % 2 ? 0.2 : 0.4);
          g.lineCap = 'butt'; g.strokeStyle = INK; g.lineWidth = th + 8 * U; g.stroke();
          g.strokeStyle = body; g.lineWidth = th; g.stroke();
          g.setLineDash([8 * U, 30 * U]); g.strokeStyle = alpha(shade(body, -0.4), 0.35); g.lineWidth = th * 0.8; g.stroke(); g.setLineDash([]);
          g.strokeStyle = alpha('#ffffff', 0.18); g.lineWidth = th * 0.18; g.stroke();
          if (strained && i % 2) {
            const bx = W * (0.3 + 0.1 * i);
            P.poly(g, [bx - 20 * U, y - th, bx + 10 * U, y, bx - 10 * U, y, bx + 20 * U, y + th, bx + 50 * U, y + th, bx + 30 * U, y, bx + 50 * U, y, bx + 10 * U, y - th], C.shade, { ink: 0 });
          }
        }
        anchors.push([W * 0.5, H * 0.4], [W * 0.6, H * 0.5], [W * 0.35, H * 0.6]);
        break;
      }
      case 'circuit': {
        const nodes = [[0.2, 0.26], [0.5, 0.26], [0.8, 0.38], [0.5, 0.48], [0.22, 0.58], [0.75, 0.62], [0.5, 0.7]].map(([a, b], i) => [(a + (P.hash(V + i) - 0.5) * 0.1) * W, (b + (P.hash(V + i + 9) - 0.5) * 0.06) * H]);
        const edges = [[0, 1], [1, 2], [1, 3], [3, 4], [2, 5], [3, 6], [5, 6]];
        edges.forEach(([a, b], i) => {
          const [ax, ay] = nodes[a], [bx, by] = nodes[b];
          const pts = [ax, ay, bx, ay, bx, by];
          P.line(g, pts, INK, 22 * U);
          P.line(g, pts, strained && i % 2 ? shade(main, -0.4) : main, 12 * U);
          if (!(strained && i % 2)) {
            const q = (t * 0.7 * speed + i * 0.17) % 1, l1 = Math.abs(bx - ax), l2 = Math.abs(by - ay), d = q * (l1 + l2);
            const px = d < l1 ? lerp(ax, bx, d / (l1 || 1)) : bx, py = d < l1 ? ay : lerp(ay, by, (d - l1) / (l2 || 1));
            P.glow(g, px, py, 50 * U, hot, 0.7); P.disc(g, px, py, 10 * U, '#ffffff');
          }
        });
        nodes.forEach(([x, y], i) => P.rect(g, x - 46 * U, y - 46 * U, 92 * U, 92 * U, 16 * U, i % 3 ? soft : hot, ink));
        anchors.push(nodes[1], nodes[3], nodes[5]);
        break;
      }
      case 'core': {
        const cx = W / 2 + (P.hash(V) - 0.5) * W * 0.1, cy = H * (0.46 + P.hash(V + 2) * 0.08);
        for (let i = 3; i >= 0; i--) P.circ(g, cx, cy, S * (0.12 + i * 0.09), [main, soft, deep, mix(main, deep, 0.5)][i], ink);
        const r = S * (0.06 + 0.06 * lvl) * (1 + 0.08 * Math.sin(t * 4 * speed));
        P.glow(g, cx, cy, S * 0.4, hot, 0.4 * lvl + 0.1);
        P.circ(g, cx, cy, r, hot, ink);
        if (strained) for (let i = 0; i < 5; i++) { const a = i * 1.3; P.line(g, [cx + Math.cos(a) * S * 0.15, cy + Math.sin(a) * S * 0.15, cx + Math.cos(a + 0.2) * S * 0.28, cy + Math.sin(a + 0.2) * S * 0.28, cx + Math.cos(a) * S * 0.38, cy + Math.sin(a) * S * 0.38], INK, 6 * U); }
        for (let i = 0; i < 3; i++) { const a = t * speed + i * 2.1; P.disc(g, cx + Math.cos(a) * S * 0.26, cy + Math.sin(a) * S * 0.26, 12 * U, '#ffffff'); }
        anchors.push([cx, cy], [cx + S * 0.2, cy - S * 0.12], [cx - S * 0.28, cy + S * 0.22]);
        break;
      }
      default: {
        // layers
        const y0 = H * 0.3;
        const bands = [[y0, H * 0.1, soft], [y0 + H * 0.1, H * 0.3, main], [y0 + H * 0.4, H, deep]];
        for (const [by, bh, col] of bands) {
          g.beginPath(); g.moveTo(-60, by);
          for (let x = -60; x <= W + 60; x += 60) g.lineTo(x, by + Math.sin(x / (140 * U) + by) * 14 * U);
          g.lineTo(W + 60, by + bh + 40); g.lineTo(-60, by + bh + 40); g.closePath();
          g.fillStyle = col; g.fill(); g.lineWidth = 6 * U; g.strokeStyle = INK; g.stroke();
        }
        const vy = y0 + H * 0.28, vt = (18 + 46 * lvl) * U;
        g.beginPath(); g.moveTo(-60, vy);
        for (let x = -60; x <= W + 60; x += 50) g.lineTo(x, vy + Math.sin(x / (200 * U)) * 30 * U);
        g.lineCap = 'round'; g.strokeStyle = INK; g.lineWidth = vt + 8 * U; g.stroke(); g.strokeStyle = hot; g.lineWidth = vt; g.stroke();
        const cols = Math.max(3, Math.round(W / (220 * U)));
        for (let i = 0; i < cols; i++) {
          const x = (i + 0.5) * (W / cols);
          const lean = (strained ? 60 : 8) * U * Math.sin(t * speed * 1.5 + i) + (strained ? 50 * U : 0);
          const len = (30 + 50 * lvl) * U;
          const pts = [x, y0 + H * 0.2, x + lean * 0.2, y0, x + lean, y0 - len];
          P.line(g, pts, INK, 26 * U); P.line(g, pts, soft, 14 * U);
          P.circ(g, x, y0 + H * 0.2, (16 + 12 * lvl) * U, hot, ink);
        }
        for (let i = 0; i < 12; i++) P.circ(g, P.hash(i) * W, H * 0.78 + P.hash(i + 4) * H * 0.2, (20 + P.hash(i + 8) * 30) * U, soft, { ink: 3 * U, inkColor: INK });
        anchors.push([W * 0.2, y0 + H * 0.05], [W * 0.7, y0 + H * 0.2], [W * 0.35, vy]);
      }
    }
    g.restore();
    for (let i = 0; i < anchors.length; i++) anchors[i] = view(...anchors[i]);
    // Each named part lights up in turn as a working piece of the diagram.
    const marked = (cut.parts || []).length || 1;
    for (let i = 0; i < marked; i++) {
      const [ax, ay] = anchors[(i + step) % anchors.length];
      const on = out(seg(dt, 0.15 + i * 0.45, 0.45 + i * 0.45));
      if (on <= 0) continue;
      const current = Math.floor(dt / 0.9) % marked === i;
      const r = (current ? 70 : 40) * U * on;
      P.glow(g, ax, ay, r * 2, hot, current ? 0.7 : 0.3);
      g.strokeStyle = hot; g.lineWidth = 8 * U; g.beginPath(); g.arc(ax, ay, r * (1 + 0.1 * Math.sin(t * 6)), 0, Math.PI * 2); g.stroke();
    }
    g.restore();
    g.setTransform(1, 0, 0, 1, 0, 0);
    // Part labels in a consistent column.
    const parts = cut.parts || [];
    const labY = H * (pane ? 0.24 : cut.title ? 0.3 : 0.24);
    parts.forEach((p, i) => {
      const k = out(seg(dt, 0.2 + i * 0.25, 0.45 + i * 0.25));
      if (k <= 0) return;
      const [rx, ry] = anchors[(i + step) % anchors.length];
      const ax = clamp(W / 2 + (rx - W / 2) * z, 20 * U, W - 20 * U), ay = clamp(H / 2 + (ry - H / 2) * z, 20 * U, H - 20 * U);
      const left = i % 2 === 0;
      const size = (pane ? 44 : 38) * U;
      g.font = P.font(size, 900);
      const text = p.toUpperCase();
      const w = g.measureText(text).width + size, h = size * 1.5;
      const lx = left ? 40 * U + w / 2 : W - 40 * U - w / 2;
      const ly = clamp(ay, labY, H * (pane ? 0.72 : 0.64));
      g.save(); g.globalAlpha = k;
      P.line(g, [lx, ly, ax, ay], INK, 8 * U); P.line(g, [lx, ly, ax, ay], '#ffffff', 4 * U);
      P.disc(g, ax, ay, 10 * U, INK); P.disc(g, ax, ay, 6 * U, '#ffffff');
      g.fillStyle = 'rgba(16,12,24,0.88)'; g.beginPath(); P.rr(g, lx - w / 2, ly - h / 2, w, h, h / 2); g.fill();
      g.fillStyle = '#ffffff'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(text, lx, ly + size * 0.04);
      g.restore();
    });
    if (cut.title && !pane) {
      const punch = film.compose.captions === 'punch' && film.captions.length;
      const title = cut.title.toUpperCase(), size = 44 * U;
      g.font = P.font(size, 900);
      const tw = Math.min(g.measureText(title).width, W * 0.7) + size * 1.2, th = size * 1.6, ty = H * (punch ? 0.215 : 0.1);
      g.fillStyle = 'rgba(16,12,24,0.85)'; g.beginPath(); P.rr(g, W / 2 - tw / 2, ty - th / 2, tw, th, th / 2); g.fill();
      g.fillStyle = '#ffffff'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(title, W / 2, ty, W * 0.7);
    }
  }

  function inset(film, g, cut, t) {
    if (!cut.inset || !film.actors[cut.inset]) return;
    const W = film.width, H = film.height, U = unitOf(film);
    const C = film.compose.palette;
    const k = back(seg(t, cut.t + 0.15, cut.t + 0.45));
    if (k <= 0.01) return;
    const r = 130 * U;
    const tall = H > W;
    const x = W - r - 40 * U;
    const y = H * (tall ? (film.compose.tracker ? 0.6 : 0.62) : 0.56);
    g.save();
    g.translate(x, y); g.scale(k, k);
    g.fillStyle = 'rgba(0,0,0,0.4)'; g.beginPath(); g.arc(6 * U, 10 * U, r, 0, 7); g.fill();
    g.save();
    g.beginPath(); g.arc(0, 0, r, 0, 7); g.clip();
    const bg = g.createLinearGradient(0, -r, 0, r);
    bg.addColorStop(0, shade(C.base, 0.2)); bg.addColorStop(1, C.base);
    g.fillStyle = bg; g.fillRect(-r, -r, r * 2, r * 2);
    const st = P.film.evalActor(film, cut.inset, t);
    actorState(film, cut.inset, st, t);
    const spec = film.castById[cut.inset];
    const h = P.characters.height(spec);
    const s = (r * 1.6) / h;
    // The inset shows the subject standing; keep the moment but face forward.
    P.characters.draw(g, spec, 0, r * 0.82, s * (st.grow || 1), { ...st, walk: false, held: null });
    g.restore();
    g.lineWidth = 12 * U; g.strokeStyle = C.focus; g.beginPath(); g.arc(0, 0, r, 0, 7); g.stroke();
    g.lineWidth = 4 * U; g.strokeStyle = INK; g.beginPath(); g.arc(0, 0, r + 6 * U, 0, 7); g.stroke();
    g.restore();
  }

  P.compose = { prepare, frame, actorState, propState, windowLight, backLight, frontLight, grade, focus, extendLayer, world, faces, tags, hud, captions };
})(typeof window !== 'undefined' ? window : globalThis);
