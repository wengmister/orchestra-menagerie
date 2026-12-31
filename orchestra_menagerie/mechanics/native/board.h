/* Active-node contact response. Both adjacent edges must bear on
 * the same interior vertex. No general multi-contact approximation. */
#include "pair.h"

/* H contains the Cholesky factor with reciprocal diagonal from solve(). */
static inline void response(const Root *r, const double *c, double *z) {
    for (int i=0;i<6;i++) {
        double t=c[i];
        for (int j=0;j<i;j++) t-=r->H[i][j]*z[j];
        z[i]=t*r->H[i][i];
    }
    for (int i=5;i>=0;i--) {
        double t=z[i];
        for (int j=i+1;j<6;j++) t-=r->H[j][i]*z[j];
        z[i]=t*r->H[i][i];
    }
}

static inline void root_axes(const Root *r, Vec axis, Vec x, double *c, double *z) {
    Vec angular=cross(x,axis);
    c[0]=axis.x; c[1]=axis.y; c[2]=axis.z;
    c[3]=angular.x; c[4]=angular.y; c[5]=angular.z;
    response(r,c,z);
}

static inline double dot6(const double *a, const double *b) {
    return dot(vec(a),vec(b))+dot(vec(a+3),vec(b+3));
}

/* In the quadratic region of both friction cones, solve the stationary
 * equations directly. In slide space the normal row is n and the two
 * tangent rows have Gram matrix I - n n'. Solve for a + B v, then verify
 * both cones. Use MuJoCo's iterative solver for any other case. */
static inline int stick(const mjModel *m, mjData *d, const double *v, const double *a,
                        const double *mass) {
    const mjContact *c=d->contact;
    double t=c->solref[0], imp=c->solimp[0];
    if (m->opt.cone!=mjCONE_ELLIPTIC || c->dim!=3 || t<2.*m->opt.timestep ||
        c->solref[1]!=1. || imp!=c->solimp[1] || imp<=0. || imp>=1. ||
        c->solreffriction[0]!=0. || c->solreffriction[1]!=0. ||
        c->friction[0]!=c->friction[1] || c->includemargin!=0. ||
        c[0].dist>=-m->opt.ccd_tolerance || c[1].dist>=-m->opt.ccd_tolerance ||
        mju_dot3(c[0].frame,c[1].frame)<.99) return 0;
    double weight=m->body_invweight0[2]+m->body_invweight0[6];
    double D=imp/((1.-imp)*weight), T=m->opt.impratio*D;
    double B=2./(t*imp), K=1./(t*t*imp);
    double h[9], rhs[3], x[3], normal[2][3];
    memcpy(h,mass,sizeof(h));
    for (int j=0;j<3;j++) {
        x[j]=a[j]+B*v[j];
        h[4*j]+=2.*T;
    }
    mju_mulMatVec3(rhs,mass,x);
    for (int i=0;i<2;i++) {
        double *n=normal[i];
        for (int j=0;j<3;j++) n[j]=mju_dot3(c[i].frame,d->cdof+6*j+3);
        for (int j=0;j<3;j++) {
            for (int l=0;l<3;l++) h[3*j+l]+=(D-T)*n[j]*n[l];
            rhs[j]-=D*K*c[i].dist*n[j];
        }
    }
    if (mju_cholFactor(h,3,mjMINVAL)!=3) return 0;
    mju_cholSolve(x,h,rhs,3);
    for (int i=0;i<2;i++) {
        double n=mju_dot3(normal[i],x);
        double limit=-D*c[i].friction[0]*(n+K*c[i].dist);
        if (!(limit>0. && T*T*(mju_dot3(x,x)-n*n)<limit*limit)) return 0;
    }
    for (int j=0;j<3;j++) d->qacc[j]=x[j]-B*v[j];
    return 1;
}

/* Eliminate the frame and inactive slides. MuJoCo scales its convergence
 * tests by trace(M) and compares the warm and free acceleration costs.
 * One cost coordinate, with a zero contact Jacobian, carries both the
 * omitted trace and the full warm-start quadratic energy. */
static inline int solve_pair(const Root *r, const double *p, const double *q, const double *v,
                             int id, const mjModel *m, mjData *d, const double *warm, double *a) {
    int k=6+3*id;
    const double *frame=p+COURSES+(id/27)*STRIDE;
    const double *node=frame+9+6*(id%27);
    Vec x=lift(frame,add(vec(node),vec(q+k+1)));
    double c[3][6], z[3][6], inv[9], mass[9];
    for (int j=0;j<3;j++) root_axes(r,vec(frame+3*j),x,c[j],z[j]);
    for (int j=0;j<3;j++) {
        for (int l=0;l<3;l++) inv[3*j+l]=dot6(c[j],z[l]);
        inv[4*j]+=node[4];
    }
    if (mju_cholFactor(inv,3,mjMINVAL)!=3) return 0;
    for (int j=0;j<3;j++) {
        double unit[3]={0.};
        unit[j]=1.;
        mju_cholSolve(mass+3*j,inv,unit,3);
    }
    double rem=0.;
    if (!stick(m,d,v+k,a+k,mass)) {
        // Lower triangle of the three slides plus a decoupled cost coordinate.
        for (int j=0;j<3;j++)
            for (int l=0;l<=j;l++) d->M[j*(j+1)/2+l]=mass[3*j+l];
        d->M[6]=d->M[7]=d->M[8]=0.;
        double trace=-(mass[0]+mass[4]+mass[8]);
        double cost=0.;
        for (int j=0;j<3;j++)
            for (int l=0;l<3;l++) cost-=(warm[k+j]-a[k+j])*mass[3*j+l]*(warm[k+l]-a[k+l]);
        Vec tr=unrotate(q+3,sub(vec(warm),vec(a))), rot=sub(vec(warm+3),vec(a+3));
        double delta[6]={tr.x,tr.y,tr.z,rot.x,rot.y,rot.z};
        for (int i=0;i<6;i++) {
            double h=delta[i]/r->H[i][i];
            for (int j=i+1;j<6;j++) h+=r->H[j][i]*delta[j];
            cost+=h*h;
            trace+=p[7*i];
        }
        for (int i=0;i<4;i++) {
            const double *axes=p+COURSES+i*STRIDE;
            Vec u=project(axes,tr), w=project(axes,rot);
            const double *pt=axes+9;
            for (int j=6+81*i;j<87+81*i;j+=3,pt+=6) {
                Vec pos=add(vec(pt),vec(q+j+1));
                Vec drift=add(sub(vec(warm+j),vec(a+j)),add(u,cross(w,pos)));
                // Three root translations, three free slides and root rotation.
                trace+=pt[3]*(6.+2.*dot(pos,pos));
                cost+=pt[3]*dot(drift,drift);
            }
        }
        d->M[9]=trace;
        mju_zero(d->cdof+18,6);
        mju_copy3(d->qvel,v+k);
        mju_copy3(d->qacc_warmstart,warm+k);
        mju_copy3(d->qacc_smooth,a+k);
        mju_mulMatVec3(d->qfrc_smooth,mass,a+k);
        d->qvel[3]=d->qacc_smooth[3]=d->qfrc_smooth[3]=0.;
        double aux=d->qacc_warmstart[3]=cost>0. ? sqrt(cost/trace) : 0.;
        mj_factorM(m,d);
        mj_makeConstraint(m,d);
        if (d->nefc!=6) return 0;
        mj_island(m,d);
        mj_projectConstraint(m,d);
        mj_referenceConstraint(m,d);
        mj_fwdConstraint(m,d);
        rem=aux>0. ? d->qacc[3]/aux : 0.;
    }

    /* A finite line search can leave a fraction of the warm-start
     * residual in eliminated directions. Restore it before the update. */
    if (rem!=0.) for (int j=0;j<330;j++) a[j]+=rem*(warm[j]-a[j]);
    double du[3], force[3];
    mju_sub3(du,d->qacc,a+k);
    mju_mulMatVec3(force,mass,du);
    Vec t={0}, spin={0};
    for (int j=0;j<3;j++) {
        t=add(t,scale(vec(z[j]),force[j]));
        spin=add(spin,scale(vec(z[j]+3),force[j]));
    }
    Vec world=rotate(q+3,t);
    a[0]-=world.x; a[1]-=world.y; a[2]-=world.z;
    a[3]-=spin.x; a[4]-=spin.y; a[5]-=spin.z;
    for (int i=0;i<4;i++) {
        const double *axes=p+COURSES+i*STRIDE;
        Vec u=project(axes,t), w=project(axes,spin);
        const double *pt=axes+9;
        for (int j=6+81*i;j<87+81*i;j+=3,pt+=6) {
            Vec drift=add(u,cross(w,add(vec(pt),vec(q+j+1))));
            a[j]+=drift.x;
            a[j+1]+=drift.y;
            a[j+2]+=drift.z;
        }
    }
    mju_copy3(a+k,d->qacc);
    return 1;
}
