// Vite supplies plain strings in the portable edition. Unpack the embedded
// bytes directly instead of making the URL parser walk several megabytes of
// music on a keypress. A normal build and the native module tests use URLs.
const files = import.meta.env?.PROD
  ? import.meta.glob('./*.mp3', { base: '../assets', eager: true, import: 'default', query: '?url' })
  : null

export function clip(filename) {
  const source = files?.['./' + filename]
  const contexts = new WeakMap()
  let packed

  function prepare() {
    if (!source?.startsWith('data:') || packed) return
    const text = source.slice(source.indexOf(',') + 1)
    if (Uint8Array.fromBase64) packed = Uint8Array.fromBase64(text)
    else {
      const raw = atob(text)
      packed = new Uint8Array(raw.length)
      for (let i = 0; i < raw.length; i++) packed[i] = raw.charCodeAt(i)
    }
  }

  async function load(ctx) {
    prepare()
    if (packed) {
      // decodeAudioData takes ownership. An additional offline render can
      // unpack its own bytes without retaining a second copy in the game.
      const bytes = packed.buffer
      packed = null
      return ctx.decodeAudioData(bytes)
    }
    const response = await fetch(source || new URL('../assets/' + filename, import.meta.url))
    if (!response.ok) throw new Error('Could not load ' + filename)
    return ctx.decodeAudioData(await response.arrayBuffer())
  }

  function get(ctx) {
    let state = contexts.get(ctx)
    if (!state) {
      state = { buffer: null, failed: false }
      contexts.set(ctx, state)
      state.ready = load(ctx)
        .then(buffer => { state.buffer = buffer })
        .catch(() => { state.failed = true }) // Procedural sounds can still play.
    }
    return state
  }
  return { prepare, get }
}
