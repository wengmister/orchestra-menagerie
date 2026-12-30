"""Shared clock and summary of the benchmarks."""
from time import perf_counter, sleep

import numpy as np

PERIOD = .010  # Seconds of performance per block.


def summary(seconds):
    """Mean, worst and late blocks for a budget of one period each."""
    ms = 1e3*np.asarray(seconds)
    return dict(mean=ms.mean(), p99=np.percentile(ms, 99), worst=ms.max(),
                late=int((ms > 1e3*PERIOD).sum()), blocks=len(ms))


def report(label, seconds):
    r = summary(seconds)
    print(f"{label:22}{r['mean']:9.3f}{r['p99']:9.3f}{r['worst']:9.3f}{r['late']:7}/{r['blocks']}")


def header(label="ms per 10 ms block"):
    print(f"{label:22}{'mean':>9}{'p99':>9}{'worst':>9}{'late':>8}")


def paced(step, blocks):
    """Call step(i) on a fixed schedule. Return finish times after each release."""
    finish = np.empty(blocks)
    epoch = perf_counter()+PERIOD
    for i in range(blocks):
        release = epoch+i*PERIOD
        wait = release-perf_counter()
        if wait > 0:
            sleep(wait)
        step(i)
        finish[i] = perf_counter()-release
    return finish


def timed(step, blocks):
    """Call step(i) back to back and return the duration of each call."""
    cost = np.empty(blocks)
    for i in range(blocks):
        start = perf_counter()
        step(i)
        cost[i] = perf_counter()-start
    return cost
