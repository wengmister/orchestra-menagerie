"""Translate the outer slide along X. Dimensions in the catalog use mm."""
import math


class Handslide:
    def __init__(self,p):
        self.mass = p["slide_g"]*.001
        self.length = length = p["tube_mm"]*.001
        self.travel = p["travel_mm"]*.001
        self.bend = r = p["pitch_mm"]*.0005
        self.stocking = p["stocking_mm"]*.001
        self.inner = p["stocking_od_mm"]*.0005
        self.shaft = self.inner-.00015
        wall = p["wall_mm"]*.001
        gap = p["gap_mm"]*.001
        self.outer = self.inner+gap+wall
        if (not 0 < self.travel < length or not 0 < self.stocking < length
                or not 0 < p["bore_mm"]*.0005 < self.shaft < self.inner < self.outer < r
                or min(gap,wall,p["slide_mu"],p["slide_oil_cSt"]) <= 0
                or not 0 < p["wet_fraction"] <= 1):
            raise ValueError("Check handslide travel, tube stack and lubrication")
        # Two lubricated annuli with an effective fraction of each stocking wet.
        viscosity = p["oil_density_kg_m3"]*p["slide_oil_cSt"]*1e-6
        self.damping = 2*math.tau*self.inner*self.stocking*p["wet_fraction"]*viscosity/gap
        self.loss = p["slide_mu"]*self.mass*9.81

        # Equivalent centerline moments. Remaining hardware is split between
        # the grip/sleeves (75%) and end guard/water key (25%).
        density = math.pi*wall*(2*self.outer-wall)*p["density_kg_m3"]
        tubes = density*2*length
        arc = density*math.pi*r
        fittings = self.mass-tubes-arc
        if fittings <= 0:
            raise ValueError("Tube mass exceeds moving mass budget")
        grip,tip = .75*fittings,.25*fittings
        self.handle = .020
        self.com = (tubes*length/2 + arc*(length+2*r/math.pi)
                    + grip*self.handle + tip*(length+r))/self.mass
        xx = (tubes*length**2/3 + arc*(length**2+4*length*r/math.pi+r*r/2)
              + grip*self.handle**2 + tip*(length+r)**2 - self.mass*self.com**2)
        yy = tubes*(self.outer-wall/2)**2/2
        zz = (tubes + arc/2 + grip/3)*r**2 + yy
        self.inertia = (yy+zz,xx+zz,xx+yy)
