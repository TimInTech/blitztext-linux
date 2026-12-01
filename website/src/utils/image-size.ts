/**
 * Bildmaße zur Build-Zeit aus den tatsächlichen Dateien lesen.
 *
 * Warum: `<img>` ohne `width`/`height` reserviert keinen Platz. Der Browser
 * baut die Seite erst ohne Bildhöhe auf und schiebt den Inhalt nach, sobald die
 * Bilder geladen sind (Layout-Shift, CLS). Auf dieser Seite betrifft das zwölf
 * Screenshots; der Sprung beträgt mehrere tausend Pixel. Mit festen Maßen kennt
 * der Browser das Seitenverhältnis vorab und reserviert den Platz.
 *
 * Die Werte werden aus dem PNG-Header gelesen, nicht gepflegt – neue oder
 * ausgetauschte Screenshots können nicht veralten.
 */
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

const cache = new Map<string, { width: number; height: number }>();

/**
 * Liest Breite und Höhe aus einem PNG in `public/`.
 * Erwartet einen Pfad wie `/screenshots/main-idle-de.png` oder
 * `/screenshots/main-idle-de.png` mit Base-Prefix.
 */
export function imageSize(src: string): { width: number; height: number } {
  // Base-Prefix und führenden Slash entfernen, dann in public/ suchen.
  const clean = src.replace(/^\/blitztext-linux/, '').replace(/^\//, '');
  const cached = cache.get(clean);
  if (cached) return cached;

  const file = join(process.cwd(), 'public', clean);
  const buf = readFileSync(file);

  // PNG: Signatur (8 Byte), dann IHDR-Länge (4) + "IHDR" (4), Breite/Höhe je 4 Byte.
  if (buf.length > 24 && buf.toString('ascii', 12, 16) === 'IHDR') {
    const size = {
      width: buf.readUInt32BE(16),
      height: buf.readUInt32BE(20),
    };
    cache.set(clean, size);
    return size;
  }

  // WebP (VP8X/VP8/VP8L) und SVG sind hier nicht im Einsatz.
  throw new Error(`Bildmaße nicht lesbar (kein PNG): ${clean}`);
}
