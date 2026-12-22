import fs from 'node:fs';
fs.cpSync('node_modules/cesium/Build/Cesium', 'public/cesium', { recursive: true });
