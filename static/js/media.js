/* Źródła obrazu: wideo dekodowane przez WebCodecs (dokładnie co do klatki), zdjęcia jako bitmapy. */
import { CustomSource, Input, VideoSampleSink, MP4, QTFF, WEBM, MATROSKA } from "/static/vendor/mediabunny.min.mjs";

export const mediaURL = (pid, mid) => `/api/media/${pid}/${mid}`;
async function range(url, a, b) { const r = await fetch(url, { headers: { Range: `bytes=${a}-${b - 1}` } }); if (r.status !== 206 && r.status !== 200) { let m = ""; try { m = (await r.json()).error; } catch { } throw new Error(m || `Nie można odczytać pliku (${r.status})`); } return r; }

/* Jedno medium wideo: wspólne metadane, wiele niezależnych czytników (po jednym na klip). */
class Source {
  constructor(url) {
    this.url = url; this.input = new Input({ formats: [MP4, QTFF, WEBM, MATROSKA], source: new CustomSource({ getSize: async () => { const r = await range(url, 0, 1); await r.arrayBuffer(); return +(r.headers.get("Content-Range") || "").split("/")[1] || +r.headers.get("Content-Length"); }, read: async (a, b) => new Uint8Array(await (await range(url, a, b)).arrayBuffer()), prefetchProfile: "fileSystem", maxCacheSize: 48 * 2 ** 20 }) });
    this.ready = (async () => { const t = await this.input.getPrimaryVideoTrack(); if (!t) throw new Error("Plik nie ma obrazu."); if (!(await t.canDecode())) throw new Error("Ten system nie dekoduje tego wideo (brak H.264 w WebCodecs)."); this.track = t; this.sink = new VideoSampleSink(t); this.first = Math.max(0, await t.getFirstTimestamp()); })(); this.ready.catch(() => { });
  }
}
/* Czytnik klatek. cur = klatka bieżąca, q = kolejka w przód. play(): bez czekania; exact(): czeka na dokładną klatkę. */
class Reader {
  constructor(src) { this.src = src; this.cur = null; this.q = []; this.it = null; this.gen = 0; this.done = false; this.busy = null; this.ver = 0; this.tex = null; this.used = 0; }
  drop() { this.gen++; const it = this.it; this.it = null; it?.return?.().catch?.(() => { }); this.q.forEach(s => s.close()); this.q = []; this.done = false; }
  dispose() { this.drop(); this.cur?.close(); this.cur = null; this.dead = true; }
  take(ts) { while (this.q.length && this.q[0].timestamp <= ts + 1e-4) { this.cur?.close(); this.cur = this.q.shift(); this.ver++; } }
  near(ts) { const l = this.q[this.q.length - 1] || this.cur; return this.it && this.cur && ts >= this.cur.timestamp - 1e-4 && ts <= l.timestamp + 1.2; }
  async pull() { // dokłada jedną klatkę do kolejki
    if (this.busy) return this.busy; const g = this.gen, it = this.it; if (!it || this.done) return;
    this.busy = it.next().then(r => { if (g !== this.gen) { r.value?.close(); return; } if (r.done) this.done = true; else this.q.push(r.value); }).finally(() => { this.busy = null; }); return this.busy;
  }
  async start(ts) { await this.src.ready; this.drop(); this.it = this.src.sink.samples(Math.max(this.src.first, ts)); }
  async exact(ts) {
    ts = Math.max(this.src.first ?? 0, ts); if (!this.near(ts)) { if (this.busy) await this.busy.catch(() => { }); await this.start(ts); await this.pull(); if (this.q.length) { this.cur?.close(); this.cur = this.q.shift(); this.ver++; } }
    for (let i = 0; i < 2000; i++) { this.take(ts); if (this.done || this.q.length || this.dead) break; await this.pull(); }
    this.take(ts);
  }
  play(ts) { ts = Math.max(this.src.first ?? 0, ts); this.take(ts); if (!this.near(ts) && !this.starting) { this.starting = this.exact(ts).catch(e => { this.err = e; }).finally(() => { this.starting = null; }); return; } this.fill(); }
  async fill() { if (this.filling || this.starting) return; this.filling = true; const g = this.gen; try { while (g === this.gen && !this.done && !this.dead && this.q.length < 6) await this.pull(); } catch (e) { this.err = e; } finally { this.filling = false; } }
  get frame() { return this.cur; }
}
export class Frames {
  constructor() { this.src = new Map(); this.rd = new Map(); this.img = new Map(); this.tick = 0; }
  source(pid, mid) { const u = mediaURL(pid, mid); let s = this.src.get(u); if (!s) this.src.set(u, s = new Source(u)); return s; }
  reader(pid, key, mid) { const k = key + "|" + mid; let r = this.rd.get(k); if (!r) this.rd.set(k, r = new Reader(this.source(pid, mid))); r.used = this.tick; return r; }
  /* zwalnia dekodery klipów, których dawno nie było w kadrze */
  sweep(onDrop, keep = 90) { this.tick++; for (const [k, r] of this.rd) if (r.used < this.tick - keep) { onDrop?.(r); r.dispose(); this.rd.delete(k); } }
  image(url) { let i = this.img.get(url); if (!i) { i = { ready: null, bmp: null, w: 0, h: 0 }; i.ready = loadBitmap(url).then(b => { i.bmp = b; i.w = b.width; i.h = b.height; }); i.ready.catch(e => { i.err = e; }); this.img.set(url, i); } return i; }
  forget(pid, mid, onDrop) { const u = mediaURL(pid, mid); this.src.delete(u); this.img.delete(u); for (const [k, r] of this.rd) if (k.endsWith("|" + mid)) { onDrop?.(r); r.dispose(); this.rd.delete(k); } }
  reset(onDrop) { for (const r of this.rd.values()) { onDrop?.(r); r.dispose(); } this.rd.clear(); this.src.clear(); this.img.clear(); }
}
export async function loadBitmap(url) {
  const el = new Image(); el.decoding = "async"; el.src = url; await el.decode().catch(() => { throw new Error("Nie można wczytać obrazu."); }); let w = el.naturalWidth || 1024, h = el.naturalHeight || 1024; const k = Math.min(1, 4096 / Math.max(w, h)), c = document.createElement("canvas"); c.width = Math.round(w * k); c.height = Math.round(h * k); c.getContext("2d").drawImage(el, 0, 0, c.width, c.height); return c;
}
