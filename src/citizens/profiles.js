import { Color } from 'three'

// Individual cuts are reusable across neighbourhoods. An outfit supplies
// separate dyes for the coat, lower half, skin, hair, scarf and leather.
export const styles = [
  {hat:'cap',cut:'crop',collar:'knit',asym:-.37,whiskers:true},
  {cut:'bob',feminine:true,collar:'wrap',asym:.59},
  {cut:'wave',collar:'tie',asym:.27,glasses:true},
  {cut:'bob',hat:'beret',feminine:true,collar:'scarf',asym:-.78},
  {hat:'felt',cut:'crop',age:true,collar:'tie',asym:.75,glasses:true,whiskers:true,overcoat:true},
  {cut:'bun',feminine:true,age:true,collar:'wrap',asym:.19,glasses:true,skirt:true},
  {cut:'wave',collar:'scarf',asym:-.85,whiskers:true,beard:true},
  {cut:'waves',feminine:true,collar:'knit',asym:.89,skirt:true},
  {hat:'cap',cut:'crop',collar:'scarf',asym:.41,overcoat:true},
  {cut:'bun',feminine:true,collar:'tie',asym:-.47,skirt:true},
  {cut:'crop',collar:'knit',asym:-.31,age:true,whiskers:true},
  {cut:'waves',hat:'beret',collar:'wrap',feminine:true,asym:.32}
]

const palette = [
  [0x77523c,0x35312e,0xd89875,0x4a2d21,0xc0ad8e,0x432618],
  [0xb37c55,0x3e3540,0xe7b194,0x572a18,0x782d2d,0x482726],
  [0x354956,0x282731,0xe1b08a,0x3a2920,0x9a3c31,0x302119],
  [0x723438,0x4c3b32,0xc68a66,0x311e1c,0xc68e4e,0x241d1c],
  [0x423e38,0x38363c,0xcba388,0x998370,0x7d8c8d,0x362623],
  [0x485c4c,0x323340,0xf2bc9e,0x877b72,0xccb28f,0x452619],
  [0x7f472c,0x323a49,0x9b6244,0x271c19,0xaf8032,0x3d2920],
  [0xd3b48c,0x454239,0xdca88d,0xaa794b,0x793731,0x32221c],
  [0x675f4b,0x272527,0xe1ad8b,0x362318,0x434956,0x422c1f],
  [0x513b44,0x342c28,0x965e42,0x241917,0x842a23,0x33231b],
  [0x2a4742,0x332f2c,0xe6b695,0xc1b8ab,0xc19c64,0x311f18],
  [0x8c5342,0x323234,0xda9573,0x39211b,0xd2c295,0x493a2b]
]

export function dress(p,index=0) {
  const id=p.style??index%styles.length
  const style=styles[id]
  const [coat,pants,skin,hair,scarf,shoe]=palette[id]
  const outfit={coat,pants,skin,hair,scarf,shoe,...p,style:id}
  if(style.age)outfit.hair=hair
  const lip=new Color(outfit.skin).lerp(new Color(style.feminine?0x9e393a:0x9e5541),style.feminine?.72:.51)
  const brow=new Color(outfit.hair).lerp(new Color(0x271713),.57)
  const dyes=[0xffffff,outfit.coat,outfit.pants,outfit.skin,outfit.hair,outfit.scarf,outfit.shoe,lip,brow]
  return {
    y:.148, heading:0,size:1, build:style.feminine?.913:1.021,
    group:0, phase:(index*.331+.176)%1, lane:0,stride:1.37,
    ...outfit, colors:dyes.map(c=>new Color(c))
  }
}
