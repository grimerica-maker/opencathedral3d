import fs from 'node:fs'; import path from 'node:path';
export type Coverage = 'complete_scan' | 'partial_scan' | 'architectural_model' | 'image_reconstruction' | 'approximate_reconstruction' | 'historical_only' | 'awaiting';
export type Cathedral = { id: string; name: string; country: string | null; lat: number | null; lon: number | null; state: string; inception: number | null; tradition: string | null; styles: string[]; height_m: number | null; length_m: number | null; width_m: number | null; commons_category: string | null; enwiki: string | null; has_photo: boolean; has_plan: boolean; sitelinks: number; coverage: Coverage; source: string };
export type AFile = { role: string; format: string; name: string; sha256: string; bytes: number; detail: { triangles?: number; points?: number } };
export type Model = { id: string; cathedral_id: string; title: string; part: string; view: string; coverage: Coverage; geometry_basis: 'measured' | 'modelled' | 'ai_assisted'; method: string; method_stated: boolean; creator: string; rights: string; licence_name: string; licence_url: string; source: string; source_url: string; original_url: string; doi: string | null; rights_checked_at: string; rights_evidence: string; scale_verified: boolean; stats: any; cam: [number, number]; walk: { eye: [number, number, number]; az: number; pitch: number } | null; quality: { score: number; detail: number; colour: number; extent: number; record: number }; notes: string | null; attribution: string; files: AFile[]; original: AFile };
export type Candidate = { source: string; source_id: string; title: string; creator: string | null; page_url: string; rights: string; rights_reason: string; flags: string[]; cathedral_id: string | null; status: string; kind: string };
const cache = new Map<string, any>();
function load<T>(n: string): T { if (!cache.has(n)) cache.set(n, JSON.parse(fs.readFileSync(path.join(process.cwd(), 'data', n + '.json'), 'utf8'))); return cache.get(n); }
export const cathedrals = () => load<Cathedral[]>('cathedrals');
// Files the site can really serve: the web versions, plus the formats and sizes that release.json says are hosted.
export const models = () => { if (!cache.has('hosted')) { const h = load<{ formats: string[]; max_bytes: number }>('release'); cache.set('hosted', load<Model[]>('models').map(m => ({ ...m, original: m.files.find(f => f.role === 'original')!, files: m.files.filter(f => /^(lod|thumb)/.test(f.role) || (f.role === 'export' && h.formats.includes(f.format) && f.bytes <= h.max_bytes)) }))); } return cache.get('hosted') as Model[]; };
export const candidates = () => load<Candidate[]>('candidates');
export const summary = () => load<any>('summary');
export const cathedral = (id: string) => { if (!cache.has('byId')) cache.set('byId', new Map(cathedrals().map(c => [c.id, c]))); return cache.get('byId').get(id) as Cathedral | undefined; };
const fold = (s: string) => s.normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase();
export type Query = { q?: string; country?: string; state?: string; coverage?: string; tradition?: string };
export function search(p: Query) { const ws = fold(p.q ?? '').split(/\s+/).filter(Boolean);
  return cathedrals().filter(c => (!p.country || c.country === p.country) && (!p.state || c.state === p.state) && (!p.coverage || c.coverage === p.coverage) && (!p.tradition || c.tradition === p.tradition) && (!ws.length || (h => ws.every(w => h.includes(w)))(fold(c.name + ' ' + (country(c.country) ?? ''))))); }
const regions = new Intl.DisplayNames(['en'], { type: 'region' });
export const country = (c: string | null) => { try { return c ? regions.of(c) ?? c : null; } catch { return c; } };
