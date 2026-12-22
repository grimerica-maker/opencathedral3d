// node optimize.mjs <in.glb> <outdir> [up as x,y,z]  -> lod0/1/2.glb (web), standard.glb (uncompressed, for conversion), report.json
import { NodeIO, getBounds } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, prune, weld, simplify, textureCompress, meshopt, quantize, transformPrimitive, dequantize } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder, MeshoptSimplifier } from 'meshoptimizer';
import draco3d from 'draco3dgltf'; import sharp from 'sharp'; import fs from 'node:fs'; import path from 'node:path';
const [,, input, out, up] = process.argv; fs.mkdirSync(out, { recursive: true });
await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready, MeshoptSimplifier.ready]);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder, 'draco3d.decoder': await draco3d.createDecoderModule() });
import { Logger } from '@gltf-transform/core';
const doc = await io.read(input); doc.setLogger(new Logger(Logger.Verbosity.ERROR)); const root = doc.getRoot(); const report = { repairs: {} };
const each = (d, f) => d.getRoot().listMeshes().forEach(m => m.listPrimitives().forEach(p => f(p, m)));
const tris = d => { let n = 0; each(d, p => { if (p.getMode() === 4) n += (p.getIndices()?.getCount() ?? p.getAttribute('POSITION').getCount()) / 3; }); return Math.round(n); };
const pts = d => { let n = 0; each(d, p => { if (p.getMode() === 0) n += p.getAttribute('POSITION').getCount(); }); return n; };
report.source = { triangles: tris(doc), points: pts(doc), meshes: root.listMeshes().length, textures: root.listTextures().map(t => (t.getSize() || []).join('x')), generator: root.getAsset().generator };
const isPoints = report.source.triangles === 0;

// 1. Bake node transforms, so every export carries the same coordinates.
const scene = root.getDefaultScene() ?? root.listScenes()[0]; const done = new Set();
scene.traverse(n => { const m = n.getMesh(); if (m && !done.has(m)) { done.add(m); m.listPrimitives().forEach(p => transformPrimitive(p, n.getWorldMatrix())); } });
const flat = []; scene.traverse(n => { if (n.getMesh()) flat.push(n); }); flat.forEach(n => { n.setSkin(null); });
const holder = doc.createNode('model'); flat.forEach(n => holder.addChild(doc.createNode(n.getMesh().getName() || 'part').setMesh(n.getMesh())));
scene.listChildren().forEach(c => scene.removeChild(c)); scene.addChild(holder);

// 1b. Level models published on their side: the shortest turn that takes the given up direction to +Y.
if (up) { let [x, y, z] = up.split(',').map(Number); const l = Math.hypot(x, y, z); x /= l; y /= l; z /= l; const k = 1 / (1 + y);
  const R = [1 - x*x*k, x, -x*z*k, 0, -x, y, -z, 0, -x*z*k, z, 1 - z*z*k, 0, 0, 0, 0, 1];   // column-major
  each(doc, p => transformPrimitive(p, R)); report.levelled = [x, y, z]; }

// 2. Repair: drop triangles with bad or repeated corners, then exact duplicates.
let bad = 0, degenerate = 0, dup = 0;
// Unlit surfaces ignore normals, and per-face normals split every vertex, which stops simplification dead.
each(doc, p => { if (p.getMaterial()?.getExtension('KHR_materials_unlit')) p.setAttribute('NORMAL', null); });
await doc.transform(dequantize(), dedup()); if (!isPoints) await doc.transform(weld());
each(doc, p => { if (p.getMode() !== 4) return; const a = p.getAttribute('POSITION').getArray(), ix = p.getIndices().getArray(), keep = new Uint32Array(ix.length), seen = new Set(); let k = 0; const N = a.length / 3;
  for (let i = 0; i < ix.length; i += 3) { const [x, y, z] = [ix[i], ix[i + 1], ix[i + 2]];
    if (x === y || y === z || x === z) { degenerate++; continue; }
    if (!Number.isFinite(a[x*3]+a[x*3+1]+a[x*3+2]+a[y*3]+a[y*3+1]+a[y*3+2]+a[z*3]+a[z*3+1]+a[z*3+2])) { bad++; continue; }
    const ux=a[y*3]-a[x*3],uy=a[y*3+1]-a[x*3+1],uz=a[y*3+2]-a[x*3+2],vx=a[z*3]-a[x*3],vy=a[z*3+1]-a[x*3+1],vz=a[z*3+2]-a[x*3+2];
    if (Math.hypot(uy*vz-uz*vy, uz*vx-ux*vz, ux*vy-uy*vx) === 0) { degenerate++; continue; }
    if (N < 9e4) { const s = [x, y, z].sort((m, n) => m - n), key = (s[0] * N + s[1]) * N + s[2]; if (seen.has(key)) { dup++; continue; } seen.add(key); }
    keep[k++] = x; keep[k++] = y; keep[k++] = z; }
  p.getIndices().setArray(keep.slice(0, k)); });
report.repairs = { nonFinite: bad, degenerate, duplicate: dup };

// 3. Normalise: Y up, centred on the origin, lowest point on the ground. Scale is left alone and recorded as unverified.
const b = getBounds(scene), t = [-(b.min[0] + b.max[0]) / 2, -b.min[1], -(b.min[2] + b.max[2]) / 2];
const M = [1,0,0,0, 0,1,0,0, 0,0,1,0, ...t, 1]; const moved = new Set(); each(doc, p => { const q = p.getAttribute('POSITION'); if (!moved.has(q)) { moved.add(q); const a = q.getArray(); for (let i = 0; i < a.length; i += 3) { a[i] += t[0]; a[i+1] += t[1]; a[i+2] += t[2]; } q.setArray(a); } });
report.normalisation = { translation: t, up: 'Y', scale: 1 }; report.size = b.max.map((v, i) => v - b.min[i]);
root.listMaterials().forEach(m => { m.setDoubleSided(true).setMetallicFactor(0); });
await doc.transform(prune()); report.repaired = { triangles: tris(doc), points: pts(doc) };

function thin(d, target) { const total = pts(d); if (total <= target) return; const step = total / target;
  each(d, p => { const n = p.getAttribute('POSITION').getCount(), pick = []; for (let i = 0; i < n; i += step) pick.push(Math.floor(i));
    for (const s of p.listSemantics()) { const a = p.getAttribute(s), e = a.getElementSize(), src = a.getArray(), dst = new src.constructor(pick.length * e); pick.forEach((j, i) => { for (let c = 0; c < e; c++) dst[i*e+c] = src[j*e+c]; }); p.setAttribute(s, d.createAccessor().setType(a.getType()).setArray(dst).setNormalized(a.getNormalized()).setBuffer(d.getRoot().listBuffers()[0])); }
    p.setIndices(null); }); }
import { cloneDocument } from '@gltf-transform/functions';
async function level(name, target, error, web) {
  const d = cloneDocument(doc).setLogger(new Logger(Logger.Verbosity.ERROR)), n = tris(d);
  if (isPoints) thin(d, target); else if (n > target) await d.transform(simplify({ simplifier: MeshoptSimplifier, ratio: target / n, error, lockBorder: false }));
  await d.transform(prune());
  if (web) { await d.transform(textureCompress({ encoder: sharp, targetFormat: 'webp', quality: 82, resize: web })); await d.transform(isPoints ? quantize({ quantizePosition: 16 }) : meshopt({ encoder: MeshoptEncoder, level: 'medium' })); }
  const f = path.join(out, name + '.glb'); await io.write(f, d); report[name] = { triangles: tris(d), points: pts(d), bytes: fs.statSync(f).size }; }
// Scanner colours are sRGB, but glTF vertex colours are linear. Survey exports keep the original values.
if (process.env.OC3D_SCAN) { await level('scan', 2e6, 0.01, null); each(doc, p => { const c = p.getAttribute('COLOR_0'); if (!c) return; const a = c.getArray(), f = a instanceof Float32Array, n = c.getElementSize(), d = new Uint16Array(a.length); for (let i = 0; i < a.length; i++) { const v = f ? a[i] : a[i] / 255; d[i] = Math.round(65535 * (i % n === 3 ? v : v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)); } c.setArray(d).setNormalized(true); }); }
await level('lod0', isPoints ? 2e6 : 1e6, 0.002, [2048, 2048]);
await level('lod1', isPoints ? 6e5 : 25e4, 0.01, [1024, 1024]);
await level('lod2', isPoints ? 1.5e5 : 4e4, 0.05, [512, 512]);
await level('standard', isPoints ? 2e6 : 3e5, 0.01, null);
fs.writeFileSync(path.join(out, 'report.json'), JSON.stringify(report, null, 1)); console.log(JSON.stringify(report));
