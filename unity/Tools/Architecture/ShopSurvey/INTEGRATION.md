# Integration recipe · corner bakery canopies and fascia

Target: [andel.mjs](../andel.mjs) on main `fdf18c1`. Not applied here: the
Anděl generator, `andel-bays.json` and `Andel.bytes` are shared. After the
edit, rebuild `Andel.bytes` with the usual Architecture bake and rerun the
Walking and Photo projects, as the [Architecture README](../README.md)
asks for any recess change. This recipe adds no contact rows: the canopy
stays 1.10 m behind the footprint line, under the 4.19 m soffit.

## 1. Pass the edge id into `shopfront`

In `frontageRow`, change

```js
      shopfront(f,bay,sA,sB,D,joinA,joinB)
```

to

```js
      shopfront(f,bay,sA,sB,D,joinA,joinB,id)
```

and the signature `function shopfront(f,bay,uA,uB,D,left,right){` to
`function shopfront(f,bay,uA,uB,D,left,right,id){`.

## 2. Replace the per-module awning loop

Cut the whole `if(bay.awning){ … }` block in `shopfront` (andel.mjs lines
347–356 at `fdf18c1`: 13 sand panels, 78 triangles on edges 26–32) and put

```js
  if(bay.awning)canopyRow(g,id,uA,uB,spans)
```

in its place. `spans` is the door-split list already computed above it.

## 3. Add the helper next to `signBoard`

```js
// ShopSurvey (tasks 263–265). Dark fascia between the corner column and the
// Plzeňská column, one or more continuous canopies west of the latter.
// Heights, depth and colours are estimates; see ShopSurvey/README.md.
const CANOPY={top:2.96,drop:.34,depth:.9,valance:.22,span:3.3,band:[2.98,3.4]}
function canopyRow(g,id,uA,uB,spans){
  const col=bayPlan.columns.edges[32][0],gap=bayPlan.columns.radius+.08
  const corner=bayPlan.columns.vertices[0]
  const {top,drop,depth,valance,span,band}=CANOPY,y1=top-drop
  const strip=(a,b)=>g.front(plate,0x262b2e,a,b,band[0],band[1],.005)
  if(id>=corner&&id<32)strip(uA,uB)
  if(id!==32)return
  strip(uA,col-gap)
  const n=[0,depth-.06,0].map((v,i)=>v+g.n[i]*drop)
  const len=Math.hypot(...n),slope=n.map(v=>v/len)
  for(let [a,b] of spans){
    a=Math.max(a,col+gap)
    if(b-a<.5)continue
    const k=Math.ceil((b-a)/span-1e-9)
    for(let j=0;j<k;j++){
      const u0=a+(b-a)*j/k+.04,u1=a+(b-a)*(j+1)/k-.04
      face(plate,slope,g.p(u0,top,.06),g.p(u1,top,.06),g.p(u1,y1,depth),g.p(u0,y1,depth),0x2e3336)
      g.front(plate,0x2e3336,u0,u1,y1-valance,y1,depth)
      face(plate,scale(slope,-1),g.p(u1,top,.06),g.p(u0,top,.06),g.p(u0,y1,depth),g.p(u1,y1,depth),0x1f2325)
      for(const [u,s] of [[u0,-1],[u1,1]]){
        const side=scale(g.t,s)
        face(plate,side,g.p(u,y1,.06),g.p(u,y1,depth),g.p(u,top,.06),g.p(u,top,.06),0x2e3336)
        face(plate,side,g.p(u,y1-valance,.06),g.p(u,y1-valance,depth),g.p(u,y1,depth),g.p(u,y1,.06),0x2e3336)
      }
    }
  }
}
```

The cheek triangle is written as a quad with a repeated corner, which
`face()` accepts as two triangles, one of them degenerate. Use a dedicated
triangle call if the encoder rejects zero-area triangles.

## Expected counts

| | Today | After |
| --- | --- | --- |
| Awning panels / canopies | 13 panels on edges 26–32 | 1 canopy, edge 32 U 4.99–6.46 |
| Fascia strips | 0 (corner facets are `sign:false`) | 5: edges 28–31 whole, edge 32 U 0–4.25 |
| Triangles | 78 | 22 by `canopy.py`; 24 with the degenerate cheek pair above |

`canopy.py` ignores the mitre slope that `frontageRow` applies to `uA`/`uB`
at a recessed corner, so world positions can differ by a few centimetres at
the facet ends. Recheck the bake against `canopy.obj` in a viewer.
