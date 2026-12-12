// The glowing trail of the wand's tip. Points are added while the reading
// says the wand is moving. When it says idle, the whole line fades out over
// FADE_MS and is then dropped. Positions are in view coordinates.

export const FADE_MS = 1500;
const MAX_POINTS = 600;

export function emptyTrail() {
  return { points: [], idleSince: null };
}

// Returns the trail after one reading at time `now` (milliseconds).
export function updateTrail(trail, reading, now) {
  if (!reading || !reading.found) return startFade(trail, now);
  if (reading.moving) {
    const points = [...trail.points, { x: reading.x, y: reading.y }];
    return { points: points.slice(-MAX_POINTS), idleSince: null };
  }
  return startFade(trail, now);
}

function startFade(trail, now) {
  if (trail.points.length === 0) return trail;
  return { ...trail, idleSince: trail.idleSince ?? now };
}

// How visible the trail is, from 1 (just stopped or moving) to 0 (gone).
export function trailOpacity(trail, now) {
  if (trail.idleSince === null) return 1;
  return Math.max(0, 1 - (now - trail.idleSince) / FADE_MS);
}

export function pruneTrail(trail, now) {
  return trailOpacity(trail, now) <= 0 ? emptyTrail() : trail;
}

export function drawTrail(context, width, height, trail, now) {
  context.clearRect(0, 0, width, height);
  const opacity = trailOpacity(trail, now);
  const points = trail.points;
  if (opacity <= 0 || points.length < 2) return;
  context.lineCap = "round";
  context.lineJoin = "round";
  for (const [lineWidth, color] of [
    [14, `rgba(212, 169, 79, ${0.18 * opacity})`],
    [7, `rgba(255, 224, 138, ${0.45 * opacity})`],
    [3, `rgba(255, 251, 230, ${0.95 * opacity})`],
  ]) {
    context.lineWidth = lineWidth;
    context.strokeStyle = color;
    context.beginPath();
    points.forEach((point, index) => {
      const x = point.x * width;
      const y = point.y * height;
      if (index === 0) context.moveTo(x, y);
      else context.lineTo(x, y);
    });
    context.stroke();
  }
}
