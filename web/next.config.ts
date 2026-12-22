import type { NextConfig } from 'next';
export default {
  outputFileTracingIncludes: { '/**': ['./data/*.json'] }, outputFileTracingExcludes: { '/**': ['./public/**'] },
  headers: async () => [{ source: '/m/:f*', headers: [{ key: 'cache-control', value: 'public,max-age=31536000,immutable' }, { key: 'access-control-allow-origin', value: '*' }] }],
} satisfies NextConfig;
