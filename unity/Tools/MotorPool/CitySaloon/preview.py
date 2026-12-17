"""Flat-shaded software preview (side, front three-quarter, rear three-quarter).

    python3 unity/Tools/MotorPool/CitySaloon/preview.py [paint] OUT.png
"""
import sys, numpy as np, math
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from PIL import Image
import city_saloon as cs
def render(bs, yaw, pitch, out, W=640, H=400, scale=120):
    tris=[];cols=[]
    for b in bs:
        p=b['positions'].astype(float)
        if b['name'] in cs.WHEELS: p=p+np.array(cs.hubs()[b['name']])
        t=p[b['indices']]; c=b['colors'][b['indices']].mean(1)[:,:3]
        tris.append(t);cols.append(c)
    T=np.concatenate(tris);C=np.concatenate(cols)
    cy,sy=math.cos(yaw),math.sin(yaw);cp,sp=math.cos(pitch),math.sin(pitch)
    R=np.array([[cy,0,-sy],[0,1,0],[sy,0,cy]]);P=np.array([[1,0,0],[0,cp,-sp],[0,sp,cp]])
    V=(T-[0,.7,0])@R.T@P.T
    n=np.cross(V[:,1]-V[:,0],V[:,2]-V[:,0]);nl=np.linalg.norm(n,axis=1,keepdims=True)+1e-12;n/=nl
    light=np.array([.4,.7,.6]);light/=np.linalg.norm(light)
    shade=.35+.65*np.abs(n@light)
    img=np.full((H,W,3),235,np.uint8);zb=np.full((H,W),-1e9)
    S=V[:,:,:2]*[scale,-scale]+[W/2,H/2]
    for i in range(len(T)):
        s=S[i];z=V[i,:,2]
        x0,y0=np.floor(s.min(0)).astype(int);x1,y1=np.ceil(s.max(0)).astype(int)
        x0=max(x0,0);y0=max(y0,0);x1=min(x1,W-1);y1=min(y1,H-1)
        if x1<x0 or y1<y0: continue
        xs,ys=np.meshgrid(np.arange(x0,x1+1)+.5,np.arange(y0,y1+1)+.5)
        a,b,c=s;d=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        if abs(d)<1e-9: continue
        l1=((b[1]-c[1])*(xs-c[0])+(c[0]-b[0])*(ys-c[1]))/d
        l2=((c[1]-a[1])*(xs-c[0])+(a[0]-c[0])*(ys-c[1]))/d
        l3=1-l1-l2;m=(l1>=0)&(l2>=0)&(l3>=0)
        zz=l1*z[0]+l2*z[1]+l3*z[2]
        sub=zb[y0:y1+1,x0:x1+1];m&=zz>sub
        sub[m]=zz[m];img[y0:y1+1,x0:x1+1][m]=np.clip(C[i]*shade[i],0,255)
    Image.fromarray(img).save(out)
if __name__ == '__main__':
    paint = sys.argv[1] if len(sys.argv) > 2 else 'oat'
    out = sys.argv[-1] if len(sys.argv) > 1 else 'preview.png'
    bs = cs.batches(paint)
    views = [(90, 0), (35, 15), (215, 15)]
    tiles = []
    for k, (yaw, pitch) in enumerate(views):
        name = out + f'.{k}.png'
        render(bs, math.radians(yaw), math.radians(pitch), name)
        tiles.append(Image.open(name).convert('RGB'))
        __import__('os').remove(name)
    sheet = Image.new('RGB', (640, 1200))
    for k, t in enumerate(tiles):
        sheet.paste(t, (0, 400*k))
    sheet.save(out)
