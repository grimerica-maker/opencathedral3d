import Atlas from '@/components/Atlas'; import { cathedrals, country } from '@/lib/data';
export const metadata = { title: 'Atlas' };
export default function P() { return <><h1 className="wrap" style={{ fontSize: 'clamp(22px,3vw,32px)', paddingTop: 4 }}>Atlas</h1><Atlas pts={cathedrals().filter(c => c.lat !== null).map(c => [c.id, c.name, country(c.country) ?? 'Country not recorded', c.lon!, c.lat!, c.coverage, c.state])} /></>; }
