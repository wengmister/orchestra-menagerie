/* Course-specific supporting planes, active only near the fingerboard. */
enum { BOARD_STRIDE = 29*3 + 6*(2+4*28) };

static inline int board_clear(const double *course, int j,
                              Vec left_node, Vec right_node, int skip) {
    const double *r=course+3*j;
    Vec p=add(vec(r),left_node), q=add(vec(r+3),right_node);
    const double *mesh=course+29*3;
    for (int g=0;g<6;g++,mesh+=2+4*28) {
        if (g==skip) continue;
        double radius=mesh[1];
        int count=(int)mesh[0];
        const double *best=mesh+2;
        double a=0.,b=0.,value=-1e30;
        for (int k=0;k<count;k++) {
            const double *f=mesh+2+4*k;
            double u=dot(vec(f),p)+f[3], v=dot(vec(f),q)+f[3];
            double h=(u<v ? u : v);
            if (h>radius) goto separated;
            if (h>value) { value=h; best=f; a=u; b=v; }
        }

        /* Over a ridge the nearest support is a positive combination of
           two face normals. Either endpoint can limit the clearance. */
        if (value>0.) {
            for (int k=0;k<count;k++) {
                const double *f=mesh+2+4*k;
                double u=dot(vec(f),p)+f[3], v=dot(vec(f),q)+f[3];
                /* On a span-interior minimum the support is perpendicular
                   to its chord, giving the same offset at both ends. */
                if ((a-b)*(v-u)>0.) {
                    double h=fabs(v-u), t=fabs(a-b);
                    double left=h*a+t*u, right=h*b+t*v;
                    double r=left<right ? left : right;
                    Vec z=add(scale(vec(best),h),scale(vec(f),t));
                    if (r>0. && r*r>radius*radius*dot(z,z)) goto separated;
                }
                double w=a<b ? u : v;
                double c=dot(vec(best),vec(f));
                double ka=value-c*w, kb=w-c*value;
                if (ka<=0. || kb<=0.) continue;
                double s=ka*a+kb*u, t=ka*b+kb*v;
                double d=s<t ? s : t;
                Vec n=add(scale(vec(best),ka),scale(vec(f),kb));
                if (d>0. && d*d > radius*radius*dot(n,n)) goto separated;
            }
        }
        return 0;
        separated:;
    }
    return 1;
}


/* An excursion beyond the cheap radius bound only matters if neither
 * shared supporting planes nor a ridge separate the span. The two edges
 * owned by the narrow phase omit its one board mesh from this check. */
static inline int vertex_clear(const double *planes, int index, const double *q,
                               int id, int geometry) {
    int k=index%27, start=index-k;
    const double *course=planes+BOARD_STRIDE*(index/27);
    for (int j=k;j<=k+1;j++) {
        const double *x=q+7+3*(start+j);
        int skip=(start+j==id || start+j==id+1) && id/27==index/27 ? geometry : -1;
        Vec left=j>0 ? vec(x-3) : (Vec){0};
        Vec right=j<27 ? vec(x) : (Vec){0};
        if (!board_clear(course,j,left,right,skip)) return 0;
    }
    return 1;
}
