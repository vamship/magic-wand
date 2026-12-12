// Pages ask for a sound by name; the sound player (see the effects task)
// listens for this event. Without a listener nothing happens.

export function playSound(name) {
  window.dispatchEvent(new CustomEvent("wand-sound", { detail: { name } }));
}
