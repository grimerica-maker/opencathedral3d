import { cathedral, candidates, models } from '@/lib/data'; import { json } from '@/lib/api';
export async function GET(_: Request, { params }: { params: Promise<{ id: string }> }) { const { id } = await params, c = cathedral(id); if (!c) return json({ error: 'No cathedral with that id' }, 404);
  return json({ ...c, models: models().filter(m => m.cathedral_id === id).map(m => m.id), found_elsewhere: candidates().filter(x => x.cathedral_id === id && x.status === 'backlog') }); }
