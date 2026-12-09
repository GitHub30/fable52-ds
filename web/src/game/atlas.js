// Sign and road-marking atlas, painted with Canvas 2D and uploaded with mip levels.
// Cell layout comes from the engine (8 x 8 grid, see `ATLAS` in world_mesh.rs).

const FONT = '"Hiragino Sans","Hiragino Kaku Gothic ProN","Noto Sans JP","Noto Sans CJK JP","Yu Gothic","Meiryo",system-ui,sans-serif';

function fitText(g, text, maxW, size, weight = 800) {
  let s = size;
  do {
    g.font = `${weight} ${s}px ${FONT}`;
    if (g.measureText(text).width <= maxW) break;
    s -= 2;
  } while (s > 10);
  return s;
}

function roundRect(g, x, y, w, h, r) {
  g.beginPath();
  g.moveTo(x + r, y);
  g.arcTo(x + w, y, x + w, y + h, r);
  g.arcTo(x + w, y + h, x, y + h, r);
  g.arcTo(x, y + h, x, y, r);
  g.arcTo(x, y, x + w, y, r);
  g.closePath();
}

function board(g, x, y, w, h, title, sub, color) {
  roundRect(g, x + 6, y + 6, w - 12, h - 12, 22);
  g.fillStyle = color;
  g.fill();
  g.lineWidth = 8;
  g.strokeStyle = '#ffffff';
  g.stroke();
  g.fillStyle = '#ffffff';
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  fitText(g, title, w - 90, h * 0.5);
  g.fillText(title, x + w / 2, y + h * (sub ? 0.4 : 0.5));
  if (sub) {
    fitText(g, sub, w - 120, h * 0.2, 600);
    g.fillText(sub, x + w / 2, y + h * 0.78);
  }
}

export function paintAtlas(meta, size = 2048) {
  const cv = document.createElement('canvas');
  cv.width = cv.height = size;
  const g = cv.getContext('2d');
  const u = size / meta.atlasGrid;
  const rect = (i) => {
    const [c, r, w, h] = meta.atlas[i];
    return [c * u, r * u, w * u, h * u];
  };
  g.clearRect(0, 0, size, size);
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.lineJoin = 'round';

  // 0: stop sign (inverted red triangle).
  {
    const [x, y, w, h] = rect(0);
    const m = 18;
    g.beginPath();
    g.moveTo(x + m, y + m + 10);
    g.lineTo(x + w - m, y + m + 10);
    g.lineTo(x + w / 2, y + h - m);
    g.closePath();
    g.lineWidth = 30;
    g.strokeStyle = '#ffffff';
    g.stroke();
    g.fillStyle = '#d5202a';
    g.fill();
    g.lineWidth = 12;
    g.strokeStyle = '#d5202a';
    g.stroke();
    g.fillStyle = '#ffffff';
    fitText(g, '止まれ', w * 0.56, h * 0.2);
    g.fillText('止まれ', x + w / 2, y + h * 0.3);
    g.font = `700 ${h * 0.085}px ${FONT}`;
    g.fillText('STOP', x + w / 2, y + h * 0.47);
  }
  // 1: "stop" road paint (white on transparent).
  {
    const [x, y, w, h] = rect(1);
    g.fillStyle = '#f4f4ee';
    fitText(g, '止まれ', w - 60, h * 0.78, 900);
    g.fillText('止まれ', x + w / 2, y + h / 2 + 6);
  }
  // 2: speed limit 40.
  {
    const [x, y, w, h] = rect(2);
    const r = w / 2 - 14;
    g.beginPath();
    g.arc(x + w / 2, y + h / 2, r, 0, Math.PI * 2);
    g.fillStyle = '#ffffff';
    g.fill();
    g.lineWidth = 56;
    g.strokeStyle = '#d5202a';
    g.beginPath();
    g.arc(x + w / 2, y + h / 2, r - 28, 0, Math.PI * 2);
    g.stroke();
    g.fillStyle = '#1b3f9c';
    g.font = `900 ${h * 0.46}px ${FONT}`;
    g.fillText('40', x + w / 2, y + h / 2 + 10);
  }
  // 3: slow sign.
  {
    const [x, y, w, h] = rect(3);
    const m = 18;
    g.beginPath();
    g.moveTo(x + m, y + m + 10);
    g.lineTo(x + w - m, y + m + 10);
    g.lineTo(x + w / 2, y + h - m);
    g.closePath();
    g.fillStyle = '#ffffff';
    g.fill();
    g.lineWidth = 40;
    g.strokeStyle = '#d5202a';
    g.stroke();
    g.fillStyle = '#1b3f9c';
    fitText(g, '徐行', w * 0.42, h * 0.2);
    g.fillText('徐行', x + w / 2, y + h * 0.3);
    g.font = `700 ${h * 0.08}px ${FONT}`;
    g.fillText('SLOW', x + w / 2, y + h * 0.46);
  }
  // 4: level-crossing warning (yellow diamond).
  {
    const [x, y, w, h] = rect(4);
    const cx = x + w / 2;
    const cy = y + h / 2;
    const r = w / 2 - 16;
    g.beginPath();
    g.moveTo(cx, cy - r);
    g.lineTo(cx + r, cy);
    g.lineTo(cx, cy + r);
    g.lineTo(cx - r, cy);
    g.closePath();
    g.fillStyle = '#f7c81e';
    g.fill();
    g.lineWidth = 14;
    g.strokeStyle = '#111111';
    g.stroke();
    // Simple train front.
    g.fillStyle = '#111111';
    roundRect(g, cx - 78, cy - 88, 156, 150, 26);
    g.fill();
    g.fillStyle = '#f7c81e';
    roundRect(g, cx - 56, cy - 66, 112, 56, 10);
    g.fill();
    g.beginPath();
    g.arc(cx - 40, cy + 30, 14, 0, Math.PI * 2);
    g.arc(cx + 40, cy + 30, 14, 0, Math.PI * 2);
    g.fill();
    g.fillStyle = '#111111';
    g.fillRect(cx - 96, cy + 78, 192, 14);
    g.fillRect(cx - 60, cy + 62, 18, 40);
    g.fillRect(cx + 42, cy + 62, 18, 40);
  }
  // 5: learner plate.
  {
    const [x, y, w, h] = rect(5);
    roundRect(g, x + 8, y + 8, w - 16, h - 16, 12);
    g.fillStyle = '#ffffff';
    g.fill();
    g.lineWidth = 8;
    g.strokeStyle = '#111111';
    g.stroke();
    g.fillStyle = '#111111';
    fitText(g, '仮免許', w - 120, h * 0.42, 900);
    g.fillText('仮免許', x + w / 2, y + h * 0.33);
    fitText(g, '練習中', w - 120, h * 0.42, 900);
    g.fillText('練習中', x + w / 2, y + h * 0.72);
  }
  // 6: number plate.
  {
    const [x, y, w, h] = rect(6);
    roundRect(g, x + 8, y + 8, w - 16, h - 16, 16);
    g.fillStyle = '#f6f6f0';
    g.fill();
    g.lineWidth = 8;
    g.strokeStyle = '#1f6b3a';
    g.stroke();
    g.fillStyle = '#1f6b3a';
    g.font = `700 ${h * 0.2}px ${FONT}`;
    g.fillText('わかば 500', x + w / 2, y + h * 0.24);
    g.font = `900 ${h * 0.5}px ${FONT}`;
    g.fillText('わ 52-00', x + w / 2, y + h * 0.66);
  }
  // 7: crossbuck.
  {
    const [x, y, w, h] = rect(7);
    const cx = x + w / 2;
    const cy = y + h / 2;
    for (const a of [-0.62, 0.62]) {
      g.save();
      g.translate(cx, cy);
      g.rotate(a);
      g.fillStyle = '#f7c81e';
      g.fillRect(-w * 0.47, -34, w * 0.94, 68);
      g.fillStyle = '#111111';
      for (let k = -4; k <= 4; k += 2) g.fillRect(k * w * 0.052 - 14, -34, 28, 68);
      g.restore();
    }
  }
  // 8-13: course boards.
  const boards = [
    [8, 'S字コース', 'S-curve', '#1d6fb8'],
    [9, 'クランク', 'Crank', '#1d6fb8'],
    [10, '坂道発進', 'Hill start', '#1d6fb8'],
    [11, '踏切', 'Level crossing', '#1d6fb8'],
    [12, '方向変換', 'Turning bay', '#1d6fb8'],
    [13, '縦列駐車', 'Parallel parking', '#1d6fb8'],
  ];
  for (const [i, t, s, c] of boards) {
    const [x, y, w, h] = rect(i);
    board(g, x, y, w, h, t, s, c);
  }
  // 14: school name.
  {
    const [x, y, w, h] = rect(14);
    g.fillStyle = '#f7f7f2';
    g.fillRect(x, y, w, h);
    g.fillStyle = '#2e9d57';
    g.fillRect(x, y + h - 26, w, 26);
    // Young-leaf mark.
    const lx = x + 150;
    const ly = y + h / 2 - 8;
    g.beginPath();
    g.moveTo(lx, ly + 78);
    g.lineTo(lx - 62, ly + 18);
    g.lineTo(lx - 62, ly - 70);
    g.lineTo(lx, ly - 14);
    g.closePath();
    g.fillStyle = '#f2c81a';
    g.fill();
    g.beginPath();
    g.moveTo(lx, ly + 78);
    g.lineTo(lx + 62, ly + 18);
    g.lineTo(lx + 62, ly - 70);
    g.lineTo(lx, ly - 14);
    g.closePath();
    g.fillStyle = '#2e9d57';
    g.fill();
    g.fillStyle = '#1c2b22';
    g.textAlign = 'left';
    fitText(g, 'わかば自動車学校', w - 760, h * 0.56, 900);
    g.fillText('わかば自動車学校', x + 260, y + h * 0.42);
    g.font = `600 ${h * 0.16}px ${FONT}`;
    g.fillStyle = '#3c5a48';
    g.fillText('WAKABA DRIVING SCHOOL', x + 264, y + h * 0.76);
    g.textAlign = 'center';
  }
  // 15: start / goal board.
  {
    const [x, y, w, h] = rect(15);
    board(g, x, y, w, h, '発着点', 'Start / Goal', '#2e9d57');
  }
  // 16: arrow paint.
  {
    const [x, y, w, h] = rect(16);
    g.fillStyle = '#f4f4ee';
    g.beginPath();
    g.moveTo(x + w / 2, y + 14);
    g.lineTo(x + w * 0.82, y + h * 0.42);
    g.lineTo(x + w * 0.6, y + h * 0.42);
    g.lineTo(x + w * 0.6, y + h - 14);
    g.lineTo(x + w * 0.4, y + h - 14);
    g.lineTo(x + w * 0.4, y + h * 0.42);
    g.lineTo(x + w * 0.18, y + h * 0.42);
    g.closePath();
    g.fill();
  }
  // 17: P mark.
  {
    const [x, y, w, h] = rect(17);
    roundRect(g, x + 14, y + 14, w - 28, h - 28, 26);
    g.fillStyle = '#1d6fb8';
    g.fill();
    g.fillStyle = '#ffffff';
    g.font = `900 ${h * 0.7}px ${FONT}`;
    g.fillText('P', x + w / 2, y + h / 2 + 10);
  }
  return cv;
}

/** Upload a canvas as an sRGB texture with a full mip chain. */
export function uploadWithMips(device, canvas) {
  const size = canvas.width;
  const levels = Math.floor(Math.log2(size)) + 1;
  const tex = device.createTexture({
    size: [size, size],
    format: 'rgba8unorm-srgb',
    mipLevelCount: levels,
    usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST | GPUTextureUsage.RENDER_ATTACHMENT,
  });
  let src = canvas;
  for (let l = 0; l < levels; l++) {
    const s = Math.max(1, size >> l);
    if (l > 0) {
      const c = document.createElement('canvas');
      c.width = c.height = s;
      const g = c.getContext('2d');
      g.imageSmoothingQuality = 'high';
      g.drawImage(src, 0, 0, s, s);
      src = c;
    }
    device.queue.copyExternalImageToTexture({ source: src }, { texture: tex, mipLevel: l }, [s, s]);
  }
  return tex;
}
