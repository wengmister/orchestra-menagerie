"""Independent static loading and free-vibration checks for the distributed MJCF."""
import math

import mujoco as mj
import numpy as np

from orchestra_menagerie.generator.bowed import GRID, SEGMENTS
from helpers import MODELS, courses, fixed


def validate(d):
    if d.warning.number.any() or not np.isfinite(d.qpos).all():
        raise ArithmeticError("Invalid MuJoCo trajectory")


def static_load(name, u, mass=.06):
    """Four separate weighted plungers. Damping on the guides vanishes at rest."""
    if not GRID[1] <= u <= GRID[-2]:
        raise ValueError("Static audit excludes the two end spans")
    spec = fixed(name)
    C = courses(name, MODELS[name])
    for i,s in enumerate(C):
        nut, bridge = (spec.site(f"string{i}_{end}").pos for end in ("nut","bridge"))
        pos = (1-u)*nut + u*bridge + [0,0,s.radius+.00251]
        body = spec.worldbody.add_body(name=f"probe{i}", pos=pos)
        body.add_joint(type=mj.mjtJoint.mjJNT_SLIDE, axis=[0,0,-1], damping=8.)
        body.add_geom(name=f"ball{i}", type=mj.mjtGeom.mjGEOM_SPHERE, size=[.0025,0,0],
                      mass=mass, conaffinity=2)
    m = spec.compile()
    d = mj.MjData(m)
    dt = m.opt.timestep
    mj.mj_step(m,d,nstep=round(.16/dt))
    indices = [[m.joint(f"string{i}_{j}_down").qposadr[0] for j in range(1, SEGMENTS)]
               for i in range(4)]
    snapshots = []
    for _ in range(80):
        mj.mj_step(m,d,nstep=round(.001/dt))
        snapshots.append(d.qpos[indices])
    validate(d)
    pairs = {(m.geom(max(c.geom)).name, mj.mj_id2name(m,mj.mjtObj.mjOBJ_FLEX,max(c.flex)))
             for c in d.contact if max(c.flex)>=0 and max(c.geom)>=0}
    for i in range(4):
        if (f"ball{i}",f"string{i}") not in pairs:
            raise ArithmeticError(f"{name} course {i} at {u} lost contact")
    # Static Green's function for uniform string weight, sampled at each node.
    nodes = np.array(GRID[1:-1])
    rows = []
    for i,s in enumerate(C):
        sag = np.array([s.sag(u0) for u0 in nodes])
        motion = np.array(snapshots)[:,i,:] - sag
        deflection = np.array([np.interp(u,nodes,row) for row in motion])
        expected = mass*9.81/s.stiffness(u)
        rows.append((deflection.mean()/expected-1, np.ptp(deflection)/expected))
    return np.array(rows)


def frequencies(name):
    """Release a 0.1 mm first-mode displacement, measure positive-going periods."""
    m = fixed(name).compile()
    m.opt.gravity[:] = 0
    d = mj.MjData(m)
    for i in range(4):
        for j in range(1,SEGMENTS):
            d.joint(f"string{i}_{j}_side").qpos[0] = .0001*math.sin(math.pi*GRID[j])
    indices = [m.joint(f"string{i}_{SEGMENTS//2}_side").qposadr[0] for i in range(4)]
    sample = np.empty((round(.16/m.opt.timestep),4))
    for row in sample:
        mj.mj_step(m,d)
        row[:] = d.qpos[indices]
    validate(d)
    measured = []
    for wave in sample.T:
        ix = np.flatnonzero((wave[:-1] < 0) & (wave[1:] >= 0))
        if len(ix)<4:
            raise ArithmeticError("Missing free vibration")
        times = ix-wave[ix]/(wave[ix+1]-wave[ix])
        measured.append(1 / (m.opt.timestep*np.mean(np.diff(times))))
    return measured
