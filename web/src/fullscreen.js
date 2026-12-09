// Fullscreen and landscape lock. Both are best effort: iPhone Safari has neither, and the
// game then falls back to rotating its own container (see .wd-game.is-forced).

export function isFullscreen() {
  return !!(document.fullscreenElement || document.webkitFullscreenElement);
}

/** Must be called from a user gesture. Never throws. */
export async function enterFullscreen() {
  const el = document.documentElement;
  try {
    if (!isFullscreen()) {
      if (el.requestFullscreen) await el.requestFullscreen({ navigationUI: 'hide' });
      else if (el.webkitRequestFullscreen) el.webkitRequestFullscreen();
    }
  } catch {
    // Refused (embedded frame, user setting): keep playing in the window.
  }
  try {
    if (screen.orientation && screen.orientation.lock) await screen.orientation.lock('landscape');
  } catch {
    // Desktop browsers and iOS reject this.
  }
}

export function leaveFullscreen() {
  try {
    if (screen.orientation && screen.orientation.unlock) screen.orientation.unlock();
  } catch {
    // Nothing was locked.
  }
  try {
    if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
    else if (document.webkitFullscreenElement) document.webkitExitFullscreen();
  } catch {
    // Already windowed.
  }
}
