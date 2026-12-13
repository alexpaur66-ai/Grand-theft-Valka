// Source-level audio checks and the optional recorder for scripts/audio-check.py.
import { createMotor } from '../src/motor.js'
import { prepareAudio } from '../src/audio.js'
import { createRadio, radioTracks } from '../src/radio.js'
import { createTheme, edits, playEdit, score } from '../src/sound/theme.js'
import { createDeck, spatial } from '../src/sound/graph.js'
import { audience, voices } from '../src/sound/audience.js'
import { opponent } from '../src/sound/powertrain.js'
import { project } from '../src/sound/projector.js'
import { transit } from '../src/sound/transit.js'
import { Vehicle } from '../src/driving.js'

function check(condition, message) {
  if (!condition) throw new Error(message)
}

function stats(buffer, from = 0, to = buffer.duration) {
  const a = buffer.getChannelData(0), b = buffer.getChannelData(1)
  let l = 0, r = 0, lr = 0, peak = 0
  const start = Math.round(from * buffer.sampleRate), end = Math.round(to * buffer.sampleRate)
  for (let i = start; i < end; i++) {
    l += a[i] ** 2
    r += b[i] ** 2
    lr += a[i] * b[i]
    peak = Math.max(peak, Math.abs(a[i]), Math.abs(b[i]))
  }
  check(Number.isFinite(l + r + peak), 'Non-finite samples in the mix')
  return { l, r, peak, rms: Math.sqrt((l + r) / (2 * (end - start))), correlation: lr / Math.sqrt(l * r) }
}

async function checkStartup(checks) {
  const options = [
    { sound: false }, { masterVolume: 0 }, { musicVolume: 0, ambientVolume: 0, engineVolume: 0 }
  ]
  for (const [i, settings] of options.entries()) {
    const ctx = new OfflineAudioContext(2, 12000, 48000)
    const mix = createMotor(ctx, ctx.destination)
    const t = i === 0 ? 0 : .014
    mix.setMix(settings, t, true)
    if (i < 2) mix.cue('resume', t)
    mix.update({ active: true, x: 0, z: 0, rpm: 3390, speed: 18, radio: true }, t)
    const tape = await ctx.startRendering()
    mix.stop()
    check(stats(tape).peak === 0, 'First keypress sounded through saved mute setting ' + i)
  }
  checks.push('Saved mute and zero volume are silent from the first sample')
}

async function checkControls(checks) {
  const ctx = new OfflineAudioContext(2, 44100 * 17, 44100)
  await score(ctx).ready
  const mix = createMotor(ctx, ctx.destination)
  const tram = { x: 0, z: 0, speed: 5.3 }
  for (let i = 0; i < 17 * 30; i++) {
    const t = i / 30
    if (t === 12) mix.setTheme('title', .45, t)
    if (t === 14) mix.setTheme(null, .42, t)
    if (t === 15) mix.setTheme('epilogue', .45, t)
    if (t === 16) mix.setTheme(null, .125, t)
    if (i % 30 === 0) mix.setMix({
      sound: t !== 3, masterVolume: t === 4 ? 0 : 1,
      musicVolume: t === 7 || t === 13 ? 0 : 1, ambientVolume: t >= 8 ? 1 : 0,
      engineVolume: t < 5 ? 1 : 0
    }, t)
    mix.update({
      active: t < 8, x: 4.5, z: 0, tram, heading: t >= 10 ? Math.PI : 0,
      paused: (t >= 1 && t < 2) || (t >= 14 && t < 16), radio: t >= 6 && t < 8,
      throttle: .68, rpm: 2670
    }, t)
  }
  const audio = await ctx.startRendering()
  mix.stop()
  for (const [from, to, label] of [[1.016,2,'pause'], [3.04,4,'mute'], [4.04,5,'master'],
    [5.39,6,'motor'], [7.05,8,'music'], [13.05,14,'theme volume'], [14.5,15,'menu fade']]) {
    check(stats(audio, from, to).peak < 1e-6, 'Sound leaked through ' + label)
  }
  for (const t of [.4,2.4,6.4,12.4,15.4,16.4]) {
    check(stats(audio,t,t+.4).rms > .004, 'Missing sound after unmute at ' + t)
  }
  const left = stats(audio,8.48,9.98), right = stats(audio,10.48,11.98)
  check(left.l > 2 * left.r && right.r > 2 * right.l, 'The tram did not swap sides with the camera')
  checks.push('Pause, resume, mute, channel isolation and camera-relative tram passed')
}

async function checkAudience(checks) {
  const ctx = new OfflineAudioContext(2, 24000 * 24, 24000)
  const deck = createDeck(ctx)
  const crowd = audience(deck, ctx.destination)
  const tape = voices.get(ctx)
  await tape.ready
  check(tape.buffer && Math.abs(tape.buffer.duration - 28) < .08, 'Missing crowd sounds')
  for (let i = 0; i < 24 * 30; i++) {
    const t = i / 30
    const listener = t < 13
      ? { x: 2, z: -31, heading: t < 4 ? 0 : Math.PI }
      : { x: 210, z: -22.07, heading: 0, raceDay: t >= 16 && t < 22 }
    const car = { x: 210, z: -22.07, speed: t < 17 && t >= 16 ? 0 : 18, active: true }
    crowd(listener, car, spatial(listener, 7.16, -31, 4), t)
  }
  const audio = await ctx.startRendering()
  deck.stop()
  const right = stats(audio,1,3), left = stats(audio,5,7)
  check(right.r > 5*right.l && left.l > 5*left.r, 'Missing café voices across a camera turn')
  check(stats(audio,12.2,12.9).rms > .002, 'The terrace cut out at the loop point')
  check(stats(audio,13.3,17).peak === 0, 'Supporters cheered off-course or before the start')
  const fans = stats(audio,17.25,18.4)
  check(fans.l > 7*fans.r && fans.rms > .006 && fans.peak < .16, 'Incorrect riverside crowd level')
  check(stats(audio,20,24).peak === 0, 'A single car retriggered the same cheer')
  checks.push('Looping café voices, cheering at the quay and quiet off-course passed')
}

async function checkTheme(checks) {
  const ctx = new OfflineAudioContext(2, 24000 * 79, 24000)
  const theme = createTheme(ctx, ctx.destination)
  // Jump directly into the game while the menu tune is still loading.
  theme.set('title', .1, 0)
  theme.set(null, .1, 0)
  const state = score(ctx)
  await state.ready
  check(state.buffer && Math.abs(state.buffer.duration - 124) < .08, 'Unexpected score duration')
  theme.set('title', .1, .3)
  theme.set('epilogue', .45, 49.34)
  theme.set(null, .25, 77.45)
  theme.set('title', .6, 77.56)
  theme.set(null, .083, 77.61)
  const tape = await ctx.startRendering()
  check(stats(tape,0,.29).peak === 0, 'Late decode restarted a cancelled cue')
  check(stats(tape,48.61,49.29).rms > .012, 'Missing second turn of title')
  const channel = tape.getChannelData(0)
  let difference = 0
  for (let i = 14640; i < 31000; i++) {
    difference = Math.max(difference, Math.abs(channel[i] - channel[i + 48*24000]))
  }
  check(difference < .001, 'The opening theme missed its loop point')
  check(stats(tape,67,72).rms > .025, 'Missing epilogue')
  check(stats(tape,77.36,77.54).peak === 0, 'The final chord repeated')
  check(stats(tape,77.73,78.99).peak === 0, 'Rapid menu changes left a source playing')
  checks.push('Score decode, cancellation, 48-second title loop and 28-second ending passed')
}

async function checkDoors(checks) {
  // Subtract an otherwise identical stationary tram. Listen for both
  // strokes and the final lock without counting its running compressor.
  async function stop(folding) {
    const ctx = new OfflineAudioContext(2, 24000 * 10, 24000)
    const deck = createDeck(ctx)
    const update = transit(deck, ctx.destination)
    for (let frame = 0; frame < 300; frame++) {
      const t = frame / 30
      const tram = { x: 0, z: 0, speed: 0, dwell: folding ? 10 - t : 0 }
      update({ x: 4, z: 0, heading: 0, dt: 1/30, tram }, t)
    }
    const tape = await ctx.startRendering()
    deck.stop()
    return tape
  }
  const active = await stop(true), idle = await stop(false)
  for (const side of [0,1]) {
    const a = active.getChannelData(side), b = idle.getChannelData(side)
    for (let i = 0; i < a.length; i++) a[i] -= b[i]
  }
  for (const t of [.31,8.08,9.01]) {
    const stroke = stats(active,t,t+.116)
    check(stroke.rms > .003 && stroke.l > stroke.r, 'Missing or misplaced tram door at ' + t)
  }
  check(stats(active,1.58,8).peak < 1e-6, 'Pneumatic sound continued after doors fully opened')
  checks.push('Line 22 opening, closing and locking at the platform passed')
}

async function checkRace(checks) {
  const ctx = new OfflineAudioContext(2, 24000 * 7, 24000)
  const deck = createDeck(ctx)
  const rs = opponent(deck, ctx.destination, 0)
  for (let frame = 0; frame < 180; frame++) {
    const t = frame / 30
    const rival = {
      x: -3.4, z: t >= 3 && t < 5 ? 102 : 0, speed: 17, throttle: .91, rpm: 4120,
      gear: t < 2 ? 2 : 3, slip: t > 5.2 ? .42 : 0, shifting: t >= 2 && t < 2.15 ? .15 : 0
    }
    rs.update({ x: 0, z: 0, rival, dt: 1/30, heading: t >= 1.5 ? Math.PI : 0, inside: t >= 5 }, t)
  }
  rs.stop(6)
  const tape = await ctx.startRendering()
  deck.stop()
  const left = stats(tape,.5,1.36), right = stats(tape,1.74,2.95)
  check(left.l > 5*left.r && right.r > 5*right.l, 'River Duel rival failed to follow the camera')
  check(stats(tape,4,4.95).rms < .00001, 'Rival carried beyond the hearing range')
  const cab = stats(tape,5.44,6)
  check(cab.rms > .009 && cab.rms < left.rms && stats(tape).peak < .68, 'Unexpected rival balance')
  check(stats(tape,6.21,6.99).peak === 0, 'Rival kept playing after leaving the duel')
  checks.push('Rival distance, side, cabin level and switching out of River Duel passed')
}

// A 22 m/s pass shifts the strongest firing frequencies by about 6%.
// Analyze what came out of the graph as well as testing the input ratio.
function passageEnergy(tape, t, hz) {
  const n = Math.round(tape.sampleRate * .38), a = Math.round(tape.sampleRate*t)
  const left = tape.getChannelData(0), right = tape.getChannelData(1)
  let real = 0, imaginary = 0
  for (let i = 0; i < n; i++) {
    const x = (left[a+i] + right[a+i]) * (1-Math.cos(2*Math.PI*i/n))
    const phase = 2*Math.PI*hz*i/tape.sampleRate
    real += x*Math.cos(phase)
    imaginary += x*Math.sin(phase)
  }
  return real*real + imaginary*imaginary
}

async function checkReplay(checks) {
  const ctx = new OfflineAudioContext(2, 24000*22, 24000)
  const mix = createMotor(ctx, ctx.destination)
  mix.setMix({ ambientVolume: 0 }, 0)
  for (let i = 0; i < 22*30; i++) {
    const t = i/30
    const x = 90+(t%7-3.5)*22
    const rival = { active: t >= 7 && t < 14, x, z: 78, rpm: 4200, throttle: .87, speed: 22 }
    const camera = { x: 90, y: t >= 16 ? 36 : 1.72, z: 82, heading: 0 }
    if (t === 18) mix.setMix({ ambientVolume: 1 }, t)
    if (t === 20) mix.setMix({ ambientVolume: 0 }, t)
    if (t === 21) mix.setMix({ ambientVolume: 1 }, t)
    mix.setWorkshop(t >= 18 && t < 21,t)
    mix.update({
      x: t < 14 ? x : 90, z: rival.active ? -102 : 78,
      active: true, rpm: 3600, throttle: .86, speed: 22, paused: t >= 18, camera, rival
    }, t)
  }
  const tape = await ctx.startRendering()
  mix.stop()
  for (const [start,hz] of [[0,240],[7,280]]) {
    const approach = start+2.41, leave = start+4.16
    const left = stats(tape,approach,approach+.38), right = stats(tape,leave,leave+.38)
    check(left.l > 5*left.r && right.r > 5*right.l, 'A replay car failed to cross in stereo')
    const high = hz*1.066, low = hz*.941
    check(passageEnergy(tape,approach,high) > 4*passageEnergy(tape,approach,low) &&
      passageEnergy(tape,leave,low) > 4*passageEnergy(tape,leave,high), 'Missing replay Doppler at ' + start)
  }
  check(stats(tape,14.5,15.9).rms > 2.5*stats(tape,16.5,17.9).rms, 'Crane height did not soften the GT')
  const workshop = stats(tape,18.77,19.9)
  check(workshop.rms > .004 && workshop.rms < .017, 'Unexpected workshop level')
  check(stats(tape,20.05,21).peak < 1e-6 && stats(tape,21.4,22).peak < 1e-6,
    'Workshop leaked through the atmosphere slider or continued after closing')
  checks.push('Two trackside passes, crane height, room tone and workshop exit passed')
}

async function checkProjector(checks) {
  // Compare a complete show to one skipped just before the second slide.
  const ctx = new OfflineAudioContext(2, 24000 * 29, 24000)
  const pair = ctx.createChannelMerger(2)
  pair.connect(ctx.destination)
  for (let i = 0; i < 2; i++) {
    const channel = ctx.createGain()
    channel.connect(pair, 0, i)
    const stop = project(ctx, channel, 0)
    if (i) stop(13.92, .6)
  }
  const tape = await ctx.startRendering()
  const level = stats(tape,1,13).rms
  const second = stats(tape,14,14.48)
  check(level > .003 && level < .015, 'Projector fan missing or too loud')
  check(stats(tape,.01,.49).rms > level*1.23 && second.l > second.r*2.7,
    'Slides missed their cue, or a skipped slide advanced anyway')
  check(stats(tape,14.65,27).r === 0 && stats(tape,28,29).peak === 0, 'Projector failed to stop')
  checks.push('Quiet fan, mechanical slides at 0 and 14 seconds, skip and final stop passed')
}

async function checkRadio(checks) {
  const total = radioTracks.reduce((n, track) => n + track.duration, 0)
  const ctx = new OfflineAudioContext(2, Math.ceil(24000 * (total + 5)), 24000)
  await Promise.all([score(ctx).ready, score(ctx,'radlice').ready])
  const station = createRadio(ctx, ctx.destination)
  const pauses = [17, 175]
  for (let i = 0; i < total + 5; i += .25) {
    const playing = !pauses.includes(Math.floor(i))
    // Let the menu transport cross two track boundaries, including the
    // wrap back to the first song. The car plays the rest of the cycle.
    const listening = (i >= 74 && i < 85) || i >= total - 4
    station.listen(listening ? ctx.destination : null, i)
    station.update(playing, i)
    const head = listening ? station.listening(i, 1) : station.now(i)
    if (!playing) check(head === null, 'Radio kept playing while disabled')
    else {
      let elapsed = (i - pauses.filter(t => t < i).length) % total
      const current = radioTracks.find(track => {
        if (elapsed < track.duration) return true
        elapsed -= track.duration
      })
      check(head?.id === current.id && Math.abs(head.elapsed - elapsed) < .001,
        'Radio title or elapsed time does not match the score')
    }
  }
  const music = await ctx.startRendering()
  station.stop()
  for (const t of pauses) check(stats(music,t+.1,t+1).peak < 1e-6, 'Notes leaked through the radio switch')
  let elapsed = pauses.length
  const tails = new Set()
  for (const track of radioTracks) {
    elapsed += track.duration
    if (edits[track.id]) tails.add(Math.floor(elapsed) - 1)
  }
  for (let i = 0; i < total + 4; i++) {
    if (pauses.includes(i)) continue
    // The last second of each recording has no new notes, just the
    // decay of the room after the final bow or cymbal.
    check(stats(music,i,i+1).rms > (tails.has(i) ? .000001 : .0007), 'Unexpected gap in the playlist at ' + i)
  }
  checks.push('Complete playlist, elapsed time, off/on continuity and station loop passed')
}

async function checkTurntable(checks) {
  const ctx = new OfflineAudioContext(2, 24000 * 13, 24000)
  await Promise.all([score(ctx).ready, score(ctx,'radlice').ready])
  const mix = createMotor(ctx, ctx.destination)
  const drive = { active: true, radio: true, rpm: 1100, x: 0, z: 0 }
  const mixdown = { engineVolume: 0, ambientVolume: 0 }
  mix.setMix(mixdown, 0)
  mix.update(drive, .5)
  mix.update({ ...drive, paused: true }, 1.5)
  check(mix.radioListening(2) === null && mix.setListening(true, 2), 'Turntable failed to start')
  mix.setListening(true, 2.1)
  mix.update({ ...drive, paused: true }, 2.2)
  check(mix.radioListening(2.5).elapsed === 1.5 && !mix.radioNow(2.5), 'Lost car position or doubled radio')

  // Read the analysers during rendering, with real music in their windows.
  const frozen = ctx.suspend(2.85)
  const rendering = ctx.startRendering()
  await frozen
  const { left, right } = mix.radioListening()
  check(left > 0 && left <= 1 && right > 0 && right <= 1 && Math.abs(left - right) > .01,
    'Turntable meters did not follow the two channels')
  mix.setMix({ ...mixdown, sound: false }, 3)
  mix.setMix(mixdown, 3.2)
  mix.setMix({ ...mixdown, masterVolume: 0 }, 3.3)
  mix.setMix(mixdown, 3.5)
  mix.setMix({ ...mixdown, musicVolume: 0 }, 3.6)
  mix.setMix(mixdown, 4)
  for (const [t, id] of [[4.5,'last-tram'], [5.5,'silver'], [6.5,'radlice']]) {
    check(mix.nextRadioTrack(t).id === id && mix.radioListening(t).id === id &&
      mix.radioSelection(t).elapsed === 0, 'Failed to skip to ' + id)
  }
  mix.setListening(false, 7.5)
  const position = mix.radioSelection(7.5).elapsed
  mix.update(drive, 8)
  check(!mix.radioListening(8) && mix.radioNow(8).elapsed === position, 'Car failed to resume the record')
  mix.update({ ...drive, radio: false }, 9)
  mix.setListening(true, 9.5)
  check(mix.radioListening(9.5).elapsed === 0, 'A silent car restarted in the middle of a record')
  mix.setWorkshop(true, 10.5)
  check(!mix.radioListening(10.5) && !mix.setListening(true, 10.6), 'Garage and player overlapped')
  mix.setWorkshop(false, 11)
  mix.nextRadioTrack(11.1)
  mix.setListening(true, 11.2)
  // Multiple play/stop presses within one release should leave one attack.
  for (let i = 1; i <= 12; i++) {
    const t = 11.2 + i / 1000
    mix.setListening(false, t)
    mix.setListening(true, t)
  }
  mix.setTheme('title', .1, 11.5)
  check(!mix.radioListening(11.5), 'Player continued into the title')
  mix.setTheme(null, .1, 12)
  await ctx.resume()
  const tape = await rendering
  mix.stop()
  const attack = stats(tape,11.2,11.48)
  check(attack.peak < .62 && attack.rms > .04, 'Rapid presses layered or cancelled the opening note')
  for (const [a,b] of [[0,.5],[1.6,2],[3.05,3.2],[3.35,3.5],[3.65,4],
    [7.6,8],[9.1,9.5],[10.6,11.2],[12.2,13]]) {
    check(stats(tape,a,b).peak === 0, 'Music leaked through mute or stop at ' + a)
  }
  for (const t of [.7,2.2,4.7,5.7,6.7,8.2,9.7,11.69]) {
    check(stats(tape,t,t+.29).rms > .004, 'Missing turntable or car playback at ' + t)
  }
  checks.push('Turntable meters, skips, car handover, volume controls and stop passed')
}

async function checkPresets(checks) {
  const ctx = new OfflineAudioContext(2, 24000 * (radioTracks.length+2), 24000)
  await Promise.all([score(ctx).ready, score(ctx,'radlice').ready])
  const station = createRadio(ctx, ctx.destination)
  const chosen = station.next(0)
  check(chosen.id === radioTracks[1].id && station.now(.2) === null, 'Skipping turned on the radio')
  for (let i = 1; i <= radioTracks.length; i++) {
    if (i > 1) station.next(i)
    station.update(true, i)
    const track = station.now(i)
    check(track.id === radioTracks[i % radioTracks.length].id && track.elapsed === 0,
      'Incorrect dashboard selection at ' + i)
  }
  station.update(false, radioTracks.length+1)
  const tape = await ctx.startRendering()
  station.stop()
  check(stats(tape,0,1).peak === 0, 'Radio leaked a note before ignition')
  for (let i = 1; i <= radioTracks.length; i++) {
    check(stats(tape,i+.21,i+.93).rms > .001, 'No music after skipping to station ' + i)
  }
  check(stats(tape,radioTracks.length+1.18).peak === 0, 'Switched tracks continued after power off')
  checks.push('Silent preset selection, manual skips, wraparound and switch-off passed')
}

// Recorded demonstration using the actual car simulation for takeoff, four
// gears and stopping. Then walk near the café, visit Kampa and switch to rain.
function demo() {
  const car = new Vehicle()
  const frames = []
  for (let i = 0; i < 30 * 24; i++) {
    const t = i / 24
    car.update(1 / 24, { gas: t >= .8 && t < 6.1, stop: t >= 6.1 && t < 8.29 })
    const s = { ...car, time: t, weather: 0, tram: { x: 0, z: -1, speed: 0 } }
    if (i === 204) s.cue = 'pickup'
    if (t >= 9 && t < 13) Object.assign(s, {
      active: false, x: 6.2, z: -28 - (t - 9) * 2.4, metres: .1
    })
    if (t >= 13 && t < 18) Object.assign(s, {
      active: false, x: 159, z: 123 + (t - 13) * 3, metres: t < 17 ? .125 : 0
    })
    if (i === 408) s.cue = 'shutter'
    if (t >= 18 && t < 22) Object.assign(s, {
      active: false, x: 218, z: 95, traffic: [{ x: 215, z: 83 + (t - 18) * 6.6, speed: 6.6 }]
    })
    if (t >= 22) Object.assign(s, {
      x: 3.2, z: 37, inside: true, weather: 2, radio: t >= 24
    })
    frames.push(s)
  }
  return frames
}

function playTrace(ctx, frames, fps, music) {
  const mix = createMotor(ctx, ctx.destination)
  let station
  if (music) {
    const backing = ctx.createGain()
    backing.gain.value = edits[music] ? .522 : 3.55
    backing.connect(ctx.destination)
    if (edits[music]) playEdit(ctx, backing, music, score(ctx,music).buffer, 0)
    else station = createRadio(ctx, backing, { track: music })
    mix.setMix({ engineVolume: .81, ambientVolume: .86 }, 0)
  }
  for (let i = 0; i < frames.length; i++) {
    const s = frames[i], prior = frames[i - 1]
    const t = i / fps
    const walk = !s.active && prior && !prior.active ? Math.hypot(s.x - prior.x, s.z - prior.z) : 0
    const metres = s.metres ?? (walk < 9 / fps ? walk : 0)
    if (!music && 'theme' in s) mix.setTheme(s.theme, s.fade ?? 1.2, t)
    if ('workshop' in s) mix.setWorkshop(s.workshop, t)
    if (!music && s.nextRadioTrack) mix.nextRadioTrack(t)
    mix.update({
      ...s, dt: 1 / fps, metres, inside: s.inside ?? (s.label === 'cab'),
      radio: !music && s.radio
    }, t)
    if (s.cue) mix.cue(s.cue,t)
    if (station) station.update(true,t)
  }
}

export async function render({ frames, fps, song, music }) {
  const checks = []
  prepareAudio()
  const test = !frames && !song
  if (test) {
    await checkStartup(checks)
    await checkControls(checks)
    await checkDoors(checks)
    await checkAudience(checks)
    await checkRace(checks)
    await checkReplay(checks)
    await checkProjector(checks)
    await checkTheme(checks)
    await checkRadio(checks)
    await checkPresets(checks)
    await checkTurntable(checks)
    frames = demo()
    fps = 24
  }
  const duration = song ? (edits[song]?.duration ?? radioTracks.find(x => x.id === song).duration + 1.25)
    : frames.length / fps
  const ctx = new OfflineAudioContext(2, Math.round(48000 * duration), 48000)
  const edit = song || music
  if (!song) await voices.get(ctx).ready
  if (edits[edit]) {
    await score(ctx,edit).ready
    check(score(ctx,edit).buffer, 'Could not load ' + edit)
  } else if (frames?.some(s => s.theme || s.radio)) {
    await score(ctx).ready
    if (duration > 270 || frames.some(s => s.nextRadioTrack)) await score(ctx,'radlice').ready
  }
  if (edits[song]) {
    playEdit(ctx, ctx.destination, song, score(ctx,song).buffer, 0)
  } else if (song) {
    const stereo = ctx.createGain()
    stereo.gain.value = 5
    stereo.connect(ctx.destination)
    const station = createRadio(ctx, stereo, { track: song })
    for (let t = 0; t < duration; t += .25) station.update(true, t)
  } else playTrace(ctx, frames, fps, music)
  const audio = await ctx.startRendering()
  const { peak, rms, correlation } = stats(audio)
  check(peak < 1, 'Mix exceeds the available headroom')
  if (test) {
    check(rms > .018 && rms < .2 && Math.abs(correlation) < .98, 'Unexpected mix level or stereo width')
    for (const t of [0,4,9,13,16,19,23,26]) {
      check(stats(audio,t,t+1).rms > .004, 'Silence in the demonstration at ' + t)
    }
    checks.push('Stereo drive, walking, photo, passing car, rain and cockpit mix passed')
  }
  const left = audio.getChannelData(0), right = audio.getChannelData(1)
  const pcm = new Int16Array(2 * audio.length)
  for (let i = 0; i < audio.length; i++) {
    pcm[2*i] = Math.round(32767 * left[i])
    pcm[2*i+1] = Math.round(32767 * right[i])
  }
  const db = v => 20 * Math.log10(Math.max(1e-10, v))
  return { pcm, report: { samples: audio.length, peak: db(peak), rms: db(rms), correlation, checks } }
}
