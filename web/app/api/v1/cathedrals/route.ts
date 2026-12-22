import { search } from '@/lib/data'; import { json, page } from '@/lib/api';
export async function GET(req: Request) { const u = new URL(req.url), g = (k: string) => u.searchParams.get(k) ?? undefined, { limit, offset } = page(u);
  let r = search({ q: g('q'), country: g('country')?.toUpperCase(), state: g('state'), coverage: g('coverage'), tradition: g('tradition') });
  const box = g('bbox')?.split(',').map(Number); if (box) { if (box.length !== 4 || box.some(Number.isNaN)) return json({ error: 'bbox must be minLon,minLat,maxLon,maxLat' }, 400); r = r.filter(c => c.lon !== null && c.lat !== null && c.lon >= box[0] && c.lat >= box[1] && c.lon <= box[2] && c.lat <= box[3]); }
  if (g('format') === 'geojson') return json({ type: 'FeatureCollection', features: r.filter(c => c.lat !== null).map(({ lat, lon, ...p }) => ({ type: 'Feature', geometry: { type: 'Point', coordinates: [lon, lat] }, properties: p })) });
  return json({ total: r.length, limit, offset, items: r.slice(offset, offset + limit) }); }
