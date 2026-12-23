/* Silnik obrazu: z projektu i czasu robi klatkę. Ten sam kod rysuje podgląd, miniatury, klatki dla Claude i eksport. */
import * as M from "./model.js"; import { GL, TRANS, FX, BLEND, GKEYS, rgb, parseCube } from "./gl.js"; import { Frames, mediaURL } from "./media.js"; import * as V from "./vision.js"; import * as G from "./gfx.js";
const { clamp } = M; export const GRADE0 = Object.fromEntries(GKEYS.map(k => [k, 0]));
const is2D = c => c.kind === "text" || c.kind === "gfx" || c.kind === "solid"; const needCut = c => !!c.cut?.on;

export class Engine {
  constructor(canvas) { this.gl = new GL(canvas); this.fr = new Frames(); this.cv = document.createElement("canvas"); this.x = this.cv.getContext("2d"); this.luts = new Map(); this.hold = new Map(); this.boxes = new Map(); this.errors = new Map(); this.env = { asset: n => { const i = this.fr.image("/api/assets/" + encodeURIComponent(n)); return i.bmp; } }; this.drop = r => { const gl = this.gl.gl; if (r.tex) gl.deleteTexture(r.tex); if (r.mask) { gl.deleteTexture(r.mask.raw); this.gl.free(r.mask.t); } r.tex = r.mask = null; r.tv = -1; }; }
  setProject(pid) { this.fr.reset(this.drop); this.hold.forEach(h => this.gl.gl.deleteTexture(h.tex)); this.hold.clear(); this.pid = pid; this.errors.clear(); this.boxes.clear(); this.dirty(); }
  dirty() { this.cap = null; }
  forget(mid) { this.fr.forget(this.pid, mid, this.drop); this.errors.delete(mid); }
  caps(P) { if (!this.cap) { const w = M.timelineWords(P), C = P.captions; this.cap = { ch: C.on ? M.chunks(P, w) : [], keys: C.on ? M.keyGroups(P, w) : [] }; } return this.cap; }

  /* Co widać w chwili t: od dołu do góry. Element to klip albo przejście {a, b, p}. */
  scene(P, t) {
    const out = []; for (const tr of P.tracks) { if (tr.kind !== "v" || tr.hide) continue; const cs = P.clips.filter(c => c.track === tr.id && c.kind !== "audio"); let hit = null;
      for (const c of cs) { const w = M.transitionWin(P, c); if (w && t >= w.t0 && t < w.t1) { hit = { a: w.a, b: w.b, p: (t - w.t0) / (w.t1 - w.t0), type: w.type }; break; } }
      if (!hit) { const c = cs.find(c => t >= c.t - 1e-6 && t < M.end(c) - 1e-6); if (c) hit = { c }; } if (hit) out.push(hit); }
    return out;
  }
  clipsAt(P, t) { return this.scene(P, t).flatMap(i => i.c ? [i.c] : [i.a, i.b]); }
  src(P, c, t) { const m = P.media[c.media]; return clamp(M.srcTime(c, t), 0, Math.max(0, (m?.dur || 0) - .5 / (m?.fps || 30))); }
  rd(c) { return this.fr.reader(this.pid, c.id, c.media); }
  img(c) { return this.fr.image(mediaURL(this.pid, c.media)); }
  wantsMask(P, t) { const C = P.captions; return !!((C.on && C.keyBehind && this.caps(P).keys.some(k => t >= k.t0 - .1 && t < k.t1)) || this.clipsAt(P, t).some(c => c.behind)); }
  assets(P, cs) { // czcionki, LUT-y, loga
    const w = []; for (const c of cs) { for (const [f, g] of G.fontsOf(c)) w.push(G.needFont(f, g)); for (const n of G.imagesOf(c)) w.push(this.fr.image("/api/assets/" + encodeURIComponent(n)).ready.catch(() => { })); if (c.grade?.lut) w.push(this.lut(c.grade.lut)); if (needCut(c)) w.push(V.loadSeg()); }
    const C = P.captions; if (C.on) { w.push(G.needFont(C.font, C.font === "Montserrat" ? C.weight : 0)); if (this.caps(P).keys.length) { w.push(G.needFont(C.keyFont)); if (C.keyBehind) w.push(V.loadSeg()); } } return w.filter(Boolean);
  }
  lut(n) { let l = this.luts.get(n); if (l) return l.tex ? null : l.p; l = {}; l.p = fetch("/api/assets/" + encodeURIComponent(n)).then(r => r.text()).then(s => { const { size, data } = parseCube(s); l.tex = this.gl.lut(size, data); }).catch(e => { l.err = e; }); this.luts.set(n, l); return l.p; }

  /* Czeka, aż wszystkie klatki potrzebne w chwili t będą dokładnie gotowe. */
  async prepare(P, t) {
    const cs = this.clipsAt(P, t), w = this.assets(P, cs); if (cs.some(c => c.behind)) w.push(V.loadSeg());
    for (const c of cs) { if (c.kind === "video" && P.media[c.media] && !P.media[c.media].pending) w.push(this.rd(c).exact(this.src(P, c, t)).then(() => this.errors.delete(c.media), e => { this.errors.set(c.media, e.message); })); else if (c.kind === "image") w.push(this.img(c).ready.catch(e => { this.errors.set(c.media, e.message); })); }
    await Promise.all(w); this.fr.sweep(this.drop);
  }
  /* Wersja do odtwarzania: nic nie czeka, dekodery pracują z wyprzedzeniem. */
  tick(P, t) {
    const cs = this.clipsAt(P, t); this.assets(P, cs); if (cs.some(c => c.behind)) V.loadSeg(); for (const c of cs) if (c.kind === "video" && P.media[c.media] && !P.media[c.media].pending) { const r = this.rd(c); r.play(this.src(P, c, t)); if (r.err) { this.errors.set(c.media, r.err.message); r.err = null; } }
    for (const c of P.clips) { const pre = c.t - (c.tr ? (c.tr.dur || .5) / 2 : 0); if (c.kind === "video" && pre > t && pre < t + 1.2 && P.media[c.media] && !P.media[c.media].pending) { const r = this.rd(c); if (!r.cur && !r.starting) r.play(this.src(P, c, pre)); } else if (c.kind === "image" && pre > t && pre < t + 2) this.img(c); }
    this.fr.sweep(this.drop);
  }

  /* ---- tekstury źródeł ---- */
  tex(c) { // -> {tex, w, h, o (obiekt z maską), draw}
    if (c.kind === "video") { const r = this.rd(c), s = r.frame; if (!s) return null; r.tex ||= this.gl.tex(); if (r.tv !== r.ver) { const f = s.toVideoFrame(); try { this.gl.upload(r.tex, f, true); } finally { f.close(); } r.tv = r.ver; } return { tex: r.tex, w: s.displayWidth, h: s.displayHeight, o: r, ver: r.ver, ts: s.timestamp, draw: (x, w, h) => s.draw(x, 0, 0, w, h) }; }
    const i = this.img(c); if (!i.bmp) return null; if (!i.tex) { i.tex = this.gl.tex(); this.gl.upload(i.tex, i.bmp, true); } return { tex: i.tex, w: i.w, h: i.h, o: i, ver: 1, ts: 0, pm: 1, draw: (x, w, h) => { x.clearRect(0, 0, w, h); x.drawImage(i.bmp, 0, 0, w, h); } };
  }
  mask(s) { // maska osoby dla bieżącej klatki źródła
    if (!V.segReady()) return null; const o = s.o; if (o.mask?.ver === s.ver) return o.mask.t; const old = o.mask, near = old && s.ts > old.ts && s.ts - old.ts < .3; const m = V.segment(s.draw, near ? old.f : null), k = 640 / Math.max(s.w, s.h), raw = old?.raw || this.gl.tex(), t = old?.t || this.gl.target(Math.round(s.w * k), Math.round(s.h * k));
    this.gl.uploadMask(raw, m.data, m.w, m.h); this.gl.draw("refine", t, { T: s.tex, K: raw }); o.mask = { raw, t, f: m.f, ver: s.ver, ts: s.ts }; return t;
  }
  grade(g) { const a = new Float32Array(16); if (g) GKEYS.forEach((k, i) => { a[i] = g[k] || 0; }); return a; }

  /* ---- warstwa klipu na pełnym płótnie; person = sama osoba (do tekstu za głową) ---- */
  layer(P, c, t, person) {
    const gl = this.gl, { W, H } = this, u = Math.min(W, H) / 1080, lt = clamp(t - c.t, 0, c.dur), io = G.animIO(c, lt), fx = c.fx || [], sh = fx.find(f => f.type === "shake"); let dx = io.x * W, dy = io.y * H, dr = io.r;
    if (sh) { const a = (sh.amt ?? .5), q = t * 9; dx += (Math.sin(q * 1.7) + Math.sin(q * 2.9 + 1)) * 14 * a * u; dy += (Math.sin(q * 2.3 + 2) + Math.sin(q * 1.3)) * 14 * a * u; dr += Math.sin(q * 1.9) * 1.1 * a; }
    let f; if (is2D(c)) f = this.layer2D(P, c, t, lt, io, dx, dy, dr); else {
      const s = this.tex(c); if (!s) return null; const l = M.layout(P, c, t, W, H, s.w, s.h), z = io.s * (sh ? 1 + .04 * (sh.amt ?? .5) : 1), Q = { x: l.x + dx, y: l.y + dy, w: l.w * z, h: l.h * z, r: l.r + dr, fx: c.flip, fy: c.flipV }; this.boxes.set(c.id, { x: l.x, y: l.y, w: l.w, h: l.h, r: l.r }); f = gl.target(); gl.clear(f);
      const cut = c.cut || {}, on = cut.on || person, m = on ? this.mask(s) : null; let mode = 0, bl = null; if (on && !m) return person ? (gl.free(f), null) : f; if (on) { mode = person || !cut.bg || cut.bg === "none" ? 1 : cut.bg === "blur" ? 2 : 3; if (mode === 2) bl = gl.blur(s.tex, s.w, s.h, (cut.blur ?? .5) * Math.max(s.w, s.h) * .03 + 1); }
      const ck = c.key || {}, L = c.grade?.lut && this.luts.get(c.grade.lut)?.tex, th = .5 + (cut.edge || 0) * .35, so = .06 + (cut.soft ?? .3) * .4;
      gl.draw("clip", f, { T: s.tex, K: m?.t, B: bl?.t, L }, { g: this.grade(c.grade), lutA: L ? c.grade.lutA ?? 1 : 0, time: t, cut: mode, kp: [th, so], bg1: rgb(cut.c1 || "#f2542d"), bg2: rgb(cut.c2 || cut.c1 || "#f2542d"), key: [ck.on ? 1 : 0, (ck.tol ?? .3) * .5, (ck.soft ?? .2) * .4, ck.spill ?? .7], keyC: rgb(ck.color || "#00c040").slice(0, 3), px: [Q.w, Q.h], rad: (c.radius || 0) * Math.min(Q.w, Q.h), op: 1, premul: s.pm || 0 }, Q, false, c.crop || [0, 0, 1, 1]); gl.free(bl);
      const os = cut.on && !person && mode === 1; f = this.edges(f, os ? cut.outline : c.border, os ? cut.outlineC : c.borderC, os ? cut.shadow : c.shadow, u);
    }
    const b = io.blur * u + (fx.find(q => q.type === "blur")?.amt ?? 0) * 60 * u; if (b > .5) { const q = gl.blur(f.t, W, H, b); gl.clear(f); gl.draw("copy", f, { T: q.t }, { op: 1 }); gl.free(q); }
    return this.fx(f, fx, t);
  }
  edges(f, out, oc, shadow, u) { if (!out && !shadow) return f; const gl = this.gl, g = gl.target(); let b = null; if (shadow) b = gl.blur(f.t, this.W, this.H, 26 * u); gl.draw("edge", g, { T: f.t, B: b?.t }, { oc: rgb(oc || "#ffffff"), ow: (out || 0) * 60 * u, sc: rgb("#000000", (shadow || 0) * .85), so: [0, 16 * u / this.H] }); gl.free(b, f); return g; }
  fx(f, list, t) { const gl = this.gl; for (const e of list) { const k = FX[e.type]; if (!k) continue; const g = gl.target(); gl.draw("fx", g, { T: f.t }, { k, a: e.amt ?? .5, time: t, c1: rgb(e.c1 || "#101430"), c2: rgb(e.c2 || "#ffb48a") }); gl.free(f); f = g; } return f; }
  begin() { const { cv, x, W, H } = this; if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; } x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 1; x.filter = "none"; x.shadowColor = "transparent"; x.shadowBlur = x.shadowOffsetY = 0; x.clearRect(0, 0, W, H); return x; }
  flush(tex) { const f = this.gl.target(), t = tex || (this.t2 ||= this.gl.tex()); this.gl.upload(t, this.cv); this.gl.draw("copy", f, { T: t }, { op: 1 }); return f; }
  layer2D(P, c, t, lt, io, dx, dy, dr) {
    const { W, H } = this, cx = W * (.5 + M.prop(c, "x", lt)), cy = H * (.5 + M.prop(c, "y", lt)), s = M.prop(c, "s", lt, 1), r = M.prop(c, "r", lt), still = c.kind === "text" && !c.kf && !(c.fx || []).length && lt > 2 && lt < c.dur - .4 && c.anim !== "type"; let key = null;
    if (still) { key = JSON.stringify([c, W]); const h = this.hold.get(c.id); if (h?.key === key) { const f = this.gl.target(); this.gl.draw("copy", f, { T: h.tex }, { op: 1 }); this.boxes.set(c.id, h.box); return f; } }
    const x = this.begin(); x.translate(cx + dx, cy + dy); x.rotate((r + dr) * Math.PI / 180); x.scale(s * io.s, s * io.s); let b;
    if (c.kind === "solid") { x.setTransform(1, 0, 0, 1, 0, 0); if (c.c2) { const g = x.createLinearGradient(0, 0, 0, H); g.addColorStop(0, c.c1 || "#000"); g.addColorStop(1, c.c2); x.fillStyle = g; } else x.fillStyle = c.c1 || "#000"; x.fillRect(0, 0, W, H); b = [-W / 2, -H / 2, W, H]; } else b = c.kind === "text" ? G.drawText(x, c, lt, c.dur, W, H) : G.drawGfx(x, c, lt, W, H, this.env);
    const a = r * Math.PI / 180, ox = (b[0] + b[2] / 2) * s, oy = (b[1] + b[3] / 2) * s, B = { x: cx + ox * Math.cos(a) - oy * Math.sin(a), y: cy + ox * Math.sin(a) + oy * Math.cos(a), w: b[2] * s, h: b[3] * s, r }; this.boxes.set(c.id, B); if (!still) return this.flush();
    const o = this.hold.get(c.id), h = { key, box: B, tex: o?.tex || this.gl.tex() }; this.hold.set(c.id, h); if (this.hold.size > 40) { const [k, v] = this.hold.entries().next().value; this.gl.gl.deleteTexture(v.tex); this.hold.delete(k); } return this.flush(h.tex);
  }
  over(acc, f, op, blend) { const gl = this.gl; if (!f) return acc; const k = BLEND[blend]; if (k) { const g = gl.target(); gl.draw("blend", g, { T: f.t, B: acc.t }, { k, op }); gl.free(acc, f); return g; } gl.draw("copy", acc, { T: f.t }, { op }, null, true); gl.free(f); return acc; }

  /* Rysuje klatkę. dst = null: na płótno okna; inaczej zwraca bufor (oddaj go przez gl.free). */
  render(P, t, { W = this.gl.canvas.width, H = this.gl.canvas.height, out = "canvas", clear = false } = {}) {
    const gl = this.gl; this.W = gl.W = W; this.H = gl.H = H; this.boxes.clear(); let acc = gl.target(); gl.clear(acc, clear ? [0, 0, 0, 0] : rgb(P.bg || "#000000")); const items = this.scene(P, t), C = P.captions, cap = this.caps(P), op = c => M.prop(c, "op", t - c.t, 1) * G.animIO(c, clamp(t - c.t, 0, c.dur)).op;
    const keys = cap.keys.filter(k => t >= k.t0 && t < k.t1), behind = items.filter(i => i.c?.behind && i.c.kind !== "adjust"), host = items.find(i => i.c?.kind === "video" && !i.c.behind), low = host && (behind.length || (C.keyBehind && keys.length)) ? host : null;
    const keyLayer = () => { for (const k of keys) { const x = this.begin(); x.translate(W / 2, H * C.keyY); const b = G.drawKey(x, C, k, t, W, H); this.boxes.set("#key", { x: W / 2, y: H * C.keyY, w: b[2], h: b[3], r: 0 }); acc = this.over(acc, this.flush(), 1); } };
    for (const i of items) {
      if (low && behind.includes(i)) continue;
      if (i.c) {
        const c = i.c; if (c.kind === "adjust") { const a = op(c), g = gl.target(), L = c.grade?.lut && this.luts.get(c.grade.lut)?.tex; gl.draw("adjust", g, { T: acc.t, L }, { g: this.grade(c.grade), lutA: L ? c.grade.lutA ?? 1 : 0, time: t, op: 1 }); let f = this.fx(g, c.fx || [], t); const bl = (c.fx || []).find(q => q.type === "blur"); if (bl) { const q = gl.blur(f.t, W, H, bl.amt * 60 * Math.min(W, H) / 1080); gl.draw("copy", f, { T: q.t }, { op: 1 }); gl.free(q); } const r = gl.target(); gl.draw("trans", r, { T: acc.t, B: f.t }, { k: 0, p: .5 - Math.sin(Math.asin(1 - 2 * clamp(a)) / 3) }); gl.free(acc, f); acc = r; continue; }
        acc = this.over(acc, this.layer(P, c, t), op(c), c.blend); if (i === low) { for (const b of behind) acc = this.over(acc, this.layer(P, b.c, t), op(b.c), b.c.blend); if (C.keyBehind) keyLayer(); acc = this.over(acc, this.layer(P, c, t, true), op(c)); }
      } else { const [k, v] = TRANS[i.type] || [0], A = this.layer(P, i.a, t), B = this.layer(P, i.b, t), g = gl.target(); gl.clear(g); gl.draw("trans", g, { T: (A || this.none()).t, B: (B || this.none()).t }, { k, p: clamp(i.p), c1: [...(v || [0, 0, 0]), 0, 0].slice(0, 4) }); gl.free(A, B); acc = this.over(acc, g, 1); }
    }
    if (!(low && C.keyBehind)) keyLayer();
    const ch = cap.ch.find(c => t >= c.t0 && t < c.t1); if (ch) { const x = this.begin(); x.translate(W / 2 + (C.x || 0) * W, H * C.y); const b = G.captionSprite(x, C, ch, t, W, H); this.boxes.set("#cap", { x: W / 2 + (C.x || 0) * W, y: H * C.y, w: b[2], h: b[3], r: 0 }); acc = this.over(acc, this.flush(), 1); }
    if (out === "canvas") { gl.clear(null); gl.draw("copy", null, { T: acc.t }, { op: 1 }); gl.free(acc); return null; } return acc;
  }
  none() { if (!this.nil || this.nil.w !== this.W || this.nil.h !== this.H) { this.gl.free(this.nil); this.nil = this.gl.target(); this.gl.clear(this.nil); } return this.nil; }
  /* Pojedyncza klatka jako canvas 2D (miniatura projektu, okładka, klatka dla Claude). */
  async still(P, t, short = 540, canvas) { const [W, H] = M.canvasSize(P, short, canvas); await this.prepare(P, t); const f = this.render(P, t, { W, H, out: "buffer" }), d = this.gl.readRGBA(f, new Uint8Array(W * H * 4)); this.gl.free(f); const c = document.createElement("canvas"); c.width = W; c.height = H; c.getContext("2d").putImageData(new ImageData(new Uint8ClampedArray(d.buffer), W, H), 0, 0); return c; }
}
/* Ścieżka twarzy dla całego pliku (3 próbki na sekundę) -> {fps, x, y, s} */
export async function trackFace(engine, m, cb, cancel) {
  await V.loadFace(); const r = engine.fr.reader(engine.pid, "face", m.id), fps = m.dur > 600 ? 2 : 3, n = Math.max(1, Math.ceil(m.dur * fps)), X = [], Y = [], S = []; let prev = null, hit = 0;
  try { for (let i = 0; i < n; i++) { if (cancel?.()) return null; r.used = engine.fr.tick; await r.exact(Math.min(m.dur - .05, i / fps)); const s = r.frame; const f = s && V.detectFace((x, w, h) => s.draw(x, 0, 0, w, h), s.displayWidth, s.displayHeight, prev); if (f) { prev = f; hit++; } X.push(f ? f[0] : null); Y.push(f ? f[1] : null); S.push(f ? f[2] : null); if (i % 4 === 0) { cb?.(i / n); await new Promise(q => setTimeout(q)); } } }
  finally { engine.fr.rd.delete("face|" + m.id); engine.drop(r); r.dispose(); }
  if (hit < Math.max(1, n * .12)) return { fps, none: true }; return { fps, x: V.smooth(X, fps), y: V.smooth(Y, fps, .03), s: S.reduce((a, b) => a + (b || 0), 0) / hit };
}
