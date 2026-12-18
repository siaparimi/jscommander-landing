import fs from 'fs'; import path from 'path';
function assemble(partsDir, out){
  const parts=fs.readdirSync(partsDir).sort();
  fs.mkdirSync(path.dirname(out),{recursive:true});
  fs.writeFileSync(out, Buffer.concat(parts.map(p=>fs.readFileSync(path.join(partsDir,p)))));
  console.log(out, fs.statSync(out).size);
}
assemble('index-parts','dist/index.html');
assemble('asset-parts/poster.jpg','dist/poster.jpg');
assemble('asset-parts/jscommander-film.mp4','dist/assets/jscommander-film.mp4');
