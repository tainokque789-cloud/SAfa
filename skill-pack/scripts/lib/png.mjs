/**
 * png.mjs — decoder PNG mínimo (8-bit, colorType 0/2/6, sem interlace).
 *
 * Usado por calibrate.mjs e check-bbox.mjs para medir os stills do Sculta
 * sem nenhuma dependência (nem native, nem rede) — determinismo total.
 */

import {deflateSync, inflateSync} from 'node:zlib';

const SIG = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);

export function decodePng(buf) {
  if (!buf.subarray(0, 8).equals(SIG)) throw new Error('não é PNG');
  let off = 8;
  let ihdr = null;
  const idat = [];
  while (off < buf.length) {
    const len = buf.readUInt32BE(off);
    const type = buf.toString('ascii', off + 4, off + 8);
    const data = buf.subarray(off + 8, off + 8 + len);
    if (type === 'IHDR') {
      ihdr = {
        width: data.readUInt32BE(0),
        height: data.readUInt32BE(4),
        bitDepth: data[8],
        colorType: data[9],
        compression: data[10],
        filter: data[11],
        interlace: data[12],
      };
    } else if (type === 'IDAT') idat.push(data);
    else if (type === 'IEND') break;
    off += 12 + len;
  }
  if (!ihdr) throw new Error('IHDR ausente');
  if (ihdr.bitDepth !== 8) throw new Error(`bitDepth ${ihdr.bitDepth} não suportado`);
  if (ihdr.interlace !== 0) throw new Error('PNG entrelaçado não suportado');
  const channels = {0: 1, 2: 3, 4: 2, 6: 4}[ihdr.colorType];
  if (!channels) throw new Error(`colorType ${ihdr.colorType} não suportado`);

  const raw = inflateSync(Buffer.concat(idat));
  const {width: w, height: h} = ihdr;
  const bpp = channels;
  const stride = w * bpp;
  const out = Buffer.alloc(stride * h);
  let pos = 0;
  for (let y = 0; y < h; y += 1) {
    const f = raw[pos];
    pos += 1;
    const line = raw.subarray(pos, pos + stride);
    pos += stride;
    const cur = out.subarray(y * stride, (y + 1) * stride);
    const prev = y > 0 ? out.subarray((y - 1) * stride, y * stride) : null;
    for (let x = 0; x < stride; x += 1) {
      const a = x >= bpp ? cur[x - bpp] : 0;
      const b = prev ? prev[x] : 0;
      const c = prev && x >= bpp ? prev[x - bpp] : 0;
      const v = line[x];
      let value;
      switch (f) {
        case 0: value = v; break;
        case 1: value = v + a; break;
        case 2: value = v + b; break;
        case 3: value = v + ((a + b) >> 1); break;
        case 4: {
          const p = a + b - c;
          const pa = Math.abs(p - a);
          const pb = Math.abs(p - b);
          const pc = Math.abs(p - c);
          value = v + (pa <= pb && pa <= pc ? a : pb <= pc ? b : c);
          break;
        }
        default: throw new Error(`filtro PNG ${f} inválido`);
      }
      cur[x] = value & 0xff;
    }
  }
  return {width: w, height: h, channels: bpp, data: out};
}

export const px = (img, x, y) => {
  const i = (y * img.width + x) * img.channels;
  if (img.channels <= 2) return [img.data[i], img.data[i], img.data[i]];
  return [img.data[i], img.data[i + 1], img.data[i + 2]];
};

/** Máscara de colunas para um predicado de cor + bbox do conjunto. */
export function columns(img, pred) {
  const counts = new Float64Array(img.width);
  const total = {n: 0, minX: img.width, maxX: 0, minY: img.height, maxY: 0};
  for (let y = 0; y < img.height; y += 1) {
    for (let x = 0; x < img.width; x += 1) {
      if (pred(px(img, x, y))) {
        counts[x] += 1;
        total.n += 1;
        if (x < total.minX) total.minX = x;
        if (x > total.maxX) total.maxX = x;
        if (y < total.minY) total.minY = y;
        if (y > total.maxY) total.maxY = y;
      }
    }
  }
  return {counts, total};
}

export function clusters(counts, threshold) {
  const groups = [];
  let cur = null;
  for (let x = 0; x < counts.length; x += 1) {
    if (counts[x] > threshold) {
      if (!cur) cur = {from: x, to: x, weight: 0, sum: 0};
      cur.to = x;
      cur.weight += counts[x];
      cur.sum += counts[x] * x;
    } else if (cur) {
      groups.push(cur);
      cur = null;
    }
  }
  if (cur) groups.push(cur);
  return groups
    .map((g) => ({...g, center: g.sum / g.weight, width: g.to - g.from + 1}))
    .sort((a, b) => b.weight - a.weight);
}

// ---------------------------------------------------------------------------
// Encoder (RGBA 8-bit, filtro 0) — necessário para o "keying" dos stills
// ---------------------------------------------------------------------------

const CRC_TABLE = (() => {
  const t = new Uint32Array(256);
  for (let n = 0; n < 256; n += 1) {
    let c = n;
    for (let k = 0; k < 8; k += 1) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    t[n] = c >>> 0;
  }
  return t;
})();

function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i += 1) c = CRC_TABLE[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

function chunk(type, data) {
  const len = Buffer.alloc(4);
  len.writeUInt32BE(data.length);
  const body = Buffer.concat([Buffer.from(type, 'ascii'), data]);
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(body));
  return Buffer.concat([len, body, crc]);
}

/** Codifica RGBA (Uint8Array, 4 canais) em PNG. */
export function encodePng(width, height, rgba) {
  const stride = width * 4;
  const raw = Buffer.alloc((stride + 1) * height);
  for (let y = 0; y < height; y += 1) {
    raw[y * (stride + 1)] = 0; // filtro none
    Buffer.from(rgba.buffer, rgba.byteOffset + y * stride, stride).copy(
      raw,
      y * (stride + 1) + 1,
    );
  }
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(width, 0);
  ihdr.writeUInt32BE(height, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 6; // RGBA
  ihdr[10] = 0;
  ihdr[11] = 0;
  ihdr[12] = 0;
  return Buffer.concat([
    SIG,
    chunk('IHDR', ihdr),
    chunk('IDAT', deflateSync(raw, {level: 9})),
    chunk('IEND', Buffer.alloc(0)),
  ]);
}
