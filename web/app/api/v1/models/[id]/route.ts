import { models } from '@/lib/data'; import { json } from '@/lib/api'; import { pub } from '@/lib/public';
export async function GET(req: Request, { params }: { params: Promise<{ id: string }> }) { const { id } = await params, m = models().find(x => x.id === id); return m ? json(pub(new URL(req.url), m)) : json({ error: 'No model with that id' }, 404); }
