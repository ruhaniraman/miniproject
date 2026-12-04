// Sound cues. The player is moving and can't watch the screen (CLAUDE.md, "Audio cues").
// Browsers only allow sound after a click or key press, so unlockAudio() runs in the Start handler.
let ctx: AudioContext | null = null

export function unlockAudio() {
  if (!ctx) ctx = new AudioContext()
  if (ctx.state === 'suspended') void ctx.resume()
  // Speech also needs a user gesture in some browsers: speak an empty line now.
  if ('speechSynthesis' in window) speechSynthesis.speak(new SpeechSynthesisUtterance(''))
}

export function beep(freq = 660, seconds = 0.15, volume = 0.25) {
  if (!ctx) return
  const osc = ctx.createOscillator(), gain = ctx.createGain()
  osc.frequency.value = freq
  osc.type = 'square'
  gain.gain.setValueAtTime(volume, ctx.currentTime)
  gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + seconds)
  osc.connect(gain).connect(ctx.destination)
  osc.start()
  osc.stop(ctx.currentTime + seconds)
}

export function say(text: string) {
  if (!('speechSynthesis' in window)) return
  speechSynthesis.cancel()
  const u = new SpeechSynthesisUtterance(text)
  u.rate = 1.15
  u.lang = 'en-GB'
  speechSynthesis.speak(u)
}
