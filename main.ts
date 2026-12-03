// main.ts — the entry program (Node 22, standard library only).
//
// It hands the game in: copies game/ and screenshots/ from this repository
// into the output directory (MAKEFUN_OUTPUT_DIR outside the grader,
// /output inside it) and writes /output/dossier.json with buildDossier
// from vendor/makefun-game.ts, the kit's dossier library, unchanged.
// The program is deterministic: the same repository always writes the
// same bytes, so the grader's two runs agree.
import { cpSync, mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildDossier } from './vendor/makefun-game.ts';

const root = dirname(fileURLToPath(import.meta.url));
const outDir = process.env.MAKEFUN_OUTPUT_DIR || '/output';

mkdirSync(outDir, { recursive: true });
mkdirSync(join(outDir, 'game'), { recursive: true });
mkdirSync(join(outDir, 'screenshots'), { recursive: true });

// The whole game, exactly as it ships, and the screenshots of it.
cpSync(join(root, 'game'), join(outDir, 'game'), { recursive: true });
cpSync(join(root, 'screenshots'), join(outDir, 'screenshots'), { recursive: true });

// The dossier: game files + screenshots, text capped at 160 KiB, at most
// 4 screenshots of at most 256 KiB each, game at most 993 files / 48 MiB.
const dossier = buildDossier(outDir, {
  text_max_bytes: 163840,
  screenshots: { max: 4, max_bytes: 262144 },
  game_max_files: 993,
  game_max_bytes: 48 * 1024 * 1024,
  game_path_max_bytes: 1000,
});
writeFileSync(join(outDir, 'dossier.json'), dossier);
console.log(`wrote ${outDir}/dossier.json (${dossier.length} bytes)`);
