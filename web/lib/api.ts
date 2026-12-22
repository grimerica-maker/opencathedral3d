export const json = (d: unknown, status = 200) => Response.json(d, { status, headers: { 'access-control-allow-origin': '*', 'cache-control': status === 200 ? 'public,s-maxage=3600' : 'no-store' } });
export const page = (u: URL) => ({ limit: Math.min(500, Math.max(1, Number(u.searchParams.get('limit')) || 50)), offset: Math.max(0, Number(u.searchParams.get('offset')) || 0) });
export const abs = (u: URL, p: string) => new URL(p, u.origin).toString();
