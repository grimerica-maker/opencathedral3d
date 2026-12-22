import { models } from '@/lib/data'; import { file, onSite } from '@/lib/labels'; import release from '@/data/release.json';
// Larger files live on the repository's "files" branch, one folder per model. Small web versions are static files on this site.
export async function GET(req: Request, { params }: { params: Promise<{ sha: string; name: string }> }) {
  const { sha, name } = await params;
  for (const m of models()) { const f = m.files.find(f => f.sha256 === sha && f.name === name); if (f) return new Response(null, { status: 302, headers: { location: onSite(f.role) ? new URL(file(f), req.url).href : `${release.base}/${m.id}/${encodeURIComponent(f.name)}`, 'cache-control': 'public,max-age=3600', 'access-control-allow-origin': '*' } }); }
  return new Response('Not found', { status: 404 });
}
