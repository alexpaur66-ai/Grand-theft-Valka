import { interruptAudio } from './audio.js'
import { downloadSave } from './save-file.js'

// A graphics reset must never accrue lap time or advance the running clock.
// A native modal and the normal save writer work even with no drawing buffer.
export function displayRecovery(canvas){
  const modal=document.getElementById('gpuRecovery')
  const button=document.getElementById('gpuBackup')
  button.onclick=downloadSave
  modal.oncancel=e=>e.preventDefault()
  // Install before the capture handlers in the title and movie players.
  window.addEventListener('keydown',event=>{
    if(modal.open)event.stopImmediatePropagation()
  },true)
  function watch(pause,redraw){
    function lost(event){
      event?.preventDefault()
      if(modal.open)return
      interruptAudio(true)
      pause()
      modal.showModal()
    }
    canvas.addEventListener('webglcontextlost',lost)
    canvas.addEventListener('webglcontextrestored',()=>{
      if(!modal.open)return
      // The renderer has rebuilt its state. Draw behind the modal first so
      // even a failed recompile leaves a working export button.
      try{
        redraw()
        if(canvas.getContext('webgl2')?.isContextLost()!==false)return
        modal.close()
        interruptAudio(false)
      }catch(error){
        document.getElementById('gpuHeading').textContent='Graphics interrupted'
        document.getElementById('gpuAdvice').textContent='The browser could not redraw the street. Your last checkpoint is still available to export.'
        console.warn('Could not restore the 3D view',error)
      }
    })
    if(canvas.getContext('webgl2')?.isContextLost())lost()
  }
  return {watch,get interrupted(){return modal.open}}
}
