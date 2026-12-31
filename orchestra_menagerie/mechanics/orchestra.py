"""Parallel stepping of independent catalog scenes at their own timesteps."""
from concurrent.futures import ThreadPoolExecutor
from math import isclose, isfinite

from .. import get, names
from .instrument import Instrument


class Orchestra:
    """Advance independent player worlds on a common clock.

    Set each instrument's data.qfrc_applied before step. Only one caller may
    operate the group at a time. Never split interacting bodies across worlds.
    With intermediate_strings=True every bowed instrument uses the 200 µs grid.
    Other players keep their catalog models and clocks.
    """

    def __init__(self, players=None, *, dt=.01, workers=8, preview=False, intermediate_strings=False):
        if players is None:
            players = {n:n for n in names() if get(n).family != "bow"}
        if not players or not isfinite(dt) or dt <= 0:
            raise ValueError("Expected players and a positive common timestep")
        self.instruments = {
            key: Instrument(name, preview=preview,
                            intermediate_strings=intermediate_strings and get(name).family == "bowed")
            for key, name in players.items()
        }
        self.dt = dt
        self.counts = {}
        for key, instrument in self.instruments.items():
            tick = instrument.model.opt.timestep
            count = round(dt/tick)
            if count < 1 or not isclose(count*tick, dt, abs_tol=1e-15, rel_tol=0.):
                raise ValueError(f"Interval does not contain whole physics ticks for {key}")
            self.counts[key] = count
        # Start the expensive worlds first. Later tasks can run on any free
        # worker, so variable solver cost does not hold up an entire lane.
        self._jobs = sorted(((s, self.counts[k]) for k,s in self.instruments.items()),
                            key=lambda pair: pair[1]*pair[0].model.nv, reverse=True)
        self._pool = ThreadPoolExecutor(max_workers=workers)

    def step(self):
        futures = [self._pool.submit(scene.step, n) for scene,n in self._jobs]
        for future in futures:
            future.result()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def close(self):
        self._pool.shutdown()
