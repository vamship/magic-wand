// The glowing trail of the wand's tip. Points are added to the current
// stroke while the reading says the wand is moving. When it says idle, the
// stroke starts to fade out over FADE_MS, and it is dropped when it is gone.
// A fading stroke is left alone: moving the wand again starts a new stroke
// and does not bring the fading one back. Positions are in view coordinates.

export const FADE_MS = 1500;
const MAX_POINTS = 600;

export function emptyTrail() {
  return { current: [], fading: [] };
}

// Returns the trail after one reading at time `now` (milliseconds).
export function updateTrail(trail, reading, now) {
  if (reading && reading.found && reading.moving) {
    const current = [...trail.current, { x: reading.x, y: reading.y }];
    return { ...trail, current: current.slice(-MAX_POINTS) };
  }
  return endStroke(trail, now);
}

// The current stroke, if there is one, starts to fade.
function endStroke(trail, now) {
  if (trail.current.length === 0) return trail;
  return {
    current: [],
    fading: [...trail.fading, { points: trail.current, since: now }],
  };
}

// How visible a fading stroke is, from 1 (just stopped) to 0 (gone).
export function strokeOpacity(stroke, now) {
  return Math.max(0, 1 - (now - stroke.since) / FADE_MS);
}

export function pruneTrail(trail, now) {
  const fading = trail.fading.filter((s) => strokeOpacity(s, now) > 0);
  return fading.length === trail.fading.length ? trail : { ...trail, fading };
}

export function drawTrail(context, width, height, trail, now) {
  context.clearRect(0, 0, width, height);
  for (const stroke of trail.fading) {
    const opacity = strokeOpacity(stroke, now);
    drawStroke(context, width, height, stroke.points, opacity);
  }
  drawStroke(context, width, height, trail.current, 1);
}

function drawStroke(context, width, height, points, opacity) {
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
