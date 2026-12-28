// Nightfall scenes: original illustrations in a flat, layered,
// glowing style (deep violet sky, huge moon, rim-lit silhouettes).
const W = 1920, H = 1080;

const N = {
  sky0: "#0B0F2E", sky1: "#1A1650", sky2: "#3E2675", sky3: "#7C3A88",
  sky4: "#C0568A", moon: "#FFF2D2", moonEdge: "#F3D58C",
  far: "#3B2C7C", farRim: "#5C48AE", mid: "#251B5C", midRim: "#3D2F8E",
  near: "#150F3C", nearRim: "#2A2070", front: "#0A0726",
  gold: "#FFC857", amber: "#FF9F43", teal: "#3FD1C7", pink: "#FF6B9A",
  lilac: "#B8A6FF", ink: "#F7F3FF",
};

function rng(seed) {
  let s = seed;
  return () => (s = (s * 16807) % 2147483647) / 2147483647;
}

function defs() {
  return `<defs>
    <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="${N.sky0}"/>
      <stop offset="0.42" stop-color="${N.sky1}"/>
      <stop offset="0.72" stop-color="${N.sky2}"/>
      <stop offset="0.9" stop-color="${N.sky3}"/>
      <stop offset="1" stop-color="${N.sky4}"/>
    </linearGradient>
    <radialGradient id="halo" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="#FFE7AE" stop-opacity="0.55"/>
      <stop offset="0.35" stop-color="#FFD98A" stop-opacity="0.18"/>
      <stop offset="1" stop-color="#FFD98A" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="moonFace" cx="0.4" cy="0.38" r="0.7">
      <stop offset="0" stop-color="${N.moon}"/>
      <stop offset="1" stop-color="${N.moonEdge}"/>
    </radialGradient>
    <radialGradient id="warm" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="#FFC46B" stop-opacity="0.8"/>
      <stop offset="1" stop-color="#FF9F43" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="farFade" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="${N.far}"/>
      <stop offset="1" stop-color="#2C2068"/>
    </linearGradient>
  </defs>`;
}

function stars(count, seed, maxY) {
  const r = rng(seed);
  let s = "";
  for (let i = 0; i < count; i++) {
    const x = r() * W, y = r() * maxY;
    const big = r() < 0.08;
    const size = big ? 2.6 : 0.8 + r() * 1.4;
    s += `<circle cx="${x.toFixed(0)}" cy="${y.toFixed(0)}" r="${size.toFixed(1)}" fill="#FFFFFF" opacity="${(0.3 + r() * 0.6).toFixed(2)}"/>`;
    if (big) {
      s += `<path transform="translate(${x.toFixed(0)},${y.toFixed(0)})" d="M0,-9 L1.4,-1.4 L9,0 L1.4,1.4 L0,9 L-1.4,1.4 L-9,0 L-1.4,-1.4 Z" fill="#FFFFFF" opacity="0.7"/>`;
    }
  }
  return s;
}

function moon(cx, cy, r) {
  return `<circle cx="${cx}" cy="${cy}" r="${r * 3.2}" fill="url(#halo)"/>
    <circle cx="${cx}" cy="${cy}" r="${r}" fill="url(#moonFace)"/>
    <circle cx="${cx - r * 0.35}" cy="${cy - r * 0.2}" r="${r * 0.16}" fill="#EBCB82" opacity="0.55"/>
    <circle cx="${cx + r * 0.28}" cy="${cy + r * 0.3}" r="${r * 0.11}" fill="#EBCB82" opacity="0.5"/>
    <circle cx="${cx + r * 0.38}" cy="${cy - r * 0.38}" r="${r * 0.07}" fill="#EBCB82" opacity="0.5"/>
    <circle cx="${cx - r * 0.1}" cy="${cy + r * 0.52}" r="${r * 0.06}" fill="#EBCB82" opacity="0.45"/>`;
}

// A ridge line through the points, closed to the bottom of the canvas.
function ridge(points) {
  let d = `M0,${H} L${points[0][0]},${points[0][1]}`;
  for (let i = 1; i < points.length; i++) {
    const [x0, y0] = points[i - 1];
    const [x1, y1] = points[i];
    const mx = (x0 + x1) / 2;
    d += ` C${mx},${y0} ${mx},${y1} ${x1},${y1}`;
  }
  return d + ` L${W},${H} Z`;
}

function layer(points, fill, rim) {
  const d = ridge(points);
  return `<path d="${d}" fill="${rim}" transform="translate(0,-5)"/><path d="${d}" fill="${fill}"/>`;
}

function hillY(points, x) {
  for (let i = 1; i < points.length; i++) {
    if (x <= points[i][0]) {
      const [x0, y0] = points[i - 1];
      const [x1, y1] = points[i];
      const t = (x - x0) / (x1 - x0);
      const s = t * t * (3 - 2 * t);
      return y0 + (y1 - y0) * s;
    }
  }
  return points[points.length - 1][1];
}

function pines(points, from, to, seed, color, size = 1, density = 1) {
  const r = rng(seed);
  let s = "";
  for (let x = from; x < to; x += (14 + r() * 26) / density) {
    const h = (40 + r() * 70) * size;
    const w = h * (0.32 + r() * 0.08);
    const y = hillY(points, x) + 6;
    s += `<path d="M${x},${y - h} L${x + w * 0.5},${y - h * 0.45} L${x + w * 0.3},${y - h * 0.45} L${x + w * 0.62},${y} L${x - w * 0.62},${y} L${x - w * 0.3},${y - h * 0.45} L${x - w * 0.5},${y - h * 0.45} Z" fill="${color}"/>`;
  }
  return s;
}

function castle(x, y, s, color) {
  const win = (wx, wy, w = 10, h = 18) =>
    `<circle cx="${wx + w / 2}" cy="${wy + h / 2}" r="${h * 1.4}" fill="url(#warm)" opacity="0.6"/>` +
    `<rect x="${wx}" y="${wy}" width="${w}" height="${h}" rx="${w / 2}" fill="${N.gold}"/>`;
  const tower = (tx, ty, tw, th, roof, wins = 2) => {
    let out = `<rect x="${tx}" y="${ty}" width="${tw}" height="${th}" fill="${color}"/>` +
      `<path d="M${tx - 8},${ty + 2} L${tx + tw / 2},${ty - roof} L${tx + tw + 8},${ty + 2} Z" fill="${color}"/>`;
    for (let i = 0; i < wins; i++) {
      out += win(tx + tw / 2 - 5, ty + 26 + i * 46);
    }
    return out;
  };
  let walls = `<rect x="0" y="150" width="520" height="200" fill="${color}"/>`;
  for (let bx = 0; bx < 520; bx += 26) {
    walls += `<rect x="${bx}" y="138" width="14" height="14" fill="${color}"/>`;
  }
  return `<g transform="translate(${x},${y}) scale(${s})">
    ${walls}
    ${tower(30, 50, 58, 300, 90, 3)}
    ${tower(150, -40, 72, 390, 130, 4)}
    ${tower(270, 20, 52, 330, 86, 3)}
    ${tower(360, 80, 44, 270, 70, 2)}
    ${tower(440, 10, 50, 340, 92, 3)}
    ${win(110, 200, 16, 26)}${win(230, 230, 16, 26)}${win(330, 205, 16, 26)}
    <path d="M226,350 L226,300 Q250,272 274,300 L274,350 Z" fill="${N.near}"/>
  </g>`;
}

function lanterns(seed, count, box) {
  const r = rng(seed);
  let s = "";
  for (let i = 0; i < count; i++) {
    const x = box.x + r() * box.w;
    const y = box.y + r() * box.h;
    const k = 0.5 + r() * 0.8;
    s += `<g transform="translate(${x.toFixed(0)},${y.toFixed(0)}) scale(${k.toFixed(2)})">
      <circle cx="0" cy="0" r="34" fill="url(#warm)" opacity="0.7"/>
      <path d="M-9,-13 Q0,-17 9,-13 L11,11 Q0,15 -11,11 Z" fill="${N.amber}"/>
      <path d="M-5,-9 L5,-9 L6,8 L-6,8 Z" fill="#FFE2A6" opacity="0.8"/>
    </g>`;
  }
  return s;
}

function owl(x, y, s, color) {
  // Flying silhouette: body, head with ear tufts, wide wings.
  return `<g transform="translate(${x},${y}) scale(${s})" fill="${color}">
    <path d="M0,0 C-30,-22 -70,-30 -118,-12 C-86,-10 -64,2 -46,16 C-60,14 -78,20 -92,30 C-60,26 -30,24 -12,30 Z"/>
    <path d="M0,0 C30,-22 70,-30 118,-12 C86,-10 64,2 46,16 C60,14 78,20 92,30 C60,26 30,24 12,30 Z"/>
    <ellipse cx="0" cy="18" rx="17" ry="24"/>
    <path d="M-12,2 L-14,-14 L-4,-4 Z M12,2 L14,-14 L4,-4 Z"/>
    <circle cx="0" cy="2" r="13"/>
  </g>`;
}

function shootingStar(x, y, len) {
  return `<path d="M${x},${y} L${x - len},${y + len * 0.35}" stroke="#FFFFFF" stroke-width="2.5" stroke-linecap="round" opacity="0.7"/>
    <circle cx="${x}" cy="${y}" r="3" fill="#FFFFFF"/>`;
}

const FAR = [[0, 760], [180, 690], [360, 740], [560, 640], [760, 720], [980, 660], [1200, 740], [1420, 670], [1640, 730], [1920, 680]];
const MID = [[0, 860], [300, 800], [620, 860], [900, 820], [1240, 880], [1560, 820], [1920, 870]];
const NEAR = [[0, 960], [360, 920], [760, 970], [1120, 930], [1500, 975], [1920, 940]];

function sceneTitle() {
  const mid = [[0, 880], [320, 830], [620, 900], [980, 860], [1300, 820], [1600, 800], [1920, 830]];
  const near = [[0, 980], [420, 940], [860, 990], [1240, 960], [1620, 990], [1920, 970]];
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}">
    ${defs()}
    <rect width="${W}" height="${H}" fill="url(#sky)"/>
    ${stars(220, 11, 760)}
    ${shootingStar(1500, 90, 160)}
    ${moon(170, 110, 82)}
    ${owl(250, 120, 0.45, "#1A1446")}
    ${layer(FAR, "url(#farFade)", N.farRim)}
    ${layer(mid, N.mid, N.midRim)}
    ${pines(mid, 0, 1330, 5, N.mid, 0.9)}
    ${castle(1360, 690, 0.52, N.mid)}
    ${pines(mid, 1650, 1920, 6, N.mid, 0.9)}
    ${layer(near, N.near, N.nearRim)}
    ${pines(near, 0, 1920, 7, N.near, 1.25, 1.1)}
    ${lanterns(3, 8, { x: 860, y: 780, w: 460, h: 170 })}
    ${lanterns(9, 4, { x: 1700, y: 760, w: 180, h: 160 })}
  </svg>`;
}

function sceneContent(variant = 0) {
  const mx = variant === 0 ? 1790 : 140;
  const low = (pts, dy) => pts.map(([x, y]) => [x, y + dy]);
  const far = low(FAR, 150), mid = low(MID, 130), near = low(NEAR, 90);
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}">
    ${defs()}
    <rect width="${W}" height="${H}" fill="url(#sky)"/>
    ${stars(200, 21 + variant, 900)}
    ${moon(mx, 70, 70)}
    ${layer(far, "url(#farFade)", N.farRim)}
    ${layer(mid, N.mid, N.midRim)}
    ${pines(mid, 0, 1920, 15 + variant, N.mid, 0.6)}
    ${layer(near, N.near, N.nearRim)}
    ${pines(near, 0, 1920, 17 + variant, N.near, 0.75, 1.2)}
  </svg>`;
}

function sceneFinale() {
  const mid = [[0, 900], [300, 860], [700, 900], [1100, 840], [1400, 800], [1700, 790], [1920, 820]];
  const near = [[0, 990], [500, 960], [1000, 990], [1400, 970], [1920, 985]];
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}">
    ${defs()}
    <rect width="${W}" height="${H}" fill="url(#sky)"/>
    ${stars(230, 31, 780)}
    ${moon(1580, 230, 150)}
    ${owl(1420, 160, 0.7, "#1A1446")}
    ${layer(FAR, "url(#farFade)", N.farRim)}
    ${layer(mid, N.mid, N.midRim)}
    ${pines(mid, 0, 1260, 25, N.mid, 0.8)}
    ${castle(1290, 470, 1.0, N.mid)}
    ${layer(near, N.near, N.nearRim)}
    ${pines(near, 0, 1920, 27, N.near, 1.2)}
    ${lanterns(13, 10, { x: 60, y: 780, w: 1100, h: 160 })}
  </svg>`;
}

module.exports = { N, sceneTitle, sceneContent, sceneFinale };
