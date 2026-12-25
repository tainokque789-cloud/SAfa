import fs from 'fs'; import zlib from 'zlib'; import { execSync } from 'child_process';
const b = 'node_modules/@sparticuz/chromium/bin/';
for (const f of ['al2.tar.br', 'al2023.tar.br']) {
  const data = zlib.brotliDecompressSync(fs.readFileSync(b + f));
  fs.writeFileSync('libs/' + f.replace('.br', ''), data);
  execSync(`tar -xf libs/${f.replace('.br', '')} -C libs`);
}
console.log(execSync('find libs -name "*.so*" | head -40').toString());
