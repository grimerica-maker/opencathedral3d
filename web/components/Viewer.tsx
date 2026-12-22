'use client';
import { useEffect, useRef, useState } from 'react';
import type * as THREE from 'three';
import { startWalk, type Walk } from '@/lib/walk';
export type Cam = { theta: number; phi: number; zoom: number };
type Props = { src: string; full?: string; cam?: [number, number]; inside?: Walk; spin?: boolean; shift?: boolean; wire?: boolean; label: string; className?: string; style?: React.CSSProperties; sync?: { current: { from: string; cam: Cam } | null }; name?: string };
// Every model is centred on the origin and stands on the ground, so one camera rule fits them all.
export default function Viewer({ src, full, cam = [0.7, 0.3], inside, spin, shift, wire, label, className, style, sync, name = 'v' }: Props) {
  const host = useRef<HTMLDivElement>(null), api = useRef<{ load: (u: string, first: boolean) => Promise<void>; wire: (b: boolean) => void } | null>(null), [state, setState] = useState('Loading model'), wireRef = useRef(!!wire), walker = useRef<ReturnType<typeof startWalk> | null>(null);
  useEffect(() => { let dead = false, stop = () => {}, walk: ReturnType<typeof startWalk> | null = null, last = 0; const el = host.current!;
    (async () => {
      const T = await import('three'), { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js'), { OrbitControls } = await import('three/addons/controls/OrbitControls.js'), { MeshoptDecoder } = await import('three/addons/libs/meshopt_decoder.module.js'); if (dead) return;
      let r: THREE.WebGLRenderer; try { r = new T.WebGLRenderer({ antialias: true, alpha: true }); } catch { setState('This browser can’t show 3D. The download links still work.'); return; }
      r.setPixelRatio(Math.min(devicePixelRatio, 2)); el.append(r.domElement); r.domElement.setAttribute('role', 'img'); r.domElement.setAttribute('aria-label', label);
      const s = new T.Scene(); s.add(new T.HemisphereLight(0xffffff, 0x8a8f94, 2.2)); const sun = new T.DirectionalLight(0xffffff, 1.5); sun.position.set(1, 2, 1.4); s.add(sun);
      const c = new T.PerspectiveCamera(inside ? 62 : 35, 1, 0.01, 100); c.position.set(0, 0, 3); const o = new OrbitControls(c, r.domElement); o.enableDamping = true; o.dampingFactor = 0.08; o.autoRotate = !!spin && !matchMedia('(prefers-reduced-motion: reduce)').matches; o.autoRotateSpeed = 0.5;
      const pivot = new T.Group(); s.add(pivot); let cur: THREE.Object3D | null = null, need = true, raf = 0, visible = true, applying = false, base = 1;
      const size = () => { const w = el.clientWidth, h = el.clientHeight; if (!w || !h) return; r.setSize(w, h, false); c.aspect = w / h; if (shift && w >= 900) c.setViewOffset(w, h, -w * 0.17, 0, w, h); else c.clearViewOffset(); c.updateProjectionMatrix(); need = true; };
      const place = (b: THREE.Box3) => { const z = b.getSize(new T.Vector3()), k = 2 / z.length(); pivot.scale.setScalar(k); const h = z.y * k;
        if (inside) { o.enabled = false; walk?.stop(); walk = startWalk(T, c, r.domElement, inside, z.clone().multiplyScalar(k), () => { need = true; }); walker.current = walk; return; }
        { o.target.set(0, h / 2, 0); const half = Math.min(c.fov, 2 * Math.atan(Math.tan(c.fov * Math.PI / 360) * c.aspect) * 180 / Math.PI) * Math.PI / 360, d = 0.86 / Math.sin(half), [az, e] = cam; c.position.set(d * Math.cos(e) * Math.sin(az), h / 2 + d * Math.sin(e), d * Math.cos(e) * Math.cos(az)); base = d; o.minDistance = d * 0.12; o.maxDistance = d * 2.2; }
        c.updateProjectionMatrix(); o.update(); };
      const free = (x: THREE.Object3D) => x.traverse((n: any) => { n.geometry?.dispose(); for (const m of [].concat(n.material ?? [])) { (m as any).map?.dispose(); (m as any).dispose(); } });
      const setWire = (b: boolean) => { wireRef.current = b; cur?.traverse((n: any) => { if (n.isMesh) for (const m of [].concat(n.material)) (m as any).wireframe = b; }); need = true; };
      const l = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
      api.current = { wire: setWire, load: async (u, first) => { setState(first ? 'Loading model' : 'Loading more detail'); try { const g = await l.loadAsync(u, e => { if (e.total && !dead) setState(`${first ? 'Loading model' : 'Loading more detail'}, ${Math.round(e.loaded / e.total * 100)}%`); }); if (dead) return free(g.scene);
          const b = new T.Box3().setFromObject(g.scene, true); g.scene.traverse((n: any) => { if (n.isPoints) { n.material.size = inside ? 0.0011 : 0.0032; n.material.sizeAttenuation = true; } if (n.isMesh) for (const m of [].concat(n.material)) { (m as any).side = T.DoubleSide; if ((m as any).map) (m as any).map.anisotropy = 8; } });
          if (cur) { pivot.remove(cur); free(cur); } cur = g.scene; pivot.add(cur); if (first) place(b); setWire(wireRef.current); setState(''); need = true; el.dataset.ready = '1'; } catch { if (!dead) setState(first ? 'The model didn’t load. Reload the page to try again.' : 'Full detail didn’t load. The lighter version is still shown.'); } } };
      const ro = new ResizeObserver(size); ro.observe(el); size(); const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting; }); io.observe(el);
      o.addEventListener('start', () => { o.autoRotate = false; }); o.addEventListener('change', () => { need = true; if (sync && !applying) { const v = c.position.clone().sub(o.target), p = new T.Spherical().setFromVector3(v); sync.current = { from: name, cam: { theta: p.theta - cam[0], phi: p.phi, zoom: p.radius / base } }; } });
      let seen: unknown = null; const tick = () => { raf = requestAnimationFrame(tick); const now = performance.now(), dt = (now - last) / 1000; last = now; if (!visible) return; if (inside) { walk?.tick(dt); if (need) { need = false; r.render(s, c); } return; } const q = sync?.current; if (q && q !== seen && q.from !== name) { seen = q; applying = true; c.position.setFromSphericalCoords(q.cam.zoom * base, q.cam.phi, q.cam.theta + cam[0]).add(o.target); o.update(); applying = false; need = true; } applying = !!(q && q.from !== name); o.update(); applying = false; if (need) { need = false; r.render(s, c); } }; tick();
      stop = () => { cancelAnimationFrame(raf); ro.disconnect(); io.disconnect(); o.dispose(); walk?.stop(); walker.current = null; if (cur) free(cur); r.dispose(); r.domElement.remove(); api.current = null; };
      api.current.load(src, true);
    })(); return () => { dead = true; stop(); };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [src, !!inside]);
  useEffect(() => { if (full) api.current?.load(full, false); }, [full]);
  useEffect(() => { api.current?.wire(!!wire); }, [wire]);
  return <div className={'viewer ' + (inside ? 'in ' : '') + (className ?? '')} style={style}><div ref={host} className="canvas" />{inside && <div className="pad">{([['f', 'Walk forward'], ['b', 'Walk back']] as const).map(([k, t]) => <button key={k} className="btn" onPointerDown={e => { e.preventDefault(); walker.current?.hold(k, true); }} onPointerUp={() => walker.current?.hold(k, false)} onPointerLeave={() => walker.current?.hold(k, false)} onPointerCancel={() => walker.current?.hold(k, false)} onContextMenu={e => e.preventDefault()}>{t}</button>)}</div>}{state && <div className="state" role="status">{state}</div>}</div>;
}
