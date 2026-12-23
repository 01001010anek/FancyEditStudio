/* Segmentacja osoby i wykrywanie twarzy (MediaPipe, wszystko lokalnie w oknie, modele są w paczce). */
import { FilesetResolver, ImageSegmenter, FaceDetector } from "/static/vendor/vision_bundle.mjs";
const V = "/static/vendor/"; let fs, seg, face, segP, faceP;
const files = () => fs ||= FilesetResolver.forVisionTasks(V + "wasm");
export const segReady = () => !!seg;
export const loadSeg = () => segP ||= files().then(f => ImageSegmenter.createFromOptions(f, { baseOptions: { modelAssetPath: V + "models/selfie_segmenter.tflite", delegate: "CPU" }, runningMode: "IMAGE", outputCategoryMask: false, outputConfidenceMasks: true })).then(s => seg = s);
export const loadFace = () => faceP ||= files().then(f => FaceDetector.createFromOptions(f, { baseOptions: { modelAssetPath: V + "models/blaze_face_short_range.tflite", delegate: "CPU" }, runningMode: "IMAGE", minDetectionConfidence: .45 })).then(s => face = s);
const box = document.createElement("canvas"); box.width = box.height = 256; const bx = box.getContext("2d", { willReadFrequently: true });
/* draw(ctx, w, h) maluje klatkę na kwadracie 256; prev = poprzednia maska (wygładzanie w czasie). -> {data: Uint8Array, w, h, f: Float32Array} */
export function segment(draw, prev) {
  draw(bx, 256, 256); const r = seg.segment(box), m = r.confidenceMasks[0], a = m.getAsFloat32Array(), w = m.width, h = m.height, f = new Float32Array(a.length), d = new Uint8Array(a.length);
  if (prev && prev.length === a.length) for (let i = 0; i < a.length; i++) { const k = Math.abs(a[i] - prev[i]) > .5 ? .85 : .6; f[i] = prev[i] + (a[i] - prev[i]) * k; } else f.set(a); for (let i = 0; i < f.length; i++) d[i] = f[i] * 255; r.close?.(); return { data: d, w, h, f };
}
const fc = document.createElement("canvas"), fx = fc.getContext("2d", { willReadFrequently: true });
/* Największa twarz bliska poprzedniej -> [x, y, szerokość] w ułamkach kadru albo null. Szeroki kadr sprawdzany też w kwadratowych kafelkach. */
export function detectFace(draw, w, h, prev) {
  const k = 512 / Math.min(w, h), W = Math.round(w * k), H = Math.round(h * k); if (fc.width !== W || fc.height !== H) { fc.width = W; fc.height = H; } draw(fx, W, H); let all = [];
  const run = (el, ox, oy) => { for (const d of face.detect(el).detections) { const b = d.boundingBox; all.push([(b.originX + b.width / 2 + ox) / W, (b.originY + b.height / 2 + oy) / H, b.width / W, d.categories?.[0]?.score || .5]); } };
  run(fc, 0, 0); if (!all.length && Math.max(W, H) / Math.min(W, H) > 1.25) { const s = Math.min(W, H), c = document.createElement("canvas"); c.width = c.height = s; const x = c.getContext("2d"), n = 3; for (let i = 0; i < n; i++) { const ox = (W - s) * i / (n - 1), oy = (H - s) * i / (n - 1); x.drawImage(fc, -ox, -oy); run(c, ox, oy); if (H <= W && W === H) break; } }
  if (!all.length) return null; const sc = f => f[2] * 4 + f[3] - (prev ? Math.hypot(f[0] - prev[0], f[1] - prev[1]) * 2.5 : 0); return all.sort((a, b) => sc(b) - sc(a))[0];
}
/* Ruch jak u operatora: uzupełnia braki, uśrednia i ma martwą strefę, więc kadr nie drga. */
export function smooth(raw, fps, dead = .025) {
  const n = raw.length, ok = raw.map((v, i) => v == null ? -1 : i).filter(i => i >= 0); if (!ok.length) return null; const x = raw.map((v, i) => { if (v != null) return v; const a = ok.filter(j => j < i).pop(), b = ok.find(j => j > i); return a == null ? raw[b] : b == null ? raw[a] : raw[a] + (raw[b] - raw[a]) * (i - a) / (b - a); });
  const R = Math.max(1, Math.round(fps * .7)), s = x.map((_, i) => { let t = 0, w = 0; for (let j = -R; j <= R; j++) { const v = x[Math.max(0, Math.min(n - 1, i + j))], k = 1 - Math.abs(j) / (R + 1); t += v * k; w += k; } return t / w; }); let c = s[0];
  return s.map(v => { const d = v - c; if (Math.abs(d) > dead) c += (d - Math.sign(d) * dead) * (1 - Math.exp(-5 / fps)); return Math.round(c * 1e4) / 1e4; });
}
