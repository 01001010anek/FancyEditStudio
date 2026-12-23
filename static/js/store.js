/* Stan aplikacji: projekt, zaznaczenie, cofanie, zapis, zadania w tle. Każda zmiana projektu idzie przez commit() albo live(). */
import * as M from "./model.js"; import { Engine } from "./engine.js"; import { Player } from "./audio.js"; import { toast, fail } from "./ui.js";
export const S = { P: null, sel: [], t: 0, play: false, panel: "media", tab: "frame", words: [], st: null, set: {}, jobs: new Map(), save: "ok", live: false, chat: null };
const L = {}; export const on = (ev, fn) => { for (const e of ev.split(" ")) (L[e] ||= []).push(fn); }; export const emit = (ev, a) => { for (const f of L[ev] || []) { try { f(a); } catch (e) { console.error(e); } } };
export async function api(url, body, method) {
  const o = { method: method || (body === undefined ? "GET" : "POST") }; if (body instanceof Blob || body instanceof FormData || ArrayBuffer.isView(body)) o.body = body; else if (body !== undefined) { o.body = JSON.stringify(body); o.headers = { "Content-Type": "application/json" }; }
  let r; try { r = await fetch(url, o); } catch { throw new Error("Aplikacja nie odpowiada. Uruchom FancyEdit ponownie."); } if (r.status === 204) return null; const j = await r.json().catch(() => ({})); if (!r.ok) { const e = new Error(j.error || `Błąd ${r.status}`); e.status = r.status; e.data = j; throw e; } return j;
}
export let engine, player; export function initEngine(canvas) { engine = new Engine(canvas); player = new Player(() => S.P); }
export const clip = id => S.P && M.byId(S.P, id); export const sel = () => S.sel.map(clip).filter(Boolean); export const one = () => S.sel.length === 1 ? clip(S.sel[0]) : null;
export const select = (ids, quiet) => { ids = [].concat(ids || []); if (ids.length === S.sel.length && ids.every((x, i) => x === S.sel[i])) return; S.sel = ids; if (ids.length) S.words = []; if (!quiet) emit("sel"); };

/* ---- cofanie ---- */
let U = [], R = [], base = null;
export const canUndo = () => U.length > 0, canRedo = () => R.length > 0;
const after = src => { M.resolve(S.P); S.sel = S.sel.filter(id => clip(id)); engine.dirty(); touch(); emit("change", src); };
export function commit(fn, src) { endLive(); const b = M.clone(S.P); const r = fn(S.P); U.push(b); if (U.length > 120) U.shift(); R = []; after(src); return r; }
/* Zmiana ciągła (przeciąganie, suwak): jeden wpis cofania na cały gest. */
export function live(fn, src) { if (!base) { base = M.clone(S.P); S.live = true; } fn(S.P); engine.dirty(); emit("live", src); }
export function endLive(src) { if (!base) return; U.push(base); if (U.length > 120) U.shift(); R = []; base = null; S.live = false; after(src); }
export function cancelLive() { if (!base) return; S.P = base; base = null; S.live = false; engine.dirty(); emit("change"); }
export const edit = (fn, ph, src) => { if (ph === "live") live(fn, src); else { live(fn, src); endLive(src); } };
const jump = (from, to) => { endLive(); if (!from.length) return; to.push(M.clone(S.P)); const rev = S.P.rev, media = S.P.media, P = from.pop(); P.rev = rev; for (const k in media) if (!P.media[k] || P.media[k].pending) P.media[k] = media[k]; S.P = P; after(); };
export const undo = () => jump(U, R), redo = () => jump(R, U);
/* Zmiana danych pomocniczych (media, transkrypt): bez wpisu cofania. */
export function patch(fn) { fn(S.P); if (base) fn(base); engine.dirty(); touch(); emit("change"); }

/* ---- zapis ---- */
let tm = 0, saving = null, again = false; const stat = s => { S.save = s; emit("save", s); };
export function touch() { if (!S.P) return; stat("wait"); clearTimeout(tm); tm = setTimeout(save, 500); }
export async function save() {
  clearTimeout(tm); tm = 0; if (!S.P) return; if (saving) { again = true; return saving; } const P = S.P;
  saving = (async () => { stat("run"); try { const r = await api("/api/projects/" + P.id, P, "PUT"); P.rev = r.rev; if (S.P?.id === P.id) S.P.rev = r.rev; stat("ok"); } catch (e) { stat("err"); if (e.status === 409) { toast("Ten projekt zmieniono w innym oknie. Wczytuję nowszą wersję.", { err: 1 }); await open(P.id); } else { fail(e); tm = setTimeout(save, 4000); } } finally { saving = null; } if (again) { again = false; return save(); } })(); return saving;
}
export async function open(id) { const P = await api("/api/projects/" + id); U = []; R = []; base = null; S.live = false; S.P = { ...M.newProject(), ...P, captions: { ...M.CAPTIONS0, ...P.captions } }; S.sel = []; S.words = []; S.t = 0; S.play = false; player.stop(); player.setProject(id); engine.setProject(id); document.fonts.load('800 20px "Hanken Grotesk"'); emit("open"); emit("change"); return S.P; }
export async function close() { stop(); if (tm || saving) await save(); S.P = null; emit("open"); }

/* ---- transport ---- */
export const total = () => S.P ? M.total(S.P) : 0; export const snapF = t => { const f = S.P?.fps || 30; return Math.round(t * f) / f; };
export function seek(t, o = {}) { S.t = M.clamp(o.raw ? t : snapF(t), 0, Math.max(0, total())); if (S.play && !o.keep) { player.start(S.t); } emit("time"); }
export async function play() { if (S.play || !total()) return; if (S.t >= total() - .05) S.t = 0; S.play = true; emit("play"); await player.start(S.t); }
export function stop() { if (!S.play) return; S.play = false; player?.stop(); S.t = snapF(S.t); emit("play"); emit("time"); }

/* ---- zadania serwera ---- */
const waits = new Map(); let es;
const got = j => { S.jobs.set(j.id, j); const w = waits.get(j.id); if (w) { w.cb?.(j); if (j.state === "done") { waits.delete(j.id); w.ok(j.res); } else if (j.state === "error" || j.state === "canceled") { waits.delete(j.id); const e = new Error(j.msg || "Anulowano"); e.canceled = j.state === "canceled"; w.no(e); } } emit("job", j); };
export function job(id, cb) { return new Promise((ok, no) => { waits.set(id, { ok, no, cb }); const j = S.jobs.get(id); if (j) got(j); }); }
export const cancelJob = id => api(`/api/jobs/${id}/cancel`, {});
export const winId = Math.random().toString(36).slice(2, 10);
export function connect(onEvent) { es = new EventSource("/api/events?id=" + winId); es.onmessage = e => { const m = JSON.parse(e.data); if (m.type === "job") got(m.job); else onEvent(m); }; es.onopen = async () => { try { for (const j of await api("/api/jobs")) if (waits.has(j.id)) got(j); } catch { } }; }
export async function setSettings(o) { const r = await api("/api/settings", o); S.set = r.settings; S.st.export_dir = r.export_dir; emit("settings"); }
addEventListener("visibilitychange", () => { if (document.hidden && tm) save(); }); addEventListener("beforeunload", e => { if (S.P && S.save !== "ok") { save(); e.preventDefault(); } });
/* Ustawia właściwość klipu; gdy ma klatki kluczowe, zapisuje klatkę w miejscu głowicy. */
export const setP = (c, k, v) => { if (c.kf?.[k]) M.setKf(c, k, M.clamp(S.t - c.t, 0, c.dur), M.r3(v)); else c[k] = M.r3(v); };
export const getP = (c, k, d = 0) => M.prop(c, k, M.clamp(S.t - c.t, 0, c.dur), d);
