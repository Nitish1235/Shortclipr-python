// ShortClipr StudioKit + StudioCam — Pure-Code 14-Language Visual-o-graphy Engine
// Deterministic 30 FPS Canvas 2D primitives (0 external images, 0 Math.random).
// Exposed globally as `StudioKit` and `StudioCam` in player.html and validate-scene.mjs.
(function (root) {
    'use strict';

    // Ensure common Ease aliases always exist for generated scene code
    if (root.Ease && typeof root.Ease === 'object') {
        const E = root.Ease;
        if (!E.clamp) E.clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
        if (!E.outCubic) E.outCubic = (t) => 1 - Math.pow(1 - Math.max(0, Math.min(1, t)), 3);
        if (!E.inOutCubic) E.inOutCubic = (t) => {
            const u = Math.max(0, Math.min(1, t));
            return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
        };
        if (!E.outBack) E.outBack = (t) => {
            const u = Math.max(0, Math.min(1, t));
            const c1 = 1.70158, c3 = c1 + 1;
            return 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2);
        };
        if (!E.outExpo) E.outExpo = (t) => {
            const u = Math.max(0, Math.min(1, t));
            return u === 1 ? 1 : 1 - Math.pow(2, -10 * u);
        };
    }

    const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
    const lerp = (a, b, t) => a + (b - a) * t;
    const hash = (n) => {
        const x = Math.sin(n * 127.1 + 311.7) * 43758.5453123;
        return x - Math.floor(x);
    };

    // Tracks whether the most recently drawn backdrop is light (for auto-contrast banners/cards)
    let _lastBackdropLight = false;
    // Logical canvas of the running film, so widgets clamp to the real frame.
    function stageW() {
        const l = typeof Motion !== 'undefined' && Motion.def && Motion.def.logical;
        return Array.isArray(l) && l[0] > 0 ? l[0] : 1080;
    }
    function stageH() {
        const l = typeof Motion !== 'undefined' && Motion.def && Motion.def.logical;
        return Array.isArray(l) && l[1] > 0 ? l[1] : 1920;
    }
    const fitRange = (v, lo, hi) => (hi < lo ? (lo + hi) / 2 : clamp(v, lo, hi));
    function isHexLight(hex) {
        const s = String(hex || '').replace('#', '').trim();
        if (s.length !== 3 && s.length !== 6) return false;
        const full = s.length === 3 ? s.split('').map((c) => c + c).join('') : s;
        const n = parseInt(full, 16);
        if (!Number.isFinite(n)) return false;
        const r = (n >> 16) & 255, g = (n >> 8) & 255, b = n & 255;
        return (0.299 * r + 0.587 * g + 0.114 * b) > 152;
    }

    function rr(g, x, y, w, h, r) {
        const rad = Math.min(Math.max(0, r), Math.abs(w) * 0.5, Math.abs(h) * 0.5);
        g.beginPath();
        g.moveTo(x + rad, y);
        g.arcTo(x + w, y, x + w, y + h, rad);
        g.arcTo(x + w, y + h, x, y + h, rad);
        g.arcTo(x, y + h, x, y, rad);
        g.arcTo(x, y, x + w, y, rad);
        g.closePath();
    }

    function hexRgba(hex, a) {
        if (!hex || typeof hex !== 'string') return `rgba(255,255,255,${a})`;
        if (hex.startsWith('rgb')) return hex;
        let c = hex.replace('#', '').trim();
        if (c.length === 3) c = c[0] + c[0] + c[1] + c[1] + c[2] + c[2];
        const n = parseInt(c, 16);
        if (Number.isNaN(n)) return `rgba(255,255,255,${a})`;
        return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
    }

    function shadeHex(hex, amt) {
        let c = String(hex || '#888888').replace('#', '').trim();
        if (c.length === 3) c = c[0] + c[0] + c[1] + c[1] + c[2] + c[2];
        const n = parseInt(c, 16);
        if (Number.isNaN(n)) return '#888888';
        const r = clamp(((n >> 16) & 255) + amt, 0, 255);
        const gr = clamp(((n >> 8) & 255) + amt, 0, 255);
        const b = clamp((n & 255) + amt, 0, 255);
        return `rgb(${Math.round(r)},${Math.round(gr)},${Math.round(b)})`;
    }

    // Fit single-line text strictly inside maxWidth by scaling fontSize down smoothly
    function fitFont(g, text, maxWidth, startSize, minSize, weight, family) {
        let sz = startSize;
        const s = String(text || '');
        while (sz > minSize) {
            g.font = `${weight} ${sz}px ${family}`;
            if (g.measureText(s).width <= maxWidth) break;
            sz -= 2;
        }
        g.font = `${weight} ${sz}px ${family}`;
        return sz;
    }

    // Word-wrap text into lines that fit within maxWidth
    function wrapLines(g, text, maxWidth, maxLines = 3) {
        const raw = String(text || '').replace(/\\n/g, '\n');
        const out = [];
        for (const para of raw.split('\n')) {
            const words = para.trim().split(/\s+/).filter(Boolean);
            let cur = '';
            for (const w of words) {
                const cand = cur ? `${cur} ${w}` : w;
                if (g.measureText(cand).width <= maxWidth || !cur) {
                    cur = cand;
                } else {
                    out.push(cur);
                    cur = w;
                    if (out.length >= maxLines) return out;
                }
            }
            if (cur) out.push(cur);
            if (out.length >= maxLines) return out.slice(0, maxLines);
        }
        return out.length ? out : [''];
    }

    // ── StudioCam: 2.5D Virtual Camera Rig with Parallax Depth Planes ──
    const StudioCam = Object.freeze({
        apply(g, env, cam, depth, drawFn) {
            if (typeof depth === 'function') {
                drawFn = depth;
                depth = 1.0;
            }
            if (typeof drawFn !== 'function') return;
            const W = (env && env.W) || 1080;
            const H = (env && env.H) || 1920;
            const cx = W * 0.5, cy = H * 0.5;
            const c = cam || {};
            const d = Number.isFinite(depth) ? depth : 1.0;
            const rx = Number(c.x) || 0;
            const ry = Number(c.y) || 0;
            const isDelta = Math.abs(rx) <= W * 0.28 && Math.abs(ry) <= H * 0.25;
            const tx = isDelta ? rx : (rx - cx);
            const ty = isDelta ? ry : (ry - cy);
            const z = 1 + ((Number.isFinite(c.zoom) ? c.zoom : 1) - 1) * d;
            const rot = (Number(c.rot) || 0) * d;
            g.save();
            g.translate(cx, cy);
            if (rot) g.rotate(rot);
            g.scale(z, z);
            g.translate(-cx - tx * d, -cy - ty * d);
            drawFn(g);
            g.restore();
        },
    });

    // ── 1. UNIFIED 14-LANGUAGE BACKDROP RENDERER ──
    function backdrop(g, env, t = 0, lang = 'editorial', opts = {}) {
        const W = (env && env.W) || 1080;
        const H = (env && env.H) || 1920;
        const time = Number(t) || 0;
        const pal = opts || {};
        g.save();

        if (lang === 'editorial') {
            const bgTop = pal.bg || '#F7F2E7';
            const bgBot = pal.bg2 || shadeHex(bgTop, -0.06);
            _lastBackdropLight = isHexLight(bgTop);
            const ink = pal.ink || (_lastBackdropLight ? '#1C1917' : '#F8FAFC');
            const accent = pal.accent || '#D9381E';
            const grad = g.createLinearGradient(0, 0, 0, H);
            grad.addColorStop(0, bgTop); grad.addColorStop(1, bgBot);
            g.fillStyle = grad; g.fillRect(0, 0, W, H);
            g.fillStyle = hexRgba(ink, 0.055);
            const step = 44, driftY = (time * 6) % step;
            for (let gx = 36; gx < W; gx += step) {
                for (let gy = -step + driftY; gy < H + step; gy += step) g.fillRect(gx, gy, 2.2, 2.2);
            }
            g.fillStyle = hexRgba(ink, 0.03);
            for (let i = 0; i < 200; i++) g.fillRect(hash(i * 3.1) * W, hash(i * 7.7) * H, 2, 2);
            g.fillStyle = accent; g.fillRect(64, 68, 96, 6);
            g.strokeStyle = hexRgba(ink, 0.14); g.lineWidth = 1.5;
            g.beginPath(); g.moveTo(64, 96); g.lineTo(W - 64, 96); g.moveTo(64, H - 96); g.lineTo(W - 64, H - 96); g.stroke();
            const vig = g.createRadialGradient(W * 0.5, H * 0.45, W * 0.25, W * 0.5, H * 0.5, H * 0.72);
            vig.addColorStop(0, 'rgba(0,0,0,0)'); vig.addColorStop(1, _lastBackdropLight ? 'rgba(92,68,42,0.14)' : 'rgba(0,0,0,0.28)');
            g.fillStyle = vig; g.fillRect(0, 0, W, H);

        } else if (lang === 'cartoon_world') {
            roomBackdrop(g, env, time, pal.roomTheme || pal.theme || 'cozy_living_room');

        } else if (lang === 'isometric') {
            const bgTop = pal.bg || '#0F172A';
            const bgMid = pal.bg2 || shadeHex(bgTop, -0.08);
            _lastBackdropLight = isHexLight(bgTop);
            const bg = g.createLinearGradient(0, 0, W, H);
            bg.addColorStop(0, bgTop);
            bg.addColorStop(0.55, bgMid);
            bg.addColorStop(1, shadeHex(bgMid, -0.08));
            g.fillStyle = bg; g.fillRect(0, 0, W, H);
            g.strokeStyle = _lastBackdropLight ? 'rgba(15,23,42,0.09)' : 'rgba(148,163,184,0.10)'; g.lineWidth = 1.5;
            const step = 76;
            for (let i = -20; i <= 32; i++) {
                g.beginPath(); g.moveTo(i * step, 0); g.lineTo(i * step + H * 1.732, H); g.stroke();
                g.beginPath(); g.moveTo(i * step, 0); g.lineTo(i * step - H * 1.732, H); g.stroke();
            }
            if (!_lastBackdropLight) {
                g.save(); g.globalCompositeOperation = 'lighter';
                const gl = g.createRadialGradient(W * 0.5, H * 0.42, 30, W * 0.5, H * 0.48, W * 0.75);
                gl.addColorStop(0, hexRgba(pal.primary || '#38BDF8', 0.16)); gl.addColorStop(1, 'rgba(0,0,0,0)');
                g.fillStyle = gl; g.fillRect(0, 0, W, H); g.restore();
            }

        } else if (lang === 'paper_cutout') {
            const bgTop = pal.bg || '#E8F1F8';
            const bgMid = pal.bg2 || shadeHex(bgTop, -0.06);
            _lastBackdropLight = isHexLight(bgTop);
            const sky = g.createLinearGradient(0, 0, 0, H);
            sky.addColorStop(0, bgTop);
            sky.addColorStop(0.5, bgMid);
            sky.addColorStop(0.82, pal.horizon || shadeHex(bgMid, _lastBackdropLight ? -0.05 : 0.14));
            sky.addColorStop(1, shadeHex(bgMid, -0.10));
            g.fillStyle = sky; g.fillRect(0, 0, W, H);
            g.fillStyle = _lastBackdropLight ? 'rgba(15,23,42,0.025)' : 'rgba(255,248,235,0.035)';
            for (let i = 0; i < 220; i++) g.fillRect(hash(i * 3.1) * W, hash(i * 7.3) * H, 2 + hash(i) * 3, 1.8);
            if (!_lastBackdropLight) {
                for (let i = 0; i < 40; i++) {
                    const sx = hash(i * 5.1) * W, sy = 90 + hash(i * 9.7) * (H * 0.44);
                    const tw = 0.65 + 0.35 * Math.sin(time * 2.2 + i);
                    g.fillStyle = `rgba(254,243,199,${0.78 * tw})`;
                    g.beginPath(); g.arc(sx, sy, i % 7 === 0 ? 5 : 2.5, 0, Math.PI * 2); g.fill();
                }
            }

        } else if (lang === 'whiteboard') {
            const bgTop = pal.bg || '#FCFBF7';
            const bgBot = pal.bg2 || shadeHex(bgTop, -0.04);
            _lastBackdropLight = isHexLight(bgTop);
            const bg = g.createLinearGradient(0, 0, 0, H);
            bg.addColorStop(0, bgTop); bg.addColorStop(1, bgBot);
            g.fillStyle = bg; g.fillRect(0, 0, W, H);
            g.fillStyle = _lastBackdropLight ? 'rgba(30,41,59,0.09)' : 'rgba(226,232,240,0.12)';
            for (let gx = 42; gx < W; gx += 46) {
                for (let gy = 42; gy < H; gy += 46) { g.beginPath(); g.arc(gx, gy, 1.5, 0, Math.PI * 2); g.fill(); }
            }
            const vig = g.createRadialGradient(W * 0.5, H * 0.5, W * 0.3, W * 0.5, H * 0.5, H * 0.72);
            vig.addColorStop(0, 'rgba(0,0,0,0)'); vig.addColorStop(1, _lastBackdropLight ? 'rgba(120,100,72,0.10)' : 'rgba(0,0,0,0.24)');
            g.fillStyle = vig; g.fillRect(0, 0, W, H);

        } else if (lang === 'blueprint_schematic') {
            const bgTop = pal.bg || '#0A2240';
            const bgMid = pal.bg2 || shadeHex(bgTop, 0.08);
            _lastBackdropLight = isHexLight(bgTop);
            const gridCol = _lastBackdropLight ? '#1E3A8A' : '#7DD3FC';
            const bg = g.createLinearGradient(0, 0, 0, H);
            bg.addColorStop(0, bgTop); bg.addColorStop(0.55, bgMid); bg.addColorStop(1, shadeHex(bgTop, -0.06));
            g.fillStyle = bg; g.fillRect(0, 0, W, H);
            g.strokeStyle = hexRgba(gridCol, 0.09); g.lineWidth = 1;
            for (let x = 0; x <= W; x += 36) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H); g.stroke(); }
            for (let y = 0; y <= H; y += 36) { g.beginPath(); g.moveTo(0, y); g.lineTo(W, y); g.stroke(); }
            g.strokeStyle = hexRgba(gridCol, 0.19); g.lineWidth = 1.6;
            for (let x = 0; x <= W; x += 144) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H); g.stroke(); }
            for (let y = 0; y <= H; y += 144) { g.beginPath(); g.moveTo(0, y); g.lineTo(W, y); g.stroke(); }
            g.strokeStyle = hexRgba(gridCol, 0.45); g.lineWidth = 2.5; g.strokeRect(36, 36, W - 72, H - 72);
            g.strokeStyle = hexRgba(gridCol, 0.22); g.lineWidth = 1.2; g.strokeRect(46, 46, W - 92, H - 92);
            g.fillStyle = hexRgba(gridCol, 0.62); g.font = '700 16px ui-monospace, monospace';
            g.textAlign = 'right'; g.textBaseline = 'bottom';
            g.fillText(pal.stamp || 'SCALE 1:24  //  CAD REV 04', W - 58, H - 56);

        } else if (lang === 'tech_glass') {
            const bgTop = pal.bg || '#050814';
            const bgMid = pal.bg2 || shadeHex(bgTop, -0.06);
            _lastBackdropLight = isHexLight(bgTop);
            const bg = g.createLinearGradient(0, 0, 0, H);
            bg.addColorStop(0, bgTop); bg.addColorStop(0.55, bgMid); bg.addColorStop(1, shadeHex(bgMid, -0.05));
            g.fillStyle = bg; g.fillRect(0, 0, W, H);
            if (!_lastBackdropLight) {
                g.save(); g.globalCompositeOperation = 'lighter';
                const cone = g.createRadialGradient(W * 0.5, H * 0.14, 15, W * 0.5, H * 0.28, W * 0.85);
                cone.addColorStop(0, hexRgba(pal.primary || '#38BDF8', 0.22));
                cone.addColorStop(0.5, hexRgba(pal.accent || '#818CF8', 0.10));
                cone.addColorStop(1, 'rgba(0,0,0,0)');
                g.fillStyle = cone; g.fillRect(0, 0, W, H); g.restore();
            } else {
                const soft = g.createRadialGradient(W * 0.5, H * 0.18, 20, W * 0.5, H * 0.3, W * 0.8);
                soft.addColorStop(0, hexRgba(pal.primary || '#2563EB', 0.10));
                soft.addColorStop(1, 'rgba(255,255,255,0)');
                g.fillStyle = soft; g.fillRect(0, 0, W, H);
            }
            g.fillStyle = _lastBackdropLight ? 'rgba(15,23,42,0.10)' : 'rgba(148,163,184,0.14)';
            for (let gx = 42; gx < W; gx += 48) {
                for (let gy = 48; gy < H; gy += 48) { g.beginPath(); g.arc(gx, gy, 1.4, 0, Math.PI * 2); g.fill(); }
            }

        } else if (lang === 'comic_pop') {
            const bgTop = pal.bg || '#FFF7E0';
            const bgBot = pal.bg2 || shadeHex(bgTop, -0.08);
            _lastBackdropLight = isHexLight(bgTop);
            const bg = g.createLinearGradient(0, 0, W, H);
            bg.addColorStop(0, bgTop); bg.addColorStop(1, bgBot);
            g.fillStyle = bg; g.fillRect(0, 0, W, H);
            g.fillStyle = hexRgba(pal.accent || '#FF3B5C', _lastBackdropLight ? 0.18 : 0.92);
            g.beginPath(); g.moveTo(0, H * 0.28); g.lineTo(W, H * 0.14); g.lineTo(W, H * 0.62); g.lineTo(0, H * 0.76); g.closePath();
            g.fill(); g.strokeStyle = '#0B0914'; g.lineWidth = _lastBackdropLight ? 6 : 10; g.stroke();
            g.fillStyle = _lastBackdropLight ? 'rgba(15,23,42,0.08)' : 'rgba(255,230,0,0.16)';
            for (let r = 0; r < 15; r++) {
                for (let c = 0; c < 13; c++) {
                    g.beginPath(); g.arc(36 + c * 32, 36 + r * 32, Math.max(1.2, 5.2 - r * 0.28), 0, Math.PI * 2); g.fill();
                }
            }
            g.strokeStyle = pal.highlight || (_lastBackdropLight ? '#0B0914' : '#FFE600'); g.lineWidth = 10; g.strokeRect(24, 24, W - 48, H - 48);

        } else if (lang === 'noir_documentary') {
            const bgTop = pal.bg || '#0D0C0B';
            const bgMid = pal.bg2 || shadeHex(bgTop, 0.08);
            _lastBackdropLight = isHexLight(bgTop);
            const bg = g.createLinearGradient(0, 0, 0, H);
            bg.addColorStop(0, bgTop); bg.addColorStop(0.5, bgMid); bg.addColorStop(1, shadeHex(bgTop, -0.06));
            g.fillStyle = bg; g.fillRect(0, 0, W, H);
            g.fillStyle = 'rgba(245,222,179,0.035)';
            for (let i = 0; i < 280; i++) g.fillRect(hash(i * 4.1) * W, hash(i * 9.3) * H, 2.4, 2.4);
            g.save(); g.globalCompositeOperation = 'lighter';
            const beam = g.createRadialGradient(W * 0.48, H * 0.38, 30, W * 0.5, H * 0.48, H * 0.58);
            beam.addColorStop(0, 'rgba(245,214,158,0.16)'); beam.addColorStop(0.55, 'rgba(180,130,72,0.06)'); beam.addColorStop(1, 'rgba(0,0,0,0)');
            g.fillStyle = beam; g.fillRect(0, 0, W, H);
            for (let i = 0; i < 32; i++) {
                const dx = (hash(i * 2.7) * W + time * 12) % W;
                const dy = (hash(i * 6.3) * H - time * 8 + H) % H;
                g.fillStyle = 'rgba(255,235,195,0.26)';
                g.beginPath(); g.arc(dx, dy, 1.5 + hash(i) * 2.2, 0, Math.PI * 2); g.fill();
            }
            g.restore();
            g.strokeStyle = 'rgba(245,222,179,0.22)'; g.lineWidth = 2; g.strokeRect(42, 42, W - 84, H - 84);
            g.fillStyle = 'rgba(220,38,38,0.88)'; g.beginPath(); g.arc(78, 76, 7, 0, Math.PI * 2); g.fill();
            g.fillStyle = 'rgba(245,222,179,0.72)'; g.font = '700 18px ui-monospace, monospace';
            g.textAlign = 'left'; g.textBaseline = 'middle';
            g.fillText(pal.caseFile || 'CASE FILE // ARCHIVE', 98, 77);

        } else if (lang === 'anatomical_bio') {
            const bgTop = pal.bg || '#1A0B18';
            const bgMid = pal.bg2 || shadeHex(bgTop, -0.06);
            _lastBackdropLight = isHexLight(bgTop);
            const bg = g.createLinearGradient(0, 0, W * 0.3, H);
            bg.addColorStop(0, bgTop);
            bg.addColorStop(0.5, bgMid);
            bg.addColorStop(1, shadeHex(bgMid, -0.08));
            g.fillStyle = bg; g.fillRect(0, 0, W, H);
            if (!_lastBackdropLight) {
                g.save(); g.globalCompositeOperation = 'lighter';
                const glow1 = g.createRadialGradient(W * 0.5, H * 0.44, 20, W * 0.5, H * 0.44, W * 0.72);
                glow1.addColorStop(0, hexRgba(pal.accent || '#FB7185', 0.22));
                glow1.addColorStop(0.55, hexRgba(pal.primary || '#2DD4BF', 0.10));
                glow1.addColorStop(1, 'rgba(0,0,0,0)');
                g.fillStyle = glow1; g.fillRect(0, 0, W, H);
                g.restore();
            }
            for (let i = 0; i < 24; i++) {
                const cx = (hash(i * 3.9) * W + Math.sin(time * 0.7 + i) * 24 + W) % W;
                const cy = (hash(i * 7.1) * H - time * (8 + (i % 3) * 5) + H * 2) % H;
                const cr = 18 + hash(i * 2.3) * 34;
                const col = i % 3 === 0 ? (pal.primary || '#0D9488') : (pal.accent || '#E11D48');
                g.fillStyle = hexRgba(col, _lastBackdropLight ? 0.06 : 0.08);
                g.strokeStyle = hexRgba(col, _lastBackdropLight ? 0.16 : 0.22); g.lineWidth = 2;
                g.beginPath(); g.arc(cx, cy, cr, 0, Math.PI * 2); g.fill(); g.stroke();
                g.fillStyle = hexRgba(col, _lastBackdropLight ? 0.12 : 0.18);
                g.beginPath(); g.arc(cx - cr * 0.2, cy - cr * 0.15, cr * 0.28, 0, Math.PI * 2); g.fill();
            }

        } else if (lang === 'retro_pixel_arcade') {
            const bgTop = pal.bg || '#09061C';
            const bgMid = pal.bg2 || shadeHex(bgTop, 0.10);
            _lastBackdropLight = isHexLight(bgTop);
            g.imageSmoothingEnabled = false;
            const bg = g.createLinearGradient(0, 0, 0, H);
            bg.addColorStop(0, bgTop); bg.addColorStop(0.6, bgMid); bg.addColorStop(1, bgTop);
            g.fillStyle = bg; g.fillRect(0, 0, W, H);
            g.strokeStyle = 'rgba(236,72,153,0.22)'; g.lineWidth = 2;
            const hy = H * 0.68;
            for (let i = -8; i <= 8; i++) {
                g.beginPath(); g.moveTo(W * 0.5 + i * 38, hy); g.lineTo(W * 0.5 + i * 210, H); g.stroke();
            }
            for (let r = 0; r < 10; r++) {
                const f = Math.pow((r + ((time * 1.4) % 1)) / 10, 1.6);
                const gy = hy + f * (H - hy);
                g.beginPath(); g.moveTo(0, gy); g.lineTo(W, gy); g.stroke();
            }
            for (let i = 0; i < 48; i++) {
                const sx = Math.floor(hash(i * 5.7) * (W / 8)) * 8;
                const sy = Math.floor(hash(i * 8.3) * (hy / 8)) * 8;
                g.fillStyle = i % 3 === 0 ? '#22D3EE' : i % 5 === 0 ? '#FDE047' : '#FFFFFF';
                g.fillRect(sx, sy, 6, 6);
            }
            g.fillStyle = 'rgba(0,0,0,0.16)';
            for (let y = 0; y < H; y += 6) g.fillRect(0, y, W, 2);
            g.fillStyle = '#22D3EE'; g.font = '900 22px ui-monospace, monospace';
            g.textAlign = 'left'; g.textBaseline = 'top';
            g.fillText(pal.hudLeft || '1UP  009420', 48, 42);
            g.textAlign = 'right'; g.fillStyle = '#FDE047';
            g.fillText(pal.hudRight || 'HI-SCORE  999999', W - 48, 42);

        } else if (lang === 'minimal_kinetic_type') {
            const bgCol = pal.bg || (pal.dark === true ? '#0B0B0D' : '#F4F1EA');
            _lastBackdropLight = pal.dark !== undefined ? pal.dark !== true : isHexLight(bgCol);
            g.fillStyle = bgCol;
            g.fillRect(0, 0, W, H);
            const ink = _lastBackdropLight ? '#111111' : '#F8F7F4';
            const accent = pal.accent || '#E63946';
            g.strokeStyle = hexRgba(ink, 0.14); g.lineWidth = 1.5;
            g.beginPath();
            g.moveTo(72, 110); g.lineTo(W - 72, 110);
            g.moveTo(72, H - 110); g.lineTo(W - 72, H - 110);
            g.moveTo(72, 110); g.lineTo(72, H - 110);
            g.stroke();
            g.fillStyle = accent;
            g.fillRect(72, 92, 140, 12);

        } else if (lang === 'storybook_myth') {
            _lastBackdropLight = false;
            const seaY = H * 0.69;
            const sky = g.createLinearGradient(0, 0, 0, seaY);
            sky.addColorStop(0, pal.bg || '#1C1535');
            sky.addColorStop(0.42, pal.bg2 || '#5B2A5A');
            sky.addColorStop(0.78, pal.horizon || '#E07A5F');
            sky.addColorStop(1, '#F4C078');
            g.fillStyle = sky; g.fillRect(0, 0, W, seaY);

            // Glowing golden sun orb resting at the horizon
            const sx = W * 0.5, sy = seaY - 12;
            g.save(); g.globalCompositeOperation = 'lighter';
            const sg = g.createRadialGradient(sx, sy, 28, sx, sy, 420);
            sg.addColorStop(0, 'rgba(255,244,200,0.82)');
            sg.addColorStop(0.42, 'rgba(244,162,97,0.32)');
            sg.addColorStop(1, 'rgba(0,0,0,0)');
            g.fillStyle = sg; g.beginPath(); g.arc(sx, sy, 420, 0, Math.PI * 2); g.fill();
            g.restore();

            // Distant misty mountains above the horizon
            const ridge = (yBase, amp, col, seed) => {
                g.fillStyle = col; g.beginPath(); g.moveTo(0, seaY + 20); g.lineTo(0, yBase);
                for (let x = 0; x <= W; x += 36) {
                    const y = yBase - Math.abs(Math.sin(x * 0.004 + seed) * amp) - Math.cos(x * 0.009 - seed) * (amp * 0.3);
                    g.lineTo(x, y);
                }
                g.lineTo(W, seaY + 20); g.closePath(); g.fill();
            };
            ridge(seaY - 18, 110, '#3B234A', 1.2);

            // Shimmering sunset sea / water plane below horizon (so ships sit ON water, never floating!)
            const sea = g.createLinearGradient(0, seaY, 0, H);
            sea.addColorStop(0, '#462646');
            sea.addColorStop(0.35, '#251535');
            sea.addColorStop(1, '#120A1E');
            g.fillStyle = sea; g.fillRect(0, seaY, W, H - seaY);
            // Golden sun reflection shimmer on water
            g.save(); g.globalCompositeOperation = 'lighter';
            for (let i = 0; i < 16; i++) {
                const ry = seaY + 14 + i * 24;
                const rw = Math.max(36, 260 - i * 13) + Math.sin(time * 2.2 + i) * 22;
                g.fillStyle = `rgba(254,230,165,${0.28 - i * 0.015})`;
                rr(g, sx - rw * 0.5, ry, rw, 5, 3); g.fill();
            }
            g.restore();

            // Floating golden embers / fireflies
            g.save(); g.globalCompositeOperation = 'lighter';
            for (let i = 0; i < 26; i++) {
                const fx = (hash(i * 4.7) * W + Math.sin(time * 1.1 + i) * 30 + W) % W;
                const fy = (H * 0.35 + hash(i * 9.1) * H * 0.55 - time * 16 + H) % H;
                const fl = 0.5 + 0.5 * Math.sin(time * 3.5 + i * 2.1);
                g.fillStyle = `rgba(254,240,138,${0.65 * fl})`;
                g.beginPath(); g.arc(fx, fy, 3 + hash(i) * 3, 0, Math.PI * 2); g.fill();
            }
            g.restore();

        } else if (lang === 'cosmos') {
            _lastBackdropLight = false;
            const sky = g.createLinearGradient(0, 0, W * 0.3, H);
            sky.addColorStop(0, pal.bg || '#060818');
            sky.addColorStop(0.52, pal.bg2 || '#13163A');
            sky.addColorStop(1, '#070614');
            g.fillStyle = sky; g.fillRect(0, 0, W, H);
            g.save(); g.globalCompositeOperation = 'lighter';
            const nebulae = [
                { x: W * 0.22 + Math.sin(time * 0.35) * 28, y: H * 0.24, r: W * 0.68, col: pal.secondary || '#9333EA', a: 0.24 },
                { x: W * 0.80 + Math.cos(time * 0.28) * 24, y: H * 0.66, r: W * 0.62, col: pal.primary || '#38BDF8', a: 0.20 },
                { x: W * 0.48, y: H * 0.44 + Math.sin(time * 0.22) * 18, r: W * 0.52, col: pal.accent || '#FFB703', a: 0.11 },
            ];
            for (const n of nebulae) {
                const ng = g.createRadialGradient(n.x, n.y, 10, n.x, n.y, n.r);
                ng.addColorStop(0, hexRgba(n.col, n.a));
                ng.addColorStop(0.5, hexRgba(n.col, n.a * 0.35));
                ng.addColorStop(1, 'rgba(0,0,0,0)');
                g.fillStyle = ng; g.fillRect(0, 0, W, H);
            }
            g.restore();
            for (let i = 0; i < 140; i++) {
                const layer = i % 3;
                const speed = layer === 0 ? 4 : layer === 1 ? 10 : 18;
                const sx = (hash(i * 1.73) * W + time * speed * 0.35) % W;
                const sy = (hash(i * 4.91) * H - time * speed * 0.12 + H) % H;
                const tw = 0.55 + 0.45 * Math.sin(time * (1.8 + hash(i) * 3.0) + i * 2.1);
                const col = i % 11 === 0 ? '#FFE7A3' : i % 7 === 0 ? '#BAE6FD' : '#FFFFFF';
                g.fillStyle = hexRgba(col, (0.35 + layer * 0.2) * tw);
                g.beginPath(); g.arc(sx, sy, layer === 0 ? 1.1 : layer === 1 ? 1.8 : 2.6, 0, Math.PI * 2); g.fill();
                if (i % 19 === 0) {
                    g.save(); g.globalCompositeOperation = 'lighter';
                    g.strokeStyle = hexRgba(col, 0.45 * tw); g.lineWidth = 1.4;
                    const fl = 10 + 5 * tw;
                    g.beginPath(); g.moveTo(sx - fl, sy); g.lineTo(sx + fl, sy); g.moveTo(sx, sy - fl); g.lineTo(sx, sy + fl); g.stroke();
                    g.restore();
                }
            }
            const vig = g.createRadialGradient(W * 0.5, H * 0.48, W * 0.28, W * 0.5, H * 0.5, H * 0.72);
            vig.addColorStop(0, 'rgba(0,0,0,0)'); vig.addColorStop(1, 'rgba(3,4,12,0.55)');
            g.fillStyle = vig; g.fillRect(0, 0, W, H);
        } else {
            // Unknown or placeholder language: a quiet palette field, never a starfield.
            const bgTop = pal.bg || '#F4EFE6';
            const bgBot = pal.bg2 || shadeHex(bgTop, -0.08);
            _lastBackdropLight = isHexLight(bgTop);
            const field = g.createLinearGradient(0, 0, 0, H);
            field.addColorStop(0, bgTop); field.addColorStop(1, bgBot);
            g.fillStyle = field; g.fillRect(0, 0, W, H);
            const ground = g.createLinearGradient(0, H * 0.68, 0, H);
            ground.addColorStop(0, 'rgba(0,0,0,0)');
            ground.addColorStop(1, _lastBackdropLight ? 'rgba(70,52,36,0.16)' : 'rgba(0,0,0,0.28)');
            g.fillStyle = ground; g.fillRect(0, H * 0.68, W, H * 0.32);
        }
        g.restore();
    }

    // ── 2. CARTOON INTERIOR / OUTDOOR WORLDS ──
    function roomBackdrop(g, env, t = 0, theme = 'cozy_living_room') {
        const W = (env && env.W) || 1080, H = (env && env.H) || 1920;
        const floorY = H * 0.72, ink = '#23192D';
        _lastBackdropLight = theme !== 'night_bedroom';
        g.save();
        if (theme === 'sunny_park') {
            const sky = g.createLinearGradient(0, 0, 0, floorY);
            sky.addColorStop(0, '#38BDF8'); sky.addColorStop(0.6, '#7DD3FC'); sky.addColorStop(1, '#FEF3C7');
            g.fillStyle = sky; g.fillRect(0, 0, W, H);
            const sunX = W * 0.82, sunY = H * 0.16;
            const sg = g.createRadialGradient(sunX, sunY, 20, sunX, sunY, 250);
            sg.addColorStop(0, 'rgba(254,240,138,0.95)'); sg.addColorStop(0.35, 'rgba(253,224,71,0.35)'); sg.addColorStop(1, 'rgba(253,224,71,0)');
            g.fillStyle = sg; g.beginPath(); g.arc(sunX, sunY, 250, 0, Math.PI * 2); g.fill();
            g.fillStyle = '#FEF08A'; g.beginPath(); g.arc(sunX, sunY, 52, 0, Math.PI * 2); g.fill();
            const cloud = (cx, cy, sc) => {
                g.save(); g.translate(cx, cy); g.scale(sc, sc);
                g.fillStyle = 'rgba(255,255,255,0.92)';
                g.beginPath(); g.arc(-46, 8, 30, 0, Math.PI * 2); g.arc(-10, -10, 42, 0, Math.PI * 2); g.arc(36, -2, 34, 0, Math.PI * 2); g.arc(62, 14, 24, 0, Math.PI * 2); g.fill();
                g.restore();
            };
            cloud((180 + t * 14) % (W + 240) - 120, H * 0.15, 1.15);
            cloud((640 + t * 9) % (W + 240) - 120, H * 0.24, 0.85);
            g.fillStyle = '#4ADE80';
            g.beginPath(); g.moveTo(0, floorY - 60); g.quadraticCurveTo(W * 0.28, floorY - 210, W * 0.56, floorY - 95); g.quadraticCurveTo(W * 0.82, floorY - 190, W, floorY - 80); g.lineTo(W, H); g.lineTo(0, H); g.closePath(); g.fill();
            const grass = g.createLinearGradient(0, floorY - 40, 0, H);
            grass.addColorStop(0, '#22C55E'); grass.addColorStop(1, '#15803D');
            g.fillStyle = grass; g.beginPath(); g.moveTo(0, floorY - 20); g.quadraticCurveTo(W * 0.5, floorY - 75, W, floorY - 10); g.lineTo(W, H); g.lineTo(0, H); g.closePath(); g.fill();
            g.fillStyle = '#E7D7B9';
            g.beginPath(); g.moveTo(W * 0.34, H); g.quadraticCurveTo(W * 0.44, floorY + 120, W * 0.52, floorY - 38); g.lineTo(W * 0.60, floorY - 38); g.quadraticCurveTo(W * 0.62, floorY + 130, W * 0.78, H); g.closePath(); g.fill();
        } else if (theme === 'night_bedroom') {
            const wall = g.createLinearGradient(0, 0, 0, floorY);
            wall.addColorStop(0, '#171C36'); wall.addColorStop(1, '#252B4D');
            g.fillStyle = wall; g.fillRect(0, 0, W, floorY);
            g.fillStyle = '#1E2340'; g.fillRect(0, floorY - 110, W, 110);
            const floor = g.createLinearGradient(0, floorY, 0, H);
            floor.addColorStop(0, '#2B2235'); floor.addColorStop(1, '#16111F');
            g.fillStyle = floor; g.fillRect(0, floorY, W, H - floorY);
            const wx = 120, wy = 340, ww = 300, wh = 390;
            g.fillStyle = '#0B1026'; rr(g, wx, wy, ww, wh, 14); g.fill();
            g.fillStyle = '#FEF08A'; g.beginPath(); g.arc(wx + 215, wy + 95, 34, 0, Math.PI * 2); g.fill();
            g.fillStyle = '#0B1026'; g.beginPath(); g.arc(wx + 230, wy + 86, 30, 0, Math.PI * 2); g.fill();
            g.strokeStyle = '#3B4268'; g.lineWidth = 14; rr(g, wx, wy, ww, wh, 14); g.stroke();
            g.lineWidth = 8; g.beginPath(); g.moveTo(wx + ww * 0.5, wy); g.lineTo(wx + ww * 0.5, wy + wh); g.moveTo(wx, wy + wh * 0.55); g.lineTo(wx + ww, wy + wh * 0.55); g.stroke();
            g.fillStyle = '#312E81'; g.beginPath(); g.ellipse(W * 0.5, floorY + 180, 390, 95, 0, 0, Math.PI * 2); g.fill();
        } else {
            const wall = g.createLinearGradient(0, 0, 0, floorY);
            wall.addColorStop(0, '#FDF3E1'); wall.addColorStop(1, '#F5DEC0');
            g.fillStyle = wall; g.fillRect(0, 0, W, floorY);
            g.fillStyle = '#EFE0C9'; g.fillRect(0, floorY - 125, W, 125);
            const floor = g.createLinearGradient(0, floorY, 0, H);
            floor.addColorStop(0, '#C98F5B'); floor.addColorStop(1, '#9A6338');
            g.fillStyle = floor; g.fillRect(0, floorY, W, H - floorY);
            g.strokeStyle = ink; g.lineWidth = 4; g.beginPath(); g.moveTo(0, floorY); g.lineTo(W, floorY); g.stroke();
            g.fillStyle = '#E07A5F'; g.beginPath(); g.ellipse(W * 0.5, floorY + 195, 420, 108, 0, 0, Math.PI * 2); g.fill();
            g.strokeStyle = '#F2CC8F'; g.lineWidth = 8; g.beginPath(); g.ellipse(W * 0.5, floorY + 195, 378, 92, 0, 0, Math.PI * 2); g.stroke();
            const wx = 96, wy = 350, ww = 310, wh = 420;
            const wsky = g.createLinearGradient(wx, wy, wx, wy + wh);
            wsky.addColorStop(0, '#60A5FA'); wsky.addColorStop(1, '#DBEAFE');
            g.fillStyle = wsky; rr(g, wx, wy, ww, wh, 14); g.fill();
            g.strokeStyle = '#FFFFFF'; g.lineWidth = 14; rr(g, wx, wy, ww, wh, 14); g.stroke();
            g.strokeStyle = ink; g.lineWidth = 4; rr(g, wx - 7, wy - 7, ww + 14, wh + 14, 18); g.stroke();
            g.save(); g.globalCompositeOperation = 'lighter';
            const beam = g.createLinearGradient(wx + 120, wy + 80, wx + 540, floorY + 260);
            beam.addColorStop(0, 'rgba(255,248,214,0.30)'); beam.addColorStop(1, 'rgba(255,248,214,0)');
            g.fillStyle = beam; g.beginPath(); g.moveTo(wx + 20, wy + 20); g.lineTo(wx + ww - 20, wy + 20); g.lineTo(wx + ww + 340, floorY + 280); g.lineTo(wx + 120, floorY + 280); g.closePath(); g.fill();
            g.restore();
            g.fillStyle = '#8D5B34'; rr(g, 560, 450, 410, 22, 6); g.fill(); g.strokeStyle = ink; g.lineWidth = 3.5; g.stroke();
            const books = [[18, 32, 86, '#E07A5F'], [54, 26, 74, '#3D405B'], [84, 34, 92, '#81B29A'], [122, 28, 78, '#F2CC8F']];
            for (const [bx, bw, bh, bc] of books) { g.fillStyle = bc; rr(g, 560 + bx, 450 - bh, bw, bh, 5); g.fill(); g.stroke(); }
        }
        g.restore();
    }

    // ── 3. COSMIC / PHYSICS / EDITORIAL / TECH PRIMITIVES ──
    function sphere3D(g, x, y, r, opts = {}) {
        const rimColor = opts.rimColor || '#7DD3FC';
        const outerGlow = opts.outerGlow ?? 0.35;
        g.save(); g.translate(x, y);
        if (outerGlow > 0) {
            g.save(); g.globalCompositeOperation = 'lighter';
            const halo = g.createRadialGradient(0, 0, r * 0.78, 0, 0, r * 1.52);
            halo.addColorStop(0, hexRgba(rimColor, outerGlow)); halo.addColorStop(1, 'rgba(0,0,0,0)');
            g.fillStyle = halo; g.beginPath(); g.arc(0, 0, r * 1.52, 0, Math.PI * 2); g.fill(); g.restore();
        }
        g.save(); g.beginPath(); g.arc(0, 0, r, 0, Math.PI * 2); g.clip();
        const base = g.createRadialGradient(-r * 0.34, -r * 0.34, r * 0.08, 0, 0, r * 1.15);
        base.addColorStop(0, opts.litColor || '#38BDF8');
        base.addColorStop(0.52, opts.midColor || '#1D4ED8');
        base.addColorStop(1, opts.darkColor || '#091128');
        g.fillStyle = base; g.fillRect(-r, -r, r * 2, r * 2);
        if (typeof opts.drawSurface === 'function') opts.drawSurface(g, r);
        const term = g.createRadialGradient(-r * 0.42, -r * 0.38, r * 0.55, 0, 0, r * 1.12);
        term.addColorStop(0, 'rgba(0,0,0,0)'); term.addColorStop(1, 'rgba(2,4,14,0.78)');
        g.fillStyle = term; g.fillRect(-r, -r, r * 2, r * 2);
        g.restore();
        if ((opts.rimAlpha ?? 0.65) > 0) {
            g.save(); g.globalCompositeOperation = 'lighter';
            g.strokeStyle = hexRgba(rimColor, opts.rimAlpha ?? 0.65); g.lineWidth = Math.max(2.5, r * 0.045);
            g.beginPath(); g.arc(0, 0, r - 1, 0, Math.PI * 2); g.stroke(); g.restore();
        }
        g.restore();
    }

    function glowRing(g, x, y, rx, ry, tilt, t, opts = {}) {
        const pass = opts.pass || 'both';
        const a0 = pass === 'back' ? Math.PI : 0;
        const a1 = pass === 'front' ? Math.PI : Math.PI * 2;
        const bands = opts.bands || 10;
        g.save(); g.translate(x, y); g.rotate(tilt || 0); g.globalCompositeOperation = 'lighter';
        for (let i = 0; i < bands; i++) {
            const f = i / Math.max(1, bands - 1);
            const col = f < 0.35 ? (opts.innerColor || '#FFF3B0') : f < 0.72 ? (opts.midColor || '#FB923C') : (opts.outerColor || '#EA580C');
            const alpha = clamp((1 - Math.abs(f - 0.32) * 1.15) * (opts.alpha ?? 0.55), 0.05, 0.9);
            g.strokeStyle = hexRgba(col, alpha);
            g.lineWidth = Math.max(2.5, (1 - f * 0.55) * (opts.thickness || 15));
            g.beginPath(); g.ellipse(0, 0, rx * (0.58 + f * 0.56), ry * (0.58 + f * 0.56), 0, a0, a1); g.stroke();
        }
        g.restore();
    }

    function warpedGrid(g, env, t, wells = [], opts = {}) {
        const W = (env && env.W) || 1080, H = (env && env.H) || 1920;
        const cols = opts.cols || 14, rows = opts.rows || 22;
        const displace = (x, y) => {
            let dx = 0, dy = 0;
            for (const w of wells) {
                const vx = w.x - x, vy = w.y - y;
                const d = Math.sqrt(vx * vx + vy * vy + 1800);
                const pull = (w.strength || 140) * Math.exp(-d / (w.radius || 320));
                dx += (vx / d) * pull; dy += (vy / d) * pull;
            }
            return [x + dx, y + dy];
        };
        g.save(); g.strokeStyle = hexRgba(opts.color || '#38BDF8', opts.alpha ?? 0.22); g.lineWidth = opts.lineWidth || 1.5;
        for (let r = 0; r <= rows; r++) {
            g.beginPath();
            for (let c = 0; c <= cols * 2; c++) {
                const [px, py] = displace((c / (cols * 2)) * (W + 120) - 60, (r / rows) * (H + 120) - 60);
                if (c === 0) g.moveTo(px, py); else g.lineTo(px, py);
            }
            g.stroke();
        }
        for (let c = 0; c <= cols; c++) {
            g.beginPath();
            for (let r = 0; r <= rows * 2; r++) {
                const [px, py] = displace((c / cols) * (W + 120) - 60, (r / (rows * 2)) * (H + 120) - 60);
                if (r === 0) g.moveTo(px, py); else g.lineTo(px, py);
            }
            g.stroke();
        }
        g.restore();
    }

    function bezelDial(g, x, y, r, opts = {}) {
        const accent = opts.accent || '#FFB703';
        g.save(); g.translate(x, y);
        const bez = g.createLinearGradient(-r, -r, r, r);
        bez.addColorStop(0, '#FDE68A'); bez.addColorStop(0.5, accent); bez.addColorStop(1, '#92400E');
        g.fillStyle = bez; g.beginPath(); g.arc(0, 0, r, 0, Math.PI * 2); g.fill();
        g.fillStyle = '#FFFDF7'; g.beginPath(); g.arc(0, 0, r * 0.87, 0, Math.PI * 2); g.fill();
        for (let i = 0; i < 60; i++) {
            const a = (i / 60) * Math.PI * 2 - Math.PI / 2, maj = i % 5 === 0;
            g.strokeStyle = maj ? '#1E1B4B' : 'rgba(30,27,75,0.35)'; g.lineWidth = maj ? Math.max(2.5, r * 0.03) : 1.2;
            g.beginPath(); g.moveTo(Math.cos(a) * r * (maj ? 0.69 : 0.76), Math.sin(a) * r * (maj ? 0.69 : 0.76));
            g.lineTo(Math.cos(a) * r * 0.81, Math.sin(a) * r * 0.81); g.stroke();
        }
        const hm = (opts.handMin ?? 0) - Math.PI / 2, hs = (opts.handSec ?? 0) - Math.PI / 2;
        g.strokeStyle = '#1E1B4B'; g.lineWidth = Math.max(4, r * 0.055); g.lineCap = 'round';
        g.beginPath(); g.moveTo(0, 0); g.lineTo(Math.cos(hm) * r * 0.48, Math.sin(hm) * r * 0.48); g.stroke();
        g.strokeStyle = '#DC2626'; g.lineWidth = Math.max(2.5, r * 0.03);
        g.beginPath(); g.moveTo(0, 0); g.lineTo(Math.cos(hs) * r * 0.66, Math.sin(hs) * r * 0.66); g.stroke();
        g.fillStyle = '#1E1B4B'; g.beginPath(); g.arc(0, 0, Math.max(5, r * 0.07), 0, Math.PI * 2); g.fill();
        g.restore();
    }

    // Auto-clamped, auto-fitted studio card — text NEVER overflows borders or overlaps progress bar!
    function studioCard(g, x, y, w, h, opts = {}) {
        const isLight = opts.lightBg !== undefined ? opts.lightBg === true : _lastBackdropLight;
        const theme = opts.theme || (isLight ? 'editorial' : 'dark');
        const accent = opts.accent || (theme === 'editorial' ? '#D9381E' : '#38BDF8');
        const hasProg = opts.progress != null;
        const SW = stageW(), SH = stageH();
        const safeW = clamp(Number(w) || 520, 260, Math.min(1000, SW - 64));
        const safeH = Math.max(Number(h) || 150, hasProg ? 156 : 136);
        const isLocalOrigin = (Number(x) || 0) === 0 && (Number(y) || 0) === 0;
        const left = isLocalOrigin
            ? -safeW * 0.5
            : ((x - safeW * 0.5 < 28 && x + safeW <= SW - 28) ? x : fitRange(x - safeW * 0.5, 32, SW - 32 - safeW));
        const top = isLocalOrigin
            ? -safeH * 0.5
            : fitRange(y - safeH * 0.5, 32, SH - 32 - safeH);
        const padX = 30;
        const maxTextW = safeW - padX * 2;

        g.save(); g.translate(left, top);
        if (theme === 'editorial') {
            g.fillStyle = 'rgba(28,25,23,0.14)'; rr(g, 8, 10, safeW, safeH, 22); g.fill();
            g.fillStyle = '#FFFDF8'; rr(g, 0, 0, safeW, safeH, 22); g.fill();
            g.strokeStyle = 'rgba(28,25,23,0.25)'; g.lineWidth = 2.5; g.stroke();
            g.fillStyle = accent; rr(g, 0, 0, 12, safeH, 5); g.fill();
        } else {
            g.fillStyle = 'rgba(0,0,0,0.45)'; rr(g, 0, 12, safeW, safeH, 22); g.fill();
            const fill = g.createLinearGradient(0, 0, 0, safeH);
            fill.addColorStop(0, 'rgba(24,34,62,0.86)'); fill.addColorStop(1, 'rgba(10,15,32,0.92)');
            g.fillStyle = fill; rr(g, 0, 0, safeW, safeH, 22); g.fill();
            g.strokeStyle = hexRgba(accent, 0.58); g.lineWidth = 2.2; g.stroke();
            g.fillStyle = accent; rr(g, 0, 0, 10, safeH, 5); g.fill();
        }
        const textCol = theme === 'editorial' ? '#1C1917' : '#F8FAFC';
        const subCol = theme === 'editorial' ? '#57534E' : '#94A3B8';
        g.textAlign = 'left'; g.textBaseline = 'top';
        if (opts.kicker) {
            g.fillStyle = accent;
            fitFont(g, String(opts.kicker).toUpperCase(), maxTextW, 18, 13, '800', 'system-ui, sans-serif');
            g.fillText(String(opts.kicker).toUpperCase(), padX, 18);
        }
        if (opts.value) {
            g.fillStyle = textCol;
            fitFont(g, String(opts.value), maxTextW, opts.valueSize || 46, 22, '900', 'system-ui, sans-serif');
            g.fillText(String(opts.value), padX, opts.kicker ? 44 : 20);
        }
        if (opts.subtitle) {
            g.fillStyle = subCol;
            fitFont(g, String(opts.subtitle), maxTextW, 20, 14, '600', 'system-ui, sans-serif');
            g.textBaseline = 'bottom';
            g.fillText(String(opts.subtitle), padX, hasProg ? safeH - 34 : safeH - 20);
        }
        if (hasProg) {
            const bw = maxTextW, by = safeH - 20;
            g.fillStyle = theme === 'editorial' ? 'rgba(28,25,23,0.10)' : 'rgba(255,255,255,0.12)';
            rr(g, padX, by, bw, 8, 4); g.fill();
            g.fillStyle = accent; rr(g, padX, by, bw * clamp(opts.progress, 0, 1), 8, 4); g.fill();
        }
        g.restore();
    }

    function lineChart(g, x, y, w, h, seriesList, progress, opts = {}) {
        const theme = opts.theme || 'editorial';
        const muted = theme === 'editorial' ? 'rgba(28,25,23,0.16)' : 'rgba(255,255,255,0.14)';
        const maxY = opts.maxY || 100, p = clamp(progress, 0, 1);
        g.save(); g.translate(x - w * 0.5, y - h * 0.5);
        for (const frac of (opts.yTicks || [0, 0.25, 0.5, 0.75, 1])) {
            const gy = h - frac * h;
            g.strokeStyle = muted; g.lineWidth = 1.5; g.beginPath(); g.moveTo(0, gy); g.lineTo(w, gy); g.stroke();
            if (opts.yFormatter) {
                g.fillStyle = theme === 'editorial' ? '#78716C' : '#94A3B8';
                g.font = '700 18px system-ui, sans-serif'; g.textAlign = 'right'; g.textBaseline = 'middle';
                g.fillText(opts.yFormatter(frac * maxY), -10, gy);
            }
        }
        if (opts.xLabels) {
            g.fillStyle = theme === 'editorial' ? '#57534E' : '#94A3B8'; g.font = '700 18px system-ui, sans-serif';
            g.textAlign = 'center'; g.textBaseline = 'top';
            opts.xLabels.forEach((lbl, idx) => g.fillText(lbl, (idx / Math.max(1, opts.xLabels.length - 1)) * w, h + 14));
        }
        for (const s of (seriesList || [])) {
            const pts = s.values || [];
            if (pts.length < 2) continue;
            const col = s.color || '#D9381E';
            const vis = p * (pts.length - 1), last = Math.floor(vis), fr = vis - last;
            const coords = [];
            for (let i = 0; i <= Math.min(last, pts.length - 1); i++) coords.push([(i / (pts.length - 1)) * w, h - (pts[i] / maxY) * h]);
            if (last < pts.length - 1 && fr > 0.001) {
                coords.push([lerp((last / (pts.length - 1)) * w, ((last + 1) / (pts.length - 1)) * w, fr), lerp(h - (pts[last] / maxY) * h, h - (pts[last + 1] / maxY) * h, fr)]);
            }
            if (coords.length < 2) continue;
            if (s.fill !== false) {
                const ag = g.createLinearGradient(0, 0, 0, h);
                ag.addColorStop(0, hexRgba(col, 0.28)); ag.addColorStop(1, hexRgba(col, 0.02));
                g.fillStyle = ag; g.beginPath(); g.moveTo(coords[0][0], h);
                for (const [cx, cy] of coords) g.lineTo(cx, cy);
                g.lineTo(coords[coords.length - 1][0], h); g.closePath(); g.fill();
            }
            g.strokeStyle = col; g.lineWidth = s.lineWidth || 6; g.lineCap = 'round'; g.lineJoin = 'round';
            g.beginPath(); coords.forEach(([cx, cy], idx) => idx === 0 ? g.moveTo(cx, cy) : g.lineTo(cx, cy)); g.stroke();
            const tip = coords[coords.length - 1];
            g.fillStyle = '#FFFFFF'; g.beginPath(); g.arc(tip[0], tip[1], 10, 0, Math.PI * 2); g.fill();
            g.fillStyle = col; g.beginPath(); g.arc(tip[0], tip[1], 6.5, 0, Math.PI * 2); g.fill();
            if (s.endLabel && p > 0.72) {
                g.font = '800 21px system-ui, sans-serif';
                const tw = g.measureText(s.endLabel).width + 22;
                const lx = Math.min(tip[0] - tw * 0.5, w - tw + 14), ly = tip[1] - 44;
                g.fillStyle = col; rr(g, lx, ly, tw, 32, 9); g.fill();
                g.fillStyle = '#FFFFFF'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(s.endLabel, lx + tw * 0.5, ly + 16);
            }
        }
        g.restore();
    }

    // ── 4. ISOMETRIC, PAPER-CUTOUT, WHITEBOARD, BLUEPRINT, COMIC, NOIR, PIXEL, CARTOON HELPERS ──
    function isoProj(ix, iy, iz, ox = 540, oy = 960, scale = 42) {
        return [ox + (ix - iy) * scale * 0.866, oy + (ix + iy) * scale * 0.5 - iz * scale];
    }

    function isoBox(g, ix, iy, iz, w, d, h, ox = 540, oy = 960, scale = 42, color = '#38BDF8', opts = {}) {
        const p = (x, y, z) => isoProj(x, y, z, ox, oy, scale);
        const t0 = p(ix, iy, iz + h), t1 = p(ix + w, iy, iz + h), t2 = p(ix + w, iy + d, iz + h), t3 = p(ix, iy + d, iz + h);
        const b1 = p(ix + w, iy, iz), b2 = p(ix + w, iy + d, iz), b3 = p(ix, iy + d, iz);
        g.save(); g.lineJoin = 'round'; g.lineWidth = opts.lineWidth ?? 1.8; g.strokeStyle = opts.stroke || 'rgba(15,23,42,0.45)';
        g.fillStyle = opts.leftColor || shadeHex(color, -18);
        g.beginPath(); g.moveTo(t3[0], t3[1]); g.lineTo(t2[0], t2[1]); g.lineTo(b2[0], b2[1]); g.lineTo(b3[0], b3[1]); g.closePath(); g.fill(); g.stroke();
        g.fillStyle = opts.rightColor || shadeHex(color, -46);
        g.beginPath(); g.moveTo(t1[0], t1[1]); g.lineTo(t2[0], t2[1]); g.lineTo(b2[0], b2[1]); g.lineTo(b1[0], b1[1]); g.closePath(); g.fill(); g.stroke();
        g.fillStyle = opts.topColor || shadeHex(color, 34);
        g.beginPath(); g.moveTo(t0[0], t0[1]); g.lineTo(t1[0], t1[1]); g.lineTo(t2[0], t2[1]); g.lineTo(t3[0], t3[1]); g.closePath(); g.fill(); g.stroke();
        g.restore();
    }

    function paperWave(g, env, yBase, amp, freq, phase, color, opts = {}) {
        const W = (env && env.W) || 1080, H = (env && env.H) || 1920;
        g.save();
        g.shadowColor = opts.shadowColor || 'rgba(5,10,24,0.48)'; g.shadowBlur = opts.shadowBlur ?? 26; g.shadowOffsetY = opts.shadowOffsetY ?? -10;
        g.fillStyle = color; g.beginPath(); g.moveTo(-40, H + 40); g.lineTo(-40, yBase);
        for (let x = -40; x <= W + 40; x += 24) g.lineTo(x, yBase + Math.sin(x * freq + phase) * amp + Math.cos(x * freq * 0.55 - phase * 0.7) * (amp * 0.4));
        g.lineTo(W + 40, H + 40); g.closePath(); g.fill();
        g.shadowColor = 'transparent'; g.strokeStyle = opts.edgeColor || 'rgba(255,250,235,0.28)'; g.lineWidth = 3;
        g.beginPath();
        for (let x = -40; x <= W + 40; x += 24) {
            const wy = yBase + Math.sin(x * freq + phase) * amp + Math.cos(x * freq * 0.55 - phase * 0.7) * (amp * 0.4);
            if (x === -40) g.moveTo(x, wy); else g.lineTo(x, wy);
        }
        g.stroke(); g.restore();
    }

    function styledPath(g, svgD, x, y, scale = 1, opts = {}) {
        if (!svgD || typeof Path2D === 'undefined') return;
        const p = new Path2D(svgD);
        const mode = opts.mode || 'fill';
        g.save(); g.translate(x, y); if (opts.rot) g.rotate(opts.rot); g.scale(scale, scale);
        const inv = 1 / Math.max(0.25, Math.abs(scale));
        if (mode === 'paper') {
            g.shadowColor = opts.shadowColor || 'rgba(5,10,24,0.45)'; g.shadowBlur = 22; g.shadowOffsetX = 8; g.shadowOffsetY = 14;
            g.fillStyle = opts.color || '#F4E4C1'; g.fill(p);
            g.shadowColor = 'transparent';
            if (opts.rimColor) { g.strokeStyle = opts.rimColor; g.lineWidth = (opts.lineWidth || 2.5) * inv; g.stroke(p); }
        } else if (mode === 'cad') {
            if (opts.fillAlpha) { g.fillStyle = hexRgba(opts.color || '#38BDF8', opts.fillAlpha); g.fill(p); }
            g.strokeStyle = opts.color || '#E0F2FE'; g.lineWidth = (opts.lineWidth || 3.5) * inv;
            if (opts.dashed) g.setLineDash([12 * inv, 8 * inv]);
            g.stroke(p); g.setLineDash([]);
        } else if (mode === 'ink_reveal') {
            const pr = clamp(opts.progress ?? 1, 0, 1);
            const len = opts.approxLength || 1400;
            if (opts.fillColor && pr > 0.55) {
                g.save(); g.globalAlpha *= clamp((pr - 0.55) / 0.35, 0, 1) * (opts.fillAlpha ?? 0.26);
                g.fillStyle = opts.fillColor; g.fill(p); g.restore();
            }
            g.strokeStyle = opts.ink || '#1E293B'; g.lineWidth = (opts.lineWidth || 5.2) * inv; g.lineCap = 'round'; g.lineJoin = 'round';
            g.setLineDash([len * pr, len + 20]); g.stroke(p); g.setLineDash([]);
        } else {
            g.fillStyle = opts.color || '#38BDF8'; g.fill(p);
            if (opts.stroke) { g.strokeStyle = opts.stroke; g.lineWidth = (opts.lineWidth || 4) * inv; g.stroke(p); }
        }
        g.restore();
    }

    // Crisp pixel-art sprite renderer: grid is array of equal-length strings, palette maps char -> '#hex' ('.' = transparent)
    function pixelSprite(g, grid, x, y, pxSize = 10, palette = {}) {
        if (!Array.isArray(grid) || !grid.length) return;
        const rows = grid.length;
        const cols = String(grid[0] || '').length;
        const ox = Math.round(x - (cols * pxSize) * 0.5);
        const oy = Math.round(y - (rows * pxSize) * 0.5);
        g.save();
        g.imageSmoothingEnabled = false;
        for (let r = 0; r < rows; r++) {
            const row = String(grid[r] || '');
            for (let c = 0; c < row.length; c++) {
                const ch = row[c];
                if (ch === '.' || ch === ' ') continue;
                const col = palette[ch];
                if (!col) continue;
                g.fillStyle = col;
                g.fillRect(ox + c * pxSize, oy + r * pxSize, pxSize, pxSize);
            }
        }
        g.restore();
    }

    function watercolorWash(g, x, y, rx, ry, color, alpha = 0.24, seed = 1) {
        g.save(); g.translate(x, y);
        for (let i = 0; i < 4; i++) {
            const ox = (hash(seed + i * 3.7) - 0.5) * rx * 0.45, oy = (hash(seed + i * 8.1) - 0.5) * ry * 0.45;
            const gr = g.createRadialGradient(ox, oy, 6, ox, oy, Math.max(rx, ry));
            gr.addColorStop(0, hexRgba(color, alpha)); gr.addColorStop(1, hexRgba(color, 0));
            g.fillStyle = gr; g.beginPath(); g.ellipse(ox, oy, rx * 0.9, ry * 0.9, hash(seed + i) * 0.8, 0, Math.PI * 2); g.fill();
        }
        g.restore();
    }

    function highlighterSweep(g, x, y, w, h, progress, color = '#FDE047') {
        const pr = clamp(progress, 0, 1);
        if (pr <= 0.01) return;
        g.save(); g.fillStyle = hexRgba(color, 0.52); g.translate(x - w * 0.5, y - h * 0.5); g.rotate(-0.012);
        rr(g, 0, 0, w * pr, h, 8); g.fill(); g.restore();
    }

    function dimensionLine(g, x1, y1, x2, y2, label, color = '#7DD3FC') {
        g.save(); g.strokeStyle = color; g.fillStyle = color; g.lineWidth = 2.5;
        g.beginPath(); g.moveTo(x1, y1); g.lineTo(x2, y2); g.stroke();
        const ang = Math.atan2(y2 - y1, x2 - x1), tick = 12;
        for (const [px, py] of [[x1, y1], [x2, y2]]) {
            g.beginPath(); g.moveTo(px - Math.sin(ang) * tick, py + Math.cos(ang) * tick); g.lineTo(px + Math.sin(ang) * tick, py - Math.cos(ang) * tick); g.stroke();
        }
        if (label) {
            const mx = (x1 + x2) * 0.5, my = (y1 + y2) * 0.5;
            g.font = '800 20px ui-monospace, monospace';
            const tw = g.measureText(label).width + 18;
            g.fillStyle = '#0A2240'; rr(g, mx - tw * 0.5, my - 15, tw, 30, 6); g.fill();
            g.fillStyle = color; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(label, mx, my);
        }
        g.restore();
    }

    // Auto-fitted comicBurst — text ALWAYS fits inside starburst spikes!
    function comicBurst(g, x, y, r, text, opts = {}) {
        const spikes = opts.spikes || 14;
        const safeX = fitRange(x, r + 24, stageW() - r - 24);
        g.save(); g.translate(safeX, y); if (opts.rot) g.rotate(opts.rot);
        const trace = (ox, oy) => {
            g.beginPath();
            for (let i = 0; i < spikes * 2; i++) {
                const rad = i % 2 === 0 ? r : r * 0.64, a = (i / (spikes * 2)) * Math.PI * 2;
                const px = Math.cos(a) * rad + ox, py = Math.sin(a) * rad + oy;
                if (i === 0) g.moveTo(px, py); else g.lineTo(px, py);
            }
            g.closePath();
        };
        g.fillStyle = '#0B0914'; trace(10, 12); g.fill();
        g.fillStyle = opts.bg || '#FFE600'; g.strokeStyle = '#0B0914'; g.lineWidth = 6; trace(0, 0); g.fill(); g.stroke();
        if (text) {
            g.fillStyle = opts.textColor || '#0B0914';
            g.textAlign = 'center'; g.textBaseline = 'middle';
            const maxW = r * 1.12;
            const sz = fitFont(g, String(text), maxW, opts.fontSize || 38, 18, '900', 'system-ui, sans-serif');
            const lines = wrapLines(g, String(text), maxW, 2);
            const lh = sz * 1.12;
            lines.forEach((ln, idx) => g.fillText(ln, 0, (idx - (lines.length - 1) * 0.5) * lh));
        }
        g.restore();
    }

    // Auto-clamped & auto-fitted dossierCard — never clips off left/right screen edges!
    function dossierCard(g, x, y, w, h, opts = {}) {
        const safeW = clamp(Number(w) || 380, 260, Math.min(960, stageW() - 72));
        const safeH = Math.max(Number(h) || 190, 160);
        const safeX = fitRange(x, safeW * 0.5 + 36, stageW() - 36 - safeW * 0.5);
        const safeY = fitRange(y, safeH * 0.5 + 36, stageH() - 36 - safeH * 0.5);
        const maxTextW = safeW - 48;

        g.save(); g.translate(safeX, safeY); if (opts.rot) g.rotate(opts.rot);
        g.fillStyle = 'rgba(0,0,0,0.58)'; rr(g, -safeW * 0.5 + 10, -safeH * 0.5 + 14, safeW, safeH, 8); g.fill();
        g.fillStyle = opts.bg || '#EFE6D5'; rr(g, -safeW * 0.5, -safeH * 0.5, safeW, safeH, 8); g.fill();
        g.strokeStyle = '#B8A88A'; g.lineWidth = 2.5; g.stroke();
        g.fillStyle = '#DC2626'; g.beginPath(); g.arc(0, -safeH * 0.5 + 18, 11, 0, Math.PI * 2); g.fill();
        g.textAlign = 'left'; g.textBaseline = 'top';
        if (opts.stamp) {
            g.save(); g.translate(safeW * 0.5 - 20, -safeH * 0.5 + 22); g.rotate(0.12);
            g.strokeStyle = '#B91C1C'; g.lineWidth = 3; g.font = '900 16px ui-monospace, monospace';
            const sw = g.measureText(opts.stamp).width + 14;
            g.strokeRect(-sw, 0, sw, 26); g.fillStyle = '#B91C1C'; g.textAlign = 'center'; g.textBaseline = 'middle';
            g.fillText(opts.stamp, -sw * 0.5, 13); g.restore();
        }
        if (opts.kicker) {
            g.fillStyle = '#991B1B';
            fitFont(g, String(opts.kicker).toUpperCase(), maxTextW * 0.68, 17, 12, '800', 'ui-monospace, monospace');
            g.fillText(String(opts.kicker).toUpperCase(), -safeW * 0.5 + 24, -safeH * 0.5 + 42);
        }
        if (opts.value) {
            g.fillStyle = '#1C1917';
            fitFont(g, String(opts.value), maxTextW, opts.valueSize || 38, 20, '900', 'Georgia, serif');
            g.fillText(String(opts.value), -safeW * 0.5 + 24, -safeH * 0.5 + 68);
        }
        if (opts.subtitle) {
            g.fillStyle = '#44403C';
            fitFont(g, String(opts.subtitle), maxTextW, 18, 13, '600', 'ui-monospace, monospace');
            g.textBaseline = 'bottom';
            g.fillText(String(opts.subtitle), -safeW * 0.5 + 24, safeH * 0.5 - 18);
        }
        g.restore();
    }

    function redString(g, p0, p1, sag = 35) {
        const mx = (p0[0] + p1[0]) * 0.5, my = (p0[1] + p1[1]) * 0.5 + sag;
        g.save();
        g.strokeStyle = 'rgba(0,0,0,0.45)'; g.lineWidth = 5;
        g.beginPath(); g.moveTo(p0[0], p0[1] + 6); g.quadraticCurveTo(mx, my + 8, p1[0], p1[1] + 6); g.stroke();
        g.strokeStyle = '#DC2626'; g.lineWidth = 4;
        g.beginPath(); g.moveTo(p0[0], p0[1]); g.quadraticCurveTo(mx, my, p1[0], p1[1]); g.stroke();
        g.restore();
    }

    // Auto-wrapped speech bubble with comic tail triangle
    function speechBubble(g, x, y, text, opts = {}) {
        const ink = '#23192D', w = clamp(Number(opts.w) || 460, 260, Math.min(880, stageW() - 64));
        const fontSize = opts.fontSize || 28;
        g.save();
        g.font = `900 ${fontSize}px system-ui, sans-serif`;
        const lines = wrapLines(g, text, w - 56, 3);
        const lh = fontSize * 1.24;
        const h = Math.max(Number(opts.h) || 104, lines.length * lh + 42);
        const safeX = fitRange(x, w * 0.5 + 32, stageW() - 32 - w * 0.5);
        g.translate(safeX, y);
        g.fillStyle = 'rgba(24,18,36,0.22)'; rr(g, -w * 0.5 + 8, -h * 0.5 + 10, w, h, 26); g.fill();
        g.fillStyle = opts.bg || '#FFFDF8'; rr(g, -w * 0.5, -h * 0.5, w, h, 26); g.fill();
        g.strokeStyle = ink; g.lineWidth = 5; g.stroke();
        // Comic tail
        const tailDir = opts.tailDir || 'down_center';
        const tx = tailDir === 'down_left' ? -w * 0.2 : tailDir === 'down_right' ? w * 0.2 : 0;
        const tipX = tailDir === 'down_left' ? tx - 22 : tailDir === 'down_right' ? tx + 22 : 0;
        g.fillStyle = opts.bg || '#FFFDF8';
        g.beginPath(); g.moveTo(tx - 16, h * 0.5 - 3); g.lineTo(tipX, h * 0.5 + 30); g.lineTo(tx + 16, h * 0.5 - 3); g.closePath(); g.fill();
        g.strokeStyle = ink; g.lineWidth = 5;
        g.beginPath(); g.moveTo(tx - 16, h * 0.5); g.lineTo(tipX, h * 0.5 + 30); g.lineTo(tx + 16, h * 0.5); g.stroke();

        g.fillStyle = opts.textColor || ink; g.font = `900 ${fontSize}px system-ui, sans-serif`;
        g.textAlign = 'center'; g.textBaseline = 'middle';
        lines.forEach((ln, idx) => g.fillText(ln, 0, (idx - (lines.length - 1) * 0.5) * lh));
        g.restore();
    }

    function pixelBar(g, x, y, w, h, progress, color = '#22D3EE', label = '') {
        const pr = clamp(progress, 0, 1);
        const isLocal = (Number(x) || 0) === 0 && (Number(y) || 0) === 0;
        const left = isLocal ? -w * 0.5 : fitRange(x - w * 0.5, 40, stageW() - 40 - w);
        g.save(); g.translate(left, y - h * 0.5);
        g.fillStyle = '#09061C'; g.fillRect(0, 0, w, h);
        g.strokeStyle = '#FFFFFF'; g.lineWidth = 4; g.strokeRect(0, 0, w, h);
        const segs = 12, pad = 6, sw = (w - pad * 2 - (segs - 1) * 4) / segs;
        const lit = Math.round(pr * segs);
        for (let i = 0; i < lit; i++) {
            g.fillStyle = color; g.fillRect(pad + i * (sw + 4), pad, sw, h - pad * 2);
        }
        if (label) {
            g.fillStyle = '#FDE047'; g.font = '900 20px ui-monospace, monospace';
            g.textAlign = 'left'; g.textBaseline = 'bottom'; g.fillText(label, 0, -8);
        }
        g.restore();
    }

    function flowArrow(g, p0, cp, p1, progress, opts = {}) {
        const pr = clamp(progress, 0, 1);
        if (pr <= 0.01) return;
        const pt = (u) => { const m = 1 - u; return [m * m * p0[0] + 2 * m * u * cp[0] + u * u * p1[0], m * m * p0[1] + 2 * m * u * cp[1] + u * u * p1[1]]; };
        g.save(); g.strokeStyle = opts.color || '#FFB703'; g.lineWidth = opts.lineWidth || 5; g.lineCap = 'round';
        if (opts.dashed) g.setLineDash([12, 10]);
        g.beginPath();
        for (let i = 0; i <= 28; i++) { const [px, py] = pt((i / 28) * pr); if (i === 0) g.moveTo(px, py); else g.lineTo(px, py); }
        g.stroke(); g.setLineDash([]);
        const tip = pt(pr), prev = pt(Math.max(0, pr - 0.05)), ang = Math.atan2(tip[1] - prev[1], tip[0] - prev[0]), hd = opts.headSize || 16;
        g.fillStyle = opts.color || '#FFB703';
        g.beginPath(); g.moveTo(tip[0], tip[1]); g.lineTo(tip[0] - Math.cos(ang - 0.5) * hd, tip[1] - Math.sin(ang - 0.5) * hd); g.lineTo(tip[0] - Math.cos(ang + 0.5) * hd, tip[1] - Math.sin(ang + 0.5) * hd); g.closePath(); g.fill();
        g.restore();
    }

    // Auto-fitted, auto-contrast titleBanner — NEVER clips off screen, prints hex codes, or renders white-on-cream!
    function titleBanner(g, env, title, subtitle, opts = {}) {
        let W = (env && (env.W || env.w)) || 1080;
        let H = (env && (env.H || env.h)) || 1920;
        let tStr = title;
        let sStr = subtitle;
        let o = Object.assign({}, opts || {});
        // Guard against (g, x, y, title, subtitle, opts) signature
        if (typeof env === 'number' && typeof title === 'number') {
            W = stageW();
            H = stageH();
            o = Object.assign({}, arguments[5] || {});
            o.y = title;
            tStr = subtitle;
            sStr = typeof opts === 'string' ? opts : '';
        } else if (typeof tStr === 'number' && typeof sStr === 'string') {
            o.y = tStr;
            tStr = sStr;
            sStr = '';
        }
        if (sStr && typeof sStr === 'object') {
            o = Object.assign({}, sStr, o);
            sStr = '';
        }
        if (typeof sStr === 'string' && /^#[0-9a-fA-F]{3,8}$/.test(sStr.trim())) {
            if (!o.accent) o.accent = sStr.trim();
            sStr = '';
        }
        const lightBg = o.lightBg !== undefined ? o.lightBg === true : _lastBackdropLight;
        const accent = o.accent || (lightBg ? '#D9381E' : '#FBBF24');
        const ink = o.ink || (lightBg ? '#111827' : '#FFFDF8');
        const minY = sStr ? 156 : 128;
        const rawY = Number.isFinite(o.y) ? o.y : 164;
        const y = clamp(rawY, minY, Math.max(minY, H - 180));
        const fontFam = o.serif ? 'Georgia, serif' : o.mono ? 'ui-monospace, monospace' : 'system-ui, -apple-system, sans-serif';
        const maxW = W - 120;
        g.save(); g.textAlign = 'center'; g.textBaseline = 'middle';
        if (sStr) {
            g.fillStyle = accent;
            fitFont(g, String(sStr).toUpperCase(), maxW, 22, 14, '800', o.mono ? 'ui-monospace, monospace' : 'system-ui, sans-serif');
            g.fillText(String(sStr).toUpperCase(), W * 0.5, y - 42);
        }
        g.fillStyle = ink;
        fitFont(g, String(tStr || ''), maxW, o.size || 54, 28, '900', fontFam);
        if (!lightBg) { g.shadowColor = 'rgba(0,0,0,0.48)'; g.shadowBlur = 14; }
        g.fillText(String(tStr || ''), W * 0.5, y + 14);
        g.restore();
    }

    // Crisp mobile-readable callout badge with animated leader line & glowing anchor dot (auto-clamped!)
    function calloutLabel(g, targetX, targetY, labelX, labelY, text, opts = {}) {
        const p = clamp(opts.progress !== undefined ? opts.progress : 1, 0, 1);
        if (p <= 0.01) return;
        const accent = opts.accent || '#38BDF8';
        const dark = opts.dark !== undefined ? opts.dark : !_lastBackdropLight;
        const label = String(text || '').trim().toUpperCase().slice(0, 32);
        if (!label) return;
        const SW = stageW(), SH = stageH();
        const lx = fitRange(Number(labelX) || SW / 2, 150, SW - 150);
        const ly = fitRange(Number(labelY) || SH * 0.21, 140, SH * 0.76);
        const tx = Number(targetX) || lx;
        const ty = Number(targetY) || ly;
        const lineP = clamp(p * 1.6, 0, 1);
        const badgeP = clamp((p - 0.25) / 0.75, 0, 1);
        const elbowX = tx + (lx - tx) * 0.55;
        const elbowY = ly;

        g.save();
        // Glowing target dot
        g.fillStyle = hexRgba(accent, 0.28 * lineP);
        g.beginPath(); g.arc(tx, ty, 13 * lineP, 0, Math.PI * 2); g.fill();
        g.fillStyle = accent;
        g.beginPath(); g.arc(tx, ty, 6 * lineP, 0, Math.PI * 2); g.fill();
        g.strokeStyle = '#FFFFFF'; g.lineWidth = 2;
        g.stroke();

        // Animated bent leader line
        g.strokeStyle = accent;
        g.lineWidth = 3.2;
        g.lineCap = 'round'; g.lineJoin = 'round';
        g.beginPath();
        g.moveTo(tx, ty);
        if (lineP < 0.5) {
            const u = lineP * 2;
            g.lineTo(tx + (elbowX - tx) * u, ty + (elbowY - ty) * u);
        } else {
            const u = (lineP - 0.5) * 2;
            g.lineTo(elbowX, elbowY);
            g.lineTo(elbowX + (lx - elbowX) * u, elbowY);
        }
        g.stroke();

        // Pill label badge
        if (badgeP > 0.01) {
            g.globalAlpha = badgeP;
            g.font = '800 22px system-ui, -apple-system, sans-serif';
            const tw = Math.min(280, Math.max(110, g.measureText(label).width + 36));
            const th = 44;
            const bx = fitRange(lx - tw / 2, 28, SW - 28 - tw);
            const by = ly - th / 2;
            g.fillStyle = dark ? 'rgba(12, 18, 32, 0.98)' : 'rgba(255, 252, 245, 0.98)';
            g.strokeStyle = accent;
            g.lineWidth = 2.6;
            g.beginPath();
            g.roundRect(bx, by, tw, th, 12);
            g.fill(); g.stroke();
            g.fillStyle = dark ? '#F8FAFC' : '#0F172A';
            g.textAlign = 'center'; g.textBaseline = 'middle';
            fitFont(g, label, tw - 24, 21, 14, '800', 'system-ui, -apple-system, sans-serif');
            g.fillText(label, bx + tw / 2, ly + 1);
        }
        g.restore();
    }

    function _safeCenter(g, x, y, defX, defY, minX, maxX, minY, maxY) {
        const nx = Number.isFinite(Number(x)) ? Number(x) : defX;
        const ny = Number.isFinite(Number(y)) ? Number(y) : defY;
        if (nx === 0 && ny === 0) return [0, 0];
        if (g && typeof g.getTransform === 'function') {
            const m = g.getTransform();
            const sx = Math.hypot(m.a, m.b) || 1;
            const sy = Math.hypot(m.c, m.d) || 1;
            // Detect accidental double-translate inside MotionFX.popIn/slamIn (which translates to (nx, ny) before calling callback)
            if ((nx > 120 || ny > 120) && sx > 0.1 && sy > 0.1 && Math.abs(m.e / sx - nx) < 120 && Math.abs(m.f / sy - ny) < 120) {
                return [0, 0];
            }
        }
        return [fitRange(nx, minX, maxX), fitRange(ny, minY, maxY)];
    }

    // Crisp Kurzgesagt/Vox side-by-side animated comparison bars with value badges (auto-clamped!)
    function compareBars(g, x, y, w, h, items, progress = 1, opts = {}) {
        const list = Array.isArray(items) && items.length ? items.slice(0, 4) : [];
        if (!list.length) return;
        const p = clamp(progress, 0, 1);
        const SW = stageW(), SH = stageH();
        const bw = clamp(Number(w) || 820, 420, Math.min(960, SW - 48));
        const bh = clamp(Number(h) || 440, 240, Math.min(720, SH * 0.6));
        const [cx, cy] = _safeCenter(g, x, y, SW / 2, SH / 2, bw / 2 + 24, SW - 24 - bw / 2, bh / 2 + 120, SH * 0.79 - bh / 2);
        const left = cx - bw / 2;
        const top = cy - bh / 2;
        const dark = opts.dark !== undefined ? opts.dark : !_lastBackdropLight;

        g.save();
        g.fillStyle = dark ? 'rgba(11, 17, 30, 0.86)' : 'rgba(255, 251, 244, 0.94)';
        g.strokeStyle = dark ? 'rgba(255,255,255,0.14)' : 'rgba(15,23,42,0.14)';
        g.lineWidth = 2.4;
        g.beginPath();
        g.roundRect(left, top, bw, bh, 24);
        g.fill(); g.stroke();

        const padX = 48;
        const baseY = top + bh - 76;
        const maxBarH = bh - 164;
        const slotW = (bw - padX * 2) / list.length;
        const barW = Math.min(130, slotW * 0.56);

        // Baseline
        g.strokeStyle = dark ? 'rgba(255,255,255,0.22)' : 'rgba(15,23,42,0.22)';
        g.lineWidth = 2;
        g.beginPath(); g.moveTo(left + 32, baseY); g.lineTo(left + bw - 32, baseY); g.stroke();

        list.forEach((it, idx) => {
            const bxCenter = left + padX + slotW * (idx + 0.5);
            const ratio = clamp(Number(it.ratio) || 0.5, 0.08, 1);
            const col = it.color || (idx % 2 === 0 ? '#38BDF8' : '#F59E0B');
            const curH = Math.max(12, maxBarH * ratio * p);
            const bx = bxCenter - barW / 2;
            const by = baseY - curH;

            const grad = g.createLinearGradient(bx, by, bx, baseY);
            grad.addColorStop(0, col);
            grad.addColorStop(1, shadeHex(col, -0.35));
            g.fillStyle = grad;
            g.beginPath();
            g.roundRect(bx, by, barW, curH, [14, 14, 4, 4]);
            g.fill();

            // Rim highlight
            g.fillStyle = 'rgba(255,255,255,0.28)';
            g.fillRect(bx + 6, by + 5, barW - 12, 5);

            // Value above bar
            g.fillStyle = dark ? '#FFFFFF' : '#0F172A';
            g.textAlign = 'center'; g.textBaseline = 'bottom';
            fitFont(g, String(it.valueText || ''), slotW - 16, 30, 18, '900', 'system-ui, -apple-system, sans-serif');
            g.fillText(String(it.valueText || ''), bxCenter, by - 12);

            // Label below baseline
            g.fillStyle = dark ? '#CBD5E1' : '#334155';
            g.textBaseline = 'top';
            fitFont(g, String(it.label || '').toUpperCase(), slotW - 14, 20, 13, '800', 'system-ui, -apple-system, sans-serif');
            g.fillText(String(it.label || '').toUpperCase(), bxCenter, baseY + 18);
        });
        g.restore();
    }

    // Studio-grade circular microscope / cross-section cutaway viewport (replaces crude flat fillRect boxes!)
    function cutawayLens(g, x, y, r, drawInsideFn, opts = {}) {
        const p = clamp(opts.progress !== undefined ? opts.progress : 1, 0, 1);
        if (p <= 0.01) return;
        const R = Math.max(60, (Number(r) || 260) * p);
        const SW = stageW(), SH = stageH();
        const [cx, cy] = _safeCenter(g, x, y, SW / 2, SH * 0.41, R + 24, SW - 24 - R, R + 120, SH * 0.77 - R);
        const rim = opts.rimColor || '#38BDF8';
        const bg = opts.bg || '#0B1624';

        g.save();
        // Outer ambient halo + drop shadow
        const halo = g.createRadialGradient(cx, cy, R * 0.85, cx, cy, R * 1.24);
        halo.addColorStop(0, hexRgba(rim, 0.28 * p));
        halo.addColorStop(1, hexRgba(rim, 0));
        g.fillStyle = halo;
        g.beginPath(); g.arc(cx, cy, R * 1.24, 0, Math.PI * 2); g.fill();

        // Clipped interior world
        g.save();
        g.beginPath(); g.arc(cx, cy, R, 0, Math.PI * 2); g.clip();
        const ig = g.createRadialGradient(cx - R * 0.25, cy - R * 0.25, R * 0.1, cx, cy, R * 1.05);
        ig.addColorStop(0, shadeHex(bg, 0.18));
        ig.addColorStop(1, shadeHex(bg, -0.25));
        g.fillStyle = ig;
        g.fillRect(cx - R - 2, cy - R - 2, R * 2 + 4, R * 2 + 4);
        if (typeof drawInsideFn === 'function') {
            g.save();
            g.translate(cx, cy);
            drawInsideFn(g, R);
            g.restore();
        }
        // Subtle inner glass vignette + top-left specular arc
        const vig = g.createRadialGradient(cx, cy, R * 0.65, cx, cy, R);
        vig.addColorStop(0, 'rgba(0,0,0,0)');
        vig.addColorStop(1, 'rgba(0,0,0,0.42)');
        g.fillStyle = vig;
        g.fillRect(cx - R, cy - R, R * 2, R * 2);
        g.strokeStyle = 'rgba(255,255,255,0.28)';
        g.lineWidth = Math.max(4, R * 0.03);
        g.lineCap = 'round';
        g.beginPath();
        g.arc(cx, cy, R * 0.88, Math.PI * 1.12, Math.PI * 1.42);
        g.stroke();
        g.restore();

        // Crisp metallic/luminous bezel ring
        g.strokeStyle = rim;
        g.lineWidth = 6.5;
        g.beginPath(); g.arc(cx, cy, R, 0, Math.PI * 2); g.stroke();
        g.strokeStyle = 'rgba(255,255,255,0.55)';
        g.lineWidth = 2;
        g.beginPath(); g.arc(cx, cy, R + 4, -Math.PI * 0.78, -Math.PI * 0.15); g.stroke();

        // Optional clean bottom pill caption on bezel
        if (opts.label) {
            const lbl = String(opts.label).toUpperCase().slice(0, 28);
            g.font = '800 20px system-ui, -apple-system, sans-serif';
            const tw = Math.min(R * 1.6, Math.max(130, g.measureText(lbl).width + 34));
            g.fillStyle = '#0F172A';
            g.strokeStyle = rim;
            g.lineWidth = 2.4;
            g.beginPath();
            g.roundRect(cx - tw / 2, cy + R - 20, tw, 40, 20);
            g.fill(); g.stroke();
            g.fillStyle = '#F8FAFC';
            g.textAlign = 'center'; g.textBaseline = 'middle';
            fitFont(g, lbl, tw - 22, 19, 13, '800', 'system-ui, -apple-system, sans-serif');
            g.fillText(lbl, cx, cy + R + 1);
        }
        g.restore();
    }

    // Sleek numbered Cause -> Effect / Process node card with icon medallion (auto-clamped!)
    function flowNode(g, x, y, w, h, opts = {}) {
        const p = clamp(opts.progress !== undefined ? opts.progress : 1, 0, 1);
        if (p <= 0.01) return;
        const SW = stageW(), SH = stageH();
        const bw = clamp(Number(w) || 740, 260, Math.min(940, SW - 48));
        const bh = clamp(Number(h) || 148, 96, 260);
        const [cx, cy] = _safeCenter(g, x, y, SW / 2, SH * 0.36, bw / 2 + 24, SW - 24 - bw / 2, bh / 2 + 120, SH * 0.77 - bh / 2);
        const accent = opts.accent || '#38BDF8';
        const dark = opts.dark !== undefined ? opts.dark : !_lastBackdropLight;

        g.save();
        g.translate(cx, cy);
        const sc = 0.88 + 0.12 * p;
        g.scale(sc, sc);
        g.globalAlpha = p;

        const left = -bw / 2;
        const top = -bh / 2;
        g.fillStyle = dark ? 'rgba(13, 21, 36, 0.92)' : 'rgba(255, 252, 246, 0.96)';
        g.strokeStyle = hexRgba(accent, 0.82);
        g.lineWidth = 2.8;
        g.beginPath();
        g.roundRect(left, top, bw, bh, 22);
        g.fill(); g.stroke();

        // Top luminous rim highlight
        g.fillStyle = hexRgba(accent, 0.28);
        g.beginPath();
        g.roundRect(left + 16, top + 2, bw - 32, 4, 2);
        g.fill();

        // Left step / icon medallion
        const iconR = Math.min(44, bh * 0.34);
        const iconX = left + 26 + iconR;
        g.fillStyle = hexRgba(accent, 0.18);
        g.strokeStyle = accent;
        g.lineWidth = 2.6;
        g.beginPath(); g.arc(iconX, 0, iconR, 0, Math.PI * 2); g.fill(); g.stroke();
        if (typeof opts.drawIcon === 'function') {
            g.save(); g.translate(iconX, 0); opts.drawIcon(g, iconR * 0.65); g.restore();
        } else if (opts.step !== undefined) {
            g.fillStyle = accent;
            g.textAlign = 'center'; g.textBaseline = 'middle';
            g.font = '900 30px system-ui, -apple-system, sans-serif';
            g.fillText(String(opts.step), iconX, 2);
        }

        // Right text block
        const textX = iconX + iconR + 24;
        const maxTW = left + bw - textX - 24;
        g.textAlign = 'left'; g.textBaseline = 'middle';
        const title = String(opts.title || '').trim();
        const sub = String(opts.subtitle || '').trim();
        if (title) {
            g.fillStyle = dark ? '#F8FAFC' : '#0F172A';
            fitFont(g, title, maxTW, 30, 18, '900', 'system-ui, -apple-system, sans-serif');
            g.fillText(title, textX, sub ? -16 : 1);
        }
        if (sub) {
            g.fillStyle = dark ? '#94A3B8' : '#475569';
            fitFont(g, sub, maxTW, 20, 13, '600', 'system-ui, -apple-system, sans-serif');
            g.fillText(sub, textX, 18);
        }
        g.restore();
    }

    function _accentProgress(opts) {
        const p = clamp(opts && opts.progress !== undefined ? opts.progress : 1, 0, 1);
        return p <= 0.01 ? 0 : p;
    }

    function _accentCenter(x, y, w, h) {
        const SW = stageW(), SH = stageH();
        const cap = SH * 0.70;
        return [
            fitRange(Number(x) || SW * 0.5, w * 0.5 + 28, SW - 28 - w * 0.5),
            fitRange(Number(y) || SH * 0.34, h * 0.5 + 96, Math.max(h * 0.5 + 96, cap - h * 0.5)),
        ];
    }

    // Phone-style message card. Draw large; keep clear of the subject and captions.
    function messagePopup(g, x, y, text, opts = {}) {
        const p = _accentProgress(opts);
        if (!p) return;
        const SW = stageW();
        const w = clamp(Number(opts.w) || Math.min(720, SW - 80), 420, SW - 64);
        const body = String(text || '').trim() || 'New message';
        const title = String(opts.title || 'Message').trim().slice(0, 28);
        g.font = '800 30px system-ui, -apple-system, sans-serif';
        const lines = wrapLines(g, body, w - 132, 2);
        const h = Math.max(132, 56 + lines.length * 36);
        const [cx, cy] = _accentCenter(x, y, w, h);
        const accent = opts.accent || '#38BDF8';
        const dark = opts.dark !== undefined ? opts.dark : !_lastBackdropLight;
        g.save();
        g.translate(cx, cy);
        g.globalAlpha = p;
        g.scale(0.92 + 0.08 * p, 0.92 + 0.08 * p);
        g.fillStyle = 'rgba(0,0,0,0.28)';
        rr(g, -w * 0.5 + 6, -h * 0.5 + 10, w, h, 28); g.fill();
        g.fillStyle = dark ? 'rgba(15, 23, 42, 0.96)' : 'rgba(255, 252, 246, 0.98)';
        rr(g, -w * 0.5, -h * 0.5, w, h, 28); g.fill();
        g.strokeStyle = hexRgba(accent, 0.85); g.lineWidth = 3; g.stroke();
        g.fillStyle = accent;
        g.beginPath(); g.arc(-w * 0.5 + 46, 0, 26, 0, Math.PI * 2); g.fill();
        g.strokeStyle = '#F8FAFC'; g.lineWidth = 2.4; g.lineJoin = 'round';
        g.strokeRect(-w * 0.5 + 34, -10, 24, 18);
        g.beginPath(); g.moveTo(-w * 0.5 + 34, -10); g.lineTo(-w * 0.5 + 46, 2); g.lineTo(-w * 0.5 + 58, -10); g.stroke();
        g.textAlign = 'left'; g.textBaseline = 'middle';
        const blockH = 22 + lines.length * 34;
        const titleY = -blockH * 0.5 + 10;
        g.fillStyle = accent;
        fitFont(g, title.toUpperCase(), w - 150, 20, 14, '800', 'system-ui, -apple-system, sans-serif');
        g.fillText(title.toUpperCase(), -w * 0.5 + 86, titleY);
        g.fillStyle = dark ? '#F8FAFC' : '#0F172A';
        g.font = '800 30px system-ui, -apple-system, sans-serif';
        lines.forEach((ln, i) => g.fillText(ln, -w * 0.5 + 86, titleY + 28 + i * 34));
        g.restore();
    }

    // Chat bubble with optional sender name. Distinct from comic speechBubble.
    function chatBubble(g, x, y, text, opts = {}) {
        const p = _accentProgress(opts);
        if (!p) return;
        const SW = stageW();
        const w = clamp(Number(opts.w) || Math.min(620, SW - 96), 360, SW - 72);
        const body = String(text || '').trim() || 'Hey';
        const from = String(opts.from || '').trim().slice(0, 22);
        const side = opts.side === 'right' ? 'right' : 'left';
        g.font = '800 30px system-ui, -apple-system, sans-serif';
        const lines = wrapLines(g, body, w - 56, 3);
        const h = Math.max(from ? 128 : 104, (from ? 52 : 28) + lines.length * 36);
        const [cx, cy] = _accentCenter(x, y, w, h);
        const accent = opts.accent || (side === 'right' ? '#2563EB' : '#0F766E');
        const fill = opts.bg || (side === 'right' ? accent : '#F8FAFC');
        const ink = side === 'right' && !opts.bg ? '#F8FAFC' : '#0F172A';
        g.save();
        g.translate(cx, cy);
        g.globalAlpha = p;
        g.scale(0.92 + 0.08 * p, 0.92 + 0.08 * p);
        g.fillStyle = 'rgba(0,0,0,0.22)';
        rr(g, -w * 0.5 + 5, -h * 0.5 + 8, w, h, 26); g.fill();
        g.fillStyle = fill;
        rr(g, -w * 0.5, -h * 0.5, w, h, 26); g.fill();
        const tailX = side === 'right' ? w * 0.5 - 28 : -w * 0.5 + 28;
        g.beginPath();
        g.moveTo(tailX - 12, h * 0.5 - 4);
        g.lineTo(tailX + (side === 'right' ? 18 : -18), h * 0.5 + 22);
        g.lineTo(tailX + 12, h * 0.5 - 4);
        g.closePath(); g.fill();
        g.textAlign = 'left'; g.textBaseline = 'middle';
        let ty = -h * 0.5 + (from ? 34 : 0) + (lines.length === 1 && !from ? h * 0.5 : 36);
        if (from) {
            g.fillStyle = side === 'right' && !opts.bg ? 'rgba(248,250,252,0.78)' : accent;
            fitFont(g, from, w - 48, 18, 13, '800', 'system-ui, -apple-system, sans-serif');
            g.fillText(from, -w * 0.5 + 24, -h * 0.5 + 28);
            ty = -h * 0.5 + 68;
        }
        g.fillStyle = ink;
        g.font = '800 30px system-ui, -apple-system, sans-serif';
        lines.forEach((ln, i) => g.fillText(ln, -w * 0.5 + 24, ty + i * 36));
        g.restore();
    }

    // Compact notification chip / pill.
    function notifyChip(g, x, y, text, opts = {}) {
        const p = _accentProgress(opts);
        if (!p) return;
        const label = String(text || '').trim() || 'Alert';
        const SW = stageW();
        g.font = '800 28px system-ui, -apple-system, sans-serif';
        const tw = Math.min(SW - 96, Math.max(280, g.measureText(label).width + 92));
        const th = 76;
        const [cx, cy] = _accentCenter(x, y, tw, th);
        const accent = opts.accent || '#F59E0B';
        const dark = opts.dark !== undefined ? opts.dark : !_lastBackdropLight;
        g.save();
        g.translate(cx, cy);
        g.globalAlpha = p;
        g.scale(0.92 + 0.08 * p, 0.92 + 0.08 * p);
        g.fillStyle = dark ? 'rgba(15, 23, 42, 0.96)' : 'rgba(255, 252, 246, 0.98)';
        g.strokeStyle = accent; g.lineWidth = 3;
        g.beginPath(); g.roundRect(-tw * 0.5, -th * 0.5, tw, th, 38); g.fill(); g.stroke();
        g.fillStyle = accent;
        g.beginPath(); g.arc(-tw * 0.5 + 34, 0, 12, 0, Math.PI * 2); g.fill();
        g.fillStyle = dark ? '#F8FAFC' : '#0F172A';
        g.textAlign = 'left'; g.textBaseline = 'middle';
        fitFont(g, label, tw - 78, 28, 18, '800', 'system-ui, -apple-system, sans-serif');
        g.fillText(label, -tw * 0.5 + 56, 1);
        g.restore();
    }

    // Color swatch callout for a named color or highlight.
    function colorCallout(g, x, y, text, opts = {}) {
        const p = _accentProgress(opts);
        if (!p) return;
        const label = String(text || '').trim() || 'Color';
        const SW = stageW();
        const w = clamp(Number(opts.w) || Math.min(560, SW - 96), 320, SW - 72);
        const h = 96;
        const [cx, cy] = _accentCenter(x, y, w, h);
        const color = opts.color || opts.accent || '#EF4444';
        const dark = opts.dark !== undefined ? opts.dark : !_lastBackdropLight;
        g.save();
        g.translate(cx, cy);
        g.globalAlpha = p;
        g.scale(0.92 + 0.08 * p, 0.92 + 0.08 * p);
        g.fillStyle = dark ? 'rgba(15, 23, 42, 0.96)' : 'rgba(255, 252, 246, 0.98)';
        rr(g, -w * 0.5, -h * 0.5, w, h, 22); g.fill();
        g.strokeStyle = hexRgba(color, 0.9); g.lineWidth = 3; g.stroke();
        g.fillStyle = color;
        g.beginPath(); g.arc(-w * 0.5 + 48, 0, 26, 0, Math.PI * 2); g.fill();
        g.strokeStyle = 'rgba(255,255,255,0.7)'; g.lineWidth = 3; g.stroke();
        g.fillStyle = dark ? '#F8FAFC' : '#0F172A';
        g.textAlign = 'left'; g.textBaseline = 'middle';
        fitFont(g, label, w - 110, 30, 18, '800', 'system-ui, -apple-system, sans-serif');
        g.fillText(label, -w * 0.5 + 88, 1);
        g.restore();
    }

    const StudioKit = Object.freeze({
        backdrop, roomBackdrop, sphere3D, glowRing, warpedGrid, bezelDial,
        studioCard, glassCard: studioCard, lineChart, isoProj, isoBox,
        paperWave, styledPath, pixelSprite, watercolorWash, highlighterSweep,
        dimensionLine, comicBurst, dossierCard, redString,
        speechBubble, pixelBar, flowArrow, titleBanner,
        calloutLabel, compareBars, cutawayLens, flowNode, hexRgba, shadeHex,
        messagePopup, chatBubble, notifyChip, colorCallout,
    });

    root.StudioCam = StudioCam;
    root.StudioKit = StudioKit;
})(typeof window !== 'undefined' ? window : globalThis);
