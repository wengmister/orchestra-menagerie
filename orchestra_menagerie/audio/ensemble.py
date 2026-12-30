"""Play many instruments on one clock, spread over worker processes."""
from collections.abc import Mapping
from math import isfinite
from multiprocessing import get_context
from operator import index
import os

import numpy as np

from .bow_radiation import BODY
from .brass import BRASS
from .engine import FS
from .frames import AcousticInstrument, instruments
from .woodwinds import WIND


def _groups(specs, workers):
    # Keep the Python control loops on separate interpreters. Pair the
    # widest bass ribbon with the lighter violin and split the vent ladders.
    lanes = [[] for _ in range(7)]
    for key, spec in specs.items():
        name = spec["name"]
        if name in BODY:
            lane = int(name in ("viola", "cello"))
        elif name in BRASS:
            lane = 2
        elif name in WIND:
            lane = 3 + (len(lanes[3]) > len(lanes[4]))
        elif name in ("harp", "piano", "celesta"):
            lane = 5
        else:
            lane = 6
        lanes[lane].append(key)
    lanes = [lane for lane in lanes if lane]
    while len(lanes)>workers:
        small = min(lanes, key=len)
        lanes.remove(small)
        min(lanes, key=len).extend(small)
    return lanes


def _worker(pipe, specs):
    """Only the parent and its private children can access these local pipes."""
    try:
        voices = [AcousticInstrument(**spec) for spec in specs]
        pipe.send(None)
        while True:
            message = pipe.recv()
            try:
                if message is None:
                    for v in voices:
                        v.reset()
                    pipe.send(None)
                else:
                    dt, frame = message
                    pipe.send(np.stack([v.step(dt=dt, **control)
                                        for v, control in zip(voices, frame, strict=True)]))
            except (ValueError, TypeError) as error:
                pipe.send(str(error))
    except (EOFError, BrokenPipeError):
        pass
    except Exception as error:
        pipe.send(f"{type(error).__name__} {error}")
    finally:
        pipe.close()


class Ensemble:
    """Create a persistent ensemble from player IDs and constructor kwargs.

    Use as a context manager inside an if __name__ == "__main__" guard.
    No worker can access an instrument belonging to another player.
    Only one producer may call step/reset/close at a time.
    """

    def __init__(self, specs=None, *, workers=None, gains=None):
        registry = instruments()
        if specs is None:
            specs = {n:dict(name=n) for n in registry}
        self._keys = tuple(specs)
        if not self._keys or any(cfg["name"] not in registry or cfg.get("sample_rate", FS)!=FS
                                 for cfg in specs.values()):
            raise ValueError("Expected playable 48 kHz instruments")
        self._gains = {} if gains is None else dict(gains)
        if self._gains.keys()-specs.keys() or not all(map(isfinite, self._gains.values())):
            raise ValueError("Expected finite gains keyed by player")
        limit = (os.cpu_count() or 1) if workers is None else index(workers)
        if limit < 1:
            raise ValueError("Expected a positive worker limit")
        self._links = []
        self._failed = False
        self.stems = {}
        self.sample_rate = FS
        # Explicit spawning avoids copying an initialized native solver or
        # audio driver and works with the same contract on all platforms.
        ctx = get_context("spawn")
        try:
            for keys in _groups(specs, limit):
                local, child = ctx.Pipe()
                proc = ctx.Process(target=_worker, args=(child, [specs[k] for k in keys]), daemon=True)
                proc.start()
                child.close()
                self._links.append((keys, local, proc))
            for _, pipe, _ in self._links:
                error = pipe.recv()
                if error is not None:
                    raise ValueError(error)
        except BaseException:
            self.close()
            raise

    @property
    def workers(self):
        return len(self._links)

    def close(self):
        for _, pipe, _ in self._links:
            pipe.close()
        for _, _, proc in self._links:
            proc.join(timeout=3.)
            if proc.is_alive():
                proc.terminate()
                proc.join()
            proc.close()
        self._links.clear()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def _exchange(self, messages):
        try:
            for (_, pipe, _), message in zip(self._links, messages, strict=True):
                pipe.send(message)
            # Drain every reply before reporting a bad frame so a subsequent
            # reset cannot mistake a pending block for its acknowledgement.
            replies = [pipe.recv() for _, pipe, _ in self._links]
        except BaseException:
            self.close()
            raise
        for reply in replies:
            if isinstance(reply, str):
                raise ValueError(reply)
        return replies

    def reset(self):
        """Discard all state and restart every stream on the same clock."""
        if not self._links:
            raise RuntimeError("Closed ensemble")
        self._exchange([None]*self.workers)
        self.stems = {}
        self._failed = False

    def step(self, *, dt, controls):
        """Advance a complete frame. Omitted players receive empty inputs.

        stems maps each player to its unscaled audio. The returned sum uses
        optional fixed gains and follows the original player order.
        """
        if not self._links or self._failed:
            raise RuntimeError("Ensemble closed or requires reset after a failed block")
        if not isinstance(controls, Mapping) or controls.keys()-set(self._keys):
            raise ValueError("Unknown player")
        if not isfinite(dt) or not 0 < dt <= 60:
            raise ValueError("Expected dt in (0, 60] seconds")
        self._failed = True
        batches = self._exchange((dt, [controls.get(k, {}) for k in keys])
                                 for keys, _, _ in self._links)
        blocks = {key:signal for (keys, _, _), rows in zip(self._links, batches, strict=True)
                  for key, signal in zip(keys, rows, strict=True)}
        mix = np.zeros_like(blocks[self._keys[0]])
        for key in self._keys:
            signal = blocks[key]
            if signal.shape != mix.shape:
                raise ValueError("Voice clocks out of sync")
            mix += signal*self._gains[key] if key in self._gains else signal
        self.stems = blocks
        self._failed = False
        return mix
