/* ============================================================================
   ShortClipr DrawGrammar — Procedural Style & Animation Primitives Engine
   ZERO hardcoded faces, ZERO hardcoded characters, ZERO hardcoded backgrounds.
   Provides pure low-level drawing, surface, lighting & animation primitives so
   every video's characters, faces, props, and worlds are drawn 100% uniquely
   in code based on each user input:
   - Ink & Cel-Shading: inkPath, celShape (zero g.clip() artifacts)
   - Surface Textures: halftone (comic/manga screentone), crosshatch (noir/engraving)
   - Decoupled Animation Grammar: squashStretch, smearTrail, speedLines,
     comicSfx, dizzyOrbit, energyAura, driftParticles (petal/ember/rain/snow/star/dust)
   - 100% deterministic at 30 FPS, VM-sandbox safe
   ============================================================================ */
(function (root) {
    'use strict';

    const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
    const isCtx = (g) => g && typeof g.beginPath === 'function';

    /* ── 1. Ink & Painter's-Order Cel-Shading Primitives ── */

    function inkPath(g, pathOrD, opts = {}) {
        if (!isCtx(g)) return;
        const fill = opts.fill || null;
        const stroke = opts.stroke !== undefined ? opts.stroke : '#16131c';
        const lw = opts.lineWidth !== undefined ? Number(opts.lineWidth) : 3.2;
        const p = typeof pathOrD === 'string' && typeof Path2D === 'function' ? new Path2D(pathOrD) : pathOrD;
        if (!p) return;
        g.save();
        if (fill) {
            g.fillStyle = fill;
            g.fill(p);
        }
        if (stroke && lw > 0) {
            g.strokeStyle = stroke;
            g.lineWidth = lw;
            g.lineCap = 'round';
            g.lineJoin = 'round';
            g.stroke(p);
        }
        g.restore();
    }

    function celShape(g, traceFn, opts = {}) {
        if (!isCtx(g) || typeof traceFn !== 'function') return;
        const base = opts.base || '#60a5fa';
        const shade = opts.shade || null;
        const ink = opts.ink !== undefined ? opts.ink : '#16131c';
        const lw = opts.lineWidth !== undefined ? Number(opts.lineWidth) : 3.4;
        g.save();
        g.beginPath();
        traceFn(g);
        g.fillStyle = base;
        g.fill();
        if (shade) {
            g.save();
            g.translate(Number(opts.shadeX) || -4, Number(opts.shadeY) || 4);
            g.globalAlpha = Number(opts.shadeAlpha) || 0.22;
            g.fillStyle = shade;
            g.fill();
            g.restore();
        }
        if (ink && lw > 0) {
            g.strokeStyle = ink;
            g.lineWidth = lw;
            g.lineCap = 'round';
            g.lineJoin = 'round';
            g.stroke();
        }
        g.restore();
    }

    /* ── 2. Surface & Print Texture Primitives (Comic / Manga / Noir / Engraving) ── */

    function halftone(g, x, y, w, h, opts = {}) {
        if (!isCtx(g)) return;
        const spacing = Math.max(10, Number(opts.spacing) || 18);
        const maxR = Math.max(1, Number(opts.maxR) || 4.2);
        const color = opts.color || 'rgba(15, 23, 42, 0.16)';
        const mode = opts.mode || 'vertical'; // 'vertical' | 'radial' | 'uniform'
        const cx = x + w * 0.5;
        const cy = y + h * 0.5;
        const maxD = Math.hypot(w * 0.5, h * 0.5) || 1;
        g.save();
        g.fillStyle = color;
        for (let py = y + spacing * 0.5; py < y + h; py += spacing) {
            for (let px = x + spacing * 0.5; px < x + w; px += spacing) {
                let factor = 0.6;
                if (mode === 'vertical') factor = (py - y) / Math.max(1, h);
                else if (mode === 'radial') factor = Math.hypot(px - cx, py - cy) / maxD;
                const r = maxR * clamp(factor, 0.15, 1);
                g.beginPath();
                g.arc(px, py, r, 0, Math.PI * 2);
                g.fill();
            }
        }
        g.restore();
    }

    function crosshatch(g, x, y, w, h, opts = {}) {
        if (!isCtx(g)) return;
        const spacing = Math.max(8, Number(opts.spacing) || 14);
        const color = opts.color || 'rgba(20, 16, 12, 0.18)';
        const lw = Number(opts.lineWidth) || 1.2;
        g.save();
        g.strokeStyle = color;
        g.lineWidth = lw;
        for (let d = -h; d < w + h; d += spacing) {
            g.beginPath();
            g.moveTo(x + d, y);
            g.lineTo(x + d - h * 0.6, y + h);
            g.stroke();
        }
        if (opts.double) {
            for (let d = -h; d < w + h; d += spacing * 1.4) {
                g.beginPath();
                g.moveTo(x + d, y);
                g.lineTo(x + d + h * 0.6, y + h);
                g.stroke();
            }
        }
        g.restore();
    }

    /* ── 3. Decoupled Animation Grammar Primitives ── */

    function squashStretch(g, anchorX, anchorY, amount = 0) {
        if (!isCtx(g)) return;
        const s = clamp(Number(amount) || 0, -0.45, 0.45);
        const sx = 1 + s;
        const sy = 1 / sx;
        g.translate(anchorX, anchorY);
        g.scale(sx, sy);
        g.translate(-anchorX, -anchorY);
    }

    function smearTrail(g, drawFn, dx = -18, dy = 0, steps = 3) {
        if (!isCtx(g) || typeof drawFn !== 'function') return;
        const n = clamp(Math.round(Number(steps) || 3), 1, 6);
        for (let i = n; i >= 1; i--) {
            g.save();
            g.globalAlpha = (0.38 / n) * (n - i + 1);
            g.translate((dx * i) / n, (dy * i) / n);
            drawFn(g, i / n);
            g.restore();
        }
    }

    function speedLines(g, cx, cy, R = 900, t = 0, opts = {}) {
        if (!isCtx(g)) return;
        const count = clamp(Math.round(Number(opts.count) || 48), 16, 96);
        const innerR = Number(opts.innerR) || R * 0.34;
        const color = opts.color || 'rgba(18, 14, 28, 0.78)';
        g.save();
        g.translate(cx, cy);
        g.fillStyle = color;
        for (let i = 0; i < count; i++) {
            const a = (i / count) * Math.PI * 2 + Math.sin(t * 20 + i) * 0.008;
            const r0 = innerR * (0.84 + ((i * 37) % 10) * 0.036);
            const w = 0.007 + ((i * 19) % 5) * 0.003;
            g.beginPath();
            g.moveTo(Math.cos(a) * r0, Math.sin(a) * r0);
            g.lineTo(Math.cos(a - w) * R, Math.sin(a - w) * R);
            g.lineTo(Math.cos(a + w) * R, Math.sin(a + w) * R);
            g.closePath();
            g.fill();
        }
        g.restore();
    }

    function comicSfx(g, x, y, text = 'POW!', opts = {}) {
        if (!isCtx(g)) return;
        const scale = Number(opts.scale) || 1;
        const pop = opts.pop !== undefined ? Number(opts.pop) : 1;
        const t = Number(opts.t) || 0;
        const rot = (Number(opts.rot) || -0.07) + Math.sin(t * 14) * 0.025;
        const outer = opts.outerColor || '#ff3d00';
        const inner = opts.innerColor || '#ffea00';
        const ink = opts.ink || '#16131c';
        const spikes = clamp(Math.round(Number(opts.spikes) || 14), 8, 18);

        const polyStar = (outerR, innerR, fill, lw) => {
            g.beginPath();
            for (let i = 0; i < spikes * 2; i++) {
                const r = i % 2 === 0 ? outerR : innerR;
                const a = (i * Math.PI) / spikes;
                if (i === 0) g.moveTo(Math.cos(a) * r, Math.sin(a) * r);
                else g.lineTo(Math.cos(a) * r, Math.sin(a) * r);
            }
            g.closePath();
            g.fillStyle = fill; g.fill();
            g.strokeStyle = ink; g.lineWidth = lw; g.lineJoin = 'round'; g.stroke();
        };

        g.save();
        g.translate(x, y);
        g.rotate(rot);
        g.scale(scale * pop, scale * pop);
        polyStar(180, 104, outer, 4.4);
        polyStar(154, 88, inner, 3.4);
        const label = String(text || 'POW!').toUpperCase();
        const fontSize = label.length > 6 ? 60 : 76;
        g.font = `900 ${fontSize}px Impact, "Arial Black", sans-serif`;
        g.textAlign = 'center';
        g.textBaseline = 'middle';
        g.fillStyle = ink;
        for (let d = 8; d >= 1; d--) g.fillText(label, d, d + 2);
        const tg = g.createLinearGradient(0, -38, 0, 38);
        tg.addColorStop(0, opts.textTop || '#ff2a55');
        tg.addColorStop(1, opts.textBot || '#9b001c');
        g.fillStyle = tg;
        g.fillText(label, 0, 2);
        g.strokeStyle = ink; g.lineWidth = 4; g.strokeText(label, 0, 2);
        g.restore();
    }

    function dizzyOrbit(g, x, y, t = 0, opts = {}) {
        if (!isCtx(g)) return;
        const rx = Number(opts.rx) || 88;
        const ry = Number(opts.ry) || 22;
        const count = clamp(Math.round(Number(opts.count) || 3), 2, 6);
        const starR = Number(opts.starR) || 18;
        const color = opts.color || '#ffea00';
        const ink = opts.ink || '#16131c';
        g.save();
        g.translate(x, y);
        g.strokeStyle = 'rgba(255,255,255,0.85)'; g.lineWidth = 2.6; g.setLineDash([7, 6]);
        g.beginPath(); g.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2); g.stroke();
        g.setLineDash([]);
        for (let i = 0; i < count; i++) {
            const a = t * 3.4 + (i * Math.PI * 2) / count;
            const sx = Math.cos(a) * rx;
            const sy = Math.sin(a) * ry;
            const d = 0.78 + 0.25 * Math.sin(a);
            g.save(); g.translate(sx, sy); g.rotate(a * 0.4);
            g.beginPath();
            for (let k = 0; k < 10; k++) {
                const rr = (k % 2 === 0 ? starR : starR * 0.45) * d;
                const ka = (k * Math.PI) / 5 - Math.PI / 2;
                if (k === 0) g.moveTo(Math.cos(ka) * rr, Math.sin(ka) * rr);
                else g.lineTo(Math.cos(ka) * rr, Math.sin(ka) * rr);
            }
            g.closePath();
            g.fillStyle = color; g.fill();
            g.strokeStyle = ink; g.lineWidth = 2.4; g.stroke();
            g.restore();
        }
        g.restore();
    }

    function energyAura(g, x, y, r = 150, t = 0, opts = {}) {
        if (!isCtx(g)) return;
        const color = opts.color || '#38bdf8';
        const core = opts.core || '#ffffff';
        g.save();
        g.translate(x, y);
        const flicker = Math.sin(t * 22) * (r * 0.06);
        const rad = g.createRadialGradient(0, 0, r * 0.12, 0, 0, r + flicker);
        rad.addColorStop(0, core);
        rad.addColorStop(0.45, color);
        rad.addColorStop(1, 'rgba(0,0,0,0)');
        g.globalAlpha = Number(opts.alpha) || 0.55;
        g.fillStyle = rad;
        g.beginPath();
        g.ellipse(0, 0, (r + flicker) * 0.85, r + flicker, 0, 0, Math.PI * 2);
        g.fill();
        g.restore();
    }

    function driftParticles(g, W, H, t = 0, opts = {}) {
        if (!isCtx(g)) return;
        const shape = opts.shape || 'dust'; // 'petal' | 'ember' | 'rain' | 'snow' | 'star' | 'dust'
        const count = clamp(Math.round(Number(opts.count) || 26), 4, 80);
        const speed = Number(opts.speed) || 46;
        const color = opts.color || (shape === 'petal' ? 'rgba(255,183,213,0.85)' : shape === 'ember' ? 'rgba(251,146,60,0.9)' : 'rgba(255,255,255,0.65)');
        g.save();
        g.fillStyle = color;
        g.strokeStyle = color;
        for (let i = 0; i < count; i++) {
            const s1 = i * 97.31;
            const s2 = i * 53.17;
            const dirY = shape === 'ember' ? -1 : 1;
            const px = (((s1 * 13.7 + t * speed * (shape === 'rain' ? 0.5 : 0.9)) % (W + 60)) + (W + 60)) % (W + 60) - 30;
            const py = (((s2 * 11.3 + t * speed * dirY * (shape === 'rain' ? 6 : 1.1)) % (H + 60)) + (H + 60)) % (H + 60) - 30;
            if (shape === 'rain') {
                g.lineWidth = 1.6;
                g.beginPath(); g.moveTo(px, py); g.lineTo(px - 8, py + 24); g.stroke();
            } else if (shape === 'petal') {
                g.save(); g.translate(px, py); g.rotate(t * 2 + i);
                g.beginPath(); g.ellipse(0, 0, 8, 4.5, 0, 0, Math.PI * 2); g.fill();
                g.restore();
            } else {
                const rad = shape === 'star' ? (1.2 + (i % 3) * 0.9) : (2.2 + (i % 4) * 1.1);
                g.beginPath(); g.arc(px, py, rad, 0, Math.PI * 2); g.fill();
            }
        }
        g.restore();
    }

    root.DrawGrammar = {
        inkPath,
        celShape,
        halftone,
        crosshatch,
        squashStretch,
        smearTrail,
        speedLines,
        comicSfx,
        dizzyOrbit,
        energyAura,
        driftParticles,
    };
})(typeof window !== 'undefined' ? window : globalThis);
