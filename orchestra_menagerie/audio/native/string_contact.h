/* String stiffness and finite bow ribbons. Included in bowed.h after Wire. */

/* Phase lag 2 atan2(D*t, 1-B*t^2) with t=tan(w/2). Set the cubic
 * coefficient to -L(EI/T)(fs/c)^3, then match the continuum dispersion
 * relation at 5 kHz. D is reserved in the round trip on both open and
 * stopped strings. No moving delay read head or pitch target. */
static double bend_delay(double cubic, double cells, double rate) {
    double w=2.*PI*5000./rate, t=tan(.5*w), u=w*w*cubic/cells;
    double delta=2.*cells*w*(sqrt(2./(1.+sqrt(1.+4.*u)))-1.);
    double lo=cbrt(12.*cubic), hi=4.+3.*lo;
    for (int i=0;i<48;i++) {
        double d=.5*(lo+hi), b=(d*d-1.-12.*cubic/d)/3.;
        if (2.*atan2(d*t,1.-b*t*t)-d*w>delta) lo=d; else hi=d;
    }
    return .5*(lo+hi);
}

static double bending(Wire *w, double x, const double *control) {
    /* The stop changes only the dispersive correction here. Its actual
     * scattering still takes place inside the string at the contact. */
    double stop=control[4]*(control[3]/(control[3]+.012));
    double cubic=w->cubic*(1.-stop/w->length), d=w->bend;
    double b=(d*d-1.-12.*cubic/d)/3.;
    /* Normalized allpass lattice. Both rotations preserve energy even
     * when finger load or position varies during a wave's transit. */
    double k=(1.+b-d)/(1.+b+d), h=2.*sqrt(d*(1.+b))/(1.+b+d);
    double p=(1.-b)/(1.+b), q=2.*sqrt(b)/(1.+b);
    double y=k*x+h*w->bend_state[0], z=h*x-k*w->bend_state[0];
    w->bend_state[0]=p*z+q*w->bend_state[1];
    w->bend_state[1]=q*z-p*w->bend_state[1];
    return y;
}

/* Cascading symmetric, nonamplifying loss kernels avoids a second
 * passband near Nyquist at 96 kHz output. */
static double attenuation(Wire *w, double x) {
    for (int j=0;j<w->stages;j++) {
        double *p=w->history+2*j;
        double y=p[0]+w->mix*(x-2.*p[0]+p[1]);
        p[1]=p[0];
        p[0]=x;
        x=y;
    }
    return x;
}

/* Average linear mesh shape functions over the loaded hair ribbon. */
static double integral_hat(double x) {
    if (x<=-1.) return 0.;
    if (x<0.) return .5*(1.+x)*(1.+x);
    if (x<1.) return 1.-.5*(1.-x)*(1.-x);
    return 1.;
}

static void ribbon(Wire *w, unsigned t, double x, double f, double velocity, double *probe) {
    double a=fmax(1.,x-.5*w->width), b=fmin(w->nut-1.,x+.5*w->width);
    unsigned first=(unsigned)a, count=(unsigned)ceil(b)-first+1;
    /* Each node gets its share of the load. Adjacent hairs may stick
     * and slip simultaneously, without duplicating the normal force. */
    for (unsigned j=0;j<count;j++) {
        unsigned k=first+j;
        double h=(integral_hat(b-k)-integral_hat(a-k))/(b-a);
        double *u=&w->up[(t-k)&MASK], *v=&w->down[(t+k)&MASK];
        double delta=friction(velocity-(*u+*v),h*f/(2.*w->z));
        if (probe) {
            probe[0]+=h*(*u+*v+delta);
            probe[STRINGS]+=2.*w->z*delta;
        }
        *u+=delta;
        *v+=delta;
    }
}
