import { screen } from './layout.js'

// Each shot is a short dolly with a fixed cut. Use absolute elapsed time so a
// pause, a slow frame and playback at a different rate all land on the same cut.
// The final two numbers are vertical and horizontal fields of view in degrees.
// Whichever is more generous wins on a narrow or unusually wide display.
const cuts=[
  [0,3,
    [159.97,3.456,145.814],[160.538,3.291,145.975],
    [161.098,3.057,146.848],[161.087,3.092,146.856],29,44],
  [3,8.4,
    [160.934,3.451,145.793],[160.128,3.581,146.036],
    [screen.x,3.812,146],[screen.x,3.877,146],36.8,58.7],
  [8.4,11.8,
    [156.641,2.703,149.269],[156.449,2.935,148.631],
    [158.803,2.596,145.842],[158.631,2.718,145.457],36,51],
  [11.8,15.2,
    [161.853,3.776,142.344],[162.439,3.634,143.054],
    [157.984,3.121,146.273],[157.956,3.159,146.297],46.5,72],
  [15.2,20.6,
    [160.418,3.696,146.326],[159.774,3.841,145.826],
    [screen.x,3.819,146],[screen.x,3.884,146],39.5,61],
  [20.6,23.6,
    [159.038,2.84,148.616],[158.977,2.996,148.259],
    [155.689,3.593,146.285],[155.527,3.679,146.137],49,68],
  [23.6,28,
    [161.976,3.376,145.511],[165.624,3.836,146.078],
    [157.351,3.52,146],[156.974,3.634,146],48,67]
]

export function screeningLens(elapsed,aspect=16/9) {
  const t=Math.max(0,Math.min(28,elapsed))
  const shot=cuts.find(([,end])=>t<end)??cuts.at(-1)
  const [start,end,from,to,look,focus,vertical,horizontal]=shot
  const u=(t-start)/(end-start)
  const s=u*(.4+.6*u*(3-2*u))
  const between=(a,b)=>a.map((value,i)=>value+(b[i]-value)*s)
  const portrait=360/Math.PI*Math.atan(Math.tan(horizontal*Math.PI/360)/Math.max(.35,aspect))
  return {at:between(from,to),target:between(look,focus),fov:Math.max(vertical,portrait)}
}
