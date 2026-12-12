import {test} from 'node:test'
import assert from 'node:assert/strict'
import {Mission,deadline,delivery,pickup} from '../src/mission.js'
test('free exploration, photo pickup, timed handoff and stable result',()=>{
  const game=new Mission()
  game.tick(300)
  assert.equal(game.elapsed,0)
  assert.equal(game.interact(delivery),false)
  assert.ok(game.interact({x:-6.1,z:16}))
  assert.equal(game.interact(pickup),false)
  game.tick(13.45)
  assert.ok(game.interact(delivery))
  game.tick(50)
  assert.equal(game.stage,'won')
  assert.equal(game.elapsed,13.45)
})
test('late delivery fails even at the door',()=>{
  const game=new Mission()
  game.interact(pickup)
  game.tick(deadline)
  assert.equal(game.interact(delivery),false)
  assert.equal(game.stage,'lost')
})
