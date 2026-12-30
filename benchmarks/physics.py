"""Time single instruments in stock MuJoCo and with orchestra_menagerie.mechanics.

One internal coordinate gets a small kick in every block. No robot, bow, floor
or other contact is involved, except in --press.
"""
import argparse

import mujoco as mj
import numpy as np

import orchestra_menagerie as om
from orchestra_menagerie.mechanics import Instrument, Orchestra
from timing import PERIOD, header, paced, report, timed

STRINGS = ("violin", "viola", "cello", "double_bass")


def kick(model, data, i):
    joint = (model.joint("string1_14_side").id if model.nflex else
             model.joint("pluck24").id if model.njnt > 50 and model.joint(8).name.startswith("pluck") else 1)
    data.qvel[model.jnt_dofadr[joint]] += .01 if i % 2 == 0 else -.01


def solo(name, blocks):
    """Time both solvers on the same motion and return the largest state errors."""
    fast = Instrument(name, preview=True)
    model, data = fast.model, mj.MjData(fast.model)
    ticks = round(PERIOD/model.opt.timestep)
    error = np.zeros(2)

    def stock(i):
        kick(model, data, i)
        mj.mj_step(model, data, nstep=ticks)

    def quick(i):
        kick(model, fast.data, i)
        fast.step(ticks)

    costs = [[], []]
    for i in range(blocks):
        costs[0].extend(timed(lambda _: stock(i), 1))
        costs[1].extend(timed(lambda _: quick(i), 1))
        error = np.maximum(error, [abs(data.qpos-fast.data.qpos).max(), abs(data.qvel-fast.data.qvel).max()])
    report(name, costs[0][1:])
    report("  mechanics", costs[1][1:])
    return error


def press(blocks):
    """Hold one string of every bowed instrument against the board with 7 N."""
    for name in STRINGS:
        fast = Instrument(name, preview=True)
        fast.data.joint("string1_14_down").qfrc_applied[0] = 7.
        ticks = round(PERIOD/fast.model.opt.timestep)
        report(name, timed(lambda i: fast.step(ticks), blocks)[1:])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blocks", type=int, default=30)
    parser.add_argument("--seconds", type=int, default=10, help="length of the real-time run")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--press", action="store_true", help="only time strings held on the fingerboard")
    args = parser.parse_args()
    header()
    if args.press:
        press(args.blocks)
        return
    errors = [solo(name, args.blocks) for name in om.names() if om.get(name).family != "bow"]
    print("Largest difference from MuJoCo: {:.1e} in position, {:.1e} in velocity".format(*np.max(errors, axis=0)))
    with Orchestra(preview=True, workers=args.workers) as orchestra:
        def step(i):
            for player in orchestra.instruments.values():
                kick(player.model, player.data, i)
            orchestra.step()
        timed(step, 5)
        header("on a real-time clock")
        report(f"all 28, {args.workers} threads", paced(step, round(args.seconds/PERIOD)))


if __name__ == "__main__":
    main()
