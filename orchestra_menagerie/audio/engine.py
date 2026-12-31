"""The native solver, shared by every instrument family."""
from ctypes import CDLL, c_double, c_int, c_size_t, c_uint32, c_void_p
from functools import cache

import numpy as np

from .._data import AUDIO_LIBRARY, is_built

FS = 48000


class Array(np.ctypeslib.ndpointer(dtype=np.float64, ndim=2, flags="C_CONTIGUOUS")):
    """Checked float64 matrix argument that stays alive during the call."""

    @classmethod
    def from_param(cls, value):
        # NumPy's own cast creates a reference cycle on every call. Holding the
        # array directly keeps the garbage collector out of the audio loop.
        pointer = c_void_p(super().from_param(value).data)
        pointer.owner = value
        return pointer


@cache
def solver():
    if not is_built(AUDIO_LIBRARY):
        raise RuntimeError("Build the native solvers first with python -m orchestra_menagerie.build")
    lib = CDLL(str(AUDIO_LIBRARY))
    signatures = {
        "stream_bytes": (c_size_t,),
        "stream_init": (c_int, c_void_p, c_double, c_uint32, Array, c_int, Array,
                        c_double, c_double, Array),
        "stream_listening": (c_int, c_void_p, c_double, c_uint32, c_int, c_int, Array,
                             c_double, c_double, c_double),
        "stream_presence": (None, c_void_p, c_double, c_double, c_double),
        "stream_run": (None, c_void_p, c_size_t, Array, Array),
        "lip_bytes": (c_size_t,),
        "lip_run": (None, c_void_p, c_int, Array, Array, c_double, c_double, c_double, c_double),
        "bell_bytes": (c_size_t,),
        "bell_run": (None, c_void_p, c_int, Array, Array, Array, c_double),
        "wind_bytes": (c_size_t,),
        "wind_run": (None, c_void_p, c_int, Array, Array, c_int, c_double, c_double, c_double),
        "keywork_bytes": (c_size_t,),
        "keywork_run": (None, c_void_p, c_int, Array, Array, c_int, *(c_double,)*6),
        "modes_run": (None, c_int, c_int, Array, Array),
        "sections_run": (None, c_int, c_int, Array, Array, Array, c_double, c_int),
        "friction_run": (None, c_int, Array, Array),
    }
    for name, (result, *arguments) in signatures.items():
        function = getattr(lib, name)
        function.restype, function.argtypes = result, arguments
    return lib
