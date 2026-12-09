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
langMenu.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && langMenu.open) {
    langMenu.open = false;
    langMenu.querySelector('summary').focus();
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

function safePicture(url) {
  return typeof url === 'string' && /^https:\/\/[a-z0-9-]+\.googleusercontent\.com\//.test(url) ? url : '';
}

function paintAccount() {
  const u = store.user();
  const pic = u ? safePicture(u.picture) : '';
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
  if (u) $('acct-who').textContent = ui.signedIn.replace('{name}', u.name);
  if (game) game.refreshUser();
}

function decodeJwt(token) {
  const part = String(token).split('.')[1] || '';
  const bin = atob(part.replace(/-/g, '+').replace(/_/g, '/'));
  return JSON.parse(new TextDecoder().decode(Uint8Array.from(bin, (ch) => ch.charCodeAt(0))));
}

// The ID token arrives straight from Google's script in this browser and is only used to
// label progress kept on this device. Nothing is unlocked by it, so there is no server and
// no signature check; the claims are still sanity-checked.
function onCredential(res) {
  try {
    const p = decodeJwt(res.credential);
    const okIss = p.iss === 'https://accounts.google.com' || p.iss === 'accounts.google.com';
    if (p.aud !== __GOOGLE_CLIENT_ID__ || !okIss || typeof p.sub !== 'string' || !(p.exp * 1000 > Date.now() - 300000)) throw new Error('claims');
    store.setUser({ sub: p.sub, name: String(p.name || p.given_name || '').slice(0, 80), picture: safePicture(p.picture) });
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
  if (prompted || game || starting || store.user() || acctDlg.open) return;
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
$('signout').addEventListener('click', () => {
  store.setUser(null);
  if (gsiReady) window.google.accounts.id.disableAutoSelect();
  paintAccount();
  acctDlg.close();
});
paintAccount();

// Google's script is not requested until the visitor does something: the first paint stays
// free of third-party code, and One Tap then appears as soon as the page is used.
{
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
}

async function start(fullscreen) {
  if (starting || game) return;
  alertBox.hidden = true;
  if (!('gpu' in navigator)) {
    fail(ui.noWebgpu);
    return;
  }
  starting = true;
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
      appName: data.name,
      onExit: () => {
        game = null;
        setTimeout(oneTap, 600);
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
const standalone = matchMedia('(display-mode: fullscreen), (display-mode: standalone)').matches || navigator.standalone === true;
if (standalone) start(false);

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
if ('serviceWorker' in navigator && (location.protocol === 'https:' || local)) {
  const register = () => navigator.serviceWorker.register(new URL(__SW_URL__, import.meta.url).href).catch(() => {});
  if (document.readyState === 'complete') register();
  else addEventListener('load', register, { once: true });
}
