"""Assemble the player shell, its hinged trim and the detailed cabin."""
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
for source in (TOOLS, TOOLS/'MotorPool', HERE.parent/'Coachwork', HERE.parent/'Cabin'):
    sys.path.insert(0, str(source))

import cabin as cb  # noqa: E402
import coachwork as cw  # noqa: E402
from MotorPool.bake import contact  # noqa: E402

cs = cw.cs
WINDOW_ALPHA = 82
REVERSE_X = (.292, .394)
REVERSE_Y = (.605, .704)
LEFT_MIRROR_Z = .738
MIRROR_Y = .915


class PlayerShell(cw.Coachwork):
    """Bare player shell with the study's jambs, glass and moving hardware."""

    # Clears the outer end of the detailed dashboard through the first part of
    # the opening. The same original handle and cup still move with the card.
    pull_handle_z = .490

    def __init__(self, paint):
        super().__init__(paint)
        self.paint = cs.color('ffffff')

    def cabin(self):
        # The detailed cabin supplies all floor, seat, dash and lining meshes.
        pass

    def mirror(self, side):
        if side == 1:
            super().mirror(side)

    def faces(self):
        super().faces()
        rear = -cs.L
        for side in (-1, 1):
            xs = sorted(side * x for x in REVERSE_X)
            lens = [[(x, y, rear-.021) for x in xs] for y in REVERSE_Y]
            self.grid(lens, [0, 0, -1], cs.color('91968d'), 'Inserts')


class PlayerCabin(cb.Interior):
    """Cabin upholstery with the left front card separate from fixed trim."""

    def side_liner(self, side):
        if side == 1:
            super().side_liner(side)
            return
        ys = np.linspace(.30, .83, 12)
        self.lining(side, ys, np.linspace(cs.DECK_Z, cw.REAR_Z-.003, 12))
        self.lining(side, ys, np.linspace(cw.front_z(ys)+.007, cs.COWL_Z, 3).T)

        # The card fits between the original shut faces and under the window
        # seal. Its hardware is already detailed by the coachwork builder.
        height = np.linspace(cw.BOTTOM_Y+.003, cs.BELT-.004, 14)
        span = np.linspace(cw.REAR_Z+.003, cw.front_z(height)-.003, 13).T
        self.lining(side, height, span, 'Left door card', plane=-.752)

    def wing_mirror(self, side, part='Mirror'):
        if side == 1:
            super().wing_mirror(side, part)


def move_door_part(batch, name):
    return dict(batch, part='doorL', name=name,
                positions=(batch['positions'].astype(float)-cw.HINGE).astype('<f4'))


def merge_trim(trim, lining):
    result = dict(trim)
    for key in ('positions', 'normals', 'colors'):
        result[key] = np.concatenate((trim[key], lining[key]))
    result['indices'] = np.concatenate((trim['indices'], lining['indices']+len(trim['positions'])))
    return result


def wheelhouse_relief(trim, side, z_hub):
    # The detailed study's full-width floor and rear seat are visible through
    # the wheel openings unless they stop inside the stock wheelhouse. Cut a
    # conservative twelve-sided section around the existing liner.
    radius = cs.ARCH_R + .008
    inner_wall = cs.LINER_X - .008
    y_hub = cs.TYRE_R
    triangles = trim['positions'][trim['indices']]
    lo, hi = triangles.min(1), triangles.max(1)
    reaches_side = (hi[:,0] > inner_wall) if side == 1 else (lo[:,0] < -inner_wall)
    extent = radius / np.cos(np.pi/12)
    near = (reaches_side & (lo[:,2] < z_hub+extent) & (hi[:,2] > z_hub-extent)
            & (lo[:,1] < y_hub+extent) & (hi[:,1] > y_hub-extent))
    if not near.any():
        return trim
    keep = cw.take(trim, ~near)
    rail = cw.take(trim, near)
    planes = [lambda p: side*p[0]-inner_wall]
    for angle in np.arange(12) * np.pi/6:
        y, z = np.cos(angle), np.sin(angle)
        planes.append(lambda p, y=y, z=z: radius-(p[1]-y_hub)*y-(p[2]-z_hub)*z)
    for plane in planes:
        sliced = cw.split(rail, plane)
        centres = sliced['positions'][sliced['indices']].mean(1)
        inside = np.array([plane(p) > 0 for p in centres])
        if not inside.all():
            keep = merge_trim(keep, cw.take(sliced, ~inside))
        if not inside.any():
            break
        rail = cw.take(sliced, inside)
    return keep


def left_mirror():
    # Slide the case rearward on the door so its blunt right edge sweeps
    # behind the raked A-pillar and retains the study's outside width.
    shell = cs.Saloon('pine')
    x = -cs.side_x(.80, MIRROR_Y)
    z = LEFT_MIRROR_Z
    shell.box((x-.075, MIRROR_Y-.035, z-.025), (x+.010, MIRROR_Y+.035, z+.025),
              cs.BLACK, 'case')
    pane = [[(xx, yy, z-.026) for xx in (x-.065, x)] for yy in (MIRROR_Y-.029, MIRROR_Y+.029)]
    shell.grid(pane, [0, 0, -1], cb.MIRROR_GLASS, 'pane')
    case = move_door_part(shell.group['case'].export('Trim', 0), 'Trim')
    mirror = move_door_part(shell.group['pane'].export('Trim', 0), 'Mirror')
    mirror.update(smoothness=.96, metallic=1.)
    return case, mirror


def relieve_sash(batch):
    # The tilted hinge carries the sash past the drip rail and B-pillar on
    # the first degree of opening. Give those two edges a small seal gap.
    pos = batch['positions'].copy()
    world = pos.astype(float)+cw.HINGE
    height = world[:,1]
    rear_edge = np.clip((cw.greenhouse_u(world)-.36)/.035, 0, 1)
    belt = np.clip((height-cs.BELT)/.04, 0, 1)
    pos[:,2] += .008*rear_edge*belt
    pos[:,1] -= .008*np.clip((height-1.34)/.035, 0, 1)
    return dict(batch, positions=pos)


def reverse_lamp():
    mesh = cs.Mesh()
    lo, hi = (REVERSE_X[0]+.007, REVERSE_X[1]-.007)
    ys = (REVERSE_Y[0]+.007, REVERSE_Y[1]-.007)
    rgb = np.array([cs.color('dcded4'), cs.color('f9f6e9'), cs.color('dcded4')])
    for side in (-1, 1):
        xs = np.linspace(*sorted((side*lo, side*hi)), 3)
        lens = [[(x, y, -cs.L-.023) for x in xs] for y in ys]
        mesh.patch(lens, [0, 0, -1], rgb)
    return dict(mesh.export('Trim', 0), part='reverse', name='reverse',
                mode='unlit', metallic=0, smoothness=0)


def exterior_glass(batch):
    colors = batch['colors'].copy()
    colors[:,3] = WINDOW_ALPHA
    return dict(batch, colors=colors, doubleSided=True)


def batches():
    body, door = cw.build(model=PlayerShell)
    cabin = PlayerCabin().build()
    # Export the fixed and moving cabin meshes from the same build.
    interior = cb.mesh_batches(cabin)
    trim = next(i for i,b in enumerate(interior) if b['name'] == 'Trim')
    for side in (-1, 1):
        for z_hub in (-cs.AXLE, cs.AXLE):
            interior[trim] = wheelhouse_relief(interior[trim], side, z_hub)
    card = move_door_part(cabin.group['Left door card'].export('Trim', 0), 'Trim')
    case, mirror = left_mirror()
    fixed = []
    for b in body:
        name = b['name']
        if name == 'Glass':
            b = exterior_glass(b)
        part = name if name in (*cw.LIGHTS, *cs.WHEELS) else 'body'
        fixed.append(dict(b, part=part))
    moving = []
    for b in door:
        name = {'doorFL': 'Paint', 'doorFLTrim': 'Trim', 'doorFLGlass': 'Glass'}[b['name']]
        batch = relieve_sash(dict(b, part='doorL', name=name))
        if name == 'Trim':
            batch = merge_trim(merge_trim(batch, card), case)
        if name == 'Glass':
            batch = exterior_glass(batch)
        moving.append(batch)
    shadow = contact()
    track = cw.CONTRACT['wheels']['track']*.5
    axle = cw.CONTRACT['wheels']['wheelbase']*.5
    shadow['positions'] *= [track, 1., axle]
    return fixed+moving+[mirror, reverse_lamp(), shadow], interior
