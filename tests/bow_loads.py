"""One-axis mass redistribution test. Table 1 of Salvador-Castrillo et al. (2025)."""
import numpy as np
import mujoco as mj

from helpers import fixed


# Longitudinal coordinates relative to the hair-start pivot, in metres.
ARMS = np.array([.645,.150,-.086])
LOADS_G = {"A":(.14,6.88,.77),"B":(.70,5.27,1.82),"C":(1.75,1.91,4.27),
           "D":(.22,4.78,2.87),"E":(.22,1.91,5.74)}
# Total grams, balance in mm, transverse pivot inertia in g m².
HELD = {"B":(59.93,196,5.15),"C":(60.15,195,5.52),
        "D":(60.15,187,4.93),"E":(60.25,175,4.87)}


def fixture(config,*,journal=False):
    """Undo load A, then install a new set. Only A is used as a baseline."""
    spec = fixed("violin_bow")
    b = spec.body("violin_bow")
    pivot = spec.site("hair_start").pos.copy()
    m0 = b.mass
    x0 = pivot[1]-b.ipos[1]
    z0 = b.ipos[2]-pivot[2]
    i0 = b.inertia[0]+m0*(x0*x0+z0*z0)
    if journal:
        # Optional one-axis calibration using the revised journal A only.
        m0,x0,i0 = .06005,.195,.00495
    delta = .001*np.subtract(LOADS_G[config],LOADS_G["A"])
    mass = m0+delta.sum()
    x = (m0*x0+delta@ARMS)/mass
    z = m0*z0/mass
    inertia = i0+delta@(ARMS**2)-mass*(x*x+z*z)
    # Only the transverse hinge axis is observable. Continue the asset's
    # equal-transverse-moments approximation on the constrained axes.
    b.mass = mass
    b.ipos = pivot+[0.,-x,z]
    b.inertia = [inertia,b.inertia[1],inertia]
    b.add_joint(type=mj.mjtJoint.mjJNT_HINGE,axis=[1,0,0],pos=pivot)
    return spec.compile()


def predict(config,*,journal=False):
    m = fixture(config,journal=journal)
    d = mj.MjData(m)
    mj.mj_forward(m,d)
    # Infer the first moment from the horizontal reaction torque and
    # the second from angular acceleration after release.
    torque = -d.qfrc_bias[0]
    mass = m.body_mass.sum()
    return np.array([1000*mass,1000*torque/(mass*9.81),1000*torque/d.qacc[0]])


def errors(*,journal=False):
    rows = {}
    for k,actual in HELD.items():
        diffs = abs(predict(k,journal=journal)-actual)
        rows[k] = diffs/[.01*actual[0],1,.01*actual[2]]
    return rows
