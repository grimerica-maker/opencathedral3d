import type { Model } from './data'; import { file } from './labels'; import { abs } from './api';
export const pub = (u: URL, m: Model) => ({ ...m, original: { format: m.original.format, bytes: m.original.bytes, sha256: m.original.sha256, page: m.original_url }, page: abs(u, `/models/${m.id}`), files: m.files.map(f => ({ ...f, url: abs(u, file(f)) })) });
