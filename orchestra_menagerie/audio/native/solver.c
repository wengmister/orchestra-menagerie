/* Streaming audio solvers for every instrument family. Arguments use SI units.
 * All state lives in buffers owned by the caller. */
#include <math.h>
#include <stddef.h>
#define PI 3.14159265358979323846
#define FS 48000.
#define BUF 4096
#define MASK (BUF-1)
#define MODES 32

static double delay(const double *wave, int i, double t) {
    int n = (int)t;
    double a = wave[(i-n)&MASK], b = wave[(i-n-1)&MASK];
    return a + (b-a)*(t-n);
}

/* For ordinary sliding speeds, exp(-10*x) along the binary search can
 * be advanced by multiplying by a known half-step factor. Compute the
 * smallest one by Taylor expansion, then double the step by squaring.
 * Resolve close comparisons using the original libm expression. */
static double friction(double dv, double load) {
    double u=fabs(dv);
    if (load<=0.) return 0.;
    if (u<=1.2*load) return dv;
    double lo=0., hi=u, base=1., step[19];
    if (u>=1e-12 && u<8.) {
        /* |v| < 1.53e-4. The omitted term is below 1e-21. Even
         * allowing 2e-16 error per multiplication and per initial
         * factor, at most 2^19 factors and the tenth power amplify
         * this by < 3e-9. Use a wider relative guard at the split.
         * load < u/1.2 on the sliding branch. */
        double v=-10.*u/524288.;
        step[18]=1.+v*(1.+v*(.5+v*(1./6.+v/24.)));
        for (int j=17;j>=0;j--) step[j]=step[j+1]*step[j+1];
        for (int k=0;k<19;k++) {
            double x=.5*(lo+hi), e=base*step[k];
            double a=e*e, b=a*a*e;
            double y=x+load*(.35+.45*e+.4*b*b);
            if (fabs(y-u)<1e-8*u)
                y=x+load*(.35+.45*exp(-10.*x)+.4*exp(-100.*x));
            if (y>u) hi=x;
            else { lo=x; base=e; }
        }
    } else {
        for (int k=0;k<19;k++) {
            double x=.5*(lo+hi);
            double mu=.35+.45*exp(-10.*x)+.4*exp(-100.*x);
            if (x+load*mu>u) hi=x; else lo=x;
        }
    }
    return copysign(u-.5*(lo+hi),dv);
}

/* Exposed so tests can compare the search with a direct evaluation. */
void friction_run(int count, const double *control, double *out) {
    for (int i=0;i<count;i++) out[i]=friction(control[2*i],control[2*i+1]);
}

/* Parallel bandpass impedance, trapezoidal integrators. Factor the pressure
 * into the response to the previous state plus the current flow term. */
typedef struct {
    double x,y,g,d,b,r,loss,weight;
} Mode;

static void tune(Mode *m, double frequency, double q, double resistance) {
    m->g=tan(PI*frequency/FS);
    m->loss=1./q;
    m->d=1./(1.+m->g*(m->g+m->loss));
    m->r=resistance*m->loss;
    m->b=m->r*m->g*m->d;
}

static double flow(double gap, double pressure, double resistance) {
    double k=gap*sqrt(2./1.2), a=k*resistance;
    return copysign(2.*k*fabs(pressure)/(sqrt(a*a+4.*fabs(pressure))+a+1e-24),pressure);
}

typedef struct {
    Mode modes[MODES];
    double h, v, last, resistance;
} LipState;

size_t lip_bytes(void) { return sizeof(LipState); }

/* Lip valve against the input impedance of the current tube length.
 * Columns: mouth Pa, free lip Hz, open-tube fundamental Hz. */
void lip_run(LipState *state, int count, const double *control, double *out,
             double cutoff, double peak, double width, double limit) {
    if (count<=0) return;
    Mode *m=state->modes;
    double last=state->last, resistance=state->resistance, v=state->v;
    double h=last ? state->h : .074/control[1]+.00006;
    for (int i=0;i<count;i++,control+=3,out+=4) {
        double mouth=control[0], f=control[1], fundamental=control[2];
        double memory=0.;
        if (fundamental!=last) {
            last=fundamental;
            resistance=0.;
            for (int j=0;j<MODES;j++) {
                double hz=(j==0 ? .7 : j+1)*fundamental;
                double ratio=hz/cutoff;
                tune(&m[j],hz,50.,peak*(j ? 1. : .3)/(1.+ratio*ratio*ratio*ratio));
                resistance+=m[j].b;
                m[j].weight=(j%2 ? 1. : -1.)*ratio;
            }
        }
        for (int j=0;j<MODES;j++)
            memory+=m[j].r*m[j].d*(m[j].x-m[j].g*m[j].y);
        double u=flow(width*fmax(h,0.),mouth-memory,resistance);
        double bell=0., p=0.;
        for (int j=0;j<MODES;j++) {
            Mode *s=&m[j];
            double bp=s->d*(s->x+s->g*(u-s->y));
            s->x=2.*bp-s->x;
            s->y+=2.*s->g*bp;
            p+=s->r*bp;
            bell+=s->weight*s->r*bp;
        }
        double omega=2.*PI*f;
        double mobility=.11*pow(f/102.56,1.4);
        v=(v+(mobility*(mouth-p)-omega*omega*(h-.074/f))/FS)/(1.+omega/(FS*15.));
        h+=v/FS;
        /* A rapid externally imposed stiffness change can inject enough
         * energy to displace the oscillator beyond the mouthpiece. Stop
         * such motion inelastically. */
        if (fabs(h)>limit) {
            h=copysign(limit,h);
            v=0.;
        }
        out[0]=bell; out[1]=p; out[2]=h; out[3]=u;
    }
    state->h=h; state->v=v; state->last=last; state->resistance=resistance;
}

/* Normalized reed pressure (reed closure = 1), or transverse jet velocity.
 * For jet drive the fourth control is convection time in seconds. */
typedef struct {
    Mode modes[MODES];
    double history[BUF], last, p, jet, resistance, vent, divisor[MODES];
    int cursor;
} WindState;

size_t wind_bytes(void) { return sizeof(WindState); }

/* Columns: fundamental Hz, relative breath, turbulence, jet delay s, vent. */
void wind_run(WindState *state, int count, const double *control, double *out,
              int kind, double cutoff, double gain, double offset) {
    Mode *m=state->modes;
    double *history=state->history, last=state->last, p=state->p;
    double jet=last ? state->jet : tanh(offset), resistance=state->resistance;
    int cursor=state->cursor;
    /* These factors depend only on the instrument. Keep all 32 modes
     * and retain the original summation order across vent changes. */
    if (!last) {
        for (int j=0;j<MODES;j++) {
            int n=(kind==1 ? 2*j+1 : j+1);
            state->divisor[j]=kind ? pow(n,offset) : (double)(n*n);
            m[j].weight=(j%2 ? -1. : 1.)*pow(n,.32);
        }
    }
    for (int i=0;i<count;i++,control+=5,out+=2) {
        double f=control[0], strength=control[1], noise=control[2];
        double vent=kind ? control[4] : 0.;
        if (f!=last || vent!=state->vent) {
            /* Only the lowest resonance depends on register opening.
             * Upper, out-of-band modes keep evolving at the 19 kHz cap. */
            int changed=(f==last ? 1 : MODES);
            for (int j=0;j<changed;j++) {
                int n=(kind==1 ? 2*j+1 : j+1);
                double hz=n*f;
                if (hz>19000.) {
                    if (n*last<=19000.) tune(&m[j],19000.,26.,0.);
                } else {
                    double x=hz/cutoff;
                    double r=1./(1.+x*x)/state->divisor[j];
                    if (!j) r*=1.-vent;
                    tune(&m[j],hz,26.,r);
                }
            }
            resistance=0.;
            for (int j=0;j<MODES;j++) resistance+=m[j].b;
            state->vent=vent;
            last=f;
        }
        double u;
        if (kind==0) {
            double z=delay(history,cursor,FS*control[3]);
            double deflected=tanh(z+offset);
            u=strength*(gain*(deflected-jet)*FS/(2.*PI*f)+noise);
            jet=deflected;
        } else {
            double mouth=strength*(1.+noise), memory=0.;
            for (int j=0;j<MODES;j++)
                memory+=m[j].r*m[j].d*(m[j].x-m[j].g*m[j].y);
            double gap=gain*fmax(0.,1.-mouth+p);
            u=flow(gap*sqrt(.6),mouth-memory,resistance);
        }
        double bell=0.;
        p=0.;
        for (int j=0;j<MODES;j++) {
            Mode *s=&m[j];
            double bp=s->d*(s->x+s->g*(u-s->y));
            s->x=2.*bp-s->x;
            s->y+=2.*s->g*bp;
            p+=s->r*bp;
            bell+=s->weight*s->r*bp;
        }
        history[cursor]=p;
        cursor=(cursor+1)&MASK;
        out[0]=bell; out[1]=p;
    }
    state->cursor=cursor; state->jet=jet; state->p=p;
    state->last=last; state->resistance=resistance;
}

/* Free cosine/sine coordinates at the next sample. Extra contact losses
 * act equally on every mode of the bank, after each output sample. */
void modes_run(int frames, int count, double *modes, double *out) {
    for (int i=0;i<count;i++,modes+=4) {
        double c=modes[0], s=modes[1], x=modes[2], y=modes[3];
        for (int j=0;j<frames;j++) {
            out[j]+=x;
            double next=c*x+s*y;
            y=c*y-s*x;
            x=next;
        }
        modes[2]=x; modes[3]=y;
    }
}

/* Direct form II transposed. Each section has private delay registers.
 * Cascades observe the previous section. Parallel body modes observe the
 * same drive, with their outputs summed in the original modal order. */
void sections_run(int frames, int count, double *rows, const double *input,
                  double *output, double direct, int parallel) {
    for (int i=0;i<frames;i++) output[i]=direct*input[i];
    for (int j=0;j<count;j++,rows+=8) {
        double z0=rows[6], z1=rows[7];
        for (int i=0;i<frames;i++) {
            double x=parallel ? input[i] : output[i];
            double y=rows[0]*x+z0;
            /* Match the operation order of SciPy's lfilter and sosfilt. */
            z0=parallel ? (z1+rows[1]*x)-rows[4]*y : (rows[1]*x-rows[4]*y)+z1;
            z1=rows[2]*x-rows[5]*y;
            if (parallel) output[i]+=y;
            else output[i]=y;
        }
        rows[6]=z0; rows[7]=z1;
    }
}

#include "bowed.h"
#include "bell.h"
#include "keywork.h"
