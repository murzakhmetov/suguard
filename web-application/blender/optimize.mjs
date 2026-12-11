// Prepares the exported model for the web: dedup, prune, WebP textures capped to web sizes,
// meshopt compression with quantised vertices (decoded on the page by MeshoptDecoder).
//
// usage: node optimize.mjs [in=out/suguard-bracelet.glb] [out=out/suguard-bracelet.web.glb]
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, meshopt, prune, textureCompress } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import sharp from 'sharp';

const [IN = 'out/suguard-bracelet.glb', OUT = 'out/suguard-bracelet.web.glb'] = process.argv.slice(2);

// Longest side per texture on the page. The textures are authored larger for the Cycles
// previews; on screen the lid and the board never cover more than ~1000 device pixels, and
// every texture costs width x height x 4 x 1.33 bytes of GPU memory on the visitor's phone.
const MAX_SIZE = [
  [/^pcb_top_/, 1536], // silkscreen text has to stay readable at the PCB stage
  [/^base_bottom_/, 512], // the underside barely shows on the page
  // small parts: their normal / roughness detail is a few screen pixels wide even at their stage
  [/^(battery|sensor)_atlas_(nrm|orm)$/, 512],
  [/^pcb_(parts|bottom)_orm$|^pcb_esp_nrm$/, 512],
  [/.*/, 1024],
];
const QUALITY = 90;

const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
  'meshopt.decoder': MeshoptDecoder,
  'meshopt.encoder': MeshoptEncoder,
});
await MeshoptDecoder.ready;
await MeshoptEncoder.ready;

const doc = await io.read(IN);
// Blender writes an empty KHR_materials_clearcoat block for every Principled material whose
// Coat Weight is 0; without it three.js keeps those on the cheaper MeshStandardMaterial path.
for (const mat of doc.getRoot().listMaterials()) {
  const coat = mat.getExtension('KHR_materials_clearcoat');
  if (coat && coat.getClearcoatFactor() === 0) mat.setExtension('KHR_materials_clearcoat', null);
}
await doc.transform(dedup(), prune({ keepLeaves: true }));

const groups = new Map();
for (const tex of doc.getRoot().listTextures()) {
  const name = tex.getName() || tex.getURI();
  const max = MAX_SIZE.find(([re]) => re.test(name))[1];
  if (!groups.has(max)) groups.set(max, []);
  groups.get(max).push(name);
}
const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
for (const [max, names] of groups) {
  await doc.transform(
    textureCompress({
      encoder: sharp,
      targetFormat: 'webp',
      quality: QUALITY,
      resize: [max, max],
      pattern: new RegExp(`^(${names.map(esc).join('|')})$`),
    })
  );
}

await doc.transform(meshopt({ encoder: MeshoptEncoder, level: 'medium' }));
await io.write(OUT, doc);

let gpu = 0;
const rows = doc
  .getRoot()
  .listTextures()
  .map((t) => {
    const [w, h] = t.getSize() || [0, 0];
    gpu += w * h * 4 * 1.33;
    return `${t.getName().padEnd(24)} ${String(w).padStart(5)} x ${String(h).padEnd(5)} ${(t.getImage().byteLength / 1024).toFixed(1).padStart(7)} KB`;
  });
console.log(rows.join('\n'));
const fs = await import('node:fs');
console.log(`textures: ${rows.length}, GPU ~${(gpu / 2 ** 20).toFixed(1)} MB`);
console.log(`${IN} ${(fs.statSync(IN).size / 2 ** 20).toFixed(2)} MB -> ${OUT} ${(fs.statSync(OUT).size / 2 ** 20).toFixed(2)} MB`);
