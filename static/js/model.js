/* Model projektu v4: czyste funkcje (bez DOM), wspólne dla okna, silnika obrazu i testów w Node.
   Czas zawsze w sekundach. Klip: {id, track, kind, t, dur, ...}; media: in = początek w pliku, speed = prędkość. */
export const CANVAS = { "9:16": [1080, 1920], "4:5": [1080, 1350], "1:1": [1080, 1080], "16:9": [1920, 1080] };
export const MAIN = "v1", MIN = 0.1;
export const uid = () => Math.random().toString(36).slice(2, 8) + Math.random().toString(36).slice(2, 4);
export const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
export const r3 = x => Math.round(x * 1000) / 1000;
export const hasSrc = c => c.kind === "video" || c.kind === "audio";
export const isVisual = c => c.kind !== "audio";
export const end = c => c.t + c.dur;

export const CAPTIONS0 = { on: true, preset: "karaoke", words: 4, y: .72, size: .062, font: "Montserrat", weight: 800, color: "#ffffff", hl: "#ffd84d", stroke: "#0b0b0c", strokeW: .16, upper: false, box: "none", boxColor: "#f2542d", anim: "pop", keyBehind: true, keyFont: "Anton", keyColor: "#ffffff", keySize: .3, keyY: .3 };
export function newProject(name = "Nowy projekt", canvas = "9:16") {
  return { v: 4, name, canvas, fps: 30, bg: "#000000", magnet: true, media: {}, tracks: [{ id: "v1", kind: "v" }, { id: "v2", kind: "v" }, { id: "a1", kind: "a" }], clips: [], captions: { ...CAPTIONS0 }, audio: { duck: true, duckTo: .35, norm: true }, markers: [] };
}
/* Kopia projektu do cofania: transkrypty i ścieżki twarzy są niezmienne (podmieniane w całości), więc współdzielimy je przez referencję. */
export function clone(P) {
  const heavy = {}; for (const k in P.media) heavy[k] = [P.media[k].words, P.media[k].face];
  const Q = JSON.parse(JSON.stringify(P, (k, v) => (k === "words" && Array.isArray(v)) || (k === "face" && v && v.x) ? undefined : v));
  for (const k in heavy) { if (heavy[k][0]) Q.media[k].words = heavy[k][0]; if (heavy[k][1]) Q.media[k].face = heavy[k][1]; }
  return Q;
}
export const total = P => P.clips.reduce((m, c) => Math.max(m, end(c)), 0);
export const byId = (P, id) => P.clips.find(c => c.id === id);
export const onTrack = (P, tr) => P.clips.filter(c => c.track === tr).sort((a, b) => a.t - b.t);
export const trackIdx = (P, id) => P.tracks.findIndex(t => t.id === id);
export const canvasSize = (P, short = 1080, canvas) => { const [w, h] = CANVAS[canvas || P.canvas] || CANVAS["9:16"], k = short / Math.min(w, h); return [Math.round(w * k / 4) * 4, Math.round(h * k / 2) * 2]; };

/* ---------------- czas i klatki kluczowe ---------------- */
export const srcTime = (c, t) => c.freeze ? c.in : (c.in || 0) + (t - c.t) * (c.speed || 1);
export const tlTime = (c, s) => c.t + (s - (c.in || 0)) / (c.speed || 1);
export const EASE = {
  lin: p => p, out: p => 1 - (1 - p) ** 3, in: p => p ** 3, io: p => p < .5 ? 4 * p ** 3 : 1 - (-2 * p + 2) ** 3 / 2,
  back: p => 1 + 2.7 * (p - 1) ** 3 + 1.7 * (p - 1) ** 2, expo: p => p >= 1 ? 1 : 1 - 2 ** (-10 * p),
};
/* kf: {pole: [[t, v, ease?], ...]}, t liczone od początku klipu */
export function kfAt(pts, t) {
  if (t <= pts[0][0]) return pts[0][1];
  for (let i = 1; i < pts.length; i++) if (t <= pts[i][0]) { const [a, va, e] = pts[i - 1], [b, vb] = pts[i]; return va + (vb - va) * (EASE[e] || EASE.io)((t - a) / Math.max(1e-4, b - a)); }
  return pts[pts.length - 1][1];
}
export const prop = (c, k, lt, d = 0) => { const p = c.kf && c.kf[k]; return p && p.length ? kfAt(p, lt) : c[k] ?? d; };
export function setKf(c, k, lt, v) { c.kf ||= {}; const a = (c.kf[k] || []).filter(p => Math.abs(p[0] - lt) > .02); a.push([r3(lt), v]); c.kf[k] = a.sort((x, y) => x[0] - y[0]); }
export function delKf(c, k, lt) { if (!c.kf?.[k]) return; c.kf[k] = c.kf[k].filter(p => Math.abs(p[0] - lt) > .02); if (!c.kf[k].length) delete c.kf[k]; if (!Object.keys(c.kf).length) delete c.kf; }
const shiftKf = (c, by) => { if (c.kf) for (const k in c.kf) { const v0 = kfAt(c.kf[k], by); c.kf[k] = [[0, v0], ...c.kf[k].map(([t, v, e]) => [r3(t - by), v, e]).filter(p => p[0] > .001)]; } };
const capKf = c => { if (c.kf) for (const k in c.kf) { const e = kfAt(c.kf[k], c.dur); c.kf[k] = [...c.kf[k].filter(p => p[0] < c.dur - .001), [r3(c.dur), e]]; } };

/* ---------------- operacje na klipach ---------------- */
/* Obcina początek klipu o d sekund osi (przesuwa punkt wejścia w pliku i klatki kluczowe). */
export function trimHead(c, d) { if (hasSrc(c) && !c.freeze) c.in = r3((c.in || 0) + d * (c.speed || 1)); shiftKf(c, d); c.t = r3(c.t + d); c.dur = r3(c.dur - d); }
export function trimTail(c, d) { c.dur = r3(c.dur - d); capKf(c); }
export function split(P, id, t) {
  const c = byId(P, id); if (!c || t - c.t < MIN || end(c) - t < MIN) return null;
  const b = JSON.parse(JSON.stringify(c)); b.id = uid(); delete b.tr; delete b.ain; delete b.fi; trimHead(b, t - c.t); c.dur = r3(t - c.t); capKf(c); delete c.aout; delete c.fo; P.clips.push(b); return b;
}
export const splitAt = (P, t, ids) => P.clips.filter(c => (!ids?.length || ids.includes(c.id)) && t > c.t + MIN && t < end(c) - MIN).map(c => split(P, c.id, t)).filter(Boolean);
export const isMusic = (P, c) => c.kind === "audio" && !!c.music;

/* Układa główną ścieżkę bez dziur i przesuwa razem z nią to, co leży nad klipami. before = stan sprzed zmiany (id -> {t, dur}). */
export function pack(P, before) {
  if (P.magnet === false) return;
  const old = before || Object.fromEntries(onTrack(P, MAIN).map(c => [c.id, { t: c.t, dur: c.dur }])); let t = 0; const main = onTrack(P, MAIN), nt = {};
  for (const c of main) { nt[c.id] = r3(t); t += c.dur; }
  const hosts = Object.entries(old).map(([id, o]) => ({ id, ...o })).sort((a, b) => a.t - b.t);
  for (const c of P.clips) {
    if (c.track === MAIN || isMusic(P, c)) continue;
    const h = hosts.filter(h => h.t <= c.t + .001).pop(); if (!h || nt[h.id] === undefined) continue;
    if (c.t >= h.t + h.dur + .001 && h === hosts[hosts.length - 1]) continue;
    c.t = r3(Math.max(0, c.t + nt[h.id] - h.t));
  }
  for (const c of main) c.t = nt[c.id];
}
export const mainState = P => Object.fromEntries(onTrack(P, MAIN).map(c => [c.id, { t: c.t, dur: c.dur }]));

/* Wycina zakres [a, b) ze wszystkich ścieżek i zsuwa resztę. Muzyka gra dalej bez cięcia, tylko się skraca. */
export function rippleCut(P, a, b) {
  const L = b - a, T = total(P); if (L < .001) return; const add = [];
  for (const c of [...P.clips]) {
    const e = end(c); if (e <= a + .0005) continue;
    if (c.t >= b - .0005) { if (!isMusic(P, c)) c.t = r3(c.t - L); continue; }
    if (!hasSrc(c) || isMusic(P, c)) { const o = Math.min(e, b) - Math.max(c.t, a); if (isMusic(P, c)) { if (e >= T - .05) trimTail(c, L); continue; } c.t = r3(Math.min(c.t, a)); c.dur = r3(c.dur - o); capKf(c); continue; }
    if (c.t < a && e > b) { const r = JSON.parse(JSON.stringify(c)); r.id = uid(); delete r.tr; delete r.ain; delete r.fi; trimHead(r, b - c.t); r.t = r3(a); trimTail(c, e - a); delete c.aout; delete c.fo; add.push(r); }
    else if (c.t < a) trimTail(c, e - a);
    else if (e > b) { trimHead(c, b - c.t); c.t = r3(a); }
    else c.dur = 0;
  }
  P.clips = P.clips.filter(c => c.dur >= .04).concat(add.filter(c => c.dur >= .04));
  for (const m of P.markers || []) if (m.t >= b) m.t = r3(m.t - L); else if (m.t > a) m.t = r3(a);
}
export function cutRanges(P, ranges) { // zakresy w czasie osi; od końca, żeby wcześniejsze się nie przesuwały
  const m = []; for (const [a, b] of ranges.map(r => [...r]).sort((x, y) => x[0] - y[0])) { const l = m[m.length - 1]; if (l && a <= l[1] + .001) l[1] = Math.max(l[1], b); else m.push([a, b]); }
  for (const [a, b] of m.reverse()) rippleCut(P, a, b); pack(P); return m.length; // pack: domyka szpary po odrzuconych skrawkach krótszych niż 0,04 s
}
export function remove(P, ids) { const st = mainState(P); P.clips = P.clips.filter(c => !ids.includes(c.id)); const gone = Object.keys(st).filter(id => ids.includes(id)); if (gone.length && P.magnet !== false) closeMain(P, st); else tidyTracks(P); }
function closeMain(P, st) { // po usunięciu klipów głównych: nakładki spoza usuniętych zakresów jadą ze swoimi klipami
  const gone = Object.entries(st).filter(([id]) => !byId(P, id)).map(([, o]) => [o.t, o.t + o.dur]).sort((a, b) => b[0] - a[0]);
  for (const [a, b] of gone) for (const c of P.clips) if (!isMusic(P, c) && c.t >= b - .001) c.t = r3(c.t - (b - a)); else if (c.track !== MAIN && !isMusic(P, c) && c.t > a) c.t = r3(a);
  pack(P); tidyTracks(P);
}
export const collides = (P, track, t, dur, skip = []) => P.clips.some(c => c.track === track && !skip.includes(c.id) && t < end(c) - .005 && t + dur > c.t + .005);
export function freeTrack(P, kind, t, dur, from = 0, skip = []) {
  const ts = P.tracks.filter(x => x.kind === kind && x.id !== MAIN); for (const x of ts) if (trackIdx(P, x.id) >= from && !collides(P, x.id, t, dur, skip)) return x.id;
  return addTrack(P, kind);
}
export function addTrack(P, kind, at) {
  let n = 1; while (P.tracks.some(t => t.id === kind + n)) n++; const tr = { id: kind + n, kind };
  if (at == null) at = kind === "v" ? P.tracks.reduce((m, t, i) => t.kind === "v" ? i + 1 : m, 0) : P.tracks.length; P.tracks.splice(at, 0, tr); return tr.id;
}
export function tidyTracks(P) { // zostawia v1 i po jednej pustej ścieżce obrazu i dźwięku
  for (const kind of ["v", "a"]) { const empty = P.tracks.filter(t => t.kind === kind && t.id !== MAIN && !P.clips.some(c => c.track === t.id)), used = P.tracks.some(t => t.kind === kind && t.id !== MAIN && !empty.includes(t)); P.tracks = P.tracks.filter(t => !empty.includes(t) || (!used && t === empty[0])); }
}
/* Niezmiennik po każdej zmianie: klipy na jednej ścieżce się nie nakładają. */
export function resolve(P) {
  const E = P.clips.reduce((m, c) => isMusic(P, c) ? m : Math.max(m, end(c)), 0); if (E) for (const c of P.clips) if (c.auto && E - c.t > .2) c.dur = r3(Math.min(E - c.t, maxDur(P, c))); // muzyka kończy się razem z filmem, dopóki ktoś nie utnie jej sam
  let t = 0; for (const c of onTrack(P, MAIN)) { if (c.t < t - .001) c.t = r3(t); t = end(c); }
  for (const tr of P.tracks.filter(x => x.id !== MAIN)) { let e = -1, q = null; for (const c of onTrack(P, tr.id)) { if (q && c.t < e - .001 && e - c.t < .08 && c.t - q.t > .04) { q.dur = r3(c.t - q.t); e = c.t; } /* zakładka krótsza niż 3 klatki to skutek domykania szpar, nie nowa warstwa */ if (c.t < e - .005) c.track = freeTrack(P, tr.kind, c.t, c.dur, tr.kind === "v" ? trackIdx(P, tr.id) + 1 : 0, [c.id]); else { e = end(c); q = c; } } }
}
export function insertMain(P, c, index) { const m = onTrack(P, MAIN), st = mainState(P), i = clamp(index ?? m.length, 0, m.length); c.track = MAIN; if (P.magnet === false) { c.t = i < m.length ? m[i].t : m.length ? end(m[m.length - 1]) : 0; for (const x of m.slice(i)) x.t = r3(x.t + c.dur); P.clips.push(c); return c; } c.t = i < m.length ? m[i].t - .0005 : m.length ? end(m[m.length - 1]) : 0; P.clips.push(c); pack(P, st); return c; }
export function setSpeed(P, c, sp) { const st = mainState(P), src = c.dur * (c.speed || 1); c.speed = clamp(sp, .25, 8); c.dur = r3(src / c.speed); if (c.track === MAIN) pack(P, st); }
export function clipFor(P, mid, extra = {}) { const m = P.media[mid]; return { id: uid(), kind: m.kind, media: mid, t: 0, dur: m.kind === "image" ? 3 : r3(m.dur), ...(m.kind === "image" ? {} : { in: 0, speed: 1, vol: 1 }), ...extra }; }
export const maxDur = (P, c) => hasSrc(c) && !c.loop && !c.freeze ? Math.max(MIN, ((P.media[c.media]?.dur ?? c.len ?? 1e9) - (c.in || 0)) / (c.speed || 1)) : 3600;

/* Sąsiad z lewej na tej samej ścieżce (dla przejścia). Przejście jest wycentrowane na cięciu i nie zmienia długości osi. */
export const prevOf = (P, c) => P.clips.find(x => x !== c && x.track === c.track && Math.abs(end(x) - c.t) < .02);
export function transitionWin(P, c) { if (!c.tr || c.tr.type === "cut") return null; const a = prevOf(P, c); if (!a) return null; const d = Math.min(c.tr.dur || .5, a.dur, c.dur); return { a, b: c, t0: c.t - d / 2, t1: c.t + d / 2, type: c.tr.type }; }

/* ---------------- transkrypt i napisy ---------------- */
export function wordsOf(P, c) {
  const W = P.media[c.media]?.words; if (!W || !hasSrc(c) || c.freeze) return []; const a = c.in || 0, b = a + c.dur * (c.speed || 1), out = [];
  for (let i = 0; i < W.length; i++) { const w = W[i], m = (w.s + w.e) / 2; if (m >= a && m < b) out.push({ w: w.w, key: !!w.key, i, mid: c.media, clip: c.id, s: Math.max(c.t, tlTime(c, w.s)), e: Math.min(end(c), tlTime(c, w.e)) }); }
  return out;
}
export const timelineWords = P => P.clips.filter(c => hasSrc(c) && !c.mute && !c.nocap && !c.music).flatMap(c => wordsOf(P, c)).sort((a, b) => a.s - b.s);
export function chunks(P, words = timelineWords(P)) {
  const C = P.captions, n = Math.max(1, C.words | 0), out = []; let cur = [];
  const fl = () => { if (cur.length) out.push({ words: cur, t0: cur[0].s, t1: cur[cur.length - 1].e }); cur = []; };
  for (const w of words) { const l = cur[cur.length - 1]; if (l && (cur.length >= n || w.s - l.e > .5 || /[.!?…]$/.test(l.w) || cur.reduce((s, x) => s + x.w.length + 1, 0) + w.w.length > 26)) fl(); cur.push(w); }
  fl(); out.forEach((c, i) => { c.t1 = Math.min(Math.max(c.t1 + .15, c.t0 + .35), out[i + 1]?.t0 ?? 1e9); }); return out;
}
export function keyGroups(P, words = timelineWords(P)) { const g = []; for (const w of words) { if (!w.key) continue; const l = g[g.length - 1]; if (l && l.next === w.i && l.mid === w.mid) { l.text += " " + w.w; l.t1 = w.e + .5; l.next++; } else g.push({ text: w.w, t0: w.s, t1: w.e + .5, mid: w.mid, next: w.i + 1 }); } return g.map(x => ({ ...x, text: x.text.replace(/[.,!?;:…]/g, "") })); }
/* Zakresy osi dla zaznaczonych słów; łapie pół pauzy z obu stron, żeby cięcie nie ucinało głosek. */
export function wordRanges(P, sel) {
  const all = timelineWords(P), key = w => w.clip + ":" + w.i, S = new Set(sel.map(key)), out = [];
  all.forEach((w, i) => { if (!S.has(key(w))) return; const c = byId(P, w.clip), p = all[i - 1], n = all[i + 1]; let a = w.s, b = w.e;
    a = p && p.clip === w.clip ? Math.max(p.e, S.has(key(p)) ? p.e : a - Math.min(.06, (a - p.e) / 2)) : c.t; b = n && n.clip === w.clip ? (S.has(key(n)) ? n.s : Math.max(b, n.s - Math.min(.06, (n.s - b) / 2))) : end(c); out.push([r3(a), r3(b)]); }); return out;
}
export const FILLER = /^(e+|y+|eh+|em+|hm+|mm+|um+|uh+|yhm|ee+m*|yy+m*)[.,!?…]*$/i;
const norm = s => s.toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");
export const findFillers = P => timelineWords(P).filter(w => FILLER.test(w.w.trim()));
/* Powtórki: ta sama fraza (2-6 słów) powiedziana dwa razy pod rząd -> do wycięcia idzie pierwsza. Pojedyncze słowo tylko przy zająknięciu (przerwa poniżej 0,6 s). */
export function findRepeats(P) {
  const W = timelineWords(P), n = W.map(w => norm(w.w)), out = new Set();
  for (let i = 0; i < W.length; i++) for (let L = 6; L >= 1; L--) { if (i + 2 * L > W.length) continue; let ok = true; for (let k = 0; k < L; k++) if (!n[i + k] || n[i + k] !== n[i + L + k]) { ok = false; break; } if (!ok || (L === 1 && (n[i].length < 2 || W[i + 1].s - W[i].e > .6))) continue; for (let k = 0; k < L; k++) out.add(i + k); i += L - 1; break; }
  return [...out].map(i => W[i]);
}
/* Cisza z obwiedni głośności: silent = {mid: [[s, e], ...]} w czasie pliku -> zakresy osi (z marginesem). */
export function silenceRanges(P, silent, pad = .12, min = .45) {
  const out = []; for (const c of P.clips) { if (!hasSrc(c) || c.music || c.mute || !silent[c.media]) continue; const a = c.in || 0, b = a + c.dur * (c.speed || 1);
    for (const [s, e] of silent[c.media]) { const x = Math.max(a, s), y = Math.min(b, e); if (y - x < min) continue; const p0 = x <= a + .02 ? 0 : pad, p1 = y >= b - .02 ? 0 : pad; if (y - x - p0 - p1 > .15) out.push([r3(tlTime(c, x + p0)), r3(tlTime(c, y - p1))]); } }
  return out;
}

/* ---------------- kadr ---------------- */
/* Prostokąt klipu na płótnie (piksele): środek, rozmiar, obrót. follow = kadr idzie za twarzą. */
export function faceAt(m, s) { const f = m?.face; if (!f?.x?.length) return null; const q = clamp(s * f.fps, 0, f.x.length - 1), i = Math.floor(q), j = Math.min(i + 1, f.x.length - 1), a = q - i; return [f.x[i] * (1 - a) + f.x[j] * a, f.y[i] * (1 - a) + f.y[j] * a]; }
export function layout(P, c, t, W, H, mw, mh) {
  const lt = t - c.t, cr = c.crop || [0, 0, 1, 1], cw = mw * (cr[2] - cr[0]), ch = mh * (cr[3] - cr[1]); const k = c.fit === "contain" ? Math.min(W / cw, H / ch) : Math.max(W / cw, H / ch);
  let s = prop(c, "s", lt, 1); if (c.kb) s *= 1 + c.kb * EASE.io(clamp(lt / c.dur)); const w = cw * k * s, h = ch * k * s; let x = W * (.5 + prop(c, "x", lt)), y = H * (.5 + prop(c, "y", lt));
  if (c.follow && P.media[c.media]) { const f = faceAt(P.media[c.media], srcTime(c, t)); if (f) { const fx = (f[0] - cr[0]) / (cr[2] - cr[0]), fy = (f[1] - cr[1]) / (cr[3] - cr[1]); x = clamp(x - (fx - .5) * w, Math.min(x, W - w / 2), Math.max(x, w / 2)); if (h > H + 1) y = clamp(y - (fy - .5) * h - H * .08, H - h / 2, h / 2); } }
  return { x, y, w, h, r: prop(c, "r", lt) };
}

/* ---------------- dźwięk: głośność klipu w czasie ---------------- */
export function gainAt(c, t) { const lt = t - c.t; if (lt < 0 || lt > c.dur || c.mute) return 0; let g = prop(c, "vol", lt, 1); if (c.fi) g *= clamp(lt / c.fi); if (c.fo) g *= clamp((c.dur - lt) / c.fo); return g; }

/* ---------------- szybki montaż ---------------- */
/* Naprzemienne zbliżenia na kolejnych klipach głównych, żeby cięcia nie „skakały”. */
export function punchZoom(P, z = 1.14) { let i = 0; for (const c of onTrack(P, MAIN)) { if (c.kind !== "video") continue; if (c.kf?.s) continue; c.s = i++ % 2 ? z : 1; if (i % 2 === 0 && !c.follow) c.y = 0; } }
/* Dosuwa cięcia głównej ścieżki do najbliższego uderzenia (max shift s), skracając albo wydłużając klip z lewej. */
export function snapToBeats(P, beats, shift = .3) {
  const m = onTrack(P, MAIN); let n = 0, t = 0; const st = mainState(P);
  for (let i = 0; i < m.length - 1; i++) { const c = m[i], e = t + c.dur; const b = beats.reduce((x, y) => Math.abs(y - e) < Math.abs(x - e) ? y : x, 1e9); if (Math.abs(b - e) > .01 && Math.abs(b - e) <= shift) { const d = b - t; if (d > .3 && d <= maxDur(P, c) + .001) { c.dur = r3(d); n++; } } t += c.dur; }
  pack(P, st); return n;
}
