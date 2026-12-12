export const pickup = {x:-7.7,z:16}
export const delivery = {x:7.7,z:-36}
export const deadline = 30
export class Mission {
  stage='pickup'
  elapsed=0
  get target(){return this.stage==='pickup'?pickup:delivery}
  get finished(){return this.stage==='won'||this.stage==='lost'}
  distance(p){return Math.hypot(p.x-this.target.x,p.z-this.target.z)}
  inRange(p){return !this.finished && this.distance(p)<2.45}
  tick(dt){
    if(this.stage!=='delivery')return
    this.elapsed=Math.min(deadline,this.elapsed+dt)
    if(this.elapsed>=deadline)this.stage='lost'
  }
  interact(p){
    if(!this.inRange(p))return false
    this.stage=this.stage==='pickup'?'delivery':'won'
    return true
  }
}
