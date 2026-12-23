/* Eksport: ta sama funkcja rysująca co podgląd, klatka po klatce, bez pomijania. */
import * as M from "./model.js"; import { S, api, stop, engine } from "./store.js"; import { Mixer, SR } from "./audio.js"; import { setHold, settled, paint } from "./stage.js";
export let running = null; 
/* o: {name, codec, short, fps, crf, canvas, range:[a,b], thumb(canvas)} */
export async function exportOne(o, cb = () => { }) {
  const P0 = S.P, P = M.clone(P0); if (o.canvas) P.canvas = o.canvas; const [a, b] = o.range || [0, M.total(P)], fps = o.fps || P.fps, n = Math.max(1, Math.round((b - a) * fps)), audioOnly = o.codec === "mp3" || o.codec === "wav", alpha = o.codec === "prores4444"; if (!M.total(P)) throw new Error("Oś czasu jest pusta."); const [W, H] = M.canvasSize(P, o.short || 1080);
  const mx = new Mixer(P.id), hasA = o.codec !== "gif" && mx.active(P, a, b).length > 0; if (audioOnly && !hasA) throw new Error("Film nie ma dźwięku."); const { id } = await api("/api/export", { name: o.name || P.name, codec: o.codec || "h264", w: W, h: H, fps, crf: o.crf ?? 18, alpha, norm: P.audio?.norm !== false && hasA, frames: n }); const job = running = { id, cancel: false }; let done = false;
  try {
    if (hasA) { const bl = SR * 5; for (let i = 0, N = Math.round((b - a) * SR); i < N; i += bl) { if (job.cancel) throw new Error("anulowano"); const k = Math.min(bl, N - i), [L, R] = await mx.mix(P, a + i / SR, k), q = new Int16Array(k * 2); for (let j = 0; j < k; j++) { q[j * 2] = Math.max(-32768, Math.min(32767, L[j] * 32767)); q[j * 2 + 1] = Math.max(-32768, Math.min(32767, R[j] * 32767)); } await api(`/api/export/${id}/audio`, q); cb({ p: i / N * .06, stage: "Miksuję dźwięk" }); } }
    if (!audioOnly) {
      const gl = engine.gl, size = alpha ? W * H * 4 : W * H * 1.5, batch = Math.max(1, Math.min(8, Math.floor(24e6 / size))); let buf = new Uint8Array(size * batch), k = 0, send = Promise.resolve(); const T0 = performance.now(); let lt = 0;
      for (let i = 0; i < n; i++) {
        if (job.cancel) throw new Error("anulowano"); const t = Math.min(a + i / fps, b - 1e-4); await engine.prepare(P, t); const f = engine.render(P, t, { W, H, out: "buffer", clear: alpha }), part = buf.subarray(k * size, (k + 1) * size); if (alpha) gl.readRGBA(f, part); else gl.readYUV(f, part); if (o.thumb && performance.now() - lt > 300) { lt = performance.now(); const T = o.thumb, C = gl.canvas, w = Math.round(W * 360 / Math.max(W, H)), h = Math.round(H * 360 / Math.max(W, H)); C.width = T.width = w; C.height = T.height = h; gl.clear(null); gl.draw("copy", null, { T: f.t }, { op: 1 }); T.getContext("2d").drawImage(C, 0, 0); } gl.free(f); k++;
        if (k === batch || i === n - 1) { await send; const b0 = k === batch ? buf : buf.slice(0, k * size); send = api(`/api/export/${id}/frames`, b0); buf = new Uint8Array(size * batch); k = 0; }
        if (i % 6 === 0) { const el = (performance.now() - T0) / 1000; cb({ p: .06 + .9 * i / n, stage: "Renderuję", fps: i / el, left: i > 10 ? (n - i) / (i / el) : null }); }
      } await send;
    }
    cb({ p: .97, stage: "Kończę plik" }); const r = await api(`/api/export/${id}/finish`, {}); done = true; cb({ p: 1, stage: "Gotowe" }); return { ...r, w: W, h: H, frames: n };
  } catch (e) { if (!done) await api(`/api/export/${id}/cancel`, {}).catch(() => { }); if (job.cancel) { const x = new Error("Anulowano"); x.canceled = true; throw x; } throw e; } finally { running = null; }
}
/* Kilka formatów po kolei; na ten czas podgląd oddaje silnik. */
export async function exportAll(list, cb) { stop(); setHold(true); await settled(); engine.fr.reset(engine.drop); const out = []; try { for (const [i, o] of list.entries()) out.push(await exportOne(o, s => cb?.({ ...s, i, n: list.length, p: (i + s.p) / list.length }))); return out; } finally { engine.fr.reset(engine.drop); engine.dirty(); setHold(false); paint(); } }
export const cancel = () => { if (running) running.cancel = true; };
