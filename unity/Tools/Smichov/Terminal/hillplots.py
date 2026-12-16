"""Inferred front gardens on the residential stretch of Na Konvářce.

© OpenStreetMap contributors via Protomaps, ODbL 1.0, see data/SURROUNDINGS.md.
The footprints and road anchor the composition. Gardens and flush decorative
stones to two doors of the generated villa 35184422304417 are estimates.
No new drive surface, property boundary or solid obstacle is implied.
"""
from math import cos, dist, sin, tau
import random

import numpy as np
import shapely as sh

import banks
from buildings import Batch, LIME, tint
import foliage
from surfaces import layer, polygon


# The first path turns around the north corner. The other follows the door normal.
PATHS = (((-6.25,-2011.53), (4.38,-2007.37)),
         ((-1.96,-2020.17), (6.24,-2016.54)),
         ((4.55,-2007.82), (4.79,-2008.28)))


def paving(stone, soil, rng):
    """Individual cast slabs with grass joints. Drape both halves over PG01."""
    slabs = []
    for a,b in PATHS:
        count = round(dist(a,b)/.56)
        along = np.subtract(b,a)/count
        side = along[::-1]*[-1,1]/np.linalg.norm(along)
        for i in range(count):
            mid = a + along*(i+.5) + side*rng.uniform(-.026,.026)
            half = rng.uniform(.416,.46)
            kinds = [(-1,-1),(1,-1),(1,1),(-1,1)]
            slabs.append([mid + side*u*half + along*v*.448 for u,v in kinds])
    xz = np.reshape(slabs,(-1,2))
    i,y,_,_ = foliage.surface_samples(xz, soil[:,:,[0,2]], soil[:,:,1])
    top = np.empty(len(xz))
    top[i] = y+.014
    for ring in np.column_stack((xz[:,0],top,xz[:,1])).reshape(-1,4,3):
        color = tint('b9b19e', rng.uniform(.86,1.04))
        for corners in ([0,1,2],[0,2,3]):
            points = ring[corners]
            stone.face(points, color, points[:,[0,2]]*.32)
        for a,b in zip(ring, np.roll(ring,-1,axis=0)):
            stone.face((b,a,a-[0,.045,0],b-[0,.045,0]), tint(color,.58))


def hollyhock(batch, plant):
    """Single flower spikes poking up through the low leaves. Pale tips open last."""
    rng = random.Random(plant.seed)
    color = rng.choice(('ed9994','b73748','eb6575','f5d9bb'))
    base = np.array((plant.x,plant.y-.04,plant.z))
    axis = np.array((rng.uniform(-.11,.11),plant.height+rng.uniform(.39,.71),rng.uniform(-.11,.11)))
    # Slender triangular stem, and a spiral of five shallow fluted cups.
    stem = [.009*np.array((cos(a),0,sin(a))) for a in (0,tau/3,-tau/3)]
    for i,b in enumerate(stem):
        a = stem[i-1]
        batch.face((base+a,base+a+axis,base+b+axis,base+b),'728241')
    for j in range(5):
        angle = plant.seed%6 + j*2.4
        radial = np.array((cos(angle),0,sin(angle)))
        side = np.array((sin(angle),0,-cos(angle)))
        eye = base + axis*(1-.094*j)
        rim = []
        for k in range(10):
            a = tau*k/10
            radius = (.046+.006*j)*(.79 if k%2 else 1)
            rim.append(eye + radius*(cos(a)*side + np.array((0,sin(a),0)) + .64*radial))
        for k,b in enumerate(rim):
            batch.face((eye,rim[k-1],b),color,corners=('934032',color,tint(color,1.14)))


def plants(rng):
    # Clip only short lengths. Turn back into the plots in places, leaving
    # gaps for the side entrances and the full apron of garage 35184422304182.
    rows = [
        ((-12.4,-1991.5),(-10.2,-1997.3), .95),
        ((-10.2,-1997.3),(-5.4,-1995.5), .79),
        ((-8,-2004.6),(-6.4,-2008.6), 1.21),
        ((-4.45,-2014.7),(-3.1,-2017.8), .86),
        ((.55,-2022.6),(5.7,-2020.4), .75),
        ((1.85,-2024.5),(5.45,-2031.2), 1.33),
        ((5.45,-2031.2),(9.05,-2029.0), 1.1),
        ((-16.5,-2027.8),(-12.2,-2035.2), .91),
        ((-9.2,-2040.4),(-4.3,-2048.5), 1.28),
        ((-4.3,-2048.5),(-8.6,-2051.0), 1.17),
        ((22.5,-2056.8),(26.2,-2063.0), .96),
        ((3.8,-2059),(8,-2066), 1.12),
        ((8,-2066),(5.05,-2067.75), .84),
        ((9.4,-2076.9),(12.4,-2082.6), .78),
    ]
    for a,b,h in rows:
        for x,z in np.linspace(a,b,round(dist(a,b)/.61),endpoint=False):
            yield x,z,'hedge',h*(1+.055*sin(z-x)),.66
    # Flowering thickets, cooler grass and warm tips in uneven drifts.
    for x,z,h in [(-8,-1994,1.68),(-10,-2004,.87),(-4,-2007,1.13),(-4.1,-2016,.76),
                  (2.1,-2012,.89),(3.8,-2021.8,.66),(6.1,-2026,1.54),(-15,-2036,1.26),
                  (-5,-2044,.78),(-2.2,-2050,1.6),(25.2,-2057,1.28),(26,-2066,.94),
                  (5,-2064,1.47),(11.6,-2078,1.8)]:
        for j in range(23):
            grass = j >= 6
            r = rng.random()**.5*(1.9 if grass else 1.17)
            angle = j*2.4
            height = rng.uniform(.18,.39) if grass else rng.uniform(.52,1.08)*h
            zone = rng.choice(('tuft','flowers')) if grass else 'shrub'
            yield x+r*cos(angle),z+r*sin(angle),zone,height,min(.89,.18+height*.56)


def build():
    road, = [sh.LineString(b['xz']) for b in layer('roads')['features']
             if b['id'] == 35184408235286]
    paved,_,walls,soil = banks.read_ground()
    soil = soil[(soil[:,:,2].min(axis=1)<-1985)&(soil[:,:,2].max(axis=1)>-2095)].astype(float)
    clearance = [sh.LineString(path).buffer(.92) for path in PATHS]
    # Protect the turn to the garage and the sightlines on the opposite side.
    clearance += [sh.LineString([(10,-2049),(14,-2041),(18.56,-2046.11)]).buffer(2.6),
                  sh.LineString([(-23.61,-2029.49),(-10.89,-2023.62)]).buffer(1.13)]
    clearance += [polygon(b) for b in layer('buildings')+layer('parts')]
    clearance += list(banks.boxes(walls))
    clearance += [sh.Point(x,z).buffer(1.38) for x,z,*_ in layer('foliage-collisions')]
    obstacles = sh.STRtree(clearance)
    leaves = foliage.Mesh(0,'LeafCanopy')
    stone = Batch()
    rng = random.Random(22651)
    paving(stone, soil, random.Random(22651))
    stock = list(plants(rng))
    roots = np.asarray([p[:2] for p in stock])
    points = sh.points(roots)
    offset = sh.distance(points,road)
    room = np.minimum.reduce([offset-6,19-offset,*(
        sh.distance(points,t.geometries[t.nearest(points)]) for t in (paved,obstacles))])
    use = np.flatnonzero(room>.35)
    samples = foliage.surface_samples(roots[use],soil[:,:,[0,2]],soil[:,:,1])
    for j,y,gx,gz in zip(*samples):
        i = use[j]
        x,z,zone,h,w = stock[i]
        grass = zone in ('tuft','flowers')
        width = min(w,(room[i]-.11)*(.96 if grass else .67))
        if width < .53*w:
            continue
        plant = foliage.Plant(x,z,offset[i],0,'grass' if grass else 'shrub',zone,
                              h,width,0,1,rng.getrandbits(32),y,gx,gz)
        if zone == 'shrub' and h < .88 and room[i] > .8:
            hollyhock(stone, plant)
        first = len(leaves.positions)
        foliage.Tree(plant,None,leaves)
        crown = np.asarray(leaves.positions[first:])[:,[0,2]]
        if np.linalg.norm(crown-[x,z],axis=1).max() > room[i]-.04:
            raise ValueError(f'Check planting clearance at {x}, {z}')
    leaves.info['name'] = 'Na Konvářce · villa gardens'
    detail = stone.export(('Na Konvářce','garden walks and flowers'),LIME)
    detail['doubleSided'] = True
    return [leaves.checked(), detail], []
