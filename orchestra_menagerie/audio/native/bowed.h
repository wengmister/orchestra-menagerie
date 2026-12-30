/* Four full-length velocity waveguides on a common mobile bridge.
 * Included by solver.c for its rosin law, Mode and circular buffer size. */
#include <stddef.h>
#include <stdint.h>

#define STRINGS 4
#define STREAM_MODES 320
#define FIR 31

typedef struct {
    double up[BUF], down[BUF];             /* toward nut / toward bridge */
    double z, length, cells_per_m, retain, prev, older;
    unsigned nut;
    double allpass, residue, roughness;
    double offset, width, cubic, bend, bend_state[2], nut_b, nut_state;
    double mix, history[8];
    int stages;
    uint32_t random;
} Wire;

#include "string_contact.h"
#include "bow_radiation.h"

typedef struct {
    Wire wire[STRINGS];
    Mode modes[STREAM_MODES];
    int count;
    unsigned time;
    double zsum, direct, hp, air;
    Mode rolloff;
    double weights[FIR], history[FIR+1];
    Radiation listening;
} Instrument;

size_t stream_bytes(void) { return sizeof(Instrument); }

/* Replace the plain bridge radiation by a richer body response. */
int stream_listening(Instrument *s, double rate, uint32_t seed, int count, int columns,
                     const double *rows, double texture, double hill, double impedance) {
    if (count<1 || count>RADIATION_MODES || (columns!=4 && columns!=6)) return 0;
    radiation_init(&s->listening,rate,seed,count,columns,rows,hill,impedance);
    s->listening.scale*=texture;
    return 1;
}

void stream_presence(Instrument *s, double rate, double scale, double gain) {
    Radiation *r=&s->listening;
    r->presence=gain;
    radiation_band(&r->contact[0],rate,570.*scale,1.5);
    radiation_band(&r->contact[1],rate,1510.*scale,1.45);
}

/* Caller supplies fresh zeroed storage. The mesh runs twice per audio frame.
 * rows: (length, wave velocity, impedance, ribbon width, EI/T),
 * (frequency, Q, mobility, radiation weight). */
int stream_init(Instrument *s, double rate, uint32_t seed, const double *strings,
                int count, const double *modes, double corner, double cutoff,
                const double *weights) {
    if (count<1 || count>STREAM_MODES) return 0;
    for (int i=0;i<STRINGS;i++,strings+=5) {
        Wire *w=&s->wire[i];
        w->length=strings[0];
        w->cells_per_m=rate/strings[1];
        w->z=strings[2];
        s->zsum+=w->z;
        w->width=strings[3]*w->cells_per_m;
        if (!(w->width>=0. && strings[3]<=.020)) return 0;
        w->offset=.5;
        if (strings[4]>0.) {
            w->cubic=w->length*strings[4]*pow(w->cells_per_m,3.);
            w->bend=bend_delay(w->cubic,w->length*w->cells_per_m,rate);
            if (!(w->bend*w->bend>1.+12.*w->cubic/w->bend)) return 0;
            /* Match the 96 kHz loss curvature across simulation rates. */
            double r=rate/96000.;
            w->stages=(int)ceil(r*r);
            if (w->stages<1 || w->stages>4) return 0;
            w->mix=.25*r*r/w->stages;
            w->offset=.5*(w->bend+w->stages);
        }
        double n=w->length*w->cells_per_m-w->offset;
        if (n<5. || n>=BUF-1) return 0;
        w->nut=(unsigned)(n-(w->bend ? .5625 : .25));
        double d=2.*(n-w->nut);
        if (w->bend) {
            /* Second-order Thiran termination, D in [1.125,3.125). */
            w->allpass=2.*(2.-d)/(1.+d);
            w->nut_b=(d-2.)*(d-1.)/((d+1.)*(d+2.));
        } else w->allpass=(1.-d)/(1.+d);
        w->retain=exp(-1.6*2.*w->length/strings[1]);
        w->random=seed+0x9e3779b9u*(i+1);
        if (!w->random) w->random=1;
    }
    s->count=count;
    for (int j=0;j<count;j++,modes+=4) {
        Mode *m=&s->modes[j];
        m->g=tan(PI*modes[0]/rate);
        m->d=1./(1.+m->g*(m->g+1./modes[1]));
        m->r=modes[2]/modes[1];
        m->weight=modes[3];
        s->direct+=m->r*m->d*m->g;
    }
    double g=tan(PI*corner/rate);
    s->hp=g/(1.+g);
    g=tan(PI*cutoff/rate);
    s->rolloff.g=g;
    s->rolloff.d=1./(1.+g*(g+sqrt(2.)));
    for (int j=0;j<FIR;j++) s->weights[j]=weights[j];
    return 1;
}

/* A collocated force port. Interpolate incident velocity and deposit the
 * impulse with the transpose of those same weights. The port's admittance
 * includes both adjacent nodes, hence the sum of squared weights. */
static void touch(Wire *w, unsigned t, double x, double f, double speed, int finger,
                  double *probe) {
    if (probe) probe[0]=probe[STRINGS]=0.;
    if (f<=0.) return;
    x=fmin(w->nut-1.,fmax(1.,x*w->cells_per_m-w->offset));
    unsigned k=(unsigned)x;
    double b=x-k;
    if (finger) b=sqrt(b);  /* stiff stop's low-frequency shift is b^2 cells */
    double a=1.-b, norm=a*a+b*b;
    double *u=&w->up[(t-k)&MASK], *v=&w->down[(t+k)&MASK];
    double *p=&w->up[(t-k-1)&MASK], *q=&w->down[(t+k+1)&MASK];
    double incident=a*(*u+*v)+b*(*p+*q), delta;
    if (finger) {
        /* A dissipative stop, R/(2Z) = f / .012 N. Both string segments
         * remain live when pressure drops or the finger moves. */
        delta=-incident*f/(norm*f+.012);
    } else {
        /* Hair irregularity modulates traction only under moving contact.
         * Seeded locally, independent of render block boundaries. */
        uint32_t r=w->random;
        r^=r<<13; r^=r>>17; r^=r<<5;
        w->random=r;
        w->roughness+=.22*(r/2147483648.-1.-w->roughness);
        double velocity=speed*(1.+.028*w->roughness);
        if (w->width>1e-6) {
            ribbon(w,t,x,f,velocity,probe);
            return;
        }
        double dv=velocity-incident;
        delta=friction(dv,norm*f/(2.*w->z))/norm;
        if (probe) {
            /* One outgoing and one incident wave give the contact
             * velocity. Both outgoing increments carry the impulse. */
            probe[0]=incident+norm*delta;
            probe[STRINGS]=2.*w->z*delta;
        }
    }
    *u+=a*delta; *v+=a*delta;
    *p+=b*delta; *q+=b*delta;
}

/* With incoming velocities a_i, F=sum Z_i(2a_i-v) and v=memory+direct*F.
 * Solve both at the current instant. Only the observation path uses
 * radiation weights, never the positive driving-point mobility. */
static double scatter(Instrument *s, const double *control, double *incoming) {
    double ports[2*STRINGS];
    const double *frame=control;
    double *probe=s->listening.count ? ports : NULL;
    unsigned t=s->time;
    double drive=0., memory=0.;
    for (int i=0;i<STRINGS;i++) {
        Wire *w=&s->wire[i];
        double wave=w->down[t&MASK];
        if (w->bend) {
            double low=attenuation(w,wave);
            incoming[i]=bending(w,w->retain*low,control+5*i);
        } else incoming[i]=w->retain*.25*(wave+2.*w->prev+w->older);
        w->older=w->prev;
        w->prev=wave;
        drive+=2.*w->z*incoming[i];
    }
    for (int j=0;j<s->count;j++) {
        Mode *m=&s->modes[j];
        memory+=m->r*m->d*(m->x-m->g*m->y);
    }
    double force=(drive-s->zsum*memory)/(1.+s->zsum*s->direct);
    double velocity=0., radiation=0.;
    for (int j=0;j<s->count;j++) {
        Mode *m=&s->modes[j];
        double bp=m->d*(m->x+m->g*(force-m->y));
        radiation+=m->weight*m->r*bp;
        m->x=2.*bp-m->x;
        m->y+=2.*m->g*bp;
        velocity+=m->r*bp;
    }
    for (int i=0;i<STRINGS;i++,control+=5) {
        Wire *w=&s->wire[i];
        w->up[t&MASK]=velocity-incoming[i];
        double wave=w->up[(t-w->nut)&MASK];
        double reflected;
        if (w->bend) {
            reflected=w->nut_b*wave+w->residue;
            w->residue=w->allpass*(wave-reflected)+w->nut_state;
            w->nut_state=wave-w->nut_b*reflected;
        } else {
            reflected=w->allpass*wave+w->residue;
            w->residue=wave-w->allpass*reflected;
        }
        w->down[(t+w->nut)&MASK]=-reflected;
        touch(w,t,w->length-control[4],control[3],0.,1,NULL);
        touch(w,t,control[2],control[1],control[0],0,probe ? probe+i : NULL);
    }
    if (s->listening.count)
        radiation=radiation_pressure(&s->listening,force,frame,probe,s->wire);
    /* Compact-radiator highpass followed by the upper bridge roll-off.
     * Trapezoidal integrators keep both filters live across blocks. */
    double air=s->air+s->hp*(radiation-s->air);
    s->air=2.*air-s->air;
    Mode *m=&s->rolloff;
    double bp=m->d*(m->x+m->g*(radiation-air-m->y));
    double lp=m->y+m->g*bp;
    m->x=2.*bp-m->x;
    m->y=2.*lp-m->y;
    return lp;
}

/* One row per audio sample. Return mono pressure in relative units plus
 * incident velocities, before reflection, for sympathetic-string diagnostics. */
void stream_run(Instrument *s, size_t frames, const double *control, double *out) {
    for (size_t n=0;n<frames;n++,control+=5*STRINGS,out+=1+STRINGS) {
        for (int sub=0;sub<2;sub++) {
            s->history[s->time&FIR]=scatter(s,control,out+1);
            s->time++;
        }
        double sum=0.;
        for (unsigned j=0;j<FIR;j++)
            sum+=s->weights[j]*s->history[(s->time-1-j)&FIR];
        out[0]=sum;
    }
}
