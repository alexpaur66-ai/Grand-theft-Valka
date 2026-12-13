import { gain } from './graph.js'
import { project } from './projector.js'

// Two studio recordings, four edits. The title returns to its opening
// chord every 24 bars. The epilogue uses the closing twelve bars only.
// Regenerate them with scripts/silver-score.py and scripts/radlice-score.py.
export const silver = { id: 'silver', title: 'Silver on the Vltava', duration: 124 }
export const radlice = { id: 'radlice', title: 'Radlice Redline', duration: 98 }
export const edits = {
  title:    { start: 0, duration: 48, loop: true },
  epilogue: { start: 96, duration: 28, loop: false },
  silver:   { start: 0, duration: silver.duration, loop: false },
  radlice:  { start: 0, duration: radlice.duration, loop: false }
}

// Unpack the embedded opening music during startup to keep URL parsing off
// the first keypress. Delay the fourth song until the radio approaches it.
// No playback or network request takes place during this preparation.
function clip(locator) {
  let asset
  const contexts = new WeakMap()
  function prepare() {
    if (asset) return
    const url = locator()
    asset = url.protocol === 'data:' && Uint8Array.fromBase64
      ? Uint8Array.fromBase64(url.href.slice(url.href.indexOf(',') + 1))
      : url
  }
  async function load(ctx) {
    prepare()
    // The decoder takes ownership. Retain the compressed original if
    // another context is requested to record a video or test the score.
    const bytes = asset instanceof Uint8Array ? asset.slice().buffer : await (await fetch(asset)).arrayBuffer()
    return ctx.decodeAudioData(bytes)
  }
  function get(ctx) {
    let state = contexts.get(ctx)
    if (!state) {
      state = { buffer: null, failed: false }
      contexts.set(ctx, state)
      state.ready = load(ctx)
        .then(buffer => { state.buffer = buffer })
        .catch(() => { state.failed = true }) // The two synthesized tracks still work.
    }
    return state
  }
  return { prepare, get }
}

const orchestra = clip(() => new URL('../assets/silver-on-the-vltava.mp3', import.meta.url))
const band = clip(() => new URL('../assets/radlice-redline.mp3', import.meta.url))

export const prepareScore = orchestra.prepare
export const score = (ctx, edit) => edit === radlice.id ? band.get(ctx) : orchestra.get(ctx)

export function playEdit(ctx, output, edit, buffer, t, offset = 0) {
  const { start, duration, loop } = edits[edit]
  const source = ctx.createBufferSource()
  source.buffer = buffer
  source.connect(output)
  if (loop) {
    source.loop = true
    source.loopStart = start
    source.loopEnd = start + duration
    source.start(t, start)
  } else source.start(t, start + offset, duration - offset)
  return source
}

export function createTheme(ctx, output, effects = output) {
  let current = null
  function set(mode, seconds, t) {
    if ((current?.mode ?? null) === mode) return
    current?.stopProjector?.(t, seconds)
    if (current?.source) {
      const { source, envelope, start } = current
      const end = t + Math.max(.012, seconds)
      const level = envelope.gain
      // Reconstruct an interrupted attack, or anchor the steady level
      // here. Otherwise a future ramp can start at the initial attack.
      level.cancelScheduledValues(t)
      if (t < start + .096) level.linearRampToValueAtTime(.842 * (t - start) / .096, t)
      else level.setValueAtTime(.842, t)
      level.linearRampToValueAtTime(0, end)
      source.stop(end + .005)
    }
    current = null
    if (!mode) return
    const state = score(ctx)
    const request = { mode }
    current = request
    if (mode === 'epilogue') request.stopProjector = project(ctx, effects, t)
    function start() {
      // Input can select a route before the first decode has finished.
      // In that case the retired request must never start playing.
      if (request !== current || !state.buffer) return
      const on = Math.max(t, ctx.currentTime)
      const offset = mode === 'epilogue' ? on - t : 0
      if (offset >= edits[mode].duration) return
      const envelope = gain(ctx, output)
      envelope.gain.setValueAtTime(0, on)
      envelope.gain.linearRampToValueAtTime(.842, on + .096)
      const source = playEdit(ctx, envelope, mode, state.buffer, on, offset)
      Object.assign(request, { source, envelope, start: on })
      source.onended = () => {
        source.disconnect()
        envelope.disconnect()
        request.source = null
      }
    }
    if (state.buffer) start()
    else state.ready.then(start)
  }
  return { set, active: () => !!current }
}
