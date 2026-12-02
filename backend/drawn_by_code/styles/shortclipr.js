/* ShortClipr deterministic 2D motion-graphics toolkit, visualography engine, and transition helpers. */
(() => {
'use strict';
if (window.ShortcliprStyles) return;

const palettes = {
    'paper-cutout': {
        bg: '#f2ead8', bg2: '#e4d6bb', ink: '#2c2722', paper: '#fff8e9',
        primary: '#547f77', shadow: 'rgba(45,35,25,.24)', accent: '#d86b45', secondary: '#547f77', highlight: '#fffdf7',
    },
    risograph: {
        bg: '#f4ecd9', bg2: '#e7dcc2', ink: '#25223b', paper: '#fff9e9',
        primary: '#287f83', shadow: 'rgba(30,25,40,.20)', accent: '#ef5b45', secondary: '#287f83', highlight: '#fffdf5',
    },
    comic: {
        bg: '#fff3d6', bg2: '#f5dfad', ink: '#171717', paper: '#fffdf5',
        primary: '#2474bd', shadow: 'rgba(0,0,0,.24)', accent: '#e84437', secondary: '#2474bd', highlight: '#ffffff',
    },
    '70s-poster': {
        bg: '#f0dfbd', bg2: '#dec598', ink: '#3d3028', paper: '#fff0d2',
        primary: '#4d6f64', shadow: 'rgba(55,35,20,.24)', accent: '#c85a36', secondary: '#4d6f64', highlight: '#fff7e4',
    },
    engraving: {
        bg: '#f1eadb', bg2: '#e2d7c2', ink: '#2a2722', paper: '#faf5e9',
        primary: '#5c6854', shadow: 'rgba(30,25,20,.18)', accent: '#8b4937', secondary: '#5c6854', highlight: '#fffdf8',
    },
    blueprint: {
        bg: '#0e2845', bg2: '#163c66', ink: '#f1f4e8', paper: '#1a4572',
        primary: '#78c9d0', shadow: 'rgba(4,12,24,.36)', accent: '#f2c86a', secondary: '#78c9d0', highlight: '#ffffff',
    },
    line: {
        bg: '#f8f7f1', bg2: '#ece9de', ink: '#202628', paper: '#ffffff',
        primary: '#557d79', shadow: 'rgba(0,0,0,.14)', accent: '#d56b4b', secondary: '#557d79', highlight: '#ffffff',
    },
    'pixel-art': {
        bg: '#162030', bg2: '#22334a', ink: '#f2f0d5', paper: '#283c54',
        primary: '#69c5a6', shadow: 'rgba(0,0,0,.38)', accent: '#f2b84b', secondary: '#69c5a6', highlight: '#ffffff',
    },
    'cinematic-editorial': {
        bg: '#0d1526', bg2: '#1a2947', ink: '#f8fafc', paper: '#f5efe2',
        primary: '#38bdf8', shadow: 'rgba(6,10,20,.38)', accent: '#ff5c4d', secondary: '#fbbf24', highlight: '#fff8eb',
    },
    'isometric-technical': {
        bg: '#e6ecf0', bg2: '#d2dde4', ink: '#223342', paper: '#f9fbfa',
        primary: '#44848c', shadow: 'rgba(20,38,50,.22)', accent: '#e17b42', secondary: '#44848c', highlight: '#ffffff',
    },
    'layered-paper': {
        bg: '#efe5d3', bg2: '#dfd0b6', ink: '#3b322a', paper: '#fff8e9',
        primary: '#6b8c81', shadow: 'rgba(54,38,24,.26)', accent: '#d36f50', secondary: '#6b8c81', highlight: '#fffdf7',
    },
};

let customPalette = null;
let customMood = null;

function setCustomPalette(p, mood = null) {
    if (p && typeof p === 'object') {
        customPalette = {};
        for (const key of ['bg', 'bg2', 'ink', 'paper', 'primary', 'accent', 'secondary', 'shadow', 'highlight']) {
            if (typeof p[key] === 'string' && p[key].trim()) {
                customPalette[key] = p[key].trim();
            }
        }
    }
    if (typeof mood === 'string' && mood) {
        customMood = mood;
    }
    return customPalette;
}

const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const ease = (v) => { v = clamp(v); return v * v * (3 - 2 * v); };
const pixelSnap = (v, size = 1) => Math.round(v / Math.max(1, size)) * Math.max(1, size);
const isCtx = (g) => Boolean(g && typeof g.save === 'function');

function palette(id) {
    if (id && typeof id === 'object') return { ...palettes['cinematic-editorial'], ...id };
    if (customPalette) return { ...(palettes[id] || palettes['cinematic-editorial']), ...customPalette };
    return palettes[id] || palettes['cinematic-editorial'];
}

/* Cached deterministic subtle film/paper grain tile so 30fps renders stay fast. */
let grainCanvas = null;
function getGrainTile() {
    if (grainCanvas) return grainCanvas;
    const c = document.createElement('canvas');
    c.width = 160;
    c.height = 160;
    const ctx = c.getContext('2d');
    const img = ctx.createImageData(160, 160);
    const rand = typeof Motion !== 'undefined' && Motion.rng ? Motion.rng('shortclipr-grain-v1') : () => 0.5;
    for (let i = 0; i < img.data.length; i += 4) {
        const v = Math.floor(rand() * 255);
        img.data[i] = v;
        img.data[i + 1] = v;
        img.data[i + 2] = v;
        img.data[i + 3] = 20;
    }
    ctx.putImageData(img, 0, 0);
    grainCanvas = c;
    return c;
}

/* Rich multi-stop studio backdrop with mood-aware ambient lighting. */
function backdrop(g, id, env, t = 0, mood = null) {
    const p = palette(id);
    if (!isCtx(g) || !env) return p;
    const activeMood = mood || customMood || '';
    g.save();
    const grad = g.createLinearGradient(0, -env.H * 0.25, 0, env.H * 1.25);
    grad.addColorStop(0, p.bg);
    grad.addColorStop(1, p.bg2 || p.bg);
    g.fillStyle = grad;
    g.fillRect(-env.W * 0.5, -env.H * 0.5, env.W * 2, env.H * 2);

    // Subtle moving atmospheric light pool
    const lx = env.W * (0.5 + Math.sin(t * 0.25) * 0.08);
    const ly = env.H * (0.32 + Math.cos(t * 0.2) * 0.05);
    const r = Math.max(env.W, env.H) * 0.68;
    const glowGrad = g.createRadialGradient(lx, ly, 0, lx, ly, r);
    const isDark = id === 'blueprint' || id === 'pixel-art' || id === 'cinematic-editorial'
        || activeMood === 'dramatic_rim_glow' || activeMood === 'neon_bloom' || activeMood === 'moody_volumetric';
    if (activeMood === 'neon_bloom') {
        glowGrad.addColorStop(0, 'rgba(120,210,255,0.14)');
    } else if (activeMood === 'warm_sunlit_shadows') {
        glowGrad.addColorStop(0, 'rgba(255,220,150,0.26)');
    } else {
        glowGrad.addColorStop(0, isDark ? 'rgba(255,245,220,0.10)' : 'rgba(255,255,255,0.28)');
    }
    glowGrad.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = glowGrad;
    g.fillRect(-env.W * 0.5, -env.H * 0.5, env.W * 2, env.H * 2);

    if (id === 'blueprint' || activeMood === 'technical_clean') {
        g.strokeStyle = isDark ? 'rgba(210,235,245,.09)' : 'rgba(30,55,75,.06)';
        g.lineWidth = 1;
        for (let x = 0; x <= env.W; x += 40) {
            g.beginPath(); g.moveTo(x, 0); g.lineTo(x, env.H); g.stroke();
        }
        for (let y = 0; y <= env.H; y += 40) {
            g.beginPath(); g.moveTo(0, y); g.lineTo(env.W, y); g.stroke();
        }
    }
    g.restore();
    return p;
}

/* Backward-compatible paperBackground alias backed by rich backdrop(). */
function paperBackground(g, id, env) {
    return backdrop(g, id, env, 0);
}

function paperShadow(g, x, y, blur = 12, color = 'rgba(30,20,10,.18)') {
    if (!isCtx(g)) return;
    g.shadowColor = color;
    g.shadowBlur = Number.isFinite(blur) ? Math.max(0, blur) : 12;
    g.shadowOffsetX = Number.isFinite(x) ? x * 0.0 : 0;
    g.shadowOffsetY = (Number.isFinite(blur) ? Math.max(0, blur) : 12) * 0.45;
}

function halftone(g, x, y, w, h, spacing = 12, color = 'rgba(20,20,20,.18)') {
    if (!isCtx(g) || !(w > 0) || !(h > 0)) return;
    const step = Math.max(4, spacing);
    g.save();
    g.fillStyle = color;
    for (let yy = y; yy < y + h; yy += step) {
        for (let xx = x; xx < x + w; xx += step) {
            g.beginPath();
            g.arc(xx, yy, Math.max(0.7, step * 0.075), 0, Math.PI * 2);
            g.fill();
        }
    }
    g.restore();
}

function camera(g, env, o = {}) {
    if (!isCtx(g) || !env) return;
    const W = Math.max(1, Number(env.W) || 900);
    const H = Math.max(1, Number(env.H) || 1600);
    const rotation = Number(o.rotation) || 0;
    const absRot = Math.abs(rotation);
    const aspectMax = Math.max(W / H, H / W);
    const minRotZoom = absRot > 0.001 ? (Math.cos(absRot) + Math.sin(absRot) * aspectMax) * 1.03 : 1;
    const rawCx = Number.isFinite(o.cx) ? o.cx : W / 2;
    const rawCy = Number.isFinite(o.cy) ? o.cy : H / 2;
    const requestedZoom = Math.max(1, Number(o.zoom) || 1, minRotZoom);
    // When zoom ~= 1, keep a ±18% auto-zoom-for-pan cushion; when zooming in, allow
    // full panning anywhere inside the safe zoom bounds (up to 6x for macro close-ups).
    let panX = rawCx - W / 2;
    let panY = rawCy - H / 2;
    let minPanZoom = 1;
    if (requestedZoom <= 1.01) {
        panX = clamp(panX, -W * 0.18, W * 0.18);
        panY = clamp(panY, -H * 0.18, H * 0.18);
        minPanZoom = 1 / Math.max(0.55, 1 - 2 * Math.max(Math.abs(panX) / W, Math.abs(panY) / H));
    }
    const zoom = clamp(Math.max(requestedZoom, minPanZoom), 1, 6);
    const maxPanX = Math.max(0, (W / 2) * (1 - minRotZoom / zoom));
    const maxPanY = Math.max(0, (H / 2) * (1 - minRotZoom / zoom));
    const cx = clamp(W / 2 + panX, W / 2 - maxPanX, W / 2 + maxPanX);
    const cy = clamp(H / 2 + panY, H / 2 - maxPanY, H / 2 + maxPanY);
    g.translate(W / 2, H / 2);
    g.rotate(rotation);
    g.scale(zoom, zoom);
    g.translate(-cx, -cy);
}

/* Smooth camera rig with optional deterministic impact shake. */
function cameraRig(g, env, o = {}) {
    camera(g, env, o);
    if (o.shake && o.shake > 0 && typeof Motion !== 'undefined' && Motion.shake) {
        Motion.shake(g, o.shake, Number(o.t) || 0);
    }
}

/* True multi-plane parallax camera with depth-scaled movement & optional depth-of-field blur. */
function parallaxLayers(g, env, camState = {}, layers = []) {
    if (!isCtx(g) || !env || !Array.isArray(layers)) return;
    const W = Math.max(1, Number(env.W) || 900);
    const H = Math.max(1, Number(env.H) || 1600);
    const cx = Number.isFinite(camState.cx) ? camState.cx : W / 2;
    const cy = Number.isFinite(camState.cy) ? camState.cy : H / 2;
    const zoom = clamp(Math.max(1, Number(camState.zoom) || 1), 1, 6);
    const rot = Number(camState.rotation) || 0;
    const dx = cx - W / 2;
    const dy = cy - H / 2;
    const aspectMax = Math.max(W / H, H / W);

    for (let i = 0; i < layers.length; i++) {
        const layer = layers[i];
        if (!layer || typeof layer.draw !== 'function') continue;
        const depth = Number.isFinite(layer.depth) ? layer.depth : 1.0;
        const layerRot = rot * depth;
        const absRot = Math.abs(layerRot);
        const minRotZoom = absRot > 0.001 ? (Math.cos(absRot) + Math.sin(absRot) * aspectMax) * 1.03 : 1;
        const baseLayerZoom = Math.max(1, 1 + (zoom - 1) * depth, minRotZoom);
        let layerPanX = dx * depth;
        let layerPanY = dy * depth;
        let minPanZoom = 1;
        if (baseLayerZoom <= 1.01) {
            layerPanX = clamp(layerPanX, -W * 0.18, W * 0.18);
            layerPanY = clamp(layerPanY, -H * 0.18, H * 0.18);
            minPanZoom = 1 / Math.max(0.55, 1 - 2 * Math.max(Math.abs(layerPanX) / W, Math.abs(layerPanY) / H));
        }
        const layerZoom = clamp(Math.max(baseLayerZoom, minPanZoom), 1, 6);
        const maxPanX = Math.max(0, (W / 2) * (1 - minRotZoom / layerZoom));
        const maxPanY = Math.max(0, (H / 2) * (1 - minRotZoom / layerZoom));
        const lx = clamp(W / 2 + layerPanX, W / 2 - maxPanX, W / 2 + maxPanX);
        const ly = clamp(H / 2 + layerPanY, H / 2 - maxPanY, H / 2 + maxPanY);
        g.save();
        if (layer.blur && layer.blur > 0) {
            g.filter = `blur(${Number(layer.blur)}px)`;
        }
        if (Number.isFinite(layer.alpha)) {
            g.globalAlpha *= clamp(layer.alpha, 0, 1);
        }
        g.translate(W / 2, H / 2);
        g.rotate(layerRot);
        g.scale(layerZoom, layerZoom);
        g.translate(-lx, -ly);
        layer.draw(g);
        g.restore();
    }
}

/* Studio-grade damped harmonic spring (0 -> 1 with crisp settle). */
function spring(t, start = 0, stiffness = 180, damping = 14) {
    const dt = t - start;
    if (dt <= 0) return 0;
    const omega = Math.sqrt(Math.max(1, stiffness));
    const zeta = clamp(damping / (2 * omega), 0.15, 1.5);
    if (zeta < 1) {
        const wd = omega * Math.sqrt(1 - zeta * zeta);
        const val = 1 - Math.exp(-zeta * omega * dt) * (Math.cos(wd * dt) + (zeta * omega / wd) * Math.sin(wd * dt));
        return Math.abs(1 - val) < 0.001 && dt > 0.8 ? 1 : val;
    }
    return 1 - Math.exp(-omega * dt) * (1 + omega * dt);
}

/* Staggered 0..1 progress for item `index` (prevents simultaneous t=0 pop-ins). */
function stagger(t, index = 0, step = 0.09, start = 0, duration = 0.45, easeFn = null) {
    const itemStart = start + Math.max(0, Number(index) || 0) * Math.max(0, Number(step) || 0.09);
    const dur = Math.max(0.05, Number(duration) || 0.45);
    const u = clamp((t - itemStart) / dur, 0, 1);
    if (typeof easeFn === 'function') return easeFn(u);
    // Default cubic-out with mild overshoot
    const c1 = 1.35, c3 = c1 + 1;
    return 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2);
}

/* Disney anticipation curve: winds back slightly (-pull) before springing to 1.0. */
function anticipation(t, start = 0, duration = 0.55, pull = 0.14) {
    const dur = Math.max(0.08, Number(duration) || 0.55);
    const u = clamp((t - start) / dur, 0, 1);
    if (u <= 0) return 0;
    if (u >= 1) return 1;
    if (u < 0.28) {
        const p = u / 0.28;
        return -pull * Math.sin(p * Math.PI);
    }
    const p = (u - 0.28) / 0.72;
    const c1 = 1.45, c3 = c1 + 1;
    return 1 + c3 * Math.pow(p - 1, 3) + c1 * Math.pow(p - 1, 2);
}

/* Posterize time to a target frame rate (e.g. 12fps for tactile stop-motion/comic feel). */
function posterize(t, fps = 12) {
    const rate = Math.max(1, Number(fps) || 12);
    return Math.floor((Number(t) || 0) * rate) / rate;
}

/* Volume-preserving squash & stretch transform around contact point (x, y). */
function squash(g, x, y, amount = 0) {
    if (!isCtx(g)) return;
    const a = clamp(Number(amount) || 0, -0.55, 0.75);
    const sx = 1 + a;
    const sy = 1 / Math.max(0.35, sx);
    g.translate(x, y);
    g.scale(sx, sy);
    g.translate(-x, -y);
}

/* Analytical 2-Bone Inverse Kinematics solver (Law of Cosines) for limbs/joints.
   Returns joint { jx, jy, x1, y1 }, end { ex, ey, x2, y2 }, and angles { a1, a2 }. */
function solveIK(x0, y0, tx, ty, L1 = 60, L2 = 60, bendDir = 1) {
    const len1 = Math.max(1, Number(L1) || 60);
    const len2 = Math.max(1, Number(L2) || 60);
    const dx = tx - x0;
    const dy = ty - y0;
    const dist = Math.hypot(dx, dy) || 0.0001;
    const maxReach = (len1 + len2) * 0.9999;
    const minReach = Math.abs(len1 - len2) + 0.0001;
    const clampedDist = clamp(dist, minReach, maxReach);
    const ex = x0 + (dx / dist) * clampedDist;
    const ey = y0 + (dy / dist) * clampedDist;

    const baseAngle = Math.atan2(ey - y0, ex - x0);
    const cosAngle1 = clamp(
        (clampedDist * clampedDist + len1 * len1 - len2 * len2) / (2 * clampedDist * len1),
        -1, 1
    );
    const angle1 = Math.acos(cosAngle1);
    const dir = bendDir >= 0 ? 1 : -1;
    const a1 = baseAngle + angle1 * dir;
    const jx = x0 + Math.cos(a1) * len1;
    const jy = y0 + Math.sin(a1) * len1;
    const a2 = Math.atan2(ey - jy, ex - jx);
    return { jx, jy, x1: jx, y1: jy, ex, ey, x2: ex, y2: ey, a1, a2 };
}

/* Smooth rounded-cap 2-bone IK limb (with optional dark outline & hand/boot tip).
   Front-facing arms: screen-left arm uses bendDir=+1 (outward left), screen-right uses bendDir=-1 (outward right).
   Side-profile (facing=1|-1): arms bend backward (bendDir=-facing), knees bend forward (bendDir=facing). */
function drawLimb(g, x0, y0, tx, ty, L1 = 60, L2 = 60, opts = {}) {
    let targetX = tx;
    let bendDir = opts.bendDir !== undefined ? (Number(opts.bendDir) >= 0 ? 1 : -1) : 1;
    if (opts.view === 'front' && (opts.side === 'left' || opts.side === 'right')) {
        if (opts.bendDir === undefined) bendDir = opts.side === 'left' ? 1 : -1;
        if (!opts.allowCross) {
            targetX = opts.side === 'left' ? Math.min(tx, x0 + 6) : Math.max(tx, x0 - 6);
        }
    }
    const ik = solveIK(x0, y0, targetX, ty, L1, L2, bendDir);
    if (!isCtx(g)) return ik;
    const w1 = Math.max(2, Number(opts.w1) || 20);
    const w2 = Math.max(2, Number(opts.w2) || w1 * 0.82);
    const color = opts.color || '#3b82f6';
    const sleeveColor = opts.sleeveColor || color;
    const outline = opts.outline || null;
    const ow = Number.isFinite(opts.outlineWidth) ? opts.outlineWidth : 4;

    g.save();
    g.lineCap = 'round';
    g.lineJoin = 'round';
    if (outline) {
        g.strokeStyle = outline;
        g.lineWidth = w1 + ow * 2;
        g.beginPath(); g.moveTo(x0, y0); g.lineTo(ik.jx, ik.jy); g.stroke();
        g.lineWidth = w2 + ow * 2;
        g.beginPath(); g.moveTo(ik.jx, ik.jy); g.lineTo(ik.ex, ik.ey); g.stroke();
    }
    g.strokeStyle = sleeveColor;
    g.lineWidth = w1;
    g.beginPath(); g.moveTo(x0, y0); g.lineTo(ik.jx, ik.jy); g.stroke();
    g.strokeStyle = color;
    g.lineWidth = w2;
    g.beginPath(); g.moveTo(ik.jx, ik.jy); g.lineTo(ik.ex, ik.ey); g.stroke();

    if (opts.tipColor) {
        const r = Math.max(2, Number(opts.tipR) || w2 * 0.68);
        g.fillStyle = opts.tipColor;
        g.beginPath();
        if (opts.isLeg) {
            g.ellipse(ik.ex + (opts.facing === -1 ? -4 : 4), ik.ey + 2, r * 1.35, r * 0.82, 0, 0, Math.PI * 2);
        } else {
            g.arc(ik.ex, ik.ey, r, 0, Math.PI * 2);
        }
        g.fill();
        if (outline) {
            g.strokeStyle = outline;
            g.lineWidth = Math.max(2, ow * 0.85);
            g.stroke();
        }
    }
    g.restore();
    return ik;
}

/* Stylized, non-stickman articulated 2D character rig (side/3-4 profile with 2-bone IK limbs).
   Origin (x, y) is the ground contact point between the feet. At scale=1, height is ~260 logical px.
   Returns world-space anchor points { head, rightHand, leftHand, shoulder, hip, ground, facing, scale }
   so custom character helpers can attach hats/gear/held props directly to the hands or head. */
function drawCharacterRig(g, x, y, opts = {}) {
    const scale = Number.isFinite(opts.scale) ? opts.scale : 1;
    const view = opts.view === 'front' || opts.view === 'back' ? opts.view : 'side';
    const facing = view === 'side' ? (opts.facing === -1 ? -1 : 1) : 1;
    const toWorld = (lx, ly) => ({ x: (Number(x) || 0) + facing * scale * lx, y: (Number(y) || 0) + scale * ly });
    if (!isCtx(g)) {
        return {
            head: toWorld(0, -196), rightHand: toWorld(48, -120), leftHand: toWorld(-32, -120),
            shoulder: toWorld(0, -174), hip: toWorld(0, -98), ground: { x: Number(x) || 0, y: Number(y) || 0 },
            facing, view, scale,
        };
    }
    const pose = String(opts.pose || 'idle');
    const expression = String(opts.expression || 'determined');
    const t = Number(opts.t) || 0;
    const speed = Number(opts.speed) || 5.2;
    const skin = opts.skin || '#f2c6a0';
    const coat = opts.coat || '#d86b45';
    const pants = opts.pants || '#2e3a46';
    const hair = opts.hair || '#231f20';
    const accent = opts.accent || '#f2b84b';
    const boot = opts.boot || '#1c1f24';

    const phase = t * speed;
    const isSeated = pose === 'sit';
    const isMoving = !isSeated && (pose === 'walk' || pose === 'run' || pose === 'wade');
    const stride = pose === 'run' ? 46 : pose === 'walk' ? 32 : pose === 'wade' ? 24 : 0;
    const lift = pose === 'run' ? 28 : pose === 'walk' ? 18 : pose === 'wade' ? 22 : 0;
    const crouchDrop = pose === 'crouch' ? 24 : 0;
    const bob = isMoving ? Math.abs(Math.sin(phase)) * (pose === 'run' ? 11 : 6) : Math.sin(t * 2.4) * (isSeated ? 1.4 : 2.5);
    const defaultLean = view !== 'side'
        ? (isMoving ? Math.sin(phase) * 0.04 : Math.sin(t * 1.8) * 0.015)
        : (
            pose === 'push' ? 0.34
            : pose === 'pull' ? -0.26
            : pose === 'run' ? 0.22
            : pose === 'wade' ? 0.16
            : pose === 'crouch' ? 0.24
            : pose === 'sit' ? 0.14
            : pose === 'walk' ? 0.08
            : Math.sin(t * 1.8) * 0.025
        );
    const lean = Number.isFinite(opts.lean) ? opts.lean : defaultLean;
    const sway = Math.sin(t * 3.1) * 3.5;

    // Grounded foot targets in local space (y = 0 is floor).
    // Front/back views NEVER apply horizontal stride offsets across the centerline (no scissor-crossing).
    const lPhase = Math.sin(phase);
    const rPhase = Math.sin(phase + Math.PI);
    const hipHalf = view === 'side' ? 6 : 16;
    const lfX = view !== 'side'
        ? -hipHalf - (isMoving ? Math.max(0, Math.cos(phase)) * 3 : 2)
        : (isSeated ? 40 : isMoving ? lPhase * stride : (pose === 'push' ? -24 : pose === 'pull' ? 22 : -13));
    const lfY = isSeated ? -4 : isMoving ? -Math.max(0, Math.cos(phase)) * lift : 0;
    const rfX = view !== 'side'
        ? hipHalf + (isMoving ? Math.max(0, Math.cos(phase + Math.PI)) * 3 : 2)
        : (isSeated ? 54 : isMoving ? rPhase * stride : (pose === 'push' ? 20 : pose === 'pull' ? -20 : 14));
    const rfY = isSeated ? -4 : isMoving ? -Math.max(0, Math.cos(phase + Math.PI)) * lift : 0;

    const hipX = view === 'side' ? (isSeated ? -10 : 0) : (isMoving ? Math.sin(phase) * 3 : 0);
    const hipY = (isSeated ? -62 : -98) - bob + crouchDrop;
    const shoulderX = hipX + Math.sin(lean) * 76;
    const shoulderY = hipY - Math.cos(lean) * 76;
    const shHalf = view === 'side' ? 5 : 27;

    // Hand targets by pose & view (front/back keep arms on their own side unless pointing/celebrating)
    let lhX, lhY, rhX, rhY;
    if (view !== 'side') {
        const armSwingY = isMoving ? lPhase * (pose === 'run' ? 22 : 13) : Math.sin(t * 2.1) * 4;
        if (pose === 'celebrate') {
            lhX = shoulderX - shHalf - 16; lhY = shoulderY - 62 + Math.sin(t * 6) * 5;
            rhX = shoulderX + shHalf + 16; rhY = shoulderY - 62 + Math.cos(t * 6) * 5;
        } else if (pose === 'point' || pose === 'reach') {
            lhX = shoulderX - shHalf - 10; lhY = shoulderY + 52;
            rhX = shoulderX + shHalf + 34; rhY = shoulderY - 18 + Math.sin(t * 3) * 3;
        } else {
            lhX = shoulderX - shHalf - 10 - Math.abs(armSwingY) * 0.25; lhY = shoulderY + 54 - armSwingY;
            rhX = shoulderX + shHalf + 10 + Math.abs(armSwingY) * 0.25; rhY = shoulderY + 54 + armSwingY;
        }
    } else if (isSeated) {
        lhX = shoulderX + 54; lhY = shoulderY + 42 + Math.sin(t * 5) * 2;
        rhX = shoulderX + 64; rhY = shoulderY + 46 + Math.cos(t * 5) * 2;
    } else if (pose === 'push') {
        lhX = shoulderX + 68; lhY = shoulderY + 6 + Math.sin(t * 4) * 3;
        rhX = shoulderX + 76; rhY = shoulderY + 14 + Math.cos(t * 4) * 3;
    } else if (pose === 'pull') {
        lhX = shoulderX + 58; lhY = shoulderY + 18 + Math.sin(t * 4.5) * 3;
        rhX = shoulderX + 46; rhY = shoulderY + 24;
    } else if (pose === 'point' || pose === 'reach') {
        lhX = shoulderX - 18; lhY = shoulderY + 52;
        rhX = shoulderX + 78; rhY = shoulderY - 14 + Math.sin(t * 3) * 3;
    } else if (pose === 'hold') {
        lhX = shoulderX - 14; lhY = shoulderY + 48;
        rhX = shoulderX + 56; rhY = shoulderY - 8 + Math.sin(t * 2.6) * 2.5;
    } else if (pose === 'celebrate') {
        lhX = shoulderX - 42; lhY = shoulderY - 62 + Math.sin(t * 6) * 6;
        rhX = shoulderX + 48; rhY = shoulderY - 66 + Math.cos(t * 6) * 6;
    } else {
        const swing = isMoving ? lPhase * (pose === 'run' ? 42 : 26) : Math.sin(t * 2.1) * 5;
        lhX = shoulderX - swing; lhY = shoulderY + 56 - Math.abs(swing) * 0.18;
        rhX = shoulderX + swing; rhY = shoulderY + 56 - Math.abs(swing) * 0.18;
    }

    const lLegBend = view === 'side' ? 1 : 1;
    const rLegBend = view === 'side' ? 1 : -1;
    const lArmBend = view === 'side' ? -1 : 1;
    const rArmBend = view === 'side' ? -1 : -1;
    const lLeg = solveIK(hipX - hipHalf, hipY, lfX, lfY - 6, 52, 52, lLegBend);
    const rLeg = solveIK(hipX + hipHalf, hipY, rfX, rfY - 6, 52, 52, rLegBend);
    const lArm = solveIK(shoulderX - shHalf, shoulderY + 8, lhX, lhY, 38, 36, lArmBend);
    const rArm = solveIK(shoulderX + shHalf, shoulderY + 8, rhX, rhY, 38, 36, rArmBend);

    const drawRigLimb = (ctx, ax, ay, jx, jy, ex, ey, w1, w2, color, tipColor, tipR, isLeg = false) => {
        ctx.save();
        ctx.lineCap = 'round';
        ctx.lineJoin = 'round';
        ctx.strokeStyle = color;
        ctx.lineWidth = w1;
        ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(jx, jy); ctx.stroke();
        ctx.lineWidth = w2;
        ctx.beginPath(); ctx.moveTo(jx, jy); ctx.lineTo(ex, ey); ctx.stroke();
        if (tipColor) {
            ctx.fillStyle = tipColor;
            ctx.beginPath();
            if (isLeg) {
                const toeDx = view === 'side' ? 4 : 0;
                ctx.ellipse(ex + toeDx, ey + 2, view === 'side' ? tipR * 1.25 : tipR * 1.05, tipR * 0.78, 0, 0, Math.PI * 2);
            } else {
                ctx.arc(ex, ey, tipR, 0, Math.PI * 2);
            }
            ctx.fill();
        }
        ctx.restore();
    };

    g.save();
    g.translate(x, y);
    g.scale(facing * scale, scale);

    // Ground contact shadow
    g.fillStyle = 'rgba(15,20,28,0.26)';
    g.beginPath(); g.ellipse(0, 4, 46, 11, 0, 0, Math.PI * 2); g.fill();

    // Back-layer limbs (side: far arm & leg; front/back: both legs behind torso)
    if (view === 'side') {
        g.save(); g.globalAlpha = 0.86;
        drawRigLimb(g, shoulderX - shHalf, shoulderY + 8, lArm.jx, lArm.jy, lArm.ex, lArm.ey, 15, 12, coat, skin, 8, false);
        drawRigLimb(g, hipX - hipHalf, hipY, lLeg.jx, lLeg.jy, lLeg.ex, lLeg.ey, 19, 15, pants, boot, 9, true);
        g.restore();
        drawRigLimb(g, hipX + hipHalf, hipY, rLeg.jx, rLeg.jy, rLeg.ex, rLeg.ey, 20, 16, pants, boot, 10, true);
    } else {
        drawRigLimb(g, hipX - hipHalf, hipY, lLeg.jx, lLeg.jy, lLeg.ex, lLeg.ey, 19, 15, pants, boot, 9, true);
        drawRigLimb(g, hipX + hipHalf, hipY, rLeg.jx, rLeg.jy, rLeg.ex, rLeg.ey, 19, 15, pants, boot, 9, true);
        if (view === 'back' && (pose === 'point' || pose === 'reach')) {
            drawRigLimb(g, shoulderX + shHalf, shoulderY + 8, rArm.jx, rArm.jy, rArm.ex, rArm.ey, 15, 12, coat, skin, 8, false);
        }
    }

    const headX = shoulderX + Math.sin(lean) * 28;
    const headY = shoulderY - Math.cos(lean) * 28 - 6;

    // Connected neck overlapping both torso collar and head base (never a floating gap)
    g.save();
    g.strokeStyle = skin;
    g.lineWidth = 14;
    g.lineCap = 'round';
    g.beginPath();
    g.moveTo(shoulderX, shoulderY + 8);
    g.lineTo(headX, headY + 14);
    g.stroke();
    g.restore();

    // Tapered stylized torso / coat with 3-value directional gradient & secondary hem sway
    g.save();
    g.translate(hipX, hipY);
    g.rotate(lean);
    const torsoGrad = g.createLinearGradient(-26, -86, 28, 12);
    torsoGrad.addColorStop(0, coat);
    torsoGrad.addColorStop(0.65, coat);
    torsoGrad.addColorStop(1, '#1d222b');
    shadedShape(g, (ctx) => {
        ctx.beginPath();
        ctx.moveTo(-23 + sway * 0.35, 8);
        ctx.quadraticCurveTo(-29, -40, -21, -80);
        ctx.quadraticCurveTo(0, -90, 22, -78);
        ctx.quadraticCurveTo(29, -36, 25 + sway * 0.45, 8);
        ctx.closePath();
    }, { fill: torsoGrad, shadowBlur: 12, shadowY: 5, highlight: 'rgba(255,255,255,0.30)', highlightWidth: 3 });
    // Belt + collar scarf/lapel accent with secondary motion
    g.fillStyle = accent;
    g.beginPath();
    if (g.roundRect) g.roundRect(-24, -9, 48, 9, 4);
    else g.rect(-24, -9, 48, 9);
    g.fill();
    if (view !== 'back') {
        g.beginPath();
        g.moveTo(-16, -77);
        g.quadraticCurveTo(2, -68, 18, -76);
        g.lineTo(14, -66);
        g.quadraticCurveTo(0, -61, -18 - sway * 0.6, -68);
        g.closePath();
        g.fill();
    }
    g.restore();

    // Head (side 3/4, front 2-eye, or back-of-head full hair)
    g.save();
    g.translate(headX, headY);
    g.rotate(lean * 0.45);
    if (view === 'back') {
        // Side ears visible from behind
        g.fillStyle = skin;
        g.beginPath(); g.arc(-25, 2, 5.5, 0, Math.PI * 2); g.fill();
        g.beginPath(); g.arc(25, 2, 5.5, 0, Math.PI * 2); g.fill();
        shadedShape(g, (ctx) => {
            ctx.beginPath(); ctx.arc(0, 0, 26, 0, Math.PI * 2);
        }, { fill: hair, shadowBlur: 10, shadowY: 4, highlight: 'rgba(255,255,255,0.18)' });
        // Nape skin arc at bottom of head
        g.fillStyle = skin;
        g.beginPath();
        g.arc(0, 4, 22, Math.PI * 0.18, Math.PI * 0.82);
        g.fill();
    } else if (view === 'front') {
        g.fillStyle = skin;
        g.beginPath(); g.arc(-25, 2, 5, 0, Math.PI * 2); g.fill();
        g.beginPath(); g.arc(25, 2, 5, 0, Math.PI * 2); g.fill();
        shadedShape(g, (ctx) => {
            ctx.beginPath(); ctx.arc(0, 0, 26, 0, Math.PI * 2);
        }, { fill: skin, shadowBlur: 10, shadowY: 4, highlight: 'rgba(255,255,255,0.34)' });
        g.fillStyle = hair;
        g.beginPath();
        g.arc(0, -4, 26, Math.PI * 0.92, Math.PI * 2.08);
        g.quadraticCurveTo(8, -14, 0, -10);
        g.quadraticCurveTo(-10, -14, -25, -4);
        g.closePath();
        g.fill();
        const blinkCycle = (t % 3.4);
        const blinking = blinkCycle > 3.24 && blinkCycle < 3.36;
        g.fillStyle = '#1b1d21';
        for (const ex of [-9, 9]) {
            if (blinking) {
                g.fillRect(ex - 4, -2, 8, 2.5);
            } else {
                g.beginPath(); g.ellipse(ex, -2, 3.2, 4.4, 0, 0, Math.PI * 2); g.fill();
                g.fillStyle = '#ffffff';
                g.beginPath(); g.arc(ex + 1.1, -3.4, 1.2, 0, Math.PI * 2); g.fill();
                g.fillStyle = '#1b1d21';
            }
        }
        g.strokeStyle = hair;
        g.lineWidth = 2.2;
        g.lineCap = 'round';
        g.beginPath();
        g.moveTo(-14, -9); g.lineTo(-4, -9);
        g.moveTo(4, -9); g.lineTo(14, -9);
        g.stroke();
        g.strokeStyle = '#5c3828';
        g.lineWidth = 2.0;
        g.beginPath();
        if (expression === 'surprised') {
            g.arc(0, 10, 3.4, 0, Math.PI * 2);
        } else if (expression === 'happy' || pose === 'celebrate') {
            g.arc(0, 7, 6, 0.1 * Math.PI, 0.9 * Math.PI);
        } else {
            g.moveTo(-5, 10); g.quadraticCurveTo(0, 11, 5, 10);
        }
        g.stroke();
    } else {
        shadedShape(g, (ctx) => {
            ctx.beginPath(); ctx.arc(0, 0, 26, 0, Math.PI * 2);
        }, { fill: skin, shadowBlur: 10, shadowY: 4, highlight: 'rgba(255,255,255,0.34)' });
        g.fillStyle = hair;
        g.beginPath();
        g.arc(-3, -5, 25.5, Math.PI * 0.68, Math.PI * 2.10);
        g.quadraticCurveTo(16, -18, 6, -9);
        g.quadraticCurveTo(-4, -14, -15, -3);
        g.closePath();
        g.fill();
        const blinkCycle = (t % 3.4);
        const blinking = blinkCycle > 3.24 && blinkCycle < 3.36;
        g.fillStyle = '#1b1d21';
        if (blinking) {
            g.fillRect(8, -2, 8, 2.5);
        } else {
            g.beginPath(); g.ellipse(12, -2, 3.4, 4.6, 0, 0, Math.PI * 2); g.fill();
            g.fillStyle = '#ffffff';
            g.beginPath(); g.arc(13.2, -3.5, 1.3, 0, Math.PI * 2); g.fill();
        }
        g.strokeStyle = hair;
        g.lineWidth = 2.4;
        g.lineCap = 'round';
        g.beginPath();
        if (expression === 'surprised') {
            g.moveTo(7, -10); g.quadraticCurveTo(12, -13, 17, -9);
        } else if (expression === 'happy' || pose === 'celebrate') {
            g.moveTo(7, -9); g.quadraticCurveTo(12, -11, 17, -8);
        } else {
            g.moveTo(7, -9); g.lineTo(17, -7);
        }
        g.stroke();
        g.strokeStyle = '#5c3828';
        g.lineWidth = 2.0;
        g.beginPath();
        if (expression === 'surprised') {
            g.arc(13, 10, 3.2, 0, Math.PI * 2);
        } else if (expression === 'happy' || pose === 'celebrate') {
            g.arc(11, 8, 5, 0.1 * Math.PI, 0.85 * Math.PI);
        } else {
            g.moveTo(8, 10); g.quadraticCurveTo(12, 9, 16, 10.5);
        }
        g.stroke();
    }
    g.restore();

    // Front-layer arms
    if (view === 'side') {
        drawRigLimb(g, shoulderX + shHalf, shoulderY + 8, rArm.jx, rArm.jy, rArm.ex, rArm.ey, 16, 13, coat, skin, 8.5, false);
    } else {
        drawRigLimb(g, shoulderX - shHalf, shoulderY + 8, lArm.jx, lArm.jy, lArm.ex, lArm.ey, 15, 12, coat, skin, 8, false);
        if (!(view === 'back' && (pose === 'point' || pose === 'reach'))) {
            drawRigLimb(g, shoulderX + shHalf, shoulderY + 8, rArm.jx, rArm.jy, rArm.ex, rArm.ey, 15, 12, coat, skin, 8, false);
        }
    }

    g.restore();

    return {
        head: toWorld(headX, headY),
        rightHand: toWorld(rArm.ex, rArm.ey),
        leftHand: toWorld(lArm.ex, lArm.ey),
        shoulder: toWorld(shoulderX, shoulderY),
        hip: toWorld(hipX, hipY),
        ground: { x: Number(x) || 0, y: Number(y) || 0 },
        facing,
        view,
        scale,
    };
}

/* Smoothly trace/reveal any polyline path from 0 -> 1 (SVG stroke-dashoffset equivalent). */
function strokeReveal(g, points, progress = 1, opts = {}) {
    if (!Array.isArray(points) || points.length < 2) return;
    flowPath(g, points, Number(opts.t) || 0, {
        progress,
        color: opts.color || opts.stroke || '#e06343',
        width: opts.width || opts.lineWidth || 5,
        dashed: opts.dashed || false,
        speed: opts.speed || 60,
        glow: opts.glow || 0,
        arrow: Boolean(opts.arrow),
        arrowSize: opts.arrowSize,
    });
}

/* Tactile hand-crafted path with deterministic Motion.noise1 micro-jitter. */
function organicPath(g, points, seed = 'organic', opts = {}) {
    if (!isCtx(g) || !Array.isArray(points) || points.length < 2) return;
    const roughness = Number.isFinite(opts.roughness) ? opts.roughness : 2.5;
    const closed = Boolean(opts.closed);
    const noiseFn = typeof Motion !== 'undefined' && Motion.noise1
        ? Motion.noise1
        : (_s, x) => Math.sin(x * 3.7);

    const buildPath = (ctx) => {
        ctx.beginPath();
        for (let i = 0; i < points.length; i++) {
            const next = points[(i + 1) % points.length];
            const px = points[i][0] + noiseFn(String(seed) + '_x', i * 1.7) * roughness;
            const py = points[i][1] + noiseFn(String(seed) + '_y', i * 1.7) * roughness;
            if (i === 0) ctx.moveTo(px, py);
            else ctx.lineTo(px, py);
            if (i < points.length - 1 || closed) {
                const mx = (points[i][0] + next[0]) * 0.5 + noiseFn(String(seed) + '_mx', i * 2.3) * roughness * 0.7;
                const my = (points[i][1] + next[1]) * 0.5 + noiseFn(String(seed) + '_my', i * 2.3) * roughness * 0.7;
                ctx.lineTo(mx, my);
            }
        }
        if (closed) ctx.closePath();
    };

    if (opts.fill || opts.shadow) {
        shadedShape(g, buildPath, {
            fill: opts.fill,
            stroke: opts.stroke,
            lineWidth: opts.lineWidth || opts.width || 2.5,
            shadow: opts.shadow !== false,
            shadowColor: opts.shadowColor,
            shadowBlur: opts.shadowBlur,
            shadowY: opts.shadowY,
            highlight: opts.highlight,
        });
    } else {
        g.save();
        buildPath(g);
        g.strokeStyle = opts.stroke || opts.color || '#2c2722';
        g.lineWidth = Number(opts.lineWidth || opts.width) || 2.5;
        g.lineCap = 'round';
        g.lineJoin = 'round';
        g.stroke();
        g.restore();
    }
}

/* Decaying impact shake magnitude for high-energy collisions or reveals. */
function impactShake(t, at = 0, strength = 14, decay = 9) {
    const dt = (Number(t) || 0) - (Number(at) || 0);
    if (dt < 0 || dt > 0.9) return 0;
    return (Number(strength) || 14) * Math.exp(-dt * Math.max(1, Number(decay) || 9));
}

/* Radial or linear anime/action speed lines (use ONLY on high-energy action/rush beats). */
function speedLines(g, env, t = 0, opts = {}) {
    if (!isCtx(g) || !env) return;
    const mode = opts.mode || 'radial'; // radial | linear
    const count = clamp(Math.round(Number(opts.count) || 36), 8, 90);
    const alpha = clamp(Number.isFinite(opts.alpha) ? opts.alpha : 0.35, 0, 1);
    if (alpha <= 0.005) return;
    const color = opts.color || '#ffffff';
    const rand = typeof Motion !== 'undefined' && Motion.rng ? Motion.rng(opts.seed || 'speed-lines') : () => 0.5;
    const stepT = Math.floor((Number(t) || 0) * 18); // crisp 18fps comic/anime streak rhythm

    g.save();
    g.globalCompositeOperation = 'screen';
    g.strokeStyle = color;
    g.lineCap = 'round';
    if (mode === 'linear') {
        const angle = Number(opts.angle) || 0;
        g.translate(env.W / 2, env.H / 2);
        g.rotate(angle);
        const span = Math.hypot(env.W, env.H);
        for (let i = 0; i < count; i++) {
            const y = (rand() - 0.5) * span;
            const len = 140 + rand() * 340;
            const x = (((rand() * span + (Number(t) || 0) * (1200 + rand() * 900)) % span) - span / 2);
            g.globalAlpha = alpha * (0.35 + rand() * 0.65);
            g.lineWidth = 1.5 + rand() * 3.5;
            g.beginPath();
            g.moveTo(x, y);
            g.lineTo(x + len, y);
            g.stroke();
        }
    } else {
        const cx = Number.isFinite(opts.cx) ? opts.cx : env.W / 2;
        const cy = Number.isFinite(opts.cy) ? opts.cy : env.H / 2;
        const outerR = Math.hypot(env.W, env.H) * 0.72;
        const innerR = Number.isFinite(opts.innerR) ? opts.innerR : Math.min(env.W, env.H) * 0.28;
        for (let i = 0; i < count; i++) {
            const baseA = (i / count) * Math.PI * 2 + (rand() - 0.5) * 0.08 + stepT * 0.03;
            const r0 = innerR * (0.85 + rand() * 0.45);
            const r1 = outerR;
            g.globalAlpha = alpha * (0.3 + rand() * 0.7);
            g.lineWidth = 1.5 + rand() * 4;
            g.beginPath();
            g.moveTo(cx + Math.cos(baseA) * r0, cy + Math.sin(baseA) * r0);
            g.lineTo(cx + Math.cos(baseA) * r1, cy + Math.sin(baseA) * r1);
            g.stroke();
        }
    }
    g.restore();
}

/* Expanding volumetric dust/smoke burst + debris on heavy contact, landing, or launch. */
function dustBurst(g, x, y, t = 0, start = 0, opts = {}) {
    if (!isCtx(g)) return;
    const dt = (Number(t) || 0) - (Number(start) || 0);
    const dur = Math.max(0.15, Number(opts.duration) || 0.75);
    if (dt < 0 || dt > dur) return;
    const u = clamp(dt / dur, 0, 1);
    const out = 1 - Math.pow(1 - u, 3);
    const fade = 1 - u * u;
    const count = clamp(Math.round(Number(opts.count) || 12), 4, 32);
    const spread = Number(opts.spread) || 120;
    const color = opts.color || 'rgba(230,215,190,0.65)';
    const rand = typeof Motion !== 'undefined' && Motion.rng ? Motion.rng(opts.seed || `dust-${Math.round(x)}-${Math.round(y)}`) : () => 0.5;

    g.save();
    g.fillStyle = color;
    for (let i = 0; i < count; i++) {
        const ang = (opts.upward ? -Math.PI * (0.1 + rand() * 0.8) : rand() * Math.PI * 2);
        const dist = (0.35 + rand() * 0.85) * spread * out;
        const px = x + Math.cos(ang) * dist;
        const py = y + Math.sin(ang) * dist * (opts.upward ? 0.75 : 0.6) - u * 18;
        const r = (10 + rand() * 24) * (0.55 + out * 0.9);
        g.globalAlpha = clamp(fade * (0.45 + rand() * 0.55) * (opts.alpha ?? 1), 0, 1);
        g.beginPath();
        g.arc(px, py, r, 0, Math.PI * 2);
        g.fill();
    }
    g.restore();
}

/* Concussive 2-4 frame impact flash + expanding shockwave ring for climactic hits/breakthroughs. */
function impactFlash(g, env, t = 0, at = 0, opts = {}) {
    if (!isCtx(g) || !env) return;
    const dt = (Number(t) || 0) - (Number(at) || 0);
    const dur = Math.max(0.06, Number(opts.duration) || 0.28);
    if (dt < 0 || dt > dur) return;
    const u = clamp(dt / dur, 0, 1);
    const cx = Number.isFinite(opts.cx) ? opts.cx : env.W / 2;
    const cy = Number.isFinite(opts.cy) ? opts.cy : env.H / 2;
    const maxR = Number(opts.maxR) || Math.min(env.W, env.H) * 0.48;

    g.save();
    g.globalCompositeOperation = 'screen';
    // Brief bright flash in first 35% of impact
    if (u < 0.35) {
        g.globalAlpha = (1 - u / 0.35) * clamp(opts.flashAlpha ?? 0.42, 0, 0.85);
        g.fillStyle = opts.color || '#fff8e1';
        g.fillRect(0, 0, env.W, env.H);
    }
    // Crisp expanding shockwave ring
    const ringR = maxR * (1 - Math.pow(1 - u, 3));
    g.globalAlpha = (1 - u) * 0.85;
    g.strokeStyle = opts.ringColor || opts.color || '#ffe082';
    g.lineWidth = Math.max(2, (1 - u) * 18);
    g.beginPath();
    g.arc(cx, cy, ringR, 0, Math.PI * 2);
    g.stroke();
    g.restore();
}

/* Optical rack focus shifting depth-of-field blur between background (focusT=0) and foreground (focusT=1). */
function rackFocus(g, env, camState = {}, focusT = 0.5, bgDraw = null, fgDraw = null, maxBlur = 6) {
    const f = clamp(Number(focusT) || 0, 0, 1);
    const blurAmt = Math.max(1, Number(maxBlur) || 6);
    const layers = [];
    if (typeof bgDraw === 'function') {
        layers.push({ depth: 0.45, blur: f * blurAmt, draw: bgDraw });
    }
    if (typeof fgDraw === 'function') {
        layers.push({ depth: 1.15, blur: (1 - f) * blurAmt, draw: fgDraw });
    }
    parallaxLayers(g, env, camState, layers);
}

/* Volumetric additive ('screen') light beam / cone / flashlight shaft. */
function lightBeam(g, x0, y0, x1, y1, r0 = 16, r1 = 140, color = '#ffe8a3', alpha = 0.26) {
    if (!isCtx(g) || alpha <= 0 || !Number.isFinite(x0) || !Number.isFinite(y0) || !Number.isFinite(x1) || !Number.isFinite(y1)) return;
    const angle = Math.atan2(y1 - y0, x1 - x0);
    const perp = angle + Math.PI / 2;
    const p0a = [x0 + Math.cos(perp) * r0, y0 + Math.sin(perp) * r0];
    const p0b = [x0 - Math.cos(perp) * r0, y0 - Math.sin(perp) * r0];
    const p1a = [x1 + Math.cos(perp) * r1, y1 + Math.sin(perp) * r1];
    const p1b = [x1 - Math.cos(perp) * r1, y1 - Math.sin(perp) * r1];

    g.save();
    g.globalCompositeOperation = 'screen';
    g.globalAlpha *= clamp(alpha, 0, 1);
    const grad = g.createLinearGradient(x0, y0, x1, y1);
    grad.addColorStop(0, color);
    grad.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = grad;
    g.beginPath();
    g.moveTo(p0a[0], p0a[1]);
    g.lineTo(p1a[0], p1a[1]);
    g.lineTo(p1b[0], p1b[1]);
    g.lineTo(p0b[0], p0b[1]);
    g.closePath();
    g.fill();
    g.restore();
}

/* Selective additive bloom pass that preserves the active Canvas transform & clip. */
function bloomLayer(g, env, name, blurPx = 12, alpha = 0.55, drawFn = null) {
    if (!isCtx(g) || typeof drawFn !== 'function') return;
    // Draw crisp base pass
    g.save();
    drawFn(g);
    g.restore();
    // Draw blurred additive bloom pass directly in the active coordinate transform
    g.save();
    g.globalCompositeOperation = 'screen';
    g.globalAlpha *= clamp(alpha, 0, 1);
    g.filter = `blur(${Math.max(2, Number(blurPx) || 12)}px)`;
    drawFn(g);
    g.restore();
}

/* Draw any Canvas 2D path with cast shadow, rich fill/gradient, volumetric inner shadow, and rim highlight. */
function shadedShape(g, drawPath, opts = {}) {
    if (!isCtx(g) || typeof drawPath !== 'function') return;
    g.save();
    if (opts.shadow !== false) {
        g.shadowColor = opts.shadowColor || 'rgba(10,15,28,0.28)';
        g.shadowBlur = Number.isFinite(opts.shadowBlur) ? opts.shadowBlur : 18;
        g.shadowOffsetX = Number.isFinite(opts.shadowX) ? opts.shadowX : 0;
        g.shadowOffsetY = Number.isFinite(opts.shadowY) ? opts.shadowY : 9;
    }
    drawPath(g);
    if (opts.fill) {
        g.fillStyle = opts.fill;
        g.fill();
    }
    g.shadowColor = 'transparent';
    g.shadowBlur = 0;
    g.shadowOffsetX = 0;
    g.shadowOffsetY = 0;

    if (opts.fill && opts.innerShadow !== false) {
        g.save();
        g.clip();
        g.strokeStyle = typeof opts.innerShadow === 'string' ? opts.innerShadow : 'rgba(8,12,24,0.18)';
        g.lineWidth = Number.isFinite(opts.innerShadowWidth) ? opts.innerShadowWidth : 7;
        g.translate(-2, -3.5);
        drawPath(g);
        g.stroke();
        g.restore();
    }
    if (opts.fill && opts.highlight !== false) {
        g.save();
        g.clip();
        g.strokeStyle = typeof opts.highlight === 'string' ? opts.highlight : 'rgba(255,255,255,0.32)';
        g.lineWidth = Number.isFinite(opts.highlightWidth) ? opts.highlightWidth : 5;
        g.translate(1.5, 2.5);
        drawPath(g);
        g.stroke();
        g.restore();
    }
    if (opts.stroke) {
        drawPath(g);
        g.strokeStyle = opts.stroke;
        g.lineWidth = Number.isFinite(opts.lineWidth) ? opts.lineWidth : 2.5;
        g.lineJoin = 'round';
        g.lineCap = 'round';
        g.stroke();
    }
    g.restore();
}

/* Volumetric radial glow / focal light (uses additive 'screen' blend by default). */
function glow(g, x, y, r, color = '#ffdd99', alpha = 0.35) {
    if (!isCtx(g) || !Number.isFinite(x) || !Number.isFinite(y) || !Number.isFinite(r) || r <= 0 || alpha <= 0) return;
    g.save();
    g.globalCompositeOperation = 'screen';
    g.globalAlpha *= clamp(alpha, 0, 1);
    const grad = g.createRadialGradient(x, y, 0, x, y, r);
    grad.addColorStop(0, color);
    grad.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = grad;
    g.beginPath();
    g.arc(x, y, r, 0, Math.PI * 2);
    g.fill();
    g.restore();
}

/* Sleek rounded motion-graphics card / container. */
function roundedCard(g, x, y, w, h, r = 18, opts = {}) {
    if (!isCtx(g) || !(w > 0) || !(h > 0)) return;
    const radius = Math.max(0, Math.min(Number(r) || 0, w / 2, h / 2));
    shadedShape(g, (ctx) => {
        ctx.beginPath();
        if (ctx.roundRect) {
            ctx.roundRect(x, y, w, h, radius);
        } else {
            ctx.moveTo(x + radius, y);
            ctx.lineTo(x + w - radius, y);
            ctx.quadraticCurveTo(x + w, y, x + w, y + radius);
            ctx.lineTo(x + w, y + h - radius);
            ctx.quadraticCurveTo(x + w, y + h, x + w - radius, y + h);
            ctx.lineTo(x + radius, y + h);
            ctx.quadraticCurveTo(x, y + h, x, y + h - radius);
            ctx.lineTo(x, y + radius);
            ctx.quadraticCurveTo(x, y, x + radius, y);
            ctx.closePath();
        }
    }, {
        fill: opts.fill || 'rgba(255,255,255,0.92)',
        stroke: opts.stroke || 'rgba(0,0,0,0.12)',
        lineWidth: opts.lineWidth || 2,
        shadowColor: opts.shadowColor || 'rgba(0,0,0,0.22)',
        shadowBlur: Number.isFinite(opts.shadowBlur) ? opts.shadowBlur : 20,
        shadowY: Number.isFinite(opts.shadowY) ? opts.shadowY : 10,
        highlight: opts.highlight,
    });
}

/* Crisp pill label/callout badge (auto-sized to text, clamped inside safe viewport margin). */
function badge(g, x, y, text, opts = {}) {
    const str = String(text ?? '');
    if (!isCtx(g) || !str) return;
    const fontSize = Number(opts.fontSize) || 26;
    const padX = Number(opts.padX) || 22;
    const padY = Number(opts.padY) || 12;
    g.save();
    g.font = `700 ${fontSize}px ${opts.font || '"Noto Sans", "Liberation Sans", sans-serif'}`;
    const metrics = g.measureText(str);
    const w = metrics.width + padX * 2;
    const h = fontSize + padY * 2;
    let rx = opts.align === 'left' ? x : opts.align === 'right' ? x - w : x - w / 2;
    let ry = y - h / 2;
    // Clamp inside logical canvas bounds with a 28px safe margin so labels never clip off-screen.
    const tr = typeof g.getTransform === 'function' ? g.getTransform() : null;
    const scaleX = tr ? Math.hypot(tr.a, tr.b) : 1;
    const scaleY = tr ? Math.hypot(tr.c, tr.d) : 1;
    const maxW = opts.env?.W || (g.canvas && scaleX > 0.01 ? g.canvas.width / scaleX : 0);
    const maxH = opts.env?.H || (g.canvas && scaleY > 0.01 ? g.canvas.height / scaleY : 0);
    const margin = 28;
    if (maxW > w + margin * 2) rx = clamp(rx, margin, maxW - w - margin);
    if (maxH > h + margin * 2) ry = clamp(ry, margin, maxH - h - margin);
    roundedCard(g, rx, ry, w, h, h / 2, {
        fill: opts.bg || '#1b232b',
        stroke: opts.border || 'rgba(255,255,255,0.16)',
        lineWidth: 2,
        shadowBlur: 14,
        shadowY: 6,
    });
    g.fillStyle = opts.color || '#f8f6ef';
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.fillText(str, rx + w / 2, ry + h / 2 + 1);
    g.restore();
}

/* Animated connector/flow line with optional marching dash and arrowhead. */
function flowPath(g, points, t = 0, opts = {}) {
    if (!isCtx(g) || !Array.isArray(points) || points.length < 2) return;
    const progress = clamp(Number.isFinite(opts.progress) ? opts.progress : 1, 0, 1);
    if (progress <= 0) return;
    g.save();
    g.lineCap = 'round';
    g.lineJoin = 'round';
    g.strokeStyle = opts.color || '#e06343';
    g.lineWidth = Number(opts.width) || 5;
    if (opts.dashed) {
        g.setLineDash(Array.isArray(opts.dashed) ? opts.dashed : [14, 10]);
        g.lineDashOffset = -(Number(t) || 0) * (Number(opts.speed) || 60);
    }
    if (opts.glow) {
        g.shadowColor = opts.color || '#e06343';
        g.shadowBlur = Number(opts.glow) || 12;
    }

    const segs = [];
    let totalLen = 0;
    for (let i = 1; i < points.length; i++) {
        const dx = points[i][0] - points[i - 1][0];
        const dy = points[i][1] - points[i - 1][1];
        const len = Math.hypot(dx, dy);
        segs.push(len);
        totalLen += len;
    }
    const targetLen = totalLen * progress;
    let drawn = 0;
    let tip = points[0];
    let prev = points[0];
    g.beginPath();
    g.moveTo(points[0][0], points[0][1]);
    for (let i = 1; i < points.length; i++) {
        const len = segs[i - 1];
        if (drawn + len <= targetLen) {
            g.lineTo(points[i][0], points[i][1]);
            prev = points[i - 1];
            tip = points[i];
            drawn += len;
        } else {
            const frac = len > 0 ? (targetLen - drawn) / len : 0;
            prev = points[i - 1];
            tip = [
                points[i - 1][0] + (points[i][0] - points[i - 1][0]) * frac,
                points[i - 1][1] + (points[i][1] - points[i - 1][1]) * frac,
            ];
            g.lineTo(tip[0], tip[1]);
            break;
        }
    }
    g.stroke();

    if (opts.arrow && progress > 0.05) {
        const angle = Math.atan2(tip[1] - prev[1], tip[0] - prev[0]);
        const head = Number(opts.arrowSize) || (Number(opts.width) || 5) * 3.2;
        g.setLineDash([]);
        g.fillStyle = opts.color || '#e06343';
        g.beginPath();
        g.moveTo(tip[0], tip[1]);
        g.lineTo(tip[0] - head * Math.cos(angle - 0.48), tip[1] - head * Math.sin(angle - 0.48));
        g.lineTo(tip[0] - head * Math.cos(angle + 0.48), tip[1] - head * Math.sin(angle + 0.48));
        g.closePath();
        g.fill();
    }
    g.restore();
}

/* Deterministic seeded particle field (sparks, dust, bubbles, data packets). */
function particles(g, seed, count, t, bounds, opts = {}) {
    if (!isCtx(g)) return;
    const n = clamp(Math.round(Number(count) || 24), 1, 160);
    const rand = typeof Motion !== 'undefined' && Motion.rng ? Motion.rng(seed) : () => 0.5;
    const x0 = bounds?.x ?? 0;
    const y0 = bounds?.y ?? 0;
    const w = bounds?.w ?? 900;
    const h = bounds?.h ?? 900;
    const speed = Number(opts.speed) || 32;
    const mode = opts.mode || 'drift'; // drift | rise | sparkle | stream
    const color = opts.color || 'rgba(255,245,220,0.45)';
    const minR = Number(opts.minR) || 2;
    const maxR = Number(opts.maxR) || 6;

    g.save();
    g.fillStyle = color;
    for (let i = 0; i < n; i++) {
        const bx = rand() * w;
        const by = rand() * h;
        const r = minR + rand() * (maxR - minR);
        const phase = rand() * Math.PI * 2;
        const spd = (0.5 + rand() * 0.9) * speed;
        let px = x0 + bx;
        let py = y0 + by;
        let alpha = 0.35 + rand() * 0.55;

        if (mode === 'rise') {
            py = y0 + (((by - t * spd) % h) + h) % h;
            px = x0 + bx + Math.sin(t * 1.4 + phase) * 14;
        } else if (mode === 'stream') {
            px = x0 + (((bx + t * spd * 2.2) % w) + w) % w;
            py = y0 + by + Math.sin(t * 2 + phase) * 6;
        } else if (mode === 'sparkle') {
            alpha *= 0.5 + 0.5 * Math.sin(t * 4.5 + phase);
        } else {
            px = x0 + (((bx + Math.cos(phase) * t * spd * 0.5) % w) + w) % w;
            py = y0 + (((by + Math.sin(phase) * t * spd * 0.5) % h) + h) % h;
        }

        g.globalAlpha = clamp(alpha * (opts.alpha ?? 1), 0, 1);
        g.beginPath();
        g.arc(px, py, r, 0, Math.PI * 2);
        g.fill();
    }
    g.restore();
}

/* Subtle film-level finishing pass (skipped for crisp graphic/infographic/pixel styles). */
function postProcess(ctx, t, env, styleId) {
    if (!ctx || !env || !env.px) return;
    if (customMood === 'bright_editorial' || customMood === 'technical_clean' || styleId === 'line' || styleId === 'comic') return;
    const [W, H] = env.px;
    ctx.save();
    const cx = W / 2;
    const cy = H / 2;
    const inner = Math.min(W, H) * 0.42;
    const outer = Math.hypot(W, H) * 0.58;
    const vig = ctx.createRadialGradient(cx, cy, inner, cx, cy, outer);
    vig.addColorStop(0, 'rgba(0,0,0,0)');
    vig.addColorStop(1, styleId === 'pixel-art' ? 'rgba(0,0,0,0.12)' : 'rgba(10,12,18,0.18)');
    ctx.fillStyle = vig;
    ctx.fillRect(0, 0, W, H);

    if (styleId !== 'pixel-art') {
        const tile = getGrainTile();
        const pattern = ctx.createPattern(tile, 'repeat');
        if (pattern) {
            ctx.globalAlpha = 0.20;
            ctx.fillStyle = pattern;
            ctx.fillRect(0, 0, W, H);
        }
    }
    ctx.restore();
}

/* Studio transitions including 'zoom' (zoom-through match cut) and 'whip' (fast whip-pan). */
function transition(g, env, nextCanvas, progress, type = 'wipe') {
    if (!isCtx(g) || !env || !nextCanvas) return;
    const p = clamp(ease(progress), 0, 1);
    g.save();
    if (type === 'zoom') {
        // Incoming shot scales from 0.68 -> 1.0 with smooth cross-dissolve
        const s = 0.68 + 0.32 * p;
        g.globalAlpha = p;
        g.translate(env.W / 2, env.H / 2);
        g.scale(s, s);
        g.translate(-env.W / 2, -env.H / 2);
        Motion.drawLayer(g, env, nextCanvas);
        g.restore();
        return;
    }
    if (type === 'whip') {
        // High-velocity whip-pan slide from right with motion streaks
        const offsetX = (1 - p) * env.W;
        g.translate(offsetX, 0);
        Motion.drawLayer(g, env, nextCanvas);
        // Subtle whip speed lines along the leading edge
        const streakAlpha = Math.sin(clamp(progress) * Math.PI) * 0.35;
        if (streakAlpha > 0.02) {
            g.fillStyle = `rgba(255,255,255,${streakAlpha.toFixed(3)})`;
            for (let y = 40; y < env.H; y += 90) {
                g.fillRect(-60, y, 120, 4);
            }
        }
        g.restore();
        return;
    }
    g.beginPath();
    if (type === 'iris') {
        g.arc(env.W / 2, env.H / 2, Math.hypot(env.W, env.H) * p, 0, Math.PI * 2);
    } else if (type === 'paper') {
        const edge = env.W * p;
        g.moveTo(0, 0);
        g.lineTo(edge, 0);
        for (let y = 0; y <= env.H; y += 24) g.lineTo(edge + Math.sin(y * 0.035) * 10, y);
        g.lineTo(0, env.H);
        g.closePath();
    } else if (type === 'fade') {
        g.globalAlpha = p;
        g.rect(0, 0, env.W, env.H);
    } else {
        g.rect(0, 0, env.W * p, env.H);
    }
    g.clip();
    Motion.drawLayer(g, env, nextCanvas);
    g.restore();
}

/* Dedicated deterministic primitives for art systems. */
function editorialShape(g, points, opts = {}) {
    if (!isCtx(g) || !Array.isArray(points) || points.length < 3) return;
    const depth = Number(opts.depth) || 0;
    const shadow = opts.shadow || 'rgba(20,25,28,.22)';
    g.save();
    if (depth > 0) {
        g.fillStyle = shadow;
        g.beginPath();
        g.moveTo(points[0][0] + depth, points[0][1] + depth);
        for (let i = 1; i < points.length; i++) g.lineTo(points[i][0] + depth, points[i][1] + depth);
        g.closePath();
        g.fill();
    }
    g.beginPath();
    g.moveTo(points[0][0], points[0][1]);
    for (let i = 1; i < points.length; i++) g.lineTo(points[i][0], points[i][1]);
    g.closePath();
    g.fillStyle = opts.fill || '#d45b3f';
    g.fill();
    if (opts.stroke) {
        g.strokeStyle = opts.stroke;
        g.lineWidth = Number(opts.lineWidth) || 3;
        g.stroke();
    }
    g.restore();
}

function editorialLight(g, x, y, r, color = 'rgba(255,236,190,.24)') {
    if (!isCtx(g) || !Number.isFinite(x) || !Number.isFinite(y) || !Number.isFinite(r) || r <= 0) return;
    g.save();
    const grad = g.createRadialGradient(x, y, 0, x, y, r);
    grad.addColorStop(0, color);
    grad.addColorStop(1, 'rgba(255,236,190,0)');
    g.fillStyle = grad;
    g.beginPath();
    g.arc(x, y, r, 0, Math.PI * 2);
    g.fill();
    g.restore();
}

function isoProject(x, y, z = 0, scale = 1, origin = { x: 0, y: 0 }) {
    const s = Number.isFinite(Number(scale)) ? Number(scale) : 1;
    const u = ((Number(x) || 0) - (Number(y) || 0)) * 0.8660254037844386 * s;
    const v = ((Number(x) || 0) + (Number(y) || 0)) * 0.5 * s - (Number(z) || 0) * s;
    return { x: Number(origin?.x || 0) + u, y: Number(origin?.y || 0) + v };
}

function isoBox(g, x, y, z, w, d, h, scale = 1, colors = {}) {
    if (!isCtx(g)) return null;
    const cObj = colors && typeof colors === 'object' ? colors : {};
    const a = isoProject(x, y, z, scale), b = isoProject(x + w, y, z, scale), c = isoProject(x + w, y + d, z, scale), e = isoProject(x, y + d, z, scale);
    const at = isoProject(x, y, z + h, scale), bt = isoProject(x + w, y, z + h, scale), ct = isoProject(x + w, y + d, z + h, scale), et = isoProject(x, y + d, z + h, scale);
    g.save();
    g.lineJoin = 'round';
    g.lineWidth = Math.max(1, (Number(scale) || 1) * 0.035);
    g.strokeStyle = cObj.edge || '#263746';
    g.fillStyle = cObj.left || '#66818a';
    g.beginPath(); g.moveTo(e.x, e.y); g.lineTo(c.x, c.y); g.lineTo(ct.x, ct.y); g.lineTo(et.x, et.y); g.closePath(); g.fill(); g.stroke();
    g.fillStyle = cObj.right || '#3f6877';
    g.beginPath(); g.moveTo(c.x, c.y); g.lineTo(b.x, b.y); g.lineTo(bt.x, bt.y); g.lineTo(ct.x, ct.y); g.closePath(); g.fill(); g.stroke();
    g.fillStyle = cObj.top || '#a9c1c1';
    g.beginPath(); g.moveTo(at.x, at.y); g.lineTo(bt.x, bt.y); g.lineTo(ct.x, ct.y); g.lineTo(et.x, et.y); g.closePath(); g.fill(); g.stroke();
    g.restore();
    return { top: [at, bt, ct, et], left: [e, c, ct, et], right: [c, b, bt, ct] };
}

function isoLine(g, a, b, color = '#263746', width = 2) {
    if (!isCtx(g) || !a || !b) return;
    g.save();
    g.strokeStyle = color;
    g.lineWidth = width;
    g.beginPath(); g.moveTo(a.x, a.y); g.lineTo(b.x, b.y); g.stroke();
    g.restore();
}

function paperLayer(g, draw, opts = {}) {
    if (!isCtx(g) || typeof draw !== 'function') return;
    g.save();
    g.shadowColor = opts.shadowColor || 'rgba(58,42,28,.24)';
    g.shadowBlur = Number.isFinite(opts.blur) ? opts.blur : 10;
    g.shadowOffsetX = Number.isFinite(opts.offsetX) ? opts.offsetX : 0;
    g.shadowOffsetY = Number.isFinite(opts.offsetY) ? opts.offsetY : 7;
    g.fillStyle = opts.fill || '#fff8e9';
    g.strokeStyle = opts.edge || 'rgba(80,60,42,.18)';
    g.lineWidth = Number(opts.lineWidth) || 1.5;
    draw(g);
    g.fill();
    if (opts.edge !== false) g.stroke();
    g.restore();
}

function paperPolygon(g, points, opts = {}) {
    if (!Array.isArray(points) || points.length < 3) return;
    paperLayer(g, (ctx) => {
        ctx.beginPath();
        ctx.moveTo(points[0][0], points[0][1]);
        for (let i = 1; i < points.length; i++) ctx.lineTo(points[i][0], points[i][1]);
        ctx.closePath();
    }, opts);
}

function paperEllipse(g, x, y, rx, ry, opts = {}) {
    if (!isCtx(g) || !(Number(rx) > 0) || !(Number(ry) > 0)) return;
    paperLayer(g, (ctx) => {
        ctx.beginPath();
        ctx.ellipse(x, y, rx, ry, 0, 0, Math.PI * 2);
    }, opts);
}

function paperParallax(g, offset, drawLayers) {
    if (!isCtx(g) || !Array.isArray(drawLayers)) return;
    for (let i = 0; i < drawLayers.length; i++) {
        const layer = drawLayers[i];
        if (!layer || typeof layer.draw !== 'function') continue;
        g.save();
        g.translate(offset * (layer.depth || 0), 0);
        layer.draw(g);
        g.restore();
    }
}

function mechanismPose(spec, progress) {
    if (!spec || typeof spec !== 'object') throw new TypeError('mechanism spec is required');
    const p = clamp(Number(progress) || 0), lerp = (a, b, t) => a + (b - a) * t;
    const point = (v) => ({ x: Number(v?.x) || 0, y: Number(v?.y) || 0 });
    if (spec.type === 'pivot') {
        const anchor = point(spec.anchor), angle = lerp(Number(spec.start_angle_deg) || 0, Number(spec.end_angle_deg) || 0, p) * Math.PI / 180;
        return { type: 'pivot', part: spec.part, anchor, angle_rad: angle };
    }
    if (spec.type === 'translation' || spec.type === 'slider') {
        const start = point(spec.start), end = point(spec.end);
        return { type: spec.type, part: spec.part, position: { x: lerp(start.x, end.x, p), y: lerp(start.y, end.y, p) } };
    }
    if (spec.type === 'gear') {
        const driverStart = Number(spec.driver_start_angle_deg || 0), driverEnd = Number(spec.driver_end_angle_deg) || 0;
        const driverAngle = lerp(driverStart, driverEnd, p);
        const drivenR = Number(spec.driven_radius) || 1;
        const ratio = (Number(spec.driver_radius) || 1) / drivenR;
        const sign = spec.mesh === 'internal' ? 1 : -1;
        const drivenAngle = Number(spec.driven_start_angle_deg || 0) + (driverAngle - driverStart) * ratio * sign;
        return { type: 'gear', part: spec.part, driver_part: spec.driver_part, anchor: point(spec.anchor), driver_anchor: point(spec.driver_anchor), driver_angle_rad: driverAngle * Math.PI / 180, angle_rad: drivenAngle * Math.PI / 180, ratio };
    }
    if (spec.type === 'pulley') {
        const start = Number(spec.start_angle_deg || 0), angle = lerp(start, Number(spec.end_angle_deg) || 0, p);
        const delta = (angle - start) * Math.PI / 180 * Number(spec.direction || 1), travel = (Number(spec.radius) || 0) * delta, axis = point(spec.axis), origin = point(spec.start_position);
        return { type: 'pulley', part: spec.part, pulley_part: spec.pulley_part, anchor: point(spec.anchor), pulley_angle_rad: angle * Math.PI / 180, position: { x: origin.x + axis.x * travel, y: origin.y + axis.y * travel }, length_travelled: travel };
    }
    if (spec.type === 'cable') {
        const starts = Array.isArray(spec.points_start) ? spec.points_start : [];
        const ends = Array.isArray(spec.points_end) ? spec.points_end : starts;
        const count = Math.min(starts.length, ends.length);
        const points = [];
        for (let i = 0; i < count; i++) {
            const a = point(starts[i]), b = point(ends[i]);
            points.push({ x: lerp(a.x, b.x, p), y: lerp(a.y, b.y, p) });
        }
        return { type: 'cable', part: spec.part, points };
    }
    if (spec.type === 'actuator') {
        const base = point(spec.base_anchor), rod = point(spec.rod_anchor), dx = rod.x - base.x, dy = rod.y - base.y;
        const initial = Math.hypot(dx, dy) || 1, length = lerp(Number(spec.min_length), Number(spec.max_length), p), ratio = length/initial;
        return { type: 'actuator', part: spec.part, base, tip: { x: base.x + dx * ratio, y: base.y + dy * ratio }, length, angle_rad: Math.atan2(dy, dx) };
    }
    throw new TypeError('Unsupported kinematics type: ' + spec.type);
}

/* Circular magnifying inset callout with optional pointer line (great for anatomy/mechanisms). */
function zoomLens(g, cx, cy, r, drawInsideFn, opts = {}) {
    if (!isCtx(g) || !Number.isFinite(cx) || !Number.isFinite(cy) || !(Number(r) > 2)) return;
    const rad = Number(r);
    const borderColor = opts.borderColor || '#111111';
    const borderWidth = Number.isFinite(opts.borderWidth) ? opts.borderWidth : 4;
    const bg = opts.bg || '#f9a8a8';
    g.save();
    if (Number.isFinite(opts.targetX) && Number.isFinite(opts.targetY)) {
        const ang = Math.atan2(opts.targetY - cy, opts.targetX - cx);
        const sx = cx + Math.cos(ang) * rad;
        const sy = cy + Math.sin(ang) * rad;
        g.strokeStyle = opts.lineColor || borderColor;
        g.lineWidth = Number.isFinite(opts.lineWidth) ? opts.lineWidth : 3;
        g.beginPath();
        g.moveTo(sx, sy);
        g.lineTo(opts.targetX, opts.targetY);
        g.stroke();
        g.fillStyle = opts.dotColor || '#f2c94c';
        g.beginPath();
        g.arc(opts.targetX, opts.targetY, 6, 0, Math.PI * 2);
        g.fill();
        g.stroke();
    }
    if (opts.shadow !== false) {
        g.shadowColor = 'rgba(0,0,0,0.18)';
        g.shadowBlur = 16;
        g.shadowOffsetY = 6;
    }
    g.fillStyle = bg;
    g.beginPath();
    g.arc(cx, cy, rad, 0, Math.PI * 2);
    g.fill();
    g.shadowColor = 'transparent';
    g.shadowBlur = 0;
    g.shadowOffsetY = 0;

    if (typeof drawInsideFn === 'function') {
        g.save();
        g.beginPath();
        g.arc(cx, cy, rad - borderWidth * 0.4, 0, Math.PI * 2);
        g.clip();
        drawInsideFn(g, cx, cy, rad);
        g.restore();
    }
    g.strokeStyle = borderColor;
    g.lineWidth = borderWidth;
    g.beginPath();
    g.arc(cx, cy, rad, 0, Math.PI * 2);
    g.stroke();
    g.restore();
}

/* Crisp side-by-side comparison card with semantic header pill and optional progress meter. */
function compareCard(g, x, y, w, h, title, opts = {}) {
    if (!isCtx(g) || !(w > 10) || !(h > 10)) return;
    const r = Number.isFinite(opts.radius) ? opts.radius : 22;
    const accent = opts.accent || '#ef6c6c';
    const border = opts.border || '#111111';
    const bg = opts.bg || '#ffffff';
    g.save();
    roundedCard(g, x, y, w, h, r, {
        fill: bg,
        stroke: border,
        lineWidth: Number.isFinite(opts.lineWidth) ? opts.lineWidth : 4,
        shadowBlur: opts.shadow === false ? 0 : 14,
        shadowY: opts.shadow === false ? 0 : 6,
    });
    if (title) {
        badge(g, x + w - 24, y + 34, String(title), {
            bg: accent,
            color: opts.titleColor || '#111111',
            border,
            fontSize: Number(opts.fontSize) || 22,
            padX: 16,
            padY: 8,
            align: 'right',
        });
    }
    if (Number.isFinite(opts.meter)) {
        const mw = w - 40;
        const mh = 22;
        const mx = x + 20;
        const my = y + h - 42;
        const pct = clamp(opts.meter, 0, 1);
        g.fillStyle = '#f1f5f9';
        g.strokeStyle = border;
        g.lineWidth = 3;
        g.beginPath();
        if (g.roundRect) g.roundRect(mx, my, mw, mh, mh / 2);
        else g.rect(mx, my, mw, mh);
        g.fill();
        if (pct > 0.01) {
            g.fillStyle = accent;
            g.beginPath();
            if (g.roundRect) g.roundRect(mx, my, Math.max(mh, mw * pct), mh, mh / 2);
            else g.rect(mx, my, Math.max(mh, mw * pct), mh);
            g.fill();
        }
        g.stroke();
    }
    g.restore();
}

/* Subtle coordinate / lab-notebook graph grid for infographic & math explainers. */
function graphGrid(g, env, opts = {}) {
    if (!isCtx(g) || !env) return;
    const step = Math.max(16, Number(opts.step) || 48);
    const color = opts.color || 'rgba(15, 45, 40, 0.07)';
    g.save();
    g.strokeStyle = color;
    g.lineWidth = Number(opts.lineWidth) || 1.5;
    for (let x = -env.W * 0.25; x <= env.W * 1.25; x += step) {
        g.beginPath(); g.moveTo(x, -env.H * 0.25); g.lineTo(x, env.H * 1.25); g.stroke();
    }
    for (let y = -env.H * 0.25; y <= env.H * 1.25; y += step) {
        g.beginPath(); g.moveTo(-env.W * 0.25, y); g.lineTo(env.W * 1.25, y); g.stroke();
    }
    if (opts.axes) {
        g.strokeStyle = opts.axisColor || 'rgba(255,255,255,0.28)';
        g.lineWidth = 2.5;
        g.beginPath();
        g.moveTo(0, env.H / 2); g.lineTo(env.W, env.H / 2);
        g.moveTo(env.W / 2, 0); g.lineTo(env.W / 2, env.H);
        g.stroke();
    }
    g.restore();
}

/* Vox-style expanding highlight block behind bold kinetic typography. */
function kineticHighlight(g, x, y, text, progress = 1, opts = {}) {
    const str = String(text ?? '');
    if (!isCtx(g) || !str) return;
    const p = clamp(Number.isFinite(progress) ? progress : 1, 0, 1);
    const fontSize = Number(opts.fontSize) || 44;
    const padX = Number(opts.padX) || 20;
    const padY = Number(opts.padY) || 12;
    g.save();
    g.font = `800 ${fontSize}px ${opts.font || '"Noto Sans", "Liberation Sans", sans-serif'}`;
    const w = g.measureText(str).width + padX * 2;
    const h = fontSize + padY * 2;
    const bx = opts.align === 'left' ? x : opts.align === 'right' ? x - w : x - w / 2;
    const by = y - h / 2;
    const rw = w * (1 - Math.pow(1 - p, 3));
    if (rw > 2) {
        g.fillStyle = opts.bg || '#ff3366';
        g.fillRect(bx, by, rw, h);
    }
    if (p > 0.25) {
        g.globalAlpha *= clamp((p - 0.25) / 0.45, 0, 1);
        g.fillStyle = opts.color || '#ffffff';
        g.textAlign = 'center';
        g.textBaseline = 'middle';
        g.fillText(str, bx + w / 2, by + h / 2 + 1);
    }
    g.restore();
}

/* Animated bar or trend-line chart for Vox / LEMMiNO / data explainers. */
function animatedChart(g, x, y, w, h, data, progress = 1, opts = {}) {
    if (!isCtx(g) || !Array.isArray(data) || !data.length || !(w > 20) || !(h > 20)) return;
    const p = clamp(Number.isFinite(progress) ? progress : 1, 0, 1);
    const type = opts.type === 'line' ? 'line' : 'bar';
    const ink = opts.ink || '#1e293b';
    const accent = opts.accent || '#38bdf8';
    const border = opts.border || ink;
    const maxVal = Number(opts.maxVal) || Math.max(1, ...data.map((d) => Math.abs(Number(d?.value ?? d) || 0)));
    const padL = 46, padB = 38, padT = 22, padR = 18;
    const cw = Math.max(10, w - padL - padR);
    const ch = Math.max(10, h - padT - padB);
    const ox = x + padL;
    const oy = y + padT + ch;

    g.save();
    // Subtle horizontal grid + axes
    g.strokeStyle = opts.gridColor || 'rgba(100,116,139,0.22)';
    g.lineWidth = 1.5;
    for (let i = 1; i <= 4; i++) {
        const gy = oy - (ch * i) / 4;
        g.beginPath(); g.moveTo(ox, gy); g.lineTo(ox + cw, gy); g.stroke();
    }
    g.strokeStyle = border;
    g.lineWidth = 3;
    g.beginPath();
    g.moveTo(ox, y + padT); g.lineTo(ox, oy); g.lineTo(ox + cw, oy);
    g.stroke();

    const n = data.length;
    const pts = [];
    for (let i = 0; i < n; i++) {
        const item = data[i];
        const val = Number(typeof item === 'object' ? item?.value : item) || 0;
        const label = typeof item === 'object' ? String(item?.label ?? '') : '';
        const itemColor = (typeof item === 'object' && item?.color) ? item.color : accent;
        const itemP = clamp((p * n - i * 0.55) / Math.max(0.45, n * 0.45), 0, 1);
        const eased = 1 - Math.pow(1 - itemP, 3);
        const bh = clamp(val / maxVal, 0, 1) * ch * eased;
        const slotW = cw / n;
        const bx = ox + i * slotW + slotW * 0.18;
        const bw = Math.max(6, slotW * 0.64);
        const cx = ox + (n === 1 ? cw / 2 : (i / (n - 1)) * cw);
        const cy = oy - bh;
        pts.push({ cx, cy, label, color: itemColor, itemP, bh });

        if (type === 'bar' && bh > 1) {
            g.fillStyle = itemColor;
            g.beginPath();
            if (g.roundRect) g.roundRect(bx, oy - bh, bw, bh, [8, 8, 0, 0]);
            else g.rect(bx, oy - bh, bw, bh);
            g.fill();
            if (opts.outline !== false) {
                g.strokeStyle = border;
                g.lineWidth = 2.5;
                g.stroke();
            }
        }
        if (label) {
            g.fillStyle = ink;
            g.font = `700 ${Number(opts.fontSize) || 18}px "Noto Sans", "Liberation Sans", sans-serif`;
            g.textAlign = 'center';
            g.textBaseline = 'top';
            g.fillText(label, type === 'bar' ? bx + bw / 2 : cx, oy + 10);
        }
    }

    if (type === 'line' && pts.length >= 2) {
        const linePts = pts.map((pt) => [pt.cx, pt.cy]);
        flowPath(g, linePts, 0, { color: accent, width: Number(opts.lineWidth) || 5, progress: p, glow: opts.glow || 0 });
        for (let i = 0; i < pts.length; i++) {
            if (pts[i].itemP <= 0.05) continue;
            g.fillStyle = pts[i].color;
            g.strokeStyle = border;
            g.lineWidth = 3;
            g.beginPath();
            g.arc(pts[i].cx, pts[i].cy, 7 * Math.min(1, pts[i].itemP * 1.5), 0, Math.PI * 2);
            g.fill();
            g.stroke();
        }
    }
    g.restore();
}

/* Animated chronological timeline with progressive line & milestone nodes. */
function timelineTrack(g, x, y, len, milestones, progress = 1, opts = {}) {
    if (!isCtx(g) || !Array.isArray(milestones) || !milestones.length || !(len > 20)) return;
    const p = clamp(Number.isFinite(progress) ? progress : 1, 0, 1);
    const vertical = opts.vertical === true;
    const accent = opts.accent || '#ff6b35';
    const ink = opts.ink || '#f8fafc';
    const trackColor = opts.trackColor || 'rgba(148,163,184,0.35)';
    const n = milestones.length;

    g.save();
    g.lineCap = 'round';
    g.strokeStyle = trackColor;
    g.lineWidth = 5;
    g.beginPath();
    g.moveTo(x, y);
    g.lineTo(vertical ? x : x + len, vertical ? y + len : y);
    g.stroke();

    const activeLen = len * p;
    g.strokeStyle = accent;
    g.lineWidth = 6;
    g.beginPath();
    g.moveTo(x, y);
    g.lineTo(vertical ? x : x + activeLen, vertical ? y + activeLen : y);
    g.stroke();

    for (let i = 0; i < n; i++) {
        const frac = n === 1 ? 0.5 : i / (n - 1);
        if (p + 0.02 < frac) continue;
        const m = milestones[i];
        const mx = vertical ? x : x + len * frac;
        const my = vertical ? y + len * frac : y;
        const pop = clamp((p - frac) / 0.16, 0, 1);
        const r = (Number(opts.nodeR) || 10) * (1 - Math.pow(1 - pop, 3));
        g.fillStyle = accent;
        g.strokeStyle = opts.border || '#111111';
        g.lineWidth = 3;
        g.beginPath();
        g.arc(mx, my, Math.max(2, r), 0, Math.PI * 2);
        g.fill();
        g.stroke();

        const title = typeof m === 'object' ? String(m?.label ?? '') : String(m ?? '');
        const sub = typeof m === 'object' ? String(m?.sub ?? '') : '';
        if (title) {
            g.fillStyle = ink;
            g.font = `700 ${Number(opts.fontSize) || 20}px "Noto Sans", "Liberation Sans", sans-serif`;
            g.textAlign = vertical ? 'left' : 'center';
            g.textBaseline = vertical ? 'middle' : (i % 2 === 0 ? 'bottom' : 'top');
            const ty = vertical ? my : (i % 2 === 0 ? my - 18 : my + 18);
            const tx = vertical ? mx + 20 : mx;
            g.fillText(title, tx, ty);
            if (sub) {
                const prevAlpha = g.globalAlpha;
                g.globalAlpha *= 0.78;
                g.font = `500 ${Math.max(14, (Number(opts.fontSize) || 20) - 4)}px "Noto Sans", "Liberation Sans", sans-serif`;
                g.fillText(sub, tx, vertical ? ty + 22 : (i % 2 === 0 ? ty - 22 : ty + 22));
                g.globalAlpha = prevAlpha;
            }
        }
    }
    g.restore();
}

/* Manim/LEMMiNO-style callout bracket/pointer highlighting a specific target region. */
function calloutBracket(g, x, y, w, h, label, progress = 1, opts = {}) {
    if (!isCtx(g) || !(w > 4) || !(h > 4)) return;
    const p = clamp(Number.isFinite(progress) ? progress : 1, 0, 1);
    if (p <= 0.02) return;
    const color = opts.color || '#facc15';
    const r = Math.min(12, w / 4, h / 4);
    g.save();
    g.globalAlpha *= p;
    g.strokeStyle = color;
    g.lineWidth = Number(opts.lineWidth) || 4;
    g.beginPath();
    if (g.roundRect) g.roundRect(x, y, w, h, r);
    else g.rect(x, y, w, h);
    g.stroke();
    if (label) {
        badge(g, x + w / 2, y - 24, String(label), {
            bg: color,
            color: opts.textColor || '#111111',
            border: opts.border || '#111111',
            fontSize: Number(opts.fontSize) || 20,
            padX: 14,
            padY: 6,
        });
    }
    g.restore();
}

/* TED-Ed / Manim style smooth polygon morph between ptsA and ptsB (u in 0..1). */
function morphPoly(g, ptsA, ptsB, u = 0, opts = {}) {
    if (!isCtx(g) || !Array.isArray(ptsA) || !Array.isArray(ptsB) || ptsA.length < 3 || ptsB.length < 3) return;
    const t = clamp(Number.isFinite(u) ? u : 0, 0, 1);
    const count = Math.max(ptsA.length, ptsB.length);
    const sampleAt = (pts, idx) => {
        const f = (idx / count) * pts.length;
        const i0 = Math.floor(f) % pts.length;
        const i1 = (i0 + 1) % pts.length;
        const frac = f - Math.floor(f);
        const x0 = Number(pts[i0]?.[0]) || 0;
        const y0 = Number(pts[i0]?.[1]) || 0;
        const x1 = Number(pts[i1]?.[0]) || 0;
        const y1 = Number(pts[i1]?.[1]) || 0;
        return [x0 + (x1 - x0) * frac, y0 + (y1 - y0) * frac];
    };
    const morphed = [];
    for (let i = 0; i < count; i++) {
        const a = sampleAt(ptsA, i);
        const b = sampleAt(ptsB, i);
        morphed.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]);
    }
    shadedShape(g, (ctx) => {
        ctx.beginPath();
        ctx.moveTo(morphed[0][0], morphed[0][1]);
        for (let i = 1; i < morphed.length; i++) ctx.lineTo(morphed[i][0], morphed[i][1]);
        ctx.closePath();
    }, opts);
}

let customCaptionStyle = null;
function setCaptionStyle(styleId) {
    if (typeof styleId === 'string' && styleId.trim()) {
        customCaptionStyle = styleId.trim().toLowerCase();
    }
    return customCaptionStyle;
}

/* Multi-style kinetic Shorts captions rendered in the lower-third safe zone.
   Supports: 'off', 'hormozi_gold', 'pill_lime', 'neon_cyan', 'karaoke_coral', 'typewriter_noir', 'bounce_multi'. */
function renderCaptions(ctx, t, env, rawWords, styleOverride = null) {
    if (!isCtx(ctx) || !env || !Array.isArray(rawWords) || !rawWords.length) return;
    const mode = String(
        styleOverride || customCaptionStyle || (typeof window !== 'undefined' && window.__SHORTCLIPR_CAPTION_STYLE__) || 'hormozi_gold'
    ).toLowerCase();
    if (mode === 'off' || mode === 'none' || mode === 'disabled') return;

    if (!rawWords._chunks) {
        const words = [];
        for (let i = 0; i < rawWords.length; i++) {
            const w = rawWords[i];
            if (!w || typeof w !== 'object') continue;
            const text = String(w.word ?? w.text ?? '').trim();
            const start = Number(w.start ?? w.start_time ?? w.startTime);
            const end = Number(w.end ?? w.end_time ?? w.endTime);
            if (!text || !Number.isFinite(start) || !Number.isFinite(end)) continue;
            words.push({ text, start, end: Math.max(start + 0.05, end), idx: words.length });
        }
        const chunks = [];
        let cur = [];
        let curLen = 0;
        for (let i = 0; i < words.length; i++) {
            const w = words[i];
            const prev = cur.length ? cur[cur.length - 1] : null;
            const gap = prev ? w.start - prev.end : 0;
            const endsSentence = prev && /[.!?]$/.test(prev.text);
            if (cur.length >= 3 || (cur.length >= 2 && curLen + w.text.length > 17) || gap > 0.45 || endsSentence) {
                chunks.push({ words: cur, start: cur[0].start, end: cur[cur.length - 1].end });
                cur = [];
                curLen = 0;
            }
            cur.push(w);
            curLen += w.text.length + 1;
        }
        if (cur.length) chunks.push({ words: cur, start: cur[0].start, end: cur[cur.length - 1].end });
        rawWords._chunks = chunks;
    }

    const chunks = rawWords._chunks;
    if (!chunks.length) return;
    let active = null;
    for (let i = 0; i < chunks.length; i++) {
        const ch = chunks[i];
        const nextStart = i + 1 < chunks.length ? chunks[i + 1].start : ch.end + 0.35;
        const visEnd = Math.min(ch.end + 0.25, nextStart);
        if (t >= ch.start && t <= visEnd) {
            active = ch;
            break;
        }
    }
    if (!active) return;

    const [W, H] = env.px || [env.W, env.H];
    const fontSize = Math.round(clamp(W * 0.054, 30, 68));
    const y = Math.round(H * 0.78);

    ctx.save();
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    const fontFamily = mode === 'typewriter_noir'
        ? `"Liberation Mono", "Courier New", monospace`
        : `"Noto Sans", "Liberation Sans", sans-serif`;
    ctx.font = `900 ${fontSize}px ${fontFamily}`;
    ctx.textBaseline = 'middle';
    ctx.textAlign = 'left';
    ctx.lineJoin = 'round';
    ctx.miterLimit = 2;

    const spaceW = ctx.measureText(' ').width * 0.88;
    const bounceColors = ['#fde047', '#38bdf8', '#fb7185', '#4ade80'];
    const items = active.words.map((w, idx) => {
        const label = mode === 'typewriter_noir' ? w.text : w.text.toUpperCase();
        const isCurrent = t >= w.start && t <= w.end + 0.04;
        const isPast = t > w.end + 0.04;
        const isStarted = t >= w.start - 0.02;
        const wordProg = clamp((t - w.start) / Math.max(0.08, w.end - w.start), 0, 1);
        const age = Math.max(0, t - w.start);
        let pop = 1;
        let dy = 0;
        if (mode === 'bounce_multi') {
            pop = isStarted ? 1 + 0.22 * Math.exp(-age * 11) * Math.sin(age * 26) : 0.01;
            dy = isStarted ? -10 * Math.exp(-age * 10) * Math.sin(age * 20) : 14;
        } else if (mode === 'neon_cyan') {
            pop = isCurrent ? 1.08 : 1;
            dy = isCurrent ? -6 * Math.sin(clamp(age / 0.18, 0, 1) * Math.PI) : 0;
        } else if (mode === 'pill_lime') {
            pop = isCurrent ? 1.06 : 1;
        } else {
            pop = isCurrent ? 1 + 0.10 * Math.sin(clamp(age / 0.15, 0, 1) * Math.PI) : 1;
        }
        const width = ctx.measureText(label).width;
        return { label, isCurrent, isPast, isStarted, wordProg, pop, dy, width, colorIdx: (w.idx ?? idx) % bounceColors.length };
    });

    const visibleItems = mode === 'typewriter_noir' ? items.filter((it) => it.isStarted) : items;
    if (!visibleItems.length) {
        ctx.restore();
        return;
    }

    const totalW = items.reduce((s, it) => s + it.width, 0) + spaceW * Math.max(0, items.length - 1);
    const fit = totalW > W * 0.86 ? (W * 0.86) / totalW : 1;
    const blockW = totalW * fit;
    let cursorX = (W - blockW) / 2;

    if (mode === 'karaoke_coral' || mode === 'typewriter_noir' || mode === 'pill_lime') {
        const padX = Math.round(fontSize * 0.52);
        const padY = Math.round(fontSize * 0.36);
        const boxX = cursorX - padX;
        const boxY = y - (fontSize * fit) / 2 - padY;
        const boxW = blockW + padX * 2;
        const boxH = fontSize * fit + padY * 2;
        const rad = mode === 'typewriter_noir' ? 10 : Math.round(boxH * 0.36);
        ctx.save();
        ctx.fillStyle = mode === 'typewriter_noir' ? 'rgba(7, 10, 18, 0.84)' : 'rgba(12, 16, 28, 0.72)';
        ctx.strokeStyle = mode === 'typewriter_noir' ? 'rgba(163, 230, 53, 0.45)' : 'rgba(255, 255, 255, 0.16)';
        ctx.lineWidth = 2;
        ctx.beginPath();
        if (ctx.roundRect) ctx.roundRect(boxX, boxY, boxW, boxH, rad);
        else ctx.rect(boxX, boxY, boxW, boxH);
        ctx.fill();
        ctx.stroke();
        ctx.restore();
    }

    for (let i = 0; i < items.length; i++) {
        const it = items[i];
        const wordW = it.width * fit;
        const cx = cursorX + wordW / 2;
        if (mode === 'typewriter_noir' && !it.isStarted) {
            cursorX += (it.width + spaceW) * fit;
            continue;
        }
        ctx.save();
        ctx.translate(cx, y + it.dy);
        ctx.scale(it.pop * fit, it.pop * fit);
        ctx.translate(-it.width / 2, 0);

        if (mode === 'pill_lime' && it.isCurrent) {
            const pPadX = Math.round(fontSize * 0.24);
            const pPadY = Math.round(fontSize * 0.18);
            ctx.fillStyle = '#bdff32';
            ctx.beginPath();
            if (ctx.roundRect) ctx.roundRect(-pPadX, -fontSize / 2 - pPadY, it.width + pPadX * 2, fontSize + pPadY * 2, Math.round(fontSize * 0.28));
            else ctx.rect(-pPadX, -fontSize / 2 - pPadY, it.width + pPadX * 2, fontSize + pPadY * 2);
            ctx.fill();
            ctx.fillStyle = '#111111';
            ctx.fillText(it.label, 0, 0);
        } else if (mode === 'neon_cyan') {
            ctx.shadowColor = it.isCurrent ? '#ff2e93' : '#00f0ff';
            ctx.shadowBlur = it.isCurrent ? Math.round(fontSize * 0.55) : Math.round(fontSize * 0.22);
            ctx.strokeStyle = '#070a14';
            ctx.lineWidth = Math.max(5, Math.round(fontSize * 0.18));
            ctx.strokeText(it.label, 0, 0);
            ctx.fillStyle = it.isCurrent ? '#00f0ff' : '#f8fafc';
            ctx.fillText(it.label, 0, 0);
        } else if (mode === 'karaoke_coral') {
            ctx.fillStyle = 'rgba(248, 250, 252, 0.45)';
            ctx.fillText(it.label, 0, 0);
            const fillRatio = it.isPast ? 1 : (it.isCurrent ? it.wordProg : 0);
            if (fillRatio > 0.01) {
                ctx.save();
                ctx.beginPath();
                ctx.rect(0, -fontSize, it.width * fillRatio, fontSize * 2);
                ctx.clip();
                ctx.fillStyle = it.isCurrent ? '#ff6b4a' : '#38bdf8';
                ctx.fillText(it.label, 0, 0);
                ctx.restore();
            }
        } else if (mode === 'typewriter_noir') {
            ctx.fillStyle = it.isCurrent ? '#a3e635' : '#f8fafc';
            ctx.fillText(it.label, 0, 0);
            if (it.isCurrent) {
                ctx.fillStyle = '#a3e635';
                ctx.fillRect(it.width + 6, -fontSize * 0.38, Math.max(6, fontSize * 0.16), fontSize * 0.76);
            }
        } else if (mode === 'bounce_multi') {
            ctx.shadowColor = 'rgba(0,0,0,0.5)';
            ctx.shadowBlur = Math.round(fontSize * 0.18);
            ctx.shadowOffsetY = Math.round(fontSize * 0.08);
            ctx.strokeStyle = '#111111';
            ctx.lineWidth = Math.max(6, Math.round(fontSize * 0.22));
            ctx.strokeText(it.label, 0, 0);
            ctx.shadowColor = 'transparent';
            ctx.shadowBlur = 0;
            ctx.fillStyle = it.isCurrent ? bounceColors[it.colorIdx] : '#ffffff';
            ctx.fillText(it.label, 0, 0);
        } else {
            ctx.shadowColor = 'rgba(0,0,0,0.45)';
            ctx.shadowBlur = Math.round(fontSize * 0.18);
            ctx.shadowOffsetY = Math.round(fontSize * 0.08);
            ctx.strokeStyle = '#111111';
            ctx.lineWidth = Math.max(6, Math.round(fontSize * 0.22));
            ctx.strokeText(it.label, 0, 0);
            ctx.shadowColor = 'transparent';
            ctx.shadowBlur = 0;
            ctx.shadowOffsetY = 0;
            ctx.fillStyle = it.isCurrent ? '#facc15' : '#ffffff';
            ctx.fillText(it.label, 0, 0);
        }

        ctx.restore();
        cursorX += (it.width + spaceW) * fit;
    }
    ctx.restore();
}

/* Damped harmonic wobble (for hit reactions, antennas, bells, jelly settle). */
function oscillate(t, start = 0, freq = 14, amp = 1, decay = 4.5) {
    const dt = (Number(t) || 0) - (Number(start) || 0);
    if (dt < 0) return 0;
    return (Number(amp) || 1) * Math.exp(-dt * Math.max(0.1, Number(decay) || 4.5)) * Math.sin(dt * (Number(freq) || 14));
}

/* Hit-stop time remapper: briefly freezes action for `freezeDur` at `at` for punchy impact. */
function hitStop(t, at = 0, freezeDur = 0.08) {
    const time = Number(t) || 0;
    const hit = Number(at) || 0;
    const dur = Math.max(0, Number(freezeDur) || 0.08);
    if (time < hit) return time;
    if (time < hit + dur) return hit;
    return time - dur;
}

/* Ballistic parabolic arc from p0=[x0,y0] to p1=[x1,y1] with peak lift `arcHeight`. */
function parabola(u, p0, p1, arcHeight = 140) {
    const t = clamp(Number.isFinite(u) ? u : 0, 0, 1);
    const x0 = Number(p0?.[0]) || 0, y0 = Number(p0?.[1]) || 0;
    const x1 = Number(p1?.[0]) || 0, y1 = Number(p1?.[1]) || 0;
    const arc = Math.sin(t * Math.PI) * (Number(arcHeight) || 0);
    return [x0 + (x1 - x0) * t, y0 + (y1 - y0) * t - arc];
}

/* True gravity drop onto `groundY` with decaying physical bounces & squash factor. */
function bounceDrop(t, start = 0, dropHeight = 400, groundY = 1100, restitution = 0.52, gravity = 2400) {
    const dt = Math.max(0, (Number(t) || 0) - (Number(start) || 0));
    const h0 = Math.max(1, Number(dropHeight) || 400);
    const gy = Number(groundY) || 1100;
    const gAcc = Math.max(100, Number(gravity) || 2400);
    const e = clamp(Number(restitution) || 0.52, 0.1, 0.85);
    const t0 = Math.sqrt((2 * h0) / gAcc);
    if (dt <= t0) {
        const y = (gy - h0) + 0.5 * gAcc * dt * dt;
        return { y: Math.min(gy, y), squash: dt > t0 - 0.03 ? -0.18 : 0 };
    }
    let rem = dt - t0;
    let v = Math.sqrt(2 * gAcc * h0) * e;
    for (let b = 0; b < 6; b++) {
        const tb = (2 * v) / gAcc;
        if (rem <= tb) {
            const y = gy - (v * rem - 0.5 * gAcc * rem * rem);
            const nearImpact = rem < 0.06 || rem > tb - 0.06;
            const sq = nearImpact ? 0.22 * Math.pow(e, b) : 0;
            return { y: Math.min(gy, y), squash: sq };
        }
        rem -= tb;
        v *= e;
        if (v < 25) break;
    }
    return { y: gy, squash: 0 };
}

/* Zero-ice-skating grounded stride cycle returning foot offsets, hip bob, and lean. */
function strideCycle(t, speed = 5.2, stride = 34, lift = 20) {
    const phase = (Number(t) || 0) * (Number(speed) || 5.2);
    const s = Number(stride) || 34;
    const l = Number(lift) || 20;
    return {
        lx: Math.sin(phase) * s,
        ly: -Math.max(0, Math.cos(phase)) * l,
        rx: Math.sin(phase + Math.PI) * s,
        ry: -Math.max(0, Math.cos(phase + Math.PI)) * l,
        bob: Math.abs(Math.sin(phase)) * (l * 0.35),
        lean: clamp(s / 180, 0, 0.32),
    };
}

/* Hand-drawn / whiteboard / chalkboard sketch path with optional 8fps line boil & pen tip. */
function sketchPath(g, points, seed = 'sketch', opts = {}) {
    if (!isCtx(g) || !Array.isArray(points) || points.length < 2) return;
    const progress = clamp(Number.isFinite(opts.progress) ? opts.progress : 1, 0, 1);
    if (progress <= 0) return;
    const boilStep = opts.boilFps ? Math.floor((Number(opts.t) || 0) * Math.max(1, Number(opts.boilFps))) : 0;
    const rough = Number.isFinite(opts.roughness) ? opts.roughness : 2.8;
    const noiseFn = typeof Motion !== 'undefined' && Motion.noise1 ? Motion.noise1 : (_s, x) => Math.sin(x * 3.7);
    const totalSegs = points.length - 1;
    const maxSeg = totalSegs * progress;

    g.save();
    g.lineCap = 'round';
    g.lineJoin = 'round';
    g.strokeStyle = opts.color || '#1f2937';
    g.lineWidth = Number(opts.width) || 4;
    const passes = clamp(Math.round(Number(opts.passes) || 2), 1, 3);
    let tip = points[0];
    for (let pass = 0; pass < passes; pass++) {
        g.globalAlpha = pass === 0 ? (opts.alpha ?? 0.95) : 0.42;
        g.beginPath();
        for (let i = 0; i < points.length; i++) {
            if (i > maxSeg + 1) break;
            let px = Number(points[i][0]) || 0;
            let py = Number(points[i][1]) || 0;
            if (i > maxSeg && i > 0) {
                const f = maxSeg - Math.floor(maxSeg);
                const x0 = Number(points[i - 1][0]) || 0, y0 = Number(points[i - 1][1]) || 0;
                px = x0 + (px - x0) * f;
                py = y0 + (py - y0) * f;
            }
            const jx = noiseFn(`${seed}_x_${pass}_${boilStep}`, i * 2.1) * rough;
            const jy = noiseFn(`${seed}_y_${pass}_${boilStep}`, i * 2.1) * rough;
            if (i === 0) g.moveTo(px + jx, py + jy);
            else g.lineTo(px + jx, py + jy);
            if (pass === 0) tip = [px + jx, py + jy];
        }
        if (opts.closed && progress >= 0.999) g.closePath();
        g.stroke();
    }
    if (opts.penTip && progress > 0.02 && progress < 0.995) {
        g.globalAlpha = 1;
        g.fillStyle = opts.penColor || '#ef4444';
        g.beginPath();
        g.arc(tip[0], tip[1], (Number(opts.width) || 4) * 1.35, 0, Math.PI * 2);
        g.fill();
    }
    g.restore();
}

/* Soft 3D-on-2D claymorphism shape (outer shadow + clipped inner shadow + top-left specular). */
function clayShape(g, drawPath, opts = {}) {
    if (!isCtx(g) || typeof drawPath !== 'function') return;
    const fill = opts.fill || '#ff8a65';
    shadedShape(g, drawPath, {
        fill,
        stroke: opts.stroke,
        lineWidth: opts.lineWidth || 2,
        shadowColor: opts.shadowColor || 'rgba(15,23,42,0.20)',
        shadowBlur: Number.isFinite(opts.shadowBlur) ? opts.shadowBlur : 22,
        shadowY: Number.isFinite(opts.shadowY) ? opts.shadowY : 12,
        highlight: 'rgba(255,255,255,0.52)',
        highlightWidth: 6,
    });
    g.save();
    drawPath(g);
    g.clip();
    g.strokeStyle = 'rgba(15,23,42,0.18)';
    g.lineWidth = 10;
    g.translate(-2, -4);
    drawPath(g);
    g.stroke();
    g.restore();
}

/* Frosted glassmorphism UI panel with crisp bright rim border. */
function glassCard(g, x, y, w, h, r = 22, opts = {}) {
    if (!isCtx(g) || !(w > 4) || !(h > 4)) return;
    const radius = Math.max(0, Math.min(Number(r) || 0, w / 2, h / 2));
    g.save();
    g.shadowColor = 'rgba(0,0,0,0.24)';
    g.shadowBlur = 24;
    g.shadowOffsetY = 10;
    g.fillStyle = opts.fill || 'rgba(255,255,255,0.14)';
    g.beginPath();
    if (g.roundRect) g.roundRect(x, y, w, h, radius);
    else g.rect(x, y, w, h);
    g.fill();
    g.shadowColor = 'transparent';
    g.shadowBlur = 0;
    g.strokeStyle = opts.border || 'rgba(255,255,255,0.38)';
    g.lineWidth = Number(opts.lineWidth) || 2;
    g.stroke();
    g.restore();
}

/* Sci-fi HUD concentric targeting reticle / radar sweep. */
function hudReticle(g, cx, cy, r, t = 0, opts = {}) {
    if (!isCtx(g) || !(Number(r) > 4)) return;
    const rad = Number(r);
    const color = opts.color || '#38bdf8';
    g.save();
    g.translate(cx, cy);
    g.strokeStyle = color;
    g.globalAlpha *= opts.alpha ?? 0.85;
    g.lineWidth = 2.5;
    g.save();
    g.rotate(t * 0.7);
    g.setLineDash([rad * 0.35, rad * 0.18]);
    g.beginPath(); g.arc(0, 0, rad, 0, Math.PI * 2); g.stroke();
    g.restore();
    g.save();
    g.rotate(-t * 1.1);
    g.setLineDash([rad * 0.16, rad * 0.12]);
    g.beginPath(); g.arc(0, 0, rad * 0.68, 0, Math.PI * 2); g.stroke();
    g.restore();
    if (opts.sweep !== false) {
        g.setLineDash([]);
        g.fillStyle = color;
        g.globalAlpha *= 0.16;
        g.beginPath();
        g.moveTo(0, 0);
        g.arc(0, 0, rad * 0.94, t * 2.2, t * 2.2 + 0.65);
        g.closePath();
        g.fill();
    }
    g.restore();
}

/* Synthwave perspective horizon grid scrolling smoothly with time `t`. */
function neonGrid(g, env, horizonY, t = 0, opts = {}) {
    if (!isCtx(g) || !env) return;
    const hy = Number.isFinite(horizonY) ? horizonY : env.H * 0.56;
    const color = opts.color || '#f472b6';
    const speed = Number(opts.speed) || 1.2;
    g.save();
    g.strokeStyle = color;
    g.lineWidth = 2;
    const cx = env.W / 2;
    const bottomY = env.H * 1.05;
    const spanH = Math.max(20, bottomY - hy);
    // Perspective vertical rays
    for (let i = -8; i <= 8; i++) {
        g.globalAlpha = (1 - Math.abs(i) / 10) * 0.55;
        g.beginPath();
        g.moveTo(cx + i * (env.W * 0.03), hy);
        g.lineTo(cx + i * (env.W * 0.22), bottomY);
        g.stroke();
    }
    // Scrolling horizontal depth lines
    for (let j = 0; j < 10; j++) {
        const u = ((j / 10) + ((Number(t) || 0) * speed * 0.35)) % 1;
        const y = hy + Math.pow(u, 2.2) * spanH;
        g.globalAlpha = clamp(u * 0.75, 0.08, 0.75);
        g.beginPath();
        g.moveTo(0, y);
        g.lineTo(env.W, y);
        g.stroke();
    }
    g.restore();
}

/* Layered organic watercolor pigment wash. */
function watercolorBlob(g, cx, cy, r, seed = 'wc', color = '#38bdf8', alpha = 0.28) {
    if (!isCtx(g) || !(Number(r) > 2)) return;
    const rand = typeof Motion !== 'undefined' && Motion.rng ? Motion.rng(seed) : () => 0.5;
    g.save();
    g.fillStyle = color;
    for (let layer = 0; layer < 3; layer++) {
        g.globalAlpha = clamp(alpha * (0.55 + layer * 0.25), 0, 1);
        g.beginPath();
        const pts = 12;
        for (let i = 0; i <= pts; i++) {
            const a = (i / pts) * Math.PI * 2;
            const rad = r * (0.78 + rand() * 0.34) * (1 - layer * 0.12);
            const px = cx + Math.cos(a) * rad;
            const py = cy + Math.sin(a) * rad;
            if (i === 0) g.moveTo(px, py);
            else g.lineTo(px, py);
        }
        g.closePath();
        g.fill();
    }
    g.restore();
}

function _normPts(points) {
    if (!Array.isArray(points)) return [];
    const out = [];
    for (let i = 0; i < points.length; i++) {
        const p = points[i];
        const x = Array.isArray(p) ? Number(p[0]) : Number(p?.x);
        const y = Array.isArray(p) ? Number(p[1]) : Number(p?.y);
        if (Number.isFinite(x) && Number.isFinite(y)) out.push([x, y]);
    }
    return out;
}

/* Style-neutral Catmull-Rom cubic bezier spline tracer. Traces path on `g` without
   filling or stroking so the caller can fill, stroke, or clip freely. */
function smoothPath(g, points, opts = {}, closedArg = false) {
    if (!isCtx(g)) return;
    const pts = _normPts(points);
    if (pts.length < 2) return;
    const isObj = opts && typeof opts === 'object';
    const closed = isObj ? Boolean(opts.closed) : (typeof opts === 'boolean' ? opts : Boolean(closedArg));
    const rawTension = isObj ? opts.tension : (typeof opts === 'number' ? opts : 0.5);
    const tension = clamp(Number.isFinite(rawTension) ? rawTension : 0.5, 0, 1);
    if (!isObj || opts.begin !== false) g.beginPath();
    g.moveTo(pts[0][0], pts[0][1]);
    if (pts.length === 2) {
        g.lineTo(pts[1][0], pts[1][1]);
        if (closed) g.closePath();
        return;
    }
    const n = pts.length;
    const count = closed ? n : n - 1;
    const k = tension / 3;
    for (let i = 0; i < count; i++) {
        const p0 = pts[(i - 1 + n) % n];
        const p1 = pts[i];
        const p2 = pts[(i + 1) % n];
        const p3 = pts[(i + 2) % n];
        const prev = (!closed && i === 0) ? p1 : p0;
        const next = (!closed && i + 1 === n - 1) ? p2 : p3;
        const cp1x = p1[0] + (p2[0] - prev[0]) * k;
        const cp1y = p1[1] + (p2[1] - prev[1]) * k;
        const cp2x = p2[0] - (next[0] - p1[0]) * k;
        const cp2y = p2[1] - (next[1] - p1[1]) * k;
        g.bezierCurveTo(cp1x, cp1y, cp2x, cp2y, p2[0], p2[1]);
    }
    if (closed) g.closePath();
}

/* Pure arc-length sampler along a multi-point path at normalized progress `u` (0..1).
   Returns { x, y, angle, nx, ny } for animating cells, particles, or arrows along curves. */
function pointOnPath(points, u = 0) {
    const pts = _normPts(points);
    if (!pts.length) return { x: 0, y: 0, angle: 0, nx: 0, ny: -1 };
    if (pts.length === 1) return { x: pts[0][0], y: pts[0][1], angle: 0, nx: 0, ny: -1 };
    const rawU = Number.isFinite(u) ? u : 0;
    const t = (rawU >= 0 && rawU <= 1) ? rawU : (((rawU % 1) + 1) % 1);
    const lengths = [];
    let total = 0;
    for (let i = 1; i < pts.length; i++) {
        const len = Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
        lengths.push(len);
        total += len;
    }
    if (total <= 1e-6) {
        return { x: pts[0][0], y: pts[0][1], angle: 0, nx: 0, ny: -1 };
    }
    const target = t * total;
    let acc = 0;
    for (let i = 0; i < lengths.length; i++) {
        const segLen = lengths[i];
        if (acc + segLen >= target || i === lengths.length - 1) {
            const frac = segLen > 1e-6 ? clamp((target - acc) / segLen, 0, 1) : 0;
            const p0 = pts[i], p1 = pts[i + 1];
            const dx = p1[0] - p0[0], dy = p1[1] - p0[1];
            const angle = Math.atan2(dy, dx);
            return {
                x: p0[0] + dx * frac,
                y: p0[1] + dy * frac,
                angle,
                nx: -Math.sin(angle),
                ny: Math.cos(angle),
            };
        }
        acc += segLen;
    }
    const last = pts[pts.length - 1];
    return { x: last[0], y: last[1], angle: 0, nx: 0, ny: -1 };
}

/* Style-neutral tapered 2-bone limb path builder from root (x0,y0) -> joint (jx,jy) -> tip (ex,ey).
   Traces a closed anatomical contour on `g` so the caller can fill, stroke, or g.clip() internal veins/bones. */
function limbPath(g, x0, y0, jx, jy, ex, ey, w0 = 28, w1 = 22, w2 = 15) {
    if (!isCtx(g)) return;
    const r0 = Math.max(2, (Number(w0) || 28) * 0.5);
    const r1 = Math.max(2, (Number(w1) || 22) * 0.5);
    const r2 = Math.max(1.5, (Number(w2) || 15) * 0.5);
    const a1 = Math.atan2(jy - y0, jx - x0);
    const a2 = Math.atan2(ey - jy, ex - jx);
    const n1x = -Math.sin(a1), n1y = Math.cos(a1);
    const n2x = -Math.sin(a2), n2y = Math.cos(a2);
    let jnx = (n1x + n2x) * 0.5;
    let jny = (n1y + n2y) * 0.5;
    const jLen = Math.hypot(jnx, jny) || 1;
    jnx /= jLen;
    jny /= jLen;

    g.beginPath();
    g.moveTo(x0 + n1x * r0, y0 + n1y * r0);
    g.quadraticCurveTo(jx + jnx * r1, jy + jny * r1, ex + n2x * r2, ey + n2y * r2);
    g.arc(ex, ey, r2, a2 + Math.PI * 0.5, a2 - Math.PI * 0.5, false);
    g.quadraticCurveTo(jx - jnx * r1, jy - jny * r1, x0 - n1x * r0, y0 - n1y * r0);
    g.arc(x0, y0, r0, a1 - Math.PI * 0.5, a1 + Math.PI * 0.5, false);
    g.closePath();
}

function _coverRect(imgW, imgH, W, H, overscan = 1.0) {
    const scale = Math.max(W / Math.max(1, imgW), H / Math.max(1, imgH)) * Math.max(1, overscan);
    const dw = imgW * scale;
    const dh = imgH * scale;
    return { x: (W - dw) * 0.5, y: (H - dh) * 0.5, w: dw, h: dh, scale };
}

function drawShotImage(g, shotIndex, env, opts = {}) {
    if (!isCtx(g)) return false;
    const images = env?.state?.shotImages;
    const img = images ? (images[shotIndex] ?? images[String(shotIndex)]) : null;
    if (!img || !img.width || !img.height) return false;
    const W = Number(env?.W) || 900;
    const H = Number(env?.H) || 1600;
    const zoom = Math.max(1.0, Number(opts.zoom) || 1.04);
    const fx = Ease.clamp(Number.isFinite(opts.focalX) ? opts.focalX : 0.5, 0.05, 0.95);
    const fy = Ease.clamp(Number.isFinite(opts.focalY) ? opts.focalY : 0.45, 0.05, 0.95);
    const panX = Number.isFinite(opts.panX) ? opts.panX : 0;
    const panY = Number.isFinite(opts.panY) ? opts.panY : 0;
    const rot = Number.isFinite(opts.rot) ? opts.rot : 0;
    const rect = _coverRect(img.width, img.height, W, H, 1.02);

    g.save();
    g.translate(W * fx + panX, H * fy + panY);
    if (rot) g.rotate(rot);
    g.scale(zoom, zoom);
    g.translate(-W * fx, -H * fy);
    g.drawImage(img, rect.x, rect.y, rect.w, rect.h);
    g.restore();
    return true;
}

function drawParallaxShot(g, shotIndex, env, t = 0, opts = {}) {
    if (!isCtx(g)) return false;
    const images = env?.state?.shotImages;
    const fgMap = env?.state?.shotForegrounds;
    const bgImg = images ? (images[shotIndex] ?? images[String(shotIndex)]) : null;
    const fgImg = fgMap ? (fgMap[shotIndex] ?? fgMap[String(shotIndex)]) : null;
    if (!bgImg || !bgImg.width || !bgImg.height) return false;

    const W = Number(env?.W) || 900;
    const H = Number(env?.H) || 1600;
    const va = opts.visualAnalysis && typeof opts.visualAnalysis === 'object' ? opts.visualAnalysis : {};
    const dur = Math.max(0.5, Number(opts.duration) || 4.0);
    const u = Ease.inOut(Ease.clamp(t / dur, 0, 1));
    const camMode = String(opts.camera || va.recommended_camera || 'push_in').toLowerCase();

    const fp = va.focal_point && typeof va.focal_point === 'object' ? va.focal_point : {};
    const fx = Ease.clamp(Number.isFinite(opts.focalX) ? opts.focalX : (Number(fp.x) || 0.5), 0.1, 0.9);
    const fy = Ease.clamp(Number.isFinite(opts.focalY) ? opts.focalY : (Number(fp.y) || 0.44), 0.1, 0.9);

    // Depth-weighted parallax speeds from Vision depth_estimates
    const depthLayers = Array.isArray(va.depth_estimates?.layers) ? va.depth_estimates.layers : [];
    const bgSpeed = Number.isFinite(opts.bgSpeed)
        ? opts.bgSpeed
        : (depthLayers.length ? Ease.clamp(Number(depthLayers[0]?.parallax_speed) || 0.4, 0.15, 0.8) : 0.42);
    const fgSpeed = Number.isFinite(opts.fgSpeed)
        ? opts.fgSpeed
        : (depthLayers.length ? Ease.clamp(Number(depthLayers[depthLayers.length - 1]?.parallax_speed) || 1.25, 0.9, 1.65) : 1.25);

    const hasFg = Boolean(fgImg && fgImg.width && fgImg.height);
    const dof = String(va.depth_estimates?.camera_dof || 'medium').toLowerCase();
    const bgBlurPx = hasFg && dof === 'shallow' ? 1.8 : 0;

    // Camera trajectory with guaranteed overscan (zero exposed corners)
    let bgZoom = 1.07;
    let fgZoom = 1.09;
    let panX = 0;
    let panY = 0;
    const maxPanX = W * 0.032;
    const maxPanY = H * 0.024;

    if (camMode === 'push_in') {
        bgZoom = Ease.lerp(1.06, 1.13, u);
        fgZoom = Ease.lerp(1.07, 1.18, u);
        panX = Math.sin(u * Math.PI) * W * 0.008;
    } else if (camMode === 'pull_out') {
        bgZoom = Ease.lerp(1.14, 1.06, u);
        fgZoom = Ease.lerp(1.19, 1.07, u);
        panX = -Math.sin(u * Math.PI) * W * 0.008;
    } else if (camMode === 'pan_left') {
        bgZoom = Ease.lerp(1.10, 1.13, u);
        fgZoom = Ease.lerp(1.12, 1.16, u);
        panX = Ease.lerp(maxPanX, -maxPanX, u);
    } else if (camMode === 'pan_right') {
        bgZoom = Ease.lerp(1.10, 1.13, u);
        fgZoom = Ease.lerp(1.12, 1.16, u);
        panX = Ease.lerp(-maxPanX, maxPanX, u);
    } else if (camMode === 'tilt_up') {
        bgZoom = Ease.lerp(1.09, 1.13, u);
        fgZoom = Ease.lerp(1.11, 1.16, u);
        panY = Ease.lerp(maxPanY, -maxPanY, u);
    } else {
        // drift_focus
        bgZoom = Ease.lerp(1.07, 1.12, u);
        fgZoom = Ease.lerp(1.08, 1.16, u);
        panX = Math.sin(u * Math.PI * 1.2) * W * 0.018;
        panY = Math.cos(u * Math.PI) * H * 0.010;
    }

    const bgRect = _coverRect(bgImg.width, bgImg.height, W, H, 1.02);

    // 1. Background plate (slower parallax)
    g.save();
    if (bgBlurPx > 0) g.filter = `blur(${bgBlurPx}px)`;
    g.translate(W * fx + panX * bgSpeed, H * fy + panY * bgSpeed);
    g.scale(bgZoom, bgZoom);
    g.translate(-W * fx, -H * fy);
    g.drawImage(bgImg, bgRect.x, bgRect.y, bgRect.w, bgRect.h);
    g.restore();

    // 2. Optional midground callback (renders BEHIND the real foreground cutout for true occlusion!)
    if (typeof opts.betweenLayers === 'function') {
        g.save();
        opts.betweenLayers(g, { u, panX, panY, bgZoom, fgZoom, fx, fy, W, H });
        g.restore();
    }

    // 3. Real segmented foreground cutout (faster parallax + subtle breathing anchored to contact/pivot)
    if (hasFg) {
        const fgMask = va.foreground_mask && typeof va.foreground_mask === 'object' ? va.foreground_mask : {};
        const edgeTouch = fgMask.edge_touch && typeof fgMask.edge_touch === 'object' ? fgMask.edge_touch : {};
        const anchors = Array.isArray(va.animation_anchors) ? va.animation_anchors : [];
        const contactAnchor = anchors.find((a) => a && (a.anchor_type === 'ground_contact' || a.anchor_type === 'breathing_center'));
        const ax = Ease.clamp(Number.isFinite(contactAnchor?.x) ? contactAnchor.x : fx, 0.1, 0.9);
        const ay = Ease.clamp(Number.isFinite(contactAnchor?.y) ? contactAnchor.y : (edgeTouch.bottom ? 0.96 : fy), 0.1, 0.98);

        const breath = 1 + Math.sin(t * 2.1) * 0.006;
        const swayX = (edgeTouch.left || edgeTouch.right) ? 0 : Math.sin(t * 1.15) * W * 0.003;
        const swayY = edgeTouch.bottom ? 0 : Math.cos(t * 1.45) * H * 0.0025;
        const fgPanX = (edgeTouch.left || edgeTouch.right) ? panX * 0.85 : panX * fgSpeed;
        const fgPanY = edgeTouch.bottom ? Math.max(0, panY * 0.6) : panY * fgSpeed;

        const fgRect = _coverRect(fgImg.width, fgImg.height, W, H, 1.02);
        g.save();
        g.translate(W * ax + fgPanX + swayX, H * ay + fgPanY + swayY);
        g.scale(fgZoom * breath, fgZoom * breath);
        g.translate(-W * ax, -H * ay);
        g.drawImage(fgImg, fgRect.x, fgRect.y, fgRect.w, fgRect.h);
        g.restore();
    }

    return true;
}

function drawImageAtmosphere(g, env, t = 0, va = {}, opts = {}) {
    if (!isCtx(g)) return;
    const W = Number(env?.W) || 900;
    const H = Number(env?.H) || 1600;
    const fxList = Array.isArray(opts.fx) ? opts.fx : (Array.isArray(va?.recommended_fx) ? va.recommended_fx : ['dust_motes', 'vignette']);
    const ls = va?.light_source && typeof va.light_source === 'object' ? va.light_source : {};
    const lx = Ease.clamp(Number(ls.x) || 0.25, 0.02, 0.98) * W;
    const ly = Ease.clamp(Number(ls.y) || 0.18, 0.02, 0.98) * H;
    const lightColor = typeof ls.color === 'string' && ls.color.startsWith('#') ? ls.color : '#ffe8a3';
    const intensity = String(ls.intensity || 'soft').toLowerCase();
    const alphaMul = intensity === 'strong' ? 1.25 : intensity === 'medium' ? 1.0 : 0.72;
    const horizonY = Ease.clamp(Number(va?.horizon_y) || 0.62, 0.15, 0.9) * H;
    const seed = String(opts.seed || 'atmo_' + (va?.recommended_camera || '0'));

    if (fxList.includes('sunbeams')) {
        const pulse = 0.88 + 0.12 * Math.sin(t * 1.4);
        lightBeam(g, lx, ly, W * 0.68, H * 0.85, 22, W * 0.34, lightColor, 0.16 * alphaMul * pulse);
        lightBeam(g, lx, ly, W * 0.32, H * 0.92, 16, W * 0.24, lightColor, 0.11 * alphaMul * pulse);
    }
    if (fxList.includes('lens_glow')) {
        const pulse = 0.9 + 0.1 * Math.sin(t * 1.9);
        glow(g, lx, ly, Math.min(W, H) * 0.36, lightColor, 0.28 * alphaMul * pulse);
    }
    if (fxList.includes('dust_motes')) {
        particles(g, seed + '_dust', 26, t, { x: 0, y: 0, w: W, h: H * 0.82 }, {
            color: lightColor, minR: 1.5, maxR: 4.0, vy: -14, vx: 8, alpha: 0.35 * alphaMul,
        });
    }
    if (fxList.includes('sparkles')) {
        particles(g, seed + '_spark', 18, t, { x: W * 0.08, y: H * 0.08, w: W * 0.84, h: H * 0.68 }, {
            color: '#fff6d6', minR: 1.5, maxR: 3.5, vy: -22, vx: 4, alpha: 0.55,
        });
    }
    if (fxList.includes('rain')) {
        const rand = Motion.rng(seed + '_rain');
        g.save();
        g.strokeStyle = 'rgba(210,232,255,0.28)';
        g.lineWidth = 1.6;
        for (let i = 0; i < 42; i++) {
            const bx = rand() * (W + 160) - 80;
            const speed = 680 + rand() * 340;
            const by = ((rand() * H + t * speed) % (H + 120)) - 60;
            g.beginPath();
            g.moveTo(bx, by);
            g.lineTo(bx - 14, by + 44);
            g.stroke();
        }
        g.restore();
    }
    if (fxList.includes('snow')) {
        particles(g, seed + '_snow', 36, t, { x: 0, y: 0, w: W, h: H }, {
            color: '#ffffff', minR: 2.0, maxR: 5.5, vy: 58, vx: 14, alpha: 0.55,
        });
    }
    if (fxList.includes('heat_shimmer')) {
        g.save();
        const grad = g.createLinearGradient(0, horizonY - H * 0.08, 0, horizonY + H * 0.10);
        grad.addColorStop(0, 'rgba(255,240,210,0)');
        grad.addColorStop(0.5, `rgba(255,240,210,${(0.10 + 0.04 * Math.sin(t * 3.2)).toFixed(3)})`);
        grad.addColorStop(1, 'rgba(255,240,210,0)');
        g.fillStyle = grad;
        g.fillRect(0, horizonY - H * 0.08, W, H * 0.18);
        g.restore();
    }
    if (fxList.includes('vignette')) {
        g.save();
        const vg = g.createRadialGradient(W * 0.5, H * 0.48, Math.min(W, H) * 0.34, W * 0.5, H * 0.5, Math.max(W, H) * 0.72);
        vg.addColorStop(0, 'rgba(0,0,0,0)');
        vg.addColorStop(1, 'rgba(0,0,0,0.34)');
        g.fillStyle = vg;
        g.fillRect(0, 0, W, H);
        g.restore();
    }
}

window.ShortcliprStyles = Object.freeze({
    mechanismPose,
    palette,
    setCustomPalette,
    paletteIds: Object.freeze(Object.keys(palettes)),
    backdrop,
    paperBackground,
    paperShadow,
    halftone,
    camera,
    cameraRig,
    parallaxLayers,
    drawShotImage,
    drawParallaxShot,
    drawImageAtmosphere,
    spring,
    stagger,
    anticipation,
    oscillate,
    hitStop,
    parabola,
    bounceDrop,
    strideCycle,
    posterize,
    squash,
    solveIK,
    smoothPath,
    pointOnPath,
    limbPath,
    drawLimb,
    drawCharacterRig,
    strokeReveal,
    organicPath,
    sketchPath,
    clayShape,
    glassCard,
    hudReticle,
    neonGrid,
    watercolorBlob,
    lightBeam,
    bloomLayer,
    impactShake,
    speedLines,
    dustBurst,
    impactFlash,
    rackFocus,
    shadedShape,
    glow,
    roundedCard,
    badge,
    zoomLens,
    compareCard,
    graphGrid,
    kineticHighlight,
    animatedChart,
    timelineTrack,
    calloutBracket,
    morphPoly,
    setCaptionStyle,
    renderCaptions,
    flowPath,
    particles,
    postProcess,
    transition,
    pixelSnap,
    ease,
    editorialShape,
    editorialLight,
    isoProject,
    isoBox,
    isoLine,
    paperLayer,
    paperPolygon,
    paperEllipse,
    paperParallax,
});
})();
