/* Małe klocki interfejsu: elementy, kontrolki, menu, okna, komunikaty. */
import { ICONS } from "./icons.js"; import { clamp } from "./model.js";
export const $ = (s, r = document) => r.querySelector(s);
export function h(tag, a, ...kids) {
  const [t, ...cls] = tag.split("."), e = document.createElement(t || "div"); if (cls.length) e.className = cls.join(" ");
  if (a && (a instanceof Node || Array.isArray(a) || typeof a !== "object")) { kids.unshift(a); a = null; }
  for (const k in a || {}) { const v = a[k]; if (v == null || v === false) continue; if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else if (k === "style" && typeof v === "object") Object.assign(e.style, v); else if (k === "class") e.className += " " + v; else if (k in e && !["list", "form", "width", "height"].includes(k)) e[k] = v; else e.setAttribute(k, v === true ? "" : v); }
  e.append(...kids.flat(9).filter(x => x != null && x !== false)); return e;
}
export const icon = (n, s = 16) => { const e = document.createElementNS("http://www.w3.org/2000/svg", "svg"); for (const [k, v] of Object.entries({ viewBox: "0 0 24 24", width: s, height: s, fill: "none", stroke: "currentColor", "stroke-width": 1.5 * 24 / 18, "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" })) e.setAttribute(k, v); e.innerHTML = ICONS[n] || ""; return e; };
export const btn = (label, onclick, o = {}) => h("button.btn" + (o.kind ? "." + o.kind : ""), { type: "button", onclick, disabled: o.disabled, title: o.title, "data-t": o.id }, o.icon && icon(o.icon), label && h("span", label));
export const ib = (ic, title, onclick, o = {}) => h("button.ib" + (o.on ? ".on" : ""), { type: "button", title: title + (o.key ? "  " + o.key : ""), "aria-label": title, onclick, disabled: o.disabled, "data-t": o.id }, icon(ic, o.size));
export const fmtT = (t, d = 1) => { t = Math.max(0, t); const m = Math.floor(t / 60), s = t - m * 60; return m + ":" + (d ? s.toFixed(d) : String(Math.floor(s))).padStart(d ? 3 + d : 2, "0"); };
export const fmtTC = (t, fps = 30) => { const f = Math.round(Math.max(0, t) * fps), p = n => String(n).padStart(2, "0"); return p(Math.floor(f / fps / 60)) + ":" + p(Math.floor(f / fps) % 60) + ":" + p(f % fps); };
export const plural = (n, a, b, c) => n + " " + (n === 1 ? a : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 12 || n % 100 > 14) ? b : c);

/* ---- kontrolki: każda dostaje wartość i on(v, faza); faza "live" w trakcie ruchu, "end" po puszczeniu ---- */
const show = (v, o) => { const x = v * (o.mul || 1); return (o.signed && x > 0 ? "+" : "") + x.toFixed(o.dec ?? (o.mul ? 0 : 2)) + (o.unit || ""); };
export function slider(label, v, on, o = {}) {
  const min = o.min ?? 0, max = o.max ?? 1, step = o.step ?? (max - min) / 200, def = o.def ?? 0; let cur = v, drag = false;
  const fill = h("i.sl-f"), kn = h("i.sl-k"), bar = h("div.sl-b", { role: "slider", tabIndex: 0, "aria-label": label, "aria-valuemin": min, "aria-valuemax": max }, h("i.sl-r"), fill, kn), num = h("input.sl-n", { type: "text", spellcheck: false, "aria-label": label + ": wartość" });
  const pos = x => clamp((x - min) / (max - min)), draw = () => { const p = pos(cur), z = pos(clamp(def, min, max)); fill.style.left = Math.min(p, z) * 100 + "%"; fill.style.width = Math.abs(p - z) * 100 + "%"; kn.style.left = p * 100 + "%"; if (document.activeElement !== num) num.value = show(cur, o); bar.setAttribute("aria-valuenow", cur); };
  const set = (x, ph) => { x = clamp(Math.round(x / step) * step, min, max); if (Math.abs(x) < 1e-9) x = 0; cur = +x.toFixed(4); draw(); on(cur, ph); };
  bar.onpointerdown = e => { if (e.button) return; bar.setPointerCapture(e.pointerId); drag = true; const r = bar.getBoundingClientRect(), go = (e, ph) => { let x = min + clamp((e.clientX - r.left) / r.width) * (max - min); if (Math.abs(x - def) < (max - min) * .015) x = def; set(x, ph); }; go(e, "live"); bar.onpointermove = e => drag && go(e, "live"); bar.onpointerup = bar.onpointercancel = () => { if (!drag) return; drag = false; bar.onpointermove = null; on(cur, "end"); }; };
  bar.ondblclick = () => set(def, "end"); bar.onkeydown = e => { const k = { ArrowLeft: -1, ArrowRight: 1, ArrowDown: -1, ArrowUp: 1 }[e.key]; if (k) { e.preventDefault(); e.stopPropagation(); set(cur + k * step * (e.shiftKey ? 10 : 1), "end"); } };
  num.onfocus = () => { num.value = +(cur * (o.mul || 1)).toFixed(o.dec ?? 2); num.select(); }; num.onchange = () => { const x = parseFloat(num.value.replace(",", ".")); if (!isNaN(x)) set(x / (o.mul || 1), "end"); }; num.onblur = draw; num.onkeydown = e => { e.stopPropagation(); if (e.key === "Enter") num.blur(); };
  draw(); const el = h("div.sl", h("div.sl-h", h("label", { title: "Dwuklik na suwaku: wartość domyślna" }, label), o.kf, num), bar); el.set = x => { if (!drag) { cur = x; draw(); } }; return el;
}
export const row = (label, ...c) => h("div.row", h("label", label), h("div.row-c", c));
export const toggle = (label, v, on, o = {}) => h("label.tg", { title: o.title }, h("span", label, o.hint && h("small", o.hint)), h("input", { type: "checkbox", role: "switch", checked: !!v, "data-t": o.id, onchange: e => on(e.target.checked) }));
export const select = (v, opts, on, o = {}) => h("select.sel", { onchange: e => on(e.target.value), title: o.title, "aria-label": o.title, "data-t": o.id }, opts.map(([k, l]) => h("option", { value: k, selected: k === v }, l)));
export const seg = (v, opts, on, o = {}) => h("div.seg", { role: "group", "aria-label": o.title }, opts.map(([k, l, ic]) => h("button", { type: "button", class: k === v ? "on" : "", title: ic ? l : null, "data-t": o.id && o.id + "-" + k, onclick: () => on(k) }, ic ? icon(ic) : l)));
export function color(label, v, on, sw = []) {
  const inp = h("input", { type: "color", value: v, "aria-label": label, oninput: e => { hex.value = e.target.value; dot.style.background = e.target.value; on(e.target.value, "live"); }, onchange: e => on(e.target.value, "end") }), dot = h("span.dot", { style: { background: v } }, inp), hex = h("input.hex", { value: v, spellcheck: false, "aria-label": label + ": kod", onkeydown: e => { e.stopPropagation(); if (e.key === "Enter") hex.blur(); }, onchange: () => { let x = hex.value.trim(); if (!x.startsWith("#")) x = "#" + x; if (/^#[0-9a-f]{6}$/i.test(x)) { inp.value = x; dot.style.background = x; on(x, "end"); } else hex.value = inp.value; } });
  return h("div.row.col", h("label", label), h("div.row-c", sw.slice(0, 6).map(c => h("button.sw", { type: "button", style: { background: c }, title: c, "aria-label": "Kolor " + c, onclick: () => { inp.value = c; hex.value = c; dot.style.background = c; on(c, "end"); } })), dot, hex));
}
export const field = (label, el) => h("div.fld", h("label", label), el);
export const area = (v, on, o = {}) => { const e = h("textarea.in", { value: v, rows: o.rows || 3, placeholder: o.ph || "", spellcheck: false, "data-t": o.id, oninput: () => on(e.value, "live"), onchange: () => on(e.value, "end") }); return e; };
export const input = (v, on, o = {}) => { const e = h("input.in", { value: v, type: o.type || "text", placeholder: o.ph || "", spellcheck: false, "data-t": o.id, oninput: () => on(e.value, "live"), onchange: () => on(e.value, "end") }); return e; };
export function sect(title, open, ontoggle, ...c) { const b = h("div.sc-b", c), e = h("section.sc" + (open ? ".open" : ""), h("button.sc-h", { type: "button", onclick: () => { e.classList.toggle("open"); ontoggle?.(e.classList.contains("open")); } }, title, icon("chevron-down", 14)), b); return e; }

/* ---- menu, okna, komunikaty ---- */
export function menu(x, y, items) {
  $(".menu")?.remove(); const close = () => { m.remove(); removeEventListener("pointerdown", out, true); removeEventListener("keydown", esc, true); }, out = e => { if (!m.contains(e.target)) close(); }, esc = e => { if (e.key === "Escape") { e.stopPropagation(); close(); } };
  const m = h("div.menu", { role: "menu" }, items.filter(Boolean).map(i => i === "-" ? h("hr") : h("button", { type: "button", role: "menuitem", disabled: i.off, class: i.on ? "on" : "", onclick: () => { close(); i.do(); } }, i.icon ? icon(i.icon) : h("i.nic"), h("span", i.label), i.key && h("kbd", i.key))));
  document.body.append(m); const r = m.getBoundingClientRect(); m.style.left = Math.max(8, Math.min(x, innerWidth - r.width - 8)) + "px"; m.style.top = Math.max(8, Math.min(y, innerHeight - r.height - 8)) + "px"; addEventListener("pointerdown", out, true); addEventListener("keydown", esc, true); return m;
}
export const menuAt = (el, items) => { const r = el.getBoundingClientRect(); return menu(r.left, r.bottom + 4, items); };
export function dialog(title, body, foot, o = {}) {
  const prev = document.activeElement, close = () => { d.close(); d.remove(); o.onclose?.(); prev?.focus?.(); }; const d = h("dialog.dlg" + (o.wide ? ".wide" : ""), { "aria-label": title }, h("header", h("h2", title), o.sticky ? null : ib("x", "Zamknij", () => close())), h("div.dlg-b", body), foot && h("footer", foot)); d.oncancel = e => { e.preventDefault(); if (!o.sticky) close(); }; d.onkeydown = e => { if (e.key !== "Escape") e.stopPropagation(); }; d.onpointerdown = e => { if (e.target === d && !o.sticky) close(); };
  document.body.append(d); d.showModal(); d.closeDlg = close; return d;
}
export const ask = (title, text, ok = "OK", danger) => new Promise(r => { let v = false; const d = dialog(title, h("p.lead", text), [btn("Anuluj", () => d.closeDlg()), btn(ok, () => { v = true; d.closeDlg(); }, { kind: danger ? "danger" : "pri", id: "ok" })], { onclose: () => r(v) }); });
export function toast(text, o = {}) {
  const box = $("#toasts") || document.body.appendChild(h("div", { id: "toasts", role: "status" })); const t = h("div.toast" + (o.err ? ".err" : ""), o.err && icon("circle-alert"), h("span", text), o.act && h("button", { type: "button", onclick: () => { t.remove(); o.act[1](); } }, o.act[0]), ib("x", "Zamknij", () => t.remove(), { size: 14 })); (document.querySelector("dialog[open]") || box).append(t); if (t.parentNode !== box) t.classList.add("in-dlg"); while (box.children.length > 3) box.firstChild.remove(); setTimeout(() => t.remove(), o.ms || (o.err ? 9000 : 4500)); return t;
}
export const fail = e => { console.warn(e); toast(e?.message || String(e), { err: 1 }); };
export const guard = fn => async (...a) => { try { return await fn(...a); } catch (e) { fail(e); } };
