export const COVERAGE: Record<string, { label: string; colour: string; what: string }> = {
  complete_scan: { label: 'Complete scan', colour: '#0a2f6b', what: 'Inside and outside, laser scanned at real size' },
  partial_scan: { label: 'Partial scan', colour: '#1f5fd0', what: 'Real captured geometry of some or all of the exterior or interior' },
  architectural_model: { label: 'Architectural model', colour: '#c98506', what: 'Modelled by a person' },
  image_reconstruction: { label: 'Image-based reconstruction', colour: '#12806a', what: 'Rebuilt from existing photographs' },
  approximate_reconstruction: { label: 'Approximate reconstruction', colour: '#b3243d', what: 'Informed by drawings or records, with guesswork' },
  historical_only: { label: 'Pictures and records only', colour: '#8595a1', what: 'Photographs or plans exist, but no usable 3D' },
  awaiting: { label: 'Nothing found yet', colour: '#b9c3ca', what: 'Kept in the registry until something turns up' },
};
export const BASIS: Record<string, string> = { measured: 'Captured from the real building', modelled: 'Modelled by a person', ai_assisted: 'AI-assisted' };
export const STATE: Record<string, string> = { existing: 'Standing', former: 'Former cathedral', ruined: 'Ruined', destroyed: 'Destroyed' };
export const FORMAT: Record<string, [string, string]> = { original: ['Original file', 'Exactly as published at the source'], glb: ['GLB', 'Web, Unity, Godot'], gltf: ['glTF', 'Separate textures, zipped'], fbx: ['FBX', 'Unreal, Unity, Maya'], obj: ['OBJ', 'With textures, zipped'], usdz: ['USDZ', 'Apple AR, USD tools'], stl: ['STL', '3D printing'], ply: ['PLY', 'Research tools'], blend: ['Blender', '.blend, textures packed'], las: ['LAS', 'Point cloud'], laz: ['LAZ', 'Compressed point cloud'], e57: ['E57', 'Survey point cloud'] };
export const mb = (n: number) => n < 1e6 ? Math.max(1, Math.round(n / 1e3)) + ' KB' : (n / 1e6).toFixed(n < 1e7 ? 1 : 0) + ' MB';
export const num = (n: number) => n.toLocaleString('en-CA');
export const onSite = (role: string) => /^(lod|thumb)/.test(role);
export const file = (f: { role: string; sha256: string; name: string }) => onSite(f.role) ? `/m/${f.sha256}.${f.name.split('.').pop()}` : `/files/${f.sha256}/${f.name}`;
