import type * as THREE from 'three';
export type Walk = { eye: [number, number, number]; az: number; pitch: number };
// First-person walking: drag to look, pinch or scroll to move, arrow keys or WASD, or hold the on-screen buttons.
export function startWalk(T: typeof THREE, cam: THREE.PerspectiveCamera, el: HTMLElement, w: Walk, size: THREE.Vector3, changed: () => void) {
  const L = size.length(), held = new Set<string>(), pts = new Map<number, { x: number; y: number }>(); let az = w.az, pitch = w.pitch, gap = 0, push = 0;
  cam.fov = 68; cam.near = L / 4000; cam.far = L * 3; cam.position.set(w.eye[0] * size.x, w.eye[1] * size.y, w.eye[2] * size.z); cam.updateProjectionMatrix();
  const aim = () => { cam.lookAt(cam.position.x + Math.sin(az) * Math.cos(pitch), cam.position.y + Math.sin(pitch), cam.position.z + Math.cos(az) * Math.cos(pitch)); changed(); };
  const step = (f: number, s: number) => { const c = T.MathUtils.clamp, p = cam.position; p.x = c(p.x + (Math.sin(az) * f - Math.cos(az) * s) * L, -size.x * 0.49, size.x * 0.49); p.z = c(p.z + (Math.cos(az) * f + Math.sin(az) * s) * L, -size.z * 0.49, size.z * 0.49); aim(); };
  const spread = () => { const [a, b] = [...pts.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
  const down = (e: PointerEvent) => { pts.set(e.pointerId, { x: e.clientX, y: e.clientY }); try { el.setPointerCapture(e.pointerId); } catch {} if (pts.size === 2) gap = spread(); };
  const move = (e: PointerEvent) => { const p = pts.get(e.pointerId); if (!p) return; const dx = e.clientX - p.x, dy = e.clientY - p.y; p.x = e.clientX; p.y = e.clientY; if (pts.size === 2) { const g = spread(); step((g - gap) * 0.0009, 0); gap = g; return; } const k = 1.25 / el.clientHeight; az += dx * k; pitch = T.MathUtils.clamp(pitch + dy * k, -1.35, 1.35); aim(); };
  const up = (e: PointerEvent) => { pts.delete(e.pointerId); }, wheel = (e: WheelEvent) => { e.preventDefault(); push += T.MathUtils.clamp(-e.deltaY, -120, 120) * 0.00025; changed(); };
  const KEY: Record<string, string> = { ArrowUp: 'f', w: 'f', ArrowDown: 'b', s: 'b', a: 'l', d: 'r', ArrowLeft: 'tl', ArrowRight: 'tr' };
  const kd = (e: KeyboardEvent) => { const k = KEY[e.key]; if (!k || (e.target as HTMLElement)?.closest?.('input,select,textarea')) return; e.preventDefault(); held.add(k); }, ku = (e: KeyboardEvent) => { held.delete(KEY[e.key]); }, off = () => held.clear();
  el.addEventListener('pointerdown', down); el.addEventListener('pointermove', move); el.addEventListener('pointerup', up); el.addEventListener('pointercancel', up); el.addEventListener('wheel', wheel, { passive: false }); addEventListener('keydown', kd); addEventListener('keyup', ku); addEventListener('blur', off); aim();
  return { hold: (d: string, on: boolean) => { on ? held.add(d) : held.delete(d); }, tick: (dt: number) => { const v = 0.05 * Math.min(dt, 0.3), h = (k: string) => (held.has(k) ? 1 : 0); if (h('tl') || h('tr')) { az += (h('tl') - h('tr')) * Math.min(dt, 0.1) * 1.1; aim(); } if (held.size || Math.abs(push) > 1e-5) { step((h('f') - h('b')) * v + push * 0.2, (h('r') - h('l')) * v); push *= 0.8; } },
    stop: () => { el.removeEventListener('pointerdown', down); el.removeEventListener('pointermove', move); el.removeEventListener('pointerup', up); el.removeEventListener('pointercancel', up); el.removeEventListener('wheel', wheel); removeEventListener('keydown', kd); removeEventListener('keyup', ku); removeEventListener('blur', off); } };
}
