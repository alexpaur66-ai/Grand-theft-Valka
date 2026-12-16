"""WGS 84 tangent frame centred on the first OSM point on Plzeňská, Anděl."""
import math
ORIGIN_LON=14.403841
ORIGIN_LAT=50.072006
def ecef(lon,lat):
    a=6378137.0
    f=1/298.257223563
    e2=f*(2-f)
    lam=math.radians(lon)
    phi=math.radians(lat)
    N=a/math.sqrt(1-e2*math.sin(phi)**2)
    return (N*math.cos(phi)*math.cos(lam),N*math.cos(phi)*math.sin(lam),N*(1-e2)*math.sin(phi))
def xz(lon,lat):
    """Metres right/east and up/north for WGS 84 longitude and latitude inputs."""
    phi=math.radians(ORIGIN_LAT)
    lam=math.radians(ORIGIN_LON)
    dx,dy,dz=(a-b for a,b in zip(ecef(lon,lat),ecef(ORIGIN_LON,ORIGIN_LAT)))
    east=-math.sin(lam)*dx+math.cos(lam)*dy
    north=-math.sin(phi)*(math.cos(lam)*dx+math.sin(lam)*dy)+math.cos(phi)*dz
    return (east,north)
if __name__=='__main__':
    print('origin',xz(ORIGIN_LON,ORIGIN_LAT))
    print('end',xz(14.401554,50.057914))
