/* Per-course stiffness is a symmetric matrix with half-bandwidth two.
 * Each row in b stores K_ii, K_i,i+1, K_i,i+2 and incoming edge data. */
static inline void string_stiffness(const double *b, const double *q,
                           const double *applied, double *f, int j) {
    int i=2*j;
    for (int k=i; k<i+2; ++k) {
        double ku=b[0]*q[k];
        if (j>0) ku+=b[-7]*q[k-2];
        if (j>1) ku+=b[-14]*q[k-4];
        if (j<26) ku+=b[1]*q[k+2];
        if (j<25) ku+=b[2]*q[k+4];
        f[k]=applied[k]-ku;
    }
}

static inline void forces(const double *restrict bands, const double *restrict q, const double *restrict v,
            const double *applied, double *f) {
    for (int s=0; s<4; ++s) {
        /* Expose the full stencil to the vectorizer on all interior rows. */
        string_stiffness(bands,q,applied,f,0);
        string_stiffness(bands+8,q,applied,f,1);
        for (int j=2; j<25; ++j) string_stiffness(bands+8*j,q,applied,f,j);
        string_stiffness(bands+8*25,q,applied,f,25);
        string_stiffness(bands+8*26,q,applied,f,26);
        double u0=0, u1=0, v0=0, v1=0;
        for (int j=0; j<28; ++j, bands+=8) {
            const int i=2*j;
            const double x0=j<27 ? q[i] : 0, x1=j<27 ? q[i+1] : 0;
            const double w0=j<27 ? v[i] : 0, w1=j<27 ? v[i+1] : 0;
            const double dx=x0-u0, dy=x1-u1, dvx=w0-v0, dvy=w1-v1;
            /* Flex drag opposes extension of the deformed 3D edge.
             * rx,ry include the projections of the unloaded edge. */
            const double rx=dx+bands[5], ry=dy+bands[6];
            const double len2=bands[7]+dx*(rx+bands[5])+dy*(ry+bands[6]);
            const double drag=bands[4]*(rx*dvx+ry*dvy)/len2;
            const double right0=bands[3]*dvx+drag*rx;
            const double right1=bands[3]*dvy+drag*ry;
            if (j>0) {
                f[i-2]+=right0;
                f[i-1]+=right1;
            }
            if (j<27) {
                f[i]-=right0;
                f[i+1]-=right1;
            }
            u0=x0; u1=x1; v0=w0; v1=w1;
        }
        q+=54; v+=54; applied+=54; f+=54;
    }
}
