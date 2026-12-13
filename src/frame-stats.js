// Display presentation intervals from requestAnimationFrame. The game's
// simulation clamps slow frames and cannot be used to benchmark a machine.
export function summarize(intervals){
  const sorted=[...intervals].sort((a,b)=>a-b)
  const total=sorted.reduce((sum,n)=>sum+n,0)
  return {
    fps:total?1000*sorted.length/total:0,
    p95:sorted[Math.max(0,Math.ceil(.95*sorted.length)-1)]??0
  }
}

export function createFrameStats(element,renderer){
  let samples=[],start,last
  let calls=0,triangles=0
  function reset(){
    samples=[]
    start=last=undefined
    calls=triangles=0
  }
  function toggle(){
    element.hidden=!element.hidden
    element.textContent='Measuring frame times…'
    reset()
  }
  function frame(now){
    if(element.hidden)return
    if(now>last){
      // A shadow, mirror or reflection can refresh less often than the main
      // picture. Sample the whole interval instead of just its final frame.
      samples.push(now-last)
      calls+=renderer.info.render.calls
      triangles+=renderer.info.render.triangles
    }
    last=now
    if(start===undefined)start=now
    if(now-start<1200||!samples.length)return
    const {fps,p95}=summarize(samples)
    const {width,height}=renderer.domElement
    const frames=samples.length
    element.textContent=fps.toFixed(1)+' fps   ·   p95 '+p95.toFixed(1)+' ms\n'+
      width+' × '+height+'   ·   '+Math.round(calls/frames)+' draws   ·   '+
      Math.round(triangles/(1000*frames))+'k triangles'
    start=now
    samples=[]
    calls=triangles=0
  }
  return {toggle,reset,frame}
}
