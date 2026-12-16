// Offline Three.js views of baked PD01 packs around Plzeňská 23/2 and 232/4.
// Not a Unity capture: lighting approximates PragueSurface for exposure only.
import * as T from 'three'

const base = '/unity/Assets/PragueDrive/Resources/'
let scene, renderer, eye
const night = {value: false}

async function texture(name) {
  for (const ext of ['.png', '.jpg']) {
    const response = await fetch(base + name + ext)
    if (!response.ok || !(response.headers.get('content-type') || '').startsWith('image')) continue
    const map = await new T.TextureLoader().loadAsync(base + name + ext)
    map.colorSpace = T.SRGBColorSpace
    map.wrapS = map.wrapT = T.RepeatWrapping
    map.anisotropy = 8
    return map
  }
  throw Error('Missing texture ' + name)
}

// Blue hour terms from PragueSurface.Interior(): shop panes (V .5-.75)
// add tungsten light through the pane mask, fascia signs (V .4375-.5) glow.
function facadeNight(material) {
  material.onBeforeCompile = s => {
    s.uniforms.night = night
    s.fragmentShader = 'uniform bool night;\n' + s.fragmentShader.replace('#include <emissivemap_fragment>', `
      #include <emissivemap_fragment>
      if (night) {
        vec4 texel = texture2D(map, vMapUv);
        float glass = 1. - smoothstep(.16, .89, texel.a);
        vec3 paint = diffuseColor.rgb;
        if (vMapUv.y >= .5 && vMapUv.y < .75) totalEmissiveRadiance += paint*vec3(1., .61, .295)*2.32*glass;
        else if (vMapUv.y >= .4375 && vMapUv.y < .5) totalEmissiveRadiance += paint*vec3(.66, .48, .31);
      }`)
  }
}

// Unlit batches keep their baked colour; warm lamp colours are boosted at blue hour.
function unlitNight(material) {
  material.onBeforeCompile = s => {
    s.uniforms.night = night
    s.fragmentShader = 'uniform bool night;\n' + s.fragmentShader.replace('#include <color_fragment>', `
      #include <color_fragment>
      if (night && diffuseColor.r > .9 && diffuseColor.g > .38 && diffuseColor.b > .13) diffuseColor.rgb *= vec3(5.8, 2.33, .73);`)
  }
}

export async function load(urls, center, radius) {
  scene = new T.Scene()
  const maps = new Map()
  for (const url of urls) {
    const raw = await new Response((await fetch(url)).body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()
    if (new TextDecoder().decode(raw.slice(0, 4)) !== 'PD01') throw Error('Bad pack ' + url)
    let pos = 8 + new DataView(raw).getUint32(4, true)
    const {batches} = JSON.parse(new TextDecoder().decode(raw.slice(8, pos)))
    const read = (Type, n) => { const start = pos; pos += n*Type.BYTES_PER_ELEMENT; return new Type(raw.slice(start, pos)) }
    for (const item of batches) {
      const {nv, ni, mode} = item
      const points = read(Float32Array, nv*3), normals = read(Float32Array, nv*3)
      const uvs = item.hasUV ? read(Float32Array, nv*2) : null
      const colors = item.hasColor ? read(Uint8Array, nv*4) : null
      const index = read(Uint32Array, ni)
      // Keep only triangles near the frontage to bound the draw cost.
      const kept = []
      for (let i = 0; i < ni; i += 3) {
        const a = index[i]*3
        if (Math.hypot(points[a]-center[0], points[a+2]-center[1]) < radius) kept.push(index[i], index[i+2], index[i+1])
      }
      if (!kept.length) continue
      const rgb = new Float32Array(nv*4), tone = new T.Color()
      for (let i = 0; i < nv; i++) {
        points[i*3+2] *= -1
        normals[i*3+2] *= -1
        if (colors) {
          tone.setRGB(colors[i*4]/255, colors[i*4+1]/255, colors[i*4+2]/255).convertSRGBToLinear().toArray(rgb, i*4)
          rgb[i*4+3] = colors[i*4+3]/255
        } else rgb.fill(1, i*4, i*4+4)
      }
      const g = new T.BufferGeometry()
      g.setAttribute('position', new T.BufferAttribute(points, 3))
      g.setAttribute('normal', new T.BufferAttribute(normals, 3))
      g.setAttribute('color', new T.BufferAttribute(rgb, 4))
      if (uvs) g.setAttribute('uv', new T.BufferAttribute(uvs, 2))
      g.setIndex(kept)
      if (item.texture && !maps.has(item.texture)) maps.set(item.texture, await texture(item.texture))
      const options = {map: maps.get(item.texture) ?? null, vertexColors: true,
        transparent: mode === 'glass', depthWrite: mode !== 'glass', alphaTest: mode === 'cutout' ? .47 : 0,
        side: item.doubleSided ? T.DoubleSide : T.FrontSide}
      let material
      if (mode === 'unlit') { material = new T.MeshBasicMaterial(options); unlitNight(material) }
      else {
        material = new T.MeshStandardMaterial({...options, roughness: 1-item.smoothness, metalness: item.metallic})
        if (item.texture === 'Smichov/FacadeBays') facadeNight(material)
      }
      if (mode === 'glass') material.opacity = 1
      const mesh = new T.Mesh(g, material)
      mesh.castShadow = mode !== 'glass'
      mesh.receiveShadow = true
      scene.add(mesh)
    }
  }
  return scene.children.length
}

export function setup(width, height) {
  renderer = new T.WebGLRenderer({antialias: true, preserveDrawingBuffer: true})
  renderer.setSize(width, height)
  renderer.toneMapping = T.ACESFilmicToneMapping
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = T.PCFSoftShadowMap
  document.body.style.margin = 0
  document.body.append(renderer.domElement)
  eye = new T.PerspectiveCamera(60, width/height, .05, 400)
}

let lights = []
export function light(blueHour) {
  for (const l of lights) scene.remove(l)
  night.value = blueHour
  const sun = new T.DirectionalLight('#ffe3b5', blueHour ? .05 : 2.45)
  sun.position.set(-40, 60, 50)
  sun.target.position.set(-25, 0, -20)
  sun.castShadow = !blueHour
  Object.assign(sun.shadow.camera, {top: 70, bottom: -70, left: -70, right: 70, near: .1, far: 220})
  sun.shadow.mapSize.set(2048, 2048)
  sun.shadow.normalBias = .02
  const sky = new T.HemisphereLight(blueHour ? '#2b3c5c' : '#fff8eb', blueHour ? '#0b0d12' : '#d8bc99', blueHour ? .35 : 1.5)
  lights = [sun, sun.target, sky]
  scene.add(...lights)
  scene.background = new T.Color(blueHour ? '#1b2536' : '#c1d9e8')
  scene.fog = new T.FogExp2(blueHour ? '#202a3a' : '#fae3c2', blueHour ? .006 : .004)
  renderer.toneMappingExposure = blueHour ? 1.25 : 1.0
}

// Positions in Unity metres (+Z north); Three's Z is mirrored here.
export function shot(from, to, fov) {
  eye.position.set(from[0], from[1], -from[2])
  eye.lookAt(to[0], to[1], -to[2])
  eye.fov = fov
  eye.updateProjectionMatrix()
  renderer.render(scene, eye)
}
