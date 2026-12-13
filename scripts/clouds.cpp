// Optional art tool. It is not part of game startup or the JS build.
// Integrate the same three-dimensional cloud field under two sun angles.
// The emitted hemisphere is opacity, noon irradiance and dusk irradiance.
// g++ -O3 -std=c++17 -fopenmp scripts/clouds.cpp -o /tmp/clouds
// /tmp/clouds 3072 | ffmpeg -loglevel error -f image2pipe -vcodec ppm -i - -c:v libwebp -quality 91 -frames:v 1 /tmp/clouds.webp
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>

using std::max;
using std::min;
struct Point {
    float x,y,z;
    Point operator+(Point b) const {return {x+b.x,y+b.y,z+b.z};}
    Point operator*(float t) const {return {x*t,y*t,z*t};}
};
float mix(float a,float b,float t){return a+(b-a)*t;}
float unit(float t){return std::clamp(t,0.f,1.f);}
float smooth(float t){return t*t*(3-2*t);}
float smooth(float a,float b,float v){return smooth(unit((v-a)/(b-a)));}
unsigned char channel(float n){return (unsigned char)(unit(n)*255+.5f);}

// Periodic 3D value noise. The domain in kilometres is skewed between octaves
// to hide the lattice, and sampled at higher frequencies for edge erosion.
constexpr int side=64;
float grid[side*side*side];
inline float cell(int x,int y,int z){return grid[(x&63)+((y&63)<<6)+((z&63)<<12)];}
inline float noise(Point p) {
    int x=floorf(p.x),y=floorf(p.y),z=floorf(p.z);
    const float i=smooth(p.x-x),j=smooth(p.y-y),k=smooth(p.z-z);
    return mix(mix(mix(cell(x,y,z), cell(x+1,y,z),i),
                   mix(cell(x,y+1,z), cell(x+1,y+1,z),i),j),
               mix(mix(cell(x,y,z+1), cell(x+1,y,z+1),i),
                   mix(cell(x,y+1,z+1), cell(x+1,y+1,z+1),i),j),k);
}
Point scale(Point p){
    return {1.504f*p.x+1.371f*p.z+8.1f, 2.071f*p.y+7.13f, -1.371f*p.x+1.504f*p.z+4.32f};
}
const float floorKm=1.48f, depthKm=1.57f, topKm=floorKm+depthKm;
template<bool detail>
inline float density(Point q){
    float h=(q.y-floorKm)/depthKm;
    if(h<=0 || h>=1)return 0;
    float weather=noise({.32f*q.x,2.3f,.33f*q.z});
    Point p={q.x*.83f+.29f*h+5.33f,q.y*1.17f+2.7f,q.z*.97f+1.4f};
    float base=noise(p);
    if(base*.54f+weather*.21f<.23f)return 0;
    p=scale(p);
    float roll=noise(p);
    p=scale(p);
    float ripple=noise(p);
    float d=.43f*base+.18f*weather+.19f*roll+.112f*ripple;
    if(detail){
        p=scale(p);
        d+=.052f*noise(p);
        p=scale(p);
        d+=.033f*noise(p);
        p=scale(p);
        d+=.019f*noise(p);
        d+=.012f*noise(scale(p));
    }else{
        d+=.058f;
    }
    // A flat condensation level, scalloped edges and rising billows.
    float profile=.096f*smooth(.0f,.115f,h)-.173f*h*h-.08f*smooth(.63f,1.f,h);
    return smooth(.617f,.79f,d+profile)*smooth(.0f,.045f,h);
}
inline float sunlight(Point p,Point dir){
    float ray=.027f, depth=0, step=.054f;
    for(int i=0;i<8;i++){
        Point sample=p+dir*ray;
        if(sample.y>topKm || depth>5.3f) break;
        depth+=density<false>(sample)*step*10.8f;
        ray+=step;
        step*=1.51f;
    }
    // A small broad component survives self-shadow, as with multiple scattering.
    return .69f*expf(-depth)+.31f*expf(-.23f*depth);
}
Point sampleSky(float azimuth, float elevation, float quality){
    const float s=max(.033f,sinf(elevation)),c=cosf(elevation);
    const Point dir={sinf(azimuth)*c,s,-cosf(azimuth)*c};
    const Point origin={.52f,0.f,1.63f};
    const Point noon={-.262f,.465f,-.846f}, dusk={-.299f,.196f,-.934f};
    const float t0=floorKm/s, stop=topKm/s;
    const int steps=std::clamp(int(quality*37.f/(.125f+s)),22,370);
    const float dt=(stop-t0)/steps;
    float alpha=0.f,hi=0.f,lo=0.f;
    for(int i=0;i<steps && alpha<.995f;i++){
        float t=t0+(i+.5f)*dt;
        Point q=origin+dir*t;
        float rho=density<true>(q);
        if(rho<.0005f) continue;
        float contribution=(1-alpha)*(1-expf(-rho*dt*14.f));
        float alt=(q.y-floorKm)/depthKm;
        float edge=.073f*(1.f-smooth(.09f,.69f,rho));
        hi+=contribution*(.79f*sunlight(q,noon)+.17f*alt+edge);
        lo+=contribution*(.79f*sunlight(q,dusk)+.17f*alt+edge);
        alpha+=contribution;
    }
    return {alpha,hi,lo};
}
int main(int argc,char** argv){
    const int w=argc>1?std::atoi(argv[1]):3072,h=w/4;
    if(w<128 || w>8192 || w%4)return 1;
    uint32_t seed=argc>2 ? std::strtoul(argv[2],nullptr,10) : 3333;
    for(float& n:grid){
        seed=1664525u*seed+1013904223u;
        n=float(seed>>8)/16777216.f;
    }
    const float pi=3.14159265359f;
    std::vector<unsigned char> data(3*w*h);
    #pragma omp parallel for schedule(dynamic)
    for(int y=0;y<h;y++){
        for(int x=0;x<w;x++){
            float a=((x+.5f)/w-.5f)*2*pi;
            float b=(1-(y+.5f)/h)*pi*.5f;
            Point color=sampleSky(a,b,w<1500?.64f:1.55f);
            int i=3*(y*w+x);
            data[i]=channel(color.x);
            data[i+1]=channel(color.y);
            data[i+2]=channel(color.z);
        }
    }
    std::printf("P6\n%d %d\n255\n",w,h);
    return std::fwrite(data.data(),1,data.size(),stdout)==data.size()?0:1;
}
