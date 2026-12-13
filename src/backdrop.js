import * as T from 'three'
import { paint, map, panels } from './quay.js'

// Once the river bends away, the houses, wooded slopes and occasional
// cathedral are distant enough to share a painted elevation. Two of the
// three strips cross the water behind the bridges, concealing the point
// where the ferry starts a new trip. The sky itself is always live.
export const bendNorth = -186, bendSouth = 316
const east = 400, width = 768, height = 88
export const ridgeBounds = { left:-112,right:east,base:-5.7,top:46 }
const row = 288, atlasWidth = 1792
const windowBlue = '#1b34f9'

function paintHill(ctx,which,rand) {
  function box(color,x,y,w,h) {
    ctx.fillStyle=color
    ctx.fillRect(x,y,w,h)
  }
  function round(color,x,y,w,h) {
    ctx.fillStyle=color
    ctx.beginPath()
    ctx.ellipse(x,y,w,h,0,0,Math.PI*2)
    ctx.fill()
  }
  function polygon(color,points) {
    ctx.fillStyle=color
    ctx.beginPath()
    ctx.moveTo(...points[0])
    for(let i=1;i<points.length;i++) ctx.lineTo(...points[i])
    ctx.fill()
  }
  function roof(color,x,y,w,h,pitch) {
    polygon(color,[[x,y],[x+pitch,y+h],[x+w-pitch,y+h],[x+w,y]])
  }
  function windows(x,y,w,spacing,n,color) {
    for(let k=0;k<n;k++) for(let i=1;i+.5<w;i+=spacing) {
      box(rand()<.18?windowBlue:color,x+i,y+k*2.83,1.08,1.73)
    }
  }
  function shrine(x,y,scale,onion) {
    ctx.save()
    ctx.translate(x,y)
    ctx.scale(scale,scale)
    const copper=onion?'#485a53':'#554d49'
    box('#cfac83',-4,-3,8,21)
    box('#927564',1.64,-3,2.4,21)
    box('#e0d1b3',-4.18,10,8.36,.63)
    for(const s of [-1,1]) {
      box('#605756',s*1.52-.82,11.67,1.43,4.58)
      box('#645954',s*1.52-.82,3.83,1.43,4.1)
    }
    box('#e5dacc',-4.28,17.34,8.56,.68)
    box(copper,-4.41,18,8.82,.57)
    if(onion) {
      round(copper,0,20.55,3.89,3.17)
      polygon(copper,[[-3.4,21.8],[0,26.24],[3.4,21.8]])
      box('#9c8a77',-.92,24,1.84,3.79)
      round(copper,0,27.7,1.34,1.95)
      roof(copper,-1.23,28,2.46,4.52,1.23)
    } else {
      roof(copper,-4.45,18.3,8.9,14.2,4.45)
      for(const s of [-1,1]) {
        box('#d7ba99',s*3.94-.59,17.42,1.18,3.21)
        roof(copper,s*3.94-.98,20.41,1.96,5.02,.98)
      }
    }
    box('#9d875e',-.15,31.72,.3,2.87)
    box('#aa9263',-.85,33.38,1.7,.26)
    ctx.restore()
  }

  const slope=(x,layer)=> {
    const ridge=which===1
      ? 36.3-7.45*Math.cos((x-227)*.039)+3.36*Math.sin(x*.074)
      : 27+7.13*Math.sin(.046*x+which*1.03)+2.22*Math.sin(.106*x+2.42*which)
    return ridge*(1-layer*.43)+1.55*Math.cos((x+12*which)*.186-layer*2.31)
  }
  for(let layer=0;layer<3;layer++) {
    const leaves=['#88836e','#a6a580','#726e56','#b2a065','#987566','#8a734b']
    const tiles=['#7b6254','#ae7357','#a46c53','#844331','#a9502f','#835c44']
    const walls=['#cfb699','#d5c6b3','#e2c29d','#b69a75','#dfc8b7','#b2a292']
    const dark=['#998675','#6d5b54','#493833'][layer]
    const tone=['#a39c89','#8c8568','#726c4c'][layer]
    for(let x=-3;x<=width+3;x+=2) {
      const y=slope(x,layer)
      box(tone,x,-10,2.28,y+10.1)
      const r=1.27+rand()*1.93
      round(tone,x,y,r,r*.86)
      for(let j=0;j<4;j++) {
        const h=rand()*3.77
        round(leaves[rand()*6|0],x+rand()*2.2,y+h-.94,.54+rand()*.63,.68+rand()*1.37)
      }
    }
    if(!layer&&which===0) {
      // A long cathedral nave high on the wooded northern ridge.
      const x=582,y=slope(x,0)+5.2
      box('#bb9b7c',x-24,y-13,48,22)
      roof('#5b5148',x-25,y+8.8,50,8.94,4.22)
      for(let i=-21;i<23;i+=2.95) {
        box('#62574a',x+i-.85,y-3,1.68,9.37)
        roof('#7b6552',x+i-1.11,y+7.39,2.22,6.11,1.11)
      }
      shrine(x+21,y,.928,false)
      shrine(x+13,y,.9,false)
      shrine(x-12,y,1.18,true)
    }
    if(!layer&&which===2)shrine(542,slope(542,0),1.04,true)
    if(layer===1&&which===1) {
      for(const x of [96,523,612]) shrine(x,slope(x,1),1.19,x!==612)
    }
    for(let x=-2;x<width;) {
      const w=9+rand()*17
      const h=3+rand()*7.8
      const y=slope(x+w*.5,layer)-5+h
      if(rand()<.83||layer===2) {
        const tint=walls[rand()*6|0]
        box(tint,x,y-h-5,w,h+5)
        box(dark,x+w*.823,y-h-5,w*.177,h+5)
        windows(x,y-8.57,w,2.56,3,dark)
        box(tint,x-.22,y-.52,w+.44,.64)
        const rise=2.12+rand()*3.09
        roof(tiles[rand()*6|0],x-.22,y,w+.44,rise,rand()*3)
        box(tint,x+w*.61,y+rise*.6,.89,rise*.55+1.24)
        box(dark,x+w*.61-.106,y+rise*1.15+1.18,1.11,.29)
        if(rand()<.42) {
          const g=x+w*.42
          box(tint,g-1.52,y,3.04,1.87)
          box(dark,g-.54,y+.31,1.08,1.26)
          roof('#805341',g-1.74,y+1.81,3.48,1.54,1.74)
        }
      }
      x+=w-.39
    }
    // Aerial perspective is very soft by the time the hill crosses town.
    ctx.save()
    ctx.globalCompositeOperation='source-atop'
    ctx.globalAlpha=layer===0?.37:layer===1?.19:.076
    box('#cbb8a4',0,-8,width,height)
    ctx.restore()
  }
  box('#6b6053',0,-8,width,10.48)
  box('#aa9579',0,2.33,width,.61)
  for(let x=0;x<width;x+=9.7) {
    const r=2.41+rand()*1.61,h=7+rand()*5.13
    box('#56483a',x-.15,2.77,.3,h)
    const base=rand()>.26?'#686742':'#967343'
    round(base,x,h,r*.91,r*1.04)
    for(let i=0;i<16;i++) {
      const t=i*.395
      const k=r*(.62+rand()*.41)
      const w=rand()*.68+.59
      round(i<6?'#837949':base,x+Math.cos(t)*k,h+Math.sin(t)*k*1.15,w,w*1.34)
    }
    box('#31271f',x+3.41,2.52,.21,4.24)
    box(windowBlue,x+3.13,6.54,.73,.96)
  }
}

export function buildRidgeline(group,twilight) {
  let seed=381649
  const rand=()=>(seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296
  const ctx=paint(atlasWidth,row*3)
  const shore=panels()
  const {left,base}=ridgeBounds
  const corners=[[left,bendNorth],[east,bendNorth],[east,bendSouth],[left,bendSouth]]
  for(let i=0;i<3;i++) {
    ctx.save()
    ctx.beginPath()
    ctx.rect(0,i*row,atlasWidth,row)
    ctx.clip()
    ctx.translate(0,row*(i+1)-1)
    ctx.scale(atlasWidth/width,-(row-2)/height)
    ctx.translate(0,8)
    paintHill(ctx,i,rand)
    ctx.restore()
    const [x0,z0]=corners[i],[x1,z1]=corners[i+1]
    const top=i===1 ? 61 : ridgeBounds.top
    shore.quad([x0,base,z0],[x1,base,z1],[x1,top,z1],[x0,top,z0],0,1,(2-i)/3+1/(3*row),(3-i)/3-10/(3*row))
  }
  const mat=new T.MeshBasicMaterial({map:map(ctx),side:T.DoubleSide,alphaTest:.47})
  mat.onBeforeCompile=shader=>{
    shader.uniforms.uTwilight=twilight
    shader.fragmentShader='uniform float uTwilight;\n'+shader.fragmentShader.replace(
      '#include <map_fragment>',`
        #include <map_fragment>
        vec3 wall=diffuseColor.rgb;
        float windowMask=smoothstep(.011,.62,wall.b-wall.g*1.15);
        wall.b=min(wall.b,wall.g);
        wall*=mix(vec3(.86,.81,.78),vec3(.049,.074,.121),uTwilight);
        diffuseColor.rgb=wall+vec3(1.,.51,.19)*uTwilight*windowMask*1.33;
      `)
  }
  shore.finish(group,mat,'Prague · roofs and wooded hills beyond the river')
  return mat.map
}
