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
static inline int stick(const mjModel *m, mjData *d, const double *v, const double *a) {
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
    double x=a[0]+B*v[0], y=a[1]+B*v[1];
    double xx=d->M[0]+2.*T, xy=d->M[1], yy=d->M[2]+2.*T;
    double fx=d->M[0]*x+d->M[1]*y, fy=d->M[1]*x+d->M[2]*y;
    double u[2], w[2];
    for (int i=0;i<2;i++) {
        u[i]=mju_dot3(c[i].frame,d->cdof+3);
        w[i]=mju_dot3(c[i].frame,d->cdof+9);
        xx+=(D-T)*u[i]*u[i]; xy+=(D-T)*u[i]*w[i]; yy+=(D-T)*w[i]*w[i];
        fx-=D*K*c[i].dist*u[i]; fy-=D*K*c[i].dist*w[i];
    }
    double inv=1./(xx*yy-xy*xy);
    x=(yy*fx-xy*fy)*inv;
    y=(xx*fy-xy*fx)*inv;
    for (int i=0;i<2;i++) {
        double n=u[i]*x+w[i]*y;
        double limit=-D*c[i].friction[0]*(n+K*c[i].dist);
        if (!(limit>0. && T*T*(x*x+y*y-n*n)<limit*limit)) return 0;
    }
    d->qacc[0]=x-B*v[0]; d->qacc[1]=y-B*v[1];
    return 1;
}

/* Eliminate the frame and inactive slides. MuJoCo scales its convergence
 * tests by trace(M) and compares the warm and free acceleration costs.
 * One cost coordinate, with a zero contact Jacobian, carries both the
 * omitted trace and the full warm-start quadratic energy. */
static inline int solve_pair(const Root *r, const double *p, const double *q, const double *v,
                          int id, const mjModel *m, mjData *d, const double *warm, double *a) {
    int k=6+2*id;
    const double *frame=p+COURSES+(id/27)*STRIDE;
    const double *node=frame+9+6*(id%27);
    Vec x=lift(frame,(Vec){node[0]+q[k+1],node[1]+q[k+2],node[2]});
    double c[6], b[6], z[6], y[6];
    root_axes(r,vec(frame),x,c,z);
    root_axes(r,vec(frame+3),x,b,y);
    double m00=node[4]+dot6(c,z), m11=node[4]+dot6(b,y), m01=dot6(c,y);
    double inv=1./(m00*m11-m01*m01);
    double h00=d->M[0]=m11*inv, h01=d->M[1]=-m01*inv, h11=d->M[2]=m00*inv;
    double dx=warm[k]-a[k], dy=warm[k+1]-a[k+1];
    double rem=0.;
    if (!stick(m,d,v+k,a+k)) {
        d->M[3]=d->M[4]=0.;
        double trace=-(h00+h11), cost=-(dx*(dx*h00+dy*h01)+dy*(dx*h01+dy*h11));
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
            for (int j=6+54*i;j<60+54*i;j+=2,pt+=6) {
                double px=pt[0]+q[j+1], py=pt[1]+q[j+2], pz=pt[2];
                double ax=warm[j]-a[j]+u.x+w.y*pz-w.z*py;
                double ay=warm[j+1]-a[j+1]+u.y+w.z*px-w.x*pz;
                trace+=pt[3]*(5.+2.*(px*px+py*py+pz*pz));
                cost+=pt[3]*(ax*ax+ay*ay);
            }
        }
        d->M[5]=trace;
        mju_zero(d->cdof+12,6);
        d->qvel[0]=v[k]; d->qvel[1]=v[k+1]; d->qvel[2]=0.;
        d->qacc_warmstart[0]=warm[k]; d->qacc_warmstart[1]=warm[k+1];
        double aux=d->qacc_warmstart[2]=cost>0. ? sqrt(cost/trace) : 0.;
        d->qacc_smooth[0]=a[k]; d->qacc_smooth[1]=a[k+1]; d->qacc_smooth[2]=0.;
        d->qfrc_smooth[0]=h00*a[k]+h01*a[k+1];
        d->qfrc_smooth[1]=h01*a[k]+h11*a[k+1];
        d->qfrc_smooth[2]=0.;
        mj_factorM(m,d);
        mj_makeConstraint(m,d);
        if (d->nefc!=6) return 0;
        mj_island(m,d);
        mj_projectConstraint(m,d);
        mj_referenceConstraint(m,d);
        mj_fwdConstraint(m,d);
        rem=aux>0. ? d->qacc[2]/aux : 0.;
    }

    /* A finite line search can leave a fraction of the warm-start
     * residual in eliminated directions. Restore it before the update. */
    double ux=d->qacc[0]-a[k]-rem*dx, uy=d->qacc[1]-a[k+1]-rem*dy;
    double fx=h00*ux+h01*uy, fy=h01*ux+h11*uy;
    Vec t=add(scale(vec(z),fx),scale(vec(y),fy));
    Vec spin=add(scale(vec(z+3),fx),scale(vec(y+3),fy));
    Vec world=rotate(q+3,t);
    if (rem!=0.) for (int j=0;j<222;j++) a[j]+=rem*(warm[j]-a[j]);
    a[0]-=world.x; a[1]-=world.y; a[2]-=world.z;
    a[3]-=spin.x; a[4]-=spin.y; a[5]-=spin.z;
    for (int i=0;i<4;i++) {
        const double *axes=p+COURSES+i*STRIDE;
        Vec u=project(axes,t), w=project(axes,spin);
        const double *pt=axes+9;
        for (int j=6+54*i;j<60+54*i;j+=2,pt+=6) {
            a[j]+=u.x+w.y*pt[2]-w.z*(pt[1]+q[j+2]);
            a[j+1]+=u.y+w.z*(pt[0]+q[j+1])-w.x*pt[2];
        }
    }
    a[k]=d->qacc[0]; a[k+1]=d->qacc[1];
    return 1;
}
