import { MathUtils } from 'three'
import { parkHeight } from './park-walk.js'
import { walkLimits, onPavement, headingTo, wrap } from './city.js'

const { clamp, damp } = MathUtils
const RADIUS = .29
const WALK = 3.5
const RUN = 6.6
const STICK_RANGE = 42

// Push the player's circular footprint away from the closest point of each box.
// Moving along the remaining tangent lets the player slide past cars and posts.
function resolve(position, solids, district) {
  const limits=district?walkLimits:{minX:-7.8,maxX:7.8,minZ:-53,maxZ:53}
  position.x = clamp(position.x, limits.minX,limits.maxX)
  position.z = clamp(position.z, limits.minZ,limits.maxZ)
  for (const { x, z, hx, hz } of solids) {
    if(Math.abs(position.x-x)>=hx+RADIUS||Math.abs(position.z-z)>=hz+RADIUS)continue
    const dx = position.x - clamp(position.x, x - hx, x + hx)
    const dz = position.z - clamp(position.z, z - hz, z + hz)
    const d2 = dx * dx + dz * dz
    if (d2 >= RADIUS * RADIUS) continue
    if (d2 > 0) {
      const push = RADIUS / Math.sqrt(d2) - 1
      position.x += dx * push
      position.z += dz * push
    } else {
      // A moving obstacle can advance between updates. Escape by its nearest face.
      if (hx - Math.abs(position.x - x) < hz - Math.abs(position.z - z)) {
        position.x = x + (position.x < x ? -1 : 1) * (hx + RADIUS)
      } else {
        position.z = z + (position.z < z ? -1 : 1) * (hz + RADIUS)
      }
    }
  }
}

function createStick() {
  const ring = document.createElement('div')
  const knob = document.createElement('div')
  ring.style.cssText = `position:fixed;z-index:5;pointer-events:none;translate:-50% -50%;
    display:grid;place-items:center;width:98px;height:98px;border-radius:50%;
    background:#11182160;border:1px solid #fff9;box-shadow:0 2px 16px #0003`
  knob.style.cssText = `width:38px;height:38px;border-radius:50%;background:#fff9;
    border:2px solid #fffc;box-shadow:0 2px 10px #0004`
  ring.append(knob)
  return { ring, knob }
}

export function createControls(camera, canvas, solids, { interact, pause, restart, unlockAudio, district=false, orbit=()=>{} }) {
  const keys = new Set()
  const position = camera.position
  const { ring, knob } = createStick()
  let active = true, driving=false, tappedSteer=0, tappedHorn=false
  let yaw, pitch, vx, vz, stride, height
  let look, stick, guide
  let stickX = 0, stickY = 0
  canvas.style.touchAction = 'none'

  function release(id) {
    if (stick?.id === id) {
      stick = null
      stickX = stickY = 0
      ring.remove()
    }
    if (look?.id === id) look = null
    if (canvas.hasPointerCapture(id)) canvas.releasePointerCapture(id)
  }

  const touchKeys=new Set()
  function clear() {
    keys.clear()
    touchKeys.clear()
    tappedSteer=0
    tappedHorn=false
    vx = vz = 0
    if (stick) release(stick.id)
    if (look) release(look.id)
  }

  function reset() {
    clear()
    guide=null
    yaw = stride = 0
    pitch = .075
    height = 1.67
    position.set(-2.2, height, 38)
    camera.rotation.set(pitch, yaw, 0, 'YXZ')
  }

  function setActive(value) {
    active = value
    if (!active) clear()
  }

  function tap(code){
    if(!driving)return
    if(code==='KeyA'||code==='ArrowLeft')tappedSteer=-1
    if(code==='KeyD'||code==='ArrowRight')tappedSteer=1
    if(code==='KeyG')tappedHorn=true
  }
  window.addEventListener('keydown', e => {
    if (e.altKey || e.ctrlKey || e.metaKey) return
    if (e.target.matches?.('input,textarea,[contenteditable=true]') && e.code!=='Escape' && e.code!=='KeyP') return
    if (e.code === 'Space' && e.target.closest?.('button')) return
    if (e.code === 'Space' || e.code.startsWith('Arrow')) e.preventDefault()
    if (e.repeat) return
    if (e.code === 'Escape' || e.code === 'KeyP') return pause()
    if (e.code === 'KeyR') return restart()
    if (!active) return
    if (e.code === 'KeyE' || (e.code === 'Space' && !driving)) return interact()
    tap(e.code)
    keys.add(e.code)
  })
  window.addEventListener('keyup', e => keys.delete(e.code))
  window.addEventListener('blur', clear)
  const firstInput = new AbortController()
  function unlock() {
    firstInput.abort()
    unlockAudio()
  }
  window.addEventListener('keydown', unlock, { signal: firstInput.signal })
  window.addEventListener('pointerdown', unlock, { signal: firstInput.signal })

  canvas.addEventListener('pointerdown', e => {
    if (!active || e.button !== 0) return
    const pointer = { id: e.pointerId, x: e.clientX, y: e.clientY }
    const bounds = canvas.getBoundingClientRect()
    if (!driving && e.pointerType === 'touch' && e.clientX < bounds.left + bounds.width * .44) {
      if (stick) return
      stick = pointer
      ring.style.left = stick.x + 'px'
      ring.style.top = stick.y + 'px'
      knob.style.transform = ''
      document.body.append(ring)
    } else {
      if (look) return
      look = pointer
    }
    canvas.setPointerCapture(pointer.id)
  })

  canvas.addEventListener('pointermove', e => {
    if (e.pointerId === stick?.id) {
      const dx = e.clientX - stick.x, dy = e.clientY - stick.y
      const scale = Math.max(STICK_RANGE, Math.hypot(dx, dy))
      stickX = dx / scale
      stickY = dy / scale
      knob.style.transform = `translate(${stickX * STICK_RANGE}px,${stickY * STICK_RANGE}px)`
    } else if (e.pointerId === look?.id) {
      const sensitivity = e.pointerType === 'touch' ? .006 : .004
      const dx=(e.clientX - look.x) * sensitivity
      const dy=(e.clientY - look.y) * sensitivity
      if(driving) orbit(dx,dy)
      else {
        if(dx)guide=null
        yaw -= dx
        pitch = clamp(pitch - dy, -1.32, 1.32)
      }
      look.x = e.clientX
      look.y = e.clientY
    }
  })
  for (const event of ['pointerup', 'pointercancel', 'lostpointercapture']) {
    canvas.addEventListener(event, e => release(e.pointerId))
  }

  function eyeLevel(p){
    if(!district)return Math.abs(p.x)>5?1.82:1.67
    return 1.67+(parkHeight(p)??(onPavement(p)?.15:0))
  }
  function startWalking(p,heading,route=null){
    clear()
    driving=false
    guide=route
    yaw=-heading
    pitch=.015
    stride=0
    height=eyeLevel(p)
    position.set(p.x,height,p.z)
    camera.rotation.set(pitch,yaw,0,'YXZ')
  }
  function setDriving(value){
    clear()
    guide=null
    driving=value
  }
  function pressed(code){
    return keys.has(code)||touchKeys.has(code)
  }
  function command(consume=false){
    // Retain a quick tap between animation frames until the simulation sees it.
    const queued=tappedSteer, horn=tappedHorn||pressed('KeyG')
    if(consume){tappedSteer=0;tappedHorn=false}
    return {
      gas: +(pressed('KeyW')||pressed('ArrowUp')),
      stop: +(pressed('KeyS')||pressed('ArrowDown')),
      steer: +(pressed('KeyD')||pressed('ArrowRight')) - (pressed('KeyA')||pressed('ArrowLeft')) || queued,
      handbrake: pressed('Space'),
      rear: pressed('KeyB'),
      horn,
      looking: !!look
    }
  }
  function bindTouch(button,code){
    const down=new Set()
    button.addEventListener('pointerdown',e=>{
      if(!active)return
      e.preventDefault()
      button.setPointerCapture(e.pointerId)
      down.add(e.pointerId)
      tap(code)
      touchKeys.add(code)
      button.classList.add('held')
    })
    for(const event of ['pointerup','pointercancel','lostpointercapture']){
      button.addEventListener(event,e=>{
        down.delete(e.pointerId)
        if(!down.size){
          touchKeys.delete(code)
          button.classList.remove('held')
        }
      })
    }
  }
  function update(dt) {
    if (!active || driving || dt <= 0) return 0
    const turn = keys.has('ArrowLeft') - keys.has('ArrowRight')
    const tilt = Math.hypot(stickX, stickY)
    const gain = Math.max(0, tilt - .09) / .91 / (tilt || 1)
    const right = keys.has('KeyD') - keys.has('KeyA') + stickX * gain
    const back = (keys.has('KeyS') || keys.has('ArrowDown'))
      - (keys.has('KeyW') || keys.has('ArrowUp')) + stickY * gain
    const sprint = keys.has('ShiftLeft') || keys.has('ShiftRight') || tilt > .85
    const speed = (sprint ? RUN : WALK) / Math.max(1, Math.hypot(right, back))
    if(turn||Math.abs(right)>.01||back>0)guide=null
    let distance = 0
    // Keep individual steps shorter than the player radius even at low frame rates.
    const steps = Math.ceil(Math.min(.25, dt) * 60)
    const step = Math.min(.25, dt) / steps
    for (let i = 0; i < steps; i++) {
      // A parking angle of only a few degrees can put an otherwise straight
      // walk into a pillar. Follow the centre of the gate while the player
      // holds forward. Any look, turn or sidestep gives them full control.
      if(guide&&back<0){
        const {from,to}=guide
        const dx=to.x-from.x, dz=to.z-from.z
        const length=Math.hypot(dx,dz)
        const along=((position.x-from.x)*dx+(position.z-from.z)*dz)/length
        if(along>=length-1.6)guide=null
        else{
          const lead=clamp((along+1.55)/length,0,1)
          const target={x:from.x+dx*lead,z:from.z+dz*lead}
          yaw+=wrap(-headingTo(position,target)-yaw)*(1-Math.exp(-11*step))
        }
      }
      yaw += turn * step * 2.15
      const c = Math.cos(yaw), s = Math.sin(yaw)
      vx = damp(vx, speed * (right * c + back * s), 16, step)
      vz = damp(vz, speed * (back * c - right * s), 16, step)
      const { x, z } = position
      position.x += vx * step
      position.z += vz * step
      resolve(position, solids, district)
      distance += Math.hypot(position.x - x, position.z - z)
      height = damp(height, eyeLevel(position), 16, step)
    }
    stride += distance * 3.8
    position.y = height + .022 * Math.sin(stride) * Math.min(1, distance / dt / WALK)
    camera.rotation.set(pitch, yaw, 0, 'YXZ')
    return distance
  }

  reset()
  const updateLook=()=>camera.rotation.set(pitch,yaw,0,'YXZ')
  return { update, updateLook, reset, setActive, setDriving, startWalking, command, bindTouch }
}
