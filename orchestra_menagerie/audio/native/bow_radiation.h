/* Optional listening response of the bowed strings. Reads the solved contacts
 * and bridge force without acting back on the strings. */
#define RADIATION_MODES 96

typedef struct {
    Mode modes[RADIATION_MODES];
    int count;
    int matched;
    double blend, dr[RADIATION_MODES], db[RADIATION_MODES];
    Mode contact[2];
    double presence;
    uint32_t random;
    double slip, work, tail, tilt, grain;
    double fast, medium, slow, shelf, color, scale, impedance;
} Radiation;

/* A short, broad response for the local bow and bridge sound. Same
 * trapezoidal bandpasses as the body, with unit peak gain. */
static void radiation_band(Mode *m, double rate, double frequency, double q) {
    m->g=tan(PI*frequency/rate);
    m->r=1./q;
    m->d=1./(1.+m->g*(m->g+m->r));
}

static double radiation_resonate(Mode *m, double x) {
    double bp=m->d*(m->x+m->g*(x-m->y));
    m->x=2.*bp-m->x;
    m->y+=2.*m->g*bp;
    return bp*m->r;
}

static void radiation_init(Radiation *r, double rate, uint32_t seed,
                         int count, int columns, const double *rows, double hill, double impedance) {
    r->count=count;
    r->matched=columns==6;
    r->random=seed^0x85ebca6bu;
    if (!r->random) r->random=1;
    r->fast=-expm1(-1./(rate*.00023));
    r->medium=-expm1(-1./(rate*.012));
    r->slow=-expm1(-1./(rate*.034));
    double g=tan(PI*1100.*hill/rate);
    r->shelf=g/(1.+g);
    g=tan(PI*1900.*hill/rate);
    r->color=g/(1.+g);
    /* Unit variance uniform noise, constant power per Hz across rates. */
    r->impedance=impedance;
    r->scale=.26*sqrt(3.*rate/96000.)*sqrt(impedance);
    for (int j=0;j<count;j++,rows+=columns) {
        Mode *m=&r->modes[j];
        m->g=tan(PI*rows[0]/rate);
        m->d=1./(1.+m->g*(m->g+1./rows[1]));
        m->r=rows[2];
        m->b=rows[3];
        if (r->matched) {
            r->dr[j]=rows[4]-m->r;
            r->db[j]=rows[5]-m->b;
        }
    }
}

static double radiation_high(double *state, double x, double coefficient) {
    double low=*state+coefficient*(x-*state);
    *state=2.*low-*state;
    return x-low;
}

static double radiation_pressure(Radiation *r, double force, const double *control,
                               const double *ports, const Wire *wires) {
    double slip=0., work=0., shear=0.;
    double effort=0.;
    for (int i=0;i<STRINGS;i++,control+=5) {
        double traction=ports[STRINGS+i];
        shear+=traction;
        /* Power proxies at the effective bow port. A ribbon's averaged
         * velocity cannot resolve the dissipation of individual hairs. */
        slip+=fabs(traction*(control[0]-ports[i]));
        work+=fabs(traction*control[0]);
        if (r->matched) effort+=fabs(control[0])*control[1]/wires[i].z;
    }
    /* Total normal load times speed divided by each string's impedance
     * (m^2/s^2). The two gestures give about .075 and .52 at steady state.
     * Smooth the pressure projection only. Hold it through free decay. */
    if (effort>0.) {
        double target=fmin(1., fmax(0., (effort-.08)/.42));
        r->blend+=r->slow*(target-r->blend);
    }
    /* At like velocity, power and force both scale with string impedance.
     * Refer the work knees to violin. The noise path above converts the
     * square root of slip power back to a force-like amplitude. */
    work/=r->impedance;
    r->slip+=r->fast*(slip-r->slip);
    r->work+=r->medium*(work-r->work);
    r->tail+=r->slow*(work-r->tail);
    uint32_t u=r->random;
    u^=u<<13; u^=u>>17; u^=u<<5;
    r->random=u;
    double grain=r->scale*(u/2147483648.-1.)*sqrt(r->slip);

    /* The direct component grows with bow work. The bridge always drives
     * the body, including during releases and sympathetic vibration. */
    double mix=.23+1.23*r->tail/(r->tail+.012);
    double tilt=.68*r->work/(r->work+.025)-.63;
    double drive=mix*(force+tilt*radiation_high(&r->tilt,force,r->shelf))
                 +radiation_high(&r->grain,grain,r->color);
    double pressure=0.;
    for (int j=0;j<r->count;j++) {
        Mode *m=&r->modes[j];
        double bp=m->d*(m->x+m->g*(drive-m->y));
        double a=m->r, b=m->b;
        if (r->matched) {
            a+=r->blend*r->dr[j];
            b+=r->blend*r->db[j];
        }
        pressure+=a*bp+b*(m->y+m->g*bp);
        m->x=2.*bp-m->x;
        m->y+=2.*m->g*bp;
    }
    if (r->presence>0.) {
        /* Keep signed traction distinct from dissipated power. The extra
         * component recedes as the bow drives the strong projection. */
        double source=(1.-.8*r->blend)*(.065*mix*force+.36*shear+.86*grain);
        pressure+=r->presence*(.68*radiation_resonate(&r->contact[0],source)
                               +radiation_resonate(&r->contact[1],source));
    }
    return .01*pressure;
}
