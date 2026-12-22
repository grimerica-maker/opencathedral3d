'use client';
import { useState } from 'react';
export default function Copy({ text, html }: { text: string; html: string }) { const [d, setD] = useState(''); const go = async (k: string, v: string) => { try { await navigator.clipboard.writeText(v); setD(k); } catch { setD('fail'); } };
  return <div className="stack"><div className="attr">{text}</div><div className="row"><button className="btn" onClick={() => go('t', text)}>{d === 't' ? 'Copied credit' : 'Copy credit'}</button><button className="btn q" onClick={() => go('h', html)}>{d === 'h' ? 'Copied HTML' : 'Copy as HTML'}</button>{d === 'fail' && <span className="small">Copying is blocked here. Select the text instead.</span>}</div></div>; }
