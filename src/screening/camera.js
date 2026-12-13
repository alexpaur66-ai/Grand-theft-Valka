import { screen } from './layout.js'

// Each shot is a short dolly with a fixed cut. Use absolute elapsed time so a
// pause, a slow frame and playback at a different rate all land on the same cut.
// The final number is the vertical field of view at 16:9, with clearance
// for the premiere's matte. Keep the same width on a narrower display.
const cuts=[
  [0,3,
    [159.97,3.456,145.814],[160.521,3.361,145.78],
    [161.098,3.067,146.848],[161.111,3.072,146.824],31.2],
  [3,8.4,
    [160.934,3.451,145.793],[160.128,3.581,146.036],
    [screen.x,3.812,146],[screen.x,3.877,146],40.5],
  [8.4,11.8,
    [156.641,2.703,149.269],[156.281,2.79,148.996],
    [158.803,2.596,145.842],[158.892,2.677,146.195],36],
  [11.8,15.2,
    [161.65,3.719,141.451],[162.315,3.849,142.02],
    [158.064,3.319,146.271],[158.339,3.33,146.423],49.2],
  [15.2,20.6,
    [160.418,3.696,146.326],[159.774,3.841,145.826],
    [screen.x,3.819,146],[screen.x,3.884,146],43.5],
  [20.6,23.6,
    [159.038,2.84,148.616],[158.977,2.996,148.259],
    [155.689,3.959,146.285],[155.527,3.959,146.137],55.75],
  [23.6,28,
    [161.976,3.376,145.511],[165.624,4.016,145.901],
    [157.351,3.52,146],[156.974,3.634,146],48]
]

export function screeningLens(elapsed,aspect=16/9) {
  const t=Math.max(0,Math.min(28,elapsed))
  const shot=cuts.find(([,end])=>t<end)??cuts.at(-1)
  const [start,end,from,to,look,focus,vertical]=shot
  const u=(t-start)/(end-start)
  const s=u*(.4+.6*u*(3-2*u))
  const between=(a,b)=>a.map((value,i)=>value+(b[i]-value)*s)
  const scale=Math.max(1,16/9/Math.max(.4,aspect))
  const fov=360/Math.PI*Math.atan(Math.tan(vertical*Math.PI/360)*scale)
  return {at:between(from,to),target:between(look,focus),fov}
}
