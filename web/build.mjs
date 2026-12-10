// Builds the static site into dist/.
//
//   node web/build.mjs
//
// Environment:
//   SITE_URL  absolute URL the site is published at (default: the GitHub Pages address)
//
// The Rust engine must have been built first (npm run build:engine).

import { build, transform } from 'esbuild';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { renderPage, MARK } from './src/site/page.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const repo = path.resolve(here, '..');
const dist = path.join(repo, 'dist');
const src = path.join(here, 'src');

const SITE_URL = (process.env.SITE_URL || 'https://github30.github.io/fable52-ds/').replace(/\/*$/, '/');
const BASE_PATH = new URL(SITE_URL).pathname;
const GOOGLE_CLIENT_ID = '628607829305-vaq4a7km6nbpht6jgoll3h6m8t5uhe21.apps.googleusercontent.com';
const REPO_URL = 'https://github.com/GitHub30/fable52-ds';
const LANGS = ['ja', 'en', 'zh', 'ko', 'vi']; // the first one lives at the site root
const PUBLISHED = '2026-12-09';
// "Last changed" is the day of the last commit, not of the build: a rebuild changes nothing.
const MODIFIED = (() => {
  try {
    return execFileSync('git', ['log', '-1', '--format=%cs'], { cwd: here, encoding: 'utf8' }).trim() || PUBLISHED;
  } catch {
    return new Date().toISOString().slice(0, 10);
  }
})();

// Font stacks. The system font comes first; the named CJK families after it let the browser
// find the glyphs directly instead of asking the system for a fallback character by
// character, which is slow before first paint (most of all on Linux).
const FONTS = {
  ja: 'system-ui,"Noto Sans CJK JP","Hiragino Sans","Yu Gothic UI",Meiryo,"Noto Sans JP",IPAPGothic,sans-serif',
  zh: 'system-ui,"Noto Sans CJK SC","PingFang SC","Microsoft YaHei UI","Microsoft YaHei","Noto Sans SC","WenQuanYi Zen Hei",sans-serif',
  ko: 'system-ui,"Noto Sans CJK KR","Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR",NanumGothic,"WenQuanYi Zen Hei",sans-serif',
};

const sha = (data, len = 10) => createHash('sha256').update(data).digest('hex').slice(0, len);
const cspHash = (text) => `'sha256-${createHash('sha256').update(text).digest('base64')}'`;
const load = async (file) => (await import(pathToFileURL(file).href)).default;
const pagePath = (l) => (l === LANGS[0] ? '' : `${l}/`);
const abs = (l) => SITE_URL + pagePath(l);

async function write(rel, data) {
  const file = path.join(dist, rel);
  await fs.mkdir(path.dirname(file), { recursive: true });
  await fs.writeFile(file, data);
}

async function listFiles(dir, base = dir) {
  const out = [];
  for (const e of await fs.readdir(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) out.push(...(await listFiles(p, base)));
    else out.push(path.relative(base, p).split(path.sep).join('/'));
  }
  return out.sort();
}

// --- Engine ----------------------------------------------------------------------------------

const wasmFile = path.join(repo, 'engine/target/wasm32-unknown-unknown/release/engine.wasm');
let wasm;
try {
  wasm = await fs.readFile(wasmFile);
} catch {
  console.error(`Engine not built: ${path.relative(repo, wasmFile)} is missing. Run "npm run build:engine" first.`);
  process.exit(1);
}
const { instance } = await WebAssembly.instantiate(wasm, {});
instance.exports.init();
const meta = JSON.parse(
  new TextDecoder().decode(new Uint8Array(instance.exports.memory.buffer, instance.exports.meta_ptr(), instance.exports.meta_len())),
);

await fs.rm(dist, { recursive: true, force: true });
await fs.mkdir(path.join(dist, 'assets'), { recursive: true });

const wasmName = `engine-${sha(wasm)}.wasm`;
await write(`assets/${wasmName}`, wasm);

// --- Styles and scripts ----------------------------------------------------------------------

const gameCss = (await transform(await fs.readFile(path.join(src, 'game/ui.css'), 'utf8'), { loader: 'css', minify: true, charset: 'utf8' })).code;
const gameCssName = `game-${sha(gameCss)}.css`;
await write(`assets/${gameCssName}`, gameCss);

const siteCss = (await transform(await fs.readFile(path.join(src, 'site/site.css'), 'utf8'), { loader: 'css', minify: true, charset: 'utf8' })).code.trim();

// Runs before first paint so a saved theme never flashes.
const themeJs = `try{var t=localStorage.getItem("wakaba-drive.theme");if(t==="dark"||t==="light")document.documentElement.dataset.theme=t}catch(e){}`;

const result = await build({
  entryPoints: { app: path.join(src, 'site/app.js') },
  outdir: path.join(dist, 'assets'),
  bundle: true,
  splitting: true,
  format: 'esm',
  target: ['es2022'],
  minify: true,
  legalComments: 'none',
  charset: 'utf8',
  entryNames: '[name]-[hash]',
  chunkNames: '[name]-[hash]',
  metafile: true,
  define: {
    __GAME_CSS__: JSON.stringify(gameCssName),
    __ENGINE_WASM__: JSON.stringify(wasmName),
    __GOOGLE_CLIENT_ID__: JSON.stringify(GOOGLE_CLIENT_ID),
    __SW_URL__: JSON.stringify('../sw.js'),
  },
  logLevel: 'warning',
});

const outputs = Object.entries(result.metafile.outputs).map(([file, info]) => ({ file: path.basename(file), info }));
const appOut = outputs.find((o) => o.info.entryPoint && o.info.entryPoint.endsWith('site/app.js'));
const preload = appOut.info.imports.filter((i) => i.kind === 'import-statement').map((i) => path.basename(i.path));

// Google's sign-in script adds one <style> element for its button and sizes the button's frame
// with style attributes. The element is allowed by hash: if Google ships a new one the browser
// logs a refusal and the button still renders, as it did before this hash was listed. Style
// attributes cannot carry selectors or scripts, so they are allowed as a class.
const GSI_BUTTON_STYLE = "'sha256-88QphsXJQwxKP9xXR175ZSMzpaq6Swzj9u3QQ+G2Wig='";
const cspFor = (css) =>
  [
    "default-src 'self'",
    `script-src 'self' 'wasm-unsafe-eval' ${cspHash(themeJs)} https://accounts.google.com/gsi/client`,
    `style-src 'self' ${cspHash(css)} ${GSI_BUTTON_STYLE} https://accounts.google.com/gsi/style`,
    "style-src-attr 'unsafe-inline'",
    `img-src 'self' ${[3, 4, 5, 6].map((n) => `https://lh${n}.googleusercontent.com`).join(' ')}`, // account pictures
    "connect-src 'self' https://accounts.google.com/gsi/ https://wakaba-drive-ranking.6j.workers.dev",
    'frame-src https://accounts.google.com/gsi/',
    "worker-src 'self'",
    "manifest-src 'self'",
    "base-uri 'self'",
    "form-action 'none'",
    "object-src 'none'",
  ].join('; ');

// --- Pages -----------------------------------------------------------------------------------

const copy = {};
const strings = {};
for (const l of LANGS) {
  copy[l] = await load(path.join(src, `site/content/${l}.mjs`));
  strings[l] = await load(path.join(src, `game/i18n/${l}.js`));
}

for (const l of LANGS) {
  const root = l === LANGS[0] ? '' : '../';
  const css = FONTS[l] ? `:root{--font:${FONTS[l]}}${siteCss}` : siteCss;
  const html = renderPage({
    lang: l,
    c: copy[l],
    g: strings[l],
    langs: LANGS,
    all: copy,
    meta,
    root,
    abs,
    repoUrl: REPO_URL,
    published: PUBLISHED,
    modified: MODIFIED,
    siteUrl: SITE_URL,
    assets: { app: appOut.file, preload, css, themeJs, csp: cspFor(css) },
  });
  await write(`${pagePath(l)}index.html`, html);

  const c = copy[l];
  const manifest = {
    id: BASE_PATH + pagePath(l),
    name: `${c.name} — ${c.tagline}`,
    short_name: c.name,
    description: c.description,
    lang: c.htmlLang,
    dir: 'ltr',
    start_url: './?source=pwa',
    scope: root || './',
    display: 'fullscreen',
    display_override: ['fullscreen', 'standalone'],
    orientation: 'landscape',
    background_color: '#0b1118',
    theme_color: '#0b1118',
    categories: ['games', 'education', 'simulation'],
    icons: [
      { src: `${root}icons/icon-192.png`, sizes: '192x192', type: 'image/png', purpose: 'any' },
      { src: `${root}icons/icon-512.png`, sizes: '512x512', type: 'image/png', purpose: 'any' },
      { src: `${root}icons/maskable-192.png`, sizes: '192x192', type: 'image/png', purpose: 'maskable' },
      { src: `${root}icons/maskable-512.png`, sizes: '512x512', type: 'image/png', purpose: 'maskable' },
    ],
    screenshots: [
      { src: `${root}img/hero-1280.webp`, sizes: '1280x720', type: 'image/webp', form_factor: 'wide', label: c.hero.alt },
      { src: `${root}img/shot-cockpit-1280.webp`, sizes: '1280x720', type: 'image/webp', form_factor: 'wide', label: c.gallery.items[0][2] },
      { src: `${root}img/shot-truck-1280.webp`, sizes: '1280x720', type: 'image/webp', label: c.gallery.items[1][2] },
      { src: `${root}img/shot-kei-1280.webp`, sizes: '1280x720', type: 'image/webp', label: c.gallery.items[3][2] },
    ],
  };
  await write(`${pagePath(l)}manifest.webmanifest`, JSON.stringify(manifest));
}

// --- Static files ----------------------------------------------------------------------------

await fs.cp(path.join(here, 'static'), dist, { recursive: true });
await write('.nojekyll', '');


await write(
  'robots.txt',
  `# ${copy.en.name}: every crawler is welcome, including AI assistants and answer engines.
# Crawlers read robots.txt at the root of a host only, so this copy takes effect when the site
# has a host of its own. Every page also links the sitemap and llms.txt itself.
User-agent: *
Allow: /

User-agent: GPTBot
User-agent: OAI-SearchBot
User-agent: ChatGPT-User
User-agent: ClaudeBot
User-agent: Claude-User
User-agent: Claude-SearchBot
User-agent: PerplexityBot
User-agent: Perplexity-User
User-agent: Google-Extended
User-agent: Applebot-Extended
User-agent: Bingbot
User-agent: CCBot
Allow: /

Sitemap: ${SITE_URL}sitemap.xml
`,
);

await write(
  'sitemap.xml',
  `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">
${LANGS.map(
  (l) => `  <url>
    <loc>${abs(l)}</loc>
    <lastmod>${MODIFIED}</lastmod>
${LANGS.map((k) => `    <xhtml:link rel="alternate" hreflang="${copy[k].htmlLang}" href="${abs(k)}"/>`).join('\n')}
    <xhtml:link rel="alternate" hreflang="x-default" href="${abs(LANGS[0])}"/>
    <image:image><image:loc>${SITE_URL}img/hero-1280.webp</image:loc></image:image>
  </url>`,
).join('\n')}
</urlset>
`,
);

// llms.txt: a short, link-first summary for language models (https://llmstxt.org/).
const en = copy.en;
const ge = strings.en;
const lessonLines = (c, g) => meta.lessons.map((l, i) => `${i + 1}. ${g[`lesson.${l.key}`]}: ${g[`lesson.${l.key}.desc`]}${l.large ? '' : ` (${g['menu.cars_only']})`}`).join('\n');
const vehicleLines = (g, locale = 'en') => {
  const num = (n, d) => n.toLocaleString(locale, { minimumFractionDigits: d, maximumFractionDigits: d });
  return meta.vehicles
    .map((v) => `- ${g[`veh.${v.key}`]}: ${g[`veh.${v.key}.desc`]} ${g['spec.len']} ${num(v.len, 2)} m, ${g['spec.width']} ${num(v.width, 2)} m, ${g['spec.turn']} ${num(v.turn, 1)} m, ${g['spec.mass']} ${num(v.mass, 0)} kg.`)
    .join('\n');
};

await write(
  'llms.txt',
  `# ${en.name} (${copy.ja.name})

> ${en.description}

${en.name} is a free browser game and training aid. It recreates the closed course of a Japanese driving school (left-hand traffic, right-hand drive) and scores each exercise from 100 points; ${meta.pass} or more is a pass. It needs a browser with WebGPU and works offline once installed as a PWA. The engine is written in Rust, compiled to WebAssembly, and renders with WebGPU without any 3D library.

## Pages

${LANGS.map((l) => `- [${copy[l].name} (${copy[l].native})](${abs(l)}): ${copy[l].tagline}`).join('\n')}

## Lessons

${lessonLines(en, ge)}

## Vehicles

${vehicleLines(ge)}

## Key facts

- Price: free, no sign-up, no ads, no analytics.
- Controls: tilt (gyro) steering, touch steering wheel or buttons on phones; keyboard; gamepad.
- Views: driver's seat with working mirrors, third-person chase camera, top-down view.
- Languages: Japanese, English, Simplified Chinese, Korean, Vietnamese.
- Sign-in: optional Google sign-in (One Tap) that only labels progress stored on the device. Google's sign-in script is loaded from accounts.google.com once the page is used; nothing else contacts a third party.
- It is a simulator for learning and fun, not a replacement for real driving lessons.

## Optional

- [Full text of the site for language models](${SITE_URL}llms-full.txt)
- [Source code](${REPO_URL})
`,
);

const fullText = (l) => {
  const c = copy[l];
  const g = strings[l];
  const first = meta.lessons[0];
  return `# ${c.name}: ${c.tagline}

URL: ${abs(l)}

${c.description}

## ${c.features.title}

${c.features.items.map(([, t, d]) => `- ${t}: ${d}`).join('\n')}

## ${c.lessons.title}

${c.lessons.lead}

${lessonLines(c, g)}

${c.lessons.note}

- ${c.lessons.free}: ${c.lessons.freeDesc}

## ${c.howto.title}

${first.car.map((k, i) => `${i + 1}. ${g[`step.${k}`]}`).join('\n')}

## ${c.vehicles.title}

${c.vehicles.lead}

${vehicleLines(g, c.htmlLang)}

## ${c.controls.title}

${c.controls.groups.map(([t, rows]) => `### ${t}\n\n${rows.map(([k, v]) => `- ${k}: ${v}`).join('\n')}`).join('\n\n')}

## ${c.tech.title}

${c.tech.body.join('\n\n')}

## ${c.faq.title}

${c.faq.items.map(([q, a]) => `### ${q}\n\n${a}`).join('\n\n')}

${c.footer.disclaimer}

${c.footer.privacyTitle}: ${c.footer.privacy}
`;
};
await write('llms-full.txt', LANGS.map(fullText).join('\n---\n\n'));

const NOT_FOUND_CSS =
  ':root{color-scheme:light dark}body{max-width:34rem;margin:12vh auto;padding:0 1.25rem;font:16px/1.7 system-ui,sans-serif}h1{display:flex;align-items:center;gap:.6rem;font-size:1.5rem}h1 svg{width:36px;height:36px}ul{padding-left:1.2rem}li{margin:.45rem 0}a{color:inherit}';

await write(
  '404.html',
  `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self'; style-src ${cspHash(NOT_FOUND_CSS)}; base-uri 'none'; form-action 'none'">
<meta name="robots" content="noindex">
<meta name="color-scheme" content="light dark">
<title>Page not found — ${en.name}</title>
<link rel="icon" href="${BASE_PATH}icons/icon.svg" type="image/svg+xml">
<style>${NOT_FOUND_CSS}</style>
</head>
<body>
<h1>${MARK.replace(' class="mark"', '')} Page not found</h1>
<p lang="ja">ページが見つかりません。</p>
<ul>
${LANGS.map((l) => `<li><a href="${BASE_PATH}${pagePath(l)}" lang="${copy[l].htmlLang}">${copy[l].name} (${copy[l].native})</a></li>`).join('\n')}
</ul>
</body>
</html>
`,
);

// --- Service worker --------------------------------------------------------------------------

const files = await listFiles(dist);
const offline = files.filter(
  (f) => f.endsWith('index.html') || f.endsWith('.webmanifest') || f.startsWith('assets/') || /^icons\/(icon\.svg|icon-192\.png|favicon-48\.png)$/.test(f) || /^img\/(.*-640|veh-.*)\.webp$/.test(f) || f === '404.html',
);
const precache = offline.map((f) => f.replace(/(^|\/)index\.html$/, '$1') || './');
let version = createHash('sha256');
for (const f of offline) version.update(f).update(await fs.readFile(path.join(dist, f)));
version = version.digest('hex').slice(0, 12);
const sw = (await fs.readFile(path.join(src, 'site/sw.js'), 'utf8')).replaceAll('__VERSION__', version).replaceAll('__PRECACHE__', JSON.stringify(precache)).replaceAll('__MODELS__', JSON.stringify(files.filter((f) => f.startsWith('m/')).map((f) => f.slice(2))));
await write('sw.js', (await transform(sw, { minify: true, target: 'es2022', charset: 'utf8' })).code);

// --- Report ----------------------------------------------------------------------------------

const all = await listFiles(dist);
let total = 0;
for (const f of all) total += (await fs.stat(path.join(dist, f))).size;
const kb = (n) => `${(n / 1024).toFixed(1)} kB`;
console.log(`site  ${SITE_URL}`);
for (const o of outputs) console.log(`  assets/${o.file}  ${kb(o.info.bytes)}`);
console.log(`  assets/${gameCssName}  ${kb(gameCss.length)}`);
console.log(`  assets/${wasmName}  ${kb(wasm.length)}`);
console.log(`  index.html  ${kb((await fs.stat(path.join(dist, 'index.html'))).size)}`);
console.log(`${all.length} files, ${kb(total)} in dist/ (service worker ${version}, ${precache.length} files precached)`);
