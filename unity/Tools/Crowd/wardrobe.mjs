// Export the game's own citizens as bind-pose meshes. Both levels share the
// same rig, cloth atlas and proportions, including the load in the left hand.
import { mkdirSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { crc32, deflateSync } from 'node:zlib'
import { Color, Vector2, Vector3 } from 'three'
import { costume, equipment } from '../../../src/citizens/figure.js'
import { styles, dress } from '../../../src/citizens/profiles.js'
import { Tailor, coat, grain, leather, lips, pores, skin, swatches, wool } from '../../../src/citizens/tailor.js'
import { writePack } from '../shared/pack.mjs'
import { faceFinish, neckFinish, portraitDyes, refinePortrait, sculptPortrait } from './portrait.mjs'
import { NEAR_STYLE, refine } from './NearWardrobe/near.mjs'

const folder = new URL('../../Assets/PragueDrive/Resources/Crowd/', import.meta.url)
mkdirSync(folder, {recursive:true})

// A mix of lighter jackets, wool and raincoats. Retain individual skin, lip,
// eyebrow and hair tones. Indices are shared with routes.py and Stride.cs.
const outfits = [
  {coat:0x828659, pants:0x3a4b59, bag:'pack'},
  {coat:0xe4b575, pants:0x343e4b, scarf:0x8e433e, bag:'tote'},
  {coat:0x314352, pants:0x3a4048, scarf:0xc46042},
  {coat:0xa43439, pants:0x384457, scarf:0xead4ae, bag:'satchel'},
  {coat:0x696459, pants:0x393a43},
  {coat:0x387476, pants:0x344853, scarf:0xf2c47f, bag:'tote'},
  {coat:0xb46b38, pants:0x334556, scarf:0x785133, bag:'pack'},
  {coat:0xe6e1cb, pants:0x565c6a, scarf:0xa94042},
  {coat:0x3a5269, pants:0x333538, scarf:0x768892, bag:'satchel'},
  {coat:0x66516d, pants:0x38323a, scarf:0xdbcdd1, bag:'tote'},
  {coat:0x7098a8, pants:0x484739, scarf:0xe5d7b8},
  {coat:0x517e68, pants:0x39485a, scarf:0xc8ad7c}
]

function byte(v) { return Math.round(255 * Math.max(0, Math.min(1,v))) }
function pngChunk(tag,data) {
  const length = Buffer.alloc(4), sum = Buffer.alloc(4)
  length.writeUInt32BE(data.length)
  const body = Buffer.concat([Buffer.from(tag),data])
  sum.writeUInt32BE(crc32(body))
  return Buffer.concat([length,body,sum])
}
function atlas({width,height,data}) {
  // Source swatches are linear and rows run from bottom to top.
  const srgb = Array.from({length:256}, (_,n)=>byte(new Color(n/255,0,0).convertLinearToSRGB().r))
  const header=Buffer.alloc(13)
  header.writeUInt32BE(width)
  header.writeUInt32BE(height,4)
  header[8]=8
  header[9]=2
  const scan=Buffer.alloc((1+3*width)*height)
  let offset=0
  for(let y=height-1;y>=0;y--) {
    offset++
    for(let x=0;x<width;x++) {
      const q=4*(x+y*width)
      for(let c=0;c<3;c++)scan[offset++]=srgb[data[q+c]]
    }
  }
  writeFileSync(new URL('Cloth.png',folder),Buffer.concat([
    Buffer.from([137,80,78,71,13,10,26,10]),pngChunk('IHDR',header),
    pngChunk('IDAT',deflateSync(scan,{level:9})),pngChunk('IEND',Buffer.alloc(0))
  ]))
}

// The satchel hangs in front of the coat, leaving the hand free to swing.
// A convex leather flap, piping, brass clasp and doubled strap read at curb
// distance. Keep the same extents when switching to the silhouette mesh.
function satchel(level) {
  const g=new Tailor(), high=level===3
  const cocoa=0x68402b, seam=0x392114, brass=0xc99551, n=high?22:8
  g.loft(0,cocoa,[
    [-.107,.096,.052,.186,.76,.124],[-.093,.113,.058,.189,1,.124],
    [.071,.11,.054,.185,.91,.124],[.099,.102,.049,.181,.86,.124],
    [.11,.091,.044,.179,.81,.124]
  ],n,{tile:grain})
  const strap=[[-.113,.446,-.071],[-.113,.515,.009],[-.094,.446,.123],
    [-.051,.356,.168],[.018,.238,.166],[.094,.114,.178],[.118,.095,.211]]
  g.cord(0,seam,strap,.0125,high?8:5)
  if(high) {
    g.cord(0,cocoa,strap.map(([x,y,z])=>[x,y,z+.007]),.0075,6)
    const front=(u,v)=>{
      const a=(u-.5)*2.64
      const t=.5-.5*Math.cos(a)
      const y=.021+.039*t+v*(.084-.034*t)
      return [.124+.113*Math.sin(a),y,.186+(.065-.017*v**4)*Math.cos(a),.92+.12*v]
    }
    g.panel(0,0x805137,24,6,front,{tile:grain})
    g.cord(0,seam,Array.from({length:23},(_,i)=>front(i/22,0).slice(0,3)),.0025,4)
    g.box(0,cocoa,.124,.025,.253,.026,.073,.005)
    g.box(0,brass,.124,.016,.259,.027,.021,.005)
    g.box(0,seam,.124,.017,.262,.017,.005,.003)
  }
  return g.finish()
}

// Two lighter overshirts have turned cuffs, exposed forearms and a small
// leather wristwatch. The cuff is fixed to the forearm, leaving the elbow
// blend on the upper sleeve to flex while a speaker gestures.
function overshirt(level) {
  const g=new Tailor(), high=level===3, n=high?14:7
  for(const j of [7,13]) {
    g.loft(j,skin,[
      [-.265,.023,.031,0,.84],[-.241,.026,.034,.002,.94],
      [-.208,.029,.035,.001,1.04],[-.149,.035,.042,.003],
      [-.105,.041,.048,.002,.99],[-.063,.044,.05,0,.68],
      [-.044,.042,.048,0,.43]
    ],n,{tile:pores})
    g.loft(j,coat,[
      [-.086,.048,.054,.001,.61],[-.083,.059,.063,.002,1.32],
      [-.069,.06,.065,.002,1.16],[-.066,.057,.062,.002,.81],
      [-.063,.062,.066,.001,1.42],[-.038,.059,.065,0,1.08]
    ],n,{tile:wool,shape:(v,a)=>{v[1]+=.004*Math.sin(3*a+.27)}})
    if(high&&j===7) {
      g.loft(j,leather,[[-.228,.03,.037,.003],[-.208,.031,.038,.002]],14)
      g.oval(j,0xc49659,-.029,-.218,0,.006,.02,.02,14,9)
      g.oval(j,0x293439,-.031,-.218,0,.006,.017,.017,14,9)
      g.cord(j,0xe6d6a5,[[-.037,-.212,.007],[-.038,-.218,0],[-.037,-.229,-.005]],.0012,4)
    }
  }
  return g.finish()
}

function fit(point,bone,style) {
  if(bone===6||bone===7||bone===12||bone===13) {
    const x=bone<12?-.19:.19
    const k=styles[style].feminine?.896:.968
    point.x=x+(point.x-x)*k
    point.z*=k
    point.y-=.007*Math.min(1,Math.max(0,(point.y-.385)*12))
  }
  if(!styles[style].skirt&&(bone===9||bone===10||bone===15||bone===16)) {
    const x=bone<12?-.083:.083
    const k=1-.105*Math.min(1,Math.max(0,(-point.y-.329)*3))
    point.x=x+(point.x-x)*k
    point.z*=k
  }
}

// Subtle pigment variation, more defined eyelids and a softer jawline.
// Keep the brows, mouth and iris on the deforming lid and jaw vertices.
function portrait(point,shade,dye,uv,style) {
  const x=Math.abs(point.x)*1000,y=(point.y-.66)*1000
  const soft=styles[style].feminine
  if(dye===skin||dye===lips) {
    // Atlas row four contains pore and beard swatches.
    uv.x=(soft?0:1)/3+.1667+Math.max(-.15,Math.min(.15,point.x*2))
    uv.y=.875+Math.max(-.113,Math.min(.113,y*.001))
  }
  if(point.z<.05)return
  const bell=(d,s)=>Math.exp(-(d*d)/(s*s))
  if(dye===skin) {
    const eye=bell(x-30,20)*bell(y+3,12)
    const dimple=bell(x-25,8)*bell(y+60,13)
    const cheek=bell(x-44,15)*bell(y+25,11)
    const blush=bell(x-37,24)*bell(y+28,18)
    const shadow=bell(x-13,5.4)*bell(y+39,7)
    shade.multiplyScalar(1-.16*eye-.13*dimple+.075*cheek-.22*shadow)
    shade.g*=1-.11*blush
    shade.b*=1-.09*blush
  }
  if(dye===lips) {
    shade.g*=.76
    shade.b*=.9
  }
  if(soft) {
    point.x*=1-.057*bell(y+81,30)*Math.min(1,(point.z-.05)*34)
    point.z+=.0017*bell(x-40,19)*bell(y+27,12)
  }
  // The lip opening and the corners deform together.
  point.x*=1+.072*bell(y+65,8)*bell(x-17,16)
  point.y-=.0008*bell(y-2,4)*bell(x-29,14)
}

function resident(outfit,style,level) {
  const p=dress({...outfit,style})
  const positions=[], normals=[], colors=[], uvs=[], indices=[]
  const shade=new Color(), point=new Vector3(), edge=new Vector3(), area=new Vector3(), normal=new Vector3()
  const body=costume(p,level), rolled=style===7||style===10
  const accessory=p.bag==='satchel'?satchel(level):equipment(p,level)
  const face=level===3 && refinePortrait(body,style)
  if(face)portraitDyes(p.colors,face.profile)
  const uv=new Vector2()
  for(const g of [body,face&&face.geometry,accessory,rolled&&overshirt(level)]) {
    if(!g)continue
    const base=positions.length/3, a=g.attributes
    const omit=g===body&&face&&face.omit
    const remap=omit&&new Int32Array(a.position.count)
    for(let i=0;i<a.position.count;i++) {
      if(omit&&omit[i])continue
      if(remap)remap[i]=positions.length/3
      const bone=a.cut.getX(i), other=a.cut.getY(i), weight=a.cut.getZ(i), dye=a.cut.getW(i)
      uv.fromBufferAttribute(a.uv,i)
      shade.fromBufferAttribute(a.color,i).multiply(p.colors[dye])
      point.fromBufferAttribute(a.position,i)
      if(rolled&&g===body&&(bone===6||bone===12)&&point.y<.144)
        point.y=.144+.27*(point.y-.144)
      fit(point,bone,style)
      if(bone===1&&level===3) {
        if(face)faceFinish(point,shade,dye,uv,face.profile)
        else portrait(point,shade,dye,uv,style)
      }
      const neck=face&&bone===0&&dye===skin&&point.y>.49
      if(neck)neckFinish(point,shade)
      normal.fromBufferAttribute(a.normal,i)
      if(normal.lengthSq()<1e-8)normal.set(0,1,0)
      if(face&&(bone===1||neck))sculptPortrait(point,normal,face.profile,neck,dye)
      point.toArray(positions,positions.length)
      normal.toArray(normals,normals.length)
      shade.convertLinearToSRGB()
      const u=uv.x, v=uv.y
      if(!(bone>=0&&bone<20&&other>=0&&other<20&&weight>=0&&weight<=1&&u>=0&&v>=0&&u<1&&v<1))
        throw Error('Invalid skin data for '+style)
      // PD01 is unmodified. Integer UV parts store two joints. The alpha
      // byte stores the second influence. Decode both before GPU upload.
      uvs.push(u+bone,v+other)
      colors.push(byte(shade.r),byte(shade.g),byte(shade.b),byte(weight))
    }
    for(let i=0;i<g.index.count;i+=3) {
      if(rolled&&g===body) {
        // Drop the old closed cuff and its buttons.
        const joint=g.attributes.cut.getX(g.index.getX(i))
        if(joint===7||joint===13)continue
      }
      const ia=g.index.getX(i), ib=g.index.getX(i+1), ic=g.index.getX(i+2)
      if(omit) {
        if(omit[ia]!==omit[ib]||omit[ia]!==omit[ic])throw Error('Portrait cuts must retain whole panels')
        if(omit[ia])continue
      }
      const a=remap?remap[ia]:base+ia, b=remap?remap[ib]:base+ib, c=remap?remap[ic]:base+ic
      point.fromArray(positions,3*a)
      area.fromArray(positions,3*b).sub(point).cross(edge.fromArray(positions,3*c).sub(point))
      normal.fromArray(normals,3*a).add(point.fromArray(normals,3*b)).add(edge.fromArray(normals,3*c))
      // Exclude zero-area poles and coincident seams in the parametric tailoring.
      if(Math.abs(area.dot(normal))>1e-12)indices.push(a,b,c)
    }
  }
  return {name:'Passerby '+style+' '+level,part:'resident'+style,texture:'Crowd/Cloth',
    smoothness:.14,doubleSided:true,positions,normals,colors,uvs,indices}
}
function fittedResident(outfit, style, level) {
  if (style !== NEAR_STYLE) return resident(outfit, style, level)
  // Use the same slate wool dye at both distances.
  const fitted = {...outfit, coat:0x4e5e66}
  return refine(resident(fitted, style, level), style, level, dress({...fitted, style}), true)
}
atlas(swatches().image)
writePack(fileURLToPath(new URL('Residents.bytes',folder)),
  outfits.flatMap((outfit, style) => [3, 2].map(level => fittedResident(outfit, style, level))))
