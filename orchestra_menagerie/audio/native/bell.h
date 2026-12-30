/* Travelling pressure through a brass tube of changing length: wall loss,
 * nonlinear steepening, flight time and bell radiation. Each steepening
 * stage needs one future sample, paid for by the physical flight time. */
#include <string.h>
#define STAGES 160
#define WALL 2048
#define CHUNK 256

typedef struct {
    double dc, bell;
    double before[WALL+CHUNK], after[WALL+CHUNK], flight[BUF];
    double previous[STAGES], older[STAGES], coefficient[STAGES+CHUNK];
    int cursor, fill, offset;
} BellState;

size_t bell_bytes(void) { return sizeof(BellState); }

/* Compute independent FIR outputs together. Each accumulator still sees all
 * WALL taps in the original order. The final tile can have unused lanes.
 * Let GCC pack neighboring outputs and retain the order of the taps. */
#if defined(__GNUC__) && !defined(__clang__)
__attribute__((optimize("no-tree-loop-vectorize,no-predictive-commoning")))
#endif
static void wall_block(const double *ring, const double *kernel, double *out, int n) {
    if (n<=4) {
        double y[4]={0};
        for (int j=0;j<WALL;j++)
            for (int r=0;r<4;r++) y[r]+=kernel[j]*ring[WALL+r-j];
        memcpy(out,y,sizeof(y));
        return;
    }
    for (int i=0;i<n;i+=16) {
        const double *p=ring+WALL+i;
        double y[16]={0};
        for (int j=0;j<WALL;j++) {
            for (int r=0;r<16;r++) y[r]+=kernel[j]*p[r-j];
        }
        memcpy(out+i,y,sizeof(y));
    }
}

static double remove_low(double x, double g, double *z) {
    double y=(x-*z)/(1.+g);
    *z+=2.*g*y;
    return y;
}

static void advance_block(double *restrict dest, const double *restrict src,
                          const double *rate, int n, int first, int stable) {
    for (int i=0;i<first && i<n;i++) dest[i]=0.;
    if (stable) {
        for (int i=first;i<n;i++) {
            double a=src[i+1], x=src[i+2], prev=src[i]<0. ? src[i] : 0.;
            double downstream=x>0. ? x*x : 0.;
            double change=downstream-prev*prev-a*fabs(a);
            dest[i]=a+.5*rate[i]*change;
        }
        return;
    }
    for (int i=first;i<n;i++) {
        double a=src[i+1], x=src[i+2], prev=src[i]<0. ? src[i] : 0.;
        double downstream=x>0. ? x*x : 0.;
        double change=downstream-prev*prev-a*fabs(a);
        double peak=fabs(a)>fabs(x) ? fabs(a) : fabs(x);
        if (peak<fabs(prev)) peak=fabs(prev);
        double step=rate[i]*peak>.95 ? .95/peak : rate[i];
        dest[i]=a+.5*step*change;
    }
}

/* Columns are forward pressure, local steepening coefficient, flight
 * time in samples. Wall kernel and cutoff are fixed per instrument. */
void bell_run(BellState *b, int count, const double *control, double *out,
              const double *kernel, double cutoff) {
    double dc=tan(PI*10./FS), hp=tan(PI*cutoff/FS);
    while (count>0) {
        int n=count>CHUNK ? CHUNK : count;
        /* Keep a contiguous window for each FIR. Compact only as needed,
         * leaving room for a whole tile even on a short block. */
        if (b->offset+((n+15)&~15)>CHUNK) {
            memmove(b->before,b->before+b->offset,WALL*sizeof(double));
            memmove(b->after,b->after+b->offset,WALL*sizeof(double));
            b->offset=0;
        }
        double *before=b->before+b->offset, *after=b->after+b->offset;
        b->offset+=n;
        double work[2][CHUNK+2];
        for (int i=0;i<n;i++) {
            before[WALL+i]=remove_low(control[3*i],dc,&b->dc);
            b->coefficient[STAGES+i]=control[3*i+1];
        }
        wall_block(before,kernel,work[0]+2,n);
        /* A monotone update cannot increase the largest absolute
         * pressure. If the entire space-time stencil satisfies the CFL
         * bound with margin, omit the per-sample rate limiter. */
        double peak=0., rate=0.;
        for (int i=0;i<STAGES+n;i++) {
            if (i<STAGES) {
                if (peak<fabs(b->older[i])) peak=fabs(b->older[i]);
                if (peak<fabs(b->previous[i])) peak=fabs(b->previous[i]);
            } else if (peak<fabs(work[0][i-STAGES+2])) peak=fabs(work[0][i-STAGES+2]);
            if (rate<b->coefficient[i]) rate=b->coefficient[i];
        }
        /* Run each stage across this block before advancing to the next.
         * Two samples from the previous call complete the three-point
         * stencil. The rate travels at one sample per stage. */
        for (int j=0;j<STAGES;j++) {
            double *src=work[j&1];
            src[0]=b->older[j];
            src[1]=b->previous[j];
            b->older[j]=src[n];
            b->previous[j]=src[n+1];
            int first=b->fill>j ? 0 : j+1-b->fill;
            advance_block(work[1-(j&1)]+2,src,b->coefficient+STAGES-j-1,n,first,peak*rate<.90);
        }
        memmove(b->coefficient,b->coefficient+n,STAGES*sizeof(double));
        for (int i=0;i<n;i++) {
            int at=b->cursor;
            b->flight[at]=work[STAGES&1][i+2];
            double lag=control[3*i+2];
            after[WALL+i]=b->fill<lag ? 0. : delay(b->flight,at,lag-STAGES);
            if (b->fill<BUF) ++b->fill;
            b->cursor=(at+1)&MASK;
        }
        wall_block(after,kernel,work[0]+2,n);
        for (int i=0;i<n;i++) out[i]=remove_low(work[0][2+i],hp,&b->bell);
        control+=3*n;
        out+=n;
        count-=n;
    }
}
