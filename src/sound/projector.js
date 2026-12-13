import { gain, noise, pan, recording, tau } from './graph.js'

const rate = 16000
const { ceil, exp, min, round, sin, cos } = Math

// Each impact excites a few short resonances of the part it strikes.
// The same spring, shell and tooth models fit both of the 35 mm machines.
const switchArm = [[427,.24,.005], [1009,.41,.006], [2810,.26,.004], [3916,.24,.003]]
const body = [[109,.49,.014], [173,.43,.021], [364,.38,.009], [787,.19,.008], [2005,.16,.009]]
const pawl = [[918,.43,.004], [1621,.43,.005], [3149,.33,.003]]
const gate = [[241,.3,.012], [521,.33,.009], [849,.31,.007], [1563,.27,.005], [2883,.19,.006]]

function mechanism(ctx, projector) {
  const buffer = ctx.createBuffer(1, round(rate * .743), rate)
  const data = buffer.getChannelData(0)
  const rnd = noise(projector ? 1978 : 1971)

  function tap(t, material, level, pitch) {
    const start = round(t * rate)
    for (const [hz, strength, decay] of material) {
      const theta = tau * hz * pitch * (1 + rnd() * .028) / rate
      const r = exp(-1 / (decay * rate))
      const a = 2 * r * cos(theta), b = r * r
      let prev = 0, y = level * strength * sin(theta)
      const end = min(data.length, start + ceil(7 * decay * rate))
      for (let i = start + round(5 * (1 + rnd())); i < end; i++) {
        data[i] += y
        const next = a * y - b * prev
        prev = y
        y = next
      }
    }
    let friction = 0
    for (let i = 0; i < 370; i++) {
      const impact = rnd()
      friction += .51 * (impact - friction)
      const texture = .69 * impact + .61 * friction
      data[start+i] += level * texture * (exp(-i / 74) + .38 * exp(-Math.abs(i - 59)/48))
    }
  }

  // The drive starts and stops slowly. Individual gear teeth click faster
  // through the middle of the stroke, with a little friction in the slide.
  function advance(t, duration, count, level, pitch) {
    for (let i = 0; i < count; i++) {
      const position = Math.acos(1 - 2 * (i + .5) / count) / Math.PI
      tap(t + duration * position, pawl, level * (.76 + .184*rnd()), pitch * (1 + .055*rnd()))
    }
    let motion = 0
    for (let i = 0; i < duration * rate; i++) {
      const x = i / (rate * duration)
      motion += .41 * (rnd() - motion)
      const drag = .078 * sin(tau * (86*x + 129*x*x - 81*x*x*x)) + .41 * motion
      data[round(rate * t) + i] += level * drag * sin(Math.PI * x)
    }
  }

  if (projector) {
    tap(.028, switchArm, .49, .9)
    tap(.061, body, .54, .93)
    tap(.112, gate, .37, .82)
    advance(.118, .249, 13, .39, .76)
    tap(.357, gate, .41, 1.09)
    tap(.381, body, .68, 1)
    tap(.428, switchArm, .36, .86)
    tap(.474, body, .16, 1.31)
  } else {
    tap(.002, switchArm, .56, 1.21)
    tap(.016, body, .62, 1.66)
    tap(.039, gate, .43, 1.46)
    tap(.067, pawl, .28, 1.23)
    tap(.097, gate, .83, 1.21)
    tap(.116, body, .34, 1.31)
    advance(.193, .212, 15, .31, 1.12)
    tap(.415, switchArm, .33, 1.21)
    tap(.451, gate, .24, .93)
  }
  return buffer
}

export const slide = recording(ctx => mechanism(ctx, true))
export const shutter = recording(ctx => mechanism(ctx, false))

const fan = recording(ctx => {
  // A 50 Hz induction motor just below synchronous speed and a six-blade
  // fan. All tonal components complete full cycles at the two-second join.
  const buffer = ctx.createBuffer(1, rate*2, rate)
  const data = buffer.getChannelData(0), rnd = noise(1086)
  let air = 0, body = 0
  for (let i = 0; i < data.length; i++) {
    const p = i * tau / rate
    const shaft = 24.5*p + .021 * sin(1.5*p)
    air += .34 * (rnd() - air)
    body += .07 * (air - body)
    const hum = .133*sin(100*p) + .21*sin(6*shaft) + .089*sin(12*shaft) + .032*sin(36*shaft)
    const blades = (.85 + .15*sin(shaft)) * (air - .53*body)
    data[i] = hum + blades * min(1, i / 77, (data.length - i) / 77)
  }
  return buffer
})

// All events live on the same AudioContext clock as the epilogue.
// Neither the picture rate nor a suspended browser tab advances a slide.
export function project(ctx, output, t) {
  const bus = gain(ctx, output, 1)
  const cabinet = pan(ctx, bus, .26)
  const send = ctx.createDelay(.1)
  send.delayTime.value = .047
  cabinet.connect(send).connect(gain(ctx, pan(ctx, bus, -.49), .173))
  const sources = new Map()
  function play(buffer, start, end, amount) {
    const source = ctx.createBufferSource()
    source.buffer = buffer
    const level = gain(ctx, cabinet, amount)
    source.connect(level)
    source.onended = () => {
      sources.delete(source)
      source.disconnect()
      level.disconnect()
    }
    sources.set(source, { start, end })
    source.start(start)
    source.stop(end)
    return { source, volume: level.gain }
  }
  const { source, volume } = play(fan(ctx), t, t + 28, 0)
  source.loop = true
  const speed = source.playbackRate
  speed.setValueAtTime(.39, t)
  speed.linearRampToValueAtTime(.92, t + .42)
  speed.linearRampToValueAtTime(1, t + .86)
  speed.setValueAtTime(1, t + 26.54)
  speed.linearRampToValueAtTime(.41, t + 27.93)
  volume.setValueAtTime(0, t)
  volume.linearRampToValueAtTime(.078, t + .31)
  volume.linearRampToValueAtTime(.048, t + .96)
  volume.setValueAtTime(.048, t + 26.54)
  volume.linearRampToValueAtTime(0, t + 27.89)
  play(slide(ctx), t, t + .8, .155)
  const second = play(slide(ctx), t + 14, t + 14.8, .2)
  second.source.playbackRate.value = .966
  return (at, seconds) => {
    if (!sources.size) return
    const end = at + Math.max(.012, seconds)
    bus.gain.setValueAtTime(1, at)
    bus.gain.linearRampToValueAtTime(0, end)
    for (const [voice, timing] of sources) {
      // Skipping just before the second slide must cancel its onset
      // even if the remaining music fades across the 14-second mark.
      voice.stop(timing.start >= at ? at : min(timing.end, end + .008))
    }
  }
}
