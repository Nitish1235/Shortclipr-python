/* ============================================================================
   ShortClipr ComicRig — Studio 2D Comic & Cartoon Character Engine
   Pure HTML5 Canvas 2D parametric character rig with:
   - Variable-width tapered comic ink ribbons
   - 5 sculpted head silhouettes, 7 layered hair styles, 6 tailored outfits
   - 10 broadcast-grade facial expressions (wild-take panic, shock, rage, happy,
     laugh, smug, sad, deadpan, determined, neutral) with dynamic eyes, pinpoint
     pupils, stress veins, bezier brows, tooth-ridge + wavy-tongue mouths & FX
   - 9 unambiguous semantic body poses + real hands with fingers + held prop hook
   - Canonical 440px height at scale=1.0, (x, y) at bottom of feet
   - Zero g.clip() inside faces (100% painter's-order cel shading)
   ============================================================================ */
(function (root) {
    'use strict';

    const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
    const lerp = (a, b, u) => a + (b - a) * u;
    const isCtx = (g) => g && typeof g.beginPath === 'function';

    /* ── Color Helpers ── */
    function parseHex(hex) {
        const s = String(hex || '#888888').replace('#', '').trim();
        if (s.length === 3) {
            return [parseInt(s[0] + s[0], 16), parseInt(s[1] + s[1], 16), parseInt(s[2] + s[2], 16)];
        }
        if (s.length >= 6) {
            return [parseInt(s.slice(0, 2), 16), parseInt(s.slice(2, 4), 16), parseInt(s.slice(4, 6), 16)];
        }
        return [136, 136, 136];
    }

    function shadeHex(hex, factor) {
        const [r, g, b] = parseHex(hex);
        const f = Number(factor);
        const nr = clamp(Math.round(f < 0 ? r * (1 + f) : r + (255 - r) * f), 0, 255);
        const ng = clamp(Math.round(f < 0 ? g * (1 + f) : g + (255 - g) * f), 0, 255);
        const nb = clamp(Math.round(f < 0 ? b * (1 + f) : b + (255 - b) * f), 0, 255);
        return `rgb(${nr},${ng},${nb})`;
    }

    function rgbaHex(hex, alpha) {
        const [r, g, b] = parseHex(hex);
        return `rgba(${r},${g},${b},${clamp(Number(alpha) || 0, 0, 1)})`;
    }

    /* ── 1. Variable-Width Tapered Comic Ink Ribbon ── */
    function inkRibbon(g, pts, opts = {}) {
        if (!isCtx(g) || !Array.isArray(pts) || pts.length < 2) return;
        const baseW = Math.max(1.5, Number(opts.width) || 6);
        const color = opts.color || '#181124';
        const taperStart = opts.taperStart !== undefined ? Number(opts.taperStart) : 0.18;
        const taperEnd = opts.taperEnd !== undefined ? Number(opts.taperEnd) : 0.18;
        const left = [];
        const right = [];
        const n = pts.length;
        for (let i = 0; i < n; i++) {
            const p = pts[i];
            const prev = pts[Math.max(0, i - 1)];
            const next = pts[Math.min(n - 1, i + 1)];
            const dx = next[0] - prev[0];
            const dy = next[1] - prev[1];
            const len = Math.hypot(dx, dy) || 1;
            const nx = -dy / len;
            const ny = dx / len;
            const u = i / Math.max(1, n - 1);
            let taper = 1;
            if (u < 0.2) taper = lerp(taperStart, 1, u / 0.2);
            else if (u > 0.8) taper = lerp(1, taperEnd, (u - 0.8) / 0.2);
            const pressure = p.length > 2 && Number.isFinite(p[2]) ? p[2] : 1;
            const hw = (baseW * taper * pressure) * 0.5;
            left.push([p[0] + nx * hw, p[1] + ny * hw]);
            right.push([p[0] - nx * hw, p[1] - ny * hw]);
        }
        g.save();
        g.fillStyle = color;
        g.beginPath();
        g.moveTo(left[0][0], left[0][1]);
        for (let i = 1; i < left.length; i++) g.lineTo(left[i][0], left[i][1]);
        for (let i = right.length - 1; i >= 0; i--) g.lineTo(right[i][0], right[i][1]);
        g.closePath();
        g.fill();
        g.restore();
    }

    /* ── 2. Dramatic Comic Radial Sunburst Backdrop (like modern-expressive-cartoon) ── */
    function radialBurst(g, cx, cy, R, opts = {}) {
        if (!isCtx(g)) return;
        const rays = Math.max(10, Math.min(48, Math.round(Number(opts.rays) || 22)));
        const t = Number(opts.t) || 0;
        const spin = Number(opts.spin) || 0.28;
        const c1 = opts.color1 || '#ff5e1a';
        const c2 = opts.color2 || '#ffb82e';
        const cCore = opts.core || '#fff3a8';
        const maxR = Math.max(200, Number(R) || 1400);

        g.save();
        // Base vibrant radial gradient
        const bg = g.createRadialGradient(cx, cy, maxR * 0.04, cx, cy, maxR);
        bg.addColorStop(0, cCore);
        bg.addColorStop(0.32, c2);
        bg.addColorStop(1, c1);
        g.fillStyle = bg;
        g.fillRect(cx - maxR, cy - maxR, maxR * 2, maxR * 2);

        // Alternating comic rays
        g.translate(cx, cy);
        g.rotate(t * spin);
        const step = (Math.PI * 2) / rays;
        for (let i = 0; i < rays; i++) {
            const a0 = i * step;
            const a1 = a0 + step * (0.42 + 0.08 * Math.sin(i * 3.1));
            g.beginPath();
            g.moveTo(0, 0);
            g.lineTo(Math.cos(a0) * maxR, Math.sin(a0) * maxR);
            g.lineTo(Math.cos(a1) * maxR, Math.sin(a1) * maxR);
            g.closePath();
            g.fillStyle = i % 2 === 0 ? 'rgba(255,248,210,0.34)' : 'rgba(180,25,10,0.22)';
            g.fill();
        }
        // White comic streak lines radiating outward
        g.strokeStyle = 'rgba(255,255,255,0.48)';
        g.lineCap = 'round';
        for (let i = 0; i < rays; i++) {
            const a = i * step + step * 0.22;
            const r0 = maxR * (0.20 + (i % 3) * 0.07);
            g.lineWidth = (i % 2 === 0 ? 5 : 2.5);
            g.beginPath();
            g.moveTo(Math.cos(a) * r0, Math.sin(a) * r0);
            g.lineTo(Math.cos(a) * maxR, Math.sin(a) * maxR);
            g.stroke();
        }
        g.restore();
    }

    /* ── 3. Comic Speed Lines Overlay ── */
    function speedLines(g, cx, cy, R, t = 0, opts = {}) {
        if (!isCtx(g)) return;
        const count = Math.max(12, Math.min(60, Math.round(Number(opts.count) || 28)));
        const color = opts.color || 'rgba(24,17,36,0.55)';
        const innerR = Math.max(80, Number(opts.innerR) || R * 0.34);
        const pulse = Math.floor(t * 12) * 0.37;
        g.save();
        g.translate(cx, cy);
        g.fillStyle = color;
        for (let i = 0; i < count; i++) {
            const a = (i / count) * Math.PI * 2 + Math.sin(i * 7.3 + pulse) * 0.04;
            const rStart = innerR * (0.88 + 0.28 * Math.abs(Math.sin(i * 4.1 + pulse)));
            const spread = 0.012 + (i % 3) * 0.006;
            g.beginPath();
            g.moveTo(Math.cos(a) * rStart, Math.sin(a) * rStart);
            g.lineTo(Math.cos(a - spread) * R, Math.sin(a - spread) * R);
            g.lineTo(Math.cos(a + spread) * R, Math.sin(a + spread) * R);
            g.closePath();
            g.fill();
        }
        g.restore();
    }

    /* ── 4. Pose Presets (Outward-Verified Angles: +aL left outward, -aR right outward;
       +eL bends left forearm UP/INWARD toward head, -eR bends right forearm UP/INWARD!) ── */
    const POSES = {
        idle:          { aL: 0.16, eL: -0.14, aR: 0.16, eR:  0.14, handL: 'open',       handR: 'open' },
        hold_prop:     { aL: 0.22, eL: -0.18, aR: 0.92, eR: -0.72, handL: 'open',       handR: 'grip' },
        hands_on_head: { aL: 2.02, eL:  1.88, aR: 2.02, eR: -1.88, handL: 'panic_grip', handR: 'panic_grip' },
        point:         { aL: 0.20, eL: -0.18, aR: 1.52, eR: -0.08, handL: 'fist',       handR: 'point' },
        hands_up:      { aL: 2.52, eL:  0.22, aR: 2.52, eR: -0.22, handL: 'open',       handR: 'open' },
        hands_on_hips: { aL: 0.78, eL: -1.32, aR: 0.78, eR:  1.32, handL: 'fist',       handR: 'fist' },
        walk:          { aL: 0.32, eL: -0.24, aR: 0.32, eR:  0.24, handL: 'open',       handR: 'open' },
        recoil:        { aL: 1.48, eL:  1.05, aR: 1.48, eR: -1.05, handL: 'open',       handR: 'open' },
        shrug:         { aL: 1.15, eL:  1.22, aR: 1.15, eR: -1.22, handL: 'open',       handR: 'open' },
    };

    /* ── 5. 10 Broadcast-Grade Facial Expressions ── */
    const EXPRS = {
        neutral:    { eyeW: 1.0,  eyeH: 1.0,  pupilS: 1.0,  lidTop: 0.0,  lidBot: 0.0,  browY: 0,   browSlant:  0.0,  mouth: 'neutral', veins: false, sweat: false, blush: 0.20, dreadShadow: 0.0,  angerVein: false },
        happy:      { eyeW: 1.04, eyeH: 0.94, pupilS: 1.06, lidTop: 0.0,  lidBot: 0.16, browY: -7,  browSlant: -0.14, mouth: 'grin',    veins: false, sweat: false, blush: 0.42, dreadShadow: 0.0,  angerVein: false },
        laugh:      { eyeW: 1.06, eyeH: 0.48, pupilS: 0.0,  lidTop: 0.0,  lidBot: 0.0,  browY: -10, browSlant: -0.18, mouth: 'laugh',   veins: false, sweat: false, blush: 0.50, dreadShadow: 0.0,  angerVein: false, arcEyes: true },
        shock:      { eyeW: 1.24, eyeH: 1.28, pupilS: 0.26, lidTop: 0.0,  lidBot: 0.0,  browY: -16, browSlant: -0.22, mouth: 'shock',   veins: true,  sweat: true,  blush: 0.0,  dreadShadow: 0.22, angerVein: false },
        panic:      { eyeW: 1.30, eyeH: 1.34, pupilS: 0.20, lidTop: 0.0,  lidBot: 0.0,  browY: -18, browSlant:  0.26, mouth: 'scream',  veins: true,  sweat: true,  blush: 0.0,  dreadShadow: 0.48, angerVein: false },
        rage:       { eyeW: 1.12, eyeH: 0.98, pupilS: 0.34, lidTop: 0.28, lidBot: 0.12, browY:  9,  browSlant:  0.52, mouth: 'grit',    veins: true,  sweat: false, blush: 0.48, dreadShadow: 0.32, angerVein: true  },
        smug:       { eyeW: 1.0,  eyeH: 0.72, pupilS: 0.92, lidTop: 0.38, lidBot: 0.06, browY: -4,  browSlant: -0.22, mouth: 'smirk',   veins: false, sweat: false, blush: 0.18, dreadShadow: 0.0,  angerVein: false, asymBrow: true },
        sad:        { eyeW: 1.0,  eyeH: 0.96, pupilS: 1.08, lidTop: 0.18, lidBot: 0.10, browY: -8,  browSlant: -0.40, mouth: 'frown',   veins: false, sweat: true,  blush: 0.22, dreadShadow: 0.16, angerVein: false },
        deadpan:    { eyeW: 1.0,  eyeH: 0.60, pupilS: 0.85, lidTop: 0.48, lidBot: 0.0,  browY:  2,  browSlant:  0.0,  mouth: 'flat',    veins: false, sweat: false, blush: 0.0,  dreadShadow: 0.0,  angerVein: false },
        determined: { eyeW: 1.04, eyeH: 0.82, pupilS: 0.88, lidTop: 0.22, lidBot: 0.10, browY:  5,  browSlant:  0.34, mouth: 'grit',    veins: false, sweat: false, blush: 0.12, dreadShadow: 0.08, angerVein: false },
    };

    /* ── Helper: Real Articulated Comic Hand (Palm + Thumb + Fingers) ── */
    function drawHand(g, kind, skin, skinShade, ink, inkW, mirror = 1) {
        g.save();
        g.scale(mirror, 1);
        g.lineCap = 'round';
        g.lineJoin = 'round';
        g.fillStyle = skin;
        g.strokeStyle = ink;
        g.lineWidth = inkW;

        if (kind === 'fist' || kind === 'grip') {
            // Sculpted closed fist / grip with thumb & curled finger ridges
            g.beginPath();
            g.moveTo(-13, -10);
            g.bezierCurveTo(-17, 2, -14, 15, -2, 16);
            g.bezierCurveTo(11, 17, 17, 9, 15, -4);
            g.bezierCurveTo(14, -13, 2, -16, -13, -10);
            g.closePath();
            g.fill();
            g.stroke();
            // Curled finger knuckle creases
            g.lineWidth = inkW * 0.55;
            for (const fx of [-5, 2, 8]) {
                g.beginPath();
                g.moveTo(fx, 1);
                g.quadraticCurveTo(fx + 1, 8, fx - 1, 13);
                g.stroke();
            }
            // Wrapping thumb
            g.fillStyle = skinShade;
            g.lineWidth = inkW * 0.85;
            g.beginPath();
            g.ellipse(-8, 1, 9, 5.5, -0.35, 0, Math.PI * 2);
            g.fill();
            g.stroke();
        } else if (kind === 'point') {
            // Pointing hand with extended index finger + curled other fingers + thumb
            g.beginPath();
            g.moveTo(-12, -8);
            g.bezierCurveTo(-15, 6, -10, 15, 2, 14);
            g.lineTo(8, 10);
            g.lineTo(12, 34); // extended index finger
            g.bezierCurveTo(13, 40, 4, 41, 3, 34);
            g.lineTo(0, 12);
            g.bezierCurveTo(11, 12, 15, 0, 12, -8);
            g.closePath();
            g.fill();
            g.stroke();
            // Thumb tucked on side
            g.beginPath();
            g.ellipse(-10, 2, 6, 9, 0.35, 0, Math.PI * 2);
            g.fill();
            g.stroke();
        } else if (kind === 'panic_grip') {
            // Chunky expressive cartoon hand gripping hair/head (like modern-expressive-cartoon!)
            g.beginPath();
            g.moveTo(-16, -10);
            g.bezierCurveTo(-20, 4, -16, 18, -4, 19);
            g.bezierCurveTo(8, 20, 18, 14, 18, 0);
            g.bezierCurveTo(18, -12, 4, -18, -16, -10);
            g.closePath();
            g.fill();
            g.stroke();
            // 3 curved gripping knuckles
            g.lineWidth = inkW * 0.65;
            for (let i = 0; i < 3; i++) {
                const fy = -5 + i * 7.5;
                g.beginPath();
                g.moveTo(-4, fy);
                g.quadraticCurveTo(8, fy - 2, 14, fy + 3);
                g.stroke();
            }
        } else {
            // Open expressive hand with thumb + 4 splayed fingers
            g.beginPath();
            g.moveTo(-12, -10);
            // Thumb
            g.bezierCurveTo(-22, -4, -23, 6, -14, 8);
            g.lineTo(-10, 10);
            // Finger 1
            g.lineTo(-11, 24);
            g.bezierCurveTo(-11, 29, -4, 29, -4, 24);
            g.lineTo(-3, 12);
            // Finger 2
            g.lineTo(-1, 27);
            g.bezierCurveTo(-1, 32, 6, 32, 6, 26);
            g.lineTo(5, 11);
            // Finger 3
            g.lineTo(8, 24);
            g.bezierCurveTo(9, 29, 15, 28, 14, 22);
            g.lineTo(12, 8);
            // Pinky & side of palm
            g.bezierCurveTo(18, 4, 16, -8, 9, -11);
            g.closePath();
            g.fill();
            g.stroke();
        }
        g.restore();
    }

    /* ── Helper: Layered Hair (Back Layer & Front Bangs/Tufts) ── */
    function drawHairBack(g, style, hair, hairDark, ink, inkW) {
        g.save();
        g.fillStyle = hairDark;
        g.strokeStyle = ink;
        g.lineWidth = inkW;
        g.lineCap = 'round';
        g.lineJoin = 'round';

        if (style === 'bun_bangs') {
            // High messy cartoon bun on top-right + back volume (inspired by modern-expressive-cartoon!)
            g.fillStyle = hair;
            g.beginPath();
            g.arc(38, -116, 34, 0, Math.PI * 2);
            g.fill();
            // Cel shadow on lower half of bun
            g.fillStyle = hairDark;
            g.beginPath();
            g.arc(41, -110, 27, 0.1, Math.PI * 1.1);
            g.fill();
            g.beginPath();
            g.arc(38, -116, 34, 0, Math.PI * 2);
            g.stroke();
            // Back hair base behind ears
            g.fillStyle = hairDark;
            g.beginPath();
            g.moveTo(-64, -74);
            g.bezierCurveTo(-72, -30, -64, 8, -46, 18);
            g.lineTo(48, 18);
            g.bezierCurveTo(66, 8, 72, -30, 64, -74);
            g.closePath();
            g.fill();
            g.stroke();
        } else if (style === 'long_wavy') {
            g.beginPath();
            g.moveTo(-68, -78);
            g.bezierCurveTo(-84, -20, -78, 36, -62, 68);
            g.quadraticCurveTo(-30, 56, 0, 68);
            g.quadraticCurveTo(32, 56, 64, 68);
            g.bezierCurveTo(80, 36, 84, -20, 68, -78);
            g.closePath();
            g.fill();
            g.stroke();
        } else if (style === 'bob') {
            g.beginPath();
            g.moveTo(-68, -76);
            g.bezierCurveTo(-78, -28, -74, 14, -54, 24);
            g.lineTo(54, 24);
            g.bezierCurveTo(74, 14, 78, -28, 68, -76);
            g.closePath();
            g.fill();
            g.stroke();
        } else if (style === 'curly') {
            g.fillStyle = hair;
            const puffs = [[-56, -78, 28], [-64, -46, 26], [-58, -12, 24], [56, -78, 28], [64, -46, 26], [58, -12, 24], [0, -104, 34], [-34, -96, 30], [34, -96, 30]];
            for (const [px, py, pr] of puffs) {
                g.beginPath();
                g.arc(px, py, pr, 0, Math.PI * 2);
                g.fill();
                g.stroke();
            }
        } else if (style === 'spiky') {
            g.fillStyle = hair;
            g.beginPath();
            g.moveTo(-66, -54);
            g.lineTo(-86, -86);
            g.lineTo(-56, -92);
            g.lineTo(-64, -128);
            g.lineTo(-28, -112);
            g.lineTo(0, -142);
            g.lineTo(26, -112);
            g.lineTo(66, -130);
            g.lineTo(56, -90);
            g.lineTo(86, -82);
            g.lineTo(64, -52);
            g.closePath();
            g.fill();
            g.stroke();
        }
        g.restore();
    }

    function drawHairFront(g, style, hair, hairDark, hairLight, ink, inkW) {
        g.save();
        g.fillStyle = hair;
        g.strokeStyle = ink;
        g.lineWidth = inkW;
        g.lineCap = 'round';
        g.lineJoin = 'round';

        if (style === 'bun_bangs' || style === 'bob' || style === 'long_wavy') {
            // Chunky expressive cartoon bangs sitting cleanly ABOVE the eyes & brows + side framing locks
            g.beginPath();
            g.moveTo(-64, -76);
            g.bezierCurveTo(-68, -118, -32, -138, 0, -138);
            g.bezierCurveTo(36, -138, 68, -118, 64, -76);
            // Right side framing lock
            g.quadraticCurveTo(64, -42, 56, -24);
            g.quadraticCurveTo(50, -48, 50, -82);
            // Chunky notched bangs cleanly across upper forehead (y = -98..-84)
            g.lineTo(36, -98);
            g.lineTo(28, -84);
            g.lineTo(14, -98);
            g.lineTo(4, -84);
            g.lineTo(-14, -98);
            g.lineTo(-24, -84);
            g.lineTo(-38, -98);
            g.lineTo(-50, -82);
            // Left side framing lock
            g.quadraticCurveTo(-50, -48, -56, -24);
            g.quadraticCurveTo(-64, -42, -64, -76);
            g.closePath();
            g.fill();
            g.stroke();
            // Stray expressive cowlick tufts on top
            g.beginPath();
            g.moveTo(-26, -132);
            g.quadraticCurveTo(-36, -148, -16, -140);
            g.moveTo(14, -134);
            g.quadraticCurveTo(22, -150, 34, -136);
            g.stroke();
        } else if (style === 'spiky') {
            g.beginPath();
            g.moveTo(-64, -78);
            g.bezierCurveTo(-60, -118, -24, -134, 0, -134);
            g.bezierCurveTo(28, -134, 62, -118, 64, -78);
            g.lineTo(48, -76);
            g.lineTo(36, -98);
            g.lineTo(16, -80);
            g.lineTo(0, -100);
            g.lineTo(-18, -80);
            g.lineTo(-36, -98);
            g.lineTo(-48, -76);
            g.closePath();
            g.fill();
            g.stroke();
        } else if (style === 'pompadour') {
            g.beginPath();
            g.moveTo(-62, -78);
            g.bezierCurveTo(-74, -120, -40, -156, 16, -150);
            g.bezierCurveTo(68, -144, 82, -110, 62, -78);
            g.quadraticCurveTo(26, -96, -16, -90);
            g.quadraticCurveTo(-44, -86, -62, -78);
            g.closePath();
            g.fill();
            g.stroke();
        } else if (style === 'curly') {
            const frontPuffs = [[-40, -102, 22], [-14, -108, 24], [14, -108, 24], [40, -102, 22]];
            for (const [px, py, pr] of frontPuffs) {
                g.beginPath();
                g.arc(px, py, pr, 0, Math.PI * 2);
                g.fill();
                g.stroke();
            }
        } else {
            // 'short_messy' default
            g.beginPath();
            g.moveTo(-64, -78);
            g.bezierCurveTo(-66, -118, -30, -138, 4, -136);
            g.bezierCurveTo(38, -134, 68, -116, 64, -78);
            g.quadraticCurveTo(44, -98, 24, -84);
            g.quadraticCurveTo(8, -98, -12, -84);
            g.quadraticCurveTo(-34, -98, -50, -82);
            g.closePath();
            g.fill();
            g.stroke();
        }

        // Specular cartoon hair highlight ribbon
        g.strokeStyle = rgbaHex(hairLight, 0.55);
        g.lineWidth = 6.5;
        g.beginPath();
        g.moveTo(-34, -112);
        g.quadraticCurveTo(0, -124, 32, -110);
        g.stroke();
        g.restore();
    }

    /* ── Helper: Continuous Parametric FaceDNA Rig (Infinite Face Structures, 100% Code-Controlled Animation) ── */
    function resolveFaceDNA(spec) {
        const s = spec || {};
        const d = (s.dna && typeof s.dna === 'object') ? s.dna : {};
        const preset = String(s.faceStyle || s.headStyle || d.faceStyle || 'round_cartoon').toLowerCase().trim();
        const base =
            (preset === 'anime' || preset === 'anime_sharp')
                ? { headWidth: 0.94, headHeight: 1.04, jawWidth: 0.36, cheekFullness: 0.86, chinRoundness: 0.12, eyeShape: 'almond', eyeScaleX: 1.0, eyeScaleY: 0.78, eyeTilt: 0.09, eyeSpacing: 1.0, noseShape: 'minimal_shadow', browWeight: 0.85, renderStyle: 'anime_crisp' }
            : (preset === 'editorial' || preset === 'minimal' || preset === 'editorial_minimal')
                ? { headWidth: 0.88, headHeight: 1.02, jawWidth: 0.72, cheekFullness: 0.88, chinRoundness: 0.82, eyeShape: 'minimal_dot', eyeScaleX: 0.85, eyeScaleY: 0.95, eyeTilt: 0, eyeSpacing: 0.92, noseShape: 'minimal_shadow', browWeight: 0.72, renderStyle: 'editorial_flat' }
            : (preset === 'angular' || preset === 'hero' || preset === 'angular_comic')
                ? { headWidth: 1.0, headHeight: 1.04, jawWidth: 0.96, cheekFullness: 0.90, chinRoundness: 0.88, eyeShape: 'narrow', eyeScaleX: 0.95, eyeScaleY: 0.62, eyeTilt: 0.04, eyeSpacing: 1.0, noseShape: 'straight_bridge', browWeight: 1.35, renderStyle: 'cel_ink' }
            : (preset === 'oval' || preset === 'indie' || preset === 'storybook' || preset === 'oval_indie')
                ? { headWidth: 0.92, headHeight: 1.12, jawWidth: 0.62, cheekFullness: 1.04, chinRoundness: 0.62, eyeShape: 'wide_oval', eyeScaleX: 0.72, eyeScaleY: 0.82, eyeTilt: 0, eyeSpacing: 0.92, noseShape: 'button', browWeight: 0.95, renderStyle: 'painterly_soft' }
            : { headWidth: 1.0, headHeight: 1.0, jawWidth: 0.70, cheekFullness: 1.06, chinRoundness: 0.58, eyeShape: 'round', eyeScaleX: 1.0, eyeScaleY: 1.0, eyeTilt: 0, eyeSpacing: 1.0, noseShape: 'button', browWeight: 1.0, renderStyle: 'cel_ink' };

        const num = (v, fb, lo, hi) => clamp(Number.isFinite(Number(v)) ? Number(v) : fb, lo, hi);
        return {
            headWidth: num(d.headWidth, base.headWidth, 0.76, 1.24),
            headHeight: num(d.headHeight, base.headHeight, 0.84, 1.26),
            jawWidth: num(d.jawWidth, base.jawWidth, 0.28, 1.08),
            cheekFullness: num(d.cheekFullness, base.cheekFullness, 0.65, 1.30),
            chinRoundness: num(d.chinRoundness, base.chinRoundness, 0.0, 1.0),
            eyeShape: String(d.eyeShape || base.eyeShape).toLowerCase(),
            eyeScaleX: num(d.eyeScaleX, base.eyeScaleX, 0.55, 1.38),
            eyeScaleY: num(d.eyeScaleY, base.eyeScaleY, 0.45, 1.38),
            eyeTilt: num(d.eyeTilt, base.eyeTilt, -0.24, 0.24),
            eyeSpacing: num(d.eyeSpacing, base.eyeSpacing, 0.78, 1.24),
            noseShape: String(d.noseShape || base.noseShape).toLowerCase(),
            browWeight: num(d.browWeight, base.browWeight, 0.45, 2.0),
            wrinkles: num(d.wrinkles ?? s.wrinkles, 0, 0, 1),
            mustache: String(d.mustache || s.mustache || 'none').toLowerCase(),
            beard: String(d.beard || s.beard || 'none').toLowerCase(),
            glasses: d.glasses ?? s.glasses ?? 'none',
            hat: String(d.hat || s.hat || 'none').toLowerCase(),
            hatColor: d.hatColor || s.hatColor || '#ffffff',
            freckles: Boolean(d.freckles ?? s.freckles),
            renderStyle: String(d.renderStyle || base.renderStyle).toLowerCase(),
        };
    }

    function drawHead(g, spec, acting, ink) {
        const dna = resolveFaceDNA(spec);
        const hairStyle = spec.hairStyle || 'short_messy';
        const skin = spec.skin || '#f4c29f';
        const skinShade = spec.skinShade || shadeHex(skin, -0.18);
        const hair = spec.hair || '#2f4b7c';
        const hairDark = shadeHex(hair, -0.26);
        const hairLight = shadeHex(hair, 0.34);
        const irisColor = spec.iris || '#3b7dd8';
        const baseInkW = Number(spec.inkWidth) || 5.2;
        const inkW = dna.renderStyle === 'editorial_flat'
            ? Math.min(2.2, baseInkW * 0.42)
            : dna.renderStyle === 'painterly_soft'
                ? Math.min(3.4, baseInkW * 0.68)
                : baseInkW;
        const lineInk = dna.renderStyle === 'painterly_soft' ? shadeHex(skin, -0.52) : ink;

        const exprKey = String(acting.expr || 'neutral').toLowerCase();
        const ex = EXPRS[exprKey] || EXPRS.neutral;
        const t = Number(acting.t) || 0;
        const eyeScale = Number.isFinite(acting.eyeScale) ? acting.eyeScale : 1;
        const pupilScale = Number.isFinite(acting.pupilScale) ? acting.pupilScale : 1;
        let blink = Number.isFinite(acting.blink) ? clamp(acting.blink, 0, 1) : 0;
        if (!Number.isFinite(acting.blink) && t > 0 && !ex.arcEyes && exprKey !== 'shock' && exprKey !== 'panic') {
            const phase = (t + (Number(acting._seed) || 0)) % 3.2;
            if (phase > 2.95 && phase < 3.09) {
                blink = Math.sin(((phase - 2.95) / 0.14) * Math.PI);
            }
        }
        const lookX = clamp(Number(acting.lookX) || 0, -1, 1);
        const lookY = clamp(Number(acting.lookY) || 0, -1, 1);
        const browTilt = Number(acting.browTilt) || 0;
        const speakWave = acting.speaking
            ? clamp(0.18 + Math.abs(Math.sin(t * 11.5) * 0.48 + Math.sin(t * 23.0) * 0.24), 0, 0.88)
            : 0;
        const mouthOpen = clamp(Math.max(Number(acting.mouthOpen) || 0, speakWave), 0, 1);
        const jawDrop = clamp(Number(acting.jawDrop) || 0, 0, 1);
        const jawStretch = (ex.mouth === 'scream' ? 18 : ex.mouth === 'shock' ? 12 : 0) + jawDrop * 22;

        // Parametric skull geometry & computed anatomical anchors
        const hw = 58 * dna.headWidth;
        const topY = -124 * dna.headHeight;
        const templeY = -82 * dna.headHeight;
        const cheekX = hw * dna.cheekFullness;
        const jawX = hw * dna.jawWidth;
        const chinY = 16 * dna.headHeight + jawStretch;
        const chinFlatX = jawX * 0.55 * dna.chinRoundness;
        const earX = hw + 2;

        g.save();
        g.lineCap = 'round';
        g.lineJoin = 'round';

        // 1. Back Hair Layer
        if (hairStyle !== 'bald') {
            drawHairBack(g, hairStyle, hair, hairDark, lineInk, inkW);
        }

        // 2. Sculpted Ears anchored cleanly to skull width
        const earRx = dna.renderStyle === 'editorial_flat' ? 10 : 12.5;
        const earRy = dna.renderStyle === 'editorial_flat' ? 15 : 18;
        g.fillStyle = skin;
        g.strokeStyle = lineInk;
        g.lineWidth = inkW * 0.9;
        for (const side of [-1, 1]) {
            g.beginPath();
            g.ellipse(side * earX, -48, earRx, earRy, side * 0.16, 0, Math.PI * 2);
            g.fill();
            g.stroke();
            if (dna.renderStyle !== 'editorial_flat') {
                g.lineWidth = inkW * 0.45;
                g.beginPath();
                g.arc(side * (earX - 2), -48, 5.5, side < 0 ? -0.9 : 2.2, side < 0 ? 1.1 : 4.2);
                g.stroke();
                g.lineWidth = inkW * 0.9;
            }
        }

        // 3. Continuous Parametric Bézier Skull (infinite distinct head/jaw silhouettes!)
        const traceHead = () => {
            g.beginPath();
            g.moveTo(-hw, templeY);
            g.bezierCurveTo(-hw, topY, hw, topY, hw, templeY);
            g.bezierCurveTo(cheekX, -40, cheekX * 0.96, -8 + jawStretch * 0.55, jawX, 4 + jawStretch * 0.8);
            g.quadraticCurveTo(chinFlatX, chinY, 0, chinY + (1 - dna.chinRoundness) * 6);
            g.quadraticCurveTo(-chinFlatX, chinY, -jawX, 4 + jawStretch * 0.8);
            g.bezierCurveTo(-cheekX * 0.96, -8 + jawStretch * 0.55, -cheekX, -40, -hw, templeY);
            g.closePath();
        };

        // Base skin fill (soft radial gradient for painterly_soft, crisp flat for cel/editorial)
        if (dna.renderStyle === 'painterly_soft') {
            const sg = g.createRadialGradient(-hw * 0.25, -72, 10, 0, -45, hw * 1.65);
            sg.addColorStop(0, shadeHex(skin, 0.10));
            sg.addColorStop(0.65, skin);
            sg.addColorStop(1, skinShade);
            g.fillStyle = sg;
        } else {
            g.fillStyle = skin;
        }
        traceHead();
        g.fill();

        // Painter's-order directional shadow crescent hugging exact parametric cheek/jaw
        g.fillStyle = rgbaHex(skinShade, dna.renderStyle === 'editorial_flat' ? 0.30 : 0.48);
        g.beginPath();
        g.moveTo(hw * 0.74, templeY - 4);
        g.bezierCurveTo(cheekX * 0.94, -44, cheekX * 0.88, -6 + jawStretch * 0.6, jawX * 0.92, 4 + jawStretch * 0.78);
        g.quadraticCurveTo(chinFlatX * 0.8, chinY - 1, -jawX * 0.25, chinY - 3);
        g.bezierCurveTo(jawX * 0.45, -2 + jawStretch * 0.5, hw * 0.66, -30, hw * 0.62, templeY);
        g.closePath();
        g.fill();

        // Optional Beard / Stubble hugging exact parametric jawWidth
        if (dna.beard === 'full' || dna.beard === 'stubble') {
            g.save();
            g.fillStyle = dna.beard === 'stubble' ? rgbaHex(hairDark, 0.26) : hairDark;
            g.beginPath();
            g.moveTo(-cheekX * 0.86, -32);
            g.quadraticCurveTo(-jawX * 0.95, chinY - 2, 0, chinY + 4);
            g.quadraticCurveTo(jawX * 0.95, chinY - 2, cheekX * 0.86, -32);
            g.quadraticCurveTo(jawX * 0.45, -18, 0, -20);
            g.quadraticCurveTo(-jawX * 0.45, -18, -cheekX * 0.86, -32);
            g.closePath();
            g.fill();
            g.restore();
        } else if (dna.beard === 'goatee') {
            g.save();
            g.fillStyle = hairDark;
            g.beginPath();
            g.ellipse(0, chinY - 10, Math.max(15, jawX * 0.42), 13, 0, 0, Math.PI * 2);
            g.fill();
            g.restore();
        }

        // Dramatic upper-face dread shadow band in panic/rage/shock
        if (ex.dreadShadow > 0.01) {
            g.fillStyle = `rgba(34, 24, 58, ${ex.dreadShadow})`;
            g.beginPath();
            g.moveTo(-hw * 0.95, templeY);
            g.bezierCurveTo(-hw * 0.9, topY + 4, hw * 0.9, topY + 4, hw * 0.95, templeY);
            g.lineTo(cheekX * 0.94, -44);
            g.quadraticCurveTo(0, -34, -cheekX * 0.94, -44);
            g.closePath();
            g.fill();
        }

        // Warm cheek blush, optional freckles, and optional age wrinkles
        if (ex.blush > 0.02) {
            g.fillStyle = `rgba(235, 96, 106, ${ex.blush * (dna.eyeShape === 'narrow' ? 0.45 : 1)})`;
            g.beginPath();
            g.ellipse(-hw * 0.56, -30, 12, 7, -0.1, 0, Math.PI * 2);
            g.ellipse(hw * 0.56, -30, 12, 7, 0.1, 0, Math.PI * 2);
            g.fill();
        }
        if (dna.freckles) {
            g.fillStyle = rgbaHex(skinShade, 0.85);
            for (const side of [-1, 1]) {
                for (const [fx, fy] of [[24, -32], [32, -29], [28, -24], [38, -33]]) {
                    g.beginPath(); g.arc(side * fx, fy, 1.9, 0, Math.PI * 2); g.fill();
                }
            }
        }
        if (dna.wrinkles > 0.05) {
            g.save();
            g.strokeStyle = rgbaHex(skinShade, 0.65 * dna.wrinkles);
            g.lineWidth = 2.0;
            for (const side of [-1, 1]) {
                // Crow's feet beside eyes & warm smile folds
                g.beginPath();
                g.moveTo(side * (hw * 0.72), -56); g.lineTo(side * (hw * 0.86), -60);
                g.moveTo(side * (hw * 0.72), -50); g.lineTo(side * (hw * 0.86), -48);
                g.moveTo(side * 22, -24); g.quadraticCurveTo(side * 34, -14, side * 26, -4);
                g.stroke();
            }
            g.restore();
        }

        // Crisp outer head contour
        g.strokeStyle = lineInk;
        g.lineWidth = inkW;
        traceHead();
        g.stroke();

        // 4. Parametric Eyes (driven by dna.eyeShape + eyeScaleX/Y + eyeTilt + eyeSpacing)
        const eyeY = -54;
        const eyeOffset = 22.5 * dna.eyeSpacing * clamp(dna.headWidth, 0.86, 1.12);
        const baseRx = dna.eyeShape === 'minimal_dot' ? 8.5 : dna.eyeShape === 'wide_oval' ? 16 : 21;
        const baseRy = dna.eyeShape === 'minimal_dot' ? 10.5 : dna.eyeShape === 'narrow' ? 13 : 20;
        const rx = baseRx * dna.eyeScaleX * ex.eyeW * eyeScale;
        const ry = Math.max(2.5, baseRy * dna.eyeScaleY * ex.eyeH * eyeScale * (1 - blink * 0.92));

        // Reuse existing eye renderer keyed cleanly off dna.eyeShape
        const faceStyle =
            dna.eyeShape === 'minimal_dot' ? 'editorial_minimal'
            : dna.eyeShape === 'almond' ? 'anime_sharp'
            : dna.eyeShape === 'narrow' ? 'angular_comic'
            : dna.eyeShape === 'wide_oval' ? 'oval_indie'
            : 'round_cartoon';

        for (const side of [-1, 1]) {
            const exX = side * eyeOffset;
            g.save();
            if (ex.arcEyes || blink > 0.82) {
                g.strokeStyle = ink;
                g.lineWidth = Math.max(3.2, inkW * 0.95);
                g.beginPath();
                if (ex.arcEyes) {
                    g.arc(exX, eyeY + 4, Math.max(10, rx * 0.72), Math.PI * 1.12, Math.PI * 1.88);
                } else {
                    g.arc(exX, eyeY - 2, Math.max(10, rx * 0.72), Math.PI * 0.12, Math.PI * 0.88);
                }
                g.stroke();
            } else if (faceStyle === 'editorial_minimal') {
                // Sleek Kurzgesagt / Vox minimalist dark oval eyes with crisp catchlight
                const px = exX + lookX * 4;
                const py = eyeY + lookY * 3;
                g.fillStyle = ink;
                g.beginPath();
                g.ellipse(px, py, rx * 0.85, ry * 0.95, 0, 0, Math.PI * 2);
                g.fill();
                g.fillStyle = '#ffffff';
                g.beginPath();
                g.arc(px - rx * 0.28, py - ry * 0.3, Math.max(2, rx * 0.24), 0, Math.PI * 2);
                g.fill();
            } else if (faceStyle === 'anime_sharp') {
                // Sleek angled almond anime eye + thick sweeping upper lash + gradient iris + dual sparkle
                g.translate(exX, eyeY);
                g.rotate(side * (-0.09 + (dna.eyeTilt || 0)));
                g.fillStyle = '#ffffff';
                g.beginPath();
                g.moveTo(-rx, 2);
                g.quadraticCurveTo(0, -ry * 1.25, rx, -2);
                g.quadraticCurveTo(0, ry * 1.05, -rx, 2);
                g.closePath();
                g.fill();

                // Tall glossy anime iris
                const ix = lookX * rx * 0.25;
                const iy = lookY * ry * 0.2;
                const irW = rx * 0.48 * clamp(ex.pupilS * pupilScale, 0.28, 1.15);
                const irH = ry * 0.76 * clamp(ex.pupilS * pupilScale, 0.28, 1.15);
                const ig = g.createLinearGradient(ix, iy - irH, ix, iy + irH);
                ig.addColorStop(0, shadeHex(irisColor, -0.35));
                ig.addColorStop(0.55, irisColor);
                ig.addColorStop(1, shadeHex(irisColor, 0.35));
                g.fillStyle = ig;
                g.beginPath();
                g.ellipse(ix, iy, irW, irH, 0, 0, Math.PI * 2);
                g.fill();
                g.fillStyle = ink;
                g.beginPath();
                g.ellipse(ix, iy, irW * 0.48, irH * 0.48, 0, 0, Math.PI * 2);
                g.fill();
                // Dual anime catchlights
                g.fillStyle = '#ffffff';
                g.beginPath();
                g.arc(ix - irW * 0.36, iy - irH * 0.36, Math.max(2.6, irW * 0.32), 0, Math.PI * 2);
                g.arc(ix + irW * 0.30, iy + irH * 0.30, Math.max(1.6, irW * 0.16), 0, Math.PI * 2);
                g.fill();

                // Bold sweeping anime upper lash arch
                g.strokeStyle = ink;
                g.lineWidth = inkW * 1.15;
                g.beginPath();
                g.moveTo(-rx - 2, 2);
                g.quadraticCurveTo(0, -ry * 1.32, rx + side * 4, -4);
                g.stroke();
                g.lineWidth = inkW * 0.45;
                g.beginPath();
                g.moveTo(-rx * 0.65, ry * 0.78);
                g.quadraticCurveTo(0, ry * 1.02, rx * 0.7, ry * 0.72);
                g.stroke();
            } else if (faceStyle === 'angular_comic') {
                // Chiseled intense graphic-novel eye with heavy upper brow shadow
                g.fillStyle = '#ffffff';
                g.strokeStyle = ink;
                g.lineWidth = inkW * 0.78;
                g.beginPath();
                g.moveTo(exX - rx, eyeY - ry * 0.55);
                g.lineTo(exX + rx, eyeY - ry * 0.75);
                g.lineTo(exX + rx * 0.82, eyeY + ry * 0.85);
                g.lineTo(exX - rx * 0.82, eyeY + ry * 0.85);
                g.closePath();
                g.fill();

                const px = exX + lookX * rx * 0.28;
                const py = eyeY + lookY * ry * 0.2;
                const ir = Math.min(rx, ry) * 0.62 * clamp(ex.pupilS * pupilScale, 0.22, 1.15);
                g.fillStyle = irisColor;
                g.beginPath(); g.arc(px, py, ir, 0, Math.PI * 2); g.fill();
                g.fillStyle = ink;
                g.beginPath(); g.arc(px, py, ir * 0.55, 0, Math.PI * 2); g.fill();
                g.fillStyle = '#ffffff';
                g.beginPath(); g.arc(px - ir * 0.32, py - ir * 0.32, Math.max(2, ir * 0.26), 0, Math.PI * 2); g.fill();

                g.strokeStyle = ink;
                g.lineWidth = inkW * 0.82;
                g.beginPath();
                g.moveTo(exX - rx, eyeY - ry * 0.55);
                g.lineTo(exX + rx, eyeY - ry * 0.75);
                g.lineTo(exX + rx * 0.82, eyeY + ry * 0.85);
                g.lineTo(exX - rx * 0.82, eyeY + ry * 0.85);
                g.closePath();
                g.stroke();
            } else {
                // 'round_cartoon' & 'oval_indie' sculpted sclera + iris + eyelids
                g.fillStyle = '#ffffff';
                g.strokeStyle = ink;
                g.lineWidth = inkW * 0.78;
                g.beginPath();
                g.ellipse(exX, eyeY, rx, ry, 0, 0, Math.PI * 2);
                g.fill();

                if (ex.veins) {
                    g.strokeStyle = 'rgba(225, 42, 52, 0.82)';
                    g.lineWidth = 2.0;
                    const vSide = side;
                    g.beginPath();
                    g.moveTo(exX + vSide * (rx - 2), eyeY - 5);
                    g.lineTo(exX + vSide * (rx * 0.55), eyeY - 2);
                    g.lineTo(exX + vSide * (rx * 0.35), eyeY - 8);
                    g.moveTo(exX + vSide * (rx - 2), eyeY + 5);
                    g.lineTo(exX + vSide * (rx * 0.52), eyeY + 4);
                    g.stroke();
                }

                const px = exX + lookX * rx * 0.32;
                const py = eyeY + lookY * ry * 0.25;
                const pRatio = clamp(ex.pupilS * pupilScale, 0.14, 1.25);

                if (pRatio < 0.42) {
                    g.fillStyle = ink;
                    g.beginPath();
                    g.arc(px, py, Math.max(3.2, rx * pRatio * 0.65), 0, Math.PI * 2);
                    g.fill();
                } else {
                    const ir = Math.min(rx, ry) * 0.54 * pRatio;
                    g.fillStyle = irisColor;
                    g.beginPath(); g.arc(px, py, ir, 0, Math.PI * 2); g.fill();
                    g.strokeStyle = shadeHex(irisColor, -0.45); g.lineWidth = 2; g.stroke();
                    g.fillStyle = ink;
                    g.beginPath(); g.arc(px, py, ir * 0.54, 0, Math.PI * 2); g.fill();
                    g.fillStyle = '#ffffff';
                    g.beginPath();
                    g.arc(px - ir * 0.34, py - ir * 0.34, Math.max(2.4, ir * 0.30), 0, Math.PI * 2);
                    g.arc(px + ir * 0.26, py + ir * 0.28, Math.max(1.4, ir * 0.14), 0, Math.PI * 2);
                    g.fill();
                }

                if (ex.lidTop > 0.02) {
                    const lidY = eyeY - ry + ry * 2 * ex.lidTop;
                    g.fillStyle = skin;
                    g.beginPath();
                    g.ellipse(exX, eyeY, rx + 1, ry + 1, 0, Math.PI, Math.PI * 2);
                    g.lineTo(exX + rx + 1, lidY);
                    g.lineTo(exX - rx - 1, lidY);
                    g.closePath();
                    g.fill();
                }

                g.strokeStyle = ink;
                g.lineWidth = inkW * 0.76;
                g.beginPath();
                g.ellipse(exX, eyeY, rx, ry, 0, 0, Math.PI * 2);
                g.stroke();

                if (ex.lidTop > 0.02) {
                    const lidY = eyeY - ry + ry * 2 * ex.lidTop;
                    g.lineWidth = inkW * 0.85;
                    g.beginPath();
                    g.moveTo(exX - rx * 0.96, lidY);
                    g.lineTo(exX + rx * 0.96, lidY);
                    g.stroke();
                }

                if (faceStyle === 'oval_indie') {
                    // Gentle storybook upper eyelid crease
                    g.lineWidth = inkW * 0.42;
                    g.beginPath();
                    g.arc(exX, eyeY - 3, rx * 0.95, Math.PI * 1.18, Math.PI * 1.82);
                    g.stroke();
                } else {
                    g.lineWidth = inkW * 0.55;
                    g.beginPath();
                    g.moveTo(exX + side * (rx - 1), eyeY - 4);
                    g.lineTo(exX + side * (rx + 8), eyeY - 9);
                    g.stroke();
                }
            }
            g.restore();
        }

        // Optional stylish glasses ('round' | 'square' | true)
        if (dna.glasses && dna.glasses !== 'none') {
            g.save();
            g.strokeStyle = spec.glassesColor || dna.glassesColor || lineInk;
            g.lineWidth = 4.0;
            const grx = Math.max(19, rx + 5);
            const gry = Math.max(17, ry + 5);
            for (const side of [-1, 1]) {
                g.fillStyle = 'rgba(255,255,255,0.14)';
                g.beginPath();
                if (dna.glasses === 'round') {
                    g.arc(side * eyeOffset, eyeY, Math.max(grx, gry) * 0.92, 0, Math.PI * 2);
                } else {
                    g.roundRect(side * eyeOffset - grx, eyeY - gry, grx * 2, gry * 2, 10);
                }
                g.fill();
                g.stroke();
            }
            g.beginPath();
            g.moveTo(-4, eyeY);
            g.lineTo(4, eyeY);
            g.stroke();
            g.restore();
        }

        // 5. Parametric Sculpted Nose (driven by dna.noseShape)
        g.save();
        if (dna.noseShape === 'sharp_anime') {
            g.fillStyle = rgbaHex(skinShade, 0.72);
            g.beginPath();
            g.moveTo(0, -40); g.lineTo(5, -33); g.lineTo(-1, -33); g.closePath();
            g.fill();
            g.strokeStyle = lineInk; g.lineWidth = Math.max(1.8, inkW * 0.45);
            g.beginPath(); g.moveTo(1, -39); g.lineTo(4, -33); g.stroke();
        } else if (dna.noseShape === 'minimal_shadow') {
            g.fillStyle = rgbaHex(skinShade, 0.85);
            g.beginPath();
            g.moveTo(0, -46); g.lineTo(6, -33); g.lineTo(-2, -33); g.closePath();
            g.fill();
        } else if (dna.noseShape === 'straight_bridge') {
            g.fillStyle = rgbaHex(skinShade, 0.78);
            g.beginPath();
            g.moveTo(-1, -48); g.lineTo(9, -32); g.lineTo(-2, -31); g.closePath();
            g.fill();
            g.strokeStyle = lineInk; g.lineWidth = Math.max(2.0, inkW * 0.62);
            g.beginPath(); g.moveTo(-1, -48); g.lineTo(8, -33); g.lineTo(0, -31); g.stroke();
        } else if (dna.noseShape === 'wide_round') {
            g.fillStyle = rgbaHex(skinShade, 0.78);
            g.beginPath();
            g.ellipse(1, -35, 11, 7.2, 0.04, 0, Math.PI * 2);
            g.fill();
            g.strokeStyle = lineInk; g.lineWidth = Math.max(2.0, inkW * 0.58);
            g.beginPath();
            g.moveTo(-8, -37);
            g.quadraticCurveTo(1, -27, 10, -37);
            g.stroke();
        } else if (dna.noseShape === 'hooked') {
            g.fillStyle = rgbaHex(skinShade, 0.76);
            g.beginPath();
            g.moveTo(-2, -49);
            g.quadraticCurveTo(13, -41, 6, -30);
            g.lineTo(-2, -32);
            g.closePath();
            g.fill();
            g.strokeStyle = lineInk; g.lineWidth = Math.max(2.0, inkW * 0.60);
            g.beginPath();
            g.moveTo(-2, -49);
            g.quadraticCurveTo(13, -41, 6, -30);
            g.quadraticCurveTo(1, -29, -2, -32);
            g.stroke();
        } else {
            // 'button' (default friendly sculpted button nose)
            g.fillStyle = rgbaHex(skinShade, 0.72);
            g.beginPath();
            g.ellipse(3, -36, 7.5, 5.5, 0.1, 0, Math.PI * 2);
            g.fill();
            g.strokeStyle = lineInk;
            g.lineWidth = Math.max(2.0, inkW * 0.58);
            g.beginPath();
            g.moveTo(0, -45);
            g.quadraticCurveTo(9, -37, 2, -32);
            g.stroke();
        }
        g.restore();

        // 6. Sculpted Expressive Mouth (Teeth, Wavy Tongue, Dark Throat, Chin Creases!)
        const mY = -12 + jawStretch * 0.35;
        const mOpen = clamp(mouthOpen + jawDrop * 0.85, 0, 1);
        g.save();
        g.strokeStyle = ink;
        g.lineWidth = inkW * 0.75;

        if (ex.mouth === 'scream' || ex.mouth === 'shock' || mOpen > 0.58) {
            const mw = ex.mouth === 'scream' ? 40 : 32;
            const mh = (ex.mouth === 'scream' ? 32 : 24) + mOpen * 12 + jawDrop * 10;
            // Dark oral cavity
            g.fillStyle = '#2d0a16';
            g.beginPath();
            g.moveTo(-mw, mY - 4);
            g.bezierCurveTo(-mw * 0.5, mY - 16, mw * 0.5, mY - 16, mw, mY - 4);
            g.bezierCurveTo(mw + 4, mY + mh * 0.75, mw * 0.6, mY + mh, 0, mY + mh * 0.92);
            g.bezierCurveTo(-mw * 0.6, mY + mh, -mw - 4, mY + mh * 0.75, -mw, mY - 4);
            g.closePath();
            g.fill();

            // Wavy coral-pink cartoon tongue inside cavity
            g.fillStyle = '#e85a68';
            g.beginPath();
            g.moveTo(-mw * 0.48, mY + mh * 0.68);
            g.bezierCurveTo(-mw * 0.15, mY + mh * 0.22, mw * 0.22, mY + mh * 0.52, mw * 0.52, mY + mh * 0.58);
            g.quadraticCurveTo(mw * 0.25, mY + mh * 0.92, -mw * 0.48, mY + mh * 0.68);
            g.closePath();
            g.fill();

            // Sculpted white bumpy upper tooth ridge
            g.fillStyle = '#ffffff';
            g.beginPath();
            g.moveTo(-mw * 0.86, mY - 5);
            g.quadraticCurveTo(0, mY - 13, mw * 0.86, mY - 5);
            g.quadraticCurveTo(mw * 0.5, mY + 4, mw * 0.2, mY + 1);
            g.quadraticCurveTo(0, mY + 5, -mw * 0.22, mY + 1);
            g.quadraticCurveTo(-mw * 0.55, mY + 4, -mw * 0.86, mY - 5);
            g.closePath();
            g.fill();
            g.lineWidth = inkW * 0.48;
            g.stroke();

            // Re-stroke bold outer mouth contour
            g.lineWidth = inkW * 0.78;
            g.beginPath();
            g.moveTo(-mw, mY - 4);
            g.bezierCurveTo(-mw * 0.5, mY - 16, mw * 0.5, mY - 16, mw, mY - 4);
            g.bezierCurveTo(mw + 4, mY + mh * 0.75, mw * 0.6, mY + mh, 0, mY + mh * 0.92);
            g.bezierCurveTo(-mw * 0.6, mY + mh, -mw - 4, mY + mh * 0.75, -mw, mY - 4);
            g.closePath();
            g.stroke();

            // Chin stress creases beneath open jaw
            g.lineWidth = 2.0;
            g.beginPath();
            g.moveTo(-10, mY + mh + 5);
            g.quadraticCurveTo(0, mY + mh + 9, 10, mY + mh + 5);
            g.stroke();
        } else if (ex.mouth === 'grin' || ex.mouth === 'laugh') {
            const mw = ex.mouth === 'laugh' ? 32 : 26;
            const mh = (ex.mouth === 'laugh' ? 24 : 16) + mOpen * 10;
            g.fillStyle = '#3a0e1a';
            g.beginPath();
            g.moveTo(-mw, mY - 4);
            g.quadraticCurveTo(0, mY + 2, mw, mY - 4);
            g.bezierCurveTo(mw * 0.85, mY + mh, -mw * 0.85, mY + mh, -mw, mY - 4);
            g.closePath();
            g.fill();
            // Upper teeth bar
            g.fillStyle = '#ffffff';
            g.beginPath();
            g.moveTo(-mw * 0.88, mY - 3);
            g.quadraticCurveTo(0, mY + 2, mw * 0.88, mY - 3);
            g.lineTo(mw * 0.72, mY + 5);
            g.quadraticCurveTo(0, mY + 7, -mw * 0.72, mY + 5);
            g.closePath();
            g.fill();
            // Tongue
            g.fillStyle = '#e85a68';
            g.beginPath();
            g.ellipse(0, mY + mh * 0.68, mw * 0.42, mh * 0.28, 0, 0, Math.PI * 2);
            g.fill();
            // Bold outline
            g.beginPath();
            g.moveTo(-mw, mY - 4);
            g.quadraticCurveTo(0, mY + 2, mw, mY - 4);
            g.bezierCurveTo(mw * 0.85, mY + mh, -mw * 0.85, mY + mh, -mw, mY - 4);
            g.closePath();
            g.stroke();
        } else if (ex.mouth === 'grit') {
            const mw = 28;
            const mh = 14 + mOpen * 6;
            g.fillStyle = '#ffffff';
            g.beginPath();
            g.roundRect(-mw, mY - 6, mw * 2, mh, 6);
            g.fill();
            g.stroke();
            g.lineWidth = 2.2;
            for (const tx of [-14, 0, 14]) {
                g.beginPath();
                g.moveTo(tx, mY - 6);
                g.lineTo(tx, mY - 6 + mh);
                g.stroke();
            }
            g.beginPath();
            g.moveTo(-mw, mY - 6 + mh * 0.5);
            g.lineTo(mw, mY - 6 + mh * 0.5);
            g.stroke();
        } else if (ex.mouth === 'frown') {
            g.beginPath();
            g.moveTo(-20, mY + 8);
            g.bezierCurveTo(-10, mY - 6, 10, mY - 6, 20, mY + 8);
            g.stroke();
        } else if (ex.mouth === 'smirk') {
            g.beginPath();
            g.moveTo(-16, mY + 2);
            g.quadraticCurveTo(6, mY + 4, 24, mY - 8);
            g.stroke();
        } else if (ex.mouth === 'flat') {
            g.beginPath();
            g.moveTo(-18, mY);
            g.lineTo(18, mY);
            g.stroke();
        } else {
            // Neutral / talking mouth
            if (mOpen > 0.14) {
                const mw = 18 + mOpen * 8;
                const mh = 7 + mOpen * 16;
                g.fillStyle = '#3a0e1a';
                g.beginPath();
                g.ellipse(0, mY + 2, mw, mh, 0, 0, Math.PI * 2);
                g.fill();
                g.fillStyle = '#e85a68';
                g.beginPath();
                g.ellipse(0, mY + 2 + mh * 0.45, mw * 0.55, mh * 0.35, 0, 0, Math.PI * 2);
                g.fill();
                g.beginPath();
                g.ellipse(0, mY + 2, mw, mh, 0, 0, Math.PI * 2);
                g.stroke();
            } else {
                g.beginPath();
                g.moveTo(-18, mY - 1);
                g.quadraticCurveTo(0, mY + 9, 18, mY - 2);
                g.stroke();
            }
        }
        g.restore();

        // 6b. Optional Parametric Mustache (handlebar | walrus | thin) seated between nose and mouth
        if (dna.mustache && dna.mustache !== 'none') {
            g.save();
            const mFill = dna.mustache === 'thin' ? hairDark : hair;
            g.fillStyle = mFill;
            g.strokeStyle = lineInk;
            g.lineWidth = Math.max(2.2, inkW * 0.55);
            const my = mY - 12;
            if (dna.mustache === 'handlebar') {
                g.beginPath();
                g.moveTo(0, my - 3);
                g.bezierCurveTo(14, my - 10, 32, my - 6, 42, my + 4);
                g.bezierCurveTo(50, my + 12, 56, my + 2, 50, my - 4);
                g.bezierCurveTo(54, my + 10, 38, my + 18, 18, my + 10);
                g.quadraticCurveTo(6, my + 6, 0, my + 5);
                g.quadraticCurveTo(-6, my + 6, -18, my + 10);
                g.bezierCurveTo(-38, my + 18, -54, my + 10, -50, my - 4);
                g.bezierCurveTo(-56, my + 2, -50, my + 12, -42, my + 4);
                g.bezierCurveTo(-32, my - 6, -14, my - 10, 0, my - 3);
                g.closePath();
                g.fill(); g.stroke();
            } else if (dna.mustache === 'walrus') {
                g.beginPath();
                g.moveTo(-34, my + 10);
                g.quadraticCurveTo(-24, my - 10, 0, my - 6);
                g.quadraticCurveTo(24, my - 10, 34, my + 10);
                g.quadraticCurveTo(16, my + 14, 0, my + 8);
                g.quadraticCurveTo(-16, my + 14, -34, my + 10);
                g.closePath();
                g.fill(); g.stroke();
            } else {
                g.beginPath();
                g.moveTo(-24, my + 3);
                g.quadraticCurveTo(-10, my - 5, 0, my - 1);
                g.quadraticCurveTo(10, my - 5, 24, my + 3);
                g.lineWidth = 4.2;
                g.strokeStyle = mFill;
                g.stroke();
            }
            g.restore();
        }

        // 7. Front Hair Bangs & Specular Shine
        if (hairStyle !== 'bald') {
            drawHairFront(g, hairStyle, hair, hairDark, hairLight, lineInk, inkW);
        }

        // 7b. Mathematically Grounded Hats (seated flush on skull scalpTop — ZERO floating hats!)
        const scalpY = topY + 26;
        if (dna.hat && dna.hat !== 'none') {
            g.save();
            const hCol = dna.hatColor || '#ffffff';
            const hDark = shadeHex(hCol, -0.20);
            g.strokeStyle = lineInk;
            g.lineWidth = Math.max(2.6, inkW * 0.72);
            if (dna.hat === 'toque') {
                // Pleated white chef toque seated directly on scalp (seamless cloud silhouette)
                g.fillStyle = hCol;
                g.beginPath();
                g.moveTo(-hw * 0.78, scalpY - 22);
                g.bezierCurveTo(-hw * 1.18, scalpY - 46, -hw * 0.96, scalpY - 82, -hw * 0.44, scalpY - 76);
                g.bezierCurveTo(-hw * 0.34, scalpY - 104, hw * 0.34, scalpY - 104, hw * 0.44, scalpY - 76);
                g.bezierCurveTo(hw * 0.96, scalpY - 82, hw * 1.18, scalpY - 46, hw * 0.78, scalpY - 22);
                g.closePath();
                g.fill(); g.stroke();
                g.strokeStyle = hDark; g.lineWidth = 2.2;
                for (const px of [-20, 0, 20]) {
                    g.beginPath(); g.moveTo(px, scalpY - 24); g.lineTo(px * 0.9, scalpY - 62); g.stroke();
                }
                g.strokeStyle = lineInk; g.lineWidth = Math.max(2.6, inkW * 0.72);
                g.fillStyle = hCol;
                g.beginPath();
                g.roundRect(-hw * 0.86, scalpY - 26, hw * 1.72, 34, 8);
                g.fill(); g.stroke();
            } else if (dna.hat === 'beanie') {
                g.fillStyle = hCol;
                g.beginPath();
                g.arc(0, scalpY + 4, hw * 0.98, Math.PI, 0);
                g.closePath();
                g.fill(); g.stroke();
                g.fillStyle = hDark;
                g.beginPath();
                g.roundRect(-hw * 1.02, scalpY - 8, hw * 2.04, 22, 10);
                g.fill(); g.stroke();
            } else if (dna.hat === 'fedora') {
                g.fillStyle = hCol;
                g.beginPath();
                g.moveTo(-hw * 0.82, scalpY + 4);
                g.lineTo(-hw * 0.62, scalpY - 44);
                g.quadraticCurveTo(0, scalpY - 34, hw * 0.62, scalpY - 44);
                g.lineTo(hw * 0.82, scalpY + 4);
                g.closePath();
                g.fill(); g.stroke();
                g.fillStyle = hDark;
                g.fillRect(-hw * 0.80, scalpY - 10, hw * 1.60, 12);
                g.fillStyle = hCol;
                g.beginPath();
                g.ellipse(0, scalpY + 4, hw * 1.32, 14, 0, 0, Math.PI * 2);
                g.fill(); g.stroke();
            } else if (dna.hat === 'cap') {
                g.fillStyle = hCol;
                g.beginPath();
                g.arc(0, scalpY + 6, hw * 0.96, Math.PI, 0);
                g.closePath();
                g.fill(); g.stroke();
                g.fillStyle = hDark;
                g.beginPath();
                g.ellipse(hw * 0.35, scalpY + 6, hw * 0.92, 12, -0.06, 0, Math.PI * 2);
                g.fill(); g.stroke();
            } else if (dna.hat === 'crown') {
                g.fillStyle = dna.hatColor || '#facc15';
                g.beginPath();
                g.moveTo(-hw * 0.68, scalpY + 4);
                g.lineTo(-hw * 0.72, scalpY - 42);
                g.lineTo(-hw * 0.30, scalpY - 16);
                g.lineTo(0, scalpY - 52);
                g.lineTo(hw * 0.30, scalpY - 16);
                g.lineTo(hw * 0.72, scalpY - 42);
                g.lineTo(hw * 0.68, scalpY + 4);
                g.closePath();
                g.fill(); g.stroke();
            }
            g.restore();
        }

        // 8. Dynamic Quadratic Bézier Eyebrows (scaled by dna.browWeight)
        const baseBrowY = eyeY - ry - 8 + ex.browY * 0.65;
        const browColor = dna.wrinkles > 0.35 ? hair : ink;
        for (const side of [-1, 1]) {
            const asym = ex.asymBrow && side === 1 ? -7 : 0;
            const slant = (ex.browSlant + browTilt) * 15;
            const bx0 = side * (eyeOffset - 16);
            const bx1 = side * (eyeOffset + 18);
            const by0 = baseBrowY + slant + asym;
            const by1 = baseBrowY - slant * 0.65 + asym;
            const cx = (bx0 + bx1) * 0.5;
            const cy = Math.min(by0, by1) - 6;
            inkRibbon(g, [[bx0, by0, 0.9], [cx, cy, 1.25], [bx1, by1, 0.75]], {
                width: 7.2 * dna.browWeight,
                color: browColor,
                taperStart: 0.45,
                taperEnd: 0.25,
            });
        }

        // 8b. Optional custom head overlay hook with computed anatomical anchors
        if (typeof spec.drawOverlay === 'function') {
            const anchors = {
                scalpTop: [0, scalpY],
                earL: [-earX, -48],
                earR: [earX, -48],
                eyeL: [-eyeOffset, eyeY],
                eyeR: [eyeOffset, eyeY],
                noseBase: [0, -32],
                mouthCenter: [0, mY],
                jawBottom: [0, chinY],
            };
            g.save();
            spec.drawOverlay(g, anchors, acting);
            g.restore();
        }

        // 9. Expressive Comic Face FX (Animated Sliding Sweat Drop / Pulsing Anger Cross-Vein)
        if (ex.sweat) {
            const dropSlide = t > 0 ? ((t * 14) % 16) : 0;
            g.save();
            g.translate(0, dropSlide);
            g.fillStyle = '#7dd3fc';
            g.strokeStyle = ink;
            g.lineWidth = 2.6;
            g.beginPath();
            g.moveTo(50, -96);
            g.bezierCurveTo(62, -78, 60, -64, 50, -64);
            g.bezierCurveTo(40, -64, 38, -78, 50, -96);
            g.closePath();
            g.fill();
            g.stroke();
            g.fillStyle = '#ffffff';
            g.beginPath();
            g.arc(47, -75, 2.8, 0, Math.PI * 2);
            g.fill();
            g.restore();
        }
        if (ex.angerVein) {
            const pulse = t > 0 ? 1 + Math.sin(t * 22) * 0.14 : 1;
            g.save();
            g.strokeStyle = '#ef4444';
            g.lineWidth = 4.0;
            g.translate(-42, -92);
            g.scale(pulse, pulse);
            for (const [sx, sy] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
                g.beginPath();
                g.moveTo(sx * 3, sy * 12);
                g.quadraticCurveTo(sx * 3, sy * 3, sx * 12, sy * 3);
                g.stroke();
            }
            g.restore();
        }

        g.restore();
    }

    /* ── 6. Main Studio Character Renderer: ComicRig.drawCharacter(g, x, y, spec, acting) ── */
    function drawCharacter(g, x, y, spec = {}, acting = {}) {
        if (!isCtx(g)) return;
        const t = Number(acting.t) || 0;
        const exprKey = String(acting.expr || 'neutral').toLowerCase();
        const scale = Number.isFinite(acting.scale) ? acting.scale : 1;
        const facing = acting.facing === -1 ? -1 : 1;
        // Automatic living micro-motion: breathing, speaking nod, panic/rage tremor, laugh bounce!
        const breathe = t > 0 ? Math.sin(t * 2.7 + (Number(x) || 0) * 0.01) : 0;
        const tremorX = t > 0 && (exprKey === 'panic' || exprKey === 'rage') ? Math.sin(t * 48) * 2.2 : 0;
        const laughBounce = t > 0 && exprKey === 'laugh' ? Math.abs(Math.sin(t * 11)) * 7 : 0;
        const speakNod = t > 0 && acting.speaking ? Math.sin(t * 7.5) * 0.032 : 0;

        const lean = (Number(acting.lean) || 0) + breathe * 0.014;
        const crouch = clamp((Number(acting.crouch) || 0) + laughBounce * 0.4, 0, 48);
        const jumpY = (Number(acting.jumpY) || 0) + laughBounce;
        const squashAmt = clamp((Number(acting.squash) || 0) + breathe * 0.012, -0.35, 0.35);
        const stride = Number(acting.stride) || 0;
        const headTilt = (Number(acting.headTilt) || 0) + speakNod + breathe * 0.018;
        const poseKey = String(acting.pose || 'idle').toLowerCase();
        const basePose = POSES[poseKey] || POSES.idle;
        const headActing = Object.assign({}, acting, { _seed: ((Number(x) || 0) * 0.017) % 3.1 });

        const skin = spec.skin || '#f4c29f';
        const skinShade = spec.skinShade || shadeHex(skin, -0.18);
        const shirt = spec.shirt || spec.topColor || '#3b82f6';
        const shirtDark = shadeHex(shirt, -0.22);
        const accent = spec.accent || '#facc15';
        const pants = spec.pants || spec.bottomColor || '#2d3748';
        const pantsDark = shadeHex(pants, -0.25);
        const shoe = spec.shoe || '#dc2626';
        const ink = spec.ink || '#181124';
        const inkW = Number(spec.inkWidth) || 5.2;
        const outfit = spec.outfit || 'tshirt';

        // Compute outward-verified arm angles (left rotates +aL outward left, right rotates -aR outward right)
        const walkSwing = poseKey === 'walk' ? Math.sin(stride) * 0.26 : 0;
        const aL = Math.max(-0.08, basePose.aL + walkSwing + (Number(acting.armL) || 0));
        const eL = basePose.eL + (Number(acting.elbowL) || 0);
        const aR = Math.max(-0.08, basePose.aR - walkSwing + (Number(acting.armR) || 0));
        const eR = basePose.eR + (Number(acting.elbowR) || 0);

        g.save();
        g.translate((Number(x) || 0) + tremorX, Number(y) || 0);
        g.scale(facing * scale, scale);

        // Grounded Contact Shadow right at (0, 0)
        if (acting.showShadow !== false) {
            const shadowScale = clamp(1 - Math.abs(jumpY) / 260, 0.45, 1.15);
            g.fillStyle = 'rgba(18, 12, 32, 0.24)';
            g.beginPath();
            g.ellipse(0, 0, 68 * shadowScale, 16 * shadowScale, 0, 0, Math.PI * 2);
            g.fill();
        }

        // Squash & stretch around ground contact + jump arc
        const sx = 1 + squashAmt;
        const sy = 1 / Math.max(0.55, sx);
        g.translate(0, -jumpY);
        g.scale(sx, sy);

        g.lineCap = 'round';
        g.lineJoin = 'round';

        // ── LEGS & SHOES (y = 0 up to hips y = -152) ──
        const hipY = -152 + crouch;
        const legSwing = Math.sin(stride) * 0.42;
        const drawLeg = (hipX, swing, color) => {
            g.save();
            g.translate(hipX, hipY);
            g.rotate(swing);
            const legH = 140 - crouch * 0.7;
            // Tapered sculpted trouser leg
            g.fillStyle = color;
            g.strokeStyle = ink;
            g.lineWidth = inkW;
            g.beginPath();
            g.moveTo(-21, -8);
            g.lineTo(21, -8);
            g.lineTo(15, legH - 12);
            g.lineTo(-15, legH - 12);
            g.closePath();
            g.fill();
            g.stroke();
            // Detailed cartoon sneaker/shoe with white sole
            g.fillStyle = shoe;
            g.beginPath();
            g.moveTo(-18, legH - 14);
            g.lineTo(16, legH - 14);
            g.bezierCurveTo(32, legH - 10, 34, legH + 6, 26, legH + 10);
            g.lineTo(-20, legH + 10);
            g.bezierCurveTo(-24, legH + 4, -22, legH - 8, -18, legH - 14);
            g.closePath();
            g.fill();
            g.stroke();
            // White rubber sole stripe
            g.fillStyle = '#f8fafc';
            g.beginPath();
            g.roundRect(-20, legH + 3, 47, 7, 3);
            g.fill();
            g.stroke();
            g.restore();
        };

        drawLeg(-26, -legSwing, pantsDark);
        drawLeg(26, legSwing, pants);

        // ── UPPER BODY ROOT (pivoted at hips for natural lean & squash!) ──
        g.save();
        g.translate(0, hipY);
        g.rotate(lean);

        // Helper for articulated arm (upper arm -> elbow -> forearm -> hand + optional prop)
        const drawArm = (shX, shY, upperAngle, elbowAngle, handKind, isRight) => {
            const sideSign = isRight ? -1 : 1; // +angle swings left arm outward left, right arm outward right
            g.save();
            g.translate(shX, shY);
            g.rotate(sideSign * upperAngle);

            // Sleeve / Upper arm
            g.fillStyle = shirt;
            g.strokeStyle = ink;
            g.lineWidth = inkW;
            g.beginPath();
            g.roundRect(-17, -12, 34, 72, 16);
            g.fill();
            g.stroke();
            // Sleeve cuff band
            g.fillStyle = accent;
            g.beginPath();
            g.roundRect(-18, 42, 36, 14, 6);
            g.fill();
            g.stroke();

            // Elbow Pivot -> Forearm
            g.translate(0, 56);
            g.rotate(elbowAngle);
            g.fillStyle = outfit === 'jacket' || outfit === 'suit' || outfit === 'hoodie' ? shirtDark : skin;
            g.beginPath();
            g.roundRect(-13, -8, 26, 62, 12);
            g.fill();
            g.stroke();

            // Hand Pivot at palm (0, 56)
            g.translate(0, 56);
            if (isRight && typeof acting.drawHandProp === 'function') {
                g.save();
                acting.drawHandProp(g);
                g.restore();
            }
            drawHand(g, handKind, skin, skinShade, ink, inkW * 0.85, isRight ? -1 : 1);
            g.restore();
        };

        // Back/Left arm drawn behind torso unless raised high
        const raiseArmsFront = poseKey === 'hands_on_head';
        if (!raiseArmsFront) {
            drawArm(-58, -124, aL, eL, basePose.handL, false);
        }

        // ── SCULPTED TORSO & TAILORED OUTFIT (hip y=0 up to shoulders y=-140) ──
        g.fillStyle = shirt;
        g.strokeStyle = ink;
        g.lineWidth = inkW;
        g.beginPath();
        g.moveTo(-58, -134);
        g.bezierCurveTo(-50, -148, 50, -148, 58, -134);
        g.bezierCurveTo(64, -84, 60, -24, 52, 6);
        g.quadraticCurveTo(0, 14, -52, 6);
        g.bezierCurveTo(-60, -24, -64, -84, -58, -134);
        g.closePath();
        g.fill();

        // Cel shadow on right side of torso
        g.fillStyle = rgbaHex(shirtDark, 0.55);
        g.beginPath();
        g.moveTo(28, -140);
        g.bezierCurveTo(54, -134, 62, -74, 52, 5);
        g.lineTo(24, 8);
        g.bezierCurveTo(36, -42, 36, -98, 28, -140);
        g.closePath();
        g.fill();

        // Re-stroke torso outline
        g.beginPath();
        g.moveTo(-58, -134);
        g.bezierCurveTo(-50, -148, 50, -148, 58, -134);
        g.bezierCurveTo(64, -84, 60, -24, 52, 6);
        g.quadraticCurveTo(0, 14, -52, 6);
        g.bezierCurveTo(-60, -24, -64, -84, -58, -134);
        g.closePath();
        g.stroke();

        // Outfit-specific tailored details
        if (outfit === 'apron') {
            g.fillStyle = accent;
            g.beginPath();
            g.roundRect(-34, -104, 68, 108, 10);
            g.fill();
            g.stroke();
            // Apron pocket + straps
            g.lineWidth = inkW * 0.75;
            g.beginPath();
            g.moveTo(-26, -104); g.lineTo(-22, -140);
            g.moveTo(26, -104);  g.lineTo(22, -140);
            g.stroke();
            g.fillStyle = shadeHex(accent, -0.14);
            g.beginPath();
            g.roundRect(-22, -46, 44, 30, 6);
            g.fill();
            g.stroke();
        } else if (outfit === 'jacket' || outfit === 'suit') {
            // Center shirt V + lapels
            g.fillStyle = accent;
            g.beginPath();
            g.moveTo(-20, -142);
            g.lineTo(20, -142);
            g.lineTo(0, -68);
            g.closePath();
            g.fill();
            g.stroke();
            g.lineWidth = inkW * 0.7;
            g.beginPath();
            g.moveTo(0, -68);
            g.lineTo(0, 8);
            g.stroke();
        } else if (outfit === 'hoodie') {
            // Hoodie drawstrings + front kangaroo pocket
            g.strokeStyle = accent;
            g.lineWidth = 4.5;
            g.beginPath();
            g.moveTo(-14, -126); g.lineTo(-16, -86);
            g.moveTo(14, -126);  g.lineTo(16, -86);
            g.stroke();
            g.strokeStyle = ink;
            g.fillStyle = shirtDark;
            g.lineWidth = inkW * 0.72;
            g.beginPath();
            g.roundRect(-34, -46, 68, 38, 12);
            g.fill();
            g.stroke();
        }

        // Crisp crew/shirt collar
        g.fillStyle = accent;
        g.strokeStyle = ink;
        g.lineWidth = inkW * 0.8;
        g.beginPath();
        g.ellipse(0, -140, 26, 11, 0, 0, Math.PI);
        g.fill();
        g.stroke();

        // Neck
        g.fillStyle = skinShade;
        g.strokeStyle = ink;
        g.lineWidth = inkW * 0.85;
        g.beginPath();
        g.roundRect(-16, -166, 32, 30, 10);
        g.fill();
        g.stroke();

        // ── HEAD PIVOT (neck y = -152 -> head top reaches -292, total height 444px!) ──
        g.save();
        g.translate(0, -152);
        g.rotate(headTilt);
        drawHead(g, spec, headActing, ink);
        g.restore();

        // Front / Right Arm (drawn over torso; both arms drawn over head in hands_on_head panic!)
        if (raiseArmsFront) {
            drawArm(-58, -124, aL, eL, basePose.handL, false);
        }
        drawArm(58, -124, aR, eR, basePose.handR, true);

        g.restore(); // end upper body
        g.restore(); // end character root
    }

    /* ── 7. Expressive Comic Pet/Animal Helper: ComicRig.drawPet(g, x, y, spec, acting) ── */
    function drawPet(g, x, y, spec = {}, acting = {}) {
        if (!isCtx(g)) return;
        const scale = Number.isFinite(acting.scale) ? acting.scale : 1;
        const facing = acting.facing === -1 ? -1 : 1;
        const fur = spec.fur || '#c98a4b';
        const furDark = shadeHex(fur, -0.24);
        const belly = spec.belly || '#f5dfb8';
        const collar = spec.collar || '#e11d48';
        const ink = spec.ink || '#181124';
        const inkW = Number(spec.inkWidth) || 4.8;
        const expr = String(acting.expr || 'happy').toLowerCase();
        const t = Number(acting.t) || 0;
        const wag = Math.sin(t * 14) * 0.35;
        const petTremorX = t > 0 && expr === 'sneeze' ? Math.sin(t * 45) * 2.4 : 0;
        const jumpY = Number(acting.jumpY) || 0;

        g.save();
        g.translate((Number(x) || 0) + petTremorX, Number(y) || 0);
        g.scale(facing * scale, scale);
        g.lineCap = 'round';
        g.lineJoin = 'round';

        if (acting.showShadow !== false) {
            g.fillStyle = 'rgba(18,12,32,0.22)';
            g.beginPath();
            g.ellipse(0, 0, 56, 14, 0, 0, Math.PI * 2);
            g.fill();
        }
        g.translate(0, -jumpY);

        // Wagging tail
        g.save();
        g.translate(-46, -68);
        g.rotate(-0.4 + wag);
        g.fillStyle = furDark;
        g.strokeStyle = ink;
        g.lineWidth = inkW;
        g.beginPath();
        g.ellipse(-16, -12, 22, 10, -0.5, 0, Math.PI * 2);
        g.fill();
        g.stroke();
        g.restore();

        // Sitting body
        g.fillStyle = fur;
        g.strokeStyle = ink;
        g.lineWidth = inkW;
        g.beginPath();
        g.ellipse(0, -56, 46, 52, 0, 0, Math.PI * 2);
        g.fill();
        g.stroke();
        // Belly patch
        g.fillStyle = belly;
        g.beginPath();
        g.ellipse(6, -50, 26, 36, 0, 0, Math.PI * 2);
        g.fill();

        // Front paws planted at y = 0
        g.fillStyle = fur;
        for (const px of [-20, 22]) {
            g.beginPath();
            g.roundRect(px - 13, -24, 26, 26, 11);
            g.fill();
            g.stroke();
        }

        // Collar
        g.fillStyle = collar;
        g.beginPath();
        g.roundRect(-34, -104, 68, 15, 7);
        g.fill();
        g.stroke();
        g.fillStyle = '#facc15';
        g.beginPath();
        g.arc(6, -91, 8, 0, Math.PI * 2);
        g.fill();
        g.stroke();

        // Big expressive comic dog head
        g.save();
        g.translate(4, -142);
        g.rotate(Number(acting.headTilt) || 0);
        // Floppy ears
        g.fillStyle = furDark;
        for (const side of [-1, 1]) {
            g.beginPath();
            g.ellipse(side * 48, 2, 18, 34, side * 0.25, 0, Math.PI * 2);
            g.fill();
            g.stroke();
        }
        // Head contour
        g.fillStyle = fur;
        g.beginPath();
        g.ellipse(0, -6, 48, 44, 0, 0, Math.PI * 2);
        g.fill();
        g.stroke();
        // Muzzle
        g.fillStyle = belly;
        g.beginPath();
        g.ellipse(4, 12, 30, 22, 0, 0, Math.PI * 2);
        g.fill();
        g.stroke();
        // Eyes
        const bigEye = expr === 'shock' || expr === 'panic';
        for (const side of [-1, 1]) {
            const ex = side * 18;
            const ey = -14;
            if (expr === 'sneeze') {
                g.lineWidth = inkW * 0.85;
                g.beginPath();
                g.moveTo(ex - 10, ey - 6); g.lineTo(ex + 8 * side, ey); g.lineTo(ex - 10, ey + 6);
                g.stroke();
            } else {
                g.fillStyle = '#ffffff';
                g.lineWidth = inkW * 0.7;
                g.beginPath();
                g.ellipse(ex, ey, bigEye ? 16 : 13, bigEye ? 18 : 15, 0, 0, Math.PI * 2);
                g.fill();
                g.stroke();
                g.fillStyle = ink;
                g.beginPath();
                g.arc(ex + 2, ey, bigEye ? 4.5 : 7, 0, Math.PI * 2);
                g.fill();
                g.fillStyle = '#ffffff';
                g.beginPath();
                g.arc(ex, ey - 3, 2.5, 0, Math.PI * 2);
                g.fill();
            }
        }
        // Big glossy nose
        g.fillStyle = ink;
        g.beginPath();
        g.ellipse(4, 4, 13, 9, 0, 0, Math.PI * 2);
        g.fill();
        g.fillStyle = 'rgba(255,255,255,0.45)';
        g.beginPath();
        g.ellipse(0, 1, 4.5, 2.2, -0.2, 0, Math.PI * 2);
        g.fill();
        // Happy tongue / mouth
        if (expr === 'happy' || expr === 'proud') {
            g.fillStyle = '#fb7185';
            g.lineWidth = inkW * 0.6;
            g.beginPath();
            g.ellipse(4, 24, 10, 13, 0, 0, Math.PI * 2);
            g.fill();
            g.stroke();
        }
        g.restore();

        g.restore();
    }

    /* ── 8. 12-Principles Acting Timeline Helper: ComicRig.act(t, dur, beats) ──
       Smoothly interpolates Setup -> Anticipation -> Action (with overshoot!) -> Settle
       across normalized shot progress u = clamp(t / dur, 0, 1). */
    function act(t, dur = 4, beats = {}) {
        const safeDur = Math.max(0.25, Number(dur) || 4);
        const u = clamp((Number(t) || 0) / safeDur, 0, 1);
        const easeInOut = (p) => (p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2);
        const easeOutBack = (p) => {
            const c1 = 1.45, c3 = c1 + 1;
            return 1 + c3 * Math.pow(p - 1, 3) + c1 * Math.pow(p - 1, 2);
        };

        const list = [];
        if (beats.setup) list.push(Object.assign({ u: 0 }, beats.setup));
        if (beats.antic) list.push(Object.assign({ u: Number.isFinite(beats.antic.u) ? beats.antic.u : (Number.isFinite(beats.antic.t) ? beats.antic.t : 0.30) }, beats.antic));
        if (beats.action) list.push(Object.assign({ u: Number.isFinite(beats.action.u) ? beats.action.u : (Number.isFinite(beats.action.t) ? beats.action.t : 0.48), _overshoot: true }, beats.action));
        if (beats.settle) list.push(Object.assign({ u: Number.isFinite(beats.settle.u) ? beats.settle.u : (Number.isFinite(beats.settle.t) ? beats.settle.t : 0.78) }, beats.settle));
        if (!list.length) return { t: Number(t) || 0 };
        list.sort((a, b) => a.u - b.u);

        let a = list[0], b = list[list.length - 1];
        for (let i = 0; i < list.length - 1; i++) {
            if (u >= list[i].u && u <= list[i + 1].u) {
                a = list[i]; b = list[i + 1]; break;
            }
        }
        if (u <= list[0].u) { a = list[0]; b = list[0]; }
        if (u >= list[list.length - 1].u) { a = list[list.length - 1]; b = list[list.length - 1]; }
        const span = Math.max(0.0001, b.u - a.u);
        const rawP = a === b ? 1 : clamp((u - a.u) / span, 0, 1);
        const p = b._overshoot ? easeOutBack(rawP) : easeInOut(rawP);

        const numKeys = ['lean', 'crouch', 'jumpY', 'squash', 'stride', 'armL', 'armR', 'elbowL', 'elbowR', 'headTilt', 'lookX', 'lookY', 'eyeScale', 'pupilScale', 'browTilt', 'mouthOpen', 'jawDrop'];
        const out = { t: Number(t) || 0 };
        for (const k of numKeys) {
            if (Number.isFinite(a[k]) || Number.isFinite(b[k])) {
                const va = Number.isFinite(a[k]) ? a[k] : 0;
                const vb = Number.isFinite(b[k]) ? b[k] : va;
                out[k] = lerp(va, vb, p);
            }
        }
        const active = rawP >= 0.45 ? b : a;
        out.pose = active.pose || a.pose || b.pose || 'idle';
        out.expr = active.expr || a.expr || b.expr || 'neutral';
        if (active.speaking !== undefined || a.speaking !== undefined) {
            out.speaking = active.speaking !== undefined ? active.speaking : a.speaking;
        }
        if (active.facing !== undefined || a.facing !== undefined) {
            out.facing = active.facing !== undefined ? active.facing : a.facing;
        }
        return out;
    }

    const ComicRig = {
        inkRibbon,
        radialBurst,
        speedLines,
        resolveFaceDNA,
        drawCharacter,
        drawPet,
        act,
        POSES: Object.keys(POSES),
        EXPRS: Object.keys(EXPRS),
    };

    if (typeof module !== 'undefined' && module.exports) {
        module.exports = ComicRig;
    } else {
        root.ComicRig = ComicRig;
    }
})(typeof globalThis !== 'undefined' ? globalThis : window);
