"""Compile the catalog inertia, elasticity and contact parameters once."""
import numpy as np

from .bounds import board_limits


def bands(m):
    """Validate the four course geometry and pack its stiffness and damping."""
    if (m.nflex != 4 or m.ntendon != 440 or m.nq != 223 or m.nv != 222
            or m.nbody != 118 or m.njnt != 217 or m.jnt_type[0] != 0
            or not np.all(m.jnt_type[1:] == 2) or np.any(m.jnt_limited)
            or not np.all(m.body_parentid[2:] == 1)
            or not np.all(m.body_quat == (1., 0., 0., 0.))
            or not np.all(m.body_iquat == (1., 0., 0., 0.))
            or np.any(m.body_ipos[2:]) or np.any(m.qpos0[7:])
            or np.any(m.dof_armature) or np.any(m.dof_frictionloss)
            or np.any(m.dof_damping) or np.any(m.jnt_stiffness)
            or np.any(m.tendon_lengthspring) or np.any(m.tendon_limited)
            or np.any(m.tendon_dampingpoly) or np.any(m.tendon_stiffnesspoly)
            or np.any(m.flex_edgestiffness) or np.any(m.flex_selfcollide)
            or not np.all(m.flex_centered) or not np.all(m.flex_edgenum == 28)
            or not np.array_equal(m.flex_vertbodyid, np.arange(2,118))
            or not np.all(m.wrap_type == 1)):
        raise ValueError("Expected four pinned courses with an unmodified free root")
    ids = m.flex_vertbodyid.reshape(4,29)
    axes = m.jnt_axis[1:].reshape(4,27,2,3)
    edges = np.arange(28)[:,None] + [0,1]
    if (not np.all(m.flex_edge.reshape(4,28,2) == edges)
            or not np.all(m.jnt_bodyid[1:].reshape(4,27,2) == ids[:,1:-1,None])
            or not np.all(axes == axes[:,:1])
            or not np.allclose(axes[:,0] @ axes[:,0].transpose(0,2,1), np.eye(2),
                               rtol=0., atol=1.e-12)):
        raise ValueError("Expected two uniform transverse slide axes per course")

    # A tendon of stiffness k, coefficients w contributes k w w^T.
    # Assemble both axes independently. Only identical linear systems fit.
    row = np.repeat(np.arange(440),m.tendon_num)
    col = m.wrap_objid-1
    if not np.array_equal(col//54*2 + col%2, row//110*2 + row%2):
        raise ValueError("A tendon couples two courses or directions")
    full = np.zeros((440,27))
    np.add.at(full, (row,col%54//2), m.wrap_prm)
    W = full.reshape(4,55,2,27).transpose(0,2,1,3)
    damping = m.tendon_damping.reshape(4,55,2)
    stiffness = m.tendon_stiffness.reshape(4,55,2)
    difference = np.diff(np.pad(np.eye(27),((1,1),(0,0))),axis=0)
    if (not np.array_equal(W[:,0],W[:,1]) or not np.all(W[:,0,:28]==difference)
            or np.any(damping[:,28:]) or not np.all(damping[:,:,0]==damping[:,:,1])
            or not np.all(stiffness[:,:,0]==stiffness[:,:,1])):
        raise ValueError("Expected matching transverse springs and difference damping")
    W = W[:,0]
    K = W.transpose(0,2,1) @ (stiffness[:,:,0,None]*W)
    if np.any(np.triu(K,3)):
        raise ValueError("Expected a local five-diagonal stiffness matrix")

    out = np.zeros((4,28,8))
    for k in range(3):
        out[:,:27-k,k] = np.diagonal(K,k,axis1=1,axis2=2)
    out[:,:,3] = damping[:,:28,0]
    out[:,:,4] = m.flex_edgedamping[:,None]
    direction = np.diff(m.body_pos[ids], axis=1)
    out[:,:,5:7] = direction @ axes[:,0].transpose(0,2,1)
    out[:,:,7] = (direction*direction).sum(axis=2)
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
        down, side = m.jnt_axis[1+54*i:3+54*i]
        frame = np.stack((down,side,np.cross(down,side)))
        mass = m.body_mass[ids]
        nodes = np.column_stack((m.body_pos[ids] @ frame.T, mass, 1/mass, limits[i]**2))
        frames.append(np.r_[frame.ravel(),nodes.ravel()])
    return np.concatenate([root(m),bands(m).ravel(),*frames]), planes


def panels_parameters(m):
    """Implicit damping, air coupling and the unilateral snare wire gap."""
    n = m.nv-6
    if (m.nbody != n+2 or not np.array_equal(m.jnt_bodyid, np.arange(1,n+2))
            or np.any(m.jnt_limited) or np.any(m.jnt_type[1:] != 2)
            or np.any(m.qpos_spring[7:]) or m.ntendon != int(n in (2,3))
            or n not in (1, 2, 3, 32) or not np.all(m.jnt_axis[1:] == (0.,0.,-1.))
            or np.any(m.body_ipos[2:]) or m.npair != int(n == 3)):
        raise ValueError("Expected the unmodified impact model")
    k = m.tendon_stiffness[0] if m.ntendon else 0.
    gap = 0.
    if n == 3:
        head, wire = m.geom("resonant"), m.geom("coupler")
        bottom = m.body_pos[3,2]+head.pos[2]-head.size[1]
        gap = bottom-m.body_pos[4,2]-wire.pos[2]-wire.size[0]-1e-8
    mass = m.body_mass[2:]
    damping = m.dof_damping[6:]
    drag = m.opt.timestep*damping
    inv = 1/(mass+drag)
    rows = np.column_stack((m.body_pos[2:],mass,m.jnt_stiffness[1:],damping,inv,mass*drag*inv))
    return np.r_[root(m),n,k,gap,rows.ravel()]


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
