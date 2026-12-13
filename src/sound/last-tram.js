// Last Tram Home. Straight eighths, two-bar bass figures, electric piano
// offbeats and a tremolo vibraphone trading phrases with the guitar.
// Each note gives [eighth in the bar, MIDI pitch, duration in eighths].
export const lastTram = [
  ['Am9',   [0,76,2.5],[3,79,1],[4,81,3],[7,84,1]],
  ['D13',   [0,83,3],[4,81,1],[5,78,2]],
  ['Gmaj9', [1,74,1],[2,78,1],[3,81,1],[4,79,4]],
  ['Cmaj9', [0,76,2],[3,74,1],[4,71,2.5]],
  ['Fmaj9', [0,72,3],[3,76,1],[4,79,1],[5,81,2.5]],
  ['Bm7b5', [1,77,2],[3,76,1],[4,74,1],[5,77,2]],
  ['E7b9',  [0,76,3],[4,71,1],[5,68,1],[6,64,1]],
  ['Am6',   [0,69,4.5],[6,71,1],[7,72,1]],

  ['Am9',   [0,76,2.5],[3,79,1],[4,81,3],[7,84,1]],
  ['D13',   [0,83,2],[2,81,1],[3,78,1],[4,76,2]],
  ['Gmaj9', [0,79,2],[3,78,1],[4,74,3.5]],
  ['B7b9',  [0,75,1.5],[2,71,1],[3,75,1],[4,78,1],[5,81,2.5]],
  ['Em9',   [0,79,2.5],[3,78,1],[4,76,2],[6,71,1]],
  ['A13',   [1,73,2],[3,76,1],[4,78,1],[5,76,2]],
  ['Dm9',   [0,77,2],[3,76,1],[4,72,2],[6,69,1]],
  ['E7b9',  [0,68,3],[4,71,1],[5,76,1],[6,80,1]],

  ['Fmaj9', [0,69,4],[5,67,1],[6,64,2]],
  ['G13',   [0,62,2],[3,64,1],[4,67,2],[6,69,1],[7,71,1]],
  ['Cmaj9', [0,72,2.5],[3,71,1],[4,67,3]],
  ['A7b9',  [0,64,2],[3,67,1],[4,70,2],[6,73,1]],
  ['Dm9',   [0,74,3],[3,76,1],[4,77,3]],
  ['G13',   [0,76,1],[1,74,1],[2,71,1],[3,69,2],[6,67,2]],
  ['Am9',   [0,64,1],[1,67,1],[2,69,3],[6,72,1]],
  ['E7b9',  [0,71,3],[3,68,1],[4,65,2],[6,64,1]],

  ['Am9',   [1,76,1],[2,79,1],[3,81,3],[6,84,1],[7,86,1]],
  ['D13',   [0,83,3],[4,81,1],[5,78,2]],
  ['Gmaj9', [0,79,3],[3,78,1],[4,74,2],[6,71,1]],
  ['Cmaj9', [0,72,2],[3,76,1],[4,79,2.5]],
  ['Fmaj9', [0,81,2.5],[3,79,1],[4,76,2],[6,72,1]],
  ['Bm7b5', [0,74,2],[3,77,1],[4,76,3]],
  ['E7b9',  [0,71,2.5],[3,68,1],[4,65,1],[5,64,2]],
  ['Am6',   [0,69,5.5]]
]

export function arrangeTram(kit, play, i, melody, chord, nextRoot) {
  const [root, fifth, ...voicing] = chord
  const bridge = i >= 16 && i < 24
  const turn = i % 8 === 7
  const end = i === 31
  const rhythm = end ? [0] : i % 2 ? [.5, 3, 5, 7] : [0, 3, 6]
  for (const slot of rhythm) {
    voicing.forEach((note, j) => play(kit.piano, slot + j * .021,
      slot ? .18 : .23, note, end ? 5.8 : slot ? 1.24 : 1.9, 'piano'))
  }
  for (const [slot, pitch, length] of melody) {
    play(bridge ? kit.guitar : kit.vibes, slot, bridge ? .49 : .43, pitch, length, 'lead')
    if (i >= 24 && length >= 2.5) play(kit.guitar, slot + .06, .23, pitch - 12, length, 'piano')
  }
  if (i < 16 && i % 4 === 3 && !turn) {
    play(kit.guitar, 5.75, .21, voicing[1], .75, 'piano')
    play(kit.guitar, 6.5, .29, voicing[2], 1.5, 'piano')
  }
  play(kit.bass, 0, .56, root, end ? 4.5 : 2.4)
  play(kit.kick, 0, .49)
  if (end) return
  play(kit.bass, 3, .32, root + 12, .78)
  play(kit.bass, 4, .45, fifth, 2.05)
  play(kit.bass, 7, .29, nextRoot - 1, .84)
  play(kit.kick, 3, .25)
  play(kit.kick, 4, .41)
  play(kit.rim, 2, .28, 0, .5, 'drums')
  play(kit.rim, 5, .26, -.4, .5, 'drums')
  play(kit.brush, 6, .24, 0, 1, 'drums')
  if (turn) play(kit.brush, 6.5, .18, 1, .6, 'drums')
  for (let k = 0; k < (turn ? 6 : 8); k++) {
    play(kit.hat, k, k % 2 ? .117 : .071, ((k + i) % 4 - 1) * .46, .78, 'drums')
    if (k % 2) play(kit.shake, k + .5, .113, 0, .4, 'drums')
  }
}
