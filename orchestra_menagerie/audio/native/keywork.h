/* Air column of the full-key woodwinds. Same modes, reed and jet as wind_run,
 * with two additions that let the upper registers speak at once.
 *
 * Register vents. A hole at 1/k of the tube spares the modes with a node there,
 * which are the multiples of k, and shorts out the others. Vent 0 selects the
 * octave (k=2) of a cone or the twelfth (k=3) of a stopped cylinder. Vent 1
 * selects the third harmonic of a cone. The spared resonances rise to the height
 * of the low register, for the player's lip, which follows the register.
 *
 * Jet. A jet amplifies a disturbance on its way to the edge, and amplifies slow
 * ones less. Each mode therefore drives the jet with a weight that falls when
 * its quarter period exceeds the travel time, so a faster jet drops the low
 * register instead of holding on to it. */
typedef struct {
    Mode modes[MODES];
    double history[BUF], last, p, jet, resistance, vent[2], lag, divisor[MODES], reach[MODES];
    int cursor;
} KeyworkState;

size_t keywork_bytes(void) { return sizeof(KeyworkState); }

/* Columns: fundamental Hz, relative breath, turbulence, jet delay s, two vents. */
void keywork_run(KeyworkState *state, int count, const double *control, double *out,
                 int kind, double cutoff, double gain, double offset, double tilt, double q, double bright) {
    Mode *m=state->modes;
    double *history=state->history, last=state->last, p=state->p;
    double jet=last ? state->jet : tanh(offset), resistance=state->resistance;
    int cursor=state->cursor;
    int first=(kind==1 ? 3 : 2);
    double lift=pow(first,tilt)-1., lift3=pow(3.,tilt)-1.;
    double level=pow(first,-bright)-1., level3=pow(3.,-bright)-1.;
    if (!last) {
        for (int j=0;j<MODES;j++) {
            int n=(kind==1 ? 2*j+1 : j+1);
            state->divisor[j]=pow(n,tilt);
            m[j].weight=(j%2 ? -1. : 1.)*pow(n,bright);
        }
    }
    for (int i=0;i<count;i++,control+=6,out+=2) {
        double f=control[0], strength=control[1], noise=control[2], lag=control[3];
        double shut=1.-control[4], shut3=1.-control[5];
        int moved=f!=last;
        if (moved || control[4]!=state->vent[0] || control[5]!=state->vent[1]) {
            /* The reed follows the pressure of the previous sample, which flattens
             * the note in proportion to its frequency and to the loss. */
            double heard=f*(1.+control[4]*(first-1))*(1.+2.*control[5]);
            double sharpen=kind ? 1.+7.4*heard/(FS*q) : 1.;
            resistance=0.;
            for (int j=0;j<MODES;j++) {
                int n=(kind==1 ? 2*j+1 : j+1);
                double hz=n*f*sharpen;
                if (hz>19000.) {
                    if (!last || n*last<=19000.) tune(&m[j],19000.,q,0.);
                } else {
                    double x=hz/cutoff;
                    double r=1./(1.+x*x)/state->divisor[j];
                    r*=n%first ? shut : 1.+control[4]*lift;
                    r*=n%3 ? shut3 : 1.+control[5]*lift3;
                    tune(&m[j],hz,q,r);
                }
                resistance+=m[j].b;
            }
            state->vent[0]=control[4]; state->vent[1]=control[5];
            last=f;
        }
        double u;
        if (kind==0) {
            if (moved || lag!=state->lag) {
                for (int j=0;j<MODES;j++) {
                    double s=4.*(j+1)*f*lag, a=s*s;
                    state->reach[j]=2.*a*a/(1.+a*a*a);
                }
                state->lag=lag;
            }
            double z=delay(history,cursor,FS*lag);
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
        double bell=0., driven=0.;
        p=0.;
        for (int j=0;j<MODES;j++) {
            Mode *s=&m[j];
            double bp=s->d*(s->x+s->g*(u-s->y));
            s->x=2.*bp-s->x;
            s->y+=2.*s->g*bp;
            double rp=s->r*bp;
            p+=rp;
            bell+=s->weight*rp;
            if (!kind) driven+=state->reach[j]*rp;
        }
        history[cursor]=driven;
        cursor=(cursor+1)&MASK;
        out[0]=bell*(1.+control[4]*level)*(1.+control[5]*level3); out[1]=p;
    }
    state->cursor=cursor; state->jet=jet; state->p=p;
    state->last=last; state->resistance=resistance;
}
