import * as T from 'three'

// One small tile stores rough chalk, weathered patches and smooth mineral
// streaks. Wrap the interpolation lattice too, so no seam crosses a façade.
let texture
export function patinaMap() {
  if(texture)return texture
  const side=384
  const field=new Float32Array(side*side*4)
  let seed=67081
  const rand=()=>(seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296
  function layer(sx,sy,r,g,b){
    const width=side/sx,height=side/sy
    const values=Float32Array.from({length:width*height},()=>rand()-.5)
    for(let y=0;y<side;y++){
      const row=Math.floor(y/sy)
      const bottom=row*width,top=(row+1)%height*width
      let v=y/sy-row
      v*=v*(3-2*v)
      for(let x=0;x<side;x++){
        const a=Math.floor(x/sx),next=(a+1)%width
        let u=x/sx-a
        u*=u*(3-2*u)
        const value=(1-v)*((1-u)*values[bottom+a]+u*values[bottom+next])+
          v*((1-u)*values[top+a]+u*values[top+next])
        const index=(y*side+x)*4
        field[index]+=value*r
        field[index+1]+=value*g
        field[index+2]+=value*b
      }
    }
  }
  layer(96,96,.19,.54,0)
  layer(48,48,.23,.46,0)
  layer(16,16,.21,.33,0)
  layer(12,64,.08,0,.49)
  layer(4,48,.06,0,.51)
  layer(2,32,0,0,.26)
  layer(8,8,.27,.25,0)
  layer(4,4,.32,.21,0)
  layer(2,2,.38,.16,.12)
  const data=new Uint8ClampedArray(field.length)
  for(let i=0;i<field.length;i+=4){
    const grain=rand()-.5
    data[i]=128+255*(field[i]+grain*.49)
    data[i+1]=128+255*(field[i+1]+grain*.135)
    data[i+2]=128+255*(field[i+2]+grain*.115)
    data[i+3]=255
  }
  texture=new T.DataTexture(new Uint8Array(data.buffer),side,side)
  texture.wrapS=texture.wrapT=T.RepeatWrapping
  texture.magFilter=T.LinearFilter
  texture.minFilter=T.LinearMipmapLinearFilter
  texture.generateMipmaps=true
  texture.anisotropy=4
  texture.needsUpdate=true
  return texture
}

// World-space limewash continues across individual blocks, windowsills
// and piers. The street is dampest just over the stone skirt of each house.
export function addLimewash(shader,scale='1.0'){
  shader.uniforms.patina={value:patinaMap()}
  shader.vertexShader=`
    varying vec2 renderWall;
  `+shader.vertexShader.replace('#include <begin_vertex>',`
    #include <begin_vertex>
    vec4 wallPosition=vec4(position,1.);
    #ifdef USE_INSTANCING
      wallPosition=instanceMatrix*wallPosition;
    #endif
    wallPosition=modelMatrix*wallPosition;
    renderWall=vec2(wallPosition.x+wallPosition.z,wallPosition.y);
  `)
  shader.fragmentShader=`
    varying vec2 renderWall;
    uniform sampler2D patina;
  `+shader.fragmentShader.replace('#include <color_fragment>',`
    #include <color_fragment>
    vec3 lime=texture2D(patina,renderWall*.356).rgb;
    float damp=(1.-smoothstep(.59,1.15+.77*lime.g,renderWall.y));
    float leach=smoothstep(.57,.84,lime.b)*(.10+lime.g*.13);
    float exposed=smoothstep(.68,.87,lime.g*.74+lime.r*.26);
    vec3 tint=vec3(.96+.29*(lime.r-.45)+.15*(lime.g-.4));
    tint-=vec3(.83,.94,1.)*(leach+exposed*.32);
    tint-=damp*(vec3(.23,.19,.139)*lime.b+vec3(.135));
    diffuseColor.rgb*=mix(vec3(1.),tint,${scale});
  `)
}
