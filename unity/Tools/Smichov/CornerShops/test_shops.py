import json, math, os, unittest
H = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(H, '..', 'data')

def inside(p, o):
    x, z = p; c = False; n = len(o) // 2
    for i in range(n):
        x1, z1 = o[2*i], o[2*i+1]; x2, z2 = o[2*((i+1) % n)], o[2*((i+1) % n)+1]
        if (z1 > z) != (z2 > z) and x < (x2-x1)*(z-z1)/(z2-z1)+x1: c = not c
    return c

def edge_dist(p, o):
    n = len(o)//2; best = 1e9
    for i in range(n):
        a = (o[2*i], o[2*i+1]); b = (o[2*((i+1) % n)], o[2*((i+1) % n)+1])
        dx, dz = b[0]-a[0], b[1]-a[1]; L = dx*dx+dz*dz
        t = max(0, min(1, ((p[0]-a[0])*dx+(p[1]-a[1])*dz)/L)) if L else 0
        best = min(best, math.hypot(p[0]-a[0]-t*dx, p[1]-a[1]-t*dz))
    return best

class T(unittest.TestCase):
    def test_shops(self):
        S = json.load(open(os.path.join(H, 'shops.json')))['shops']
        B = {b['id']: b for b in json.load(open(os.path.join(D, 'buildings.json')))}
        self.assertEqual(len(S), 4)
        for s in S:
            for k in ('fascia_text', 'fascia_text_label', 'position_label', 'yaw_label', 'osm'):
                self.assertTrue(s.get(k), (s['id'], k))
            self.assertNotIn('abka', s['fascia_text'])
            self.assertNotIn('Z-BOX', s['fascia_text'].upper())
            if s['building']:
                o = B[s['building']]['outline']
                self.assertLess(edge_dist((s['x'], s['z']), o), 3.0, s['id'])
            else:
                for b in B.values():
                    self.assertGreater(edge_dist((s['x'], s['z']), b['outline']), 6.0, s['id'])
                    self.assertFalse(inside((s['x'], s['z']), b['outline']))
if __name__ == '__main__': unittest.main()
