import { fade, filter, gain, noise, pan, recording, sample, tau } from './sound/graph.js'
import { lastTram, arrangeTram } from './sound/last-tram.js'
import { score as themeScore, radlice, silver } from './sound/theme.js'
import { turntable } from './sound/turntable.js'

// Blue Hour on Kampa — an original 32-bar instrumental for the dashboard radio.
// Each line gives the harmony and guitar melody in [eighth, MIDI pitch, length].
// The middle eight opens into F major. The return answers the first phrase and
// the last two bars turn back into the opening D minor ninth.
const blueHour = [
  ['Dm9',   [1,69,1], [2,72,1], [3,76,1], [4,74,3]],
  ['G13',   [0,71,2], [3,69,1], [4,67,1], [6,64,2]],
  ['Cmaj9', [1,67,3], [4,71,1], [5,74,2]],
  ['A7b9',  [0,73,3], [4,70,1], [5,67,1], [7,64,1]],
  ['Dm9',   [0,65,2], [3,69,1], [4,72,1], [5,74,3]],
  ['Gm9',   [1,70,2], [3,69,1], [4,67,3]],
  ['Em7b5', [0,64,2], [2,67,1], [3,70,4]],
  ['A7b9',  [1,69,3], [6,73,1], [7,76,1]],

  ['Bbmaj9',[0,77,4], [5,76,1], [6,74,2]],
  ['Am9',   [0,72,3], [4,71,1], [5,69,2]],
  ['Gm9',   [1,70,1], [2,74,1], [3,77,2], [6,74,1]],
  ['C13',   [0,76,5]],
  ['Fmaj9', [2,69,1], [3,72,1], [4,76,1], [5,79,3]],
  ['Bbmaj9',[0,77,3], [4,74,2], [7,72,1]],
  ['Em7b5', [0,70,3], [3,67,2], [6,64,1]],
  ['A7b9',  [0,61,2], [3,64,1], [4,67,2]],

  ['Dm9',   [1,69,1], [2,72,1], [3,76,1], [4,74,2], [7,69,1]],
  ['G13',   [0,71,3], [4,67,1], [5,64,1], [7,62,1]],
  ['Cmaj9', [0,64,2], [3,67,1], [4,71,3]],
  ['A7b9',  [0,70,2], [3,69,2], [6,64,1]],
  ['Dm9',   [1,65,1], [2,69,1], [3,72,2], [6,76,2]],
  ['Gm9',   [0,74,2], [2,70,2], [5,69,1], [6,67,1]],
  ['Em7b5', [0,64,1], [1,67,2], [4,70,2], [6,74,2]],
  ['A7b9',  [0,73,4], [5,76,1], [7,79,1]],

  ['Bbmaj9',[0,77,3], [4,74,2], [7,70,1]],
  ['Am9',   [0,72,3], [5,71,1], [6,69,1]],
  ['Gm9',   [0,70,1], [1,74,2], [4,77,1], [5,74,2]],
  ['Fmaj9', [0,76,4], [5,72,2]],
  ['Em7b5', [0,70,3], [3,67,1], [4,64,2]],
  ['A7b9',  [1,61,1], [2,64,2], [5,67,1], [6,70,1]],
  ['Dm6',   [0,69,3], [3,65,1], [4,62,4]],
  ['A7b9',  [4,64,1], [5,67,1], [7,73,1]],
]

// Bass root, fifth and a close four-note voicing for the electric piano.
const chords = {
  Dm9:    [38,45, 53,57,60,64],
  G13:    [43,38, 53,57,59,64],
  Cmaj9:  [36,43, 52,55,59,62],
  A7b9:   [33,40, 55,58,61,64],
  Gm9:    [43,38, 53,58,62,69],
  Em7b5:  [40,46, 55,58,62,64],
  Bbmaj9: [34,41, 53,57,60,62],
  Am9:    [33,40, 52,55,59,60],
  C13:    [36,43, 52,58,62,69],
  Fmaj9:  [41,36, 52,55,57,60],
  Dm6:    [38,45, 53,57,59,64],
  Am6:    [33,40, 52,57,60,66],
  D13:    [38,45, 54,60,64,71],
  Gmaj9:  [31,38, 54,57,59,62],
  Bm7b5:  [35,41, 53,57,59,62],
  E7b9:   [40,35, 53,56,59,62],
  B7b9:   [35,42, 51,57,60,66],
  Em9:    [40,35, 55,59,62,66],
  A13:    [33,40, 55,61,66,71],
}

const playlist = [
  { id: 'blue-hour', title: 'Blue Hour on Kampa', bpm: 96, score: blueHour },
  { id: 'last-tram', title: 'Last Tram Home', bpm: 108, score: lastTram },
  { ...silver, level: 1.94 },
  { ...radlice, level: 1.91 }
]

export const radioTracks = playlist.map(({ id, title, bpm, score, duration }) => ({
  id, title, duration: duration ?? score.length * 240 / bpm
}))
const starts = [0]
for (const track of radioTracks) starts.push(starts.at(-1) + track.duration)
const cycle = starts.pop()

function locate(seconds, solo) {
  if (solo != null) return { index: solo, elapsed: seconds }
  const head = seconds % cycle
  let index = 0
  while (index + 1 < starts.length && head >= starts[index+1]) index++
  return { index, elapsed: head - starts[index] }
}

const barSeconds = song => song.bpm ? 240 / song.bpm : song.duration

// Short, reusable instrument samples with attacks and overtones modelled
// separately. The score is scheduled a bar at a time on the audio thread.
const instruments = recording(ctx => {
  const rnd = noise(132)
  const { exp, sin, tanh, min } = Math
  function voice(root, duration, sound) {
    const fundamental = tau * 440 * 2 ** ((root - 69) / 12)
    let last = 0
    const buffer = sample(ctx, duration, t => {
      const previous = last
      last = rnd()
      return min(1, t * 560, (duration - t) * 55) * sound(t, fundamental * t, last, previous)
    })
    return { buffer, root }
  }
  return {
    piano: voice(60, 2.45, (t, p, n) => {
      const mallet = sin(3.008 * p) * .79 * exp(-6 * t)
      const tine = sin(p + mallet) + .17 * sin(2.003 * p) + .09 * sin(7.02 * p) * exp(-9 * t)
      return (tine + .16 * sin(.997 * p) + .07 * n * exp(-98 * t))
        * (.76 + .07 * sin(tau * 4.5 * t)) * exp(-1.6 * t)
    }),
    guitar: voice(69, 2.5, (t, p, n) => {
      const phase = p + .16 * sin(30 * t) * min(1, 4 * t) - .26 * exp(-26 * t)
      const string = .69 * sin(phase) + .34 * sin(2.001 * phase) + .24 * sin(3.003 * phase) * exp(-3 * t)
      const pick = .14 * sin(4.012 * phase) * exp(-12 * t) + n * .12 * exp(-72 * t)
      const shimmer = .11 * sin(5.019 * phase) * exp(-4.3 * t)
      return tanh(string + pick + shimmer) * exp(-1.36 * t)
    }),
    vibes: voice(76, 2.41, (t, p, n) => {
      const metal = .83 * sin(p) + .26 * sin(4.01 * p) * exp(-13 * t)
      const mallet = (.084 * sin(10.03 * p) + .14 * n) * exp(-56 * t)
      return (metal + mallet) * (.93 + .14 * sin(t * 34)) * exp(-1.19 * t)
    }),
    bass: voice(38, 1.48, (t, p, n) => {
      const body = .68 * sin(p) + .33 * sin(2 * p) + .22 * sin(3 * p) * exp(-3 * t)
      return body * exp(-1.96 * t) + .06 * n * exp(-80 * t)
    }),
    kick: voice(0, .45, t => sin(tau * 58 * t + 10 * (1 - exp(-50 * t))) * exp(-15 * t)),
    brush: voice(0, .36, (t, p, n, last) =>
      .19 * sin(tau * 196 * t) * exp(-32 * t) + (n + last) * .52 * exp(-15 * t)),
    rim: voice(0, .19, (t, p, n) =>
      (sin(tau * 724 * t) + .68 * sin(tau * 1252 * t) + .33 * n) * exp(-77 * t)),
    hat: voice(0, .19, (t, p, n, last) => (n - last) * .56 * exp(-36 * t)),
    shake: voice(0, .108, (t, p, n, last) => (n - last) * .61 * sin(29 * t) ** 2),
  }
})

function arrangeBlue(kit, play, i, melody, chord, nextRoot) {
  const [root, fifth, ...voicing] = chord
  const turn = i % 8 === 7
  const bridge = i % 16 >= 8
  const rhythm = bridge ? [0, 3.5, 6] : i % 2 ? [0, 5] : [0, 3, 6]
  for (const slot of rhythm) {
    voicing.forEach((note, j) => play(kit.piano, slot + j * .018,
      slot ? .18 : .246, note, slot ? 1.67 : 2.94, 'piano'))
  }
  for (const [slot, pitch, length] of melody) {
    play(kit.guitar, slot, length === 1 ? .35 : .46, pitch, length, 'lead')
    if (bridge && length >= 3) play(kit.vibes, slot + .05, .122, pitch + 12, length, 'piano')
  }
  play(kit.bass, 0, .59, root, 2.65)
  if (!turn) play(kit.bass, 3, .31, root + 12)
  play(kit.bass, 4, .45, fifth, 2.25)
  if (i % 2) play(kit.bass, 7, .35, nextRoot - 1)
  play(kit.kick, 0, .52)
  if (!turn) play(kit.kick, i % 2 ? 3 : 4, .33)
  play(kit.brush, 2, .28, 0, 1, 'drums')
  play(kit.brush, 6, .35, 0, 1, 'drums')
  if (bridge) play(kit.brush, 3.5, .105, -.6, 1, 'drums')
  if (turn) play(kit.brush, 6.5, .15, .55, 1, 'drums')
  for (let k = 0; k < (turn ? 6 : 8); k++) {
    play(kit.hat, k, k % 2 ? .155 : .091, ((k + i) % 5 - 2) * .32, 1, 'drums')
  }
}

export function createRadio(ctx, output, { track } = {}) {
  const solo = track == null ? null : playlist.findIndex(song => song.id === track)
  if (solo === -1) throw new RangeError('Unknown Valka Radio track')
  const kit = instruments(ctx)
  const sources = new Map()
  const master = gain(ctx, output)
  const band = filter(ctx, null, 'highpass', 38, -2)
  const speaker = filter(ctx, band, 'lowpass', 6170, -3)
  speaker.connect(master)
  for (const [seconds, amount, side] of [[.055,.15,-.52], [.117,.094,.54], [.247,.066,.13]]) {
    const delay = ctx.createDelay(.3)
    delay.delayTime.value = seconds
    speaker.connect(delay).connect(gain(ctx, pan(ctx, master, side), amount))
  }
  const voices = {
    center: band, piano: pan(ctx, band, -.31), lead: pan(ctx, band, .24), drums: pan(ctx, band, -.15)
  }
  const dashboard = { master, voices, level: .08 }
  let player, bus = dashboard
  const find = t => locate(t, solo)

  function remember(source, end) {
    sources.set(source, end)
    source.onended = () => {
      source.disconnect()
      sources.delete(source)
    }
  }

  function bar(index, i, start, now) {
    const { score, bpm } = playlist[index]
    const [chord, ...melody] = score[i]
    const eighth = 30 / bpm
    // Match the quieter guitar session to the other three records.
    const trim = bus === player && index === 0 ? 1.1 : 1
    function play(voice, slot, strength, pitch = voice.root, length = 1, target = 'center') {
      // Loose swing on the guitar tune. The second song uses straight
      // eighths. Give each player a slightly different attack and velocity.
      const touch = Math.sin(i * 19.5 + slot * 5.18 + pitch * .78)
      const swing = index === 0 && Math.floor(slot) % 2 ? .024 : 0
      const t = start + slot * eighth + swing + .004 * (1 + touch)
      const end = t + length * eighth
      const rate = 2 ** ((pitch - voice.root) / 12)
      const on = Math.max(now, t)
      const offset = (on - t) * rate
      if (on >= end || offset >= voice.buffer.duration) return
      const source = ctx.createBufferSource()
      source.buffer = voice.buffer
      source.playbackRate.value = rate
      const env = gain(ctx, bus.voices[target], strength * (1 + touch * .072) * trim)
      env.gain.setTargetAtTime(0, Math.max(on, end - .05), .022)
      source.connect(env)
      remember(source, end + .08)
      source.start(on, offset)
      source.stop(end + .08)
    }
    const nextRoot = chords[score[(i + 1) % score.length][0]][0]
    const arrange = index === 0 ? arrangeBlue : arrangeTram
    arrange(kit, play, i, melody, chords[chord], nextRoot)
  }

  let playing = false, started = 0, saved = 0, cursor = -1, waiting
  const position = t => saved + (playing && !waiting ? Math.max(0, t - started) : 0)
  function selection(t = ctx.currentTime) {
    const { index, elapsed } = find(position(t))
    const song = radioTracks[index]
    return elapsed < song.duration ? { ...song, elapsed, fraction: elapsed / song.duration } : null
  }
  const now = t => playing ? selection(t) : null

  function release(t) {
    for (const [source, end] of sources) if (end > t) source.stop(t)
    sources.clear()
  }

  function next(t = ctx.currentTime) {
    if (solo != null) return selection(t)
    const index = (find(position(t)).index + 1) % playlist.length
    saved = starts[index]
    waiting = null
    cursor = -1
    started = Math.max(t + .037, bus.freeAt ?? 0)
    if (playing) {
      fade(bus.master.gain, 0, t, .03)
      release(t + .031)
      fade(bus.master.gain, bus.level, started, .067)
      update(true, t)
    }
    return selection(t)
  }

  function update(enabled, t = ctx.currentTime) {
    if (enabled !== playing) {
      saved = position(t)
      playing = enabled
      cursor = -1
      if (playing) {
        // A fast double click can reopen the same output during its fade.
        // Wait for old notes to stop so the new attack never doubles them.
        started = Math.max(t, bus.freeAt ?? 0)
        fade(bus.master.gain, bus.level, started, .082)
      } else {
        const tail = bus === dashboard ? .082 : .03
        fade(bus.master.gain, 0, t, tail)
        bus.freeAt = t + tail + .001
        release(bus.freeAt)
      }
    }
    if (!playing) return
    if (waiting) {
      if (!waiting.buffer && !waiting.failed) return
      waiting = null
      started = Math.max(t, started)
    }
    t = Math.max(started, t)
    const head = position(t)
    if (cursor < head) {
      const { index, elapsed } = find(head)
      cursor = head - elapsed % barSeconds(playlist[index])
    }
    // The menu can afford a longer lead for decoding the next record.
    const lead = bus === dashboard ? 1.25 : 4
    while (cursor < head + lead) {
      const { index, elapsed } = find(cursor + 1e-6)
      const song = playlist[index]
      const seconds = barSeconds(song)
      const i = Math.floor(elapsed / seconds)
      const start = t + cursor - head
      if (song.duration) {
        if (i > 0) break
        const recording = themeScore(ctx, song.id)
        if (!recording.buffer) {
          // A manual skip can outrun the asynchronous decoder. Hold the
          // playhead so the opening isn't lost. Failed decodes are skipped.
          if (cursor <= head && solo == null) {
            if (recording.failed) next(t)
            else {
              waiting = recording
              saved = cursor = starts[index]
            }
          }
          break
        }
        const source = ctx.createBufferSource()
        source.buffer = recording.buffer
        source.connect(bus.records ?? gain(ctx, band, song.level))
        remember(source, start + seconds)
        source.start(Math.max(t, start), Math.max(0, t - start))
        source.stop(start + seconds)
      } else {
        if (i >= song.score.length) break
        bar(index, i, start, t)
      }
      cursor += seconds
    }
  }

  // One transport and one set of scheduled notes. Rebuild at the same
  // sample offsets when the record player takes over from the dashboard.
  function listen(output, t, fresh) {
    if (!!output === (bus !== dashboard)) return
    update(false, t)
    if (!output) {
      bus = dashboard
      return
    }
    if (fresh) {
      saved = solo == null ? starts[find(saved).index] : 0
      waiting = null
    }
    bus = player ??= turntable(ctx, output)
    player.reset(t)
    update(true, t)
  }

  function listening(t, volume) {
    if (bus === dashboard) return null
    update(true, t)
    return player.meters(selection(t), t, volume)
  }

  function stop() {
    for (const source of sources.keys()) source.stop()
    sources.clear()
    playing = false
    master.disconnect()
    player?.master.disconnect()
  }
  return { update, now, selection, next, listen, listening, stop }
}
