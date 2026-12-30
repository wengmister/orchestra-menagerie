"""Passive paddles with separately inertial, geared rotors. See docs/modeling/rotary_valves.md."""
import math

from .mjcf import add, marker, solid


class Action:
    def __init__(self, p, index):
        self.radius = p["lever_mm"]*.001
        self.pad = p["pad_mm"]*.0005
        self.stroke = (math.radians(p["trigger_deg"]) if "trigger_deg" in p
                       else math.asin(p["throw_mm"]*.001/self.radius))
        self.ratio = math.radians(p["rotation_deg"])/self.stroke
        self.preload = math.radians(p["preload_deg"])
        # Two parallel torsion coils, short-arm approximation, SI.
        wire = p["wire_mm"]*.001
        mean = p["coil_mean_mm"]*.001
        self.rate = 2*p["young_GPa"]*1e9*wire**4/(64*mean*p["active_turns"])
        self.lever_mass = p["lever_g"]*.001
        self.r = p["rotors_mm"][index]*.0005
        self.height = p["barrel_mm"]*.001
        self.rotor_mass = math.pi*self.r**2*self.height*p["density_kg_m3"]*p["fill"]
        # Annular oil shear. Reflect resisting torque to the lever coordinate.
        viscosity = p["oil_density_kg_m3"]*p["oil_cSt"]*1e-6
        gap = p["clearance_mm"]*.0005
        self.damping = math.tau*viscosity*self.r**3*self.height/gap*self.ratio**2
        # Uniform lever bar and a separate cylindrical plug.
        self.lever_inertia = self.lever_mass*(self.radius**2/3+.003**2/4)
        self.rotor_inertia = self.rotor_mass*self.r**2/2
        self.effective = self.lever_inertia+self.rotor_inertia*self.ratio**2
        if (not all(math.isfinite(x) and x > 0 for x in vars(self).values())
                or not 0 < p["fill"] <= 1 or mean <= wire or self.stroke >= math.pi/2
                or self.rate*self.preload <= self.lever_mass*9.81*self.radius/2):
            raise ValueError("Invalid rotary action or inadequate spring preload")

    def hold(self, angle, gravity=9.81):
        """Normal load at the pad center, excluding stops. Gravity along press."""
        return ((self.rate*(self.preload+angle))/(self.radius*math.cos(angle))
                - self.lever_mass*gravity/2)


def mechanism(body, equality, p, i, pivot, direction, down, center):
    """One lever and one Z-axis rotor. Positive q depresses the pad."""
    a = Action(p,i)
    ux,uy = direction
    axis = (-uy,ux,0) if down else (uy,-ux,0)
    halfway = (ux*a.radius/2,uy*a.radius/2,0)
    end = (ux*a.radius,uy*a.radius,0)
    lever = add(body,"body",name=f"paddle{i}",pos=pivot)
    axial = a.lever_mass*.003**2/2
    transverse = a.lever_inertia-a.lever_mass*(a.radius/2)**2
    add(lever,"inertial",pos=halfway,mass=a.lever_mass,
        axisangle=(0,0,1,math.atan2(uy,ux)),diaginertia=(axial,transverse,transverse))
    add(lever,"joint",name=f"lever{i}",type="hinge",axis=axis,limited="true",range=(0,a.stroke),
        stiffness=a.rate,springref=-a.preload,damping=a.damping,
        solreflimit=".0005 1.5",solimplimit=".99 .999 .001")
    silver = ".83 .81 .73 1"
    neck = a.radius-.8*a.pad
    solid(lever,f"arm{i}","capsule",.0025,fromto=(0,0,0,ux*neck,uy*neck,0),rgba=silver,mass=0)
    solid(lever,f"pad{i}","cylinder",(a.pad,.0025),pos=end,rgba=silver,mass=0,priority=1)
    marker(lever,f"button{i}",(*end[:2],.0025 if down else -.0025))
    # The root carries the stationary casing and pivot shaft.
    solid(body,f"case{i}","cylinder",(a.r+.0035,a.height/2+.002),pos=center,
          mass=0,rgba=".79 .54 .23 1")
    shaft = tuple(t+sign*u*.010 for sign in (-1,1) for t,u in zip(pivot,axis))
    solid(body,f"pivot{i}","capsule",.002,fromto=shaft,mass=0,rgba=silver)
    rotor = add(body,"body",name=f"plug{i}",pos=center)
    t = a.rotor_mass*(3*a.r**2+a.height**2)/12
    add(rotor,"inertial",pos=(0,0,0),mass=a.rotor_mass,diaginertia=(t,t,a.rotor_inertia))
    add(rotor,"joint",name=f"rotor{i}",type="hinge",axis=(0,0,1))
    z = a.height/2+.004
    solid(rotor,f"spindle{i}","cylinder",(.004,.002),pos=(0,0,z),mass=0,rgba=silver)
    solid(rotor,f"crank{i}","capsule",.0016,fromto=(0,0,z, a.r,0,z),mass=0,rgba=silver)
    marker(rotor,f"port{i}",(a.r,0,z))
    # Reflected inertia comes from the physical rotor, not a second armature.
    add(equality,"joint",name=f"link{i}",joint1=f"rotor{i}",joint2=f"lever{i}",
        polycoef=(0,a.ratio,0,0,0),solref=".00035 1",solimp=".999 .9999 .001")
    return a.lever_mass+a.rotor_mass
