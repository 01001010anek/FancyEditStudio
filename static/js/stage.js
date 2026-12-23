/* Podgląd: pętla odtwarzania, malowanie na pauzie, uchwyty do przesuwania na obrazie, transport. */
import * as M from "./model.js"; import { S, on, emit, engine, initEngine, player, select, seek, play, stop, total, clip, one, live, endLive, edit, setP, getP, api, sel } from "./store.js"; import { h, ib, btn, menuAt, fmtTC, fmtT, icon, fail, toast, $ } from "./ui.js"; import * as A from "./actions.js";
let cv, wrap, ov, tc, tt, playB, meter, bar, want = false, busy = false, raf = 0, level = 0, safe = false, dead = false; const { clamp } = M;
export let hold = false; export const setHold = v => { hold = v; }; // eksport zajmuje silnik
const LV = [1080, 720, 540, 360];
function size() { if (!S.P) return; const r = wrap.getBoundingClientRect(), [w, hh] = M.CANVAS[S.P.canvas], k = Math.min((r.width - 32) / w, (r.height - 24) / hh), cw = Math.max(40, Math.round(w * k)), ch = Math.max(40, Math.round(hh * k)); for (const e of [cv, ov]) { e.style.width = cw + "px"; e.style.height = ch + "px"; } }
function res(playing) { const css = Math.min(cv.clientWidth, cv.clientHeight) * (devicePixelRatio || 1), q = S.set.quality ? +S.set.quality : 0; let s = q || LV.filter(v => v >= css * .9).pop() || 1080; if (playing && !q) s = LV[clamp(LV.indexOf(s) + level, 0, 3)]; const [w, hh] = M.canvasSize(S.P, s); if (cv.width !== w || cv.height !== hh) { cv.width = w; cv.height = hh; } }
export async function paint() {
  if (!S.P || S.play || hold || dead) return; if (busy) { want = true; return; } busy = true;
  try { do { want = false; const P = S.P, t = S.t; await engine.prepare(P, t); if (S.play || hold || !S.P) break; res(false); engine.render(S.P, S.t); giz(); err(); } while (want); } catch (e) { console.error(e); } finally { busy = false; } if (want) paint();
}
export const settled = async () => { for (let i = 0; i < 400 && (busy || want); i++) await new Promise(r => setTimeout(r, 10)); };
let last = 0, slow = 0;
function loop(ts) {
  raf = 0; if (!S.play || hold) return; raf = requestAnimationFrame(loop); if (player.t0 == null || !player.on || !player.run || player.c0 == null) return; const t = player.time(), T = total(); if (t >= T - .001) { stop(); S.t = 0; seek(Math.max(0, T - 1 / S.P.fps)); return; }
  S.t = t; const dt = ts - last; last = ts; if (dt > 45) slow++; else slow = Math.max(0, slow - .4); if (slow > 14 && level < 3) { level++; slow = 0; }
  try { engine.tick(S.P, t); res(true); engine.render(S.P, t); } catch (e) { console.error(e); } emit("time");
}
function err() { const ids = engine.clipsAt(S.P, S.t).map(c => c.media).filter(m => engine.errors.has(m)); bar.hidden = !ids.length; if (ids.length) { const m = ids[0]; bar.replaceChildren(icon("circle-alert"), h("span", (S.P.media[m]?.name || "Plik") + ": " + engine.errors.get(m)), btn("Przygotuj ponownie", () => { engine.errors.delete(m); A.reprepare(m).then(paint).catch(fail); })); } }

/* ---- uchwyty ---- */
const css = b => { const k = cv.clientWidth / engine.W; return { x: b.x * k, y: b.y * k, w: b.w * k, h: b.h * k, r: b.r }; }; let gd = null, guides = [];
const NS = "http://www.w3.org/2000/svg", s = (t, a, ...c) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); e.append(...c); return e; };
function giz() {
  if (!S.P || !ov) return; ov.replaceChildren(); const W = cv.clientWidth, H = cv.clientHeight; if (safe) ov.append(s("path", { d: `M0 0H${W}V${H}H0Z M${W * .05} ${H * .1}V${H * .8}H${W * .86}V${H * .45}H${W * .95}V${H * .1}Z`, "fill-rule": "evenodd", class: "g-safe" })); if (S.play) return;
  for (const [ax, v] of guides) ov.append(s("line", ax === "x" ? { x1: v * W, x2: v * W, y1: 0, y2: H, class: "g-line" } : { y1: v * H, y2: v * H, x1: 0, x2: W, class: "g-line" }));
  for (const id of S.sel) { const b0 = engine.boxes.get(id), c = clip(id); if (!b0 || !c || c.kind === "solid") continue; const b = css(b0), g = s("g", { transform: `translate(${b.x} ${b.y}) rotate(${b.r})` }, s("rect", { x: -b.w / 2, y: -b.h / 2, width: b.w, height: b.h, class: "g-box" })); if (S.sel.length === 1) { for (const [i, j] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) { const hx = clamp(b.x + 0, 0, W) - b.x; g.append(s("circle", { cx: i * b.w / 2, cy: j * b.h / 2, r: 6, class: "g-h", "data-h": "s", style: `cursor:${i * j > 0 ? "nwse" : "nesw"}-resize` })); } const ry = b.y - b.h / 2 >= 26 ? -b.h / 2 - 22 : b.y + b.h / 2 <= H - 26 ? b.h / 2 + 22 : -b.h / 2 + 26; g.append(s("line", { x1: 0, x2: 0, y1: ry < 0 ? -b.h / 2 : b.h / 2, y2: ry, class: "g-box" }), s("circle", { cx: 0, cy: ry, r: 6, class: "g-h", "data-h": "r", style: "cursor:grab" })); } ov.append(g); }
  if (S.panel === "caps" && !S.sel.length) for (const k of ["#cap", "#key"]) { const b0 = engine.boxes.get(k); if (!b0) continue; const b = css(b0); ov.append(s("rect", { x: b.x - b.w / 2, y: b.y - b.h / 2, width: b.w, height: b.h, class: "g-box dash" })); }
}
const inside = (b, px, py) => { const a = -b.r * Math.PI / 180, dx = px - b.x, dy = py - b.y, x = dx * Math.cos(a) - dy * Math.sin(a), y = dx * Math.sin(a) + dy * Math.cos(a); return Math.abs(x) <= b.w / 2 + 4 && Math.abs(y) <= b.h / 2 + 4; };
function pick(px, py) { for (const k of ["#cap", "#key"]) { const b = engine.boxes.get(k); if (b && inside(css(b), px, py)) return k; } const order = engine.clipsAt(S.P, S.t).filter(c => c.kind !== "solid" && c.kind !== "adjust").reverse(); return order.find(c => { const b = engine.boxes.get(c.id); return b && inside(css(b), px, py); })?.id || null; }
function down(e) {
  if (e.button || !S.P) return; if (S.play) { stop(); return; } const r = ov.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top, hd = e.target.dataset?.h; const cur = one(), cb = cur && engine.boxes.get(cur.id); let id = hd ? cur.id : cb && cur.kind !== "video" && inside(css(cb), px, py) ? cur.id : pick(px, py);
  if (!id) return select([]); if (id[0] !== "#") select(id); else { select([]); if (S.panel !== "caps") emit("panel", "caps"); } const c = id[0] === "#" ? null : clip(id), b = css(engine.boxes.get(id)); gd = { id, hd, px, py, b, c0: c && { x: getP(c, "x"), y: getP(c, "y"), s: getP(c, "s", 1), r: getP(c, "r") }, cap: { ...S.P.captions } }; ov.setPointerCapture(e.pointerId);
}
function move(e) {
  if (!gd) return; const r = ov.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top, W = r.width, H = r.height; if (!gd.on && Math.hypot(px - gd.px, py - gd.py) < 3) return; gd.on = 1; guides = [];
  if (!gd.c0) return live(P => { const y = clamp((gd.id === "#cap" ? gd.cap.y : gd.cap.keyY) + (py - gd.py) / H, .05, .95); P.captions[gd.id === "#cap" ? "y" : "keyY"] = M.r3(y); }, "stage");
  live(() => {
    const c = clip(gd.id), o = gd.c0; if (gd.hd === "s") { let k = Math.hypot(px - gd.b.x, py - gd.b.y) / Math.max(4, Math.hypot(gd.px - gd.b.x, gd.py - gd.b.y)); setP(c, "s", clamp(o.s * k, .02, 10)); }
    else if (gd.hd === "r") { let a = o.r + (Math.atan2(py - gd.b.y, px - gd.b.x) - Math.atan2(gd.py - gd.b.y, gd.px - gd.b.x)) * 180 / Math.PI; a = ((a + 540) % 360) - 180; const q = Math.round(a / 15) * 15; if (e.shiftKey || Math.abs(a - Math.round(a / 90) * 90) < 3) a = e.shiftKey ? q : Math.round(a / 90) * 90; setP(c, "r", a); }
    else { let x = o.x + (px - gd.px) / W, y = o.y + (py - gd.py) / H; if (!e.altKey) { const bx = gd.b.x / W - .5 - o.x, by = gd.b.y / H - .5 - o.y, hw = gd.b.w / W / 2, hh = gd.b.h / H / 2, tr = (v, off, half, ax) => { for (const [p, g] of [[0, 0], [-half, -.45], [half, .45], [-half, -.5], [half, .5]]) if (Math.abs(v + off + p - g) < 5 / (ax === "x" ? W : H)) { guides.push([ax, g + .5]); return g - off - p; } return v; }; x = tr(x, bx, hw, "x"); y = tr(y, by, hh, "y"); } setP(c, "x", x); setP(c, "y", y); }
  }, "stage");
}
function up() { if (!gd) return; const g = gd; gd = null; guides = []; if (g.on) endLive("stage"); else giz(); }

/* ---- transport ---- */
export const toCut = d => { const ps = [...new Set([0, total(), ...M.onTrack(S.P, M.MAIN).flatMap(c => [c.t, M.end(c)]), ...(S.P.markers || []).map(m => m.t)])].sort((a, b) => a - b), t = S.t; const p = d < 0 ? ps.filter(x => x < t - .02).pop() : ps.find(x => x > t + .02); if (p != null) { stop(); seek(p); } };
export const toggle = () => S.play ? stop() : play();
export async function shot() { const t = S.t, c = await engine.still(S.P, t, 1080), b = await new Promise(r => c.toBlob(r, "image/png")); const r = await api("/api/still?name=" + encodeURIComponent(S.P.name + " okładka"), b); toast("Zapisano klatkę jako PNG", { act: ["Pokaż", () => api("/api/reveal", { path: r.path }).catch(fail)] }); paint(); }
export function mount(root) {
  cv = h("canvas.view"); ov = s("svg", { class: "ov", "aria-hidden": "true" }); bar = h("div.st-err", { hidden: true }); wrap = h("div.st-w", h("div.st-c", cv, ov), bar); initEngine(cv); tc = h("b"); tt = h("span"); meter = h("i"); playB = ib("play", "Odtwórz", toggle, { key: "Spacja", size: 20, id: "play" }); playB.classList.add("play");
  const q = h("button.mini", { type: "button", title: "Jakość podglądu", onclick: () => menuAt(q, [["", "Auto"], ["1080", "1080p"], ["720", "720p"], ["540", "540p"], ["360", "360p"]].map(([v, l]) => ({ label: l, on: (S.set.quality || "") === v, do: () => { S.set.quality = v; level = 0; q.firstChild.textContent = l; paint(); } }))) }, h("span", "Auto"), icon("chevron-down", 12));
  root.append(wrap, h("div.tp", h("div.tp-l", h("div.tc", tc, tt)), h("div.tp-m", ib("skip-back", "Poprzednie cięcie", () => toCut(-1), { key: "↑" }), playB, ib("skip-forward", "Następne cięcie", () => toCut(1), { key: "↓" })), h("div.tp-r", h("div.vu", { title: "Poziom dźwięku" }, meter), q, ib("square-dashed", "Strefy zasłaniane przez aplikacje (orientacyjnie)", e => { safe = !safe; e.currentTarget.classList.toggle("on", safe); giz(); }), ib("image", "Zapisz klatkę jako PNG", () => shot().catch(fail)), ib("maximize", "Pełny ekran", () => document.fullscreenElement ? document.exitFullscreen() : wrap.requestFullscreen(), { key: "F" }))));
  ov.addEventListener("pointerdown", down); ov.addEventListener("pointermove", move); ov.addEventListener("pointerup", up); ov.addEventListener("pointercancel", up); ov.addEventListener("dblclick", e => { const c = one(); if (c && (c.kind === "text" || c.kind === "gfx")) emit("edittext", c.id); }); wrap.addEventListener("pointerdown", e => { if (e.target === wrap || e.target.classList.contains("st-c")) { select([]); } });
  cv.addEventListener("webglcontextlost", e => { e.preventDefault(); dead = true; bar.hidden = false; bar.replaceChildren(icon("circle-alert"), h("span", "Karta graficzna zresetowała obraz."), btn("Wczytaj okno ponownie", () => location.reload())); });
  new ResizeObserver(() => { size(); paint(); }).observe(wrap); let mt = 0; const time = () => { tc.textContent = fmtTC(S.t, S.P?.fps); tt.textContent = fmtTC(total(), S.P?.fps); const l = S.play ? player.level() : 0; mt = Math.max(l, mt * .86); meter.style.transform = `scaleX(${Math.min(1, mt).toFixed(3)})`; };
  on("time", () => { time(); if (!S.play) paint(); }); on("live", () => { time(); paint(); }); on("change", () => { size(); time(); paint(); }); on("sel panel", () => requestAnimationFrame(giz)); on("play", () => { playB.replaceChildren(icon(S.play ? "pause" : "play", 20)); playB.title = S.play ? "Pauza  Spacja" : "Odtwórz  Spacja"; if (S.play) { last = performance.now(); slow = 0; giz(); player.c0 = null; if (!raf) raf = requestAnimationFrame(loop); } else { mt = 0; paint(); } }); on("open", () => { if (S.P) { size(); level = 0; } });
}
