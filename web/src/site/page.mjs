// Build-time HTML template for the landing page (one file per language).

export const esc = (s) =>
  String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

/** JSON that is safe inside a <script> element. */
export const json = (v) =>
  JSON.stringify(v)
    .replace(/</g, '\\u003c')
    .replace(new RegExp(String.fromCharCode(0x2028), 'g'), '\\u2028')
    .replace(new RegExp(String.fromCharCode(0x2029), 'g'), '\\u2029');

// --- Flags (30 x 20) -------------------------------------------------------------------------

function star(cx, cy, r, rot = -90) {
  const pts = [];
  for (let i = 0; i < 10; i++) {
    const a = ((rot + i * 36) * Math.PI) / 180;
    const rr = i % 2 ? r * 0.382 : r;
    pts.push(`${(cx + rr * Math.cos(a)).toFixed(2)},${(cy + rr * Math.sin(a)).toFixed(2)}`);
  }
  return `<polygon points="${pts.join(' ')}"/>`;
}

// The site's English is British (kerb, level crossing, licence), as befits driving on the left.
function flagGB() {
  const saltire = 'M0 0 30 20M30 0 0 20';
  return (
    `<clipPath id="f-gb-q"><path d="M15 10h15v10zv10h-15zh-15v-10zv-10h15z"/></clipPath>` +
    `<rect width="30" height="20" fill="#012169"/>` +
    `<path d="${saltire}" stroke="#fff" stroke-width="4"/>` +
    `<path d="${saltire}" clip-path="url(#f-gb-q)" stroke="#c8102e" stroke-width="2.670"/>` +
    `<path d="M15 0v20M0 10h30" stroke="#fff" stroke-width="6.670"/>` +
    `<path d="M15 0v20M0 10h30" stroke="#c8102e" stroke-width="4"/>`
  );
}

function flagCN() {
  const small = [
    [10, 2],
    [12, 4],
    [12, 7],
    [10, 9],
  ]
    .map(([x, y]) => star(x, y, 1, (Math.atan2(5 - y, 5 - x) * 180) / Math.PI))
    .join('');
  return `<rect width="30" height="20" fill="#ee1c25"/><g fill="#ff0">${star(5, 5, 3)}${small}</g>`;
}

function flagKR() {
  const ang = (Math.atan2(2, 3) * 180) / Math.PI;
  const bar = 0.83;
  const gap = 0.42;
  const tri = (rot, broken) => {
    let s = '';
    for (let k = 0; k < 3; k++) {
      const x = (7.5 + k * (bar + gap)).toFixed(2);
      s += broken[k]
        ? `<rect x="${x}" y="-2.5" width="${bar}" height="2.29"/><rect x="${x}" y=".21" width="${bar}" height="2.29"/>`
        : `<rect x="${x}" y="-2.5" width="${bar}" height="5"/>`;
    }
    return `<g transform="translate(15 10) rotate(${rot.toFixed(2)})">${s}</g>`;
  };
  return (
    `<rect width="30" height="20" fill="#fff"/>` +
    `<g transform="rotate(${ang.toFixed(2)} 15 10)"><circle cx="15" cy="10" r="5" fill="#0047a0"/><path d="M10 10a5 5 0 0 1 10 0z" fill="#cd2e3a"/><circle cx="12.5" cy="10" r="2.5" fill="#cd2e3a"/><circle cx="17.5" cy="10" r="2.5" fill="#0047a0"/></g>` +
    `<g fill="#000">${tri(180 + ang, [0, 0, 0])}${tri(ang, [1, 1, 1])}${tri(-ang, [1, 0, 1])}${tri(180 - ang, [0, 1, 0])}</g>`
  );
}

const FLAGS = {
  ja: `<rect width="30" height="20" fill="#fff"/><circle cx="15" cy="10" r="6" fill="#bc002d"/>`,
  en: flagGB(),
  zh: flagCN(),
  ko: flagKR(),
  vi: `<rect width="30" height="20" fill="#da251d"/><g fill="#ff0">${star(15, 10, 6)}</g>`,
};

const flagSprite = (langs) =>
  `<svg class="sprite" width="0" height="0" aria-hidden="true">${langs
    .map((l) => `<symbol id="f-${l}" viewBox="0 0 30 20">${FLAGS[l]}<rect x=".25" y=".25" width="29.5" height="19.5" fill="none" stroke="#000" stroke-opacity=".2" stroke-width=".5"/></symbol>`)
    .join('')}</svg>`;

const flag = (l) => `<svg class="flag" viewBox="0 0 30 20" width="24" height="16" aria-hidden="true"><use href="#f-${l}"/></svg>`;

// --- Icons -----------------------------------------------------------------------------------

const ICONS = {
  power: '<path d="M12 3v9"/><path d="M6.300 6.800a8 8 0 1 0 11.400 0"/>',
  route: '<path d="M7 20c0-6 10-3 10-8S7 9 7 4"/><circle cx="7" cy="20.500" r="1.300"/><circle cx="7" cy="3.500" r="1.300"/>',
  walk: '<circle cx="13" cy="4.300" r="1.800"/><path d="m8.500 21 2.700-6.200-2-2.600 1.200-4.500 3 2.200 3.100 1.300"/><path d="m11.300 14.800 3.200 2.200 1 4"/><path d="M10.400 7.700 7.300 9.500 6.800 13"/>',
  phone: '<rect x="7.500" y="3" width="9" height="18" rx="2" transform="rotate(16 12 12)"/><path d="M3.200 8.500c-.9 2.200-.9 4.800 0 7M20.800 8.500c.9 2.200.9 4.800 0 7"/>',
  truck: '<path d="M2.500 6.500h11v10h-11z"/><path d="M13.500 10h4.200l3.300 3.300v3.200h-7.500"/><circle cx="7" cy="17.500" r="1.800"/><circle cx="17" cy="17.500" r="1.800"/>',
  eye: '<path d="M2 12s3.600-6.500 10-6.500S22 12 22 12s-3.600 6.500-10 6.500S2 12 2 12z"/><circle cx="12" cy="12" r="2.800"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2.500v2M12 19.500v2M2.500 12h2M19.500 12h2M5.300 5.300l1.400 1.400M17.300 17.300l1.400 1.400M5.300 18.700l1.400-1.400M17.300 6.700l1.400-1.400"/>',
  moon: '<path d="M20 14.500A8 8 0 0 1 9.500 4a8 8 0 1 0 10.500 10.500z"/>',
  user: '<circle cx="12" cy="8.500" r="3.700"/><path d="M4.500 20c.8-3.600 3.900-5.500 7.500-5.500s6.700 1.900 7.500 5.500"/>',
  down: '<path d="m6 9.500 6 6 6-6"/>',
  play: '<path d="M8 5.500v13l11-6.500z" fill="currentColor"/>',
  install: '<path d="M12 4v11"/><path d="m7.500 11 4.500 4.500 4.500-4.500"/><path d="M5 19.500h14"/>',
  up: '<path d="m6 14.500 6-6 6 6"/>',
};

const icon = (name, cls = 'i') => `<svg class="${cls}" viewBox="0 0 24 24" width="24" height="24" aria-hidden="true">${ICONS[name]}</svg>`;

export const MARK =
  '<svg class="mark" viewBox="0 0 32 32" width="32" height="32" aria-hidden="true"><path fill="#f6c21c" d="M4 5.500 16 10v18L4 20.500Z"/><path fill="#37c37d" d="M28 5.500 16 10v18l12-7.500Z"/></svg>';

// --- Page ------------------------------------------------------------------------------------

/**
 * @param {object} o
 * @param {string} o.lang       language key (ja, en, zh, ko, vi)
 * @param {object} o.c          landing page copy for this language
 * @param {object} o.g          game strings for this language
 * @param {string[]} o.langs    all language keys, default first
 * @param {object} o.all        copy of every language (for the language menu)
 * @param {object} o.meta       engine metadata (vehicles, lessons, pass score)
 * @param {string} o.root       relative path to the site root ('' or '../')
 * @param {(l: string) => string} o.abs   absolute URL of a language's page
 * @param {string} o.siteUrl    absolute URL of the site root
 * @param {object} o.assets     { app, preload: string[], css, themeJs, csp }
 */
export function renderPage(o) {
  const { lang, c, g, langs, all, meta, root, abs, siteUrl, assets, repoUrl, published, modified } = o;
  const href = (l) => (l === lang ? './' : `${root}${l === langs[0] ? '' : `${l}/`}` || './');
  const img = (p) => `${root}img/${p}`;
  // Figures the way the page's language writes them (Vietnamese: 4,46 m and 1.400 kg).
  const fmt = (n, d) => n.toLocaleString(c.htmlLang, { minimumFractionDigits: d, maximumFractionDigits: d });
  const firstLesson = meta.lessons[0];
  const steps = firstLesson.car.map((k) => g[`step.${k}`]);

  const ld = {
    '@context': 'https://schema.org',
    '@graph': [
      {
        '@type': 'WebSite',
        '@id': `${siteUrl}#website`,
        url: siteUrl,
        name: all[langs[0]].name,
        alternateName: 'Wakaba Drive',
        inLanguage: langs.map((l) => all[l].htmlLang),
        publisher: { '@id': `${siteUrl}#publisher` },
      },
      {
        '@type': 'Organization',
        '@id': `${siteUrl}#publisher`,
        name: 'Wakaba Drive',
        url: siteUrl,
        logo: `${siteUrl}icons/icon-512.png`,
        sameAs: [repoUrl],
      },
      {
        '@type': 'WebPage',
        '@id': `${abs(lang)}#webpage`,
        url: abs(lang),
        name: c.title,
        description: c.description,
        inLanguage: c.htmlLang,
        isPartOf: { '@id': `${siteUrl}#website` },
        about: { '@id': `${siteUrl}#app` },
        mainEntity: { '@id': `${siteUrl}#app` },
        primaryImageOfPage: `${siteUrl}img/og.jpg`,
        datePublished: published,
        dateModified: modified,
      },
      {
        // One game, described on each page in that page's language.
        '@type': ['VideoGame', 'WebApplication'],
        '@id': `${siteUrl}#app`,
        name: c.name,
        alternateName: lang === langs[0] ? 'Wakaba Drive' : all[langs[0]].name,
        url: abs(lang),
        description: c.description,
        inLanguage: langs.map((l) => all[l].htmlLang),
        image: `${siteUrl}img/og.jpg`,
        author: { '@id': `${siteUrl}#publisher` },
        publisher: { '@id': `${siteUrl}#publisher` },
        sameAs: [repoUrl],
        datePublished: published,
        dateModified: modified,
        screenshot: ['hero-1280.webp', 'shot-cockpit-1280.webp', 'shot-truck-1280.webp'].map((f) => `${siteUrl}img/${f}`),
        applicationCategory: 'GameApplication',
        applicationSubCategory: 'Driving simulator',
        genre: ['Simulation', 'Educational'],
        gamePlatform: 'Web browser',
        operatingSystem: 'Any',
        browserRequirements: 'Requires WebGPU and WebAssembly',
        playMode: 'https://schema.org/SinglePlayer',
        isAccessibleForFree: true,
        offers: { '@type': 'Offer', price: '0', priceCurrency: 'JPY', availability: 'https://schema.org/InStock' },
        featureList: c.features.items.map((f) => f[1]),
        isPartOf: { '@id': `${siteUrl}#website` },
      },
      {
        '@type': 'HowTo',
        '@id': `${abs(lang)}#howto`,
        name: c.howto.title,
        inLanguage: c.htmlLang,
        isPartOf: { '@id': `${abs(lang)}#webpage` },
        step: steps.map((s, i) => ({ '@type': 'HowToStep', position: i + 1, text: s })),
      },
      {
        '@type': 'FAQPage',
        '@id': `${abs(lang)}#faq`,
        inLanguage: c.htmlLang,
        isPartOf: { '@id': `${abs(lang)}#webpage` },
        mainEntity: c.faq.items.map(([q, a]) => ({ '@type': 'Question', name: q, acceptedAnswer: { '@type': 'Answer', text: a } })),
      },
    ],
  };

  const { installTitle, installHelp, signinTitle, signinNote, lang: langLabel, close, signout, forget, ...runtime } = c.ui;
  const data = { lang, name: c.name, ui: { ...runtime, signinTitle, noWebgpu: g['err.webgpu'], start: c.hero.start } };

  const head = `<!doctype html>
<html lang="${c.htmlLang}" dir="ltr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta http-equiv="Content-Security-Policy" content="${esc(assets.csp)}">
<title>${esc(c.title)}</title>
<meta name="description" content="${esc(c.description)}">
<link rel="canonical" href="${abs(lang)}">
${langs.map((l) => `<link rel="alternate" hreflang="${all[l].htmlLang}" href="${abs(l)}">`).join('\n')}
<link rel="alternate" hreflang="x-default" href="${abs(langs[0])}">
<link rel="alternate" type="text/markdown" href="${siteUrl}llms.txt" title="llms.txt">
<link rel="sitemap" type="application/xml" href="${siteUrl}sitemap.xml">
<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1">
<meta name="referrer" content="strict-origin-when-cross-origin">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" media="(prefers-color-scheme: light)" content="#f6f8fa">
<meta name="theme-color" media="(prefers-color-scheme: dark)" content="#0b1118">
<meta name="application-name" content="${esc(c.name)}">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="${esc(c.name)}">
<link rel="manifest" href="manifest.webmanifest">
<link rel="icon" href="${root}icons/icon.svg" type="image/svg+xml">
<link rel="icon" href="${root}icons/favicon-48.png" sizes="48x48" type="image/png">
<link rel="apple-touch-icon" href="${root}icons/apple-touch-icon.png">
<meta property="og:type" content="website">
<meta property="og:site_name" content="${esc(c.name)}">
<meta property="og:title" content="${esc(c.title)}">
<meta property="og:description" content="${esc(c.description)}">
<meta property="og:url" content="${abs(lang)}">
<meta property="og:image" content="${siteUrl}img/og.jpg">
<meta property="og:image:type" content="image/jpeg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="${esc(c.hero.alt)}">
<meta property="og:locale" content="${c.ogLocale}">
${langs
  .filter((l) => l !== lang)
  .map((l) => `<meta property="og:locale:alternate" content="${all[l].ogLocale}">`)
  .join('\n')}
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="${esc(c.title)}">
<meta name="twitter:description" content="${esc(c.description)}">
<meta name="twitter:image" content="${siteUrl}img/og.jpg">
<meta name="twitter:image:alt" content="${esc(c.hero.alt)}">
<script>${assets.themeJs}</script>
<style>${assets.css}</style>
${assets.preload.map((p) => `<link rel="modulepreload" href="${root}assets/${p}">`).join('\n')}
<script type="module" src="${root}assets/${assets.app}"></script>
<script type="application/ld+json">${json(ld)}</script>
</head>`;

  const langMenu = `<details class="lang" id="lang">
<summary aria-label="${esc(c.ui.lang)}: ${esc(c.native)}">${flag(lang)}<span class="lang-name">${esc(c.native)}</span>${icon('down', 'i i-s')}</summary>
<ul>
${langs
  .map(
    (l) =>
      `<li><a href="${href(l)}" lang="${all[l].htmlLang}" hreflang="${all[l].htmlLang}"${l === lang ? ' aria-current="true"' : ''}>${flag(l)}<span>${esc(all[l].native)}</span></a></li>`,
  )
  .join('\n')}
</ul>
</details>`;

  const header = `<header class="top">
<div class="wrap bar">
<a class="brand" href="./">${MARK}<span>${esc(c.name)}</span></a>
<nav class="nav" aria-label="${esc(c.nav.label)}">
${['features', 'lessons', 'vehicles', 'controls', 'faq'].map((k) => `<a href="#${k}">${esc(c.nav[k])}</a>`).join('\n')}
</nav>
<div class="tools">
${langMenu}
<button type="button" class="tool" id="theme" aria-label="${esc(c.ui.toDark)}">${icon('moon', 'i i-moon')}${icon('sun', 'i i-sun')}</button>
<button type="button" class="tool acct" id="acct" aria-haspopup="dialog" aria-label="${esc(c.ui.signin)}"><span class="acct-pic" id="acct-pic">${icon('user')}</span><span class="acct-name" id="acct-name">${esc(c.ui.signin)}</span></button>
</div>
</div>
</header>`;

  const startBtn = (extra = '') =>
    `<button type="button" class="btn btn-primary${extra}" data-start>${icon('play', 'i')}<span>${esc(c.hero.start)}</span></button>`;

  const hero = `<section class="hero wrap">
<div class="hero-copy">
<p class="kicker">${esc(c.hero.kicker)}</p>
<h1>${esc(c.hero.h1)}</h1>
<p class="lead">${esc(c.hero.lead)}</p>
<div class="cta">
${startBtn()}
<button type="button" class="btn btn-ghost" id="install">${icon('install')}<span>${esc(c.hero.install)}</span></button>
</div>
<p class="note">${esc(c.hero.note)}</p>
<p class="alert" id="alert" role="alert" tabindex="-1" hidden></p>
<noscript><p class="alert">${esc(c.hero.noscript)}</p></noscript>
<ul class="badges">
${c.hero.badges.map((b) => `<li>${esc(b)}</li>`).join('\n')}
</ul>
</div>
<img class="hero-img" src="${img('hero-640.webp')}" srcset="${img('hero-640.webp')} 640w, ${img('hero-960.webp')} 960w, ${img('hero-1280.webp')} 1280w" sizes="(min-width: 960px) 540px, calc(100vw - 2.5rem)" width="1280" height="720" alt="${esc(c.hero.alt)}" fetchpriority="high" decoding="async">
</section>`;

  const features = `<section id="features" class="sec">
<div class="wrap">
<h2>${esc(c.features.title)}</h2>
<p class="sub">${esc(c.features.lead)}</p>
<ul class="grid cards">
${c.features.items.map(([ic, t, d]) => `<li class="card"><span class="ic">${icon(ic)}</span><h3>${esc(t)}</h3><p>${esc(d)}</p></li>`).join('\n')}
</ul>
</div>
</section>`;

  const gallery = `<section class="sec alt" aria-labelledby="gallery-h">
<div class="wrap">
<h2 id="gallery-h">${esc(c.gallery.title)}</h2>
<div class="grid shots">
${c.gallery.items
  .map(
    ([f, alt, cap]) =>
      `<figure><img src="${img(`shot-${f}-640.webp`)}" srcset="${img(`shot-${f}-640.webp`)} 640w, ${img(`shot-${f}-960.webp`)} 960w, ${img(`shot-${f}-1280.webp`)} 1280w" sizes="(min-width: 760px) 540px, calc(100vw - 2.5rem)" width="1280" height="720" alt="${esc(alt)}" loading="lazy" decoding="async"><figcaption>${esc(cap)}</figcaption></figure>`,
  )
  .join('\n')}
</div>
</div>
</section>`;

  const lessons = `<section id="lessons" class="sec">
<div class="wrap">
<h2>${esc(c.lessons.title)}</h2>
<p class="sub">${esc(c.lessons.lead)}</p>
<ol class="lessons">
${meta.lessons
  .map(
    (l) =>
      `<li><h3>${esc(g[`lesson.${l.key}`])}${l.large ? '' : ` <span class="tag">${esc(g['menu.cars_only'])}</span>`}</h3><p>${esc(g[`lesson.${l.key}.desc`])}</p></li>`,
  )
  .join('\n')}
</ol>
<p class="fine">${esc(c.lessons.note)}</p>
<div class="split">
<div class="panel">
<h3>${esc(c.howto.title)}</h3>
<p>${esc(c.howto.lead.replace('{lesson}', g[`lesson.${firstLesson.key}`]).replace('{n}', String(steps.length)))}</p>
<ol class="steps">
${steps.map((s) => `<li>${esc(s)}</li>`).join('\n')}
</ol>
</div>
<div class="panel">
<h3>${esc(c.lessons.free)}</h3>
<p>${esc(c.lessons.freeDesc)}</p>
<img src="${img('shot-kei-640.webp')}" width="640" height="360" alt="" loading="lazy" decoding="async">
</div>
</div>
</div>
</section>`;

  const vehicles = `<section id="vehicles" class="sec alt">
<div class="wrap">
<h2>${esc(c.vehicles.title)}</h2>
<p class="sub">${esc(c.vehicles.lead)}</p>
<ul class="grid vehicles">
${meta.vehicles
  .map(
    (v) => `<li class="card veh"><img src="${img(`veh-${v.key}.webp`)}" width="480" height="270" alt="" loading="lazy" decoding="async"><h3>${esc(g[`veh.${v.key}`])}</h3><p>${esc(g[`veh.${v.key}.desc`])}</p>
<dl><div><dt>${esc(g['spec.len'])}</dt><dd>${fmt(v.len, 2)} m</dd></div><div><dt>${esc(g['spec.width'])}</dt><dd>${fmt(v.width, 2)} m</dd></div><div><dt>${esc(g['spec.turn'])}</dt><dd>${fmt(v.turn, 1)} m</dd></div><div><dt>${esc(g['spec.mass'])}</dt><dd>${fmt(v.mass, 0)} kg</dd></div></dl></li>`,
  )
  .join('\n')}
</ul>
</div>
</section>`;

  const controls = `<section id="controls" class="sec">
<div class="wrap">
<h2>${esc(c.controls.title)}</h2>
<p class="sub">${esc(c.controls.lead)}</p>
<div class="grid ctl">
${c.controls.groups
  .map(
    ([title, rows]) => `<div class="card"><h3>${esc(title)}</h3>
<table><tbody>
${rows.map(([k, v]) => `<tr><th scope="row">${esc(k)}</th><td>${esc(v)}</td></tr>`).join('\n')}
</tbody></table></div>`,
  )
  .join('\n')}
</div>
</div>
</section>`;

  const tech = `<section class="sec alt" aria-labelledby="tech-h">
<div class="wrap narrow">
<h2 id="tech-h">${esc(c.tech.title)}</h2>
${c.tech.body.map((p) => `<p>${esc(p)}</p>`).join('\n')}
<ul class="badges">
<li>Rust</li>
<li>WebAssembly</li>
<li>WebGPU</li>
<li>PWA</li>
</ul>
</div>
</section>`;

  const faq = `<section id="faq" class="sec">
<div class="wrap narrow">
<h2>${esc(c.faq.title)}</h2>
<div class="faq">
${c.faq.items.map(([q, a]) => `<div><h3>${esc(q)}</h3><p>${esc(a)}</p></div>`).join('\n')}
</div>
<div class="cta center">
${startBtn()}
</div>
</div>
</section>`;

  const footer = `<footer class="foot">
<div class="wrap">
<p class="brand">${MARK}<span>${esc(c.name)}</span></p>
<p>${esc(c.footer.disclaimer)}</p>
<h2>${esc(c.footer.privacyTitle)}</h2>
<p>${esc(c.footer.privacy)}</p>
<p class="foot-links"><a href="${repoUrl}" rel="noopener">${esc(c.footer.source)}</a><a href="${root}llms.txt" type="text/markdown">llms.txt</a><a href="${root}llms-full.txt" type="text/markdown">llms-full.txt</a><a href="#main">${esc(c.footer.top)}</a></p>
</div>
</footer>`;

  const dialog = `<dialog id="acct-dlg" aria-labelledby="acct-title">
<h2 id="acct-title">${esc(c.ui.signinTitle)}</h2>
<div id="acct-out">
<p>${esc(c.ui.signinNote)}</p>
<div id="gsi-btn"></div>
<p class="fine" id="gsi-status" role="status"></p>
</div>
<div id="acct-in" hidden>
<p id="acct-who"></p>
<button type="button" class="btn btn-ghost" id="signout">${esc(c.ui.signout)}</button>
<button type="button" class="btn btn-plain" id="forget">${esc(c.ui.forget)}</button>
</div>
<button type="button" class="btn btn-plain" id="acct-close">${esc(c.ui.close)}</button>
</dialog>
<dialog id="info-dlg" aria-labelledby="info-title">
<h2 id="info-title">${esc(c.ui.installTitle)}</h2>
<p>${esc(c.ui.installHelp)}</p>
<button type="button" class="btn btn-plain" id="info-close">${esc(c.ui.close)}</button>
</dialog>`;

  return `${head}
<body>
${flagSprite(langs)}
<a class="skip" href="#main">${esc(c.skip)}</a>
${header}
<main id="main">
${hero}
${features}
${gallery}
${lessons}
${vehicles}
${controls}
${tech}
${faq}
</main>
${footer}
${dialog}
<script type="application/json" id="wd-data">${json(data)}</script>
</body>
</html>
`;
}
