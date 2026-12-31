/* Narrow phase for a guarded pair of edges. The caller must establish
 * that no other mesh or edge can touch and provide the matching model. */
#include <mujoco/mujoco.h>
#include <math.h>

static inline int pair_hits(const mjModel *m, mjData *d, const double *q, int id) {
    if (id<0 || id>=108 || m->nv!=4 || m->nM!=10 || m->nbody!=5 ||
        m->body_jntadr[3]!=0 || m->body_jntnum[3]!=4 || m->ngeom!=1 || m->nflex!=1 ||
        m->nflexvert!=3 || m->nflexelem!=2 || m->nbvhdynamic!=3) return -1;
    double mat[9], quat[4]={q[3],q[4],q[5],q[6]};
    mju_normalize4(quat);
    mju_quat2Mat(mat,quat);
    // Root inertia frame and single board mesh.
    mju_mulMatVec3(d->xipos+3,mat,m->body_ipos+3);
    mju_addTo3(d->xipos+3,q);
    mju_copy(d->ximat+9,mat,9);
    mju_mulMatVec3(d->geom_xpos,mat,m->geom_pos);
    mju_addTo3(d->geom_xpos,q);
    mju_mulQuat(d->geom_xquat,quat,m->geom_quat);
    mju_quat2Mat(d->geom_xmat,d->geom_xquat);
    // Endpoint bodies at the nut or bridge have no sliding coordinates.
    double *x=d->flexvert_xpos, dir[3][3];
    for (int j=0;j<3;j++) mju_rotVecQuat(dir[j],m->jnt_axis+3*(m->body_jntadr[3]+j),quat);
    for (int i=0;i<3;i++) {
        int b=i+2;
        double *pos=x+3*i;
        mju_mulMatVec3(pos,mat,m->body_pos+3*b);
        mju_addTo3(pos,q);
        if ((id%27+i)==0 || (id%27+i)==28) continue;
        for (int j=0;j<3;j++) {
            mju_addToScl3(pos,dir[j],q[7+3*(id+i-1)+j]);
        }
    }
    // The two edge boxes are the leaves of a single three-box tree.
    double r=m->flex_radius[0], *box=d->bvh_aabb_dyn;
    for (int k=0;k<3;k++) {
        double a=x[k], b=x[k+3], c=x[k+6];
        double lo=a<b ? a:b, hi=a>b ? a:b;
        lo=c<lo ? c:lo; hi=c>hi ? c:hi;
        box[k]=(lo+hi)*.5;
        box[k+3]=(hi-lo)*.5+r;
        for (int i=0;i<2;i++) {
            int slot=m->bvh_nodeid[m->nbvhstatic+1+i];
            if (slot<0 || slot>1) return -1;
            double u=x[k+3*slot], v=x[k+3*slot+3];
            box[k+6*i+6]=d->flexelem_aabb[k+6*slot]=(u+v)*.5;
            box[k+6*i+9]=d->flexelem_aabb[k+6*slot+3]=fabs(u-v)*.5+r;
        }
    }
    mju_copy3(d->cdof+3,dir[0]);
    mju_copy3(d->cdof+9,dir[1]);
    mju_copy3(d->cdof+15,dir[2]);
    mj_collision(m,d);
    if (!d->ncon) return 0;
    if (d->ncon!=2) return -1;
    for (int i=0;i<2;i++) {
        const mjContact *c=d->contact+i;
        if (c->geom[0]!=0 || c->flex[1]!=0 || c->elem[1]!=i) return -1;
        // Only accept a contact whose nearest point is the common vertex.
        double arm[3], edge[3];
        mju_sub3(arm,c->pos,x+3);
        mju_sub3(edge,x+6*i,x+3);
        if (mju_dot3(arm,edge)>=0.) return -1;
    }
    return 2;
}
