// The sounds, made with the Web Audio interface from short synthesized
// presets, so the application needs no sound files. Every preset ends by
// itself in under three seconds.

export const PRESETS = ["chime", "shimmer", "whoosh", "bell", "spark"];

// Each preset is a list of tones: when it starts (seconds), its frequency,
// how long it lasts, its volume and its wave. `sweep` ends the tone at
// another frequency. `noise` makes filtered noise instead of a tone.
export const RECIPES = {
  chime: [
    { at: 0, hz: 659, length: 0.9, gain: 0.25, wave: "sine" },
    { at: 0.18, hz: 988, length: 1.4, gain: 0.25, wave: "sine" },
  ],
  shimmer: [
    { at: 0, hz: 1200, sweep: 2400, length: 1.2, gain: 0.08, wave: "sine" },
    { at: 0.1, hz: 1568, length: 1.0, gain: 0.12, wave: "triangle" },
    { at: 0.3, hz: 2093, length: 1.2, gain: 0.1, wave: "triangle" },
    { at: 0.5, hz: 1760, length: 1.4, gain: 0.08, wave: "sine" },
  ],
  whoosh: [
    { at: 0, noise: true, hz: 400, sweep: 3000, length: 0.9, gain: 0.3 },
  ],
  bell: [
    { at: 0, hz: 220, length: 2.6, gain: 0.35, wave: "sine" },
    { at: 0, hz: 440, length: 1.8, gain: 0.15, wave: "sine" },
    { at: 0, hz: 665, length: 1.2, gain: 0.08, wave: "sine" },
  ],
  spark: [{ at: 0, hz: 2600, length: 0.07, gain: 0.12, wave: "square" }],
};

export function recipeLength(name) {
  return Math.max(...RECIPES[name].map((tone) => tone.at + tone.length));
}

export function createPlayer(AudioContextClass = globalThis.AudioContext) {
  let context = null;
  let muted = false;
  let onRefused = () => {};

  function ensure() {
    if (!context) context = new AudioContextClass();
    return context;
  }

  function schedule(audio, tone) {
    const start = audio.currentTime + tone.at;
    const end = start + tone.length;
    const gain = audio.createGain();
    gain.gain.setValueAtTime(0.0001, start);
    gain.gain.exponentialRampToValueAtTime(tone.gain, start + 0.01);
    gain.gain.exponentialRampToValueAtTime(0.0001, end);
    gain.connect(audio.destination);
    let source;
    if (tone.noise) {
      const frames = Math.ceil(audio.sampleRate * tone.length);
      const buffer = audio.createBuffer(1, frames, audio.sampleRate);
      const data = buffer.getChannelData(0);
      for (let i = 0; i < frames; i++) data[i] = Math.random() * 2 - 1;
      source = audio.createBufferSource();
      source.buffer = buffer;
      const filter = audio.createBiquadFilter();
      filter.type = "bandpass";
      filter.Q.value = 1.5;
      filter.frequency.setValueAtTime(tone.hz, start);
      filter.frequency.exponentialRampToValueAtTime(tone.sweep, end);
      source.connect(filter);
      filter.connect(gain);
    } else {
      source = audio.createOscillator();
      source.type = tone.wave;
      source.frequency.setValueAtTime(tone.hz, start);
      if (tone.sweep) {
        source.frequency.exponentialRampToValueAtTime(tone.sweep, end);
      }
      source.connect(gain);
    }
    source.start(start);
    source.stop(end + 0.05);
  }

  return {
    setMuted(value) {
      muted = value;
    },
    onRefused(callback) {
      onRefused = callback;
    },
    // Plays a preset by name. Nothing plays when muted or when `name` is
    // empty. If the browser keeps the sound locked, `onRefused` is called.
    async play(name) {
      if (muted || !name || !RECIPES[name]) return false;
      try {
        const audio = ensure();
        if (audio.state === "suspended") await audio.resume();
        if (audio.state !== "running") throw new Error("locked");
        RECIPES[name].forEach((tone) => schedule(audio, tone));
        return true;
      } catch (error) {
        onRefused();
        return false;
      }
    },
    // Called from a click: lets the browser start the sound.
    async unlock() {
      try {
        const audio = ensure();
        await audio.resume();
        return audio.state === "running";
      } catch (error) {
        return false;
      }
    },
  };
}

export const player = createPlayer();
