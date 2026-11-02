/* Iniciales y tono estable del avatar: lo mismo que los filtros `iniciales` y `tono_avatar` de app/context.py (CRC-32 del nombre en UTF-8). */
const TABLA = (() => {
  const t = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1;
    t[n] = c >>> 0;
  }
  return t;
})();

export function crc32(texto) {
  let c = 0xFFFFFFFF;
  for (const byte of new TextEncoder().encode(texto)) c = TABLA[(c ^ byte) & 0xFF] ^ (c >>> 8);
  return (c ^ 0xFFFFFFFF) >>> 0;
}

export function iniciales(nombre) {
  const partes = String(nombre ?? "").split(/\s+/).filter(Boolean);
  return partes.length ? partes.slice(0, 2).map((p) => [...p][0]).join("").toUpperCase() : "?";
}

export function tonoAvatar(nombre) {
  return (crc32(String(nombre ?? "").trim().toLowerCase()) % 4) + 1;
}
