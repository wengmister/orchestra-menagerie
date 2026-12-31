"""Reference string data and pinned stiff-string predictions in SI units."""
from dataclasses import dataclass
import math

from .._data import read

TABLE = read("strings.json")


@dataclass(frozen=True)
class Course:
    midi: int
    length: float
    density: float  # kg/m
    radius: float   # m
    reference_length: float
    reference_tension: float
    young: float  # Pa
    core_fraction: float
    rigidity: float    # N, axial stiffness times speaking length

    @property
    def hz(self):
        return 440 * 2 ** ((self.midi - 69) / 12)

    @property
    def bending(self):
        return self.young * math.pi * (self.radius*self.core_fraction)**4 / 4

    @property
    def ideal_tension(self):
        return self.density * (2*self.length*self.hz)**2

    @property
    def tension(self):
        # Retune the pinned first mode after accounting for flexural rigidity.
        return self.ideal_tension - self.bending*(math.pi/self.length)**2

    def mode_hz(self,n):
        q = n*math.pi/self.length
        return q*math.sqrt((self.tension+self.bending*q*q)/self.density)/(2*math.pi)

    @property
    def mass(self):
        return self.density*self.length

    def stiffness(self, fraction):
        """Transverse N/m at a static point load, fraction measured from the nut."""
        if not 0 < fraction < 1:
            raise ValueError("Load must be inside the speaking length")
        # Point Green's function of EI y'''' - T y'' with pinned ends.
        # Use decaying exponentials to avoid overflowing sinh(L/lambda).
        lam = math.sqrt(self.bending/self.tension)
        def factor(u):
            return -math.expm1(-2*u*self.length/lam)
        correction = .5*lam*factor(fraction)*factor(1-fraction)/factor(1.)
        return self.tension / (self.length*fraction*(1-fraction)-correction)

    def sag(self,u):
        """Pinned stiff string under its own transverse weight."""
        lam = math.sqrt(self.bending/self.tension)
        r = self.length/lam
        ends = (math.exp(-r*u)+math.exp(-r*(1-u)))/(1+math.exp(-r))
        return self.density*9.81/self.tension*(.5*self.length**2*u*(1-u)-lam**2*(1-ends))


def courses(name, profile):
    source = TABLE["instruments"][name]
    strings = []
    for row in source["courses"]:
        radius = row["radius_mm"]*.001
        young = row["young_GPa"]*1e9
        core = row["core_fraction"]
        # Pickering, Table 1, uses a 328 mm violin test span. For other
        # instruments estimate EA from the same core used for bending.
        if "axial_N_m" in row:
            rigidity = row["axial_N_m"] * .328
        else:
            rigidity = young * math.pi * (radius*core)**2
        strings.append(Course(row["midi"], profile["scale_mm"]*.001,
                              row["density_g_m"]*.001, radius, source["source_scale_mm"]*.001,
                              row["source_tension_N"], young, core, rigidity))
    if [s.midi for s in strings] != profile["open_midi"]:
        raise ValueError(f"Unexpected tuning or course order for {name}")
    return strings
