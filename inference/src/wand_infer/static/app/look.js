// How sigils and results look. Plain functions, no page code, so they can
// be checked on their own.

const PAD = 14;
const SIZE = 100;

export function sigilPath(points) {
  if (!points || points.length < 2) return "";
  const span = SIZE - 2 * PAD;
  return points
    .map(([x, y], index) => {
      const px = (PAD + x * span).toFixed(1);
      const py = (PAD + y * span).toFixed(1);
      return `${index === 0 ? "M" : "L"}${px} ${py}`;
    })
    .join(" ");
}


const COPPER = [184, 115, 51];
const BRIGHT_GOLD = [255, 224, 138];

// How a result looks, from its place `position` between the threshold (0)
// and 1 (1): the size and the glow grow with it and the color moves from
// copper to bright gold.
export function resultLook(position) {
  const p = Math.min(1, Math.max(0, position));
  const mix = COPPER.map((c, i) =>
    Math.round(c + (BRIGHT_GOLD[i] - c) * p),
  );
  return {
    scale: 0.8 + 0.6 * p,
    glow: 0.3 + 0.7 * p,
    color: `rgb(${mix.join(", ")})`,
  };
}
