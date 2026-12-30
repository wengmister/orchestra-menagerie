/* Body-frame Newton-Euler helpers. Quaternions map body vectors to world. */
#ifndef MENAGERIE_RIGID_H
#define MENAGERIE_RIGID_H
#include <math.h>
#include <string.h>

typedef struct { double x, y, z; } Vec;

static inline Vec vec(const double *x) { return (Vec){x[0],x[1],x[2]}; }
static inline Vec add(Vec a, Vec b) { return (Vec){a.x+b.x,a.y+b.y,a.z+b.z}; }
static inline Vec sub(Vec a, Vec b) { return (Vec){a.x-b.x,a.y-b.y,a.z-b.z}; }
static inline Vec scale(Vec a, double k) { return (Vec){a.x*k,a.y*k,a.z*k}; }
static inline double dot(Vec a, Vec b) { return a.x*b.x+a.y*b.y+a.z*b.z; }
static inline Vec cross(Vec a, Vec b) {
    return (Vec){a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};
}
static inline Vec rotate(const double *q, Vec a) {
    Vec u=vec(q+1), t=scale(cross(u,a),2.);
    return add(a,add(scale(t,q[0]),cross(u,t)));
}
static inline Vec unrotate(const double *q, Vec a) {
    Vec u=vec(q+1), t=scale(cross(u,a),2.);
    return add(a,sub(cross(u,t),scale(t,q[0])));
}

/* In-place Cholesky on a positive definite root mass matrix. Uses the
   lower triangle, stores the solution in b. */
static inline void solve(double H[6][6], double b[6]) {
    for (int i=0;i<6;i++) {
        for (int j=0;j<i;j++) {
            double x=H[i][j];
            for (int k=0;k<j;k++) x-=H[i][k]*H[j][k];
            H[i][j]=x*H[j][j];
            b[i]-=H[i][j]*b[j];
        }
        double y=H[i][i];
        for (int j=0;j<i;j++) y-=H[i][j]*H[i][j];
        H[i][i]=1./sqrt(y);
        b[i]*=H[i][i];
    }
    for (int i=5;i>=0;i--) {
        for (int j=i+1;j<6;j++) b[i]-=H[j][i]*b[j];
        b[i]*=H[i][i];
    }
}

/* MuJoCo free joint uses world translation and local angular velocity. */
static inline void advance(double *q, double *v, const double *acc, double dt, int nv) {
    for (int i=0;i<nv;i++) v[i]+=dt*acc[i];
    for (int i=0;i<3;i++) q[i]+=dt*v[i];
    for (int i=6;i<nv;i++) q[i+1]+=dt*v[i];
    Vec w=vec(v+3), u=vec(q+4);
    double speed=sqrt(dot(w,w)), a=.5*dt*speed;
    double c=cos(a), s=speed>1e-15 ? sin(a)/speed : .5*dt;
    double r=q[3]*c-dot(u,w)*s;
    u=add(scale(u,c),scale(add(scale(w,q[3]),cross(u,w)),s));
    double z=1./sqrt(r*r+dot(u,u));
    q[3]=r*z; q[4]=u.x*z; q[5]=u.y*z; q[6]=u.z*z;
}
#endif
