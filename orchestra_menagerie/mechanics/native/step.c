/* Specialized free-root dynamics for the standalone catalog.
 * Guarded board contact uses a local MuJoCo solve. Return to the full
 * model for other collisions. Every iteration advances one native step. */
#include "rigid.h"
#include "forces.h"

typedef struct {
    double H[6][6];
    Vec force, torque;
} Root;

static inline void begin(Root *r, const double *p, const double *quat,
                         Vec w, const double *load) {
    memcpy(r->H,p,sizeof(r->H));
    Vec S=vec(p+36);  /* first moment of the bodies fixed to the root */
    Vec Iw={dot(vec(p+21),w),dot(vec(p+27),w),dot(vec(p+33),w)};
    r->force=sub(unrotate(quat,vec(load)),cross(w,cross(w,S)));
    r->torque=sub(vec(load+3),cross(w,Iw));
}

static inline void finish(Root *r, const double *quat, const double *gravity,
                          double *a) {
    Vec f=r->force, t=r->torque;
    double b[6]={f.x,f.y,f.z,t.x,t.y,t.z};
    solve(r->H,b);
    r->force=vec(b); r->torque=vec(b+3); /* body acceleration, gravity removed */
    Vec world=add(rotate(quat,r->force),vec(gravity));
    a[0]=world.x; a[1]=world.y; a[2]=world.z;
    a[3]=b[3]; a[4]=b[4]; a[5]=b[5];
}

static inline Vec project(const double *frame, Vec a) {
    return (Vec){dot(vec(frame),a),dot(vec(frame+3),a),dot(vec(frame+6),a)};
}
static inline Vec lift(const double *frame, Vec a) {
    return add(add(scale(vec(frame),a.x),scale(vec(frame+3),a.y)),scale(vec(frame+6),a.z));
}

/* A sliding node is free in the two transverse directions. Only its
 * longitudinal acceleration loads the root inertia. In course coordinates
 * this is a rank-one update by m [t ; y*d - x*s] [t ; y*d - x*s]^T.
 * Sum the six distinct coefficients per course before rotating them. */
static inline void course(Root *r, const double *frame, const double *q,
                          const double *v, const double *f, Vec spin) {
    Vec w=project(frame,spin);
    double mass=0, mx=0, my=0, xx=0, xy=0, yy=0;
    Vec F={0}, T={0};
    const double *node=frame+9;
    for (int j=0;j<54;j+=2,node+=6) {
        double x=node[0]+q[j], y=node[1]+q[j+1], z=node[2], m=node[3];
        double fx=f[j], fy=f[j+1];
        double fz=m*(w.z*(w.x*x+w.y*y)-(w.x*w.x+w.y*w.y)*z
                     +2.*(w.x*v[j+1]-w.y*v[j]));
        F.x+=fx; F.y+=fy; F.z+=fz;
        T.x+=y*fz-z*fy; T.y+=z*fx-x*fz; T.z+=x*fy-y*fx;
        mass+=m; mx+=m*x; my+=m*y;
        xx+=m*x*x; xy+=m*x*y; yy+=m*y*y;
    }
    r->force=sub(r->force,lift(frame,F));
    r->torque=sub(r->torque,lift(frame,T));
    const double *d=frame, *s=frame+3, *t=frame+6;
    for (int i=0;i<3;i++) {
        for (int k=0;k<3;k++) {
            r->H[i][k]+=mass*t[i]*t[k];
            r->H[3+i][k]+=(my*d[i]-mx*s[i])*t[k];
            r->H[3+i][3+k]+=(yy*d[i]-xy*s[i])*d[k]+(xx*s[i]-xy*d[i])*s[k];
        }
    }
}

static inline void recover(const Root *r, const double *frame, const double *q,
                           const double *v, double *a, Vec spin) {
    Vec w=project(frame,spin), b=project(frame,r->force), alpha=project(frame,r->torque);
    const double *node=frame+9;
    for (int j=0;j<54;j+=2,node+=6) {
        double x=node[0]+q[j], y=node[1]+q[j+1], z=node[2];
        double wx=w.x, wy=w.y, wz=w.z;
        a[j]=a[j]*node[4]-b.x-alpha.y*z+alpha.z*y
             +(wy*wy+wz*wz)*x-wx*(wy*y+wz*z)+2*wz*v[j+1];
        a[j+1]=a[j+1]*node[4]-b.y-alpha.z*x+alpha.x*z
               +(wx*wx+wz*wz)*y-wy*(wx*x+wz*z)-2*wz*v[j];
    }
}

enum { BANDS=40, COURSES=40+4*28*8, STRIDE=9+27*6 };

#include "board.h"
#include "clear.h"

/* Python and this library exchange pointers to MuJoCo objects. */
int mechanics_version(void) {
    return mjVERSION_HEADER==mj_version() && sizeof(mjtNum)==sizeof(double) ? mj_version() : -1;
}

int strings_step(const double *p, double *q, double *v, const double *load,
                 const double *gravity, int count, int varying,
                 const mjModel *m, mjData *data, int id, int geometry,
                 double *warm, const double *planes) {
    double a[222];
    for (int tick=0;tick<count;tick++, load+=(varying ? 222 : 0)) {
        int active=0;
        Root r;
        Vec w=vec(v+3);
        begin(&r,p,q+3,w,load);
        forces(p+BANDS,q+7,v+6,load+6,a+6);
        for (int i=0;i<4;i++) {
            const double *frame=p+COURSES+i*STRIDE;
            const double *u=q+7+i*54;
            if (m || tick==0) for (int j=0;j<27;j++) {
                double x=u[2*j], y=u[2*j+1];
                if (!(x*x+y*y < frame[9+6*j+5])) {
                    int index=i*27+j;
                    if (!vertex_clear(planes,index,q,id,geometry)) return tick;
                    if (index==id || (i==id/27 && (index==id-1 || index==id+1))) active=1;
                }
            }
            course(&r,frame,u,v+6+i*54,a+6+i*54,w);
        }
        finish(&r,q+3,gravity,a);
        for (int i=0;i<4;i++)
            recover(&r,p+COURSES+i*STRIDE,q+7+i*54,v+6+i*54,a+6+i*54,w);
        if (m && active) {
            int n=pair_hits(m,data,q,id);
            if (n<0 || (n && !solve_pair(&r,p,q,v,id,m,data,warm,a))) return tick;
        }
        if (!m) {
            /* Hand first impact to the full model one tick early, so
             * MuJoCo produces its own unconstrained warm start. */
            double dt=p[39];
            for (int i=0;i<4;i++) {
                const double *node=p+COURSES+i*STRIDE+9;
                for (int k=0;k<27;k++,node+=6) {
                    int j=6+54*i+2*k;
                    double x=q[j+1]+dt*(v[j]+dt*a[j]);
                    double y=q[j+2]+dt*(v[j+1]+dt*a[j+1]);
                    if (!(x*x+y*y<node[5])) return tick;
                }
            }
        }
        advance(q,v,a,p[39],222);
        if (m) memcpy(warm,a,sizeof a);
    }
    return count;
}


/* Impact panels all slide along local -Z. Implicit damping leaves a
 * residual Z inertia m*dt*d/(m+dt*d) after eliminating the slide. */
int panels_step(const double *p, double *q, double *v, const double *load,
                const double *gravity, int count, int varying) {
    const int n=(int)p[40];
    if (n<1 || n>32) return 0;
    for (int tick=0;tick<count;tick++, load+=(varying ? n+6 : 0)) {
        if (n==3 && q[8]-q[9]>=p[42]) return tick;
        double a[38], f[32];
        Root r;
        Vec w=vec(v+3);
        begin(&r,p,q+3,w,load);
        double (*H)[6]=r.H;
        for (int i=0;i<n;i++) {
            const double *b=p+43+8*i;
            double x=b[0], y=b[1], z=b[2]-q[7+i], m=b[3], h=b[7];
            Vec arm={x,y,z}, u={0,0,-v[6+i]};
            Vec bias=cross(w,add(cross(w,arm),scale(u,2.)));
            double drive=load[6+i]-b[4]*q[7+i]-b[5]*v[6+i];
            if (i<2 && p[41]!=0.) drive+=p[41]*(q[8-i]-q[7+i]);
            f[i]=b[6]*(drive+m*bias.z);
            Vec F={m*bias.x,m*bias.y,m*(bias.z-f[i])};
            r.force=sub(r.force,F);
            r.torque=sub(r.torque,cross(arm,F));
            H[0][0]+=m; H[1][1]+=m; H[2][2]+=h;
            H[3][1]-=m*z; H[3][2]+=h*y;
            H[4][0]+=m*z; H[4][2]-=h*x;
            H[5][0]-=m*y; H[5][1]+=m*x;
            H[3][3]+=m*z*z+h*y*y; H[4][3]-=h*x*y;
            H[4][4]+=m*z*z+h*x*x; H[5][3]-=m*z*x;
            H[5][4]-=m*z*y; H[5][5]+=m*(x*x+y*y);
        }
        finish(&r,q+3,gravity,a);
        for (int i=0;i<n;i++) {
            const double *b=p+43+8*i;
            a[6+i]=f[i]+b[3]*b[6]*(r.force.z+r.torque.x*b[1]-r.torque.y*b[0]);
        }
        if (n==3 && q[8]-q[9]+p[39]*(v[7]-v[8]+p[39]*(a[7]-a[8]))>=p[42]) return tick;
        advance(q,v,a,p[39],6+n);
    }
    return count;
}

#include "harp.h"
