"""Compile the native audio and mechanics solvers for this machine.

    python -m orchestra_menagerie.build

Needs GCC or a compatible compiler. Set CC to choose one. Run it again after
updating the package or MuJoCo.
"""
import os
from pathlib import Path
import subprocess
import sys

import mujoco

from ._data import AUDIO_LIBRARY, MECHANICS_LIBRARY

FLAGS = ("-std=c99", "-O3", "-Wall", "-Wextra", "-shared", "-fPIC")


def compile_library(source, library, *options):
    # The source goes first, or the linker drops the libraries it needs.
    subprocess.run([os.environ.get("CC", "gcc"), *FLAGS, str(library.parent/"native"/source), *options,
                    "-lm", "-o", str(library)], check=True)
    print(library)


def main():
    compile_library("solver.c", AUDIO_LIBRARY)
    home = Path(mujoco.__file__).resolve().parent
    pattern = {"win32": "mujoco.dll", "darwin": "libmujoco*.dylib"}.get(sys.platform, "libmujoco.so*")
    # Windows finds the loaded mujoco.dll by name. Elsewhere, record its folder.
    link = () if sys.platform == "win32" else (f"-Wl,-rpath,{home}",)
    compile_library("step.c", MECHANICS_LIBRARY, "-march=native", "-ffp-contract=off",
                    "-I", str(home/"include"), str(next(home.glob(pattern))), *link)


if __name__ == "__main__":
    main()
