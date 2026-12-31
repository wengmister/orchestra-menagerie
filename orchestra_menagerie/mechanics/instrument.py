"""One freely moving catalog instrument with a faster solver where it applies."""
from ctypes import CDLL, c_int, c_void_p
from functools import cache
from operator import index

import mujoco as mj
import numpy as np

from .. import get, load
from .._data import MECHANICS_LIBRARY, is_built
from .pair import local_pair, source_tree
from .parameters import strings_parameters, panels_parameters, harp_parameters


@cache
def _library():
    if not is_built(MECHANICS_LIBRARY):
        raise RuntimeError("Build the native solvers first with python -m orchestra_menagerie.build")
    lib = CDLL(str(MECHANICS_LIBRARY))

    lib.mechanics_version.restype = c_int
    if lib.mechanics_version() != mj.mj_version():
        raise RuntimeError("MuJoCo changed. Run python -m orchestra_menagerie.build again")

    class Vector(np.ctypeslib.ndpointer(dtype=np.float64, ndim=1, flags="C_CONTIGUOUS")):
        @classmethod
        def from_param(cls, value):
            # Do not allocate a cyclic ctypes.cast pointer for every buffer.
            pointer = c_void_p(super().from_param(value).data)
            pointer.owner = value
            return pointer

    for fn in (lib.strings3_step, lib.panels_step, lib.harp_step):
        fn.argtypes = [Vector]*5+[c_int,c_int]
        fn.restype = c_int
    lib.strings3_step.argtypes += [c_void_p, c_void_p, c_int, c_int, Vector, Vector]
    return lib


def _validate(m):
    if (m.jnt_type[0] != mj.mjtJoint.mjJNT_FREE or m.njnt != m.nv-5
            or m.nq != m.nv+1 or m.neq or m.nu or m.nsensor or m.nplugin
            or np.any(m.body_parentid[2:] != 1) or np.any(m.body_pos[1])
            or np.any(m.body_iquat != (1.,0.,0.,0.)) or np.any(m.body_quat != (1.,0.,0.,0.))
            or np.any(m.dof_armature) or np.any(m.dof_frictionloss)
            or np.any(m.body_gravcomp) or np.any(m.jnt_pos) or np.any(m.qpos0[7:])
            or m.opt.enableflags or m.opt.disableflags):
        raise ValueError("Expected a standalone passive Menagerie model")
    if m.nflex:
        if m.npair or m.opt.integrator != mj.mjtIntegrator.mjINT_EULER:
            raise ValueError("Expected Euler integration without explicit pairs")
    elif (m.opt.integrator != mj.mjtIntegrator.mjINT_IMPLICITFAST or
          np.any(m.geom_contype[:,None] & m.geom_conaffinity[None,:])):
        raise ValueError("Expected isolated panels or harp")


class Instrument:
    """Independent, unmodified catalog model and its persistent MjData.

    Supply state and generalized loads through data. Keep model parameters
    fixed after construction except for gravity. For composed worlds, use
    MuJoCo directly. The fast path covers a batch with constant applied
    generalized forces. The final step always goes through mj_step.
    """

    def __init__(self, name, *, preview=False, intermediate_strings=False):
        """Select a 200 µs bowed instrument with intermediate_strings=True."""
        if intermediate_strings:
            from ..generator import xml

            source = xml(name, intermediate_strings=True)
            if preview:
                scene = get(name).xml("scene").read_text(encoding="utf8")
                m = mj.MjModel.from_xml_string(scene, assets={f"{name}.xml": source.encode()})
            else:
                m = mj.MjModel.from_xml_string(source)
        else:
            m = load(name, "scene" if preview else name)
        self._model, self._data = m, mj.MjData(m)
        self._fn = None
        self.last_fast_steps = 0
        self._settings = (m.opt.timestep, m.opt.integrator, m.opt.solver)
        # The reduced grid has added joint inertia. Its 50 steps per 10 ms
        # run in MuJoCo, outside the fixed-size, zero-armature catalog kernel.
        if intermediate_strings:
            return
        if m.nflex:
            _validate(m)
            self._params, self._planes = strings_parameters(m)
            # MuJoCo 4.2 merges the two neighboring contacts at a vertex.
            self._paired = tuple(map(int, mj.__version__.split('.')[:2])) < (4, 2)
            self._tree = source_tree(name) if self._paired else None
            self._pairs = {}
            self._active = None
            self._fn = _library().strings3_step
        elif name == "harp":
            _validate(m)
            self._params = harp_parameters(m)
            self._fn = _library().harp_step
        elif name in ("glockenspiel", "snare_drum", "bass_drum", "cymbal", "timpani"):
            _validate(m)
            self._params = panels_parameters(m)
            self._fn = _library().panels_step

    @property
    def model(self):
        return self._model

    @property
    def data(self):
        return self._data

    def step(self, nstep=1):
        """Advance nstep original physics ticks. No elapsed time is dropped."""
        n = index(nstep)
        if not 1 <= n <= 2**31-1:
            raise ValueError("Expected a positive 32-bit step count")
        self._step(n, None)

    def replay(self, forces):
        """Apply one generalized force vector per physics tick.

        The final vector remains in data.qfrc_applied. Do not include the
        instrument's own passive forces or internally solved reactions.
        """
        loads = np.ascontiguousarray(forces, dtype=float)
        if (loads.ndim != 2 or loads.shape[1] != self.model.nv or
                not 1 <= len(loads) <= 2**31-1 or not np.isfinite(loads).all()):
            raise ValueError("Expected a nonempty array of finite per-step loads")
        self._step(len(loads), loads)

    def _board(self, n):
        """A previous MuJoCo contact is only a hint. Recheck geometry every tick."""
        d = self.data
        if self._paired and n > 32 and d.ncon == 2:
            a, b = d.contact[0], d.contact[1]
            course, edge, mesh = int(a.flex[1]), int(a.elem[1]), int(a.geom[0])
            if (0 <= course < 4 and 0 <= edge < 27 and 0 <= mesh < 6
                    and b.flex[1] == course and b.elem[1] == edge+1 and b.geom[0] == mesh):
                key = (27*course+edge, mesh)
                if key not in self._pairs:
                    if len(self._pairs) >= 8:
                        self._pairs.pop(next(iter(self._pairs)))
                    self._pairs[key] = local_pair(self.model, *key, self._tree)
                self._active = key
        if n > 32 and self._active is not None:
            local, state = self._pairs[self._active]
            return local._address, state._address, *self._active, d.qacc_warmstart, self._planes
        return None, None, -1, -1, d.qacc_warmstart, self._planes

    def _step(self, n, loads):
        m, d = self.model, self.data
        # Replaying from mj_resetData must take the same initial path.
        if self._fn and m.nflex and d.time == 0.:
            self._active = None
        done = fast = 0
        if (self._fn and n>1 and not m.opt.disableflags and not m.opt.enableflags
                and (m.opt.timestep,m.opt.integrator,m.opt.solver) == self._settings
                and not np.any(d.xfrc_applied) and not m.opt.density and not m.opt.viscosity
                and mj.get_mjcb_control() is None and mj.get_mjcb_passive() is None
                and mj.get_mjcb_contactfilter() is None):
            # For merged contacts, tiny free-flight roundoff can decide which
            # adjacent edge survives. Replay the whole impact block through
            # MuJoCo. The unpaired kernel only mutates positions and velocities.
            replay_impact = m.nflex and not self._paired
            if replay_impact:
                q0, v0 = d.qpos.copy(), d.qvel.copy()
            while done < n-1:
                drive = d.qfrc_applied if loads is None else loads[done:].ravel()
                extra = self._board(n) if m.nflex else ()
                used = self._fn(self._params, d.qpos, d.qvel, drive, m.opt.gravity,
                                n-done-1, loads is not None, *extra)
                if replay_impact and used < n-1:
                    d.qpos[:], d.qvel[:] = q0, v0
                    break
                d.time += used*m.opt.timestep
                done += used
                fast += used
                # Let the full solver handle impact or competing contacts.
                # Retry periodically, leaving the last tick to the full model.
                if not m.nflex or n-done <= 8 or n <= 32:
                    break
                self._stock(8, loads, done)
                done += 8
        self.last_fast_steps = fast
        self._stock(n-done, loads, done)

    def _stock(self, count, loads, start):
        m, d = self.model, self.data
        if loads is None:
            mj.mj_step(m, d, nstep=count)
        else:
            for row in loads[start:start+count]:
                d.qfrc_applied[:] = row
                mj.mj_step(m, d)
