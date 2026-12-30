"""Compare passive valve returns with the free linear oscillator in docs/modeling/piston_valves.md."""
from dataclasses import dataclass

import mujoco as mj
import numpy as np

from orchestra_menagerie.generator import parameters
from orchestra_menagerie.generator.pistons import GRAVITY, Valve
from helpers import MODELS, xml


# Rotation of the fixed instrument about Y. Gravity stays at world -Z.
POSES = {"down": (1,0,0,0), "side": (2**-.5,0,2**-.5,0), "up": (0,0,1,0)}


@dataclass
class Return:
    t90: float
    trajectory_error: float
    overshoot: float
    settled: float
    neighbor_motion: float


def supported(name, pose, action="nominal"):
    spec = mj.MjSpec.from_string(xml(name, fixed=True, valve_action=action))
    spec.body(name).quat = POSES[pose]
    return spec.compile()


def release(m, i, valve, gravity):
    """Start exactly at the depressed stop, zero velocity, no probe or imposed force."""
    d = mj.MjData(m)
    j = m.joint(f"valve{i}").qposadr[0]
    d.qpos[j] = valve.stroke
    dt = m.opt.timestep
    times = np.arange(round(.15/dt)+1)*dt
    positions = np.empty((len(times),m.nq))
    velocity = np.empty_like(times)
    positions[0], velocity[0] = d.qpos, 0.
    for s in range(1,len(times)):
        mj.mj_step(m,d)
        positions[s], velocity[s] = d.qpos, d.qvel[j]
    if (d.warning.number.any() or not np.isfinite(positions).all()
            or not np.isfinite(velocity).all() or abs(d.time-times[-1]) > 1e-9):
        raise ValueError("Invalid release simulation")
    q = positions[:,j]
    target = .1*valve.stroke
    hits = np.flatnonzero(q <= target)
    if not len(hits):
        raise ValueError("Valve never returned through 90% of its stroke")
    a = hits[0]-1
    t90 = times[a] + dt*(q[a]-target)/(q[a]-q[a+1])
    exact = [valve.release(t,gravity) for t in times[:a+1]]
    error = max(abs(q[:a+1]-exact))
    outside = np.flatnonzero((abs(q) > .01*valve.stroke) | (abs(velocity) > .01))
    settled = (outside[-1]+1)*dt
    return Return(t90, error, max(0.,-min(q)), settled,
                  np.max(abs(np.delete(positions,j,axis=1))))


def comparisons(name, pose, action="nominal"):
    v = Valve(parameters(name,action))
    gravity = GRAVITY[pose]
    m = supported(name,pose,action)
    dt = m.opt.timestep
    for i in range(MODELS[name]["valves"]):
        m.opt.timestep = dt
        full = release(m,i,v,gravity)
        m.opt.timestep = dt/2
        half = release(m,i,v,gravity)
        yield i, v.t90(gravity), full, half
