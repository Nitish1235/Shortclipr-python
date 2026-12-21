/* ============================================================================
   ShortClipr MotionFX — Studio Kinetic Motion & Continuity Primitives
   Deterministic 30 FPS Canvas 2D choreography helpers:
   - MotionFX.popIn        : elastic pop entrance + optional accent ring & sparks
   - MotionFX.slamIn       : weighted drop-in + impact squash + dust + shockwave
   - MotionFX.slamShake    : damped camera tremor synced to an impact instant
   - MotionFX.glide        : curved "Magic Move" keyframe motion with velocity tilt
   - MotionFX.glideTransform : 1-line Magic Move transform + optional smear/shadow
   - MotionFX.focusDim     : subtle spotlight scrim that directs viewer focus
   - MotionFX.shockwave    : crisp tapered expanding impact/reveal ring
   - MotionFX.breathe      : organic "living painting" micro-motion
   - MotionFX.dynamicShadow: grounded shadow that shrinks & softens with lift
   - MotionFX.splitReveal  : cutaway shell-split revealing an animated core
   - MotionFX.staggerProgress : domino-cascade timing for multi-item reveals
   - MotionFX.cinemaFrame  : subtle vignette + directional light depth polish
   ============================================================================ */
(function (root) {
    'use strict';

    const clamp = (v, a, b) => {
        const n = Number(v);
        if (!Number.isFinite(n)) return a;
        return Math.max(a, Math.min(b, n));
    };
    const lerp = (a, b, u) => a + (b - a) * u;
    const isCtx = (g) => g && typeof g.beginPath === 'function';
    const seg = (t, a, b) => {
        if (!Number.isFinite(t) || !Number.isFinite(a) || !Number.isFinite(b)) return 0;
        if (b <= a) return t >= b ? 1 : 0;
        return clamp((t - a) / (b - a), 0, 1);
    };
    const easeOutCubic = (u) => 1 - Math.pow(1 - clamp(u, 0, 1), 3);
    const easeInCubic = (u) => {
        const c = clamp(u, 0, 1);
        return c * c * c;
    };
    const easeInOutCubic = (u) => {
        const c = clamp(u, 0, 1);
        return c < 0.5 ? 4 * c * c * c : 1 - Math.pow(-2 * c + 2, 3) / 2;
    };
    const easeOutBack = (u, overshoot = 1.65) => {
        const c = clamp(u, 0, 1);
        const c3 = overshoot + 1;
        return 1 + c3 * Math.pow(c - 1, 3) + overshoot * Math.pow(c - 1, 2);
    };

    /* ── 1. Grounded Dynamic Contact Shadow ── */
    function dynamicShadow(g, x, y, w = 120, h = 24, lift = 0, opts = {}) {
        if (!isCtx(g)) return;
        const l = Math.max(0, Number(lift) || 0);
        const shrink = clamp(1 - l / 420, 0.32, 1);
        const rx = Math.max(4, (Number(w) || 120) * 0.5 * shrink);
        const ry = Math.max(2, (Number(h) || 24) * 0.5 * shrink);
        const alpha = clamp((opts.alpha ?? 0.28) * shrink, 0.04, 0.6);
        const color = opts.color || 'rgba(10, 14, 28, 1)';

        g.save();
        g.globalAlpha *= alpha;
        const grad = g.createRadialGradient(x, y, rx * 0.1, x, y, rx);
        grad.addColorStop(0, color);
        grad.addColorStop(0.65, color);
        grad.addColorStop(1, 'rgba(10, 14, 28, 0)');
        g.translate(x, y);
        g.scale(1, ry / rx);
        g.fillStyle = grad;
        g.beginPath();
        g.arc(0, 0, rx, 0, Math.PI * 2);
        g.fill();
        g.restore();
    }

    /* ── 2. Tapered Expanding Shockwave / Accent Ring ── */
    function shockwave(g, x, y, t, at = 0, opts = {}) {
        if (!isCtx(g)) return;
        const dur = Math.max(0.08, Number(opts.dur) || 0.42);
        const dt = t - at;
        if (dt < 0 || dt > dur) return;
        const u = easeOutCubic(dt / dur);
        const r0 = Math.max(2, Number(opts.r0) || 16);
        const maxR = Math.max(r0 + 10, Number(opts.maxR) || 140);
        const r = lerp(r0, maxR, u);
        const lw = Math.max(0.5, (Number(opts.lineWidth) || 7) * (1 - u));
        const alpha = (Number(opts.alpha) || 0.72) * (1 - u);
        const color = opts.color || '#ffd166';

        g.save();
        g.globalAlpha *= clamp(alpha, 0, 1);
        g.strokeStyle = color;
        g.lineWidth = lw;
        g.beginPath();
        g.arc(x, y, r, 0, Math.PI * 2);
        g.stroke();

        if (opts.sparks) {
            const count = clamp(Math.round(Number(opts.sparkCount) || 8), 4, 16);
            const len = lerp(18, 4, u);
            g.lineCap = 'round';
            g.lineWidth = Math.max(1.2, lw * 0.65);
            for (let i = 0; i < count; i++) {
                const a = (i / count) * Math.PI * 2 + (Number(opts.angleOffset) || 0.25);
                const inner = r * 0.92;
                const outer = inner + len;
                g.beginPath();
                g.moveTo(x + Math.cos(a) * inner, y + Math.sin(a) * inner);
                g.lineTo(x + Math.cos(a) * outer, y + Math.sin(a) * outer);
                g.stroke();
            }
        }
        g.restore();
    }

    /* ── 3. Elastic Pop-In Entrance ── */
    function popIn(g, t, at, drawFn, opts = {}) {
        if (!isCtx(g) || typeof drawFn !== 'function') return;
        const start = Number(at) || 0;
        const dt = t - start;
        if (dt < 0) return;

        const dur = Math.max(0.12, Number(opts.dur) || 0.36);
        const u = clamp(dt / dur, 0, 1);
        const overshoot = Number.isFinite(opts.overshoot) ? opts.overshoot : 1.55;
        const sc = Math.max(0.001, easeOutBack(u, overshoot));
        const alpha = clamp(u * 3.2, 0, 1);
        const x = Number(opts.x) || 0;
        const y = Number(opts.y) || 0;
        const rot = (1 - easeOutCubic(u)) * (Number(opts.startRot) || 0);
        const baseScale = Number.isFinite(opts.scale) ? opts.scale : 1;

        if (opts.shadowW) {
            dynamicShadow(
                g,
                x,
                y + (Number(opts.shadowOffsetY) || 0),
                Number(opts.shadowW) * Math.min(1.15, sc),
                Number(opts.shadowH) || 22,
                (1 - Math.min(1, sc)) * 80,
            );
        }

        if (opts.ringColor || opts.sparks) {
            shockwave(g, x, y, t, start + dur * 0.15, {
                color: opts.ringColor || '#ffd166',
                r0: Number(opts.ringR0) || 18,
                maxR: Number(opts.ringMaxR) || 120,
                dur: dur * 1.15,
                sparks: opts.sparks !== false,
                alpha: opts.ringAlpha ?? 0.65,
            });
        }

        g.save();
        g.translate(x, y);
        if (rot) g.rotate(rot);
        g.scale(baseScale * sc, baseScale * sc);
        g.globalAlpha *= alpha;
        drawFn(g, { u, scale: sc, dt });
        g.restore();
    }

    /* ── 4. Weighted Slam / Drop-In ("Boom") ── */
    function slamIn(g, t, at, drawFn, opts = {}) {
        if (!isCtx(g) || typeof drawFn !== 'function') return;
        const start = Number(at) || 0;
        const dt = t - start;
        if (dt < 0) return;

        const fallDur = Math.max(0.08, Number(opts.fallDur) || 0.20);
        const impactAt = start + fallDur;
        const dropH = Number.isFinite(opts.dropH) ? opts.dropH : 260;
        const x = Number(opts.x) || 0;
        const y = Number(opts.y) || 0;
        const baseScale = Number.isFinite(opts.scale) ? opts.scale : 1;

        let dy = 0;
        let sx = 1;
        let sy = 1;
        let alpha = 1;

        if (dt < fallDur) {
            const u = easeInCubic(dt / fallDur);
            dy = -dropH * (1 - u);
            const stretch = u * 0.14;
            sx = 1 - stretch * 0.55;
            sy = 1 + stretch;
            alpha = clamp((dt / fallDur) * 3.5, 0, 1);
        } else {
            const post = dt - fallDur;
            // Damped impact squash recovering smoothly into rest
            const sq = Math.exp(-post * 14) * Math.cos(post * 24) * 0.22;
            sx = 1 + sq;
            sy = 1 / Math.max(0.72, sx);
        }

        if (opts.shadowW !== 0) {
            dynamicShadow(
                g,
                x,
                y + (Number(opts.shadowOffsetY) || 0),
                Number(opts.shadowW) || 140,
                Number(opts.shadowH) || 26,
                Math.abs(dy),
            );
        }

        if (dt >= fallDur) {
            const ringColor = opts.ringColor || 'rgba(255, 224, 150, 0.75)';
            shockwave(g, x, y + (Number(opts.shadowOffsetY) || 0), t, impactAt, {
                color: ringColor,
                r0: 20,
                maxR: Number(opts.ringMaxR) || 165,
                dur: 0.42,
                lineWidth: 6,
                sparks: opts.sparks !== false,
            });
            if (opts.dust !== false && root.ShortcliprStyles?.dustBurst) {
                const dustT = clamp((t - impactAt) / 0.45, 0, 1);
                if (dustT > 0 && dustT < 1) {
                    root.ShortcliprStyles.dustBurst(
                        g,
                        x,
                        y + (Number(opts.shadowOffsetY) || 0),
                        dustT,
                        { color: opts.dustColor || 'rgba(255,255,255,0.42)', count: 10, spread: 95 },
                    );
                }
            }
        }

        g.save();
        g.translate(x, y + dy);
        g.scale(baseScale * sx, baseScale * sy);
        g.globalAlpha *= alpha;
        drawFn(g, { impacted: dt >= fallDur, impactAt, dt });
        g.restore();
    }

    function slamShake(t, impactAt, amp = 9, dur = 0.28) {
        const dt = t - (Number(impactAt) || 0);
        if (dt < 0 || dt > dur) return 0;
        return amp * Math.exp(-dt * (5.2 / Math.max(0.05, dur)));
    }

    /* ── 5. Curved "Magic Move" Keyframe Glide ── */
    // keyframes: [[t, x, y, scale=1, rot=0], ...]
    function glide(t, keyframes, opts = {}) {
        if (!Array.isArray(keyframes) || !keyframes.length) {
            return { x: 0, y: 0, scale: 1, rot: 0, vx: 0, vy: 0, tilt: 0, moving: false, u: 0 };
        }
        const norm = (kf) => {
            if (kf && !Array.isArray(kf) && typeof kf === 'object') {
                return [
                    Number(kf.t) || 0,
                    Number(kf.x) || 0,
                    Number(kf.y) || 0,
                    Number.isFinite(kf.scale) ? Number(kf.scale) : 1,
                    Number.isFinite(kf.rot) ? Number(kf.rot) : 0,
                ];
            }
            return [
                Number(kf[0]) || 0,
                Number(kf[1]) || 0,
                Number(kf[2]) || 0,
                Number.isFinite(kf[3]) ? Number(kf[3]) : 1,
                Number.isFinite(kf[4]) ? Number(kf[4]) : 0,
            ];
        };
        const first = norm(keyframes[0]);
        if (keyframes.length === 1 || t <= first[0]) {
            return { x: first[1], y: first[2], scale: first[3], rot: first[4], vx: 0, vy: 0, tilt: 0, moving: false, u: 0 };
        }
        const last = norm(keyframes[keyframes.length - 1]);
        if (t >= last[0]) {
            return { x: last[1], y: last[2], scale: last[3], rot: last[4], vx: 0, vy: 0, tilt: 0, moving: false, u: 1 };
        }

        const arcRatio = Number.isFinite(opts.arc) ? Number(opts.arc) : 0.14;
        const bankScale = Number.isFinite(opts.bank) ? Number(opts.bank) : 0.00018;
        const maxBank = Number.isFinite(opts.maxBank) ? Number(opts.maxBank) : 0.14;

        for (let i = 1; i < keyframes.length; i++) {
            const k0 = norm(keyframes[i - 1]);
            const k1 = norm(keyframes[i]);
            if (t < k1[0]) {
                const span = Math.max(0.001, k1[0] - k0[0]);
                const rawU = clamp((t - k0[0]) / span, 0, 1);
                const u = easeInOutCubic(rawU);
                // Derivative of easeInOutCubic for smooth velocity tilt
                const du = rawU < 0.5 ? 12 * rawU * rawU : 12 * (1 - rawU) * (1 - rawU);
                const dx = k1[1] - k0[1];
                const dy = k1[2] - k0[2];
                const dist = Math.hypot(dx, dy);

                // Subtle perpendicular arc bow so repositioning feels organic
                let arcX = 0;
                let arcY = 0;
                if (dist > 8 && arcRatio !== 0) {
                    const lift = Math.sin(u * Math.PI) * dist * arcRatio;
                    // Lift gently upward (-y) by default, or perpendicular for vertical moves
                    if (Math.abs(dx) >= Math.abs(dy) * 0.5) {
                        arcY = -Math.abs(lift);
                    } else {
                        arcX = (dx >= 0 ? 1 : -1) * lift * 0.6;
                    }
                }

                const x = lerp(k0[1], k1[1], u) + arcX;
                const y = lerp(k0[2], k1[2], u) + arcY;
                const scale = lerp(k0[3], k1[3], u);
                const vx = (dx * du) / span;
                const vy = (dy * du) / span;
                const tilt = clamp(vx * bankScale, -maxBank, maxBank);
                const rot = lerp(k0[4], k1[4], u) + tilt;
                return { x, y, scale, rot, vx, vy, tilt, moving: dist > 2, u };
            }
        }
        return { x: last[1], y: last[2], scale: last[3], rot: last[4], vx: 0, vy: 0, tilt: 0, moving: false, u: 1 };
    }

    function glideTransform(g, t, keyframes, drawFn, opts = {}) {
        if (!isCtx(g) || typeof drawFn !== 'function') return null;
        const pose = glide(t, keyframes, opts);
        const speed = Math.hypot(pose.vx, pose.vy);

        if (opts.trail && speed > 220 && root.ShortcliprStyles?.smearStreak) {
            const tail = Math.min(110, speed * 0.08);
            const ang = Math.atan2(pose.vy, pose.vx);
            root.ShortcliprStyles.smearStreak(
                g,
                pose.x - Math.cos(ang) * tail,
                pose.y - Math.sin(ang) * tail,
                pose.x,
                pose.y,
                { color: opts.trailColor || 'rgba(255,255,255,0.28)', width: opts.trailWidth || 24, alpha: 0.35 },
            );
        }

        if (opts.shadowW) {
            dynamicShadow(
                g,
                pose.x,
                pose.y + (Number(opts.shadowOffsetY) || 0),
                Number(opts.shadowW) * pose.scale,
                (Number(opts.shadowH) || 22) * pose.scale,
                0,
            );
        }

        g.save();
        g.translate(pose.x, pose.y);
        if (pose.rot) g.rotate(pose.rot);
        g.scale(pose.scale, pose.scale);
        drawFn(g, pose);
        g.restore();
        return pose;
    }

    /* ── 6. Subtle Spotlight / Rack-Focus Dim ── */
    function focusDim(g, env, cx, cy, r = 220, amount = 0.52, opts = {}) {
        if (!isCtx(g)) return;
        const a = clamp(amount, 0, 0.88);
        if (a <= 0.005) return;
        const W = Number(env?.W) || 900;
        const H = Number(env?.H) || 1600;
        const innerR = Math.max(20, Number(r) || 220);
        const outerR = Math.max(innerR + 80, Number(opts.featherR) || innerR * 1.9);

        g.save();
        const grad = g.createRadialGradient(cx, cy, innerR * 0.72, cx, cy, outerR);
        grad.addColorStop(0, 'rgba(6, 10, 20, 0)');
        grad.addColorStop(0.65, `rgba(6, 10, 20, ${(a * 0.72).toFixed(3)})`);
        grad.addColorStop(1, `rgba(6, 10, 20, ${a.toFixed(3)})`);
        g.fillStyle = grad;
        g.fillRect(-W * 0.2, -H * 0.2, W * 1.4, H * 1.4);

        if (opts.rimColor) {
            g.globalAlpha *= clamp(a * 0.6, 0, 0.45);
            g.strokeStyle = opts.rimColor;
            g.lineWidth = Number(opts.rimWidth) || 2.5;
            g.beginPath();
            g.arc(cx, cy, innerR, 0, Math.PI * 2);
            g.stroke();
        }
        g.restore();
    }

    /* ── 7. Organic "Living Painting" Micro-Motion ── */
    function breathe(t, opts = {}) {
        const rate = Number(opts.rate) || 2.1;
        const phase = Number(opts.phase) || 0;
        const ampY = Number.isFinite(opts.ampY) ? Number(opts.ampY) : 5;
        const ampScale = Number.isFinite(opts.ampScale) ? Number(opts.ampScale) : 0.014;
        const ampRot = Number.isFinite(opts.ampRot) ? Number(opts.ampRot) : 0.012;
        const s = Math.sin(t * rate + phase);
        const c = Math.cos(t * (rate * 0.73) + phase * 1.3);
        return {
            dy: s * ampY,
            scaleX: 1 - s * ampScale * 0.6,
            scaleY: 1 + s * ampScale,
            rot: c * ampRot,
            glowAlpha: 0.85 + 0.15 * s,
        };
    }

    /* ── 8. Cutaway Shell-Split Reveal ── */
    function splitReveal(g, t, at, leftFn, rightFn, coreFn, opts = {}) {
        if (!isCtx(g)) return;
        const dur = Math.max(0.15, Number(opts.dur) || 0.55);
        const u = easeInOutCubic(seg(t, Number(at) || 0, (Number(at) || 0) + dur));
        const spread = (Number(opts.spread) || 120) * u;
        const tilt = (Number(opts.tilt) || 0.08) * u;
        const x = Number(opts.x) || 0;
        const y = Number(opts.y) || 0;

        g.save();
        g.translate(x, y);
        if (typeof coreFn === 'function' && u > 0.04) {
            const coreSc = lerp(0.76, 1.0, easeOutBack(u, 1.1));
            g.save();
            g.scale(coreSc, coreSc);
            g.globalAlpha *= clamp(u * 1.8, 0, 1);
            coreFn(g, u);
            g.restore();
        }
        if (typeof leftFn === 'function') {
            g.save();
            g.translate(-spread, 0);
            g.rotate(-tilt);
            leftFn(g, u);
            g.restore();
        }
        if (typeof rightFn === 'function') {
            g.save();
            g.translate(spread, 0);
            g.rotate(tilt);
            rightFn(g, u);
            g.restore();
        }
        g.restore();
    }

    /* ── 9. Staggered Domino Cascade Timing ── */
    function staggerProgress(t, index = 0, start = 0, step = 0.09, dur = 0.34) {
        const t0 = (Number(start) || 0) + Math.max(0, Number(index) || 0) * Math.max(0.01, Number(step) || 0.09);
        const raw = seg(t, t0, t0 + Math.max(0.05, Number(dur) || 0.34));
        return {
            raw,
            ease: easeOutCubic(raw),
            pop: raw <= 0 ? 0 : easeOutBack(raw, 1.45),
            visible: t >= t0,
        };
    }

    /* ── 10. Subtle Cinema Frame Finishing (Vignette + Soft Key Light) ── */
    function cinemaFrame(g, env, t = 0, opts = {}) {
        if (!isCtx(g)) return;
        const W = Number(env?.W) || 900;
        const H = Number(env?.H) || 1600;

        g.save();
        if (opts.lightColor) {
            const lx = Number.isFinite(opts.lightX) ? opts.lightX : W * 0.18;
            const ly = Number.isFinite(opts.lightY) ? opts.lightY : H * 0.08;
            const drift = Math.sin(t * 0.65) * 18;
            const beam = g.createRadialGradient(lx + drift, ly, 10, lx + drift, ly, Math.max(W, H) * 0.72);
            beam.addColorStop(0, opts.lightColor);
            beam.addColorStop(1, 'rgba(255,255,255,0)');
            g.globalAlpha *= clamp(opts.lightAlpha ?? 0.16, 0, 0.45);
            g.fillStyle = beam;
            g.fillRect(0, 0, W, H);
            g.globalAlpha = 1;
        }
        const vig = clamp(opts.vignette ?? 0.28, 0, 0.65);
        if (vig > 0.01) {
            const vg = g.createRadialGradient(W * 0.5, H * 0.46, Math.min(W, H) * 0.32, W * 0.5, H * 0.5, Math.max(W, H) * 0.74);
            vg.addColorStop(0, 'rgba(0,0,0,0)');
            vg.addColorStop(1, `rgba(0,0,0,${vig.toFixed(3)})`);
            g.fillStyle = vg;
            g.fillRect(0, 0, W, H);
        }
        g.restore();
    }

    root.MotionFX = Object.freeze({
        dynamicShadow,
        shockwave,
        popIn,
        slamIn,
        slamShake,
        glide,
        glideTransform,
        focusDim,
        breathe,
        splitReveal,
        staggerProgress,
        cinemaFrame,
    });
})(typeof window !== 'undefined' ? window : globalThis);
