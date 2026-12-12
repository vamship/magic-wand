// The drawings of the effects: plain canvas calls, no page code.

export const DURATION_MS = 2000;

// Each drawing takes the context, the size, how far along the effect is
// (0 to 1) and its color. Pure drawing, so it can be checked on its own.
export const DRAWINGS = {
  sparkle(context, width, height, progress, color, seeds) {
    const fade = 1 - progress;
    const reach = Math.min(width, height) * 0.5;
    context.fillStyle = color;
    seeds.forEach(([angle, speed, size]) => {
      const distance = reach * speed * Math.sqrt(progress);
      const x = width / 2 + Math.cos(angle) * distance;
      const y = height / 2 + Math.sin(angle) * distance;
      context.globalAlpha = fade;
      context.beginPath();
      context.arc(x, y, size * (1 - 0.6 * progress), 0, 2 * Math.PI);
      context.fill();
    });
    context.globalAlpha = 1;
  },
  flash(context, width, height, progress, color) {
    const rise = progress / 0.15;
    const strength = progress < 0.15 ? rise : 1 - (progress - 0.15) / 0.85;
    context.globalAlpha = 0.55 * Math.max(0, strength);
    context.fillStyle = color;
    context.fillRect(0, 0, width, height);
    context.globalAlpha = 1;
  },
  ripple(context, width, height, progress, color) {
    const reach = Math.hypot(width, height) / 2;
    context.strokeStyle = color;
    context.lineWidth = 4;
    for (let ring = 0; ring < 3; ring++) {
      const local = progress * 1.4 - ring * 0.2;
      if (local <= 0 || local >= 1) continue;
      context.globalAlpha = 1 - local;
      context.beginPath();
      context.arc(width / 2, height / 2, reach * local, 0, 2 * Math.PI);
      context.stroke();
    }
    context.globalAlpha = 1;
  },
};

export function makeSeeds(count = 60, random = Math.random) {
  return Array.from({ length: count }, () => [
    random() * 2 * Math.PI,
    0.3 + random() * 0.7,
    2 + random() * 4,
  ]);
}

// The guide line in pixels, from the reading's line in view fractions.
export function lineInPixels(line, width, height) {
  return {
    x0: line.x0 * width,
    y0: line.y0 * height,
    x1: line.x1 * width,
    y1: line.y1 * height,
  };
}
