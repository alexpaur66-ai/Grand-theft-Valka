// Blue Hour on Kampa — an original 32-bar instrumental for the dashboard radio.
// Each line gives the harmony and guitar melody in [eighth, MIDI pitch, length].
// The middle eight opens into F major. The return answers the first phrase and
// the last two bars turn back into the opening D minor ninth.
const score = [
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
}

const eighth = 30 / 96
const barLength = 8 * eighth

// Synthesize one reusable sample per instrument. The pitched samples use a
// slightly detuned overtone series so their attacks settle into softer tails.
function instruments(ctx) {
  const hz = 16000
  const { exp, sin, PI } = Math
  function sample(root, duration, sound, noisy = true) {
    const buffer = ctx.createBuffer(1, Math.ceil(hz * duration), hz)
    const data = buffer.getChannelData(0)
    const scale = 2 * PI * 440 * 2 ** ((root - 69) / 12)
    let noise = 0
    for (let i = 0; i < data.length; i++) {
      const t = i / hz
      const previous = noise
      noise = noisy ? Math.random() * 2 - 1 : 0
      const window = Math.min(1, t * 560, (duration - t) * 55)
      data[i] = window * sound(t, scale * t, noise, previous)
    }
    return { buffer, root }
  }
  return {
    piano: sample(60, 1.8, (t, p) => {
      const mallet = sin(3.008 * p) * .79 * exp(-6 * t)
      const tine = sin(p + mallet) + .17 * sin(2.003 * p) + .09 * sin(7.02 * p) * exp(-9 * t)
      return tine * (.78 + .06 * sin(PI * 9 * t)) * exp(-1.6 * t)
    }, false),
    guitar: sample(69, 2.5, (t, p, n) => {
      const phase = p + .16 * sin(30 * t) * Math.min(1, 4 * t) - .26 * exp(-26 * t)
      const string = .69 * sin(phase) + .29 * sin(2.001 * phase) + .18 * sin(3.003 * phase) * exp(-3 * t)
      const pick = .14 * sin(4.012 * phase) * exp(-12 * t) + n * .12 * exp(-72 * t)
      return (string + pick) * exp(-1.53 * t)
    }),
    bass: sample(38, 1.32, (t, p, n) => {
      const body = .68 * sin(p) + .33 * sin(2 * p) + .22 * sin(3 * p) * exp(-3 * t)
      return body * exp(-2.01 * t) + .06 * n * exp(-80 * t)
    }),
    kick: sample(0, .45, t => sin(2 * PI * 58 * t + 10 * (1 - exp(-50 * t))) * exp(-15 * t), false),
    brush: sample(0, .36, (t, p, n, last) =>
      .19 * sin(2 * PI * 196 * t) * exp(-32 * t) + (n + last) * .52 * exp(-15 * t)),
    hat: sample(0, .19, (t, p, n, last) => (n - last) * .56 * exp(-36 * t)),
  }
}

export function createRadio(ctx, output) {
  const kit = instruments(ctx)
  const sources = new Set()
  const master = ctx.createGain()
  master.gain.value = 0
  master.connect(output)

  const speaker = ctx.createBiquadFilter()
  speaker.type = 'lowpass'
  speaker.frequency.value = 5500
  speaker.Q.value = -3
  speaker.connect(master)
  for (const [seconds, amount, pan] of [[.055,.15,-.45], [.117,.09,.43], [.247,.065,.13]]) {
    const delay = ctx.createDelay(.3)
    const gain = ctx.createGain()
    const stereo = ctx.createStereoPanner()
    delay.delayTime.value = seconds
    gain.gain.value = amount
    stereo.pan.value = pan
    speaker.connect(delay).connect(gain).connect(stereo).connect(master)
  }
  const piano = ctx.createStereoPanner()
  const lead = ctx.createStereoPanner()
  piano.pan.value = -.2
  lead.pan.value = .18
  piano.connect(speaker)
  lead.connect(speaker)

  function bar(index, start) {
    const [chord, ...melody] = score[index]
    const [root, fifth, ...voicing] = chords[chord]
    const nextRoot = chords[score[(index + 1) % score.length][0]][0]
    const turn = index % 8 === 7
    const bridge = index % 16 >= 8
    function play(voice, slot, strength, pitch = voice.root, length = 1, target = speaker) {
      const t = start + slot * eighth + (Math.floor(slot) % 2 ? .024 : 0)
      const end = t + length * eighth
      const source = ctx.createBufferSource()
      const gain = ctx.createGain()
      source.buffer = voice.buffer
      source.playbackRate.value = 2 ** ((pitch - voice.root) / 12)
      gain.gain.setValueAtTime(strength, t)
      gain.gain.setTargetAtTime(0, end - .05, .025)
      source.connect(gain).connect(target)
      sources.add(source)
      source.onended = () => sources.delete(source)
      source.start(t)
      source.stop(end + .08)
    }
    // Light swing on the offbeats. Roll the keys by a few milliseconds.
    const rhythm = bridge ? [0, 3.5, 6] : index % 2 ? [0, 5] : [0, 3, 6]
    for (const slot of rhythm) {
      voicing.forEach((note, i) =>
        play(kit.piano, slot + i * .018, slot ? .18 : .255, note, slot ? 1.67 : 2.94, piano))
    }
    for (const [slot, pitch, length] of melody) {
      play(kit.guitar, slot, length === 1 ? .35 : .46, pitch, length, lead)
    }
    play(kit.bass, 0, .59, root, 2.65)
    if (!turn) play(kit.bass, 3, .31, root + 12)
    play(kit.bass, 4, .45, fifth, 2.25)
    if (index % 2) play(kit.bass, 7, .35, nextRoot - 1)
    play(kit.kick, 0, .52)
    if (!turn) play(kit.kick, index % 2 ? 3 : 4, .33)
    play(kit.brush, 2, .28)
    play(kit.brush, 6, .35)
    if (bridge) play(kit.brush, 3.5, .105, -.6)
    if (turn) play(kit.brush, 6.5, .15, .55)
    for (let i = 0; i < (turn ? 6 : 8); i++) {
      play(kit.hat, i, i % 2 ? .155 : .091, ((i + index) % 5 - 2) * .32)
    }
  }

  let playing = false, barIndex = 0, next = 0
  function update(enabled, t) {
    if (enabled !== playing) {
      playing = enabled
      master.gain.cancelScheduledValues(t)
      master.gain.setTargetAtTime(playing ? .08 : 0, t, .018)
      if (!playing) master.gain.setValueAtTime(0, t + .12)
    }
    if (!playing) return
    // Schedule by audio time, independent of display FPS. A long pause or
    // leaving the vehicle resumes on a downbeat instead of replaying a backlog.
    next = Math.max(next, t, ctx.currentTime)
    while (next < t + 1.25) {
      bar(barIndex, next)
      barIndex = (barIndex + 1) % score.length
      next += barLength
    }
  }

  function stop() {
    for (const source of sources) source.stop()
    sources.clear()
    master.disconnect()
  }
  return { update, stop }
}
