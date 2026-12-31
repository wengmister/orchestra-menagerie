/* Symmetric five-diagonal bending on each transverse axis. Each band
 * stores the main diagonal and upper two diagonals plus incoming edge data. */
static inline int forces(const double *restrict bands, const double *restrict q,
                          const double *restrict v, const double *applied, double *f) {
    for (int s=0; s<4; ++s) {
        for (int j=0; j<27; ++j) {
            const double *b=bands+10*j;
            for (int i=3*j; i<3*j+2; ++i) {
                double ku=b[0]*q[i];
                if (j>0) ku+=b[-9]*q[i-3];
                if (j>1) ku+=b[-18]*q[i-6];
                if (j<26) ku+=b[1]*q[i+3];
                if (j<25) ku+=b[2]*q[i+6];
                f[i]=applied[i]-ku;
            }
            f[3*j+2]=applied[3*j+2];
        }
        Vec u={0}, w={0};
        for (int j=0; j<28; ++j, bands+=10) {
            int i=3*j;
            Vec x=j<27 ? vec(q+i) : (Vec){0};
            Vec y=j<27 ? vec(v+i) : (Vec){0};
            Vec edge=add(vec(bands+5),sub(x,u)), dv=sub(y,w);
            double length=sqrt(dot(edge,edge));
            /* Equal and opposite forces along the current span. A slack
             * span has only damping. Both spatial and flex drag act axially. */
            Vec force={bands[3]*dv.x, bands[3]*dv.y, 0.};
            if (!(length>=1.e-12)) return 0;  /* lower spring bound */
            double extension=fmax(0.,length-bands[9]);
            double tension=bands[8]*extension+bands[4]*dot(edge,dv)/length;
            force=add(force,scale(edge,tension/length));
            if (j>0) {
                f[i-3]+=force.x; f[i-2]+=force.y; f[i-1]+=force.z;
            }
            if (j<27) {
                f[i]-=force.x; f[i+1]-=force.y; f[i+2]-=force.z;
            }
            u=x; w=y;
        }
        q+=81; v+=81; applied+=81; f+=81;
    }
    return 1;
}
