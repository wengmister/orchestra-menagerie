"""Press a fingertip against everything that is drawn and see whether something holds it."""
import mujoco as mj
import numpy as np

FINGER = .0075  # m, radius of a fingertip
SINK = .002     # m, how deep it may enter the drawn surface before it has to touch something
CAPSULE, CYLINDER, ELLIPSOID, BOX, MESH, SPHERE = (int(getattr(mj.mjtGeom, "mjGEOM_"+kind)) for kind in
                                                   ("CAPSULE", "CYLINDER", "ELLIPSOID", "BOX", "MESH", "SPHERE"))


def directions(count):
    """Evenly spread unit vectors."""
    z = 1-(2*np.arange(count)+1)/count
    angle = np.arange(count)*np.pi*(3-5**.5)
    return np.column_stack((np.sqrt(1-z*z)*np.cos(angle), np.sqrt(1-z*z)*np.sin(angle), z))


def surface(m, g):
    """Points on a geom and outward normals, both in its own frame."""
    kind, size = m.geom_type[g], m.geom_size[g]
    n = directions(40)
    if kind in (SPHERE, ELLIPSOID):
        half = np.full(3, size[0]) if kind == SPHERE else size
        points = n*half
        normals = points/half**2
    elif kind in (CAPSULE, CYLINDER):
        r, half = size[:2]
        side = np.column_stack((np.cos(np.arange(8)*np.pi/4), np.sin(np.arange(8)*np.pi/4), np.zeros(8)))
        steps = np.linspace(-half, half, 2+int(half/.004))
        points = np.concatenate([side*[r, r, 0]+[0, 0, z] for z in steps])
        normals = np.tile(side, (len(steps), 1))
        caps = np.array([[0, 0, s*(half+(r if kind == CAPSULE else 0))] for s in (-1, 1)])
        points, normals = np.r_[points, caps], np.r_[normals, np.sign(caps)]
    elif kind == BOX:
        points, normals = [], []
        for axis in range(3):
            for sign in (-1, 1):
                for a in (-.7, 0, .7):
                    for b in (-.7, 0, .7):
                        p = np.insert([a, b], axis, sign)*size
                        points.append(p)
                        normals.append(sign*np.eye(3)[axis])
    elif kind == MESH:
        mesh = m.geom_dataid[g]
        start, count = m.mesh_faceadr[mesh], m.mesh_facenum[mesh]
        corners = m.mesh_vert[m.mesh_vertadr[mesh]+m.mesh_face[start:start+count]].astype(float)
        points = corners.mean(1)
        normals = np.cross(corners[:, 1]-corners[:, 0], corners[:, 2]-corners[:, 0])
        keep = np.linalg.norm(normals, axis=1) > 0
        points, normals = points[keep], normals[keep]
    else:
        raise ValueError("Unexpected kind of geom")
    points, normals = np.array(points), np.array(normals)
    return points, normals/np.linalg.norm(normals, axis=1)[:, None]


def drawn(m):
    """Geoms that the viewer shows by default."""
    return [g for g in range(m.ngeom) if m.geom_rgba[g, 3] > 0 and m.geom_group[g] < 3 and m.geom(g).name != "finger"]


def with_finger(spec, radius=FINGER):
    """Add a fingertip that can be put anywhere. The instrument keeps its free root, as MuJoCo
    ignores contacts between two bodies that are fixed to the world."""
    body = spec.worldbody.add_body(name="finger", mocap=True)
    body.add_geom(name="finger", type=mj.mjtGeom.mjGEOM_SPHERE, size=[radius, 0, 0], rgba=[1, 0, 0, 1])
    m = spec.compile()
    return m, mj.MjData(m)


def gaps(spec, qpos=None):
    """Names or numbers of drawn geoms that let the finger sink in, with the share of such points."""
    m, d = with_finger(spec)
    if qpos:
        for joint, value in qpos.items():
            d.joint(joint).qpos[0] = value
    finger = m.geom("finger").id
    d.mocap_pos[0] = [0, 0, 9]
    mj.mj_forward(m, d)
    frames = {g: (d.geom_xpos[g].copy(), d.geom_xmat[g].reshape(3, 3).copy()) for g in drawn(m)}
    result = {}
    for g, (origin, turn) in frames.items():
        points, normals = surface(m, g)
        points, normals = points @ turn.T+origin, normals @ turn.T
        missed = 0
        for center in points+normals*(FINGER-SINK):
            d.mocap_pos[0] = center
            mj.mj_kinematics(m, d)
            mj.mj_collision(m, d)
            missed += not any(finger in c.geom for c in d.contact)
        if missed:
            mesh = m.mesh(m.geom_dataid[g]).name if m.geom_type[g] == MESH else ""
            result[g] = (m.body(m.geom_bodyid[g]).name, m.geom(g).name or mesh or "unnamed", missed/len(points))
    return result
