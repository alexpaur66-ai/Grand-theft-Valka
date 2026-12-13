// A viewpoint may include a separate parking spot for the approach. A subject is a real
// 3D feature of the scene viewed from there, sometimes across the river.
export const views=[
  {id:'tower',name:'Clock tower',x:0,z:30,radius:34,subject:[-1,39,-109],caption:'Karmelitská'},
  {id:'studio',name:'Fotografie',x:0,z:16,radius:14,subject:[-8.13,3.8,16],caption:'Fotografie'},
  {id:'bridge',name:'Stone bridge',x:212,z:-41,radius:28,subject:[257,5.6,-112],caption:'Vltava',
    tripod:{at:[219.3,1.86,-37.4],aim:[262,10,-108],fov:44}},
  {id:'spires',name:'Twin spires',x:212,z:39,radius:28,subject:[334,36,42],caption:'Staré Město',
    tripod:{at:[218.7,1.84,36],aim:[335,27,44],fov:43}},
  {id:'pavilion',name:'Kampa pavilion',x:159,z:121,radius:10,subject:[159,6.1,146],caption:'Sady Na Kampě',
    approach:{x:159,z:78,name:'Kampa north gate'}}
]

// These are the same landmarks as the collector's album. The car stops in
// the street near the subject, then leaves the passenger on the park side.
const find=id=>views.find(v=>v.id===id)
const bridge=find('bridge'),spires=find('spires')
export const silverRoute=[
  {id:'bridge',x:bridge.x,z:bridge.z,name:'Stone bridge',title:'Stop by the bridge on the quay',
    action:'Photograph the bridge',view:bridge,from:'Your wife',
    note:'“The screen is up at Kampa. Take a picture of the bridge for our first slide. I want to see the light on the water.”'},
  {id:'spires',x:spires.x,z:spires.z,name:'Twin spires',title:'Stop opposite the twin spires',
    action:'Photograph the spires',view:spires,from:'Valka',
    note:'“One more for the show. Can you fit both spires in the same frame?”'},
  {id:'eastGate',x:212,z:146,name:'Kampa east gate',title:'Park by the east gate of Kampa',
    action:'Park and walk to the show',from:'Your wife',
    note:'“Bring the slides through the iron gates. We’re up on the bandstand.”'},
  {id:'audience',x:162.2,z:146,name:'Kampa pavilion',title:'Take the slides to the bandstand',
    action:'Start the screening'}
]
