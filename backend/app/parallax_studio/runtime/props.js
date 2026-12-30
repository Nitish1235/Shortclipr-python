// Parametric prop library. Each prop is drawn in a 100-unit box with its base at (0, 0).
(function (root) {
  const P = root.Parallax;
  const { rect, ell, circ, poly, blob, line, star } = P;
  const S = (x, y, w, h) => ({ shadeBox: [x, y, w, h] });

  // Helper wrappers keep each prop short.
  const D = {};
  const def = (names, fn) => names.split(' ').forEach((n) => (D[n] = fn));

  def('table desk', (g, c, a, s) => { rect(g, -44, -60, 8, 60, 2, P.shade(c, -0.2)); rect(g, 36, -60, 8, 60, 2, P.shade(c, -0.2)); rect(g, -50, -68, 100, 12, 4, c, S(-50, -68, 100, 12)); });
  def('counter', (g, c, a) => { rect(g, -50, -70, 100, 70, 4, c, S(-50, -70, 100, 70)); rect(g, -54, -78, 108, 10, 3, a); line(g, [0, -66, 0, -4], P.shade(c, -0.3), 2); });
  def('chair', (g, c) => { rect(g, -24, -100, 8, 100, 3, P.shade(c, -0.15)); rect(g, -24, -100, 30, 40, 6, c); rect(g, -24, -50, 50, 10, 3, c); rect(g, 18, -42, 8, 42, 3, P.shade(c, -0.15)); });
  def('sofa', (g, c, a) => { rect(g, -50, -70, 100, 45, 12, P.shade(c, -0.1)); rect(g, -50, -40, 100, 30, 8, c, S(-50, -40, 100, 30)); rect(g, -56, -50, 16, 42, 7, P.shade(c, -0.15)); rect(g, 40, -50, 16, 42, 7, P.shade(c, -0.15)); rect(g, -30, -58, 22, 18, 5, a); });
  def('bed', (g, c, a) => { rect(g, -50, -70, 10, 70, 3, '#8a5a3a'); rect(g, -46, -36, 96, 24, 6, '#f4f0e8'); rect(g, -10, -40, 60, 28, 6, c, S(-10, -40, 60, 28)); ell(g, -28, -42, 14, 8, '#ffffff'); rect(g, -46, -12, 96, 8, 2, '#8a5a3a'); });
  def('shelf', (g, c, a) => { rect(g, -36, -100, 72, 100, 3, '#8a5a3a'); for (let r = 0; r < 3; r++) { rect(g, -30, -94 + r * 32, 60, 26, 2, '#5a3a26', { ink: 0 }); for (let i = 0; i < 5; i++) rect(g, -28 + i * 11, -88 + r * 32 + (i % 2) * 4, 9, 20 - (i % 2) * 4, 1, i % 2 ? a : c, { ink: 0 }); } });
  def('phone', (g, c, a, s) => { rect(g, -24, -96, 48, 92, 9, '#2a2e38'); rect(g, -19, -88, 38, 74, 4, s.on > 0.1 ? P.mix('#3a4050', a, s.on) : '#4a5264', { ink: 0 }); circ(g, 0, -9, 2.5, '#888888', { ink: 0 }); });
  def('laptop computer', (g, c, a, s) => { rect(g, -40, -80, 80, 56, 5, '#2f3440'); rect(g, -35, -75, 70, 46, 2, P.mix('#4a5a70', a, 0.4 + s.on * 0.6), { ink: 0 }); for (let i = 0; i < 3; i++) rect(g, -28, -68 + i * 11, 30 + i * 10, 5, 2, 'rgba(255,255,255,0.7)', { ink: 0 }); poly(g, [-48, -24, 48, -24, 54, -12, -54, -12], '#b8bec8'); });
  def('screen tv', (g, c, a, s) => { rect(g, -6, -30, 12, 30, 2, '#3a3f4a'); rect(g, -24, -6, 48, 6, 2, '#3a3f4a'); rect(g, -50, -96, 100, 68, 6, '#2a2e38'); rect(g, -44, -90, 88, 56, 3, P.mix('#3a4a60', a, 0.35 + s.on * 0.65), { ink: 0 }); poly(g, [-10, -74, 14, -62, -10, -50], 'rgba(255,255,255,0.85)', { ink: 0 }); });
  def('book', (g, c, a) => { rect(g, -34, -90, 68, 88, 5, c, S(-34, -90, 68, 88)); rect(g, -34, -90, 10, 88, 3, P.shade(c, -0.25)); rect(g, -14, -72, 38, 10, 2, a, { ink: 0 }); rect(g, -14, -56, 26, 6, 2, a, { ink: 0 }); });
  def('cup', (g, c, a, s) => { g.lineWidth = 8; g.strokeStyle = c; g.beginPath(); g.arc(26, -48, 16, -1.4, 1.4); g.stroke(); poly(g, [-30, -80, 30, -80, 24, -4, -24, -4], c, S(-30, -80, 60, 76)); ell(g, 0, -80, 30, 7, '#6a3f2a'); if (s.on > 0) for (let i = 0; i < 2; i++) line(g, [-10 + i * 20, -92, -4 + i * 20, -104, -10 + i * 20, -114], 'rgba(255,255,255,0.7)', 3); });
  def('bottle flask', (g, c, a, s) => { rect(g, -10, -98, 20, 30, 3, '#d8eef5'); poly(g, [-10, -70, 10, -70, 32, -6, -32, -6], '#d8eef5'); const f = 0.3 + 0.7 * (s.fill || 0.5); poly(g, [-10 - 22 * (1 - f), -6 - 64 * f, 10 + 22 * (1 - f), -6 - 64 * f, 32, -6, -32, -6], c, { ink: 0 }); rect(g, -13, -100, 26, 8, 2, a); });
  def('ball', (g, c, a) => { circ(g, 0, -46, 46, c, S(-46, -92, 92, 92)); g.strokeStyle = a; g.lineWidth = 6; g.beginPath(); g.arc(0, -46, 30, 0.3, 2.8); g.stroke(); });
  def('coin medal', (g, c, a) => { circ(g, 0, -50, 44, '#f2c14e', S(-44, -94, 88, 88)); circ(g, 0, -50, 32, '#f7d774'); star(g, 0, -50, 18, 8, 5, '#d9a22a', { ink: 0 }); });
  def('money', (g, c) => { for (let i = 0; i < 3; i++) rect(g, -46, -30 - i * 18, 92, 26, 3, '#6fbf73'); circ(g, 0, -53, 9, '#3f8f4a', { ink: 0 }); });
  def('key', (g, c) => { circ(g, -24, -70, 22, '#f2c14e'); circ(g, -24, -70, 9, '#fff6dc'); rect(g, -6, -76, 56, 12, 3, '#f2c14e'); rect(g, 30, -66, 10, 16, 2, '#f2c14e'); rect(g, 14, -66, 8, 12, 2, '#f2c14e'); });
  def('letter document ticket', (g, c, a) => { rect(g, -36, -96, 72, 92, 4, '#fbf7ee'); for (let i = 0; i < 5; i++) rect(g, -26, -82 + i * 14, i === 4 ? 30 : 52, 5, 2, i === 0 ? c : '#b8b0a4', { ink: 0 }); });
  def('map', (g, c, a) => { poly(g, [-48, -86, -16, -96, 16, -86, 48, -96, 48, -14, 16, -4, -16, -14, -48, -4], '#f1e3c0'); line(g, [-16, -96, -16, -14], '#cbb88e', 2); line(g, [16, -86, 16, -4], '#cbb88e', 2); line(g, [-36, -30, -10, -50, 10, -40, 30, -70], c, 4); circ(g, 30, -70, 6, a); });
  def('gift box crate', (g, c, a, s) => { rect(g, -40, -70, 80, 70, 4, c, S(-40, -70, 80, 70)); g.save(); g.translate(-46, -70); g.rotate(-s.on * 0.9); rect(g, 0, -16, 92, 18, 4, P.shade(c, 0.1)); g.restore(); rect(g, -6, -70, 12, 70, 0, a, { ink: 0 }); });
  def('bag basket', (g, c, a) => { g.strokeStyle = P.shade(c, -0.3); g.lineWidth = 6; g.beginPath(); g.arc(0, -66, 22, Math.PI, 0); g.stroke(); poly(g, [-40, -66, 40, -66, 34, 0, -34, 0], c, S(-40, -66, 80, 66)); rect(g, -40, -50, 80, 8, 0, a, { ink: 0 }); });
  def('lightbulb', (g, c, a, s) => { if (s.on > 0) P.glow(g, 0, -62, 80, '#ffe27a', 0.6 * s.on); circ(g, 0, -62, 34, P.mix('#f4f1e0', '#ffe066', s.on)); rect(g, -14, -32, 28, 26, 4, '#9aa0aa'); line(g, [-8, -50, 0, -64, 8, -50], '#c9a227', 3); });
  def('heart', (g, c) => P.shape(g, (k) => { k.moveTo(0, -6); k.bezierCurveTo(-70, -50, -40, -110, 0, -74); k.bezierCurveTo(40, -110, 70, -50, 0, -6); }, '#e8505b', S(-45, -95, 90, 90)));
  def('star', (g, c) => star(g, 0, -50, 50, 22, 5, '#f6c945'));
  def('trophy', (g, c) => { g.strokeStyle = '#e0a82e'; g.lineWidth = 7; g.beginPath(); g.arc(-30, -72, 14, 0, 7); g.stroke(); g.beginPath(); g.arc(30, -72, 14, 0, 7); g.stroke(); poly(g, [-32, -96, 32, -96, 20, -48, -20, -48], '#f2c14e', S(-32, -96, 64, 48)); rect(g, -6, -50, 12, 30, 2, '#e0a82e'); rect(g, -26, -20, 52, 20, 3, '#6a4a3a'); });
  def('clock', (g, c, a, s) => { circ(g, 0, -50, 46, c); circ(g, 0, -50, 38, '#fffaf0'); const an = s.t * 2; line(g, [0, -50, Math.cos(an) * 26, -50 + Math.sin(an) * 26], '#2a2030', 4); line(g, [0, -50, 0, -70], '#2a2030', 5); });
  def('gear wheel', (g, c, a, s) => { g.save(); g.translate(0, -50); g.rotate(s.t * (0.5 + s.on * 3)); star(g, 0, 0, 48, 38, 10, c); circ(g, 0, 0, 16, '#f4f0e8'); g.restore(); });
  def('plant flower seed leaf', (g, c, a, s) => { poly(g, [-24, -36, 24, -36, 18, 0, -18, 0], '#c46a4a'); const h = 30 + 30 * (s.fill || 0.6); line(g, [0, -36, 0, -36 - h], '#3f8a45', 5); ell(g, -14, -50 - h * 0.3, 16, 8, '#5fae55', { rot: -0.5 }); ell(g, 14, -56 - h * 0.4, 16, 8, '#5fae55', { rot: 0.5 }); for (let i = 0; i < 5; i++) circ(g, Math.cos(i * 1.26) * 10, -36 - h + Math.sin(i * 1.26) * 10, 9, a); circ(g, 0, -36 - h, 7, '#f6c945'); });
  def('tree', (g, c) => { rect(g, -7, -50, 14, 50, 2, '#7a5236'); circ(g, -20, -58, 24, '#4f9a55'); circ(g, 20, -58, 24, '#4f9a55'); circ(g, 0, -76, 28, '#5fae60', S(-28, -104, 56, 56)); });
  def('rock', (g) => blob(g, [-48, 0, -40, -40, -10, -62, 30, -50, 50, 0], '#9a9aa2', S(-48, -62, 98, 62)));
  def('apple', (g) => { circ(g, -12, -44, 32, '#e04a3f'); circ(g, 12, -44, 32, '#e04a3f', S(-20, -76, 64, 64)); line(g, [0, -74, 4, -94], '#6a4a2a', 5); ell(g, 16, -88, 12, 6, '#5fae55'); });
  def('cake', (g, c, a, s) => { rect(g, -44, -40, 88, 40, 6, '#f2d0a0'); rect(g, -32, -70, 64, 32, 6, '#f7a8c0'); rect(g, -3, -90, 6, 20, 2, a); ell(g, 0, -96, 5, 8, '#ffb347', { ink: 0 }); });
  def('pizza', (g) => { poly(g, [-44, -90, 44, -90, 0, 0], '#f6c945'); rect(g, -46, -98, 92, 14, 7, '#d99a4a'); for (const [x, y] of [[-16, -70], [14, -66], [0, -40]]) circ(g, x, y, 8, '#d0453a', { ink: 0 }); });
  def('sword', (g, c, a) => { poly(g, [-7, -30, -7, -90, 0, -100, 7, -90, 7, -30], '#dfe6ee'); rect(g, -22, -34, 44, 8, 3, '#e0a82e'); rect(g, -5, -26, 10, 24, 2, '#6a4a3a'); });
  def('shield', (g, c, a) => { P.shape(g, (k) => { k.moveTo(-40, -94); k.lineTo(40, -94); k.lineTo(40, -50); k.quadraticCurveTo(36, -14, 0, 0); k.quadraticCurveTo(-36, -14, -40, -50); k.closePath(); }, c, S(-40, -94, 80, 94)); star(g, 0, -56, 18, 8, 5, a); });
  def('crown', (g) => { poly(g, [-44, -10, -48, -80, -22, -50, 0, -90, 22, -50, 48, -80, 44, -10], '#f2c14e'); for (const x of [-24, 0, 24]) circ(g, x, -26, 6, '#e04a5a', { ink: 0 }); });
  def('flag', (g, c, a, s) => { rect(g, -30, -100, 5, 100, 2, '#6a5a4a'); const w = Math.sin(s.t * 6) * 4; P.shape(g, (k) => { k.moveTo(-25, -98); k.quadraticCurveTo(5, -104 + w, 40, -96); k.lineTo(40, -60); k.quadraticCurveTo(5, -66 - w, -25, -60); k.closePath(); }, c); });
  def('sign', (g, c, a) => { rect(g, -4, -60, 8, 60, 2, '#7a5236'); rect(g, -44, -98, 88, 46, 6, '#e8c48a'); rect(g, -32, -84, 64, 6, 3, c, { ink: 0 }); rect(g, -32, -70, 44, 6, 3, c, { ink: 0 }); });
  def('door', (g, c, a, s) => { rect(g, -30, -100, 60, 100, 3, '#3a2a20'); g.save(); g.translate(-26, 0); g.scale(1 - s.on * 0.75, 1); rect(g, 0, -96, 52, 96, 2, c, S(0, -96, 52, 96)); circ(g, 42, -48, 4, '#f2c14e'); g.restore(); });
  def('house', (g, c, a, s) => { rect(g, -40, -60, 80, 60, 2, '#f1e2c8', S(-40, -60, 80, 60)); poly(g, [-50, -58, 0, -100, 50, -58], c); rect(g, -10, -34, 20, 34, 2, '#7a5236'); rect(g, -32, -48, 16, 16, 2, s.on ? '#ffd27a' : '#a9d8f2'); rect(g, 16, -48, 16, 16, 2, s.on ? '#ffd27a' : '#a9d8f2'); });
  def('car bus', (g, c, a, s) => { rect(g, -50, -46, 100, 32, 10, c, S(-50, -46, 100, 32)); poly(g, [-28, -46, -16, -70, 20, -70, 32, -46], c); poly(g, [-20, -48, -12, -64, 16, -64, 24, -48], '#bfe3f5'); circ(g, -28, -14, 13, '#2a2a30'); circ(g, 28, -14, 13, '#2a2a30'); circ(g, -28, -14, 5, '#c0c4cc', { ink: 0 }); circ(g, 28, -14, 5, '#c0c4cc', { ink: 0 }); });
  def('train', (g, c, a) => { rect(g, -50, -70, 100, 54, 8, c, S(-50, -70, 100, 54)); for (let i = 0; i < 4; i++) rect(g, -42 + i * 22, -60, 16, 16, 2, '#bfe3f5'); for (let i = 0; i < 4; i++) circ(g, -36 + i * 24, -12, 10, '#2a2a30'); });
  def('bike', (g, c) => { for (const x of [-28, 28]) { g.strokeStyle = '#2a2a30'; g.lineWidth = 6; g.beginPath(); g.arc(x, -22, 20, 0, 7); g.stroke(); } line(g, [-28, -22, -6, -54, 20, -54, 28, -22], c, 5); line(g, [-6, -54, 0, -22, 20, -54], c, 5); line(g, [20, -54, 16, -68], '#2a2a30', 4); });
  def('rocket', (g, c, a, s) => { if (s.on > 0) poly(g, [-12, -14, 12, -14, 0, 20 + Math.sin(s.t * 30) * 6], '#ffb347', { ink: 0 }); poly(g, [-18, -40, -34, -10, -18, -14], a); poly(g, [18, -40, 34, -10, 18, -14], a); P.shape(g, (k) => { k.moveTo(0, -100); k.quadraticCurveTo(24, -70, 18, -14); k.lineTo(-18, -14); k.quadraticCurveTo(-24, -70, 0, -100); }, '#f4f4f8', S(-20, -100, 40, 86)); circ(g, 0, -62, 9, c); });
  def('boat', (g, c, a) => { poly(g, [-50, -30, 50, -30, 34, 0, -34, 0], c); rect(g, -2, -100, 4, 70, 1, '#6a4a3a'); poly(g, [4, -96, 40, -38, 4, -38], '#fffaf0'); });
  def('plane', (g, c, a) => { ell(g, 0, -50, 50, 12, '#f4f4f8'); poly(g, [-6, -50, 14, -50, -10, -14], c); poly(g, [-6, -50, 14, -50, -10, -86], c); poly(g, [-44, -54, -34, -54, -46, -76], a); });
  def('robot_arm', (g, c, a, s) => { rect(g, -30, -16, 60, 16, 4, '#5a6270'); const an = Math.sin(s.t * 2) * 0.3 * (0.3 + s.on); P.limb(g, [-0, -16, -10, -60, 20 + an * 30, -84], c, 12); circ(g, -10, -60, 9, a); });
  def('camera', (g, c) => { rect(g, -44, -70, 88, 60, 8, '#3a3f4a'); rect(g, -16, -82, 32, 14, 3, '#3a3f4a'); circ(g, 0, -40, 22, '#c0c4cc'); circ(g, 0, -40, 13, '#2a4a6a'); });
  def('microphone', (g, c) => { rect(g, -6, -50, 12, 50, 4, '#3a3f4a'); rect(g, -18, -98, 36, 52, 18, '#9aa0aa', S(-18, -98, 36, 52)); });
  def('guitar', (g, c) => { rect(g, -5, -100, 10, 60, 2, '#6a4a3a'); circ(g, 0, -24, 24, c); circ(g, 0, -48, 18, c); circ(g, 0, -32, 7, '#3a2a20', { ink: 0 }); });
  def('globe planet', (g, c, a, s) => { circ(g, 0, -50, 46, '#4a9ad8', S(-46, -96, 92, 92)); g.save(); g.beginPath(); g.arc(0, -50, 46, 0, 7); g.clip(); const o = (s.t * 10) % 100; for (const k of [-100, 0]) { blob(g, [k + o - 40, -80, k + o - 10, -84, k + o, -50, k + o - 30, -40], '#6fbf73', { ink: 0 }); blob(g, [k + o + 10, -40, k + o + 40, -44, k + o + 30, -14], '#6fbf73', { ink: 0 }); } g.restore(); });
  D.planet = (g, c, a) => { circ(g, 0, -50, 36, c, S(-36, -86, 72, 72)); g.strokeStyle = a; g.lineWidth = 6; g.beginPath(); g.ellipse(0, -50, 54, 12, -0.3, 0, 7); g.stroke(); };
  def('sun', (g, c, a, s) => { g.save(); g.translate(0, -50); g.rotate(s.t * 0.4); star(g, 0, 0, 50, 36, 12, '#ffb347'); g.restore(); circ(g, 0, -50, 32, '#ffd84a'); });
  def('moon', (g) => P.shape(g, (k) => { k.arc(0, -50, 44, 0.6, 5.7); k.quadraticCurveTo(-10, -50, 36, -25); k.closePath(); }, '#f3eed6'));
  def('cloud', (g) => { for (const [x, y, r] of [[-24, -40, 24], [6, -56, 32], [30, -38, 20]]) circ(g, x, y, r, '#ffffff'); rect(g, -46, -44, 92, 26, 13, '#ffffff', { ink: 0 }); });
  def('fire candle', (g, c, a, s) => { const f = Math.sin(s.t * 12) * 4; P.shape(g, (k) => { k.moveTo(0, -100 + f); k.quadraticCurveTo(50, -40, 20, 0); k.lineTo(-20, 0); k.quadraticCurveTo(-50, -40, 0, -100 + f); }, '#ff7a2f'); P.shape(g, (k) => { k.moveTo(0, -60 - f); k.quadraticCurveTo(26, -24, 10, 0); k.lineTo(-10, 0); k.quadraticCurveTo(-26, -24, 0, -60 - f); }, '#ffd84a', { ink: 0 }); });
  D.candle = (g, c, a, s) => { rect(g, -14, -70, 28, 70, 4, '#f4ecd8'); ell(g, 0, -82, 8, 13 + Math.sin(s.t * 10) * 2, '#ffb347'); };
  def('water_drop', (g) => P.shape(g, (k) => { k.moveTo(0, -100); k.quadraticCurveTo(44, -40, 30, -18); k.quadraticCurveTo(0, 14, -30, -18); k.quadraticCurveTo(-44, -40, 0, -100); }, '#4ab0e8', S(-34, -100, 68, 100)));
  def('lightning', (g) => poly(g, [10, -100, -30, -44, -4, -44, -14, 0, 32, -60, 4, -60], '#ffd84a'));
  def('magnet', (g) => { g.lineWidth = 22; g.strokeStyle = '#e04a3f'; g.beginPath(); g.arc(0, -50, 30, 0, Math.PI); g.stroke(); P.flat(g, -41, -96, 22, 46, '#e04a3f'); P.flat(g, 19, -96, 22, 46, '#e04a3f'); P.flat(g, -41, -100, 22, 16, '#dfe6ee'); P.flat(g, 19, -100, 22, 16, '#dfe6ee'); });
  def('battery', (g, c, a, s) => { rect(g, -12, -100, 24, 10, 2, '#9aa0aa'); rect(g, -28, -90, 56, 90, 8, '#3a3f4a'); const f = s.fill || 0.6; rect(g, -20, -8 - 74 * f, 40, 74 * f, 4, f > 0.3 ? '#6fd36f' : '#e85a4a', { ink: 0 }); });
  def('microscope', (g, c) => { rect(g, -36, -10, 72, 10, 3, '#3a3f4a'); P.limb(g, [20, -10, 26, -50, 6, -80], c, 10); P.limb(g, [-10, -50, 10, -96], '#dfe6ee', 14); rect(g, -30, -36, 40, 6, 2, '#3a3f4a'); });
  def('telescope', (g, c) => { line(g, [0, -50, -26, 0], '#5a4a3a', 5); line(g, [0, -50, 26, 0], '#5a4a3a', 5); g.save(); g.translate(0, -56); g.rotate(-0.5); rect(g, -40, -10, 80, 20, 4, c); g.restore(); });
  def('brain', (g) => { blob(g, [-46, -40, -40, -80, 0, -96, 40, -80, 46, -40, 20, -14, -20, -14], '#f2a0b4', S(-46, -96, 92, 82)); line(g, [0, -92, 0, -18], '#c96a84', 3); line(g, [-30, -60, -14, -50, -26, -36], '#c96a84', 3); line(g, [30, -64, 14, -52, 28, -38], '#c96a84', 3); });
  def('dna', (g, c, a, s) => { for (let i = 0; i < 10; i++) { const y = -6 - i * 10, w = Math.sin(i * 0.7 + s.t * 2) * 24; line(g, [-w, y, w, y], '#c0c4cc', 3); circ(g, -w, y, 5, c, { ink: 0 }); circ(g, w, y, 5, a, { ink: 0 }); } });
  def('atom', (g, c, a, s) => { g.strokeStyle = c; g.lineWidth = 4; for (let i = 0; i < 3; i++) { g.beginPath(); g.ellipse(0, -50, 46, 16, i * 1.05 + s.t * 0.5, 0, 7); g.stroke(); } circ(g, 0, -50, 10, a); });
  def('pill', (g, c) => { g.save(); g.translate(0, -50); g.rotate(-0.6); rect(g, -44, -18, 88, 36, 18, '#ffffff'); rect(g, -44, -18, 44, 36, 18, c); g.restore(); });
  def('lock', (g, c, a, s) => { g.strokeStyle = '#9aa0aa'; g.lineWidth = 10; g.beginPath(); g.arc(0, -60 - s.on * 14, 20, Math.PI, 0); g.stroke(); rect(g, -34, -62, 68, 60, 8, '#f2c14e', S(-34, -62, 68, 60)); circ(g, 0, -34, 7, '#5a4a2a', { ink: 0 }); });
  def('chest', (g, c, a, s) => { rect(g, -44, -50, 88, 50, 4, '#8a5a3a'); if (s.on > 0.2) P.glow(g, 0, -56, 50, '#ffd84a', 0.7 * s.on); g.save(); g.translate(0, -50 - s.on * 20); rect(g, -46, -24, 92, 26, 12, '#a06a44'); g.restore(); rect(g, -8, -56, 16, 18, 3, '#f2c14e'); });
  def('ladder', (g) => { rect(g, -24, -100, 7, 100, 2, '#a06a44'); rect(g, 17, -100, 7, 100, 2, '#a06a44'); for (let i = 0; i < 5; i++) rect(g, -20, -90 + i * 19, 40, 6, 2, '#b07a50'); });
  def('bridge', (g, c) => { rect(g, -50, -50, 100, 10, 2, c); g.strokeStyle = c; g.lineWidth = 6; g.beginPath(); g.arc(0, 0, 40, Math.PI, 0); g.stroke(); rect(g, -50, -50, 10, 50, 2, c); rect(g, 40, -50, 10, 50, 2, c); });
  def('mountain volcano', (g, c, a, s) => { poly(g, [-50, 0, -8, -96, 8, -96, 50, 0], '#8a7a8a', S(-50, -96, 100, 96)); poly(g, [-20, -68, -8, -96, 8, -96, 20, -68, 8, -74, 0, -66, -8, -74], '#ffffff', { ink: 0 }); });
  D.volcano = (g, c, a, s) => { if (s.on > 0) for (let i = 0; i < 4; i++) circ(g, Math.sin(i + s.t) * 10, -100 - i * 14 - ((s.t * 20) % 14), 10 + i * 3, 'rgba(120,110,120,0.7)', { ink: 0 }); poly(g, [-50, 0, -12, -90, 12, -90, 50, 0], '#6a5a5a', S(-50, -90, 100, 90)); poly(g, [-12, -90, 12, -90, 6, -60, 0, -70, -6, -56], '#ff7a2f', { ink: 0 }); };
  def('factory', (g, c, a, s) => { rect(g, 20, -100, 14, 60, 2, '#7a7f8a'); if (s.on > 0) circ(g, 27 + Math.sin(s.t) * 6, -112 - ((s.t * 15) % 20), 10, 'rgba(200,200,210,0.7)', { ink: 0 }); poly(g, [-50, 0, -50, -50, -26, -66, -26, -50, -2, -66, -2, -50, 50, -50, 50, 0], c, S(-50, -66, 100, 66)); for (let i = 0; i < 4; i++) rect(g, -42 + i * 22, -36, 14, 14, 2, '#ffe08a', { ink: 0 }); });
  def('tower', (g, c, a) => { rect(g, -22, -100, 44, 100, 2, c, S(-22, -100, 44, 100)); for (let r = 0; r < 6; r++) for (let k = 0; k < 2; k++) rect(g, -14 + k * 18, -92 + r * 15, 10, 9, 1, '#ffe08a', { ink: 0 }); });
  def('satellite', (g, c, a) => { rect(g, -50, -62, 30, 24, 2, '#4a7ad8'); rect(g, 20, -62, 30, 24, 2, '#4a7ad8'); rect(g, -16, -70, 32, 40, 5, '#e0c070'); line(g, [0, -70, 0, -90], '#9aa0aa', 3); circ(g, 0, -92, 5, a); });
  def('chart', (g, c, a, s) => { rect(g, -48, -96, 96, 92, 6, '#fffaf0'); const f = s.fill || 0.7; for (let i = 0; i < 4; i++) { const h = (20 + i * 16) * f; rect(g, -36 + i * 19, -14 - h, 13, h, 2, i % 2 ? a : c, { ink: 0 }); } });
  def('pencil', (g, c) => { g.save(); g.translate(0, -50); g.rotate(0.6); rect(g, -9, -46, 18, 76, 2, '#f6c945'); poly(g, [-9, 30, 9, 30, 0, 48], '#f1d3a8'); rect(g, -9, -52, 18, 10, 3, '#f08aa0'); g.restore(); });
  def('hammer wrench', (g, c) => { rect(g, -6, -80, 12, 80, 3, '#a06a44'); rect(g, -30, -98, 60, 22, 4, '#8a909a'); });
  D.wrench = (g) => { rect(g, -7, -80, 14, 80, 6, '#9aa0aa'); circ(g, 0, -84, 18, '#9aa0aa'); rect(g, -6, -104, 12, 18, 2, '#ffffff', { ink: 0 }); };
  def('umbrella', (g, c) => { line(g, [0, -70, 0, -6], '#3a3f4a', 4); P.shape(g, (k) => { k.arc(0, -60, 48, Math.PI, 0); k.closePath(); }, c, S(-48, -108, 96, 48)); });
  def('lamp', (g, c, a, s) => { if (s.on > 0) P.glow(g, 0, -70, 70, '#ffe08a', 0.6 * s.on); rect(g, -3, -70, 6, 66, 2, '#3a3f4a'); rect(g, -18, -6, 36, 6, 3, '#3a3f4a'); poly(g, [-16, -100, 16, -100, 28, -66, -28, -66], s.on > 0 ? '#ffe08a' : c); });
  def('barrel', (g) => { rect(g, -30, -90, 60, 90, 14, '#a06a44', S(-30, -90, 60, 90)); rect(g, -30, -70, 60, 6, 0, '#5a5a60', { ink: 0 }); rect(g, -30, -26, 60, 6, 0, '#5a5a60', { ink: 0 }); });
  def('tent', (g, c) => { poly(g, [-50, 0, 0, -90, 50, 0], c, S(-50, -90, 100, 90)); poly(g, [-14, 0, 0, -40, 14, 0], '#3a2a20', { ink: 0 }); });
  def('egg', (g) => ell(g, 0, -46, 32, 44, '#fbf3e4', S(-32, -90, 64, 88)));
  def('fish', (g, c, a, s) => { poly(g, [24, -50, 50, -72, 50, -28], a); ell(g, -6, -50, 38, 24, c, S(-44, -74, 76, 48)); circ(g, -26, -56, 5, '#ffffff'); circ(g, -26, -56, 2.5, '#000000', { ink: 0 }); });
  def('bird', (g, c, a, s) => { ell(g, 0, -46, 32, 26, c, S(-32, -72, 64, 52)); circ(g, 22, -66, 18, c); poly(g, [38, -68, 52, -62, 38, -58], '#f6a945'); circ(g, 26, -70, 3.5, '#000000', { ink: 0 }); ell(g, -8, -50 - Math.sin(s.t * 14) * 8, 20, 10, P.shade(c, -0.2)); });
  def('bug', (g, c) => { ell(g, 0, -40, 36, 28, '#e04a3f'); line(g, [0, -68, 0, -12], '#2a2030', 3); circ(g, 0, -70, 14, '#2a2030'); for (const [x, y] of [[-16, -46], [16, -46], [-12, -28], [12, -28]]) circ(g, x, y, 5, '#2a2030', { ink: 0 }); });
  def('cell virus', (g, c, a, s) => { circ(g, 0, -50, 44, P.mix(c, '#ffffff', 0.5)); circ(g, 6, -52, 16, c); for (let i = 0; i < 5; i++) circ(g, Math.cos(i * 1.3 + s.t) * 30, -50 + Math.sin(i * 1.3 + s.t) * 30, 4, a, { ink: 0 }); });
  D.virus = (g, c, a, s) => { for (let i = 0; i < 10; i++) { const an = i * 0.628 + s.t * 0.3; line(g, [Math.cos(an) * 28, -50 + Math.sin(an) * 28, Math.cos(an) * 44, -50 + Math.sin(an) * 44], c, 4); circ(g, Math.cos(an) * 45, -50 + Math.sin(an) * 45, 5, a, { ink: 0 }); } circ(g, 0, -50, 32, c, S(-32, -82, 64, 64)); };
  def('eye', (g, c) => { P.shape(g, (k) => { k.moveTo(-48, -50); k.quadraticCurveTo(0, -100, 48, -50); k.quadraticCurveTo(0, 0, -48, -50); }, '#ffffff'); circ(g, 0, -50, 18, c); circ(g, 0, -50, 8, '#1a1a1a', { ink: 0 }); });
  def('hand', (g) => { rect(g, -26, -56, 52, 54, 16, '#f1c27d'); for (let i = 0; i < 4; i++) rect(g, -26 + i * 13, -96 + (i % 3) * 6, 12, 50, 6, '#f1c27d'); });
  def('question', (g, c) => { g.font = P.font(110, 900); g.textAlign = 'center'; g.lineWidth = 8; g.strokeStyle = P.look.inkColor; g.strokeText('?', 0, -8); g.fillStyle = c; g.fillText('?', 0, -8); });
  def('check', (g) => { circ(g, 0, -50, 46, '#4fbf6a'); line(g, [-22, -50, -6, -32, 24, -68], '#ffffff', 11); });
  def('arrow', (g, c) => poly(g, [-48, -62, 10, -62, 10, -86, 50, -50, 10, -14, 10, -38, -48, -38], c));
  def('target', (g) => { circ(g, 0, -50, 46, '#e04a3f'); circ(g, 0, -50, 32, '#ffffff'); circ(g, 0, -50, 18, '#e04a3f'); circ(g, 0, -50, 6, '#ffffff', { ink: 0 }); });
  def('scale', (g, c, a, s) => { rect(g, -3, -90, 6, 86, 2, '#c9a227'); rect(g, -24, -8, 48, 8, 3, '#c9a227'); const tilt = Math.sin(s.t * 1.5) * 6; line(g, [-40, -80 + tilt, 40, -80 - tilt], '#c9a227', 5); for (const sd of [-1, 1]) { const y = -80 - sd * tilt; line(g, [sd * 40, y, sd * 40, y + 30], '#c9a227', 2); P.shape(g, (k) => { k.arc(sd * 40, y + 30, 14, 0, Math.PI); k.closePath(); }, '#e0b84a'); } });
  def('hourglass', (g, c, a, s) => { rect(g, -32, -100, 64, 8, 2, '#8a5a3a'); rect(g, -32, -8, 64, 8, 2, '#8a5a3a'); poly(g, [-26, -92, 26, -92, 3, -50, 26, -8, -26, -8, -3, -50], '#e8f4f8'); const f = s.fill || 0.5; poly(g, [-22, -10, 22, -10, 0, -10 - 30 * f], '#e8b85a', { ink: 0 }); poly(g, [-20 * (1 - f), -60 - 28 * (1 - f), 20 * (1 - f), -60 - 28 * (1 - f), 0, -54], '#e8b85a', { ink: 0 }); });
  def('compass', (g, c, a, s) => { circ(g, 0, -50, 44, '#e0b84a'); circ(g, 0, -50, 36, '#fffaf0'); g.save(); g.translate(0, -50); g.rotate(Math.sin(s.t) * 0.4); poly(g, [0, -30, 7, 0, -7, 0], '#e04a3f'); poly(g, [0, 30, 7, 0, -7, 0], '#5a6270'); g.restore(); });
  def('anchor', (g) => { line(g, [0, -84, 0, -10], '#5a6270', 9); line(g, [-20, -70, 20, -70], '#5a6270', 8); g.strokeStyle = '#5a6270'; g.lineWidth = 9; g.beginPath(); g.arc(0, -40, 34, 0.2, Math.PI - 0.2); g.stroke(); circ(g, 0, -90, 8, '#ffffff'); });
  def('pipe', (g, c, a, s) => { rect(g, -50, -64, 100, 28, 4, '#9aa8b8', S(-50, -64, 100, 28)); rect(g, -50, -70, 12, 40, 2, '#7a8898'); rect(g, 38, -70, 12, 40, 2, '#7a8898'); if (s.on > 0) for (let i = 0; i < 4; i++) circ(g, -40 + ((i * 25 + s.t * 60) % 80), -50, 5, a, { ink: 0 }); });
  def('solar_panel', (g) => { rect(g, -4, -40, 8, 40, 2, '#7a808a'); poly(g, [-46, -40, 46, -40, 34, -90, -34, -90], '#2f5aa8'); for (let i = 1; i < 4; i++) line(g, [-46 + i * 23, -40, -34 + i * 17, -90], '#9ab8f0', 2); line(g, [-40, -65, 40, -65], '#9ab8f0', 2); });
  def('wind_turbine', (g, c, a, s) => { poly(g, [-4, 0, -2, -70, 2, -70, 4, 0], '#f4f4f8'); g.save(); g.translate(0, -70); g.rotate(s.t * 3); for (let i = 0; i < 3; i++) { g.rotate(2.094); poly(g, [0, 0, 4, -6, 0, -30, -3, -6], '#ffffff'); } g.restore(); circ(g, 0, -70, 4, '#c0c4cc'); });
  def('robot_toy', (g, c, a, s) => { rect(g, -24, -56, 48, 44, 8, c); rect(g, -20, -92, 40, 32, 8, '#dfe6ee'); circ(g, -8, -76, 5, a, { ink: 0 }); circ(g, 8, -76, 5, a, { ink: 0 }); line(g, [0, -92, 0, -100], '#5a6270', 3); rect(g, -18, -12, 12, 12, 2, '#5a6270'); rect(g, 6, -12, 12, 12, 2, '#5a6270'); });
  def('game_controller', (g, c, a) => { rect(g, -48, -70, 96, 46, 22, c); line(g, [-30, -47, -14, -47], '#ffffff', 5); line(g, [-22, -55, -22, -39], '#ffffff', 5); circ(g, 20, -52, 5, a, { ink: 0 }); circ(g, 30, -42, 5, '#ffffff', { ink: 0 }); });
  def('headphones', (g, c) => { g.strokeStyle = '#3a3f4a'; g.lineWidth = 9; g.beginPath(); g.arc(0, -50, 38, Math.PI, 0); g.stroke(); rect(g, -48, -54, 20, 40, 8, c); rect(g, 28, -54, 20, 40, 8, c); });
  def('speaker', (g, c, a, s) => { rect(g, -30, -96, 60, 96, 8, '#3a3f4a'); circ(g, 0, -36, 20 + Math.sin(s.t * 20) * 2 * s.on, '#7a808a'); circ(g, 0, -74, 9, '#7a808a'); });
  def('shopping_cart', (g, c) => { poly(g, [-40, -80, 44, -80, 34, -36, -30, -36], '#dfe6ee'); line(g, [-50, -92, -40, -80], '#5a6270', 5); line(g, [-30, -36, -26, -20, 34, -20], '#5a6270', 5); circ(g, -20, -10, 8, '#2a2a30'); circ(g, 28, -10, 8, '#2a2a30'); });
  def('dumbbell', (g, c) => { rect(g, -40, -54, 80, 8, 3, '#9aa0aa'); rect(g, -48, -74, 16, 48, 4, c); rect(g, 32, -74, 16, 48, 4, c); });
  def('bench', (g, c, a) => { rect(g, -42, -38, 10, 38, 2, '#3a3f4a'); rect(g, 32, -38, 10, 38, 2, '#3a3f4a'); rect(g, -50, -48, 100, 14, 5, c, S(-50, -48, 100, 14)); rect(g, -44, -52, 88, 6, 3, a, { ink: 0 }); });
  def('lantern', (g, c, a, s) => { g.strokeStyle = '#3a3f4a'; g.lineWidth = 4; g.beginPath(); g.arc(0, -82, 16, Math.PI, 0); g.stroke(); if (s.on > 0) P.glow(g, 0, -48, 72, '#ffd84d', 0.65 * Math.max(0.4, s.on)); rect(g, -22, -76, 44, 10, 3, '#3a3f4a'); poly(g, [-20, -66, 20, -66, 16, -12, -16, -12], P.mix('#ffeaa0', '#ffd84d', Math.max(0.35, s.on)), S(-20, -66, 40, 54)); rect(g, -24, -12, 48, 12, 3, '#3a3f4a'); ell(g, 0, -34, 7, 13 + Math.sin(s.t * 8) * 2, '#ff9f1c', { ink: 0 }); });
  def('fish', (g, c, a, s) => { const w = Math.sin(s.t * 6) * 5; poly(g, [-28, -50, -50, -70 + w, -44, -50 + w, -50, -30 + w], a); ell(g, 4, -50, 34, 20, c, S(-30, -70, 68, 40)); poly(g, [-4, -68, 12, -84, 18, -66], a); circ(g, 22, -54, 4, '#ffffff', { ink: 1 }); circ(g, 23, -54, 2, '#1a1420', { ink: 0 }); });
  def('submarine', (g, c, a, s) => { rect(g, -10, -86, 20, 26, 4, P.shade(c, -0.15)); rect(g, 2, -98, 6, 14, 2, '#3a3f4a'); rect(g, 2, -98, 14, 5, 2, '#3a3f4a'); poly(g, [-48, -44, -62, -58, -62, -30], a); ell(g, 0, -44, 50, 24, c, S(-50, -68, 100, 48)); for (const px of [-20, 0, 20]) { circ(g, px, -44, 8, '#3a3f4a'); circ(g, px, -44, 5, s.on > 0 ? '#ffd84d' : '#a9e2f3', { ink: 0 }); } });
  def('jellyfish', (g, c, a, s) => { for (let i = -2; i <= 2; i++) { const wx = Math.sin(s.t * 4 + i) * 6; line(g, [i * 10, -52, i * 10 + wx, -28, i * 8 - wx, -6], P.alpha(a, 0.85), 4); } P.shape(g, (k) => { k.arc(0, -54, 30, Math.PI, 0); k.quadraticCurveTo(0, -46, -30, -54); k.closePath(); }, c, S(-30, -84, 60, 36)); ell(g, -10, -66, 8, 5, 'rgba(255,255,255,0.4)', { ink: 0, paper: false }); });
  def('shoe', (g, c) => { P.shape(g, (k) => { k.moveTo(-44, -10); k.lineTo(-44, -60); k.lineTo(-10, -60); k.quadraticCurveTo(0, -36, 44, -30); k.lineTo(46, -10); k.closePath(); }, c); rect(g, -46, -14, 94, 12, 5, '#ffffff'); });
  def('hat', (g, c, a) => { ell(g, 0, -20, 50, 12, c); rect(g, -28, -76, 56, 56, 10, c); rect(g, -28, -36, 56, 10, 0, a, { ink: 0 }); });
  def('glasses', (g) => { g.strokeStyle = '#2a2030'; g.lineWidth = 6; for (const x of [-22, 22]) { g.beginPath(); g.arc(x, -50, 17, 0, 7); g.stroke(); } line(g, [-5, -52, 5, -52], '#2a2030', 5); });

  def('seed', (g, c) => { P.shape(g, (k) => { k.moveTo(0, -96); k.bezierCurveTo(50, -60, 40, 0, 0, 0); k.bezierCurveTo(-40, 0, -50, -60, 0, -96); }, c, S(-40, -96, 80, 96)); line(g, [0, -80, 6, -20], P.shade(c, 0.35), 4); });
  def('leaf', (g) => { P.shape(g, (k) => { k.moveTo(-30, -6); k.quadraticCurveTo(-50, -80, 40, -96); k.quadraticCurveTo(50, -20, -30, -6); }, '#5fae55'); line(g, [-36, 0, 30, -86], '#3f8a45', 4); });
  def('wheel', (g, c, a, s) => { g.save(); g.translate(0, -50); g.rotate(s.t * (0.5 + s.on * 4)); circ(g, 0, 0, 46, '#2a2a30'); circ(g, 0, 0, 30, '#c0c4cc'); for (let i = 0; i < 5; i++) { const an = i * 1.2566; line(g, [0, 0, Math.cos(an) * 28, Math.sin(an) * 28], '#7a808a', 6); } circ(g, 0, 0, 9, c); g.restore(); });
  def('bus', (g, c, a) => { rect(g, -50, -78, 100, 64, 8, c, S(-50, -78, 100, 64)); for (let i = 0; i < 4; i++) rect(g, -44 + i * 22, -70, 18, 20, 3, '#bfe3f5'); rect(g, -50, -40, 100, 6, 0, a, { ink: 0 }); for (const x of [-30, 30]) { circ(g, x, -13, 12, '#2a2a30'); circ(g, x, -13, 5, '#c0c4cc', { ink: 0 }); } });
  def('planet', (g, c, a) => { circ(g, 0, -50, 36, c, S(-36, -86, 72, 72)); g.strokeStyle = a; g.lineWidth = 6; g.beginPath(); g.ellipse(0, -50, 52, 12, -0.3, 0, Math.PI); g.stroke(); });
  def('candle', (g, c, a, s) => { rect(g, -16, -66, 32, 66, 4, '#f6ecd8', S(-16, -66, 32, 66)); line(g, [0, -66, 0, -74], '#2a2030', 3); const f = Math.sin(s.t * 12) * 3; P.shape(g, (k) => { k.moveTo(f, -100); k.quadraticCurveTo(16, -80, 0, -72); k.quadraticCurveTo(-16, -80, f, -100); }, '#ffb43a', { ink: 0 }); });
  def('volcano', (g, c, a, s) => { poly(g, [-50, 0, -12, -80, 12, -80, 50, 0], '#6a5a5a', S(-50, -80, 100, 80)); poly(g, [-12, -80, 12, -80, 18, -60, 8, -66, 2, -40, -6, -64, -16, -58], '#ff7a2f', { ink: 0 }); for (let i = 0; i < 3; i++) { const q = (s.t * 0.6 + i / 3) % 1; P.disc(g, Math.sin(i * 2) * 8, -86 - q * 30, 6 + q * 8, `rgba(90,80,90,${0.6 * (1 - q)})`); } });
  def('wrench', (g) => { rect(g, -7, -76, 14, 76, 5, '#9aa0aa'); circ(g, 0, -82, 18, '#9aa0aa'); rect(g, -7, -102, 14, 20, 2, '#e8e8ee', { ink: 0 }); });
  def('virus', (g, c, a, s) => { g.save(); g.translate(0, -50); g.rotate(s.t * 0.5); for (let i = 0; i < 10; i++) { const an = i * 0.628; line(g, [0, 0, Math.cos(an) * 42, Math.sin(an) * 42], a, 5); circ(g, Math.cos(an) * 44, Math.sin(an) * 44, 6, a); } circ(g, 0, 0, 30, c, S(-30, -30, 60, 60)); g.restore(); });
  def('bottle', (g, c, a, s) => { rect(g, -8, -100, 16, 10, 2, a); P.shape(g, (k) => { k.moveTo(-8, -90); k.lineTo(8, -90); k.lineTo(8, -74); k.quadraticCurveTo(24, -66, 24, -50); k.lineTo(24, -4); k.lineTo(-24, -4); k.lineTo(-24, -50); k.quadraticCurveTo(-24, -66, -8, -74); k.closePath(); }, '#d8eef5'); const f = 10 + 40 * (s.fill || 0.5); rect(g, -21, -6 - f, 42, f, 2, c, { ink: 0 }); });
  def('crate', (g) => { rect(g, -44, -88, 88, 88, 3, '#b8844e', S(-44, -88, 88, 88)); rect(g, -34, -78, 68, 68, 2, '#a0703e'); line(g, [-34, -78, 34, -10], '#c8945e', 8); });
  def('box', (g, c, a, s) => { rect(g, -40, -70, 80, 70, 3, '#c89a62', S(-40, -70, 80, 70)); g.save(); g.translate(-40, -70); g.rotate(-s.on * 1.1); rect(g, 0, -8, 80, 10, 2, '#d8aa72'); g.restore(); rect(g, -8, -70, 16, 26, 0, '#e8d0a0', { ink: 0 }); });
  def('basket', (g, c) => { g.strokeStyle = '#a0703e'; g.lineWidth = 6; g.beginPath(); g.arc(0, -50, 34, Math.PI, 0); g.stroke(); poly(g, [-46, -50, 46, -50, 36, 0, -36, 0], '#c8945e'); for (let i = 1; i < 3; i++) line(g, [-42 + i * 3, -50 + i * 16, 42 - i * 3, -50 + i * 16], '#a0703e', 3); });
  def('ticket', (g, c, a) => { rect(g, -48, -76, 96, 52, 6, c); line(g, [20, -72, 20, -28], '#ffffff', 3); star(g, -14, -50, 14, 6, 5, '#ffffff', { ink: 0 }); });
  def('medal', (g, c) => { poly(g, [-20, -100, 0, -100, 8, -60, -8, -60], c); poly(g, [20, -100, 0, -100, -8, -60, 8, -60], P.shade(c, -0.2)); circ(g, 0, -34, 32, '#f2c14e'); star(g, 0, -34, 16, 7, 5, '#d9a22a', { ink: 0 }); });
  def('computer', (g, c, a, s) => { rect(g, -44, -96, 88, 62, 5, '#2f3440'); rect(g, -38, -90, 76, 50, 2, P.mix('#4a5a70', a, 0.4 + s.on * 0.6), { ink: 0 }); rect(g, -6, -34, 12, 16, 1, '#7a808a'); rect(g, -20, -20, 40, 6, 2, '#7a808a'); rect(g, -40, -10, 80, 10, 2, '#b8bec8'); });
  def('desk', (g, c, a) => { rect(g, -46, -60, 8, 60, 2, P.shade(c, -0.2)); rect(g, 10, -60, 36, 60, 2, P.shade(c, -0.1)); for (let i = 0; i < 3; i++) line(g, [22, -48 + i * 18, 34, -48 + i * 18], a, 3); rect(g, -50, -68, 100, 10, 3, c); });

  // Custom props are a list of named parts in a 0..100 box (y down).
  function custom(g, prop, s) {
    for (const part of prop.parts || []) {
      const x = part.x - 50, y = part.y - 100, w = part.w, h = part.h;
      g.save();
      const px = x + w / 2, py = y + h / 2;
      if (part.motion && part.motion !== 'none') {
        g.translate(px, py);
        const k = 0.4 + s.on * 0.6;
        if (part.motion === 'spin') g.rotate(s.t * 3 * k);
        if (part.motion === 'swing') g.rotate(Math.sin(s.t * 4) * 0.35 * k);
        if (part.motion === 'bob') g.translate(0, Math.sin(s.t * 4) * 5 * k);
        if (part.motion === 'pulse') { const q = 1 + Math.sin(s.t * 6) * 0.1 * k; g.scale(q, q); }
        if (part.motion === 'slide') g.translate(Math.sin(s.t * 3) * 8 * k, 0);
        g.translate(-px, -py);
      }
      if (part.rotate) { g.translate(px, py); g.rotate((part.rotate * Math.PI) / 180); g.translate(-px, -py); }
      const col = part.color;
      switch (part.shape) {
        case 'ellipse': ell(g, px, py, w / 2, h / 2, col, S(x, y, w, h)); break;
        case 'triangle': poly(g, [px, y, x + w, y + h, x, y + h], col); break;
        case 'line': line(g, [x, y, x + w, y + h], col, Math.max(2, part.thickness || 5)); break;
        case 'star': star(g, px, py, Math.min(w, h) / 2, Math.min(w, h) / 4.5, 5, col); break;
        case 'polygon': if (part.points && part.points.length >= 6) poly(g, part.points.map((v, i) => (i % 2 ? v - 100 : v - 50)), col); break;
        default: rect(g, x, y, w, h, Math.min(w, h) * (part.round || 0.15), col, S(x, y, w, h));
      }
      g.restore();
    }
  }

  // Props drawn without their own on or fill state get a visible response here.
  const OWN_ON = new Set('phone laptop computer screen tv cup gift box lightbulb gear wheel door house rocket robot_arm lock chest factory lamp pipe speaker'.split(' '));
  const OWN_FILL = new Set('bottle flask plant flower battery chart hourglass'.split(' '));
  const STILL = new Set(['table', 'desk', 'counter', 'chair', 'sofa', 'bed', 'shelf']);

  function draw(g, prop, x, y, size, s) {
    g.save();
    g.translate(x, y);
    const k = size / 100;
    g.scale(k * (s.flip || 1), k);
    const prevInk = P.look.ink;
    P.look.ink = prevInk / Math.max(0.6, k) * 0.9;
    const custom_ = prop.kind === 'custom' && prop.parts && prop.parts.length;
    const on = s.on || 0, fillK = s.fillK || 0;
    const moves = on > 0.01 && !OWN_ON.has(prop.kind);
    const fills = fillK > 0.01 && !OWN_FILL.has(prop.kind);
    if (moves) P.glow(g, 0, -50, 80, prop.accent, 0.45 * on);
    g.save();
    if (moves && !STILL.has(prop.kind) && prop.cls !== 'large' && prop.cls !== 'furniture') {
      g.translate(0, -50); g.rotate(Math.sin((s.t || 0) * 7) * 0.06 * on);
      const q = 1 + 0.08 * on; g.scale(q, q); g.translate(0, 50);
    }
    if (fills) g.scale(0.92 + 0.16 * fillK, 0.8 + 0.3 * fillK);
    const lit = (hex) => (moves || fills) ? P.mix(hex, '#fff3c4', 0.22 * Math.max(moves ? on : 0, fills ? fillK : 0)) : hex;
    if (custom_) {
      custom(g, (moves || fills) ? { ...prop, parts: prop.parts.map((p) => ({ ...p, color: lit(p.color) })) } : prop, s);
    } else (D[prop.kind] || D.box)(g, lit(prop.color), lit(prop.accent), s);
    g.restore();
    if (moves) {
      for (let i = 0; i < 3; i++) {
        const a = (s.t || 0) * 3 + i * 2.1;
        P.disc(g, Math.cos(a) * 58, -50 + Math.sin(a) * 50, 5 * on, prop.accent);
      }
    }
    if (fills && fillK < 1) rect(g, -40, 6, 80 * fillK, 8, 4, prop.accent, { ink: 0 });
    P.look.ink = prevInk;
    g.restore();
  }

  P.props = { draw, kinds: Object.keys(D) };
})(typeof window !== 'undefined' ? window : globalThis);
