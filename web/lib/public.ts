import type { Model } from './data'; import { file } from './labels'; import { abs } from './api';
export const pub = (u: URL, m: Model) => ({ ...m, page: abs(u, `/models/${m.id}`), files: m.files.map(f => ({ ...f, url: abs(u, file(f)) })) });
