/* Dźwięk: jeden mikser w JS dla podglądu i eksportu. Źródła to PCM 48 kHz stereo z serwera, czytane fragmentami. */
import { gainAt, end, clamp } from "./model.js";
export const SR = 48000; const BLOCK = SR * 4, FR = 4;   // blok pamięci podręcznej: 4 s
const peaks = new Map();
export function getPeaks(pid, mid, cb) { const k = pid + mid, p = peaks.get(k); if (p instanceof Uint8Array) return p; if (!p) { peaks.set(k, 1); fetch(`/api/audio/${pid}/${mid}/peaks`).then(r => r.ok ? r.arrayBuffer() : Promise.reject()).then(b => { peaks.set(k, new Uint8Array(b)); cb?.(); }).catch(() => setTimeout(() => peaks.delete(k), 3000)); } return null; }
export async function loadPeaks(pid, mid) { for (let i = 0; i < 200; i++) { const p = getPeaks(pid, mid); if (p) return p; await new Promise(r => setTimeout(r, 30)); } return null; }

export class Mixer {
  constructor(pid) { this.pid = pid; this.cache = new Map(); }
  url(c) { const q = new URLSearchParams(); if ((c.speed || 1) !== 1) q.set("speed", c.speed); if (c.dn) q.set("dn", c.dn); if (c.eq) q.set("eq", c.eq); const s = q.toString(); return `/api/audio/${this.pid}/${c.media}${s ? "?" + s : ""}`; }
  block(u, i) {
    const k = u + "#" + i; let b = this.cache.get(k); if (b) { this.cache.delete(k); this.cache.set(k, b); return b; }
    b = fetch(u, { headers: { Range: `bytes=${i * BLOCK * FR}-${(i + 1) * BLOCK * FR - 1}` } }).then(async r => { if (r.status === 416) return new Int16Array(0); if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || "Nie można odczytać dźwięku."); return new Int16Array(await r.arrayBuffer()); });
    b.catch(() => this.cache.delete(k)); this.cache.set(k, b); if (this.cache.size > 40) this.cache.delete(this.cache.keys().next().value); return b;
  }
  /* Klipy dźwiękowe widoczne w [t0, t1) */
  active(P, t0, t1) { const mute = new Set(P.tracks.filter(t => t.mute).map(t => t.id)); return P.clips.filter(c => (c.kind === "audio" || c.kind === "video") && !c.mute && !c.freeze && !mute.has(c.track) && c.t < t1 && end(c) > t0 && (c.media.startsWith("sfx-") || P.media[c.media]?.audio)); }
  /* Ściszanie muzyki pod głosem: 1 = pełna głośność. Liczone z obwiedni głosu, więc podgląd i eksport są takie same. */
  async duck(P, t0, n, voices) {
    const A = P.audio || {}; if (!A.duck) return null; const step = SR / 50, cnt = Math.ceil(n / step) + 2, out = new Float32Array(cnt), pk = new Map(); for (const c of voices) if (!pk.has(c.media)) pk.set(c.media, await loadPeaks(this.pid, c.media)); const to = clamp(A.duckTo ?? .35, 0, 1);
    const lvl = t => { let m = 0; for (const c of voices) { if (t < c.t || t > end(c)) continue; const p = pk.get(c.media); if (p) m = Math.max(m, (p[Math.floor(((c.in || 0) + (t - c.t) * (c.speed || 1)) * 50)] || 0) * gainAt(c, t)); } return m; };
    for (let i = 0; i < cnt; i++) { const t = t0 + i * step / SR; let s = 0; for (let k = -10; k <= 25; k++) { const w = k <= 0 ? 1 + k / 11 : 1 - k / 26; if (w > s && lvl(t - k * .02) > 46) s = w; } s = s * s * (3 - 2 * s); out[i] = 1 - (1 - to) * s; } return out;
  }
  /* -> [L, R] (Float32Array) dla n próbek od czasu t0 */
  async mix(P, t0, n) {
    const L = new Float32Array(n), R = new Float32Array(n), t1 = t0 + n / SR, cl = this.active(P, t0 - 1, t1 + 1), voices = cl.filter(c => !c.music && !c.media.startsWith("sfx-")); let dk = null; if (cl.some(c => c.music) && voices.length) dk = await this.duck(P, t0, n, voices);
    await Promise.all(cl.filter(c => c.t < t1 && end(c) > t0).map(async c => {
      const u = this.url(c), sp = c.speed || 1, a = Math.max(0, Math.round((c.t - t0) * SR)), b = Math.min(n, Math.round((end(c) - t0) * SR)); if (b <= a) return; let s0 = Math.round(((c.in || 0) / sp + (t0 - c.t)) * SR); const len = c.loop ? Math.max(1, Math.round((c.len || P.media[c.media]?.dur || c.dur) / sp * SR)) : 0;
      const wrap = i => len ? ((i % len) + len) % len : i, blk = new Map(); for (let i = a; i < b;) { const p = wrap(s0 + i), k = Math.floor(p / BLOCK); if (p >= 0 && !blk.has(k)) blk.set(k, null); const st = BLOCK - ((p % BLOCK) + BLOCK) % BLOCK; i += Math.max(1, len ? Math.min(st, len - p) : st); }
      await Promise.all([...blk.keys()].map(async k => blk.set(k, await this.block(u, k)))); const kf = c.kf?.vol || c.fi || c.fo; let g0 = gainAt(c, t0 + a / SR + 1e-6);
      for (let i = a; i < b;) { // po 480 próbek: obwiednia liniowa w środku
        const e = Math.min(b, i + 480); let g1 = kf ? gainAt(c, Math.min(end(c), t0 + e / SR)) : g0; let d0 = 1, d1 = 1; if (c.music && dk) { d0 = dk[Math.floor(i / 960)]; d0 += (dk[Math.floor(i / 960) + 1] - d0) * (i % 960) / 960; d1 = dk[Math.floor(e / 960)]; d1 += (dk[Math.floor(e / 960) + 1] - d1) * (e % 960) / 960; }
        const ga = g0 * d0 / 32768, gb = (g1 * d1 / 32768 - ga) / (e - i);
        for (let j = i; j < e; j++) { const p = wrap(s0 + j); if (p < 0) continue; const B = blk.get(Math.floor(p / BLOCK)), q = (p % BLOCK) * 2; if (!B || q + 1 >= B.length) continue; let g = ga + gb * (j - i); const ed = Math.min(j + t0 * SR - c.t * SR, (end(c) - t0) * SR - j); if (ed < 192) g *= Math.max(0, ed / 192); L[j] += B[q] * g; R[j] += B[q + 1] * g; } // 4 ms na brzegach: bez trzasków na cięciach
        g0 = g1; i = e; }
    }));
    const m = P.audio?.vol ?? 1; for (let i = 0; i < n; i++) { L[i] = lim(L[i] * m); R[i] = lim(R[i] * m); } return [L, R];
  }
}
const lim = x => { const a = Math.abs(x); return a < .8 ? x : Math.sign(x) * (.8 + .2 * Math.tanh((a - .8) / .2)); };

/* Odtwarzanie: bloki po 0,25 s planowane z zapasem na zegarze AudioContext (to jest zegar całego podglądu). */
export class Player {
  constructor(getP) { this.getP = getP; this.on = false; this.meter = [0, 0]; }
  setProject(pid) { this.mixer = new Mixer(pid); }
  async start(t) {
    this.ctx ||= new AudioContext({ sampleRate: SR, latencyHint: "interactive" }); if (this.ctx.state !== "running") await Promise.race([this.ctx.resume(), new Promise(r => setTimeout(r, 600))]); this.stop(); this.c0 = null; this.out = this.ctx.createGain(); this.an = this.ctx.createAnalyser(); this.an.fftSize = 1024; this.out.connect(this.an); this.an.connect(this.ctx.destination); this.on = true; const run = this.run = {}; const n = SR / 4;
    const first = await this.mixer.mix(this.getP(), t, n).catch(() => null); if (this.run !== run) return; this.wall = this.ctx.state !== "running"; this.t0 = t; this.c0 = this.now() + .04; let i = 0; const put = (b, i) => { if (!b) return; const buf = this.ctx.createBuffer(2, n, SR); buf.copyToChannel(b[0], 0); buf.copyToChannel(b[1], 1); const s = this.ctx.createBufferSource(); s.buffer = buf; s.connect(this.out); s.start(Math.max(this.ctx.currentTime, this.c0 + i * .25)); };
    put(first, i++); (async () => { while (this.run === run) { if (this.c0 + i * .25 - this.now() > .8) { await new Promise(r => setTimeout(r, 60)); continue; } const late = Math.floor((this.now() - this.c0) / .25); if (late > i) i = late; const k = i++; const b = await this.mixer.mix(this.getP(), t + k * .25, n).catch(() => null); if (this.run === run) put(b, k); } })();
  }
  now() { return this.wall ? performance.now() / 1000 : this.ctx.currentTime; }
  time() { return this.t0 + Math.max(0, this.now() - this.c0 - (this.wall ? 0 : this.ctx.outputLatency || 0)); }
  level() { if (!this.on || !this.an) return 0; const b = this.buf ||= new Float32Array(1024); this.an.getFloatTimeDomainData(b); let m = 0; for (const v of b) m = Math.max(m, Math.abs(v)); return m; }
  stop() { this.run = null; this.on = false; if (this.out) { try { this.out.gain.setTargetAtTime(0, this.ctx.currentTime, .008); const o = this.out; setTimeout(() => o.disconnect(), 60); } catch { } this.out = null; } }
}
