import { models } from './data';
export const cams: Record<string, [number, number]> = Object.fromEntries(models().map(m => [m.id, m.cam]));
