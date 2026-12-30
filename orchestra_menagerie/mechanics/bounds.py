"""Conservative clearance between the strings and the fingerboard."""
import numpy as np
import mujoco as mj


def board_limits(m, guard=1.e-6, *, details=False):
    """Lower bounds on the two-axis excursion admitting no flex/board contact.

    For unmodified 28-span Menagerie bowed models. Fixed or free root.
    Call only after rejecting unknown topology, contacts, and solver overrides.
    Output row-major [4, 27] in metres (string, interior vertex).
    """
    body = int(m.flex_vertbodyid[0])
    root = int(m.body_parentid[body])
    meshes = {}
    for g in range(m.ngeom):
        collides = (m.flex_contype & m.geom_conaffinity[g]) | (m.flex_conaffinity & m.geom_contype[g])
        if not collides.any():
            continue
        if m.geom_bodyid[g]!=root or m.geom_type[g]!=mj.mjtGeom.mjGEOM_MESH:
            raise ValueError("Only stationary board meshes can be bounded")
        k = m.geom_dataid[g]
        a, b = m.mesh_vertadr[k], m.mesh_faceadr[k]
        rotation = np.empty(9)
        mj.mju_quat2Mat(rotation, m.geom_quat[g])
        v = m.mesh_vert[a:a+m.mesh_vertnum[k]] @ rotation.reshape(3,3).T + m.geom_pos[g]
        p, q, r = v[m.mesh_face[b:b+m.mesh_facenum[k]]].transpose(1,0,2)
        normals = np.cross(q-p,r-p)
        normals /= np.linalg.norm(normals,axis=1)[:,None]
        # The support value over ALL vertices is conservative even if the
        # collision hull differs from the visual triangulation.
        meshes[g] = collides, normals, np.max(v @ normals.T, axis=0)

    result = np.full((m.nflex,27), np.inf)
    for i in range(m.nflex):
        a = m.flex_vertadr[i]
        ids = m.flex_vertbodyid[a:a+29]
        nodes = m.body_pos[ids]
        # Exact worst-case gain from (q_down, q_side) to displacement.
        axes = m.jnt_axis[m.body_jntadr[ids[1:-1],None] + [0,1]]
        gain = np.linalg.norm(axes,ord=2,axis=(1,2))
        for g, (collides, normals, support) in meshes.items():
            if not collides[i]:
                continue
            dist = nodes @ normals.T - support
            dist -= (m.flex_radius[i] + m.flex_margin[i] + m.geom_margin[g] + guard)
            # Both ends of a span must clear the SAME separating plane.
            plane = np.argmax(np.minimum(dist[:-1],dist[1:]), axis=1)
            edge = np.arange(len(plane))
            if min(dist[0,plane[0]],dist[-1,plane[-1]]) <= 0:
                raise ValueError("No separation at an anchor")
            clearance = np.minimum(dist[edge[1:],plane[1:]],dist[edge[:-1]+1,plane[:-1]])
            result[i] = np.minimum(result[i], clearance/gain)
    if not np.all(result>0):
        raise ValueError("No guaranteed clearance")
    if details:
        return result, _planes(m, meshes)
    return result


def _planes(m, meshes):
    if list(meshes) != list(range(6)):
        raise ValueError("Expected six board meshes")
    table = np.zeros((4, 6, 2+28*4))
    axes = m.jnt_axis[1:].reshape(4,27,2,3)[:,0]
    frames = np.concatenate((axes,np.cross(axes[:,0],axes[:,1])[:,None,:]),axis=1)
    rest = m.body_pos[m.flex_vertbodyid].reshape(4,29,3) @ frames.transpose(0,2,1)
    for k,(g,(collides,normals,support)) in enumerate(meshes.items()):
        if not collides.all() or not 1<=len(normals)<=28:
            raise ValueError("Expected a canonical board mesh")
        table[:,k,0] = len(normals)
        table[:,k,1] = m.flex_radius + m.flex_margin + m.geom_margin[g] + 1e-9
        for i in range(4):
            cloud = np.column_stack((normals @ frames[i].T, -support))
            # Outward-facing planes near the strings first.
            table[i,k,2:2+4*len(normals)] = cloud[cloud[:,0].argsort()].ravel()
    return np.column_stack((rest.reshape(4,-1),table.reshape(4,-1))).ravel()
