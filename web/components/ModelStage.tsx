'use client';
import { useState } from 'react'; import Viewer from './Viewer'; import type { Walk } from '@/lib/walk';
export default function ModelStage({ light, full, fullSize, cam, walk, mesh, label }: { light: string; full: string; fullSize: string; cam: [number, number]; walk: Walk | null; mesh: boolean; label: string }) {
  const [hi, setHi] = useState(false), [wire, setWire] = useState(false), [inside, setInside] = useState(!!walk);
  return <><Viewer key={String(inside)} src={inside ? full : light} full={hi && !inside ? full : undefined} cam={cam} wire={wire} inside={inside && walk ? walk : undefined} label={label} style={{ height: 'clamp(300px,56svh,720px)' }} />
    <div className="wrap row" style={{ paddingBlock: 12 }}>{walk && <button className="btn" onClick={() => { setInside(!inside); setHi(false); }}>{inside ? 'See it from outside' : 'Step inside'}</button>}{!inside && <button className="btn q" aria-pressed={hi} disabled={hi} onClick={() => setHi(true)}>{hi ? 'Full detail on' : `Load full detail (${fullSize})`}</button>}{mesh && <button className="btn q" aria-pressed={wire} onClick={() => setWire(!wire)}>Show mesh lines</button>}<span className="small mute">{inside ? 'Drag to look around. Hold a button, pinch or scroll to walk.' : 'Drag to turn, pinch or scroll to zoom.'}</span></div></>;
}
