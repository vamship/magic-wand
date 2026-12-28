// Builds the Magic Wand talk (Nightfall theme) from the real-data assets.
//   node build.js ../magic-wand.pptx
// Run visuals.py first (see README.md); it writes assets/.
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const sharp = require("sharp");
const nf = require("./nightfall");

const OUT = process.argv[2] || "../magic-wand.pptx";
const ASSETS = path.join(__dirname, "assets");
const DATA = JSON.parse(fs.readFileSync(path.join(ASSETS, "data.json")));
const PATHS = JSON.parse(fs.readFileSync(path.join(ASSETS, "paths.json")));
const SKILL = process.env.PPTX_SKILL;

const THEME = {
  name: "Magic Wand Nightfall", headFontFace: "Georgia", bodyFontFace: "Arial",
  colors: {
    dk1: "0B0F2E", lt1: "F7F3FF", dk2: "130F3A", lt2: "A99FD6",
    accent1: "FFC857", accent2: "3FD1C7", accent3: "FF6B9A",
    accent4: "FF9F43", accent5: "B8A6FF", accent6: "7BE0AD",
    hlink: "FFC857", folHlink: "B8A6FF",
  },
};
const H = THEME.colors;
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "Magic Wand";
pres.author = "Vamshi, Yuqi, Xiaowen, Mrunal";
const C = pres.SchemeColor;
const R = {
  ink: C.background1, muted: C.background2, card: C.text2, gold: C.accent1,
  teal: C.accent2, pink: C.accent3, amber: C.accent4, lilac: C.accent5,
};
const SPELLS = ["alohomora", "aparecum", "expelliarmus", "herbivicus", "reparo",
  "revelio", "silencio"];

// ------------------------------------------------------------ pictures --

async function png(svg, width) {
  const buf = await sharp(Buffer.from(svg), { density: 300 }).resize({ width }).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}

async function jpg(svg) {
  const buf = await sharp(Buffer.from(svg)).resize({ width: 1920 }).jpeg({ quality: 88 }).toBuffer();
  return "image/jpeg;base64," + buf.toString("base64");
}

function file(name) {
  return path.join(ASSETS, name);
}

// Icons on a 100 x 100 grid, drawn in ink c with accent a.
const ICON = {
  camera: (c, a) => `<rect x="14" y="30" width="72" height="50" rx="10" fill="none" stroke="${c}" stroke-width="7"/><rect x="34" y="20" width="22" height="12" rx="4" fill="${c}"/><circle cx="50" cy="55" r="13" fill="none" stroke="${c}" stroke-width="7"/><circle cx="74" cy="42" r="4" fill="${a}"/>`,
  shield: (c, a) => `<path d="M50,8 L86,22 C86,56 72,80 50,92 C28,80 14,56 14,22 Z" fill="none" stroke="${c}" stroke-width="7" stroke-linejoin="round"/><line x1="37" y1="39" x2="63" y2="65" stroke="${a}" stroke-width="9" stroke-linecap="round"/><line x1="63" y1="39" x2="37" y2="65" stroke="${a}" stroke-width="9" stroke-linecap="round"/>`,
  wand: (c, a) => `<line x1="20" y1="84" x2="62" y2="40" stroke="${c}" stroke-width="9" stroke-linecap="round"/><circle cx="70" cy="31" r="13" fill="${a}"/><path d="M84,10 l3,8 8,3 -8,3 -3,8 -3,-8 -8,-3 8,-3z" fill="${c}"/>`,
  drop: (c, a) => `<path d="M50,10 C66,34 78,48 78,62 A28,28 0 0,1 22,62 C22,48 34,34 50,10 Z" fill="none" stroke="${c}" stroke-width="7"/><path d="M38,64 A12,12 0 0,0 50,76" fill="none" stroke="${a}" stroke-width="7" stroke-linecap="round"/>`,
  wave: (c, a) => `<path d="M10,62 C24,28 38,28 50,50 S76,74 90,38" fill="none" stroke="${c}" stroke-width="8" stroke-linecap="round"/><circle cx="10" cy="62" r="7" fill="${a}"/>`,
  target: (c, a) => `<circle cx="50" cy="50" r="38" fill="none" stroke="${c}" stroke-width="7"/><circle cx="50" cy="50" r="21" fill="none" stroke="${c}" stroke-width="7"/><circle cx="50" cy="50" r="7" fill="${a}"/>`,
  sparkle: (c, a) => `<path d="M50,6 C54,36 64,46 94,50 C64,54 54,64 50,94 C46,64 36,54 6,50 C36,46 46,36 50,6 Z" fill="${c}"/><circle cx="50" cy="50" r="7" fill="${a}"/>`,
  table: (c, a) => `<rect x="14" y="18" width="72" height="64" rx="8" fill="none" stroke="${c}" stroke-width="7"/><line x1="14" y1="38" x2="86" y2="38" stroke="${c}" stroke-width="7"/><line x1="40" y1="38" x2="40" y2="82" stroke="${c}" stroke-width="5"/><line x1="14" y1="60" x2="86" y2="60" stroke="${c}" stroke-width="5"/><rect x="46" y="44" width="34" height="10" rx="3" fill="${a}"/>`,
  split: (c, a) => `<rect x="8" y="34" width="62" height="32" rx="7" fill="${c}"/><rect x="76" y="34" width="16" height="32" rx="7" fill="${a}"/>`,
  folds: (c, a) => [0, 1, 2, 3, 4].map((i) => `<rect x="${8 + i * 17.5}" y="28" width="14" height="44" rx="4" fill="${i === 2 ? a : c}"/>`).join(""),
  network: (c, a) => {
    const L = [[18, [26, 50, 74]], [50, [18, 38, 62, 82]], [82, [38, 62]]];
    let s = "";
    for (let l = 0; l < 2; l++) for (const y1 of L[l][1]) for (const y2 of L[l + 1][1]) s += `<line x1="${L[l][0]}" y1="${y1}" x2="${L[l + 1][0]}" y2="${y2}" stroke="${c}" stroke-width="3" opacity="0.6"/>`;
    for (const [x, ys] of L) for (const y of ys) s += `<circle cx="${x}" cy="${y}" r="8" fill="${x === 82 ? a : c}"/>`;
    return s;
  },
  lock: (c, a) => `<rect x="20" y="44" width="60" height="44" rx="8" fill="${c}"/><path d="M32,44 L32,32 A18,18 0 0,1 68,32 L68,44" fill="none" stroke="${c}" stroke-width="8"/><circle cx="50" cy="64" r="7" fill="${a}"/>`,
  clock: (c, a) => `<circle cx="50" cy="50" r="38" fill="none" stroke="${c}" stroke-width="7"/><line x1="50" y1="50" x2="50" y2="26" stroke="${c}" stroke-width="7" stroke-linecap="round"/><line x1="50" y1="50" x2="68" y2="60" stroke="${a}" stroke-width="7" stroke-linecap="round"/>`,
  gap: (c, a) => `<circle cx="14" cy="64" r="7" fill="${c}"/><circle cx="30" cy="52" r="7" fill="${c}"/><circle cx="72" cy="40" r="7" fill="${c}"/><circle cx="88" cy="30" r="7" fill="${c}"/><path d="M36,50 L66,42" stroke="${a}" stroke-width="5" stroke-dasharray="6 5" stroke-linecap="round"/>`,
  compass: (c, a) => `<circle cx="50" cy="50" r="38" fill="none" stroke="${c}" stroke-width="7"/><path d="M50,18 L60,50 L50,82 L40,50 Z" fill="${c}"/><path d="M50,18 L60,50 L40,50 Z" fill="${a}"/>`,
  repo: (c, a) => `<path d="M20,14 L64,14 L82,32 L82,86 L20,86 Z" fill="none" stroke="${c}" stroke-width="7" stroke-linejoin="round"/><path d="M64,14 L64,32 L82,32" fill="none" stroke="${c}" stroke-width="6"/><rect x="32" y="46" width="38" height="8" rx="3" fill="${a}"/><rect x="32" y="62" width="28" height="8" rx="3" fill="${c}"/>`,
};

function iconSvg(name, c, a) {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">${ICON[name](c, a)}</svg>`;
}

const iconCache = {};
async function iconPng(name, c = "#130F3A", a = "#B8336A") {
  const key = name + c + a;
  if (!iconCache[key]) iconCache[key] = await png(iconSvg(name, c, a), 256);
  return iconCache[key];
}

// A real path, scaled into a box, glowing.
function pathSvg(points, { color = "#FFC857", reverse = false, size = 300, width = 9 } = {}) {
  let p = points.slice();
  if (reverse) p = p.reverse();
  const xs = p.map((q) => q[0]), ys = p.map((q) => q[1]);
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const box = size * 0.72, off = size * 0.14;
  const k = Math.min(box / (x1 - x0 || 1), box / (y1 - y0 || 1));
  const ox = off + (box - (x1 - x0) * k) / 2, oy = off + (box - (y1 - y0) * k) / 2;
  const m = p.map(([x, y]) => [ox + (x - x0) * k, oy + (y - y0) * k]);
  const d = m.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
  const [sx, sy] = m[0], [ex, ey] = m[m.length - 1];
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${size} ${size}">
    <defs><filter id="b" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="${width * 0.9}"/></filter></defs>
    <path d="${d}" fill="none" stroke="${color}" stroke-width="${width * 2.6}" stroke-linecap="round" stroke-linejoin="round" opacity="0.35" filter="url(#b)"/>
    <path d="${d}" fill="none" stroke="${color}" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="${d}" fill="none" stroke="#FFFFFF" stroke-width="${width * 0.32}" stroke-linecap="round" stroke-linejoin="round" opacity="0.8"/>
    <circle cx="${sx}" cy="${sy}" r="${width * 0.95}" fill="#7BE0AD"/>
    <circle cx="${ex}" cy="${ey}" r="${width * 1.15}" fill="#FF9F43"/>
  </svg>`;
}

// ------------------------------------------------------------- layouts --

async function layouts() {
  const bg = {
    title: { data: await jpg(nf.sceneTitle()) },
    a: { data: await jpg(nf.sceneContent(0)) },
    b: { data: await jpg(nf.sceneContent(1)) },
    finale: { data: await jpg(nf.sceneFinale()) },
  };
  const ph = (name, type, o, extra = {}) => ({
    placeholder: { options: { name, type, margin: 0, ...o, ...extra }, text: "" },
  });
  const kicker = (o) => ph("kicker", "body", { h: 0.35, fontSize: 13, bold: true,
    charSpacing: 4, color: R.gold, valign: "middle", ...o });
  pres.defineSlideMaster({
    title: "Title", background: bg.title,
    objects: [
      kicker({ x: 0.8, y: 1.75, w: 6 }),
      ph("title", "title", { x: 0.8, y: 2.1, w: 6.2, h: 1.25, fontSize: 64, bold: true,
        color: R.ink, valign: "middle" }),
      ph("subtitle", "body", { x: 0.8, y: 3.5, w: 5.9, h: 1.3, fontSize: 20,
        color: R.lilac, valign: "top" }),
      ph("names", "body", { x: 0.8, y: 5.05, w: 6, h: 0.45, fontSize: 16, bold: true,
        color: R.ink, valign: "middle" }),
    ],
  });
  for (const [title, background] of [["Content A", bg.a], ["Content B", bg.b]]) {
    pres.defineSlideMaster({
      title, background,
      objects: [
        kicker({ x: 0.7, y: 0.38, w: 11.93, align: "center" }),
        ph("title", "title", { x: 0.7, y: 0.74, w: 11.93, h: 0.8, fontSize: 34, bold: true,
          color: R.ink, align: "center", valign: "middle" }),
      ],
      slideNumber: { x: 12.45, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: R.muted, align: "right" },
    });
  }
  pres.defineSlideMaster({
    title: "Finale", background: bg.finale,
    objects: [
      kicker({ x: 0.7, y: 0.5, w: 7 }),
      ph("title", "title", { x: 0.7, y: 0.86, w: 7.4, h: 0.95, fontSize: 46, bold: true,
        color: R.ink, valign: "middle" }),
    ],
  });
}

// ------------------------------------------------------------- helpers --

let ORNAMENT;
function text(slide, value, o) {
  slide.addText(value, { isTextBox: true, margin: 0, color: R.ink, fontSize: 14, ...o });
}

function panel(slide, x, y, w, h, name, o = {}) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, {
    x, y, w, h, rectRadius: 0.12,
    fill: { color: R.card, transparency: o.transparency ?? 18 },
    line: { color: o.line || R.lilac, width: o.lineWidth || 0.75, transparency: o.lineT ?? 55 },
    objectName: name,
  });
}

// A picture in a thin gold frame, on a card the colour of its background.
function framed(slide, opts, name, alt) {
  const pad = 0.05;
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, {
    x: opts.x - pad, y: opts.y - pad, w: opts.w + 2 * pad, h: opts.h + 2 * pad, rectRadius: 0.08,
    fill: { color: "130F3A" }, line: { color: R.gold, width: 1.5 }, objectName: name + " frame",
  });
  slide.addImage({ ...opts, altText: alt, objectName: name });
}

async function medallion(slide, icon, x, y, d, label, fill = R.gold) {
  slide.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill },
    line: { color: "FFFFFF", width: 1, transparency: 70 }, objectName: label + " medallion" });
  const p = d * 0.22;
  slide.addImage({ data: await iconPng(icon), x: x + p, y: y + p, w: d - 2 * p, h: d - 2 * p,
    altText: label, objectName: label + " icon" });
}

function content(section, variant, kicker, title) {
  const s = pres.addSlide({ masterName: variant ? "Content B" : "Content A", sectionTitle: section });
  s.addText(kicker, { placeholder: "kicker" });
  s.addText(title, { placeholder: "title" });
  const half = (kicker.length * 0.118 + 0.1) / 2;
  [6.665 - half - 0.42, 6.665 + half + 0.14].forEach((x, i) => {
    s.addImage({ data: ORNAMENT, x, y: 0.415, w: 0.28, h: 0.28, altText: "",
      objectName: "Ornament " + (i + 1) });
  });
  return s;
}

function arrow(slide, x, y, w, name) {
  slide.addShape(pres.shapes.RIGHT_ARROW, { x, y, w, h: 0.26, fill: { color: R.amber },
    line: { type: "none" }, objectName: name });
}

// --------------------------------------------------------------- slides --

async function s1() {
  pres.addSection({ title: "Hook" });
  const s = pres.addSlide({ masterName: "Title", sectionTitle: "Hook" });
  s.addText("EECE5644 · MACHINE LEARNING", { placeholder: "kicker" });
  s.addText("Magic Wand", { placeholder: "title" });
  s.addText([
    { text: "Recognize wand gestures from a camera and trigger an action, like the wands at Universal.",
      options: { breakLine: true } },
    { text: "The wand: a ping-pong ball on a stick.", options: { italic: true, fontSize: 16, color: R.muted } },
  ], { placeholder: "subtitle" });
  s.addText("Vamshi · Yuqi · Xiaowen · Mrunal", { placeholder: "names" });
  framed(s, { path: file("hero.gif"), x: 7.35, y: 0.55, w: 5.0, h: 3.75 }, "Hero animation",
    "A real alohomora from the test set, drawn in real time; the MLP names it with 99.98% confidence");
  s.addNotes(
    "[0:30] We built a system that recognizes wand gestures from a webcam and " +
    "triggers an action, like the interactive wands at Universal. Our wand is a " +
    "ping-pong ball on a stick. The animation is a real alohomora from our test " +
    "set, replayed at its real speed; our MLP names it with 99.98% confidence.",
  );
}

async function s2() {
  pres.addSection({ title: "Problem" });
  const s = content("Problem", 0, "I · THE GOAL", "Seven spells, and everything else");
  const w = 1.38, gap = 0.14, x0 = 0.7 + (11.93 - (8 * w + 7 * gap)) / 2, y = 1.95;
  const tiles = SPELLS.map((sp) => [sp, PATHS[sp], false]).concat([["not a spell", PATHS.revelio, true]]);
  for (let i = 0; i < tiles.length; i++) {
    const [name, pts, back] = tiles[i];
    const x = x0 + i * (w + gap);
    panel(s, x, y, w, w, name + " tile", back ? { line: R.pink, lineT: 20 } : {});
    s.addImage({ data: await png(pathSvg(pts, { color: back ? "#FF6B9A" : "#FFC857", reverse: back }), 400),
      x: x + 0.05, y: y + 0.05, w: w - 0.1, h: w - 0.1,
      altText: back ? "A revelio drawn backward: not a spell" : "The typical recorded path of " + name,
      objectName: name + " path" });
    text(s, name, { x: x - 0.1, y: y + w + 0.1, w: w + 0.2, h: 0.35, fontSize: 14, italic: true,
      align: "center", color: back ? R.pink : R.lilac, fontFace: "Georgia", objectName: name + " name" });
  }
  const cards = [
    ["camera", "Real time, from a webcam", "Each gesture is named the moment it ends"],
    ["shield", "Ignore what is not a spell", "Any other motion should do nothing"],
  ];
  for (let i = 0; i < 2; i++) {
    const x = 0.7 + i * 6.1, cy = 4.35;
    panel(s, x, cy, 5.83, 1.45, cards[i][1] + " card");
    await medallion(s, cards[i][0], x + 0.3, cy + 0.27, 0.9, cards[i][1], i ? R.pink : R.gold);
    text(s, cards[i][1], { x: x + 1.45, y: cy + 0.3, w: 4.2, h: 0.45, fontSize: 21, bold: true,
      fontFace: "Georgia", objectName: cards[i][1] + " heading" });
    text(s, cards[i][2], { x: x + 1.45, y: cy + 0.8, w: 4.2, h: 0.4, fontSize: 15, color: R.muted,
      objectName: cards[i][1] + " text" });
  }
  s.addNotes(
    "[0:45] The task is real-time gesture classification from a webcam. There " +
    "are seven spells: alohomora, aparecum, expelliarmus, herbivicus, reparo, " +
    "revelio and silencio. Each tile is the most typical recorded path of that " +
    "spell, from the green start to the orange end. Just as important: the system " +
    "should ignore motions that are not spells, like the last tile, a revelio " +
    "drawn backward.",
  );
}

async function s3() {
  pres.addSection({ title: "Method" });
  const s = content("Method", 1, "II · THE PIPELINE", "From camera to spell, live");
  framed(s, { path: file("pipeline.gif"), x: 0.62, y: 1.85, w: 12.09, h: 4.03 }, "Pipeline animation",
    "The six stages of the pipeline running on one real gesture: camera, vision, motion detection, normalization, classifier, action");
  text(s, "One real alohomora replayed through the shared library's own code, then scored by our MLP",
    { x: 0.7, y: 6.12, w: 11.93, h: 0.4, fontSize: 14, italic: true, color: R.lilac, align: "center",
      objectName: "Pipeline caption" });
  s.addNotes(
    "[1:00] This is the architecture of section 2.1, running on one real gesture. " +
    "Vision finds the ball with an OpenCV color filter; this session kept hues " +
    "around 146 degrees, a green ball. Motion detection watches the tip's speed: " +
    "a gesture starts above the start threshold and ends when the speed stays " +
    "below the end threshold. Then normalization gives 190 numbers, the classifier " +
    "gives a spell and a confidence, and the action triggers only above the " +
    "threshold. The same library runs in training and in the live app.",
  );
}

async function s4() {
  const s = content("Method", 0, "III · FEATURES", "Turning a gesture into 190 numbers");
  framed(s, { path: file("normalize.gif"), x: 0.62, y: 1.85, w: 7.5, h: 3.88 }, "Normalization animation",
    "A real alohomora with a 219 ms tracking gap: recorded, resampled to 64 points, shifted, turned into 63 steps and 190 numbers");
  const chips = [["64", "points, equal in time"], ["63 × 3", "dx, dy, magnitude"], ["+ 1", "duration"]];
  const cx = 8.55;
  panel(s, cx, 1.85, 4.08, 1.55, "Formula card");
  for (let i = 0; i < 3; i++) {
    const x = cx + 0.2 + i * 1.3;
    text(s, chips[i][0], { x, y: 1.98, w: 1.2, h: 0.6, fontSize: 22, bold: true, color: R.gold,
      align: "center", fontFace: "Georgia", objectName: "Chip " + (i + 1) });
    text(s, chips[i][1], { x, y: 2.6, w: 1.2, h: 0.6, fontSize: 12, color: R.muted, align: "center",
      objectName: "Chip " + (i + 1) + " label" });
  }
  const rows = [
    ["clock", "Any frame rate", "16 to 32 fps all give 64 points"],
    ["gap", "Dropped frames filled", "here the ball was lost for 219 ms"],
    ["compass", "Keeps direction and speed", "so a backward spell looks different"],
  ];
  for (let i = 0; i < rows.length; i++) {
    const y = 3.62 + i * 0.72;
    await medallion(s, rows[i][0], cx, y, 0.58, rows[i][1], R.teal);
    text(s, rows[i][1], { x: cx + 0.75, y: y - 0.02, w: 3.4, h: 0.32, fontSize: 16, bold: true,
      objectName: rows[i][1] });
    text(s, rows[i][2], { x: cx + 0.75, y: y + 0.3, w: 3.4, h: 0.3, fontSize: 12, color: R.muted,
      objectName: rows[i][1] + " detail" });
  }
  s.addNotes(
    "[1:15] This is the core pattern-recognition idea. We resample every gesture " +
    "to 64 points equally spaced in time, shift it to start at the origin, and " +
    "describe each of the 63 steps by dx, dy and its magnitude; plus the duration, " +
    "that is 190 numbers. dx and dy are the direction, the magnitude is the speed. " +
    "It is robust to the frame rate and to dropped frames (this recording lost the " +
    "ball for 219 ms), and it keeps the speed profile and the direction.",
  );
}

async function s5() {
  pres.addSection({ title: "Data" });
  const s = content("Data", 1, "IV · DATA", "We recorded our own spells");
  framed(s, { path: path.join(__dirname, "screens", "ui-browse.jpg"), x: 0.62, y: 1.85, w: 6.6, h: 4.125 },
    "Collection app screenshot", "The Browse page of our data collection app with 1,863 real recordings");
  text(s, "Our collection app: one contributor's recordings, with per-spell progress", {
    x: 0.62, y: 6.07, w: 6.6, h: 0.35, fontSize: 12, italic: true, color: R.lilac, align: "center",
    objectName: "Screenshot caption" });
  const x = 7.65;
  text(s, DATA.gestures.toLocaleString("en-US"), { x, y: 1.75, w: 2.6, h: 0.8, fontSize: 48, bold: true,
    color: R.gold, fontFace: "Georgia", objectName: "Gesture count" });
  text(s, "accepted gestures,\nfrom 4 contributors", { x: x + 2.65, y: 1.88, w: 2.4, h: 0.6, fontSize: 14,
    color: R.muted, objectName: "Gesture count label" });
  const people = [["Mrunal", "Mrunal"], ["vamship", "Vamshi"], ["Yuqi Yan", "Yuqi"], ["wen", "Xiaowen"]];
  const most = Math.max(...Object.values(DATA.authors));
  people.forEach(([key, name], i) => {
    const y = 2.75 + i * 0.42;
    const n = DATA.authors[key];
    text(s, name, { x, y, w: 1.0, h: 0.3, fontSize: 13, objectName: name + " name" });
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x + 1.05, y: y + 0.05, w: 3.0 * n / most, h: 0.22,
      rectRadius: 0.06, fill: { color: [R.gold, R.teal, R.pink, R.lilac][i] }, line: { type: "none" },
      objectName: name + " bar" });
    text(s, n.toLocaleString("en-US"), { x: x + 4.15, y, w: 0.85, h: 0.3, fontSize: 13, color: R.muted,
      objectName: name + " count" });
  });
  const sy = 4.6;
  text(s, "Split once, stratified by spell", { x, y: sy, w: 5, h: 0.3, fontSize: 13, color: R.muted,
    objectName: "Split label" });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: sy + 0.38, w: 4.0, h: 0.5, rectRadius: 0.08,
    fill: { color: R.gold }, line: { type: "none" }, objectName: "Train bar" });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x + 4.05, y: sy + 0.38, w: 0.95, h: 0.5, rectRadius: 0.08,
    fill: { color: R.teal }, line: { type: "none" }, objectName: "Test bar" });
  text(s, "5,680 train", { x: x + 0.15, y: sy + 0.38, w: 3.7, h: 0.5, fontSize: 15, bold: true,
    color: R.card, valign: "middle", objectName: "Train label" });
  text(s, "1,421 test", { x: x + 4.05, y: sy + 0.95, w: 0.95, h: 0.3, fontSize: 12, bold: true,
    color: R.teal, align: "center", objectName: "Test label" });
  const tags = ["Rapid capture and review", "Calibrated every session", "Datasets shared through git"];
  s.addText(tags.map((t, k) => ({ text: t, options: { bullet: true, breakLine: k < tags.length - 1 } })), {
    isTextBox: true, x, y: 5.5, w: 5, h: 0.95, fontSize: 13, color: R.ink, margin: 0, paraSpaceAfter: 3,
    valign: "top", objectName: "Tags" });
  s.addNotes(
    "[1:00] There is no public dataset for this, so we built a local web app for " +
    "rapid capture and review. Four of us recorded, each into our own dataset, " +
    "shared through git. Every session is calibrated, and its settings are " +
    "recorded with it. In total 7,101 accepted gestures: 5,680 for training and " +
    "1,421 held out for the test.",
  );
}

async function s6() {
  const s = content("Method", 0, "V · METHOD", "A fair test, planned in advance");
  const steps = [
    ["table", "Consolidate", "7,101 gestures\ninto one parquet table"],
    ["split", "Split 80 / 20", "stratified, with a\nfixed seed (7536)"],
    ["folds", "Explore", "5-fold CV, coarse 27\nthen fine 48, by log loss"],
    ["network", "Train", "1 hidden layer of 128;\nearly stop on a 10% set"],
    ["target", "Test once", "1,421 spells and\n1,421 backward spells"],
  ];
  const d = 1.15, col = 11.93 / 5;
  for (let i = 0; i < steps.length; i++) {
    const cx = 0.7 + col * i + col / 2;
    await medallion(s, steps[i][0], cx - d / 2, 2.0, d, steps[i][1], i === 4 ? R.teal : R.gold);
    text(s, steps[i][1], { x: cx - col / 2 + 0.05, y: 3.3, w: col - 0.1, h: 0.42, fontSize: 19, bold: true,
      align: "center", fontFace: "Georgia", objectName: steps[i][1] + " label" });
    text(s, steps[i][2], { x: cx - col / 2 + 0.05, y: 3.75, w: col - 0.1, h: 0.7, fontSize: 13,
      align: "center", color: R.muted, objectName: steps[i][1] + " detail" });
    if (i < steps.length - 1) arrow(s, cx + d / 2 + 0.15, 2.0 + d / 2 - 0.13, col - d - 0.3, "Arrow " + (i + 1));
  }
  // The test set stays locked from the split to the final step.
  const lx = 0.7 + col * 1.5, rx = 0.7 + col * 4.5;
  panel(s, lx, 4.75, rx - lx, 0.62, "Locked test set", { line: R.teal, lineT: 10 });
  s.addImage({ data: await iconPng("lock", "#3FD1C7", "#130F3A"), x: lx + 0.18, y: 4.83, w: 0.45, h: 0.45,
    altText: "Lock", objectName: "Lock icon" });
  text(s, "Test set locked away until the final step", { x: lx + 0.8, y: 4.75, w: rx - lx - 1, h: 0.62,
    fontSize: 16, bold: true, color: R.teal, valign: "middle", objectName: "Lock text" });
  text(s, "The seed and the selection protocol were written down before the test, so nothing leaks", {
    x: 0.7, y: 5.75, w: 11.93, h: 0.4, fontSize: 14, italic: true, color: R.lilac, align: "center",
    objectName: "Protocol note" });
  s.addNotes(
    "[1:30] This is the training flow of architecture section 2.3. We consolidate " +
    "every dataset into one parquet table, split it 80/20 with a fixed seed, and " +
    "lock the test set away. The exploration runs 5-fold cross-validation on the " +
    "training set: a coarse search of 27 candidates, then a fine search of 48, " +
    "ranked by log loss. The winner is an MLP with one hidden layer of 128 units; " +
    "it stops early on a 10% stopping set taken from the training set. Only then " +
    "is the test set read, once. The seed and the protocol were written down " +
    "before the test, which rules out leakage.",
  );
}

async function s7() {
  pres.addSection({ title: "Results" });
  const s = content("Results", 1, "VI · RESULTS", "99.44% on gestures it never saw");
  framed(s, { path: file("confusion.png"), x: 0.75, y: 1.95, w: 4.3, h: 3.9 }, "Confusion matrix",
    "Confusion matrix of the MLP on 1,421 test spells: 8 mistakes");
  text(s, "8 mistakes in 1,421 · 6 involve alohomora or reparo", { x: 0.62, y: 6.0, w: 4.6, h: 0.35,
    fontSize: 13, italic: true, color: R.lilac, align: "center", objectName: "Confusion caption" });
  const stats = [["99.44%", "accuracy"], ["0.994", "macro F1"], ["0.0177", "log loss"],
    ["0.9999", "label AUC"], ["0.01 ms", "per gesture"]];
  const tw = 1.3, tg = 0.13, tx = 5.55;
  stats.forEach(([v, l], i) => {
    const x = tx + i * (tw + tg);
    panel(s, x, 1.85, tw, 1.2, l + " tile");
    text(s, v, { x, y: 1.97, w: tw, h: 0.55, fontSize: 20, bold: true,
      color: i === 0 ? R.gold : R.ink, align: "center", fontFace: "Georgia", objectName: l + " value" });
    text(s, l, { x, y: 2.55, w: tw, h: 0.35, fontSize: 12, color: R.muted, align: "center",
      objectName: l + " label" });
  });
  s.addImage({ path: file("effect.png"), x: 5.55, y: 3.3, w: 7.1, h: 2.97, altText:
    "Mean cross-validation log loss of every searched candidate against learning rate and hidden units",
    objectName: "Effect of hyperparameters" });
  s.addNotes(
    "[1:30] On the held-out test set the MLP reaches 99.44% accuracy, macro F1 " +
    "0.994, log loss 0.0177 and a mean label AUC of 0.9999, in about 0.01 ms per " +
    "gesture. It makes 8 mistakes in 1,421; six involve alohomora or reparo. On " +
    "the right, every candidate of the search: the learning rate matters most, " +
    "and the chosen setting is the star.",
  );
}

async function s8() {
  const s = content("Results", 0, "VII · REJECTION", "Knowing when it is not a spell");
  text(s, "There is no 'not a spell' class: a low confidence is the signal to do nothing", {
    x: 0.7, y: 1.68, w: 11.93, h: 0.36, fontSize: 15, color: R.lilac, align: "center",
    objectName: "Rejection idea" });
  // A real gesture, and the same gesture backward.
  const hero = DATA.hero;
  const pairs = [
    [false, "alohomora", (hero.confidence * 100).toFixed(2) + "%", R.gold],
    [true, hero.backwardLabel + "?", (hero.backwardConfidence * 100).toFixed(1) + "%", R.pink],
  ];
  for (let i = 0; i < 2; i++) {
    const [back, label, conf, color] = pairs[i];
    const y = 2.25 + i * 2.0;
    panel(s, 0.7, y, 3.4, 1.8, (back ? "Backward" : "Forward") + " card",
      back ? { line: R.pink, lineT: 20 } : {});
    s.addImage({ data: await png(pathSvg(PATHS.hero, { color: back ? "#FF6B9A" : "#FFC857", reverse: back }), 400),
      x: 0.78, y: y + 0.1, w: 1.6, h: 1.6, altText: back ? "The same alohomora drawn backward" : "A real alohomora",
      objectName: (back ? "Backward" : "Forward") + " path" });
    text(s, back ? "same path, backward" : "a real alohomora", { x: 2.4, y: y + 0.22, w: 1.65, h: 0.5,
      fontSize: 12, color: R.muted, objectName: (back ? "Backward" : "Forward") + " note" });
    text(s, label, { x: 2.4, y: y + 0.68, w: 1.65, h: 0.4, fontSize: 17, bold: true, color,
      fontFace: "Georgia", objectName: (back ? "Backward" : "Forward") + " label" });
    text(s, conf, { x: 2.4, y: y + 1.08, w: 1.65, h: 0.45, fontSize: 22, bold: true, color,
      objectName: (back ? "Backward" : "Forward") + " confidence" });
  }
  // Rates against the threshold, from the training report.
  const series = [
    ["recognition_rate", "Spells recognized", H.accent1],
    ["backward_false_trigger_rate", "Backward spells that trigger", H.accent3],
    ["misrecognition_rate", "Wrong spell", H.accent5],
  ];
  const labels = DATA.rates.recognition_rate.map((r) => r[0].toFixed(2));
  s.addChart(pres.charts.LINE, series.map(([key, name]) => ({
    name, labels, values: DATA.rates[key].map((r) => r[1]),
  })), {
    x: 4.35, y: 2.55, w: 4.75, h: 3.55, chartColors: series.map((q) => q[2]), lineSize: 3, lineDataSymbol: "none",
    catAxisLabelFrequency: 20, catAxisLabelColor: H.lt2, catAxisLabelFontSize: 11, catAxisLabelFontFace: "+mn-lt",
    catAxisTitle: "confidence threshold", showCatAxisTitle: true, catAxisTitleColor: H.lt2, catAxisTitleFontSize: 11,
    valAxisMinVal: 0, valAxisMaxVal: 1, valAxisMajorUnit: 0.25, valAxisLabelFormatCode: "0%",
    valAxisLabelColor: H.lt2, valAxisLabelFontSize: 11, valAxisLabelFontFace: "+mn-lt",
    valGridLine: { color: "2E2766", size: 1 }, catGridLine: { style: "none" },
    showLegend: true, legendPos: "b", legendColor: H.lt1, legendFontSize: 11, legendFontFace: "+mn-lt",
    showTitle: false, objectName: "Rates against threshold",
    altText: "Share of spells recognized, backward spells that trigger and wrong spells, against the confidence threshold",
  });
  const at9 = DATA.rates.backward_false_trigger_rate.find((r) => Math.abs(r[0] - 0.9) < 1e-9)[1];
  text(s, `At a threshold of 0.9, ${(at9 * 100).toFixed(0)}% of backward spells still fire`, {
    x: 4.35, y: 2.2, w: 4.75, h: 0.32, fontSize: 13, bold: true, color: R.pink, align: "center",
    objectName: "Callout text" });
  framed(s, { path: file("roc.png"), x: 9.35, y: 2.2, w: 3.3, h: 2.92 }, "ROC curve",
    "Rejection ROC: random forest AUC 0.99, MLP AUC 0.90");
  text(s, "Of our four models, the random forest rejects best", { x: 9.3, y: 5.2, w: 3.4, h: 0.55, fontSize: 12.5,
    italic: true, color: R.teal, align: "center", objectName: "Forest note" });
  text(s, "Raise the threshold: fewer false triggers, slightly fewer spells.   Next: a 'none' label from recorded non-spells.", {
    x: 0.7, y: 6.3, w: 11.93, h: 0.36, fontSize: 13.5, color: R.ink, align: "center", objectName: "Trade-off" });
  s.addNotes(
    "[1:00] The classifier has no 'not a spell' class, so a low confidence is the " +
    "rejection signal. Our test for this is backward spells: this real alohomora, " +
    "drawn backward, is called revelio with 97.5% confidence. The rejection AUC " +
    "is 0.90, but at a threshold of 0.9 about 54% of backward spells still " +
    "trigger. Raising the threshold gives fewer false triggers and slightly fewer " +
    "recognized spells. Of the four model families we compared, the random forest " +
    "rejects best, with an AUC of 0.99. Follow-up: a 'none' label trained on " +
    "recorded non-spell gestures.",
  );
}

async function s9() {
  pres.addSection({ title: "Demo" });
  const s = pres.addSlide({ masterName: "Finale", sectionTitle: "Demo" });
  s.addText("VIII · LIVE", { placeholder: "kicker" });
  s.addText("Live demo", { placeholder: "title" });
  const stages = [["wand", "Wand shop"], ["drop", "Color attunement"], ["wave", "Motion bonding"],
    ["target", "Practice"], ["sparkle", "Casting"]];
  const d = 0.95, step = 1.5;
  s.addShape(pres.shapes.LINE, { x: 0.7 + d / 2, y: 2.55, w: step * 4, h: 0,
    line: { color: R.gold, width: 2, dashType: "dash" }, objectName: "Journey line" });
  for (let i = 0; i < stages.length; i++) {
    const x = 0.7 + i * step;
    await medallion(s, stages[i][0], x, 2.55 - d / 2, d, stages[i][1], i === 4 ? R.teal : R.gold);
    text(s, stages[i][1], { x: x - 0.3, y: 3.15, w: d + 0.6, h: 0.55, fontSize: 13, bold: true,
      align: "center", objectName: stages[i][1] + " label" });
  }
  const cards = [
    ["Limitations", [
      "A random split is optimistic for a person the model has not seen",
      "Non-spells are tested only with backward spells",
      "Lighting and camera differences are absorbed by calibration",
    ]],
    ["Engineering", [
      "One mono-repo and one shared library: training and the live app run the same code",
      "Four model families compared; the MLP runs live",
    ]],
  ];
  for (let i = 0; i < 2; i++) {
    const x = 0.7 + i * 3.8, y = 4.05, w = 3.6;
    panel(s, x, y, w, 2.6, cards[i][0] + " card", { transparency: 10 });
    text(s, cards[i][0], { x: x + 0.25, y: y + 0.18, w: w - 0.5, h: 0.4, fontSize: 18, bold: true,
      color: i ? R.teal : R.gold, fontFace: "Georgia", objectName: cards[i][0] + " heading" });
    s.addText(cards[i][1].map((t, k) => ({ text: t, options: { bullet: true,
      breakLine: k < cards[i][1].length - 1 } })), {
      isTextBox: true, x: x + 0.25, y: y + 0.65, w: w - 0.45, h: 1.85, fontSize: 13, color: R.ink,
      paraSpaceAfter: 6, valign: "top", margin: 0, objectName: cards[i][0] + " list" });
  }
  s.addNotes(
    "[1:15] Live demo. The live app tells calibration as a wizard's induction: " +
    "choose a wand in the wand shop, attune its color, bond with its motion, " +
    "practice, then cast. Limitations: the random split is optimistic for users " +
    "the model has not seen; non-spells are only tested with backward spells; " +
    "lighting and camera variation are absorbed by calibration. Engineering: a " +
    "mono-repo with a shared library, so training and live inference run the " +
    "same code. (Backup if the demo fails: the animations on slides 1 and 3.)",
  );
}

(async () => {
  ORNAMENT = await png(iconSvg("sparkle", "#FFC857", "#FF9F43"), 128);
  await layouts();
  for (const f of [s1, s2, s3, s4, s5, s6, s7, s8, s9]) await f();
  await pres.writeFile({ fileName: OUT });
  if (SKILL) {
    const { applyTheme } = require(path.join(SKILL, "scripts", "apply_theme.js"));
    await applyTheme(OUT, THEME);
  }
  console.log("wrote", OUT);
})();
