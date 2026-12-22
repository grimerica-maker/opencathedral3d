// node thumb.mjs <jobs.json>  jobs: [{file, out, cam:[azimuth, elevation, distance]}]
import { chromium } from 'playwright-core'; import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import sharp from 'sharp';
const jobs = JSON.parse(fs.readFileSync(process.argv[2])); const here = import.meta.dirname;
const types = { '.html': 'text/html', '.js': 'text/javascript', '.wasm': 'application/wasm', '.glb': 'model/gltf-binary' };
const srv = http.createServer((q, s) => { const u = q.url.split('?')[0]; const m = u.match(/^\/m\/(\d+)$/); const f = m ? jobs[+m[1]].file : path.join(here, path.normalize(u)); if (!fs.existsSync(f)) { s.writeHead(404); return s.end(); } s.writeHead(200, { 'content-type': (m ? 'model/gltf-binary' : types[path.extname(f)]) || 'application/octet-stream' }); fs.createReadStream(f).pipe(s); }).listen(0);
const port = srv.address().port;
const b = await chromium.launch({ executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome', args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
for (const [i, j] of jobs.entries()) { const p = await b.newPage({ viewport: { width: 1200, height: 900 } }); await p.goto(`http://localhost:${port}/view.html`); await p.waitForFunction('window.ready'); await p.evaluate(u => window.load(u), '/m/' + i);
  const d = await p.evaluate(([a, e]) => window.shot(a, e, 1.05), j.cam); // Crop to the model, then centre it with an even margin, so nothing is cut off.
  const bg = '#e4e7ea', cut = await sharp(Buffer.from(d.split(',')[1], 'base64')).trim({ background: bg, threshold: 12 }).toBuffer();
  await sharp(cut).resize(1080, 780, { fit: 'contain', background: bg }).extend({ top: 60, bottom: 60, left: 60, right: 60, background: bg }).webp({ quality: 84 }).toFile(j.out); await p.close(); }
await b.close(); srv.close();
