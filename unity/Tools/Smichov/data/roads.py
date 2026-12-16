"""Reproduce the street and rail detail from the cited ODbL vector extract."""
from pathlib import Path
from collections import defaultdict, Counter
import csv, json, math, sys, hashlib, gzip, argparse
from pmtiles.reader import Reader, MmapSource
import mapbox_vector_tile as mvt
from shapely.geometry import LineString, box, Point
from shapely.ops import linemerge, unary_union
from shapely import set_precision
from projection import xz, ORIGIN_LON, ORIGIN_LAT

PMHASH='e15e6b2ba1bda5ab7122a6b8b712c7732fc954c957f17d7d6bc8fe8bd031deae'
ZOOM=15
N=1<<ZOOM

def xy(lon,lat):
    return ((lon+180)/360*N,(1-math.asinh(math.tan(math.radians(lat)))/math.pi)*N/2)
def ll(x,y):
    return (x/N*360-180, math.degrees(math.atan(math.sinh(math.pi*(1-2*y/N)))))
def lines(g):
    if g.is_empty:return
    if isinstance(g, LineString):
        if g.length>0:yield g
    elif hasattr(g,'geoms'):
        for p in g.geoms:yield from lines(p)
def features(pm, routefile, clip=None):
    raw=Path(pm).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PMHASH:raise ValueError('Use the specified Prague extract dated 7 October 2026')
    rows=list(csv.DictReader(open(routefile)))
    path=LineString([(float(row['x']),float(row['z'])) for row in rows])
    buffer=path.buffer(150) if clip is None else clip
    xmin,ymax=map(int,xy(min(float(p['longitude']) for p in rows)-.004,min(float(p['latitude']) for p in rows)-.002))
    xmax,ymin=map(int,xy(max(float(p['longitude']) for p in rows)+.004,max(float(p['latitude']) for p in rows)+.002))
    grouped=defaultdict(list); prop={}
    with open(pm,'rb') as f:
        reader=Reader(MmapSource(f))
        for tx in range(xmin,xmax+1):
            for ty in range(ymin,ymax+1):
                tile=reader.get(ZOOM,tx,ty)
                if not tile:raise ValueError(f'Missing tile {ZOOM}/{tx}/{ty}')
                layer=mvt.decode(gzip.decompress(tile),default_options={'y_coord_down':True})['roads']
                ext=layer['extent'];core=box(0,0,ext,ext)
                for f in layer['features']:
                    props=f['properties']; geom=f['geometry']
                    if geom['type'] not in ('LineString','MultiLineString'):continue
                    ident=f['id']
                    tags=(ident,props.get('name','').replace('\xa0',' '),props.get('kind',''),props.get('kind_detail',''),props.get('oneway',''),props.get('is_bridge',False),props.get('is_tunnel',False),props.get('access',''))
                    prop[tags]=dict(zip(('id','name','kind','detail','onewayTag','bridge','tunnel','access'),tags))
                    prop[tags]['oneway']=props.get('oneway')=='yes'
                    coords=geom['coordinates'] if geom['type']=='MultiLineString' else [geom['coordinates']]
                    for rawline in coords:
                        for piece in lines(LineString(rawline).intersection(core)):
                            road=LineString([xz(*ll(tx+u/ext, ty+v/ext)) for u,v in piece.coords])
                            if not road.intersects(buffer):continue
                            for piece2 in lines(road.intersection(buffer)):
                                for cover in lines(set_precision(piece2,0.01)):
                                    grouped[tags].append(cover)
    allroads=[]
    for tags,parts in sorted(grouped.items()):
        road=unary_union(parts)
        if road.geom_type=='MultiLineString':
            road=linemerge(road,directed=True)
        for g in lines(road):
            if g.length<.05:continue
            coordinates=[[round(x,2),round(z,2)] for x,z in g.coords]
            allroads.append(dict(**prop[tags],xz=coordinates))
    return allroads

def make(pm,routefile,folder):
    allroads = features(pm, routefile)
    def write(file,items):
        with open(Path(folder,file),'w') as f:
            json.dump({'source':'© OpenStreetMap contributors via Protomaps 20261007, ODbL 1.0','license':'https://opendatacommons.org/licenses/odbl/1-0/','attribution':'https://www.openstreetmap.org/copyright','origin':[ORIGIN_LON,ORIGIN_LAT],'convention':'[east,north] metres. id is a tile feature ID. onewayTag is empty if the attribute was omitted.','features':items},f,separators=(',',':'),ensure_ascii=False)
            f.write('\n')
    write('roads.json',allroads)
    write('tram.json',[r for r in allroads if r['detail']=='tram'])
    print(len(allroads),'geometries',sum(len(r['xz']) for r in allroads),'vertices',Counter(r['detail'] for r in allroads))
    return allroads

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('map',type=Path)
    a.add_argument('--route',type=Path,default=Path('route.csv'))
    a.add_argument('--output',type=Path,default=Path('.'))
    args=a.parse_args()
    make(args.map,args.route,args.output)
