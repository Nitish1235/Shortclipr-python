// Parallax Studio character rig, adapted from the studio 2D rig for 2.5D staging.
(function (root) {
    'use strict';

    const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
    const lerp = (a, b, u) => a + (b - a) * u;
    const isCtx = (g) => g && typeof g.beginPath === 'function';

    /* ── Color Helpers ── */
    function parseHex(hex) {
        const raw = String(hex || '#888888').trim();
        const rgb = /^rgba?\(\s*([\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)/i.exec(raw);
        if (rgb) return [Number(rgb[1]), Number(rgb[2]), Number(rgb[3])].map((c) => clamp(Math.round(c), 0, 255));
        const s = raw.replace('#', '');
        if (/^[0-9a-f]{3}$/i.test(s)) {
            return [parseInt(s[0] + s[0], 16), parseInt(s[1] + s[1], 16), parseInt(s[2] + s[2], 16)];
        }
        if (/^[0-9a-f]{6}([0-9a-f]{2})?$/i.test(s)) {
            return [parseInt(s.slice(0, 2), 16), parseInt(s.slice(2, 4), 16), parseInt(s.slice(4, 6), 16)];
        }
        return [136, 136, 136];
    }

    function mixHex(a, b, u) {
        const ca = parseHex(a), cb = parseHex(b);
        return `rgb(${Math.round(lerp(ca[0], cb[0], u))},${Math.round(lerp(ca[1], cb[1], u))},${Math.round(lerp(ca[2], cb[2], u))})`;
    }

    const key = (v) => String(v || '').trim().toLowerCase().replace(/[\s-]+/g, '_');
    const has = (obj, k) => Object.prototype.hasOwnProperty.call(obj, k);
    const numOr = (v, fb) => (v !== null && v !== '' && v !== undefined && Number.isFinite(Number(v)) ? Number(v) : fb);

    // Accept radians, or degrees when a caller clearly meant degrees, then bound the joint.
    function angle(v, limit) {
        let a = numOr(v, 0);
        if (Math.abs(a) > Math.PI * 1.01) a = a * Math.PI / 180;
        return clamp(a, -limit, limit);
    }

    function facingOf(v) {
        if (typeof v === 'string') return ['left', 'l', '-1', 'west'].includes(v.trim().toLowerCase()) ? -1 : 1;
        return Number(v) < 0 ? -1 : 1;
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
    /* ── 4. Pose Presets (Outward-Verified Angles: +aL left outward, -aR right outward;
       +eL bends left forearm UP/INWARD toward head, -eR bends right forearm UP/INWARD!) ── */
    const POSES = {
        idle:          { aL: 0.16, eL: -0.14, aR: 0.16, eR:  0.14, handL: 'open',       handR: 'open' },
        hold_prop:     { aL: 0.22, eL: -0.18, aR: 0.92, eR: -0.72, handL: 'open',       handR: 'grip' },
        hands_on_head: { aL: 2.20, eL:  1.70, aR: 2.20, eR: -1.70, handL: 'panic_grip', handR: 'panic_grip' },
        point:         { aL: 0.20, eL: -0.18, aR: 1.52, eR: -0.08, handL: 'fist',       handR: 'point' },
        hands_up:      { aL: 2.52, eL:  0.22, aR: 2.52, eR: -0.22, handL: 'open',       handR: 'open' },
        hands_on_hips: { aL: 0.78, eL: -1.32, aR: 0.78, eR:  1.32, handL: 'fist',       handR: 'fist' },
        walk:          { aL: 0.32, eL: -0.24, aR: 0.32, eR:  0.24, handL: 'open',       handR: 'open' },
        recoil:        { aL: 1.48, eL:  1.05, aR: 1.48, eR: -1.05, handL: 'open',       handR: 'open' },
        shrug:         { aL: 1.15, eL:  1.22, aR: 1.15, eR: -1.22, handL: 'open',       handR: 'open' },
        wave:          { aL: 0.16, eL: -0.14, aR: 1.45, eR: -1.35, handL: 'open',       handR: 'open' },
        talk:          { aL: 0.18, eL: -0.20, aR: 0.42, eR: -1.55, handL: 'open',       handR: 'open' },
        think:         { aL: 0.25, eL: -1.75, aR: 0.12, eR:  2.72, handL: 'fist',       handR: 'fist', reachR: 34 },
        reach:         { aL: 0.20, eL: -0.20, aR: 1.30, eR: -0.20, handL: 'open',       handR: 'open' },
        cheer:         { aL: 2.35, eL:  0.55, aR: 2.35, eR: -0.55, handL: 'fist',       handR: 'fist' },
        run:           { aL: 0.45, eL: -0.90, aR: 0.45, eR:  0.90, handL: 'fist',       handR: 'fist' },
        sit:           { aL: 0.05, eL: -0.75, aR: 0.25, eR:  0.10, handL: 'open',       handR: 'open', stance: 'sit' },
        sit_floor:     { aL: 0.30, eL: -0.70, aR: 0.30, eR:  0.70, handL: 'open',       handR: 'open', stance: 'floor' },
        kneel:         { aL: 0.20, eL: -0.40, aR: 0.30, eR:  0.05, handL: 'open',       handR: 'open', stance: 'kneel' },
        crouch:        { aL: 0.10, eL: -0.80, aR: 0.35, eR:  0.10, handL: 'open',       handR: 'open', stance: 'squat', lean: 0.12 },
        pick_up:       { aL: 0.22, eL: -0.18, aR: 0.92, eR: -0.72, handL: 'open',       handR: 'grip' },
        put_down:      { aL: 0.16, eL: -0.14, aR: 0.16, eR:  0.14, handL: 'open',       handR: 'open' },
        carry:         { aL: 0.49, eL: -1.57, aR: 0.49, eR:  1.58, handL: 'grip',       handR: 'grip' },
        give:          { aL: 0.20, eL: -0.20, aR: 1.05, eR: -0.45, handL: 'open',       handR: 'grip', lean: 0.06 },
        push:          { aL: 0.10, eL: -1.70, aR: 1.40, eR: -0.10, handL: 'open',       handR: 'open', lean: 0.16 },
        pull:          { aL: 0.05, eL: -1.50, aR: 1.25, eR: -0.35, handL: 'grip',       handR: 'grip', lean: -0.18 },
        jump:          { aL: 2.30, eL:  0.40, aR: 2.30, eR: -0.40, handL: 'open',       handR: 'open' },
        clap:          { aL: 0.16, eL: -2.08, aR: 0.16, eR:  2.09, handL: 'open',       handR: 'open' },
        arms_crossed:  { aL: 0.12, eL: -1.95, aR: 0.12, eR:  1.55, handL: 'fist',       handR: 'fist', reachL: 34, reachR: 34 },
        use_phone:     { aL: 0.30, eL: -1.95, aR: 0.28, eR:  2.09, handL: 'grip',       handR: 'grip', lookY: 0.8, tilt: 0.08 },
        look_around:   { aL: 0.16, eL: -0.14, aR: 0.16, eR:  0.14, handL: 'open',       handR: 'open' },
        bow:           { aL: 0.10, eL: -1.60, aR: 0.05, eR:  1.70, handL: 'open',       handR: 'open', lean: 0.30, tilt: 0.18, lookY: 0.6 },
        dance:         { aL: 1.60, eL:  0.90, aR: 1.60, eR: -0.90, handL: 'open',       handR: 'open' },
        throw:         { aL: 0.60, eL: -0.30, aR: 1.90, eR: -0.20, handL: 'open',       handR: 'open', lean: 0.10 },
        facepalm:      { aL: 0.16, eL: -0.14, aR: 2.40, eR: -1.64, handL: 'open',       handR: 'open', reachR: 40, tilt: 0.12 },
        listen:        { aL: 0.16, eL: -0.14, aR: 2.06, eR: -1.50, handL: 'open',       handR: 'open', reachR: 20, tilt: 0.12 },
        work:          { aL: 0.35, eL: -1.40, aR: 0.35, eR:  1.40, handL: 'open',       handR: 'open', lookY: 0.7 },
        sad:           { aL: 0.06, eL: -0.10, aR: 0.06, eR:  0.10, handL: 'open',       handR: 'open', lean: 0.06, tilt: 0.16, lookY: 0.7 },
        angry:         { aL: 0.40, eL: -0.55, aR: 0.40, eR:  0.55, handL: 'fist',       handR: 'fist', lean: 0.10 },
        scared:        { aL: 0.55, eL: -2.30, aR: 0.55, eR:  2.30, handL: 'open',       handR: 'open', lean: -0.10, tilt: -0.06 },
        laugh:         { aL: 0.30, eL: -1.70, aR: 0.30, eR:  1.70, handL: 'open',       handR: 'open', lean: -0.06, tilt: -0.10 },
        present:       { aL: 0.18, eL: -0.18, aR: 0.85, eR: -0.75, handL: 'open',       handR: 'open', tilt: 0.04 },
        nod:           { aL: 0.16, eL: -0.14, aR: 0.16, eR:  0.14, handL: 'open',       handR: 'open' },
        shake_head:    { aL: 0.16, eL: -0.14, aR: 0.16, eR:  0.14, handL: 'open',       handR: 'open' },
        strike:        { aL: 0.50, eL: -1.40, aR: 1.55, eR: -0.05, handL: 'fist',       handR: 'fist', lean: 0.16 },
        eat:           { aL: 0.16, eL: -0.14, aR: 1.20, eR: -2.40, handL: 'open',       handR: 'grip', reachR: 30 },
        lift:          { aL: 2.75, eL:  0.30, aR: 2.75, eR: -0.30, handL: 'grip',       handR: 'grip', lookY: -0.6 },
        workout:       { aL: 1.60, eL:  0.10, aR: 1.60, eR: -0.10, handL: 'fist',       handR: 'fist' },
        inspect:       { aL: 0.20, eL: -1.10, aR: 0.80, eR: -0.90, handL: 'open',       handR: 'open', lean: 0.22, tilt: 0.14, lookY: 0.7 },
        climb:         { aL: 2.60, eL:  0.40, aR: 2.60, eR: -0.40, handL: 'grip',       handR: 'grip', stance: 'climb', lookY: -0.7 },
        swim:          { aL: 1.90, eL: -0.30, aR: 1.90, eR:  0.30, handL: 'open',       handR: 'open', lean: 0.3, stance: 'swim' },
        hug:           { aL: 0.90, eL: -1.20, aR: 1.20, eR: -0.90, handL: 'open',       handR: 'open', lean: 0.08, tilt: 0.1 },
    };
    // Body stances: hip drop and [kneeX, kneeY, footX, footY] for the back and front legs.
    const STANCES = {
        stand: { drop: 0,   L: [-26, -76, -26, 0], R: [26, -76, 26, 0] },
        sit:   { drop: 62,  L: [40, -86, 44, 0],   R: [78, -82, 82, 0] },
        floor: { drop: 112, L: [-78, -26, -14, 0], R: [78, -26, 14, 0] },
        kneel: { drop: 72,  L: [-40, -18, -104, 0], R: [84, -78, 86, 0] },
        squat: { drop: 70,  L: [30, -92, -20, 0],  R: [86, -86, 40, 0] },
        climb: { drop: 20,  L: [-20, -80, -30, -10], R: [70, -130, 60, -60] },
        swim:  { drop: 30,  L: [-50, -70, -100, -30], R: [-20, -60, -70, -10] },
    };
    const POSE_ALIASES = {
        stand: 'idle', standing: 'idle', rest: 'idle', neutral: 'idle', relaxed: 'idle',
        hold: 'hold_prop', holding: 'hold_prop', holding_prop: 'hold_prop',
        panic: 'hands_on_head', despair: 'hands_on_head', hands_on_face: 'hands_on_head',
        pointing: 'point', presenting: 'present', show: 'present',
        celebrate: 'cheer', cheering: 'cheer', victory: 'cheer', excited: 'cheer',
        surrender: 'hands_up', arms_up: 'hands_up', hands_up_high: 'hands_up',
        akimbo: 'hands_on_hips', confident: 'hands_on_hips',
        walking: 'walk', stroll: 'walk', running: 'run', sprint: 'run',
        startled: 'recoil', surprised: 'recoil', flinch: 'recoil',
        shrugging: 'shrug', confused: 'shrug', waving: 'wave', greet: 'wave', hello: 'wave',
        talking: 'talk', speak: 'talk', speaking: 'talk', explain: 'talk', explaining: 'talk', gesture: 'talk',
        thinking: 'think', ponder: 'think', pondering: 'think', reaching: 'reach',
        sitting: 'sit', seated: 'sit', sit_down: 'sit', sitting_down: 'sit',
        sitting_floor: 'sit_floor', cross_legged: 'sit_floor', sit_on_floor: 'sit_floor',
        kneeling: 'kneel', crouching: 'crouch', squat: 'crouch', squatting: 'crouch', bend: 'crouch', bend_down: 'crouch',
        pickup: 'pick_up', picking_up: 'pick_up', grab: 'pick_up', take: 'pick_up', lift: 'pick_up',
        putdown: 'put_down', putting_down: 'put_down', place: 'put_down', drop: 'put_down', set_down: 'put_down',
        carrying: 'carry', giving: 'give', offer: 'give', offering: 'give', hand_over: 'give',
        pushing: 'push', pulling: 'pull', jumping: 'jump', hop: 'jump', leap: 'jump',
        clapping: 'clap', applaud: 'clap', crossed_arms: 'arms_crossed', fold_arms: 'arms_crossed',
        phone: 'use_phone', texting: 'use_phone', look_at_phone: 'use_phone', read: 'use_phone', reading: 'use_phone',
        looking_around: 'look_around', search: 'look_around', searching: 'look_around', look: 'look_around',
        bowing: 'bow', dancing: 'dance', throwing: 'throw', toss: 'throw',
        listening: 'listen', working: 'work', type: 'work', typing: 'work', write: 'work', writing: 'work', cook: 'work', cooking: 'work',
    };
    function poseOf(v) {
        const k = key(v);
        if (has(POSES, k)) return k;
        return has(POSE_ALIASES, k) ? POSE_ALIASES[k] : 'idle';
    }

    /* ── 4b. Word-synced lip movement ── */
    let speechTrack = null;
    let speechNow = 0;
    function setSpeech(track, now) {
        speechTrack = Array.isArray(track) && track.length ? track : null;
        speechNow = Number(now) || 0;
    }
    // [openness, width] for each letter group.
    function visemeOf(ch) {
        if (ch === 'a') return [1.0, 1.0];
        if (ch === 'e' || ch === 'i' || ch === 'y') return [0.55, 1.2];
        if (ch === 'o') return [0.8, 0.7];
        if (ch === 'u' || ch === 'w' || ch === 'q') return [0.45, 0.55];
        if (ch === 'm' || ch === 'b' || ch === 'p') return [0.0, 0.9];
        if (ch === 'f' || ch === 'v') return [0.15, 1.0];
        return [0.3, 0.95];
    }
    function speechAt(track, now) {
        if (!Array.isArray(track)) return null;
        for (let i = 0; i < track.length; i++) {
            const w = track[i];
            if (!Array.isArray(w)) continue;
            const s0 = Number(w[0]) || 0, s1 = Math.max(s0 + 0.05, Number(w[1]) || 0);
            if (now < s0) break;
            if (now > s1) continue;
            const letters = String(w[2] || '').toLowerCase().replace(/[^a-z]/g, '');
            const u = (now - s0) / (s1 - s0);
            const env = clamp(Math.min(u, 1 - u) * 8, 0, 1);
            if (!letters) {
                const syl = Math.max(1, Math.round((s1 - s0) / 0.18));
                return { open: env * (0.25 + 0.6 * Math.abs(Math.sin(u * Math.PI * syl))), width: 1 };
            }
            const pos = u * letters.length;
            const k = Math.min(letters.length - 1, Math.floor(pos));
            const cur = visemeOf(letters[k]);
            const nxt = visemeOf(letters[Math.min(letters.length - 1, k + 1)]);
            const f = pos - k;
            return { open: env * lerp(cur[0], nxt[0], f), width: lerp(cur[1], nxt[1], f) };
        }
        return { open: 0, width: 1 };
    }
    function lipSync(acting, t) {
        if (!acting.speaking) return null;
        if (acting.lips) return acting.lips;
        if (Array.isArray(acting.speech)) return speechAt(acting.speech, t);
        return speechTrack ? speechAt(speechTrack, speechNow) : null;
    }

    /* ── 5. 10 Broadcast-Grade Facial Expressions ── */
    const EXPRS = {
        neutral:    { eyeW: 1.0,  eyeH: 1.0,  pupilS: 1.0,  lidTop: 0.0,  lidBot: 0.0,  browY: 0,   browSlant:  0.0,  mouth: 'neutral', veins: false, sweat: false, blush: 0.20, dreadShadow: 0.0,  angerVein: false },
        happy:      { eyeW: 1.04, eyeH: 0.94, pupilS: 1.06, lidTop: 0.0,  lidBot: 0.16, browY: -7,  browSlant: -0.14, mouth: 'grin',    veins: false, sweat: false, blush: 0.42, dreadShadow: 0.0,  angerVein: false },
        laugh:      { eyeW: 1.06, eyeH: 0.48, pupilS: 0.0,  lidTop: 0.0,  lidBot: 0.0,  browY: -10, browSlant: -0.18, mouth: 'laugh',   veins: false, sweat: false, blush: 0.50, dreadShadow: 0.0,  angerVein: false, arcEyes: true },
        shock:      { eyeW: 1.24, eyeH: 1.28, pupilS: 0.26, lidTop: 0.0,  lidBot: 0.0,  browY: -16, browSlant: -0.22, mouth: 'shock',   veins: true,  sweat: true,  blush: 0.0,  dreadShadow: 0.22, angerVein: false },
        panic:      { eyeW: 1.30, eyeH: 1.34, pupilS: 0.20, lidTop: 0.0,  lidBot: 0.0,  browY: -18, browSlant:  0.26, mouth: 'scream',  veins: true,  sweat: true,  blush: 0.0,  dreadShadow: 0.48, angerVein: false },
        rage:       { eyeW: 1.12, eyeH: 0.98, pupilS: 0.34, lidTop: 0.28, lidBot: 0.12, browY:  9,  browSlant:  0.52, mouth: 'grit',    veins: true,  sweat: false, blush: 0.48, dreadShadow: 0.32, angerVein: true  },
        smug:       { eyeW: 1.0,  eyeH: 0.72, pupilS: 0.92, lidTop: 0.38, lidBot: 0.06, browY: -4,  browSlant: -0.22, mouth: 'smirk',   veins: false, sweat: false, blush: 0.18, dreadShadow: 0.0,  angerVein: false, asymBrow: true },
        sad:        { eyeW: 1.0,  eyeH: 0.96, pupilS: 1.08, lidTop: 0.18, lidBot: 0.10, browY: -8,  browSlant: -0.40, mouth: 'frown',   veins: false, sweat: false, blush: 0.22, dreadShadow: 0.08, angerVein: false },
        deadpan:    { eyeW: 1.0,  eyeH: 0.60, pupilS: 0.85, lidTop: 0.48, lidBot: 0.0,  browY:  2,  browSlant:  0.0,  mouth: 'flat',    veins: false, sweat: false, blush: 0.0,  dreadShadow: 0.0,  angerVein: false },
        determined: { eyeW: 1.04, eyeH: 0.82, pupilS: 0.88, lidTop: 0.22, lidBot: 0.10, browY:  5,  browSlant:  0.34, mouth: 'grit',    veins: false, sweat: false, blush: 0.12, dreadShadow: 0.08, angerVein: false },
        curious:    { eyeW: 1.06, eyeH: 1.08, pupilS: 1.10, lidTop: 0.0,  lidBot: 0.0,  browY: -8,  browSlant: -0.10, mouth: 'neutral', veins: false, sweat: false, blush: 0.18, dreadShadow: 0.0,  angerVein: false, asymBrow: true },
        worried:    { eyeW: 1.06, eyeH: 1.06, pupilS: 0.80, lidTop: 0.0,  lidBot: 0.06, browY: -8,  browSlant: -0.42, mouth: 'frown',   veins: false, sweat: true,  blush: 0.10, dreadShadow: 0.10, angerVein: false },
        surprised:  { eyeW: 1.12, eyeH: 1.16, pupilS: 0.7,  lidTop: 0.0,  lidBot: 0.0,  browY: -13, browSlant: -0.18, mouth: 'shock',   veins: false, sweat: false, blush: 0.12, dreadShadow: 0.0,  angerVein: false },
        scared:     { eyeW: 1.14, eyeH: 1.18, pupilS: 0.55, lidTop: 0.0,  lidBot: 0.0,  browY: -13, browSlant: -0.42, mouth: 'frown',   veins: false, sweat: true,  blush: 0.0,  dreadShadow: 0.14, angerVein: false },
        excited:    { eyeW: 1.1,  eyeH: 1.1,  pupilS: 1.15, lidTop: 0.0,  lidBot: 0.08, browY: -11, browSlant: -0.16, mouth: 'laugh',   veins: false, sweat: false, blush: 0.45, dreadShadow: 0.0,  angerVein: false },
        proud:      { eyeW: 1.0,  eyeH: 0.82, pupilS: 1.0,  lidTop: 0.2,  lidBot: 0.12, browY: -5,  browSlant:  0.06, mouth: 'grin',    veins: false, sweat: false, blush: 0.3,  dreadShadow: 0.0,  angerVein: false },
        angry:      { eyeW: 1.02, eyeH: 0.84, pupilS: 0.80, lidTop: 0.26, lidBot: 0.08, browY:  7,  browSlant:  0.50, mouth: 'frown',   veins: false, sweat: false, blush: 0.24, dreadShadow: 0.10, angerVein: false },
    };
    const EXPR_ALIASES = {
        calm: 'neutral', normal: 'neutral', idle: 'neutral', default: 'neutral', serious: 'deadpan',
        smile: 'happy', smiling: 'happy', joy: 'happy', joyful: 'happy', excited: 'happy', cheerful: 'happy',
        proud: 'smug', confident: 'smug', smirk: 'smug', sly: 'smug',
        laughing: 'laugh', amused: 'laugh',
        surprised: 'shock', surprise: 'shock', shocked: 'shock', amazed: 'shock', astonished: 'shock',
        scared: 'panic', terrified: 'panic', afraid: 'panic', fear: 'panic', frightened: 'panic', panicked: 'panic', horrified: 'panic',
        furious: 'rage', mad: 'angry', annoyed: 'angry', frustrated: 'angry', irritated: 'angry',
        crying: 'sad', upset: 'sad', disappointed: 'sad', sorrow: 'sad', grief: 'sad', lonely: 'sad',
        bored: 'deadpan', tired: 'deadpan', sleepy: 'deadpan', unimpressed: 'deadpan', blank: 'deadpan',
        focused: 'determined', brave: 'determined', resolute: 'determined', intense: 'determined',
        thinking: 'curious', thoughtful: 'curious', confused: 'curious', puzzled: 'curious', intrigued: 'curious', skeptical: 'curious',
        nervous: 'worried', anxious: 'worried', concerned: 'worried', uneasy: 'worried', worried_face: 'worried',
    };
    function exprOf(v) {
        const k = key(v);
        if (has(EXPRS, k)) return k;
        return has(EXPR_ALIASES, k) ? EXPR_ALIASES[k] : 'neutral';
    }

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
    const HAIR_STYLES = ['short_messy', 'spiky', 'pompadour', 'swept', 'bob', 'long_wavy', 'curly', 'bun', 'bun_bangs', 'ponytail', 'bald', 'afro', 'braids', 'long_straight'];
    const HAIR_ALIASES = {
        short: 'short_messy', messy: 'short_messy', buzz: 'short_messy', crew: 'short_messy', crew_cut: 'short_messy',
        long: 'long_straight', wavy: 'long_wavy', flowing: 'long_wavy',
        curls: 'curly', top_knot: 'bun', topknot: 'bun', buns: 'bun',
        pigtail: 'ponytail', pigtails: 'ponytail', braid: 'braids',
        side_part: 'swept', parted: 'swept', slicked: 'pompadour', slick: 'pompadour', quiff: 'pompadour',
        none: 'bald', shaved: 'bald', spikey: 'spiky',
    };
    function hairOf(v) {
        const k = key(v);
        if (HAIR_STYLES.includes(k)) return k;
        return has(HAIR_ALIASES, k) ? HAIR_ALIASES[k] : 'short_messy';
    }

    function drawHairBack(g, style, hair, hairDark, ink, inkW, hatted = false) {
        g.save();
        g.fillStyle = hairDark;
        g.strokeStyle = ink;
        g.lineWidth = inkW;
        g.lineCap = 'round';
        g.lineJoin = 'round';

        if (style === 'bun_bangs' || style === 'bun') {
            // High messy cartoon bun on top-right + back volume (inspired by modern-expressive-cartoon!)
            if (!hatted) {
            g.fillStyle = hair;
            g.beginPath();
            g.arc(30, -112, 26, 0, Math.PI * 2);
            g.fill();
            // Cel shadow on lower half of bun
            g.fillStyle = hairDark;
            g.beginPath();
            g.arc(32, -107, 20, 0.1, Math.PI * 1.1);
            g.fill();
            g.beginPath();
            g.arc(30, -112, 26, 0, Math.PI * 2);
            g.stroke();
            }
            // Back hair base behind ears
            g.fillStyle = hairDark;
            g.beginPath();
            g.moveTo(-60, -80);
            g.bezierCurveTo(-66, -40, -60, -4, -44, 8);
            g.lineTo(44, 8);
            g.bezierCurveTo(60, -4, 66, -40, 60, -80);
            g.bezierCurveTo(61, -132, -61, -132, -60, -80);
            g.closePath();
            g.fill();
            g.stroke();
        } else if (style === 'long_wavy') {
            g.beginPath();
            g.moveTo(-60, -80);
            g.bezierCurveTo(-76, -20, -74, 36, -60, 66);
            g.quadraticCurveTo(-30, 56, 0, 66);
            g.quadraticCurveTo(30, 56, 60, 66);
            g.bezierCurveTo(74, 36, 76, -20, 60, -80);
            g.bezierCurveTo(61, -132, -61, -132, -60, -80);
            g.closePath();
            g.fill();
            g.stroke();
        } else if (style === 'bob') {
            g.beginPath();
            g.moveTo(-60, -80);
            g.bezierCurveTo(-72, -30, -70, 12, -52, 22);
            g.lineTo(52, 22);
            g.bezierCurveTo(70, 12, 72, -30, 60, -80);
            g.bezierCurveTo(61, -132, -61, -132, -60, -80);
            g.closePath();
            g.fill();
            g.stroke();
        } else if (style === 'curly') {
            g.fillStyle = hair;
            const puffs = [[-52, -80, 22], [-58, -52, 20], [-54, -24, 18], [52, -80, 22], [58, -52, 20], [54, -24, 18], [0, -104, 26], [-30, -98, 24], [30, -98, 24]];
            for (const [px, py, pr] of puffs) {
                if (hatted && py < -70) continue;
                g.beginPath();
                g.arc(px, py, pr, 0, Math.PI * 2);
                g.fill();
                g.stroke();
            }
        } else if (style === 'long_straight') {
            g.beginPath();
            g.moveTo(-60, -80);
            g.quadraticCurveTo(-66, 0, -66, 80);
            g.quadraticCurveTo(0, 92, 66, 80);
            g.quadraticCurveTo(66, 0, 60, -80);
            g.bezierCurveTo(61, -132, -61, -132, -60, -80);
            g.closePath(); g.fill(); g.stroke();
        } else if (style === 'afro') {
            g.fillStyle = hair;
            const n = 14;
            for (let i = 0; i < n; i++) {
                const a = (i / n) * Math.PI * 2;
                const px = Math.cos(a) * 60, py = -76 + Math.sin(a) * 50;
                if (hatted && py < -80) continue;
                g.beginPath(); g.arc(px, py, 30, 0, Math.PI * 2); g.fill(); g.stroke();
            }
            g.beginPath(); g.ellipse(0, -76, 64, 54, 0, 0, Math.PI * 2); g.fill();
        } else if (style === 'braids') {
            // Back of the head, then two woven braids hanging from behind the ears.
            g.beginPath();
            g.moveTo(-60, -80);
            g.bezierCurveTo(-66, -50, -62, -30, -50, -20);
            g.lineTo(50, -20);
            g.bezierCurveTo(62, -30, 66, -50, 60, -80);
            g.bezierCurveTo(61, -132, -61, -132, -60, -80);
            g.closePath(); g.fill(); g.stroke();
            g.fillStyle = hair;
            for (const side of [-1, 1]) {
                const bx = side * 50;
                g.beginPath();
                g.moveTo(bx - 12, -30);
                g.quadraticCurveTo(bx - 14 + side * 4, 20, bx - 6 + side * 8, 62);
                g.lineTo(bx + 6 + side * 8, 62);
                g.quadraticCurveTo(bx + 14 + side * 4, 20, bx + 12, -30);
                g.closePath(); g.fill(); g.stroke();
                g.strokeStyle = hairDark; g.lineWidth = inkW * 0.55;
                g.beginPath();
                for (let i = 0; i < 5; i++) {
                    const yy = -14 + i * 15, xx = bx + side * (i + 1) * 1.4;
                    g.moveTo(xx - 9, yy - 5); g.lineTo(xx, yy + 3); g.lineTo(xx + 9, yy - 5);
                }
                g.stroke();
                g.strokeStyle = ink; g.lineWidth = inkW;
                g.beginPath(); g.moveTo(bx + side * 8 - 7, 62); g.quadraticCurveTo(bx + side * 8, 84, bx + side * 8 + 7, 62); g.closePath(); g.fill(); g.stroke();
            }
        } else if (style === 'ponytail') {
            g.scale(-1, 1);
            g.fillStyle = hair;
            g.beginPath();
            g.moveTo(36, -100);
            g.bezierCurveTo(100, -112, 100, -30, 80, 28);
            g.bezierCurveTo(74, 42, 64, 38, 64, 24);
            g.bezierCurveTo(72, -20, 64, -60, 36, -70);
            g.closePath();
            g.fill();
            g.stroke();
            g.fillStyle = hairDark;
            g.beginPath();
            g.ellipse(56, -94, 9, 12, 0.5, 0, Math.PI * 2);
            g.fill();
            g.stroke();
        } else if (style === 'spiky' && !hatted) {
            g.fillStyle = hair;
            g.beginPath();
            g.moveTo(-58, -70);
            g.lineTo(-72, -92);
            g.lineTo(-52, -96);
            g.lineTo(-56, -124);
            g.lineTo(-26, -110);
            g.lineTo(0, -136);
            g.lineTo(24, -110);
            g.lineTo(56, -124);
            g.lineTo(52, -96);
            g.lineTo(72, -92);
            g.lineTo(58, -70);
            g.closePath();
            g.fill();
            g.stroke();
        }
        g.restore();
    }

    function drawHairFront(g, style, hair, hairDark, hairLight, ink, inkW, hatted = false) {
        g.save();
        g.fillStyle = hair;
        g.strokeStyle = ink;
        g.lineWidth = inkW;
        g.lineCap = 'round';
        g.lineJoin = 'round';
        // The cap follows the skull (temples at ±58, -82; crown at -113.5) with a little volume.
        const cap = (lift = 0, side = 0) => {
            g.beginPath();
            g.moveTo(-60 - side, -78);
            g.bezierCurveTo(-61 - side, -132 - lift, 61 + side, -132 - lift, 60 + side, -78);
        };
        const part = (x0, y0, x1, y1) => {
            g.strokeStyle = hairDark;
            g.lineWidth = inkW * 0.5;
            g.beginPath(); g.moveTo(x0, y0); g.quadraticCurveTo((x0 + x1) / 2 - 2, (y0 + y1) / 2, x1, y1); g.stroke();
        };

        if (style === 'bun_bangs' || style === 'bob' || style === 'long_wavy' || style === 'long_straight') {
            cap();
            g.quadraticCurveTo(62, -46, 56, -28);
            g.quadraticCurveTo(52, -52, 50, -86);
            for (let i = 0; i < 5; i++) {
                const x = 50 - i * 20;
                g.quadraticCurveTo(x - 4, -100, x - 10, -100);
                g.lineTo(x - 20, -88);
            }
            g.quadraticCurveTo(-52, -52, -56, -28);
            g.quadraticCurveTo(-62, -46, -60, -78);
            g.closePath(); g.fill(); g.stroke();
        } else if (style === 'bun' || style === 'ponytail' || style === 'braids') {
            cap();
            g.quadraticCurveTo(56, -86, 50, -92);
            g.quadraticCurveTo(26, -104, 0, -100);
            g.quadraticCurveTo(-26, -104, -50, -92);
            g.quadraticCurveTo(-56, -86, -60, -78);
            g.closePath(); g.fill(); g.stroke();
            part(0, -100, 6, -116);
        } else if (style === 'swept') {
            cap(4);
            g.quadraticCurveTo(56, -88, 44, -90);
            g.quadraticCurveTo(10, -88, -22, -104);
            g.quadraticCurveTo(-44, -98, -54, -86);
            g.closePath(); g.fill(); g.stroke();
            part(-22, -104, -12, -118);
        } else if (style === 'spiky') {
            cap();
            g.lineTo(48, -82);
            g.lineTo(36, -98);
            g.lineTo(16, -86);
            g.lineTo(0, -100);
            g.lineTo(-18, -86);
            g.lineTo(-36, -98);
            g.lineTo(-48, -82);
            g.closePath(); g.fill(); g.stroke();
        } else if (style === 'pompadour') {
            g.beginPath();
            g.moveTo(-60, -78);
            g.bezierCurveTo(-66, -124, -30, -146, 14, -140);
            g.bezierCurveTo(58, -134, 70, -108, 60, -78);
            g.quadraticCurveTo(26, -98, -16, -94);
            g.quadraticCurveTo(-44, -90, -60, -78);
            g.closePath(); g.fill(); g.stroke();
        } else if (style === 'curly' || style === 'afro') {
            cap(2);
            g.quadraticCurveTo(30, -100, 0, -98);
            g.quadraticCurveTo(-30, -100, -60, -78);
            g.closePath(); g.fill(); g.stroke();
            for (const [px, py, pr] of [[-42, -98, 14], [-22, -106, 15], [0, -109, 15], [22, -106, 15], [42, -98, 14]]) {
                g.beginPath(); g.arc(px, py, pr, 0, Math.PI * 2); g.fill(); g.stroke();
            }
            g.beginPath(); g.ellipse(0, -106, 44, 8, 0, 0, Math.PI * 2); g.fill();
        } else {
            cap();
            g.quadraticCurveTo(44, -98, 24, -90);
            g.quadraticCurveTo(8, -100, -12, -90);
            g.quadraticCurveTo(-34, -100, -50, -88);
            g.closePath(); g.fill(); g.stroke();
        }

        g.strokeStyle = rgbaHex(hairLight, 0.5);
        g.lineWidth = 4.5;
        g.beginPath();
        g.moveTo(-28, -107);
        g.quadraticCurveTo(0, -115, 26, -107);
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

        const num = (v, fb, lo, hi) => clamp(numOr(v, fb), lo, hi);
        const glassesRaw = d.glasses ?? s.glasses ?? 'none';
        const glasses = glassesRaw === true ? 'square' : (glassesRaw ? key(glassesRaw) : 'none');
        const hat = key(d.hat || s.hat || 'none');
        const rs = key(d.renderStyle || s.renderStyle || base.renderStyle);
        return {
            headWidth: num(d.headWidth, base.headWidth, 0.76, 1.24),
            headHeight: num(d.headHeight, base.headHeight, 0.84, 1.26),
            jawWidth: num(d.jawWidth, base.jawWidth, 0.28, 1.08),
            cheekFullness: num(d.cheekFullness, base.cheekFullness, 0.65, 1.30),
            chinRoundness: num(d.chinRoundness, base.chinRoundness, 0.0, 1.0),
            eyeShape: key(d.eyeShape || base.eyeShape),
            eyeScaleX: num(d.eyeScaleX ?? d.eyeSize, base.eyeScaleX, 0.55, 1.38),
            eyeScaleY: num(d.eyeScaleY ?? d.eyeSize, base.eyeScaleY, 0.45, 1.38),
            eyeTilt: num(d.eyeTilt, base.eyeTilt, -0.24, 0.24),
            eyeSpacing: num(d.eyeSpacing, base.eyeSpacing, 0.78, 1.24),
            noseShape: key(d.noseShape || d.noseStyle || base.noseShape),
            browWeight: num(d.browWeight, base.browWeight, 0.45, 2.0),
            mouthWidth: num(d.mouthWidth, 1, 0.75, 1.25),
            earScale: num(d.earScale, 1, 0.75, 1.3),
            wrinkles: num(d.wrinkles ?? s.wrinkles, 0, 0, 1),
            mustache: key(d.mustache || s.mustache || 'none'),
            beard: key(d.beard || s.beard || 'none'),
            glasses,
            glassesColor: d.glassesColor || s.glassesColor || '',
            hat: HATS.includes(hat) ? hat : 'none',
            hatColor: d.hatColor || s.hatColor || (hat === 'crown' ? '#facc15' : '#ffffff'),
            freckles: Boolean(d.freckles ?? s.freckles),
            renderStyle: has(RENDER_STYLES, rs) ? rs : (has(RENDER_ALIASES, rs) ? RENDER_ALIASES[rs] : 'cel_ink'),
        };
    }

    const HATS = ['toque', 'beanie', 'fedora', 'cap', 'crown', 'hood', 'helmet', 'wizard'];
    // ink: outline multiplier, tint/tintAmt: colour wash, rim: edge light
    const RENDER_STYLES = {
        cel_ink:        { ink: 1.0,  max: 99 },
        anime_crisp:    { ink: 0.85, max: 99 },
        editorial_flat: { ink: 0.42, max: 2.2 },
        painterly_soft: { ink: 0.68, max: 3.4, soft: true },
        noir:           { ink: 0.70, max: 3.6, tint: '#141210', tintAmt: 0.62, rim: '#F5DEB3' },
        paper:          { ink: 0.40, max: 2.0, tint: '#F3E6CC', tintAmt: 0.12 },
        sketch:         { ink: 0.62, max: 3.2, tint: '#FFFFFF', tintAmt: 0.38 },
        blueprint:      { ink: 0.55, max: 2.8, tint: '#0F335E', tintAmt: 0.72, line: '#BAE6FD' },
        silhouette:     { ink: 0.45, max: 2.4, tint: '#130B1D', tintAmt: 0.80, rim: '#F4C078' },
        glow:           { ink: 0.50, max: 2.6, rim: '#E0F2FE' },
    };
    const RENDER_ALIASES = {
        storybook: 'painterly_soft', painterly: 'painterly_soft', soft: 'painterly_soft',
        flat: 'editorial_flat', editorial: 'editorial_flat', minimal: 'editorial_flat',
        anime: 'anime_crisp', comic: 'cel_ink', cartoon: 'cel_ink',
        paper_cutout: 'paper', whiteboard: 'sketch', ink: 'sketch', blueprint_schematic: 'blueprint',
        noir_documentary: 'noir', storybook_myth: 'silhouette', tech_glass: 'glow', cosmos: 'glow',
    };
    function styleInkW(spec, rs) {
        const baseInkW = Number(spec.inkWidth) || 5.2;
        const st = RENDER_STYLES[rs] || RENDER_STYLES.cel_ink;
        return Math.min(st.max, baseInkW * st.ink);
    }
    function tintSpec(spec) {
        const dna = resolveFaceDNA(spec);
        const st = RENDER_STYLES[dna.renderStyle];
        if (!st.tint && !st.line && !st.rim) return spec;
        const out = Object.assign({}, spec);
        const defaults = { skin: '#f4c29f', hair: '#2f4b7c', iris: '#3b7dd8', shirt: spec.topColor || '#3b82f6', accent: '#facc15', pants: spec.bottomColor || '#2d3748', shoe: '#dc2626' };
        if (st.tint) {
            for (const k of Object.keys(defaults)) {
                const amt = (k === 'skin' && st.tintAmt > 0.5 && dna.renderStyle === 'noir') ? st.tintAmt * 0.7 : st.tintAmt;
                out[k] = mixHex(spec[k] || defaults[k], st.tint, amt);
            }
            if (spec.skinShade) out.skinShade = mixHex(spec.skinShade, st.tint, st.tintAmt);
            out.dna = Object.assign({}, spec.dna || {}, { hatColor: mixHex(dna.hatColor, st.tint, st.tintAmt) });
        }
        if (st.line) out.ink = st.line;
        if (st.rim) out.rim = spec.rim || st.rim;
        return out;
    }

    // Hair art is authored for a default skull; fit it to this skull's width and crown.
    function withHairFit(g, dna, fn) {
        const templeY = -82 * dna.headHeight;
        g.save();
        g.translate(0, templeY);
        g.scale(dna.headWidth, dna.headHeight);
        g.translate(0, 82);
        fn();
        g.restore();
    }

    function headInk(spec, dna, ink) {
        const skin = spec.skin || '#f4c29f';
        const st = RENDER_STYLES[dna.renderStyle];
        return { inkW: styleInkW(spec, dna.renderStyle), lineInk: st.soft ? shadeHex(skin, -0.52) : ink };
    }

    function drawHeadBack(g, spec, ink) {
        const dna = resolveFaceDNA(spec);
        const hairStyle = hairOf(spec.hairStyle);
        if (hairStyle === 'bald') return;
        const hair = spec.hair || '#2f4b7c';
        const { inkW, lineInk } = headInk(spec, dna, ink);
        const hatted = dna.hat !== 'none' && dna.hat !== 'crown';
        withHairFit(g, dna, () => drawHairBack(g, hairStyle, hair, shadeHex(hair, -0.26), lineInk, inkW, hatted));
    }

    function drawHead(g, spec, acting, ink) {
        const dna = resolveFaceDNA(spec);
        const hairStyle = hairOf(spec.hairStyle);
        const hatted = dna.hat !== 'none' && dna.hat !== 'crown';
        const skin = spec.skin || '#f4c29f';
        const skinShade = spec.skinShade || shadeHex(skin, -0.18);
        const hair = spec.hair || '#2f4b7c';
        const hairDark = shadeHex(hair, -0.26);
        const hairLight = shadeHex(hair, 0.34);
        const irisColor = spec.iris || '#3b7dd8';
        const { inkW, lineInk } = headInk(spec, dna, ink);

        const exprKey = exprOf(acting.expr);
        let ex = EXPRS[exprKey];
        if (acting._exprFrom && acting._exprMix < 1) {
            const from = EXPRS[exprOf(acting._exprFrom)], m = clamp(acting._exprMix, 0, 1);
            const mixed = Object.assign({}, m < 0.5 ? from : ex);
            for (const k of Object.keys(ex)) if (typeof ex[k] === 'number') mixed[k] = lerp(from[k], ex[k], m);
            ex = mixed;
        }
        const turn = clamp(Number(acting.turn) || 0, -1, 1);
        const t = Number(acting.t) || 0;
        const eyeScale = clamp(numOr(acting.eyeScale, 1), 0.6, 1.4);
        const pupilScale = clamp(numOr(acting.pupilScale, 1), 0.2, 1.6);
        let blink = Number.isFinite(acting.blink) ? clamp(acting.blink, 0, 1) : 0;
        if (!Number.isFinite(acting.blink) && t > 0 && !ex.arcEyes && exprKey !== 'shock' && exprKey !== 'panic') {
            const phase = (t + (Number(acting._seed) || 0)) % 3.2;
            if (phase > 2.95 && phase < 3.09) {
                blink = Math.sin(((phase - 2.95) / 0.14) * Math.PI);
            }
        }
        const lookX = clamp(Number(acting.lookX) || 0, -1, 1);
        const lookY = clamp(Number(acting.lookY) || 0, -1, 1);
        const browTilt = clamp(numOr(acting.browTilt, 0), -0.6, 0.6);
        const lips = lipSync(acting, t);
        const speakWave = lips ? lips.open : acting.speaking
            ? clamp(0.18 + Math.abs(Math.sin(t * 11.5) * 0.48 + Math.sin(t * 23.0) * 0.24), 0, 0.88)
            : 0;
        const mouthOpen = clamp(Math.max(Number(acting.mouthOpen) || 0, speakWave), 0, 1);
        const jawDrop = clamp(Number(acting.jawDrop) || 0, 0, 1);
        const jawStretch = (ex.mouth === 'scream' ? 22 : ex.mouth === 'shock' ? 14 : 0) + jawDrop * 22
            + (lips ? mouthOpen * 8 : (mouthOpen > 0.58 ? 8 : 0));

        // Parametric skull geometry & computed anatomical anchors
        const hw = 58 * dna.headWidth;
        const topY = -124 * dna.headHeight;
        const templeY = -82 * dna.headHeight;
        const cheekX = hw * dna.cheekFullness;
        const jawX = hw * dna.jawWidth;
        const chinY = 16 * dna.headHeight + jawStretch;
        const chinFlatX = jawX * 0.55 * dna.chinRoundness;
        const earX = lerp(hw, cheekX, 0.6) + 1;
        const crownY = templeY + (topY - templeY) * 0.75;

        g.save();
        g.lineCap = 'round';
        g.lineJoin = 'round';

        // 1. Back hair is drawn behind the torso by drawCharacter.
        if (dna.hat === 'hood') {
            g.fillStyle = shadeHex(dna.hatColor, -0.25);
            g.strokeStyle = lineInk;
            g.lineWidth = inkW;
            g.beginPath();
            g.ellipse(0, (crownY + chinY) * 0.5, hw + 16, (chinY - crownY) * 0.5 + 14, 0, 0, Math.PI * 2);
            g.fill(); g.stroke();
        }

        // 2. Sculpted Ears anchored cleanly to skull width
        const earRx = (dna.renderStyle === 'editorial_flat' ? 10 : 12.5) * dna.earScale;
        const earRy = (dna.renderStyle === 'editorial_flat' ? 15 : 18) * dna.earScale;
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
            g.moveTo(hw * 0.56 + 12, -30);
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

        // Three-quarter turn: features slide toward the facing side.
        const turnX = turn * hw * 0.16, turnS = 1 - Math.abs(turn) * 0.1;
        g.save(); g.translate(turnX, 0); g.scale(turnS, 1);
        // 4. Parametric Eyes (driven by dna.eyeShape + eyeScaleX/Y + eyeTilt + eyeSpacing)
        const eyeY = -54 * lerp(1, dna.headHeight, 0.5);
        const faceHalf = Math.min(hw, cheekX) * 0.90;
        const baseRx = dna.eyeShape === 'minimal_dot' ? 8.5 : dna.eyeShape === 'wide_oval' ? 16 : 21;
        const baseRy = dna.eyeShape === 'minimal_dot' ? 10.5 : dna.eyeShape === 'narrow' ? 13 : 20;
        const rawRx = baseRx * dna.eyeScaleX * ex.eyeW * eyeScale;
        const rawRy = baseRy * dna.eyeScaleY * ex.eyeH * eyeScale;
        const eyeOffset = clamp(23.5 * dna.eyeSpacing * dna.headWidth, 16, faceHalf * 0.58);
        const rx = Math.min(rawRx, eyeOffset - 3.5, faceHalf - eyeOffset);
        const fit = rx / Math.max(1, rawRx);
        const openRy = Math.min(rawRy * lerp(1, fit, 0.6), 24);
        const ry = Math.max(2.5, openRy * (1 - blink * 0.92));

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
                g.scale(side, 1);
                g.fillStyle = '#ffffff';
                g.beginPath();
                g.moveTo(-rx, 2);
                g.quadraticCurveTo(0, -ry * 1.25, rx, -2);
                g.quadraticCurveTo(0, ry * 1.05, -rx, 2);
                g.closePath();
                g.fill();

                // Tall glossy anime iris
                const ix = side * lookX * rx * 0.25;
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
                g.moveTo(ix + irW * 0.30 + Math.max(1.6, irW * 0.16), iy + irH * 0.30);
                g.arc(ix + irW * 0.30, iy + irH * 0.30, Math.max(1.6, irW * 0.16), 0, Math.PI * 2);
                g.fill();

                // Bold sweeping anime upper lash arch
                g.strokeStyle = ink;
                g.lineWidth = inkW * 1.15;
                g.beginPath();
                g.moveTo(-rx - 2, 2);
                g.quadraticCurveTo(0, -ry * 1.32, rx + 4, -4);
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
                g.moveTo(exX - rx, eyeY - ry * (side < 0 ? 0.75 : 0.45));
                g.lineTo(exX + rx, eyeY - ry * (side < 0 ? 0.45 : 0.75));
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
                g.moveTo(exX - rx, eyeY - ry * (side < 0 ? 0.75 : 0.45));
                g.lineTo(exX + rx, eyeY - ry * (side < 0 ? 0.45 : 0.75));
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

                const px = exX + lookX * rx * 0.28;
                const py = eyeY + lookY * ry * 0.22;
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
                    g.moveTo(px + ir * 0.26 + Math.max(1.4, ir * 0.14), py + ir * 0.28);
                    g.arc(px + ir * 0.26, py + ir * 0.28, Math.max(1.4, ir * 0.14), 0, Math.PI * 2);
                    g.fill();
                }

                const lidA = Math.asin(clamp(ex.lidTop * 2 - 1, -1, 1));
                const lidY = eyeY + ry * Math.sin(lidA);
                const lidX = rx * Math.cos(lidA);
                if (ex.lidTop > 0.02) {
                    g.fillStyle = skin;
                    g.beginPath();
                    g.ellipse(exX, eyeY, rx + 0.8, ry + 0.8, 0, Math.PI - lidA, Math.PI * 2 + lidA);
                    g.closePath();
                    g.fill();
                }

                g.strokeStyle = ink;
                g.lineWidth = inkW * 0.76;
                g.beginPath();
                g.ellipse(exX, eyeY, rx, ry, 0, 0, Math.PI * 2);
                g.stroke();

                if (ex.lidTop > 0.02) {
                    g.lineWidth = inkW * 0.85;
                    g.beginPath();
                    g.moveTo(exX - lidX, lidY);
                    g.lineTo(exX + lidX, lidY);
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
                    g.lineTo(exX + side * Math.min(rx + 7, hw - eyeOffset), eyeY - 9);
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
            const grx = Math.min(Math.max(17, rx + 4), eyeOffset - 2.5);
            const gry = Math.min(Math.max(15, openRy + 4), 26);
            for (const side of [-1, 1]) {
                g.fillStyle = 'rgba(255,255,255,0.14)';
                g.beginPath();
                if (dna.glasses === 'round') {
                    g.ellipse(side * eyeOffset, eyeY, grx, Math.min(gry, grx * 1.1), 0, 0, Math.PI * 2);
                } else {
                    g.roundRect(side * eyeOffset - grx, eyeY - gry, grx * 2, gry * 2, 9);
                }
                g.fill();
                g.stroke();
            }
            g.beginPath();
            g.moveTo(-(eyeOffset - grx), eyeY - 2);
            g.quadraticCurveTo(0, eyeY - 6, eyeOffset - grx, eyeY - 2);
            g.moveTo(-(eyeOffset + grx), eyeY - 3); g.lineTo(-earX, -50);
            g.moveTo(eyeOffset + grx, eyeY - 3); g.lineTo(earX, -50);
            g.stroke();
            g.restore();
        }

        // 5. Parametric Sculpted Nose (driven by dna.noseShape)
        g.save();
        const noseShift = clamp((eyeY + openRy) + 34, -3, 5);
        g.translate(turn * 3, noseShift);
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
        const mY = -10 + noseShift * 0.5 + jawStretch * 0.25;
        const mOpen = clamp(mouthOpen + jawDrop * 0.85, 0, 1);
        const mouthHalf = Math.max(16, lerp(jawX, cheekX, 0.45) * 0.72);
        const mouthRoom = Math.max(10, chinY - mY - 7);
        const fitW = (w) => Math.min(w, mouthHalf);
        const fitH = (h) => Math.min(h, mouthRoom);
        g.save();
        g.translate(0, mY); g.scale(dna.mouthWidth, 1); g.translate(0, -mY);
        g.strokeStyle = ink;
        g.lineWidth = inkW * 0.75;
        const closedMouth = ex.mouth === 'frown' || ex.mouth === 'smirk' || ex.mouth === 'flat';
        const talking = closedMouth && mOpen > 0.14;

        const lipTalk = lips && mOpen > 0.08 && ex.mouth !== 'scream' && ex.mouth !== 'shock';
        if (lipTalk) {
            const smile = ex.mouth === 'grin' || ex.mouth === 'laugh';
            const mw = fitW((smile ? 22 : 17) * lips.width);
            const mh = Math.min(3 + mOpen * 15, mouthRoom - 2);
            const cy = mY + 2;
            g.fillStyle = '#3a0e1a';
            g.beginPath();
            g.ellipse(0, cy, mw, mh, 0, 0, Math.PI * 2);
            g.fill();
            if (mh > 6) {
                g.fillStyle = '#ffffff';
                g.beginPath();
                g.ellipse(0, cy - mh * 0.55, mw * 0.6, mh * 0.25, 0, 0, Math.PI * 2);
                g.fill();
                g.fillStyle = '#e85a68';
                g.beginPath();
                g.ellipse(0, cy + mh * 0.5, mw * 0.5, mh * 0.3, 0, 0, Math.PI * 2);
                g.fill();
            }
            g.beginPath();
            g.ellipse(0, cy, mw, mh, 0, 0, Math.PI * 2);
            g.stroke();
        } else if (ex.mouth === 'scream' || ex.mouth === 'shock' || (mOpen > 0.58 && ex.mouth !== 'laugh' && ex.mouth !== 'grin' && !closedMouth)) {
            const mw = fitW(ex.mouth === 'scream' ? 34 : 26);
            const mh = fitH((ex.mouth === 'scream' ? 32 : 24) + mOpen * 12 + jawDrop * 10);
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

        } else if (ex.mouth === 'grin' || ex.mouth === 'laugh') {
            const mw = fitW(ex.mouth === 'laugh' ? 30 : 25);
            const mh = Math.min((ex.mouth === 'laugh' ? 24 : 16) + mOpen * 10, mouthRoom / 0.75);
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
            g.ellipse(0, mY + mh * 0.52, mw * 0.36, mh * 0.16, 0, 0, Math.PI * 2);
            g.fill();
            // Bold outline
            g.beginPath();
            g.moveTo(-mw, mY - 4);
            g.quadraticCurveTo(0, mY + 2, mw, mY - 4);
            g.bezierCurveTo(mw * 0.85, mY + mh, -mw * 0.85, mY + mh, -mw, mY - 4);
            g.closePath();
            g.stroke();
        } else if (ex.mouth === 'grit') {
            const mw = fitW(26);
            const mh = fitH(14 + mOpen * 6);
            g.fillStyle = '#ffffff';
            g.beginPath();
            g.roundRect(-mw, mY - 6, mw * 2, mh, 6);
            g.fill();
            g.stroke();
            g.lineWidth = 2.2;
            for (const tx of [-mw * 0.5, 0, mw * 0.5]) {
                g.beginPath();
                g.moveTo(tx, mY - 6);
                g.lineTo(tx, mY - 6 + mh);
                g.stroke();
            }
            g.beginPath();
            g.moveTo(-mw, mY - 6 + mh * 0.5);
            g.lineTo(mw, mY - 6 + mh * 0.5);
            g.stroke();
        } else if (ex.mouth === 'frown' && !talking) {
            g.beginPath();
            g.moveTo(-20, mY + 8);
            g.bezierCurveTo(-10, mY - 6, 10, mY - 6, 20, mY + 8);
            g.stroke();
        } else if (ex.mouth === 'smirk' && !talking) {
            g.beginPath();
            g.moveTo(-16, mY + 2);
            g.quadraticCurveTo(6, mY + 4, 24, mY - 8);
            g.stroke();
        } else if (ex.mouth === 'flat' && !talking) {
            g.beginPath();
            g.moveTo(-18, mY);
            g.lineTo(18, mY);
            g.stroke();
        } else {
            // Neutral / talking mouth
            if (mOpen > 0.14) {
                const mw = fitW(14 + mOpen * 8);
                const mh = Math.min(5 + mOpen * 12, mouthRoom - 2);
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
            const my = mY - 11;
            g.scale(Math.min(1, hw / 58), 1);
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

        g.restore();
        // 7. Front Hair Bangs & Specular Shine
        if (hairStyle !== 'bald' && dna.hat !== 'hood' && dna.hat !== 'helmet') {
            const frontStyle = hatted && (hairStyle === 'pompadour' || hairStyle === 'curly' || hairStyle === 'afro' || hairStyle === 'spiky') ? 'short_messy' : hairStyle;
            withHairFit(g, dna, () => {
                if (hatted) { g.translate(0, -80); g.scale(0.98, 0.8); g.translate(0, 80); }
                drawHairFront(g, frontStyle, hair, hairDark, hairLight, lineInk, inkW, hatted);
            });
        }

        // 7b. Mathematically Grounded Hats (seated flush on the skull crown — ZERO floating hats!)
        const scalpY = crownY + 15;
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
            } else if (dna.hat === 'hood') {
                g.fillStyle = hCol;
                g.beginPath();
                g.moveTo(-hw - 16, chinY + 4);
                g.bezierCurveTo(-hw - 30, crownY - 48, hw + 30, crownY - 48, hw + 16, chinY + 4);
                g.lineTo(hw + 2, chinY);
                g.bezierCurveTo(hw + 12, crownY - 6, -hw - 12, crownY - 6, -hw - 2, chinY);
                g.closePath();
                g.fill(); g.stroke();
            } else if (dna.hat === 'helmet') {
                g.fillStyle = hCol;
                g.beginPath();
                g.moveTo(-hw - 6, -40);
                g.bezierCurveTo(-hw - 12, crownY - 52, hw + 12, crownY - 52, hw + 6, -40);
                g.lineTo(hw - 6, -40);
                g.lineTo(hw - 8, templeY + 2);
                g.quadraticCurveTo(0, templeY - 8, -hw + 8, templeY + 2);
                g.lineTo(-hw + 6, -40);
                g.closePath();
                g.fill(); g.stroke();
                g.fillStyle = hDark;
                g.fillRect(-4, crownY - 14, 8, templeY - crownY + 10);
            } else if (dna.hat === 'wizard') {
                g.fillStyle = hCol;
                g.beginPath();
                g.moveTo(-hw * 0.85, scalpY + 2);
                g.quadraticCurveTo(-hw * 0.3, scalpY - 70, hw * 0.45, scalpY - 110);
                g.quadraticCurveTo(hw * 0.4, scalpY - 50, hw * 0.85, scalpY + 2);
                g.closePath();
                g.fill(); g.stroke();
                g.fillStyle = hDark;
                g.beginPath();
                g.ellipse(0, scalpY + 4, hw * 1.35, 14, 0, 0, Math.PI * 2);
                g.fill(); g.stroke();
            } else if (dna.hat === 'crown') {
                g.fillStyle = dna.hatColor;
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
        const baseBrowY = Math.max(templeY - 6, eyeY - openRy - 8 + ex.browY * 0.65);
        const browColor = dna.wrinkles > 0.35 ? hair : ink;
        g.save(); g.translate(turnX, 0); g.scale(turnS, 1);
        for (const side of [-1, 1]) {
            const asym = ex.asymBrow && side === 1 ? -7 : 0;
            const slant = (ex.browSlant + browTilt) * 15;
            const browHalf = clamp(rx * 0.85, 11, 18);
            const bx0 = side * Math.max(5, eyeOffset - browHalf);
            const bx1 = side * Math.min(hw - 6, eyeOffset + browHalf);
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

        g.restore();
        // 8b. Optional custom head overlay hook with computed anatomical anchors
        if (typeof spec.drawOverlay === 'function') {
            const anchors = {
                scalpTop: [0, scalpY],
                crown: [0, crownY],
                headWidth: hw * 2,
                earL: [-earX, -48],
                earR: [earX, -48],
                eyeL: [-eyeOffset, eyeY],
                eyeR: [eyeOffset, eyeY],
                noseBase: [0, -32 + noseShift],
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
            g.translate(hw - 56, dropSlide);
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
            g.translate(-hw * 0.7, templeY - 8);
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
    const OUTFITS = ['tshirt', 'apron', 'jacket', 'suit', 'hoodie', 'dress', 'robe', 'cloak', 'coat', 'lab_coat', 'uniform', 'armor', 'overalls', 'sweater'];
    const OUTFIT_ALIASES = {
        shirt: 'tshirt', t_shirt: 'tshirt', tee: 'tshirt', sweatshirt: 'hoodie',
        gown: 'dress', skirt: 'dress', tunic: 'robe', kimono: 'robe', cape: 'cloak', mantle: 'cloak',
        trench: 'coat', trench_coat: 'coat', overcoat: 'coat', blazer: 'suit', labcoat: 'lab_coat',
        scrubs: 'uniform', armour: 'armor', knight: 'armor',
    };
    function outfitOf(v) {
        const k = key(v);
        if (OUTFITS.includes(k)) return k;
        return has(OUTFIT_ALIASES, k) ? OUTFIT_ALIASES[k] : 'tshirt';
    }
    const LONG_SLEEVES = ['jacket', 'suit', 'hoodie', 'robe', 'cloak', 'coat', 'lab_coat', 'uniform', 'armor', 'sweater'];

    const ease = (v) => { const c = clamp(v, 0, 1); return c * c * (3 - 2 * c); };

    function toStance(f, st, w) {
        f.drop = lerp(f.drop, st.drop, w);
        f.legL = f.legL.map((v, i) => lerp(v, st.L[i], w));
        f.legR = f.legR.map((v, i) => lerp(v, st.R[i], w));
    }

    // Resolve a pose into numeric joint values at time t, including built-in actions.
    function poseFrame(name, t, pt, dur) {
        const P = POSES[name];
        const st = STANCES[P.stance || 'stand'];
        const f = {
            aL: P.aL, eL: P.eL, aR: P.aR, eR: P.eR, reachL: P.reachL || 0, reachR: P.reachR || 0,
            lean: P.lean || 0, tilt: P.tilt || 0, turn: 0, lookX: P.lookX || 0, lookY: P.lookY || 0, lift: 0,
            drop: st.drop, legL: st.L.slice(), legR: st.R.slice(), seatW: P.stance === 'sit' ? 1 : 0,
            handL: P.handL, handR: P.handR, ground: false, released: false,
        };
        const D = clamp(dur, 0.1, 1.8);
        const u = clamp(pt / D, 0, 1);
        if (name === 'pick_up' || name === 'put_down') {
            // Bend to the ground, make contact halfway, then stand back up.
            const bend = u < 0.5 ? ease(u / 0.42) : 1 - ease((u - 0.58) / 0.42);
            const sq = STANCES.squat;
            toStance(f, sq, bend);
            f.lean = 0.28 * bend;
            f.lookY = 0.8 * bend;
            const before = name === 'pick_up' ? POSES.idle : POSES.hold_prop;
            const after = name === 'pick_up' ? POSES.hold_prop : POSES.idle;
            const base = u < 0.5 ? before : after;
            f.aR = lerp(base.aR, 0.0, bend); f.eR = lerp(base.eR, -0.45, bend);
            f.reachR = 50 * bend;
            f.aL = lerp(base.aL, 0.45, bend); f.eL = lerp(base.eL, -0.5, bend);
            f.ground = name === 'pick_up' ? u < 0.5 : u >= 0.5;
            f.handR = 'open';
        } else if (name === 'jump') {
            const air = clamp((u - 0.2) / 0.6, 0, 1);
            const prep = u < 0.2 ? Math.sin((u / 0.2) * Math.PI) : u > 0.8 ? Math.sin(((u - 0.8) / 0.2) * Math.PI) : 0;
            f.lift = Math.sin(air * Math.PI) * 110;
            toStance(f, STANCES.squat, 0.4 * prep);
            const up = Math.sin(air * Math.PI);
            f.aL = lerp(0.4, P.aL, up); f.aR = lerp(0.4, P.aR, up);
            f.eL = lerp(-0.2, P.eL, up); f.eR = lerp(0.2, P.eR, up);
        } else if (name === 'throw') {
            const wind = u < 0.4 ? ease(u / 0.4) : 1 - ease((u - 0.4) / 0.2);
            f.aR = lerp(P.aR, 2.7, wind); f.eR = lerp(P.eR, 0.9, wind);
            f.lean = lerp(0.12, -0.12, wind);
            f.released = u > 0.55;
        } else if (name === 'clap') {
            const c = Math.abs(Math.sin(t * 9));
            f.eL = P.eL + c * 0.35; f.eR = P.eR - c * 0.35;
        } else if (name === 'dance') {
            const d = Math.sin(t * 6);
            f.aL = P.aL + d * 0.6; f.aR = P.aR - d * 0.6;
            f.lean = d * 0.08; f.lift = Math.abs(d) * 10; f.tilt = -d * 0.1;
        } else if (name === 'look_around') {
            const l = Math.sin(t * 2.2);
            f.lookX = l; f.tilt = l * 0.08; f.turn = l * 0.8;
        } else if (name === 'work') {
            const w = Math.sin(t * 10);
            f.eL = P.eL + w * 0.12; f.eR = P.eR + w * 0.12;
        } else if (name === 'nod') {
            const k = 1 - clamp((pt - 0.8) / 0.5, 0, 1);
            f.tilt = Math.sin(pt * 11) * 0.14 * k; f.lookY = 0.5 * k;
        } else if (name === 'shake_head') {
            const k = 1 - clamp((pt - 0.8) / 0.5, 0, 1);
            f.turn = Math.sin(pt * 13) * 0.9 * k; f.lookX = f.turn;
        } else if (name === 'cheer') {
            const c = Math.sin(t * 8);
            f.eL = P.eL + c * 0.15; f.eR = P.eR - c * 0.15;
        } else if (name === 'laugh') {
            f.lift = Math.abs(Math.sin(t * 11)) * 6;
        } else if (name === 'strike') {
            const k = (pt * 1.8) % 1;
            const hit = k < 0.35 ? ease(k / 0.35) : 1 - ease((k - 0.35) / 0.65);
            f.aR = lerp(0.6, P.aR, hit); f.eR = lerp(-1.8, P.eR, hit); f.reachR = 30 * hit; f.lean = lerp(-0.05, P.lean, hit);
        } else if (name === 'eat') {
            f.eR = P.eR + Math.sin(t * 7) * 0.25; f.tilt = Math.sin(t * 7) * 0.05;
        } else if (name === 'workout') {
            const w = (Math.sin(t * 5.2) + 1) / 2;
            f.aL = lerp(0.55, 2.35, w); f.aR = lerp(0.55, 2.35, w);
            f.eL = lerp(1.35, 0.18, w); f.eR = lerp(-1.35, -0.18, w);
            f.lean = lerp(0.06, -0.02, w);
            toStance(f, STANCES.squat, (1 - w) * 0.25);
        } else if (name === 'climb') {
            const w = Math.sin(t * 5);
            f.aL = P.aL + w * 0.4; f.aR = P.aR - w * 0.4;
            f.legR[1] += w * 30; f.legR[3] += w * 25;
        } else if (name === 'swim') {
            const w = t * 5;
            f.aL = 1.5 + Math.sin(w) * 1.1; f.aR = 1.5 - Math.sin(w) * 1.1;
            f.legL[3] += Math.sin(w * 2) * 15; f.legR[3] -= Math.sin(w * 2) * 15;
        } else if (name === 'lift') {
            // Overhead press / triceps extension rep cycle: bend elbows back, extend cleanly overhead.
            const rep = (Math.sin(t * 4.2) + 1) / 2;
            f.lift = 0;
            f.aL = lerp(2.55, 2.95, rep); f.aR = lerp(2.55, 2.95, rep);
            f.eL = lerp(1.55, 0.15, rep); f.eR = lerp(-1.55, -0.15, rep);
            f.lean = lerp(0.04, -0.03, rep);
        } else if (name === 'push' || name === 'pull') {
            f.lean += Math.sin(t * 5) * 0.03;
        }
        return f;
    }

    function drawCharacter(g, x, y, rawSpec = {}, rawActing = {}) {
        if (!isCtx(g)) return;
        const spec = tintSpec(rawSpec && typeof rawSpec === 'object' ? rawSpec : {});
        const acting = rawActing && typeof rawActing === 'object' ? rawActing : {};
        const dna = resolveFaceDNA(spec);
        const t = Number(acting.t) || 0;
        const exprKey = exprOf(acting.expr);
        const scale = clamp(numOr(acting.scale, 1), 0.05, 8);
        const facing = facingOf(acting.facing);
        // Automatic living micro-motion: breathing, speaking nod, panic/rage tremor, laugh bounce!
        const breathe = Math.sin(t * 2.7 + (Number(spec.phase) || 0));
        const tremorX = t > 0 && (exprKey === 'panic' || exprKey === 'rage') ? Math.sin(t * 48) * 2.2 : 0;
        const laughBounce = t > 0 && exprKey === 'laugh' ? Math.abs(Math.sin(t * 11)) * 7 : 0;
        const lips = lipSync(acting, t);
        const speakNod = lips ? (lips.open - 0.3) * 0.04 : t > 0 && acting.speaking ? Math.sin(t * 7.5) * 0.032 : 0;

        const poseKey = poseOf(acting.pose);
        const fromKey = acting._poseFrom ? poseOf(acting._poseFrom) : null;
        const mixP = fromKey ? clamp(numOr(acting._poseMix, 1), 0, 1) : 1;
        const poseT = Number.isFinite(acting._poseT) ? Math.max(0, acting._poseT) : t;
        const poseDur = Number.isFinite(acting._poseDur) ? acting._poseDur : 1.4;
        const cur = poseFrame(poseKey, t, poseT, poseDur);
        const prev = fromKey ? poseFrame(fromKey, t, 99, poseDur) : cur;
        const pj = (k) => lerp(prev[k], cur[k], mixP);
        const handPose = fromKey && mixP < 0.5 ? prev : cur;

        const lean = clamp(angle(acting.lean, 0.35) + pj('lean'), -0.45, 0.45) + breathe * 0.014;
        const crouch = clamp((Number(acting.crouch) || 0) + laughBounce * 0.4, 0, 48);
        const jumpY = Math.max(0, Number(acting.jumpY) || 0) + laughBounce + pj('lift');
        const squashAmt = clamp((Number(acting.squash) || 0) + breathe * 0.012, -0.35, 0.35);
        const headTilt = clamp(angle(acting.headTilt, 0.3) + pj('tilt'), -0.35, 0.35) + speakNod + breathe * 0.018;
        const headActing = Object.assign({}, acting, { expr: exprKey, _seed: ((Number(x) || 0) * 0.017) % 3.1, turn: (Number(acting.turn) || 0) + pj('turn') });
        const gaze = poseKey === 'look_around' || poseKey === 'shake_head';
        headActing.lookX = gaze ? lerp(Number(acting.lookX) || 0, cur.lookX, mixP) : (acting.lookX || pj('lookX'));
        if (!acting.lookY) headActing.lookY = pj('lookY');

        const skin = spec.skin || '#f4c29f';
        const skinShade = spec.skinShade || shadeHex(skin, -0.18);
        const shirt = spec.shirt || spec.topColor || '#3b82f6';
        const shirtDark = shadeHex(shirt, -0.22);
        const accent = spec.accent || '#facc15';
        const pants = spec.pants || spec.bottomColor || '#2d3748';
        const pantsDark = shadeHex(pants, -0.25);
        const shoe = spec.shoe || '#dc2626';
        const ink = spec.ink || '#181124';
        const inkW = styleInkW(spec, dna.renderStyle);
        const lineInk = RENDER_STYLES[dna.renderStyle].soft ? shadeHex(shirt, -0.55) : ink;
        const outfit = outfitOf(spec.outfit);
        const bulk = Number.isFinite(acting.bulk) ? clamp(acting.bulk, 0.6, 1.7) : 1;
        const build = Number.isFinite(acting.bulk) ? clamp(numOr(spec.build, 1) * bulk, 0.65, 1.65) : clamp(numOr(spec.build, 1), 0.8, 1.25);

        // Walk/run cycles animate on their own; other poses keep both feet planted.
        const locomotion = poseKey === 'walk' || poseKey === 'run';
        const gait = locomotion ? Math.sin(Number.isFinite(acting.stride) ? acting.stride : t * (poseKey === 'run' ? 11 : 7)) : 0;
        const gaitAmp = poseKey === 'run' ? 1.5 : 1;

        const walkSwing = gait * 0.22 * gaitAmp;
        const waveSwing = poseKey === 'wave' && t > 0 ? Math.sin(t * 10) * 0.25 : 0;
        const talkSwing = poseKey === 'talk' && t > 0 ? Math.sin(t * 5) * 0.12 : 0;
        const aL = clamp(pj('aL') + walkSwing - (['cheer', 'hands_up', 'jump'].includes(poseKey) ? (clamp(numOr(spec.headScale, 1), 0.85, 1.35) - 1) * 1.6 : 0) + angle(acting.armL, 1.2), -0.08, 3.0);
        const eL = clamp(pj('eL') + angle(acting.elbowL, 1.2), -2.8, 2.8);
        // Wider heads need raised arms swung further out so they stay visible.
        const hs = clamp(numOr(spec.headScale, 1), 0.85, 1.35);
        const raised = ['cheer', 'hands_up', 'jump'].includes(poseKey);
        const spread = raised ? (hs - 1) * 1.6 : 0;
        const carrying = (locomotion || ['idle', 'nod', 'shake_head', 'sad', 'look_around', 'talk', 'present'].includes(poseKey)) && typeof acting.drawHandProp === 'function';
        const aR = clamp((carrying ? POSES.hold_prop.aR : pj('aR') - walkSwing - spread) + angle(acting.armR, 1.2), -0.08, 3.0);
        const eR = clamp((carrying ? POSES.hold_prop.eR : pj('eR') + waveSwing + talkSwing) + angle(acting.elbowR, 1.2), -2.8, 2.8);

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

        // ── LEGS & SHOES (sole rests on y = 0, hips at y = -152) ──
        const bob = locomotion ? Math.abs(gait) * 5 * gaitAmp : 0;
        const seatW0 = pj('seatW');
        const seatLift = Number.isFinite(acting.seatHeight) ? clamp(acting.seatHeight - 72, -30, 110) * seatW0 : 0;
        const drop = pj('drop') - seatLift;
        const hipY = -152 + crouch + drop - bob;
        const hipShift = -36 * pj('seatW');
        const drawShoe = (fx, fy) => {
            g.save();
            g.translate(fx, fy);
            g.strokeStyle = lineInk;
            g.lineWidth = inkW;
            g.fillStyle = shoe;
            g.beginPath();
            g.moveTo(-17, -24);
            g.lineTo(16, -24);
            g.bezierCurveTo(32, -20, 34, -4, 26, 0);
            g.lineTo(-20, 0);
            g.bezierCurveTo(-24, -6, -22, -18, -17, -24);
            g.closePath();
            g.fill();
            g.stroke();
            g.fillStyle = '#f8fafc';
            g.beginPath();
            g.roundRect(-20, -7, 47, 7, 3);
            g.fill();
            g.stroke();
            g.restore();
        };
        const knees = {};
        const drawBentLeg = (side, color) => {
            const k = side < 0 ? 'legL' : 'legR';
            const [kx, ky, fx, fy] = cur[k].map((v, i) => lerp(prev[k][i], v, mixP));
            const hipX = side * 25 * build + hipShift;
            const kneeX = kx * build, footX = fx * build;
            const kneeY = ky + crouch * 0.5 - seatLift;
            const fy2 = fy - Math.max(0, seatLift) * 0.85;
            const seg = (x0, y0, x1, y1, w) => {
                g.strokeStyle = lineInk; g.lineWidth = w + inkW * 2;
                g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke();
                g.strokeStyle = color; g.lineWidth = w;
                g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke();
            };
            g.save();
            knees[side] = [kneeX, kneeY, footX, fy2];
            seg(kneeX, kneeY, footX, fy2 - 20, 28 * bulk);
            seg(hipX, hipY, kneeX, kneeY, 38 * bulk);
            g.restore();
            drawShoe(footX, fy2);
        };
        const drawLeg = (side, phase, color) => {
            if (drop > 1 || seatW0 > 0.05) { drawBentLeg(side, color); return; }
            const hipX = side * 25 * build;
            const lift = locomotion ? Math.max(0, phase) * 20 * gaitAmp : 0;
            const footX = side * 26 * build + phase * 13 * gaitAmp;
            const footY = -lift;
            const kneeX = lerp(hipX, footX, 0.5) + side * crouch * 0.35 + (locomotion ? 6 * gaitAmp : 0);
            const kneeY = lerp(hipY, footY, 0.5);
            const ankleY = footY - 18;
            knees[side] = [kneeX, kneeY, footX, footY];
            g.save();
            g.fillStyle = color;
            g.strokeStyle = lineInk;
            g.lineWidth = inkW;
            g.beginPath();
            g.moveTo(hipX - 21 * bulk, hipY - 10);
            g.lineTo(hipX + 21 * bulk, hipY - 10);
            g.quadraticCurveTo(kneeX + 20 * bulk, kneeY, footX + 14 * bulk, ankleY);
            g.lineTo(footX - 14 * bulk, ankleY);
            g.quadraticCurveTo(kneeX - 20 * bulk, kneeY, hipX - 21 * bulk, hipY - 10);
            g.closePath();
            g.fill();
            g.stroke();
            g.restore();
            drawShoe(footX, footY);
        };

        // ── UPPER BODY ROOT (pivoted at hips for natural lean & squash!) ──
        const shX = 54 * build;
        const shY = -124;
        const neckBase = -140;
        const headY = -172;

        const enterUpper = () => { g.save(); g.translate(hipShift, hipY); g.rotate(lean); };
        const headScale = clamp(numOr(spec.headScale, 1), 0.85, 1.35);
        const enterHead = () => { g.save(); g.translate(0, neckBase - 8); g.rotate(headTilt); g.translate(0, headY - (neckBase - 8)); g.scale(headScale, headScale); };

        // Layers that sit behind the whole body: cloak, backpack-style overlay, long hair.
        enterUpper();
        if (outfit === 'cloak' || outfit === 'robe' || spec.cape) {
            const capeCol = spec.cape || (outfit === 'cloak' ? shirtDark : shadeHex(shirt, -0.3));
            g.fillStyle = capeCol;
            g.strokeStyle = lineInk;
            g.lineWidth = inkW;
            const sway = Math.sin(t * 2.2) * 6;
            g.beginPath();
            g.moveTo(-shX, -136);
            const capeEnd = Math.min(120, -hipY - 10);
            g.bezierCurveTo(-shX - 30, -40, -shX - 40, capeEnd * 0.5, -shX - 34 + sway, capeEnd);
            g.quadraticCurveTo(0, capeEnd + 14, shX + 34 + sway, capeEnd);
            g.bezierCurveTo(shX + 40, capeEnd * 0.5, shX + 30, -40, shX, -136);
            g.closePath();
            g.fill(); g.stroke();
        }
        const bodyAnchors = {
            hip: [0, 0], chest: [0, -92], neck: [0, neckBase],
            shoulderL: [-shX, shY], shoulderR: [shX, shY],
            waistL: [-52 * build, 0], waistR: [52 * build, 0],
        };
        if (typeof spec.drawBackOverlay === 'function') {
            g.save(); spec.drawBackOverlay(g, bodyAnchors, acting); g.restore();
        }
        enterHead();
        drawHeadBack(g, spec, ink);
        g.restore();
        g.restore();

        // A simple stool appears under a seated character unless the shot supplies its own.
        const seatW = pj('seatW');
        if (seatW > 0.5 && acting.seat !== false) {
            const seatCol = typeof acting.seat === 'string' ? acting.seat : '#8b5a3c';
            g.save();
            g.globalAlpha *= clamp((seatW - 0.5) * 2, 0, 1);
            g.fillStyle = shadeHex(seatCol, -0.2);
            g.strokeStyle = lineInk;
            g.lineWidth = inkW;
            const top = -152 + STANCES.sit.drop + 18;
            for (const lx of [-92, -4]) {
                g.beginPath(); g.roundRect(lx, top + 10, 14, -top - 10, 4); g.fill(); g.stroke();
            }
            g.fillStyle = seatCol;
            g.beginPath(); g.roundRect(-104, top, 124, 18, 6); g.fill(); g.stroke();
            g.restore();
        }

        drawLeg(-1, gait, pantsDark);
        drawLeg(1, -gait, pants);
        // Pelvis bridges the two legs under the shirt hem.
        g.fillStyle = pants;
        g.fillRect(hipShift - 20 * build, hipY - 8, 40 * build, 26);

        enterUpper();

        // Helper for articulated arm (upper arm -> elbow -> forearm -> hand + optional prop)
        const drawArm = (isRight, upperAngle, elbowAngle, handKind) => {
            const sideSign = isRight ? -1 : 1; // +angle swings left arm outward left, right arm outward right
            const longSleeve = LONG_SLEEVES.includes(outfit);
            const fore = 56 + pj(isRight ? 'reachR' : 'reachL') + (isRight && poseKey === 'facepalm' ? (hs - 1) * 60 : 0);
            g.save();
            g.translate(isRight ? shX : -shX, shY);
            g.rotate(sideSign * upperAngle);

            // Forearm first so the upper-arm sleeve caps the elbow joint cleanly.
            g.save();
            g.translate(0, 54);
            g.rotate(elbowAngle);
            g.fillStyle = outfit === 'lab_coat' ? '#dfe5ec' : longSleeve ? shirtDark : skin;
            g.strokeStyle = lineInk;
            g.lineWidth = inkW;
            g.beginPath();
            g.roundRect(-12 * bulk, -12, 24 * bulk, fore + 8, 12 * bulk);
            g.fill();
            g.stroke();
            if (longSleeve) {
                g.fillStyle = accent;
                g.beginPath();
                g.roundRect(-13 * bulk, fore - 16, 26 * bulk, 10, 4);
                g.fill(); g.stroke();
            }
            g.restore();

            // Sleeve / Upper arm
            g.fillStyle = outfit === 'lab_coat' ? '#f1f5f9' : isRight ? shirt : shadeHex(shirt, -0.08);
            g.strokeStyle = lineInk;
            g.lineWidth = inkW;
            g.beginPath();
            g.roundRect(-16 * bulk, -14, 32 * bulk, 72, 16 * bulk);
            g.fill();
            g.stroke();
            if (!longSleeve) {
                g.fillStyle = accent;
                g.beginPath();
                g.roundRect(-16.5 * bulk, 46, 33 * bulk, 11, 5);
                g.fill();
                g.stroke();
            }

            g.translate(0, 54);
            g.rotate(elbowAngle);
            g.translate(0, fore);
            const hasProp = isRight && typeof acting.drawHandProp === 'function';
            if (hasProp) {
                // Keep the held prop upright regardless of arm angle.
                g.save();
                g.rotate(-(sideSign * upperAngle + elbowAngle) - lean);
                acting.drawHandProp(g);
                g.restore();
            }
            drawHand(g, hasProp ? 'grip' : handKind, skin, skinShade, lineInk, inkW * 0.85, isRight ? 1 : -1);
            g.restore();
        };

        // Neck sits behind the collar and reaches up under the chin.
        g.fillStyle = skinShade;
        g.strokeStyle = lineInk;
        g.lineWidth = inkW * 0.85;
        g.beginPath();
        g.roundRect(-15, headY - 6, 30, neckBase - headY + 16, 8);
        g.fill();
        g.stroke();

        // ── SCULPTED TORSO & TAILORED OUTFIT (hip y=0 up to shoulders y=-140) ──
        const tw = 58 * build;
        const traceTorso = () => {
            g.beginPath();
            g.moveTo(-tw, -130);
            g.bezierCurveTo(-tw * 0.86, -150, tw * 0.86, -150, tw, -130);
            g.bezierCurveTo(tw * 1.08, -84, tw * 1.02, -24, tw * 0.9, 8);
            g.quadraticCurveTo(0, 16, -tw * 0.9, 8);
            g.bezierCurveTo(-tw * 1.02, -24, -tw * 1.08, -84, -tw, -130);
            g.closePath();
        };
        if (outfit === 'dress' || outfit === 'robe' || outfit === 'coat' || outfit === 'lab_coat' || outfit === 'cloak') {
            const hem = Math.min(outfit === 'robe' || outfit === 'cloak' ? 128 : outfit === 'dress' ? 78 : 70, Math.max(16, lerp(128, 22, clamp(drop / 60, 0, 1))));
            const flare = outfit === 'dress' ? 1.45 : 1.25;
            g.fillStyle = outfit === 'lab_coat' ? '#f1f5f9' : shirt;
            g.strokeStyle = lineInk;
            g.lineWidth = inkW;
            g.beginPath();
            g.moveTo(-tw * 0.95, -40);
            g.lineTo(tw * 0.95, -40);
            g.quadraticCurveTo(tw * flare, hem * 0.5, tw * flare, hem);
            g.quadraticCurveTo(0, hem + 10, -tw * flare, hem);
            g.quadraticCurveTo(-tw * flare, hem * 0.5, -tw * 0.95, -40);
            g.closePath();
            g.fill(); g.stroke();
        }
        g.fillStyle = outfit === 'lab_coat' ? '#f1f5f9' : shirt;
        g.strokeStyle = lineInk;
        g.lineWidth = inkW;
        traceTorso();
        g.fill();

        // Cel shadow on right side of torso
        g.fillStyle = rgbaHex(shirtDark, 0.45);
        g.beginPath();
        g.moveTo(tw * 0.45, -138);
        g.bezierCurveTo(tw * 0.9, -132, tw * 1.02, -74, tw * 0.88, 6);
        g.lineTo(tw * 0.4, 9);
        g.bezierCurveTo(tw * 0.6, -42, tw * 0.6, -98, tw * 0.45, -138);
        g.closePath();
        g.fill();
        if (spec.rim) {
            g.strokeStyle = rgbaHex(spec.rim, 0.7);
            g.lineWidth = 3;
            g.beginPath();
            g.moveTo(-tw * 0.92, -124);
            g.bezierCurveTo(-tw * 1.0, -84, -tw * 0.95, -30, -tw * 0.86, 0);
            g.stroke();
            g.strokeStyle = lineInk;
            g.lineWidth = inkW;
        }
        traceTorso();
        g.stroke();

        // Outfit-specific tailored details
        if (outfit === 'apron') {
            g.fillStyle = accent;
            g.beginPath();
            g.roundRect(-34, -104, 68, 108, 10);
            g.fill();
            g.stroke();
            g.lineWidth = inkW * 0.75;
            g.beginPath();
            g.moveTo(-26, -104); g.lineTo(-20, -140);
            g.moveTo(26, -104);  g.lineTo(20, -140);
            g.stroke();
            g.fillStyle = shadeHex(accent, -0.14);
            g.beginPath();
            g.roundRect(-22, -46, 44, 30, 6);
            g.fill();
            g.stroke();
        } else if (outfit === 'jacket' || outfit === 'suit' || outfit === 'coat' || outfit === 'lab_coat') {
            g.fillStyle = outfit === 'lab_coat' ? shirt : accent;
            g.beginPath();
            g.moveTo(-20, -142);
            g.lineTo(20, -142);
            g.lineTo(0, -68);
            g.closePath();
            g.fill();
            g.stroke();
            if (outfit === 'suit') {
                g.fillStyle = shadeHex(accent, -0.45);
                g.beginPath();
                g.moveTo(-5, -134); g.lineTo(5, -134); g.lineTo(7, -92); g.lineTo(0, -80); g.lineTo(-7, -92);
                g.closePath(); g.fill();
            }
            g.lineWidth = inkW * 0.7;
            g.beginPath();
            g.moveTo(0, -68);
            g.lineTo(0, outfit === 'coat' || outfit === 'lab_coat' ? Math.max(10, 72 - drop) : 10);
            g.stroke();
        } else if (outfit === 'hoodie') {
            g.strokeStyle = accent;
            g.lineWidth = 4.5;
            g.beginPath();
            g.moveTo(-14, -132); g.lineTo(-16, -90);
            g.moveTo(14, -132);  g.lineTo(16, -90);
            g.stroke();
            g.strokeStyle = lineInk;
            g.fillStyle = shirtDark;
            g.lineWidth = inkW * 0.72;
            g.beginPath();
            g.roundRect(-34, -46, 68, 38, 12);
            g.fill();
            g.stroke();
        } else if (outfit === 'dress' || outfit === 'robe' || outfit === 'cloak') {
            g.fillStyle = accent;
            g.lineWidth = inkW * 0.75;
            g.beginPath();
            g.roundRect(-tw * 0.98, -36, tw * 1.96, 14, 5);
            g.fill(); g.stroke();
        } else if (outfit === 'uniform') {
            g.fillStyle = accent;
            g.lineWidth = inkW * 0.6;
            for (const by of [-110, -80, -50]) { g.beginPath(); g.arc(0, by, 5, 0, Math.PI * 2); g.fill(); g.stroke(); }
            g.fillRect(-tw * 0.95, -16, tw * 1.9, 12);
            g.beginPath(); g.roundRect(18, -108, 22, 16, 4); g.fill(); g.stroke();
        } else if (outfit === 'overalls') {
            g.fillStyle = pants;
            g.lineWidth = inkW * 0.75;
            for (const side of [-1, 1]) { g.beginPath(); g.roundRect(side * 30 - 7, -140, 14, 50, 4); g.fill(); g.stroke(); }
            g.beginPath(); g.roundRect(-38, -96, 76, 70, 8); g.fill(); g.stroke();
            g.beginPath(); g.moveTo(-tw * 0.98, -40); g.lineTo(tw * 0.98, -40); g.lineTo(tw * 0.9, 8); g.quadraticCurveTo(0, 16, -tw * 0.9, 8); g.closePath(); g.fill(); g.stroke();
            g.fillStyle = accent;
            for (const side of [-1, 1]) { g.beginPath(); g.arc(side * 28, -88, 5, 0, Math.PI * 2); g.fill(); }
        } else if (outfit === 'sweater') {
            g.fillStyle = accent;
            g.fillRect(-tw * 0.98, -84, tw * 1.96, 16);
            g.fillStyle = shirtDark;
            g.fillRect(-tw * 0.9, -6, tw * 1.8, 12);
        } else if (outfit === 'armor') {
            g.fillStyle = shadeHex(shirt, 0.25);
            g.lineWidth = inkW * 0.75;
            g.beginPath();
            g.moveTo(-tw * 0.75, -128); g.lineTo(tw * 0.75, -128);
            g.lineTo(tw * 0.6, -60); g.lineTo(0, -40); g.lineTo(-tw * 0.6, -60);
            g.closePath(); g.fill(); g.stroke();
            g.fillStyle = accent;
            g.beginPath(); g.arc(0, -96, 12, 0, Math.PI * 2); g.fill(); g.stroke();
        }

        // Crisp crew/shirt collar around the neck opening
        g.fillStyle = skinShade;
        g.strokeStyle = lineInk;
        g.lineWidth = inkW * 0.8;
        g.beginPath();
        g.ellipse(0, neckBase - 2, 18, 9, 0, 0, Math.PI);
        g.fill();
        g.strokeStyle = accent;
        g.lineWidth = Math.max(3, inkW);
        g.beginPath();
        g.ellipse(0, neckBase - 2, 22, 12, 0, 0.05, Math.PI - 0.05);
        g.stroke();

        if (typeof spec.drawBodyOverlay === 'function') {
            g.save(); spec.drawBodyOverlay(g, bodyAnchors, acting); g.restore();
        }

        // Arms attach over the shoulders; hands that touch the face are drawn after the head.
        const overHead = poseKey === 'hands_on_head';
        const rightOverHead = overHead || poseKey === 'think' || poseKey === 'facepalm' || poseKey === 'listen';
        if (!overHead) drawArm(false, aL, eL, handPose.handL);
        if (!rightOverHead) drawArm(true, aR, eR, handPose.handR);

        // ── HEAD PIVOT (rotates about the top of the neck) ──
        enterHead();
        drawHead(g, spec, headActing, ink);
        g.restore();

        if (overHead) drawArm(false, aL, eL, handPose.handL);
        if (rightOverHead) drawArm(true, aR, eR, handPose.handR);

        g.restore(); // end upper body
        g.restore(); // end character root

        const toRoot = (px, py) => {
            const c = Math.cos(lean), sn = Math.sin(lean);
            return [(hipShift + px * c - py * sn) * sx, (hipY + px * sn + py * c) * sy - jumpY];
        };
        const ua = -aR, fa = ua + eR, foreR = 56 + pj('reachR') + (poseKey === 'facepalm' ? (hs - 1) * 60 : 0);
        const hx = shX - Math.sin(ua) * 54 - Math.sin(fa) * foreR;
        const hy = shY + Math.cos(ua) * 54 + Math.cos(fa) * foreR;
        const out = { hand: toRoot(hx, hy), head: toRoot(0, headY - 50 * headScale), top: toRoot(0, headY - 130 * headScale * dna.headHeight)[1] };
        if (acting.regions) {
            const low = (px, py) => [px * sx, py * sy - jumpY];
            const k = knees[1] || [0, -76, 0, 0], kl = knees[-1] || k;
            out.regions = {
                chest: toRoot(0, -100), belly: toRoot(0, -40), back: toRoot(-40 * build, -90),
                arm: toRoot(shX - Math.sin(ua) * 30, shY + Math.cos(ua) * 30),
                legs: low((k[0] + kl[0]) / 2, (k[1] + hipY) / 2 + 30), knee: low(k[0], k[1]), feet: low(k[2], k[3] - 14),
            };
        }
        return out;
    }

    root.Parallax.rig = { drawCharacter, drawHand, poseFrame, speechAt, poseOf, exprOf, POSES, EXPRS, HAIR_STYLES, OUTFITS, HATS, resolveFaceDNA };
})(typeof window !== 'undefined' ? window : globalThis);
