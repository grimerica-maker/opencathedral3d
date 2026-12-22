// Puts the small web versions and thumbnails in public/m. Uses the local file store when there is one, otherwise the repository's files branch. Every file is checked against its SHA-256.
import fs from 'node:fs'; import path from 'node:path'; import crypto from 'node:crypto';
const { base } = JSON.parse(fs.readFileSync('data/release.json', 'utf8')), models = JSON.parse(fs.readFileSync('data/models.json', 'utf8'));
const store = process.env.OC3D_BLOBS ?? path.join('..', 'data', 'blobs'), out = 'public/m'; fs.mkdirSync(out, { recursive: true });
const want = new Map(models.flatMap(m => m.files.filter(f => /^(lod|thumb)/.test(f.role)).map(f => [`${f.sha256}.${f.name.split('.').pop()}`, { ...f, model: m.id }])));
for (const f of fs.readdirSync(out)) if (!want.has(f)) fs.rmSync(path.join(out, f));
const sha = b => crypto.createHash('sha256').update(b).digest('hex'); let got = 0, bytes = 0;
async function one([name, f]) {
  const to = path.join(out, name), local = path.join(store, f.sha256.slice(0, 2), f.sha256); bytes += f.bytes; if (fs.existsSync(to) && fs.statSync(to).size === f.bytes) return;
  if (fs.existsSync(local)) { fs.copyFileSync(local, to); got++; return; }
  for (let n = 1; ; n++) { try { const r = await fetch(`${base}/${f.model}/${f.name}`); if (!r.ok) throw Error('HTTP ' + r.status); const b = Buffer.from(await r.arrayBuffer()); if (sha(b) !== f.sha256) throw Error('checksum mismatch'); fs.writeFileSync(to, b); got++; return; } catch (e) { if (n === 5) throw Error(`${f.model}/${f.name}: ${e.message}`); await new Promise(r => setTimeout(r, n * 2000)); } }
}
const q = [...want]; await Promise.all(Array.from({ length: 8 }, async () => { while (q.length) await one(q.shift()); }));
console.log(`${want.size} web files ready, ${(bytes / 1e6).toFixed(0)} MB, ${got} new`);
