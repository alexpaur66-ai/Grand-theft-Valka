import { Group } from 'three'
import { buildCitizen } from './people.js'
import { createEncounterScript, counter, welcome } from './citizens/encounter-script.js'
import { costume, equipment } from './citizens/figure.js'
import printUrl from './assets/prague.webp'

// These are two original shop workers. Neither role depicts the family.
// The exhibition is the sign that Valka received the player's delivery.
export function buildEncounters(scene) {
  const group=new Group()
  group.name='Last Exposure · shop staff'
  scene.add(group)
  const actor=(name,home,outfit)=>{
    // Create the two speaking-distance outfits during loading. Both the
    // camera cut after parking and the retry spawn can start up close.
    for(const detail of [2,2.5,3]) {
      costume(outfit,detail)
      equipment(outfit,detail)
    }
    const role=new Group()
    role.name=name
    group.add(role)
    const update=buildCitizen(role,{...home,...outfit,action:'print',y:.15,printUrl})
    role.visible=false
    return (time,player,camera,quality,night,pose)=>{
      if(pose.hidden&&!role.visible)return
      role.visible=!pose.hidden
      update(time,player,camera,quality,{...pose,night})
    }
  }
  const clerk=actor('Fotografie · clerk',counter,{
    style:2,uniform:'studio',phase:.31,coat:0x2d4b52,pants:0x342f2b,scarf:0x9b4830
  })
  const attendant=actor('Kavárna · staff',welcome,{
    style:9,uniform:'cafe',phase:.592,size:.978,stride:1.205,
    hair:0x342218,skin:0xd9a785,coat:0x543333,pants:0x383338,scarf:0x873423
  })
  const sample=createEncounterScript()
  return function update(time,player,camera,quality,night,journey,exhibition) {
    const cast=sample(time,player,journey,exhibition)
    scene.userData.encounterFocus=player.active?null:cast.focus
    clerk(time,player,camera,quality,night,cast.clerk)
    attendant(time,player,camera,quality,night,cast.attendant)
  }
}
