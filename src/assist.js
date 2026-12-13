import { avenues, distance, headingTo, headingVector, wrap, clamp } from './city.js'

const { abs, max, min, cos, sin, PI }=Math
export const queueRange=34
export const bendDirection=type=>type==='right'?1:type==='left'?-1:0

// A short tap in the indicated direction queues one turn only. It never
// supplies throttle. An opposite steering input, reverse or handbrake
// cancels the queued input and immediately hands back manual control.
export class TurnAssist {
  reset(){
    this.turn=null
    this.release=0
    this.following=false
    this.autoHold=false
  }
  constructor(){this.reset()}
  step(dt,car,command,nav,solids,{enabled=true,passThrough=false}={}){
    if(!enabled){
      this.reset()
      car.update(dt,{...command,align:false},solids)
      return
    }
    const input={...command}
    const {turn,points,goal}=nav
    const dir=bendDirection(turn?.type)
    if(input.steer!==this.release)this.release=0
    if(this.release)input.steer=0
    if(input.handbrake||car.reversing||!goal){
      this.reset()
      car.update(dt,input,solids)
      return
    }
    let limit=turn?.type==='arrive'&&passThrough?null:turn
    if(this.turn&&input.steer===-this.turn.dir)this.reset()
    if(!this.turn&&dir&&dir===input.steer&&turn.distance<=queueRange&&points.length>=3){
      const angle=headingTo(points[0],points[1])
      if(abs(wrap(angle-car.heading))<.46){
        this.turn={dir,corner:points[1],start:angle,end:angle+dir*PI/2,turning:false}
      }
    }
    let yieldDistance=Infinity
    if(this.turn){
      const {corner,dir,start,end}=this.turn
      const d=(corner.x-car.x)*sin(start)-(corner.z-car.z)*cos(start)
      const lateral=(car.x-corner.x)*cos(start)+(car.z-corner.z)*sin(start)
      // Turn around the inside curb on a right bend. A left bend crosses
      // the other lane so it needs a larger arc to finish in the right lane.
      // The GT's front left corner sweeps over the near rail before the
      // wheels straighten. Start a little earlier on the turn onto the tram
      // street. At walking speed the tighter turning circle already clears it.
      const ontoTracks=dir>0&&corner.x===avenues[0]&&abs(cos(end))>.99
      const extra=ontoTracks?clamp((car.speed-5)*.2,0,.32):0
      const lead=dir===1?7.2+extra:7.8
      // A left turn crosses the oncoming lane. Choose a gap *before*
      // committing to the arc so a slow GT won't stop broadside on it.
      if(dir<0&&!this.turn.turning){
        const {x:fx,z:fz}=headingVector(start)
        for(const b of solids){
          if(!b.traffic||!b.ahead||distance(b,corner)>58)continue
          const x=b.x-corner.x,z=b.z-corner.z
          const side=-x*fz+z*fx
          const ahead=x*fx+z*fz
          if(side< -7||side>-.5||cos(b.ahead(0).h-start)>-.74)continue
          const crossingTime=3.45+max(0,d-lead)/max(3,car.speed)
          if(ahead> -5.3&&ahead<3.6+b.speed*crossingTime){
            yieldDistance=d-lead-3.1
            break
          }
        }
      }
      if(d<lead&&yieldDistance===Infinity)this.turn.turning=true
      const error=dir*wrap(end-car.heading)
      limit={type:'bend',distance:max(d,0)}
      input.steer=0
      if(this.turn.turning){
        if(error<.195){
          this.release=command.steer===dir?dir:0
          this.turn=null
        }else if(dir===1)input.steer=dir
        else input.steer=dir*.41
      }else if(abs(lateral)<5){
        input.steer=clamp(wrap(start-car.heading)*1.6,-.36,.36)
      }
      if(distance(car,corner)>queueRange+4||error>2.3)this.reset()
    }

    // Holding the brake at a story stop should leave enough time to read
    // the choices. Release and press it again to select reverse normally.
    if(!command.stop)this.autoHold=false
    else if(!passThrough&&distance(car,goal)<10&&car.speed>.28)this.autoHold=true
    if(this.autoHold&&car.speed<.24){
      input.stop=input.gas=0
      input.handbrake=true
    }

    // Predict cross traffic through a junction as well as an occupied
    // lane ahead. Keep a buffer until the other car clears the crossing.
    this.following=false
    if(abs(input.steer)<.02&&!this.turn?.turning&&car.speed>=0){
      const {x:fx,z:fz}=headingVector(car.heading)
      let clear=yieldDistance
      for(const b of solids){
        if(!b.traffic||distance(b,car)>54)continue
        const reach=abs(fx)*b.hx+abs(fz)*b.hz
        const width=abs(fz)*b.hx+abs(fx)*b.hz
        const dx=b.x-car.x,dz=b.z-car.z
        const ahead=fx*dx+fz*dz
        const side=abs(fz*dx-fx*dz)
        if(ahead<0)continue
        if(side<width+1.12)clear=min(clear,ahead-reach-4.25)
        if(!b.ahead||side>22)continue
        // Keep the entire crossing clear for a car turning through our lane.
        // Oncoming traffic moves closer as it turns. Yielding only at the
        // first overlap can leave our bonnet blocking its exit.
        const cross=cos(b.ahead(0).h-car.heading)<.45
        if(!cross&&side<1.6)continue
        for(let i=1;i<=9;i++){
          const t=i*.33
          const q=b.ahead(t)
          const px=q.x-car.x,pz=q.z-car.z
          const along=px*fx+pz*fz
          if(along<0||along+6<car.speed*(t-1.1))continue
          if(abs(pz*fx-px*fz)<3.42){
            clear=min(clear,along-7.6)
            if(!cross)break
          }
        }
      }
      const safe=Math.sqrt(12*max(0,clear))
      if(car.speed>safe||clear<.25){
        this.following=true
        input.gas=0
        if(car.speed>.15)input.stop=max(input.stop||0,min(1,(car.speed-safe)*1.5+.15))
      }
    }
    car.update(dt,input,solids,limit)
  }
}
