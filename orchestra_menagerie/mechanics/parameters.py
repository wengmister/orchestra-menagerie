"""Compile the catalog inertia, elasticity and contact parameters once."""
import numpy as np

from .bounds import board_limits


def bands(m):
    """Pack the 3D spring law and the two identical transverse bending matrices."""
    if (m.nflex != 4 or m.ntendon != 552 or m.nq != 331 or m.nv != 330
            or m.nbody != 118 or m.njnt != 325 or m.jnt_type[0] != 0
            or not np.all(m.jnt_type[1:] == 2) or np.any(m.jnt_limited)
            or not np.all(m.body_parentid[2:] == 1)
            or not np.all(m.body_quat == (1., 0., 0., 0.))
            or not np.all(m.body_iquat == (1., 0., 0., 0.))
            or np.any(m.body_ipos[2:]) or np.any(m.qpos0[7:])
            or np.any(m.dof_armature) or np.any(m.dof_frictionloss)
            or np.any(m.dof_damping) or np.any(m.jnt_stiffness)
            or np.any(m.tendon_limited) or np.any(m.tendon_dampingpoly)
            or np.any(m.tendon_stiffnesspoly) or np.any(m.flex_edgestiffness)
            or np.any(m.flex_selfcollide) or not np.all(m.flex_centered)
            or not np.all(m.flex_edgenum == 28)
            or not np.array_equal(m.flex_vertbodyid, np.arange(2,118))):
        raise ValueError("Expected four pinned courses with an unmodified free root")
    ids = m.flex_vertbodyid.reshape(4,29)
    axes = m.jnt_axis[1:].reshape(4,27,3,3)
    edges = np.arange(28)[:,None] + [0,1]
    if (not np.all(m.flex_edge.reshape(4,28,2) == edges)
            or not np.all(m.jnt_bodyid[1:].reshape(4,27,3) == ids[:,1:-1,None])
            or not np.all(axes == axes[:,:1])
            or not np.allclose(axes[:,0] @ axes[:,0].transpose(0,2,1), np.eye(3),
                               rtol=0., atol=1.e-12)
            or np.any(np.linalg.det(axes[:,0]) < 0.)):
        raise ValueError("Expected three orthonormal slide axes per course")

    # The first 28 tendons per course connect adjacent material points.
    table = np.arange(m.ntendon).reshape(4,138)
    spans, fixed = table[:,:28], table[:,28:]
    if not np.all(m.tendon_num[spans] == 2):
        raise ValueError("Expected two sites per span")
    wraps = m.tendon_adr[spans,None] + [0,1]
    spring = m.tendon_lengthspring[spans]
    stiffness = m.tendon_stiffness[spans]
    direction = np.diff(m.body_pos[ids], axis=1)
    length = np.linalg.norm(direction, axis=2)
    rigidity = stiffness * length
    tension = stiffness * (length - spring[:,:,1])
    if (not np.all(m.wrap_type[wraps] == 3)
            or not np.array_equal(m.site_bodyid[m.wrap_objid[wraps]], ids[:,edges])
            or np.any(m.site_pos[m.wrap_objid[wraps]])
            or not np.all(spring[:,:,0] == 1.e-12) or np.any(spring[:,:,1] <= 0.)
            or np.any(tension <= 0.) or not np.allclose(rigidity, rigidity[:,:1])
            or not np.allclose(tension, tension[:,:1])):
        raise ValueError("Expected a uniform prestressed string")

    # Fixed tendons provide only bending and transverse difference damping.
    row = np.repeat(np.arange(m.ntendon), m.tendon_num)
    linear = row % 138 >= 28
    row = row[linear]
    col = m.wrap_objid[linear]-1
    if (not np.all(m.wrap_type[linear] == 1) or np.any(m.tendon_lengthspring[fixed])
            or not np.array_equal(col//81, row//138)
            or not np.array_equal(col%3, row%2)):
        raise ValueError("A fixed tendon couples courses or directions")
    full = np.zeros((m.ntendon,27))
    np.add.at(full, (row,col%81//3), m.wrap_prm[linear])
    W = full[fixed].reshape(4,55,2,27).transpose(0,2,1,3)
    damping = m.tendon_damping[fixed].reshape(4,55,2)
    bending = m.tendon_stiffness[fixed].reshape(4,55,2)
    difference = np.diff(np.pad(np.eye(27),((1,1),(0,0))),axis=0)
    if (not np.array_equal(W[:,0],W[:,1]) or not np.all(W[:,0,:28]==difference)
            or np.any(damping[:,28:]) or not np.all(damping[:,:,0]==damping[:,:,1])
            or np.any(bending[:,:28]) or not np.all(bending[:,:,0]==bending[:,:,1])):
        raise ValueError("Expected matching transverse bending and difference damping")
    W = W[:,0]
    K = W.transpose(0,2,1) @ (bending[:,:,0,None]*W)
    if np.any(np.triu(K,3)):
        raise ValueError("Expected a local five-diagonal stiffness matrix")
    out = np.zeros((4,28,10))
    for k in range(3):
        out[:,:27-k,k] = np.diagonal(K,k,axis1=1,axis2=2)
    out[:,:,3] = damping[:,:28,0]
    out[:,:,4] = m.flex_edgedamping[:,None] + m.tendon_damping[spans]
    out[:,:,5:8] = direction @ axes[:,0].transpose(0,2,1)
    out[:,:,8] = stiffness
    out[:,:,9] = spring[:,:,1]
    return out


def root(m):
    """Static spatial inertia and first moment, with the origin at the free joint."""
    H = np.zeros((6,6))
    S = np.zeros(3)
    for i in range(1,m.nbody):
        # A translating child's inertia around its own centre remains
        # constant in the body frame. Its moving point mass is handled in C.
        H[3:,3:] += np.diag(m.body_inertia[i])
        if i > 1 and m.body_jntnum[i]:
            continue
        x = m.body_pos[i]+m.body_ipos[i]
        mass = m.body_mass[i]
        S += mass*x
        H[:3,:3] += mass*np.eye(3)
        H[3:,3:] += mass*(np.eye(3)*(x@x)-np.outer(x,x))
    x,y,z = S
    H[3:,:3] = [[0,-z,y],[z,0,-x],[-y,x,0]]
    return np.r_[H.ravel(),S,m.opt.timestep]


def strings_parameters(m):
    limits, planes = board_limits(m, details=True)
    frames = []
    for i in range(4):
        ids = m.flex_vertbodyid[i*29+1:i*29+28]
        frame = m.jnt_axis[1+81*i:4+81*i]
        mass = m.body_mass[ids]
        nodes = np.column_stack((m.body_pos[ids] @ frame.T, mass, 1/mass, limits[i]**2))
        frames.append(np.r_[frame.ravel(),nodes.ravel()])
    return np.concatenate([root(m),bands(m).ravel(),*frames]), planes


def panels_parameters(m):
    """Implicit damping, air coupling, spring loads and the unilateral snare wire contact."""
    n = m.nv-6
    if (m.nbody != n+2 or not np.array_equal(m.jnt_bodyid, np.arange(1,n+2))
            or np.any(m.jnt_limited) or np.any(m.jnt_type[1:] != 2)
            or (n != 3 and np.any(m.qpos_spring[7:])) or m.ntendon != int(n in (2,3))
            or n not in (1, 2, 3, 32) or not np.all(m.jnt_axis[1:] == (0.,0.,-1.))
            or np.any(m.body_ipos[2:]) or m.npair != int(n == 3)):
        raise ValueError("Expected the unmodified impact model")
    k = m.tendon_stiffness[0] if m.ntendon else 0.
    gap, contact = 0., []
    if n == 3:
        head, wire = m.geom("resonant"), m.geom("coupler")
        bottom = m.body_pos[3,2]+head.pos[2]-head.size[1]
        gap = bottom-m.body_pos[4,2]-wire.pos[2]-wire.size[0]
        time, ratio = m.pair_solref[0]
        low, high, width, middle, power = m.pair_solimp[0]
        if (m.pair_dim[0] != 1 or m.pair_margin[0] or m.pair_gap[0] or time < 2*m.opt.timestep
                or ratio <= 0. or not 0. < low <= high < 1. or width <= 0. or (middle, power) != (.5, 2.)):
            raise ValueError("Expected the catalog contact between the wires and the lower head")
        contact = [m.body_invweight0[3:5,0].sum(), 1/(high*time*ratio)**2, 2/(high*time), low, high, 1/width]
    mass = m.body_mass[2:]
    damping = m.dof_damping[6:]
    drag = m.opt.timestep*damping
    inv = 1/(mass+drag)
    rows = np.column_stack((m.body_pos[2:],mass,m.jnt_stiffness[1:],damping,inv,mass*drag*inv,
                            m.jnt_stiffness[1:]*m.qpos_spring[7:]))
    return np.r_[root(m),n,k,gap,rows.ravel(),contact]


def harp_parameters(m):
    """Pack the independent slides and seven +Y hinge pedals of the catalog harp."""
    if (m.nbody != 56 or m.nq != 61 or m.nv != 60 or m.njnt != 55
            or not np.all(m.body_parentid[2:] == 1)
            or not np.array_equal(m.jnt_bodyid, np.arange(1, 56))
            or m.jnt_type[0] != 0 or not np.all(m.jnt_type[1:8] == 3)
            or not np.all(m.jnt_type[8:] == 2)
            or not np.all(m.jnt_axis[1:] == (0., 1., 0.))
            or np.any(m.jnt_pos) or np.any(m.dof_armature) or np.any(m.dof_frictionloss)
            or np.any(m.qpos0[7:]) or np.any(m.body_ipos[2:9, 1:]) or np.any(m.body_ipos[9:])
            or not np.all(m.body_iquat == (1., 0., 0., 0.))
            or not np.all(m.body_quat == (1., 0., 0., 0.))
            or not np.all(m.jnt_limited[1:8]) or np.any(m.jnt_limited[8:])
            or np.any(m.jnt_margin) or not np.all(m.jnt_solimp[1:8,3:] == (.5, 2.))
            or np.any(m.jnt_solref[1:8] <= 0.) or np.any(m.tendon_stiffness)
            or np.any(m.tendon_damping)):
        raise ValueError("Expected the catalog harp's free root, seven pedals and 47 strings")
    rows = np.zeros((55, 20))
    rows[:, 0] = m.body_mass[1:]
    rows[0, 1:4] = m.body_ipos[1]
    rows[1:, 1:4] = m.body_pos[2:]
    rows[:, 4:7] = m.body_inertia[1:]
    rows[1:8, 7] = m.body_ipos[2:9, 0]
    rows[1:, 8] = m.jnt_stiffness[1:]
    rows[1:, 9] = m.qpos_spring[7:]
    rows[1:, 10] = m.dof_damping[6:]
    pedals = rows[1:8]
    pedals[:, 11:13] = m.jnt_range[1:8]
    pedals[:, 13] = m.dof_invweight0[6:13]
    pedals[:, 14:16] = m.jnt_solimp[1:8, :2]
    pedals[:, 16] = 1/m.jnt_solimp[1:8, 2]
    time, ratio = m.jnt_solref[1:8].T
    t = np.maximum(time, 2*m.opt.timestep)*pedals[:, 15]
    pedals[:, 17] = 1/(t*ratio)**2
    pedals[:, 18] = 2/t
    rows[0, 19] = m.opt.timestep
    return rows.ravel()
