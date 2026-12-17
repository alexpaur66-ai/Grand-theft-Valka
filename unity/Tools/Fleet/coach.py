"""Original unbranded street cars, lofted in metre coordinates (+Z nose, +Y up)."""
import math
from collections import defaultdict
from functools import lru_cache

import numpy as np

from parking import SHAPES


# hatches, saloons, estates, crossovers and courier vans, in SHAPES order.
# Belt height at centre, rear/front screen bases, rear/front roof edges,
# roof half-width fraction, corner radius, nominal ground clearance.
CUTS = [
    (.853, -1.595, 1.032, -1.20, .302, .809, .254, .146),
    (.837, -1.563, 1.146, -.865, .308, .805, .324, .133),
    (.893, -1.98, 1.158, -1.648, .279, .823, .291, .15),
    (.968, -1.81, 1.173, -1.35, .346, .795, .302, .189),
    (1.059, -2.045, 1.29, -1.939, .534, .905, .226, .174),
]

SWATCH = (
    'e1e2de', '67727c', '992e31', '293e5d', 'c2c8c9', '346571', '41444b',
    'd0c5ad', 'e4e0d8', '647286', '254e44', '394d6a', '9b9a90', '632c39',
    'e3e7e8', '495865', '8d3e30', '25435d', '959eaa', 'babebd', '333941',
    'b58a48', 'cdd6d4', '31526d', '446469', '802d2e', '686158'
)

# texture, smoothness, metallic, mode
MATERIALS = {
    'Paint': ('', .757, .252, 'solid'),
    'Inserts': ('Fleet/Coachwork', .74, .226, 'solid'),
    'Trim': ('', .289, .094, 'solid'),
    'Glass': ('', .819, .09, 'glass'),
    'Contact': ('Car/Contact', .12, 0., 'glass'),
}


def color(code):
    return np.array(tuple(bytes.fromhex(code)), float)


def mix(a, b, t):
    return a+(b-a)*t


@lru_cache
def indices(rows, cols):
    i = np.arange(rows*cols, dtype=np.int32).reshape(rows, cols)[:-1, :-1].ravel()[:, None]
    return (i + [0, cols, cols+1, 0, cols+1, 1]).reshape(-1, 3)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


class Mesh:
    def __init__(self):
        self.items = []
        self.base = 0

    def patch(self, points, normal, rgb, uv=None):
        rows, cols, _ = np.shape(points)
        p = np.asarray(points, float).reshape(-1, 3)
        n = np.broadcast_to(normal, (rows, cols, 3)).reshape(-1, 3)
        channels = 4 if np.ndim(rgb) and np.shape(rgb)[-1] == 4 else 3
        c = np.broadcast_to(rgb, (rows, cols, channels)).reshape(-1, channels)
        if channels == 3:
            c = np.column_stack((c, np.full((len(c), 1), 255)))
        if uv is None:
            uv = np.zeros((len(p), 2))
        self.items.append((p, n, c, uv.reshape(-1, 2),
                           indices(rows, cols)+self.base))
        self.base += len(p)

    def export(self, key, district):
        texture, smoothness, metallic, mode = MATERIALS[key]
        p, n, c, uv, tri = [np.concatenate(rows) for rows in zip(*self.items)]
        p = p.astype('<f4')
        n = unit(n).astype('<f4')
        a, b, d = p[tri].transpose(1, 0, 2)
        area = np.cross(b-a, d-a)
        side = np.sum(area*n[tri].sum(axis=1), axis=1)
        # Cull zero-area end caps and orient the survivors after quantization.
        flip = side < 0
        tri[flip] = tri[flip, ::-1]
        tri = tri[np.abs(side) > 1.e-9]
        if np.min(np.linalg.norm(n, axis=-1)) < .999 or len(p) > 65535:
            raise ValueError(f"Invalid normals or oversized batch in {district} {key}")
        return dict(name=f'Parked {district:02d} {key}', part='static', texture=texture,
                    smoothness=smoothness, metallic=metallic, mode=mode,
                    positions=p, normals=n, colors=np.clip(np.rint(c), 0, 255).astype('u1'),
                    uvs=uv if texture else None, indices=tri)


class Coach:
    def __init__(self, bay, serial, cells, group):
        self.bay = bay
        self.cells = cells
        self.serial = serial
        self.group = group
        self.m = m = bay.model
        self.l, self.w, self.r = m.half_length, m.half_width, m.wheel
        self.index = i = SHAPES.index(m)
        self.hatch, self.saloon, self.estate, self.suv, self.van = [i==n for n in range(5)]
        self.belt, self.back, self.front, self.rtop, self.ftop, self.taper, self.corner, self.low = CUTS[i]
        self.join = self.l - self.corner
        self.rise = .028 if not self.van else .011
        self.wtop = self.w - (.042 if not self.van else .024)
        self.crown = .049 if not self.van else .036
        self.arch = self.r + (.052 if self.suv else .039)
        self.paint = color(SWATCH[(serial*7+serial//4+3*i) % len(SWATCH)])
        if self.van:
            self.paint = color('deded5' if serial % 2 else 'b6c5c1')
        self.roof = color('262d35') if (self.hatch or self.suv) and serial % 3 == 0 else self.paint
        self.rubber = color('20252a')
        self.chrome = color('adb6ba')
        self.black = color('10161b')
        self.origin = np.array([bay.xz[0], bay.y, bay.xz[1]])
        self.matrix = bay.normal
        self.lean = bay.normal[1,[0,2]] @ bay.frame.T

    def grid(self, points, hint, rgb=255, key='Paint', cell=None, uv=None):
        p = np.array(points, float)
        rows, cols = p.shape[:2]
        hint = np.broadcast_to(hint, p.shape)
        down, across = np.gradient(p, axis=(0, 1))
        n = np.cross(down, across)
        n = np.where(np.sum(n*hint, axis=-1, keepdims=True) < 0, -n, n)
        n = np.where(np.linalg.norm(n, axis=-1, keepdims=True) < 1.e-10, hint, n)
        if cell:
            key = 'Inserts'
            if uv is None:
                uv = np.stack(np.meshgrid(np.linspace(0,1,cols), np.linspace(0,1,rows)), axis=-1)
            v0, v1 = self.cells[cell]
            uv = mix(v0, v1, uv)
        self.group[key].patch(p@self.matrix+self.origin, n@self.matrix, rgb, uv)

    def skin(self, fn, us, vs, hint, rgb=255, key='Paint', cell=None, reverse=False):
        points = [[fn(u, v) for u in us] for v in vs]
        uv = None
        if cell:
            ux = (np.array(us)-us[0])/(us[-1]-us[0])
            vy = (np.array(vs)-vs[0])/(vs[-1]-vs[0])
            uv = np.stack(np.meshgrid(1-ux if reverse else ux, vy), axis=-1)
        self.grid(points, hint, rgb, key, cell, uv)

    def bar(self, a, b, u, v, rgb, key='Paint'):
        # A small closed four-sided extrusion, defined by two half-vectors.
        a, b, u, v = map(np.asarray, (a, b, u, v))
        shape = np.array([-u-v, -u+v, u+v, u-v, -u-v])
        pts = np.stack((shape+a, shape+b))
        self.grid(pts, shape, rgb, key)
        self.grid([[a-u-v, a+u-v], [a-u+v, a+u+v]], a-b, rgb, key)
        self.grid([[b-u-v, b+u-v], [b-u+v, b+u+v]], b-a, rgb, key)

    def top(self, z):
        # Shoulder rises gently towards the rear, drops across the bonnet.
        u = max(0., (z-self.front)/(self.join-self.front))
        return self.belt - self.rise*z - (.102 if self.van else .127)*u**1.55

    def side_base(self, z):
        d = abs(abs(z)-self.m.axle)
        if d >= self.arch+.021:
            return self.low
        if d > self.arch:
            return mix(self.r, self.low, (d-self.arch)/.021)
        return self.r + math.sqrt(max(0., self.arch**2-d**2))

    def flank(self, s, z, v, offset=0.):
        # Carve the wheel arches into the actual sill edge. The flares blend
        # into the upper swage line and roll away beside the doors.
        base = self.side_base(z)
        bulge = max(0., 1-((abs(z)-self.m.axle)/(self.arch+.19))**2)
        width = self.w + np.interp(v, self.q, self.bloat)
        width += (.065 if self.suv else .053)*bulge*(1-v)**2
        return (s*(width+offset), mix(base,self.top(z),v), z)

    q = (0., .09, .21, .52, .68, .758, .899, 1.)
    bloat = (-.059, -.022, -.014, -.019, -.002, -.012, -.015, -.042)

    def cap(self, e, t, v, offset=0.):
        # Rounded plan corners and three-dimensional bumper character lines.
        x = abs(t)
        a = max(0., (x-.60)/.40) * math.pi*.5
        width = self.w + np.interp(v, self.q, self.bloat)
        frac = x if x <= .60 else .60+.40*math.sin(a)
        shoulder = self.top(e*self.join)
        y = mix(self.low, shoulder, v)
        lip = np.interp(v, self.q, (-.077, -.033, -.021, .0, -.021, -.018, -.035, -.093))
        # Fold the bumper lip in slightly if the parked car is nose-down.
        lip -= max(0., self.lean[1]*e*.53 - .006)
        end = self.l - self.corner*(1-math.cos(a)) + (lip-.021*frac**2)*math.cos(a)
        return (math.copysign(width*frac, t), y, e*end+e*offset)

    def shell(self):
        if self.van:
            self.bloat = (*self.bloat[:-1], -.024)
        a, radius = self.m.axle, self.arch
        around = [-radius-.021] + [-radius*math.cos(t) for t in np.linspace(0,math.pi,13)] + [radius+.021]
        span = (-self.join, *[z-a for z in around], -.50, -.16, .28, .56, *[z+a for z in around], self.join)
        taper = np.array([.39, .60, .83, .95, .99, .932, 1., .92])[:, None, None]
        for s in (-1,1):
            self.skin(lambda z,v: self.flank(s,z,v), span, self.q, [s,0,0], self.paint*taper)
            # Inside the wheel wells is a recessed liner and a rolled arch.
            for e in (-1, 1):
                edge = np.array([self.flank(s,z+a*e,0.) for z in around])
                inner = edge.copy()
                inner[:,0] = s*(self.m.track-.148)
                self.grid([edge, inner], [s*.25,-1,0], self.black, 'Trim')
                core = inner.copy()
                core[:,1] = self.low
                self.grid([inner,core], [s,0,0], self.black, 'Trim')
                lip = edge.copy()
                lip[:,0] += s*.011
                lip[:,1] += .034 if self.suv else .019
                lip[:,2] += .047*(edge[:,2]-a*e)
                self.grid([edge,lip], [s,0,0], self.rubber if self.suv else self.paint*1.08)
            self.skin(lambda z,v: self.flank(s,z,v,.009), (-.67,-.5,-.16,.28,.56,.67),
                      (.025,.09,.123), [s,0,0], self.rubber if self.suv or self.van else self.paint*.68, 'Trim')
            self.doors(s)
        spanx = (-1.,-.88,-.77,-.67,-.60,-.34,0.,.34,.60,.67,.77,.88,1.)
        for e in (-1, 1):
            hints = [(t*1.3,0,e*(1-abs(t)**4)) for t in spanx]
            self.skin(lambda t,v: self.cap(e,t,v), spanx, self.q, hints, self.paint*taper)
            self.deck(e, spanx)
            self.fascia(e)
        self.grid([[[-self.w+.15,self.low,z],[self.w-.15,self.low,z]] for z in (-self.l+.11,self.l-.11)],
                  [0,-1,0], self.black, 'Trim')
        self.cabin()

    def deck(self, e, ts):
        # Hood and boot lid share the screen base and rounded cap perimeter.
        base = self.front if e == 1 else self.back
        def hood(t, v):
            x, y, z = self.cap(e,t,1.)
            w = x/self.wtop
            start = np.array([x, self.top(base)+self.crown*(1-w*w), base])
            end = np.array([x,y,z])
            p = mix(start,end,v)
            p[1] += math.sin(v*math.pi)*(.039 if e==1 else .022)*(1-w**4)
            return p
        vs = (0., .31, .72, .92, 1.)
        self.skin(hood, ts, vs, [0,1,0], self.paint)
        for s in (-1,1):
            self.skin(lambda t,v: hood(t*s,v)+[0,.004,0], (.537,.547), vs,
                      [0,1,0], self.paint*.39, 'Trim')

    def fascia(self, e):
        fore = e == 1
        sport = self.saloon or self.suv
        hints = [0,0,e]

        def strip(ts, vs, offset, rgb, key='Paint', cell=None):
            self.skin(lambda t,v: self.cap(e,t,v,offset), ts, vs, hints,
                      rgb, key, cell, reverse=fore)

        ts = (-.765,-.67,-.60,-.34,0.,.34,.60,.67,.765)
        strip(ts, (.015,.085,.167), .009, self.rubber, 'Trim')
        if fore:
            # Deep lower intake and separate painted bumper bridge.
            strip((-.6,-.34,0.,.34,.6), (.171,.211,.374), .012, 182, cell='grille0')
            p = .415 if sport else .361
            def maw(u,v):
                t = u*p*(.80+.2*v if sport else 1.02-.10*v)
                return self.cap(1,t,.479+.421*v,.013)
            self.skin(maw, (-1.,-.66,0.,.66,1.), (0.,.456,.67,.97), hints, 233,
                      cell='grille1' if sport else 'grille0')
            self.skin(maw, (-1.,-.66,0.,.66,1.), (.972,1.04), hints, self.chrome)
            plate_v = .452
        else:
            # Recessed tailgate saddle. Some cars carry a full-width lens.
            strip((-.45,-.34,0.,.34,.45), (.431,.52,.638,.693), .009, self.paint*.57)
            strip((-.48,-.34,0.,.34,.48), (.695,.73), .011,
                  self.chrome if self.estate else self.rubber)
            if sport:
                strip((-.54,-.34,0.,.34,.54), (.777,.823), .009, color('822223'))
            plate_v = .561
        for s in (-1,1):
            base = (.413 if not sport else .452) if fore else (.417 if not self.van else .63)
            edge = .835 if fore else .85
            span = (0.,.16,.40,.62,.84,1.)
            # Swept, tapered lamp lenses wrap around the corner panels.
            def lens(u,v):
                t = mix(base, edge, u) + .021*(v-.5)
                lo = (.607 if fore else .683) + (.088 if fore else -.013)*u
                hi = (.876 if fore else .904) + .044*u
                if self.van and not fore:
                    lo, hi = .319, .942
                if self.saloon:
                    lo += .043
                return self.cap(e,s*t,mix(lo,hi,v),.024)
            self.skin(lens, span, (0.,.49,1.), [s*.6,0,e],
                      cell=f'lamp{(0 if fore else 2)+int(sport)}')
            self.skin(lens, span, (1.,1.082), [s*.6,0,e], self.chrome if fore else self.rubber)
            if fore:
                strip(tuple(t*s for t in (.633,.673,.777,.808)), (.205,.272,.414),
                      .016, self.rubber, 'Trim')
                strip(tuple(t*s for t in (.66,.697,.748)), (.255,.306), .026, self.chrome)
            else:
                strip(tuple(t*s for t in (.60,.67,.747)), (.207,.267), .017, color('a42224'))
        # Plate goes over a dark, slightly larger backing.
        width = .26/(self.w-.009)
        h = .055/(self.top(e*self.join)-self.low)
        strip((-width-.022,0.,width+.022), (plate_v-h-.023,plate_v,plate_v+h+.023),
              .021, self.black, 'Trim')
        strip((-width,0.,width), (plate_v-h,plate_v,plate_v+h),
              .031, 255, cell=f'plate{self.serial}')

    def doors(self, s):
        # Double seams, side rubbing strip, chrome catches, mirror stalk and
        # folded two-tone mirror cap. Door lines end on the actual arch curve.
        z0 = -.239 if self.van else -.16
        for z in ((z0, .86) if self.van else (self.back+.377,z0,.83)):
            def seam(delta,v):
                shift = (.085 if z < -.45 else -.024) * (1-v)
                return self.flank(s,z+shift+delta,v,.008 if v>=.52 else .0015)
            self.skin(seam, (-.005,.005), self.q, [s,0,0], self.paint*.31, 'Trim')
        if self.van or self.suv:
            z = self.m.axle-self.arch-.024
            self.skin(lambda z,v: self.flank(s,z,v,.008), (-z,-.52,-.16,.28,.56,z),
                      (.27,.363), [s,0,0], self.rubber, 'Trim')
        for z in ((z0+.16,) if self.van else (self.back+.552,z0+.153)):
            y = self.top(z)-.118
            x = s*(self.w-.004)
            self.bar((x,y,z-.087),(x,y,z+.087),(.009,0,0),(0,.018,0),self.rubber,'Trim')
            self.bar((x+s*.011,y+.006,z-.079),(x+s*.011,y+.006,z+.079),
                     (.011,0,0),(0,.011,0),self.chrome if self.saloon else self.paint*1.07)
        z = self.front-.26
        y = self.top(z)+.077
        # Tuck the downhill mirror a little closer on cambered sites.
        fold = max(0., self.lean[0]*s*(y+.08))
        self.bar((s*(self.w-.104),y-.046,z+.077),(s*(self.w+.026-fold),y,z+.036),
                 (0,.022,0),(0,0,.024),self.rubber,'Trim')
        # Rounded folded housing. Keep it inside the annotated collision box.
        angles = np.linspace(0,math.tau,11)
        u = np.stack((s*np.cos(angles),np.zeros_like(angles),np.sin(angles)), axis=-1)
        center = np.array([s*(self.w+.014-fold),y,z])
        pts = [center+[0,h,0]+u*[.054*r,0,.137*r] for h,r in
               [(-.050,.31),(-.034,.92),(.021,1.),(.049,.67),(.055,.001)]]
        self.grid(pts[:3], u, self.rubber, 'Trim')
        self.grid(pts[2:], u+[0,.33,0], self.paint)
        # Integrated indicator strip.
        stem = pts[2][:4]
        self.grid([stem+[s*.003,-.012,.003],stem+[s*.003,-.002,.003]],u[:4],self.chrome)

    def opening(self, u, v):
        # Greenhouse profile. The A and C pillars lean independently.
        back = mix(self.back,self.rtop,v) - (.014 if self.van else .082)*math.sin(math.pi*v)
        front = mix(self.front,self.ftop,v) + .055*math.sin(math.pi*v)
        z = mix(back, front, u)
        y0 = self.top(mix(self.back,self.front,u))
        roof_y = self.m.roof - self.crown - (.046 if not self.van else .018)*(2*u-1)**4
        width = mix(self.wtop,self.w*self.taper,v) + .025*math.sin(math.pi*v)
        return width, mix(y0,roof_y,v), z

    def cabin(self):
        us = (0., .064, .2, .42, .67, .89, .956, 1.)
        vs = (0., .108, .36, .69, .911, 1.)
        ts = (-1., -.911, -.77, -.48, 0, .48, .77, .911, 1.)
        def lid(t,u):
            w, y, z = self.opening(u,1.)
            return (t*w, y+self.crown*(1-t*t), z)
        self.skin(lid, ts, us, [0,1,0], self.roof)
        if self.estate or self.suv:
            for s in (-1,1):
                path = [np.array(lid(s*.846,u))+[0,h,0] for u,h in
                        ((.068,.004),(.104,.046),(.49,.048),(.845,.045),(.883,.005))]
                for p,q in zip(path,path[1:]):
                    self.bar(p,q,(.019,0,0),(0,.019,0),self.chrome)
        if self.hatch or self.estate or self.suv:
            # Small rear lip with central high-level stop lamp.
            center = self.m.roof-.063
            right = (.674 if self.hatch else .742)*self.w
            self.bar((-right,center,self.rtop-.053),(right,center,self.rtop-.053),
                     (0,.024,0),(0,0,.096),self.roof)
            self.bar((-.212,center-.013,self.rtop-.15),(.212,center-.013,self.rtop-.15),
                     (0,.012,0),(0,0,.006),color('a82a31'))
        # Cut genuine apertures. A front-facing pane can reveal a seat,
        # wheel or the shaded inner wall, never a stack of unsorted windows.
        # The single-sided inner shell is slightly smaller than the glass.
        levels = (0., .052, .19, .39, .61, .81, .948, 1.)
        inner = [color(h) for h in ('252f36','38434a','47555e','536270','314151','18222b')]
        inside = np.array(inner)[:,None,:]
        for e in (-1,1):
            def screen(t,v,offset=0.):
                width,y,z = self.opening(1 if e == 1 else 0,v)
                return (t*width, y+self.crown*(1-t*t), z+e*offset)
            hint = np.array([0,.72 if e == 1 or self.saloon else .3,e])
            self.skin(lambda t,v: screen(t,v,-.025), ts, vs, -hint, inside,'Trim')
            for band in ((0., .042),(.954,1.)):
                self.skin(screen, ts, band, hint, self.paint)
            def screen_rim(t):
                return (.939 if e == 1 else .90) - .064*abs(2*t-1)**5
            def front(t,v):
                return screen(t*screen_rim(v),.042+.912*v)
            for s in (-1,1):
                self.skin(lambda u,v: screen(s*mix(screen_rim(v),1.,u),.042+.912*v),
                          (0.,.65,1.),levels,hint,self.paint)
                self.skin(front,(s*.968,s),levels,hint,self.rubber,'Trim')
            for band in ((0.,.049),(.954,1.)):
                self.skin(front,ts,band,hint,self.rubber,'Trim')
            self.skin(front, np.array(ts)*.968, (.049,.19,.39,.61,.81,.954), hint,
                      [58,77,88,109 if e==1 else 133], 'Glass')
            if e == 1:
                for t in (-.438,.438):
                    self.skin(lambda u,v: screen(u,.103+.016*u+v,.021),
                              (t-.30,t,t+.314), (0.,.019), hint, self.black, 'Trim')
            elif self.van:
                self.skin(lambda t,v: screen(t,v,.022), (-.023,.023), vs, hint, self.rubber, 'Trim')
            elif not self.saloon:
                self.skin(lambda u,v: screen(u,.133+.046*u+v,.018),
                          (-.281,0.,.403), (0.,.038), hint, self.black, 'Trim')

        for s in (-1,1):
            def side(u,v,offset=0.):
                w,y,z = self.opening(u,v)
                return (s*(w+offset),y,z)
            def panel(u,v):
                return side(u,mix(.054,.918,v))
            hint = [s,0,0]
            self.skin(lambda u,v: side(u,v,-.018), us, vs, [-s,0,0], inside, 'Trim')
            split = (-.16 - self.back)/(self.front-self.back)
            start = split if self.van else (.089 if self.estate or self.suv else .136)
            stop = .949
            # Bodywork above and below the aperture with a chrome lower seal.
            perimeter = sorted(set((*us,start,stop)))
            for band in ((0.,.032),(.951,1.)):
                self.skin(side, perimeter, band, hint, self.paint)
            for values in ((0.,start), (stop,1.)):
                coords = [values[0]]+[u for u in us if values[0]<u<values[1]]+[values[1]]
                self.skin(side, coords, (.032,.165,.411,.69,.898,.951), hint, self.paint)
            for band in ((.032,.054),(.918,.951)):
                self.skin(side, [u for u in perimeter if start<=u<=stop],band,hint,
                          self.chrome if band[0] < .1 and (self.saloon or self.estate) else self.rubber)
            seams = [(start,start+.018),(stop-.018,stop)]
            if not self.van:
                seams += [(split-.016,split+.018)]
                if self.estate or self.suv:
                    seams += [(.226,.242)]
            for i,(a,b) in enumerate(sorted(seams)):
                if i:
                    def glass(t,v):
                        inset = .019*abs(2*v-1)**5
                        return panel(mix(last+inset,a-inset,t),v)
                    self.skin(glass,(0.,.245,.67,1.),levels,hint,
                              [42,65,77,111 if a>.7 else 141], 'Glass')
                    for end in (0.,1.):
                        self.skin(lambda t,v: panel(mix(last,a,end)+(1-2*end)*t*.019*abs(2*v-1)**5,v),
                                  (0.,1.),levels,hint,self.rubber,'Trim')
                self.skin(panel,(a,b),levels,hint,self.black,'Trim')
                last = b
            if self.van:
                self.skin(lambda u,v: side(u,v,.012), (.076,.216,.364,.51), (.213,.807),
                          hint, cell=f'sign{self.serial%2}', reverse=s==-1)
                self.skin(lambda u,v: side(u,v,.009), (split-.018,split-.011), vs, hint, self.paint*.51, 'Trim')
        self.interior(lid)

    def interior(self, lid):
        h = self.belt
        # Parcel shelf, headlining and dash. Closing the inside of the window
        # volume also keeps the asphalt out of steep over-the-roof views.
        self.grid([[(s*(self.wtop-.01), self.top(z)-.007, z) for s in (-1,1)] for z in (self.back,self.front)],
                  [0,1,0], self.rubber, 'Trim')
        self.skin(lambda t,u: np.array(lid(t,u)) - [0,.021,0],
                  (-1.,0.,1.), (0.,.25,.75,1.), [0,-1,0], self.black, 'Trim')
        self.bar((-.596,h+.007,self.front-.31),(.596,h+.007,self.front-.31),
                 (0,.041,0),(0,0,.092),self.rubber,'Trim')
        # Front bucket seats and head restraints tilt towards the rear.
        for x in (-self.m.track*.52,self.m.track*.52):
            for z in ((.044,) if self.van else (.044,-.84)):
                y = h+(.062 if z<0 else .132)
                self.bar((x-.20,y,z),(x+.20,y,z),(0,.139,-.029),(0,0,.066),color('232831'),'Trim')
                self.bar((x-.114,y+.208,z-.062),(x+.114,y+.208,z-.062),
                         (0,.087,-.016),(0,0,.064),color('171e26'),'Trim')
        ring = np.linspace(0,math.tau,17)
        pts = [(self.m.track*-.52+math.cos(a)*.17, h+.038+math.sin(a)*.157,
                self.front-.486+math.sin(a)*.044) for a in ring]
        pts = np.array(pts)
        d = np.stack([np.cos(ring),np.sin(ring),np.sin(ring)*.3],axis=1)*.017
        self.grid([pts-d,pts+d],[0,0,1],self.black,'Trim')
        self.bar((-.12,self.m.roof-.135,self.ftop+.019),(.12,self.m.roof-.135,self.ftop+.019),
                 (0,.039,0),(0,0,.026),self.black,'Trim')

    def wheels(self):
        # True front, side and tread geometry. A stepped outer dish catches
        # highlights while the hub stays recessed into the alloy.
        angles = np.linspace(0.,math.tau,25)
        ring = np.stack((np.zeros_like(angles),-np.cos(angles),np.sin(angles)), axis=-1)
        half = self.w-self.m.track-.003
        rim = f'rim{(self.index+self.serial//2)%4}'
        for (x,z), y in self.bay.hubs.items():
            s = 1 if x>0 else -1
            center = np.array([x,y,z])
            def circle(w,r):
                return center+[s*w*half,0,0]+self.r*r*ring
            left,right = self.m.tread if s>0 else [-x for x in reversed(self.m.tread)]
            tread = [circle(d,r) for d,r in ((-.74,.004),(-.98,.84),(-.93,.944),
                                            (left/half,1.),(right/half,1.),(.90,.965),(.988,.904))]
            hint = np.stack([ring+[s*k,0,0] for k in (-1.,-.65,-.27,0.,0.,.37,.80)])
            self.grid(tread, hint, self.rubber*np.array([.42,.52,.7,.77,.95,.85,.90])[:,None,None], 'Trim')
            face = ((.988,.904),(1.,.738),(.865,.662),(.89,.308),(1.,.135),(.994,.0))
            uv = np.stack([.5+r*.5*ring[:,[2,1]] for _,r in face])
            self.grid([circle(w,r) for w,r in face], [s,0,0], cell=rim, uv=uv)

    def shadow(self):
        # Drape a separate contact patch over the *rendered* triangles. Stay
        # inside the paved area. This patch is not a second physics surface.
        # This atlas was painted for the GT. Warp the UVs so each darker
        # spot stays directly under a tyre, independent of this car's track.
        width = self.m.track
        axle = self.m.axle
        dx = np.array([-1.80,-1.36,-1.08,-1,-.76,0,.76,1,1.106,1.38,1.80])*width
        dz = np.array([-1.97,-1.51,-1.24,-1,-.77,-.42,0,.42,.77,1,1.24,1.51,1.97])*axle
        xx, zz = np.meshgrid(dx, dz)
        # Fade before the kerb on the parked side. At the occasionally
        # oblique edge, shrink just the offending outside row inwards.
        if self.bay.kerb_left:
            xx[:, :3] = np.linspace(-self.w-.118, -width-.02, 3)
        else:
            xx[:, -3:] = np.linspace(width+.02, self.w+.118, 3)
        local = np.stack((xx,zz), axis=-1)
        xz = local@self.bay.frame+self.bay.xz
        try:
            y = self.bay.road.height(xz)
        except ValueError:
            interior = np.clip(local, [-self.w,-self.l], [self.w,self.l])
            for i,j in np.ndindex(xx.shape):
                try:
                    self.bay.road.height(xz[i,j])
                except ValueError:
                    xz[i,j] = interior[i,j]@self.bay.frame+self.bay.xz
            y = self.bay.road.height(xz)
        pts = np.stack((xz[:,:,0],y.reshape(xx.shape)+.013,xz[:,:,1]), axis=-1)
        uv = np.stack((.5+.282*xx/width,.5+.234*zz/axle), axis=-1)
        uv = np.clip(uv, 0, 1)
        uv[:,0,0], uv[:,-1,0] = 0.,1.
        uv[0,:,1], uv[-1,:,1] = 0.,1.
        self.group['Contact'].patch(pts,[0,1,0],255,uv)


def build(sites, cells):
    # The player can only see a few neighbourhoods from any given spot.
    bins = defaultdict(lambda: defaultdict(Mesh))
    for serial,bay in enumerate(sites):
        car = Coach(bay, serial, cells, bins[bay.section])
        car.shell()
        car.wheels()
        car.shadow()
    return [group[key].export(key, area)
            for area, group in sorted(bins.items()) for key in MATERIALS]
