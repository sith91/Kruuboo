#!/usr/bin/env node
// Copies the Three.js add-ons the app imports (three/addons/...) out of
// node_modules/three/examples/jsm into vendor/three-addons/.
//
// Why: electron-builder always drops node_modules/**/examples from the packaged
// app, so importing them from node_modules works in `npm start` but breaks the
// installed app (the avatar's whole script fails to load). Runs on `npm install`.
const fs = require('fs');
const path = require('path');

const SRC = path.join(__dirname, '..', 'node_modules', 'three', 'examples', 'jsm');
const DEST = path.join(__dirname, '..', 'vendor', 'three-addons');
// Entry points imported by orb.html and settings.html.
const ENTRIES = ['loaders/GLTFLoader.js'];

if (!fs.existsSync(SRC)) {
  console.error(`[vendor-three-addons] ${SRC} not found; run npm install first`);
  process.exit(1);
}

const copied = new Set();
function copyWithDeps(rel) {
  if (copied.has(rel)) return;
  copied.add(rel);
  const code = fs.readFileSync(path.join(SRC, rel), 'utf8');
  const out = path.join(DEST, rel);
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(out, code);
  // Follow relative imports such as '../utils/BufferGeometryUtils.js'.
  for (const m of code.matchAll(/from\s+['"](\.{1,2}\/[^'"]+)['"]/g)) {
    copyWithDeps(path.posix.join(path.posix.dirname(rel), m[1]));
  }
}

fs.rmSync(DEST, { recursive: true, force: true });
ENTRIES.forEach(copyWithDeps);
console.log(`[vendor-three-addons] copied ${[...copied].join(', ')}`);
