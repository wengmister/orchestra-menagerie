/* One free frame, seven pedal hinges and 47 parallel pluck slides.
 * See harp_parameters for the packed mass, geometry and constraint data.
 * External generalized forces are held constant until the next call.
 */
#include "rigid.h"

typedef struct {
    double mass[6][6], rhs[6], link[54][6], inertia[54], force[54], drag[54];
    double stop[7], reference[7], direction[7];
} HarpSystem;

/* The 54 child coordinates have a diagonal block. Eliminate this block
 * independently for the active pedal constraints and the final implicit
 * damping step, including the reaction on the free frame each time. */
static void harp_solve(const HarpSystem *h, double *a, unsigned mask, int damping) {
    double root[6][6], ratio[54], force[54];
    memcpy(root,h->mass,sizeof root);
    memcpy(a,h->rhs,sizeof h->rhs);
    for (int i=0;i<54;i++) {
        double j=h->inertia[i], f=h->force[i];
        if (damping) j+=h->drag[i];
        else if (i<7 && (mask&(1u<<i))) {
            j+=h->stop[i];
            f+=h->stop[i]*h->reference[i];
        }
        ratio[i]=1./j;
        force[i]=f;
        const double *b=h->link[i];
        if (i>=7) {
            /* A +Y slide has b = m [0, 1, 0, -z, 0, x]. */
            double u=b[1]*ratio[i], w=b[3]*ratio[i], z=b[5]*ratio[i];
            a[1]-=u*f; a[3]-=w*f; a[5]-=z*f;
            root[1][1]-=u*b[1];
            root[3][1]-=w*b[1]; root[3][3]-=w*b[3];
            root[5][1]-=z*b[1]; root[5][3]-=z*b[3]; root[5][5]-=z*b[5];
            continue;
        }
        for (int u=0;u<6;u++) {
            double k=b[u]*ratio[i];
            a[u]-=k*f;
            for (int v=0;v<=u;v++) root[u][v]-=k*b[v];
        }
    }
    solve(root,a);
    for (int i=0;i<54;i++) {
        double f=force[i];
        if (i<7) {
            for (int j=0;j<6;j++) f-=h->link[i][j]*a[j];
        } else {
            f-=h->link[i][1]*a[1];
            f-=h->link[i][3]*a[3];
            f-=h->link[i][5]*a[5];
        }
        a[i+6]=f*ratio[i];
    }
}

/* For a violated joint limit the soft stop has the one-sided force
 * sign * max(0, sign*(reference - acceleration)/R). Releasing a pedal
 * can remove its reaction before the lever returns inside the range. */
static int harp_stops(HarpSystem *h, unsigned mask, double *a) {
    unsigned candidates=mask;
    for (int iter=0;iter<10;iter++) {
        harp_solve(h,a,mask,0);
        unsigned next=0;
        for (int i=0;i<7;i++) {
            if ((candidates&(1u<<i)) && h->direction[i]*(h->reference[i]-a[i+6])>0)
                next|=1u<<i;
        }
        if (next==mask) {
            for (int i=0;i<7;i++) if (mask&(1u<<i))
                h->force[i]+=h->stop[i]*(h->reference[i]-a[i+6]);
            return 1;
        }
        mask=next;
    }
    return 0;
}

int harp_step(const double *params, double *q, double *v, const double *qfrc,
              const double *gravity, int count, int varying) {
    const double dt=params[19];
    for (int step=0;step<count;step++,qfrc+=varying ? 60 : 0) {
        HarpSystem sys={0};
        double a[60], (*M)[6]=sys.mass;
        Vec force=unrotate(q+3,vec(qfrc)), torque=vec(qfrc+3), w=vec(v+3);
        unsigned mask=0;
        for (int row=0;row<55;row++) {
            const double *p=params+20*row;
            int i=row-1, hinge=row>0 && row<=7;
            double m=p[0], speed=row ? v[6+i] : 0., angle=row ? q[7+i] : 0.;
            Vec r=vec(p+1), h={0,1,0}, spin=w, bias={0};
            double xx=p[4], yy=p[5], zz=p[6], xz=0.;
            if (hinge) {
                double c=cos(angle), s=sin(angle);
                Vec arm={p[7]*c,0,-p[7]*s};
                h=(Vec){arm.z,0,-arm.x};
                r=add(r,arm);
                bias=scale(arm,-speed*speed);
                spin.y+=speed;
                xz=(p[6]-p[4])*c*s;
                xx+=(p[6]-p[4])*s*s;
                zz-=(p[6]-p[4])*s*s;
                double depth=fmax(p[11]-angle,angle-p[12]);
                if (depth>0) {
                    double x=fmin(1.,depth*p[16]);
                    double u=x<.5 ? 2*x*x : 1.-2*(1.-x)*(1.-x);
                    double imp=p[14]+(p[15]-p[14])*u;
                    double sign=angle<p[11] ? 1. : -1.;
                    sys.direction[i]=sign;
                    sys.stop[i]=imp/((1.-imp)*p[13]);
                    sys.reference[i]=sign*p[17]*imp*depth-p[18]*speed;
                    mask|=1u<<i;
                }
            } else if (row) r.y+=angle;

            /* Composite locked inertia, using only the lower triangle. */
            M[0][0]+=m;
            M[3][1]-=m*r.z; M[3][2]+=m*r.y;
            M[4][0]+=m*r.z; M[4][2]-=m*r.x;
            M[5][0]-=m*r.y; M[5][1]+=m*r.x;
            M[3][3]+=xx+m*(r.y*r.y+r.z*r.z);
            M[4][4]+=yy+m*(r.x*r.x+r.z*r.z);
            M[5][5]+=zz+m*(r.x*r.x+r.y*r.y);
            M[4][3]-=m*r.x*r.y;
            M[5][3]+=xz-m*r.x*r.z;
            M[5][4]-=m*r.y*r.z;

            /* Relative acceleration of the mass center and its angular
             * momentum balance, in the frame of the instrument. */
            bias=add(bias,add(cross(w,cross(w,r)),scale(cross(w,h),2*speed)));
            Vec fb=scale(bias,m);
            Vec angular={xx*spin.x+xz*spin.z,yy*spin.y,xz*spin.x+zz*spin.z};
            Vec tb=cross(spin,angular);
            if (hinge) {
                tb.x+=speed*(xz*w.x-xx*w.z);
                tb.z+=speed*(zz*w.x-xz*w.z);
            }
            force=sub(force,fb);
            torque=sub(torque,add(cross(r,fb),tb));
            if (row) {
                Vec b=scale(h,m), t=cross(r,b);
                if (hinge) t.y+=yy;
                double *link=sys.link[i];
                link[0]=b.x; link[1]=b.y; link[2]=b.z;
                link[3]=t.x; link[4]=t.y; link[5]=t.z;
                sys.inertia[i]=dot(h,b)+(hinge ? yy : 0.);
                sys.force[i]=qfrc[i+6]-p[8]*(angle-p[9])-p[10]*speed
                             -dot(h,fb)-(hinge ? tb.y : 0.);
                sys.drag[i]=dt*p[10];
            }
        }
        M[1][1]=M[2][2]=M[0][0];
        sys.rhs[0]=force.x; sys.rhs[1]=force.y; sys.rhs[2]=force.z;
        sys.rhs[3]=torque.x; sys.rhs[4]=torque.y; sys.rhs[5]=torque.z;
        if (mask && !harp_stops(&sys,mask,a)) return step;
        harp_solve(&sys,a,0,1);
        Vec t=add(rotate(q+3,vec(a)),vec(gravity));
        a[0]=t.x; a[1]=t.y; a[2]=t.z;
        advance(q,v,a,dt,60);
    }
    return count;
}
