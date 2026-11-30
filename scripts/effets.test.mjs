// Bibliothèque d'effets : le catalogue, les 80 modèles (contrat du moteur, pièges déjà rencontrés,
// aucune identité d'auteur) et la préparation d'un effet sur un Reel (tools/effets.py preparer),
// testée sur une vidéo synthétique, sans rendu HyperFrames.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFileSync, spawnSync } from 'node:child_process';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = (dir, name) => fs.readFileSync(path.join(dir, name), 'utf8');
function write(dir, name, value) {
  fs.mkdirSync(path.dirname(path.join(dir, name)), { recursive: true });
  fs.writeFileSync(path.join(dir, name), typeof value === 'string' ? value : JSON.stringify(value, null, 1));
}
const catalogue = JSON.parse(read(root, 'templates/effets.json')).effets;
const modele = (e) => read(root, `templates/effets/${String(e.n).padStart(2, '0')}-${e.slug}.html`);
// Les seuls chemins vers la galerie que tools/effets.py sait réécrire.
const CHEMINS = /\.\.\/(assets\/temoin|assets\/logos\/|assets\/fonts\/|assets\/baked\/|assets\/vendor\/|brand\/)/;

test('le catalogue numérote ses effets sans trou, chacun avec son modèle', () => {
  assert.ok(catalogue.length >= 80);
  catalogue.forEach((e, i) => assert.equal(e.n, i + 1));
  assert.equal(new Set(catalogue.map((e) => e.slug)).size, catalogue.length);
  const modeles = fs.readdirSync(path.join(root, 'templates/effets')).filter((f) => f.endsWith('.html'));
  assert.equal(modeles.length, catalogue.length);
  for (const e of catalogue) assert.ok(e.nom && e.famille && e.voit, `effet ${e.n} incomplet`);
});

test('chaque modèle respecte le contrat du moteur et les pièges connus', () => {
  for (const e of catalogue) {
    const html = modele(e);
    const id = `e${String(e.n).padStart(2, '0')}`;
    const qui = `effet ${e.n}`;
    assert.match(html, new RegExp(`data-composition-id="${id}"`), qui);
    assert.match(html, new RegExp(`__timelines\\["${id}"\\]`), qui);
    assert.match(html, /id="root"[^>]*data-duration="5(\.2|\.0)"/, `${qui} : durée de la composition`);
    assert.match(html, /const DUREE_EFFET = /, `${qui} : durée lue sur la composition`);
    for (const v of html.match(/<video\s[^>]*>/g) || []) assert.match(v, /\sid="/, `${qui} : <video> sans id`);
    assert.doesNotMatch(html, /Math\.random/, `${qui} : hasard non déterministe`);
    assert.doesNotMatch(html, /font-family:[^;]*Apple Color Emoji/, `${qui} : police emoji nommée (rendu qui plante)`);
    assert.doesNotMatch(html, /lemondedumarketing|LMDM|\bAlex\b/i, `${qui} : identité de l'auteur`);
    for (const m of html.matchAll(/\.\.\/[^"'`)\s]*/g)) assert.match(m[0], CHEMINS, `${qui} : chemin ${m[0]}`);
    for (const m of html.matchAll(/\.\.\/assets\/(?:logos|fonts|baked)\/([\w.-]+)/g)) {
      if (m[1] !== 'avatar.png') assert.ok(fs.existsSync(path.join(root, 'templates/effets/medias', m[1])), `${qui} : ${m[1]}`);
    }
  }
});

test('la préparation de chaque effet suit ce que son modèle demande', () => {
  for (const e of catalogue) {
    const html = modele(e);
    const besoin = (cle, quoi) => assert.equal(e.prepa.includes(quoi), html.includes(cle), `effet ${e.n} : ${quoi}`);
    besoin('temoin-plaque.jpg', 'plaque');
    const detoure = ['temoin-detoure.webm', 'temoin-plaque.jpg', 'const SUIVI = ', 'temoin-gravure.mp4', 'temoin-sticker.png'].some((c) => html.includes(c));
    assert.equal(e.prepa.includes('detourage'), detoure, `effet ${e.n} : detourage`);
    besoin('const SUIVI = ', 'suivi');
    besoin('const BARRES = ', 'onde');
    besoin('logos/avatar.png', 'avatar');
  }
});

const manque = (cmd, args) => spawnSync(cmd, args, { stdio: 'ignore' }).status !== 0;
const git = (dir, ...args) => execFileSync('git', args, { cwd: dir, encoding: 'utf8' });
const shipped = () => git(root, 'ls-files', '--cached', '--others', '--exclude-standard', '-z')
  .split('\0').filter((f) => f && fs.existsSync(path.join(root, f)));

test('preparer : le passage, la durée, les chemins, l\'identité du client et la forme d\'onde', (t) => {
  if (manque('python3', ['--version']) || manque('ffmpeg', ['-version'])) return t.skip('python3 ou ffmpeg absent');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'monteur-effets-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  for (const file of shipped().filter((f) => !/^\.(agents|claude)\//.test(f))) {
    fs.mkdirSync(path.dirname(path.join(dir, file)), { recursive: true });
    fs.copyFileSync(path.join(root, file), path.join(dir, file));
  }
  const cfg = JSON.parse(read(dir, 'brand.config.example.json'));
  cfg.brand = { ...cfg.brand, handle: '@julie.crea', name: 'Julie Martin', niche: 'Pâtisserie' };
  write(dir, 'brand.config.json', cfg);
  execFileSync(process.execPath, ['scripts/sync.mjs'], { cwd: dir, stdio: 'ignore' });
  execFileSync('python3', ['tools/nouveau_reel.py', 'Essai', '--date', '2026-11-30'], { cwd: dir, stdio: 'ignore' });
  const reel = path.join(dir, 'reels', fs.readdirSync(path.join(dir, 'reels')).find((n) => n.startsWith('Essai · ')));
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=1080x1920:r=30:d=3', '-f', 'lavfi', '-i',
    'sine=f=220:d=3', '-shortest', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', path.join(reel, 'assets/video/base.mp4')]);
  write(reel, 'derush/exemple_cuts.json', { duration: 3, takes: [{ i: 0, start: 0, end: 1.5 }, { i: 1, start: 1.5, end: 3 }] });
  write(reel, 'derush/exemple_words.json', [{ w: 'Bonjour', start: 1.6, end: 1.9 }, { w: 'tout', start: 2.0, end: 2.2 }]);
  write(reel, 'tools/sections.py', read(reel, 'tools/sections.py')
    .replace('    ("exemple-section", "split", [0, 1, 2]),', '    ("s0", "split", [0]),\n    ("s1", "split", [1]),'));
  const python = (...args) => execFileSync('python3', ['tools/effets.py', ...args], { cwd: reel, encoding: 'utf8', stdio: 'pipe' });

  assert.match(python('liste', 'dolly'), /3 {2}Dolly zoom/);
  const sortie = python('preparer', '58', '--section', 's1');
  assert.match(sortie, /0\.10 Bonjour · 0\.50 tout/);
  const d = path.join(reel, 'work/effets/58-post-x');
  const html = read(d, 'index.html');
  assert.doesNotMatch(html, /\.\.\//);
  assert.match(html, /data-duration="1\.5"/);
  assert.match(html, /<b>Julie Martin<\/b><small>@julie\.crea<\/small>/);
  assert.match(html, /assets\/medias\/avatar\.svg/);
  for (const f of ['assets/passage.mp4', 'assets/medias/avatar.svg', 'assets/vendor/gsap.min.js', 'brand/tokens.css', 'effet.json']) {
    assert.ok(fs.existsSync(path.join(d, f)), f);
  }
  const images = execFileSync('ffprobe', ['-v', 'error', '-count_frames', '-select_streams', 'v:0', '-show_entries',
    'stream=nb_read_frames', '-of', 'csv=p=0', path.join(d, 'assets/passage.mp4')], { encoding: 'utf8' }).trim();
  assert.equal(images, '45');
  assert.throws(() => python('preparer', '58', '--section', 's1'), /existe déjà/);

  python('preparer', 'note vocale', '--debut', '0', '--fin', '3');
  const barres = read(path.join(reel, 'work/effets/50-note-vocale'), 'index.html').match(/const BARRES = \[([^\]]*)\]/)[1].split(',');
  assert.equal(barres.length, 46);
  assert.doesNotMatch(read(path.join(reel, 'work/effets/50-note-vocale'), 'index.html'), /0\.393, 0\.139, 0\.15/);
});
