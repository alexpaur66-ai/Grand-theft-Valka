import test from 'node:test'
import assert from 'node:assert/strict'
import { PerspectiveCamera, Vector3 } from 'three'
import { LapFilm } from '../src/recording.js'
import { directLens, lenses, setLensPose } from '../src/director.js'
import { Vehicle } from '../src/driving.js'
import { Journey, directions } from '../src/journey.js'
import { TurnAssist, bendDirection } from '../src/assist.js'
import { createDuel } from '../src/duel.js'

const dummy={x:0,z:232,speed:5.3,dwell:0}
test('a recording snapshots the two cars and interpolates angles over the short arc',()=>{
  const film=new LapFilm()
  const journey=new Journey('trial')
  journey.started=true
  const gt=new Vehicle(),rs=new Vehicle()
  gt.heading=Math.PI-.1
  film.capture(journey,gt,rs,dummy,21)
  gt.heading=-Math.PI+.1
  rs.speed=18
  film.capture(journey,gt,rs,{...dummy,z:-103},21.1)
  const mid=film.at(.05)
  assert.ok(Math.abs(Math.abs(mid.car.heading)-Math.PI)<1e-6)
  assert.ok(Math.abs(mid.rival.speed-9)<1e-6)
  assert.equal(mid.tram.z,232)
  assert.equal(film.at(-1).rival.speed,0)
  assert.equal(film.at(900).tram.z,-103)
  film.restart()
  gt.x=212
  film.capture(journey,gt,rs,dummy,21.2)
  assert.equal(film.at(.18).car.x,3.2)
  assert.equal(film.at(.2).car.x,212)
})

test('idling and long sessions cannot grow the film indefinitely',()=>{
  const film=new LapFilm()
  const journey=new Journey('trial')
  const gt=new Vehicle()
  for(let i=0;i<900;i++)film.capture(journey,gt,null,dummy,i*.25)
  assert.equal(film.duration,0)
  journey.started=true
  for(let i=900;i<12300;i++)film.capture(journey,gt,null,dummy,i*.25)
  assert.ok(film.trimmed&&film.available)
  assert.ok(film.frames.length<=7200)
  assert.equal(film.at(Infinity).time,12299*.25)
  film.reset()
  assert.equal(film.duration,0)
  assert.equal(film.at(0),null)
})

function duelLap(){
  const film=new LapFilm()
  const assist=new TurnAssist()
  const tram={x:0,z:-1,hx:1.29,hz:7.23,speed:0,dwell:10}
  const solids=[tram],duel=createDuel(null,solids)
  const gt=new Vehicle(),journey=new Journey('duel')
  duel.reset(true)
  const dt=1/60
  for(let t=0;t<=90&&journey.race;t+=dt){
    const {drive,race}=journey.grid.advance(dt)
    const nav=directions(journey,gt,gt)
    const steer=!assist.turn&&nav.turn?.distance<26?bendDirection(nav.turn.type):0
    if(drive)assist.step(drive,gt,{gas:1,steer},nav,solids,{passThrough:true})
    if(tram.dwell>0)tram.dwell-=dt
    else{
      tram.speed=Math.min(5.3,tram.speed+1.55*dt)
      tram.z+=tram.speed*dt
      if(tram.z>232)tram.z=-103
    }
    duel.step(race,gt,journey.elapsed+race)
    journey.tick(race,gt,true)
    film.capture(journey,gt,duel.rival,tram,t)
  }
  assert.ok(journey.finished)
  return film
}

test('all six replay cameras keep the GT in frame and clear the tram through a full duel',()=>{
  const film=duelLap()
  const point=new Vector3()
  for(const aspect of [16/9,.49,2.4]){
    const camera=new PerspectiveCamera(64,aspect,.065,430)
    for(const [view,name] of lenses.entries()){
      let prev
      for(let i=0;i<film.duration*30;i++){
        const t=i/30
        const frame=film.at(t),{car,tram}=frame
        const shot=directLens(frame,t,aspect,view,film)
        setLensPose(camera,shot)
        const at=camera.position
        if(prev&&prev.type===shot.type&&shot.type!=='pass'){
          assert.ok(Math.hypot(at.x-prev.at[0],at.y-prev.at[1],at.z-prev.at[2])<2.55,name+' discontinuity at '+t)
        }
        prev=shot
        assert.ok(at.y>3.97||Math.abs(tram.z-at.z)>7.5||Math.abs(tram.x-at.x)>1.56,name+' entered tram at '+t)
        const c=Math.cos(car.heading),s=Math.sin(car.heading)
        for(let k=0;k<8;k++){
          const side=k&1?.91:-.91,along=k&2?2.12:-2.12
          point.set(car.x+c*side+s*along,k&4?.05:1.3,car.z+s*side-c*along).project(camera)
          assert.ok(Math.max(Math.abs(point.x),Math.abs(point.y))<1&&point.z<1,name+' lost GT at '+t)
        }
      }
    }
  }
})

test('front, chase and crane lenses compose both cars during the overtake',()=>{
  const film=duelLap()
  const point=new Vector3(),aspect=16/9
  const camera=new PerspectiveCamera(64,aspect,.065,430)
  let passes=0
  for(let i=0;i<film.duration*30;i++){
    const t=i/30
    const frame=film.at(t),{car,rival}=frame
    if(!rival?.active||Math.hypot(rival.x-car.x,rival.z-car.z)>8)continue
    passes++
    for(const name of ['Front','Chase','Crane']){
      const shot=directLens(frame,t,aspect,lenses.indexOf(name),film)
      setLensPose(camera,shot)
      const c=Math.cos(rival.heading),s=Math.sin(rival.heading)
      for(let k=0;k<8;k++){
        const side=k&1?.91:-.91,along=k&2?2.12:-2.12
        point.set(rival.x+c*side+s*along,k&4?.05:1.3,rival.z+s*side-c*along).project(camera)
        assert.ok(Math.max(Math.abs(point.x),Math.abs(point.y))<1&&point.z<1,name+' lost the RS at '+t)
      }
    }
  }
  assert.ok(passes>=60)
})
