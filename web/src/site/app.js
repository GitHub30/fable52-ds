// Landing page behaviour: theme, language menu, account (Google One Tap), install prompt,
// service worker and starting the game. The game itself is a separate chunk that is only
// downloaded when a lesson is started.

import * as store from '../store.js';
import { enterFullscreen, leaveFullscreen } from '../fullscreen.js';

/* global __GAME_CSS__, __ENGINE_WASM__, __GOOGLE_CLIENT_ID__, __SW_URL__ */

const data = JSON.parse(document.getElementById('wd-data').textContent);
const ui = data.ui;
const $ = (id) => document.getElementById(id);
const root = document.documentElement;

// GitHub Pages cannot send the header that forbids framing, so the page checks for itself.
// Inside someone else's page it stays a plain document: no Google script, no service worker,
// and Start opens the site in its own tab instead of running the game in the frame.
const framed = window.top !== window.self;

const GAME_STRINGS = {
  ja: () => import('../game/i18n/ja.js'),
  en: () => import('../game/i18n/en.js'),
  zh: () => import('../game/i18n/zh.js'),
  ko: () => import('../game/i18n/ko.js'),
  vi: () => import('../game/i18n/vi.js'),
};
const GSI_LOCALE = { ja: 'ja', en: 'en', zh: 'zh-CN', ko: 'ko', vi: 'vi' };

// --- Theme -------------------------------------------------------------------------------

const THEME_KEY = 'wakaba-drive.theme';
const dark = matchMedia('(prefers-color-scheme: dark)');
const themeBtn = $('theme');

function currentTheme() {
  return root.dataset.theme || (dark.matches ? 'dark' : 'light');
}

function paintTheme() {
  const now = currentTheme();
  themeBtn.setAttribute('aria-label', now === 'dark' ? ui.toLight : ui.toDark);
  const forced = root.dataset.theme;
  for (const m of document.querySelectorAll('meta[name="theme-color"]')) {
    const own = m.media.includes('dark') ? '#0b1118' : '#f6f8fa';
    m.content = forced ? (forced === 'dark' ? '#0b1118' : '#f6f8fa') : own;
  }
}

themeBtn.addEventListener('click', () => {
  const next = currentTheme() === 'dark' ? 'light' : 'dark';
  const system = dark.matches ? 'dark' : 'light';
  try {
    if (next === system) {
      delete root.dataset.theme;
      localStorage.removeItem(THEME_KEY);
    } else {
      root.dataset.theme = next;
      localStorage.setItem(THEME_KEY, next);
    }
  } catch {
    root.dataset.theme = next;
  }
  paintTheme();
  if (gsiReady && !store.user() && acctDlg.open) renderGoogleButton();
});
dark.addEventListener('change', paintTheme);
paintTheme();

// --- Language menu -----------------------------------------------------------------------

const langMenu = $('lang');
document.addEventListener('click', (e) => {
  if (langMenu.open && !langMenu.contains(e.target)) langMenu.open = false;
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && langMenu.open) {
    const inside = langMenu.contains(document.activeElement);
    langMenu.open = false;
    if (inside) langMenu.querySelector('summary').focus();
  }
});
langMenu.addEventListener('focusout', (e) => {
  if (langMenu.open && e.relatedTarget && !langMenu.contains(e.relatedTarget)) langMenu.open = false;
});

// --- Account -----------------------------------------------------------------------------

const acctBtn = $('acct');
const acctDlg = $('acct-dlg');
const acctName = $('acct-name');
const acctPic = $('acct-pic');
const userIcon = acctPic.innerHTML;
let game = null;
let starting = false;
let gsiLoading = null;
let gsiReady = false;
let prompted = false;

function paintAccount() {
  const u = store.user();
  const pic = u ? store.safePicture(u.picture) : '';
  acctName.textContent = u ? u.name || ui.account : ui.signin;
  acctBtn.setAttribute('aria-label', u ? `${ui.account}: ${u.name}` : ui.signin);
  if (pic) {
    const img = new Image(24, 24);
    img.alt = '';
    img.referrerPolicy = 'no-referrer';
    img.addEventListener('error', () => {
      acctPic.innerHTML = userIcon;
    });
    img.src = pic;
    acctPic.replaceChildren(img);
  } else {
    acctPic.innerHTML = userIcon;
  }
  $('acct-out').hidden = !!u;
  $('acct-in').hidden = !u;
  $('acct-title').textContent = u ? ui.account : ui.signinTitle;
  if (u) $('acct-who').textContent = ui.signedIn.replace('{name}', () => u.name);
  if (game) game.refreshUser();
}

function decodeJwt(token) {
  const part = String(token).split('.')[1] || '';
  const bin = atob(part.replace(/-/g, '+').replace(/_/g, '/'));
  return JSON.parse(new TextDecoder().decode(Uint8Array.from(bin, (ch) => ch.charCodeAt(0))));
}

// Results are filed under a one-way hash of the Google account ID, so the ID itself (which
// leads to a public profile) is never written to this device.
async function accountKey(sub) {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(`wakaba-drive:${sub}`));
  return Array.from(new Uint8Array(digest, 0, 16), (b) => b.toString(16).padStart(2, '0')).join('');
}

// The ID token arrives straight from Google's script in this browser and is only used to
// label progress kept on this device. Nothing is unlocked by it, so there is no server and
// no signature check; the claims that say who it is for are still checked. Its expiry is not:
// without a signature check it proves nothing, and it would lock out devices whose clock is off.
async function onCredential(res) {
  try {
    const p = decodeJwt(res.credential);
    const okIss = p.iss === 'https://accounts.google.com' || p.iss === 'accounts.google.com';
    if (p.aud !== __GOOGLE_CLIENT_ID__ || !okIss || typeof p.sub !== 'string' || !p.sub || p.sub.length > 255) throw new Error('claims');
    const name = typeof p.name === 'string' ? p.name : typeof p.given_name === 'string' ? p.given_name : '';
    store.setUser({ id: await accountKey(p.sub), sub: p.sub, name, picture: p.picture });
    if (!store.user()) throw new Error('store');
    paintAccount();
    if (acctDlg.open) acctDlg.close();
  } catch {
    $('gsi-status').textContent = ui.signinError;
  }
}

function loadGsi() {
  if (gsiLoading) return gsiLoading;
  gsiLoading = new Promise((resolve, reject) => {
    const s = document.createElement('script');
    s.src = 'https://accounts.google.com/gsi/client';
    s.async = true;
    s.onload = () => {
      try {
        window.google.accounts.id.initialize({
          client_id: __GOOGLE_CLIENT_ID__,
          callback: onCredential,
          auto_select: false,
          cancel_on_tap_outside: true,
          context: 'signin',
          itp_support: true,
          use_fedcm_for_prompt: true,
        });
        gsiReady = true;
        resolve();
      } catch (e) {
        reject(e);
      }
    };
    s.onerror = () => {
      s.remove();
      gsiLoading = null;
      reject(new Error('gsi'));
    };
    document.head.append(s);
  });
  return gsiLoading;
}

function renderGoogleButton() {
  const box = $('gsi-btn');
  box.replaceChildren();
  window.google.accounts.id.renderButton(box, {
    type: 'standard',
    theme: currentTheme() === 'dark' ? 'filled_black' : 'outline',
    size: 'large',
    shape: 'pill',
    text: 'signin_with',
    logo_alignment: 'left',
    width: Math.min(320, Math.max(200, box.clientWidth || 280)),
    locale: GSI_LOCALE[data.lang] || 'en',
  });
}

/** One Tap: shown once per visit, never on top of the game. */
function oneTap() {
  if (framed || prompted || game || starting || store.user() || acctDlg.open) return;
  prompted = true;
  loadGsi()
    .then(() => {
      if (!game && !starting && !store.user() && !acctDlg.open) window.google.accounts.id.prompt();
    })
    .catch(() => {
      prompted = false;
    });
}

acctBtn.addEventListener('click', () => {
  if (framed) {
    openOwnTab();
    return;
  }
  paintAccount();
  acctDlg.showModal();
  if (store.user()) return;
  const status = $('gsi-status');
  status.textContent = gsiReady ? '' : ui.signinWait;
  loadGsi()
    .then(() => {
      if (gsiReady) window.google.accounts.id.cancel();
      status.textContent = '';
      if (acctDlg.open && !store.user()) renderGoogleButton();
    })
    .catch(() => {
      status.textContent = ui.signinError;
    });
});
$('acct-close').addEventListener('click', () => acctDlg.close());
acctDlg.addEventListener('click', (e) => {
  if (e.target === acctDlg) acctDlg.close();
});
function signOut(forget) {
  if (forget) store.forgetUser();
  else store.setUser(null);
  if (gsiReady) window.google.accounts.id.disableAutoSelect();
  prompted = true; // someone who has just signed out is not asked to sign in again
  paintAccount();
  acctDlg.close();
}
$('signout').addEventListener('click', () => signOut(false));
$('forget').addEventListener('click', () => {
  if (window.confirm(ui.forgetConfirm)) signOut(true);
});
try {
  paintAccount();
} catch {
  // The account button keeps its server-rendered "sign in" state.
}

// The first release stored the Google account ID itself; replace it by its hash.
if (store.legacySub()) {
  accountKey(store.legacySub())
    .then((id) => store.adopt(id))
    .catch(() => {});
}

// Google's script is not requested until the visitor does something: the first paint stays
// free of third-party code, and One Tap then appears as soon as the page is used. Visitors
// who send the Global Privacy Control signal are not contacted on their behalf at all: for
// them the script loads only when they press the sign-in button.
if (!framed && !navigator.globalPrivacyControl) {
  const events = ['pointerdown', 'pointermove', 'keydown', 'touchstart', 'wheel'];
  const off = new AbortController();
  const first = (e) => {
    off.abort();
    const t = e.target instanceof Element ? e.target : null;
    if (t && t.closest('[data-start]')) return; // starting to play: ask after the game instead
    setTimeout(oneTap, 400);
  };
  for (const ev of events) addEventListener(ev, first, { passive: true, signal: off.signal });
}

// --- Starting the game -------------------------------------------------------------------

const alertBox = $('alert');
const startButtons = [...document.querySelectorAll('[data-start]')];
let cssLoading = null;

function loadCss(url) {
  if (!cssLoading) {
    cssLoading = new Promise((resolve, reject) => {
      const link = document.createElement('link');
      link.rel = 'stylesheet';
      link.href = url;
      link.onload = () => resolve();
      link.onerror = () => {
        link.remove();
        cssLoading = null;
        reject(new Error('css'));
      };
      document.head.append(link);
    });
  }
  return cssLoading;
}

function setBusy(busy) {
  for (const b of startButtons) {
    b.setAttribute('aria-busy', busy ? 'true' : 'false');
    b.lastElementChild.textContent = busy ? ui.loading : ui.start;
  }
}

function fail(message) {
  alertBox.textContent = message;
  alertBox.hidden = false;
  alertBox.scrollIntoView({ block: 'center' });
  // Whoever pressed a Start button further down the page follows the message up.
  alertBox.focus({ preventScroll: true });
}

function openOwnTab() {
  window.open(location.href, '_blank', 'noopener');
}

// --- Getting ready before Start -------------------------------------------------------------
// Pointing at a Start button, or a quiet moment on a good connection, begins fetching the game
// so the click has less to wait for. Nothing runs until the click.

const canPlay = !framed && 'gpu' in navigator;
let warmed = false;
let prefetcher = null;

function warm() {
  if (warmed || !canPlay) return;
  warmed = true;
  import('../game/main.js').catch(() => {});
  (GAME_STRINGS[data.lang] || GAME_STRINGS.en)().catch(() => {});
  for (const u of [__ENGINE_WASM__, __GAME_CSS__]) {
    fetch(new URL(u, import.meta.url).href)
      .then((r) => r.arrayBuffer())
      .catch(() => {});
  }
}
for (const b of startButtons) for (const ev of ['pointerenter', 'pointerdown', 'focus']) b.addEventListener(ev, warm, { once: true, passive: true });

/** Data saving, or a connection too slow for megabytes nobody asked for yet. */
function sparingNet() {
  const c = navigator.connection;
  return !!c && (c.saveData || /2g|3g/.test(c.effectiveType || ''));
}

/**
 * Whether to fetch every model: on a computer (a mouse or trackpad, not a phone or tablet)
 * with room to spare in the site's storage.
 */
async function roomForAll() {
  const mobile = navigator.userAgentData ? navigator.userAgentData.mobile : /Mobi|Android|iPhone|iPad/i.test(navigator.userAgent);
  if (mobile || !matchMedia('(any-pointer: fine)').matches || matchMedia('(pointer: coarse)').matches) return false;
  try {
    const { quota = 0, usage = 0 } = (await navigator.storage?.estimate?.()) || {};
    return quota - usage > 200 * 1024 * 1024;
  } catch {
    return false;
  }
}

/** Once the service worker can keep them and someone is reading, fetch the models the game shows first. */
function prefetchWhenReady() {
  if (!canPlay || sparingNet() || !('serviceWorker' in navigator)) return;
  const sw = navigator.serviceWorker;
  sw.ready
    .then(() => (sw.controller ? null : new Promise((resolve) => sw.addEventListener('controllerchange', resolve, { once: true }))))
    // Someone reading the page (not a crawler or an audit) scrolls, points or types.
    .then(
      () =>
        new Promise((resolve) => {
          const evs = ['pointermove', 'pointerdown', 'scroll', 'keydown', 'touchstart'];
          const go = () => {
            for (const e of evs) removeEventListener(e, go, true);
            resolve();
          };
          for (const e of evs) addEventListener(e, go, { capture: true, passive: true });
        }),
    )
    .then(() => new Promise((resolve) => setTimeout(resolve, 1500)))
    .then(async () => {
      if (starting || game) return;
      warm();
      prefetcher = await import('../game/prefetch.js');
      if (!starting && !game) await prefetcher.prefetchModels(new URL('../m/', import.meta.url).href, store.settings(), await roomForAll());
    })
    .catch(() => {});
}

async function start(fullscreen) {
  if (starting || game) return;
  if (framed) {
    openOwnTab();
    return;
  }
  alertBox.hidden = true;
  if (!('gpu' in navigator)) {
    fail(ui.noWebgpu);
    return;
  }
  starting = true;
  prefetcher?.stopPrefetch();
  setBusy(true);
  if (window.google && gsiReady) window.google.accounts.id.cancel();
  // Must run inside the click: fullscreen and the landscape lock need a user gesture.
  const fs = fullscreen ? enterFullscreen() : Promise.resolve();
  try {
    const [mod, strings] = await Promise.all([
      import('../game/main.js'),
      (GAME_STRINGS[data.lang] || GAME_STRINGS.en)(),
      loadCss(new URL(__GAME_CSS__, import.meta.url).href),
      fs,
    ]);
    game = await mod.startGame({
      strings: strings.default,
      lang: document.documentElement.lang,
      wasmUrl: new URL(__ENGINE_WASM__, import.meta.url).href,
      modelsUrl: new URL('../m/', import.meta.url).href,
      appName: data.name,
      onExit: () => {
        game = null;
        // The game took the whole page; hand the keyboard back where it was started.
        (startButtons.find((b) => b.getClientRects().length) || startButtons[0])?.focus({ preventScroll: true });
        if (!navigator.globalPrivacyControl) setTimeout(oneTap, 600);
      },
    });
  } catch {
    leaveFullscreen();
    fail(ui.loadError);
  } finally {
    starting = false;
    setBusy(false);
  }
}

for (const b of startButtons) b.addEventListener('click', () => start(true));

// Opened from the home screen: the app is already full screen, go straight to the game.
// A browser's own full-screen mode (F11) also reports "fullscreen", so that alone only counts
// together with the address the installed app starts from.
const standalone = matchMedia('(display-mode: fullscreen), (display-mode: standalone)').matches || navigator.standalone === true;
const launched = navigator.standalone === true || matchMedia('(display-mode: standalone)').matches || (standalone && new URLSearchParams(location.search).get('source') === 'pwa');
if (launched && !framed) start(false);

// --- Install -----------------------------------------------------------------------------

// The button is always there (no layout shift when the browser offers installation, and
// browsers without an install prompt get instructions instead). It is hidden inside the
// installed app.
const installBtn = $('install');
const infoDlg = $('info-dlg');
let installEvent = null;
if (standalone) installBtn.hidden = true;
addEventListener('beforeinstallprompt', (e) => {
  e.preventDefault();
  installEvent = e;
});
installBtn.addEventListener('click', async () => {
  if (!installEvent) {
    infoDlg.showModal();
    return;
  }
  const ev = installEvent;
  installEvent = null;
  try {
    await ev.prompt();
  } catch {
    infoDlg.showModal();
  }
});
$('info-close').addEventListener('click', () => infoDlg.close());
infoDlg.addEventListener('click', (e) => {
  if (e.target === infoDlg) infoDlg.close();
});
addEventListener('appinstalled', () => {
  installEvent = null;
  installBtn.hidden = true;
});

// --- Service worker ----------------------------------------------------------------------

const local = location.hostname === 'localhost' || location.hostname === '127.0.0.1';
if (!framed && 'serviceWorker' in navigator && (location.protocol === 'https:' || local)) {
  const register = () => navigator.serviceWorker.register(new URL(__SW_URL__, import.meta.url).href).catch(() => {});
  if (document.readyState === 'complete') register();
  else addEventListener('load', register, { once: true });
  prefetchWhenReady();
}
