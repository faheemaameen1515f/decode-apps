/* S5_raster: antialiased fill and stroke of cubic paths. */

#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

#if defined(__GNUC__) && (defined(__x86_64__) || defined(__i386__))
#include <immintrin.h>
#define RASTER_X86 1
#else
#define RASTER_X86 0
#endif

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#define API __declspec(dllexport)
#else
#include <pthread.h>
#define API
#endif

#define POOL_MAX 64
#define OP_MOVE 0
#define OP_LINE 1
#define OP_CUBIC 2
#define OP_CLOSE 3
#define CAP_BUTT 0
#define CAP_ROUND 1
#define CAP_SQUARE 2
#define JOIN_MITER 0
#define JOIN_ROUND 1
#define JOIN_BEVEL 2
#define GRAD_NONE 0
#define GRAD_LINEAR 1
#define GRAD_RADIAL 2

typedef void (*row_fn)(void *ctx, int y0, int y1);
typedef struct { row_fn fn; void *ctx; int y0; int y1; } PoolSlice;

static struct {
#ifdef _WIN32
    CRITICAL_SECTION call_lock, lock;
    HANDLE wake[POOL_MAX], done, workers[POOL_MAX];
#else
    pthread_mutex_t call_lock, lock;
    pthread_cond_t wake, done;
    pthread_t workers[POOL_MAX];
#endif
    int nworkers, generation, finished, job_extra, stop;
    PoolSlice slices[POOL_MAX];
} g_pool;

static volatile int g_force_scalar = 0;

#ifdef _WIN32
static INIT_ONCE g_pool_once = INIT_ONCE_STATIC_INIT;
static BOOL CALLBACK pool_once_cb(PINIT_ONCE a, PVOID b, PVOID *c)
{
    (void)a; (void)b; (void)c;
    InitializeCriticalSection(&g_pool.call_lock);
    InitializeCriticalSection(&g_pool.lock);
    g_pool.done = CreateEvent(NULL, TRUE, FALSE, NULL);
    return TRUE;
}
static void pool_init(void) { InitOnceExecuteOnce(&g_pool_once, pool_once_cb, NULL, NULL); }
static DWORD WINAPI pool_worker(LPVOID p)
#else
static pthread_once_t g_pool_once = PTHREAD_ONCE_INIT;
static void pool_init_once(void)
{
    pthread_mutex_init(&g_pool.call_lock, NULL);
    pthread_mutex_init(&g_pool.lock, NULL);
    pthread_cond_init(&g_pool.wake, NULL);
    pthread_cond_init(&g_pool.done, NULL);
}
static void pool_init(void) { pthread_once(&g_pool_once, pool_init_once); }
static void *pool_worker(void *p)
#endif
{
    int id = (int)(intptr_t)p, seen = 0;
    for (;;) {
        PoolSlice slice; int gen;
#ifdef _WIN32
        WaitForSingleObject(g_pool.wake[id], INFINITE);
        EnterCriticalSection(&g_pool.lock);
#else
        pthread_mutex_lock(&g_pool.lock);
        while (!g_pool.stop && g_pool.generation == seen) pthread_cond_wait(&g_pool.wake, &g_pool.lock);
#endif
        gen = g_pool.generation;
        if (id < g_pool.job_extra && gen != seen) {
            slice = g_pool.slices[id];
#ifdef _WIN32
            LeaveCriticalSection(&g_pool.lock);
#else
            pthread_mutex_unlock(&g_pool.lock);
#endif
            slice.fn(slice.ctx, slice.y0, slice.y1);
#ifdef _WIN32
            EnterCriticalSection(&g_pool.lock);
#else
            pthread_mutex_lock(&g_pool.lock);
#endif
            g_pool.finished++;
            if (g_pool.finished >= g_pool.job_extra) {
#ifdef _WIN32
                SetEvent(g_pool.done);
#else
                pthread_cond_signal(&g_pool.done);
#endif
            }
            seen = gen;
        }
#ifdef _WIN32
        LeaveCriticalSection(&g_pool.lock);
#else
        pthread_mutex_unlock(&g_pool.lock);
#endif
    }
}

static void pool_ensure(int extra)
{
    int i;
    if (extra > POOL_MAX - 1) extra = POOL_MAX - 1;
    for (i = g_pool.nworkers; i < extra; i++) {
#ifdef _WIN32
        g_pool.wake[i] = CreateEvent(NULL, FALSE, FALSE, NULL);
        g_pool.workers[i] = CreateThread(NULL, 0, pool_worker, (LPVOID)(intptr_t)i, 0, NULL);
#else
        pthread_create(&g_pool.workers[i], NULL, pool_worker, (void *)(intptr_t)i);
#endif
    }
    if (extra > g_pool.nworkers) g_pool.nworkers = extra;
}

static void parallel_rows(int h, int threads, row_fn fn, void *ctx)
{
    int n, i, extra;
    if (h <= 0) return;
    if (threads < 1) threads = 1;
    if (threads > h) threads = h;
    if (threads > POOL_MAX) threads = POOL_MAX;
    if (threads == 1 || h < 32) { fn(ctx, 0, h); return; }
    pool_init();
#ifdef _WIN32
    EnterCriticalSection(&g_pool.call_lock);
    pool_ensure(threads - 1);
    EnterCriticalSection(&g_pool.lock);
    ResetEvent(g_pool.done);
#else
    pthread_mutex_lock(&g_pool.call_lock);
    pool_ensure(threads - 1);
    pthread_mutex_lock(&g_pool.lock);
#endif
    n = threads; extra = n - 1;
    for (i = 0; i < extra; i++) {
        g_pool.slices[i].fn = fn; g_pool.slices[i].ctx = ctx;
        g_pool.slices[i].y0 = (h * i) / n; g_pool.slices[i].y1 = (h * (i + 1)) / n;
    }
    g_pool.finished = 0; g_pool.job_extra = extra; g_pool.generation++;
#ifdef _WIN32
    for (i = 0; i < extra; i++) SetEvent(g_pool.wake[i]);
    LeaveCriticalSection(&g_pool.lock);
#else
    pthread_cond_broadcast(&g_pool.wake);
    pthread_mutex_unlock(&g_pool.lock);
#endif
    fn(ctx, (h * extra) / n, h);
#ifdef _WIN32
    WaitForSingleObject(g_pool.done, INFINITE);
    LeaveCriticalSection(&g_pool.call_lock);
#else
    pthread_mutex_lock(&g_pool.lock);
    while (g_pool.finished < extra) pthread_cond_wait(&g_pool.done, &g_pool.lock);
    pthread_mutex_unlock(&g_pool.lock);
    pthread_mutex_unlock(&g_pool.call_lock);
#endif
}

static int cpu_has_avx2(void)
{
#if RASTER_X86
    return __builtin_cpu_supports("avx2") && __builtin_cpu_supports("fma");
#else
    return 0;
#endif
}
static int use_avx2(void) { return !g_force_scalar && cpu_has_avx2(); }
API int raster_have_avx2(void) { return cpu_has_avx2(); }
API void raster_force_scalar(int on) { g_force_scalar = on ? 1 : 0; }

static float clampf(float x, float a, float b)
{
    if (x < a) return a;
    if (x > b) return b;
    return x;
}

typedef struct { float x, y; } Pt;
typedef struct { float x0, y0, x1, y1; int wind; } Edge;
typedef struct { Pt *p; int n, cap; int closed; } Contour;
typedef struct { Contour *c; int n, cap; } Path;

static int contour_push(Contour *c, float x, float y)
{
    if (c->n > 0 && fabsf(c->p[c->n - 1].x - x) < 1e-7f && fabsf(c->p[c->n - 1].y - y) < 1e-7f) return 0;
    if (c->n >= c->cap) {
        int nc = c->cap ? c->cap * 2 : 16;
        if (c->cap > 1000000) return -1;
        Pt *np = (Pt *)realloc(c->p, (size_t)nc * sizeof(Pt));
        if (!np) return -1;
        c->p = np; c->cap = nc;
    }
    c->p[c->n].x = x; c->p[c->n].y = y; c->n++;
    return 0;
}

static int path_new_contour(Path *p)
{
    if (p->n >= p->cap) {
        int nc = p->cap ? p->cap * 2 : 8;
        Contour *ncnt = (Contour *)realloc(p->c, (size_t)nc * sizeof(Contour));
        if (!ncnt) return -1;
        p->c = ncnt; p->cap = nc;
    }
    memset(&p->c[p->n], 0, sizeof(Contour));
    p->n++;
    return 0;
}

static void path_free(Path *p)
{
    int i;
    for (i = 0; i < p->n; i++) free(p->c[i].p);
    free(p->c);
    memset(p, 0, sizeof(*p));
}

static float dist_point_line(float px, float py, float x0, float y0, float x1, float y1)
{
    float dx = x1 - x0, dy = y1 - y0;
    float l2 = dx * dx + dy * dy;
    float t, qx, qy;
    if (l2 < 1e-12f) {
        dx = px - x0; dy = py - y0;
        return sqrtf(dx * dx + dy * dy);
    }
    t = ((px - x0) * dx + (py - y0) * dy) / l2;
    qx = x0 + t * dx; qy = y0 + t * dy;
    dx = px - qx; dy = py - qy;
    return sqrtf(dx * dx + dy * dy);
}

static int flatten_cubic(Contour *c, float x0, float y0, float x1, float y1,
                         float x2, float y2, float x3, float y3, int depth)
{
    float d1 = dist_point_line(x1, y1, x0, y0, x3, y3);
    float d2 = dist_point_line(x2, y2, x0, y0, x3, y3);
    if (depth >= 12 || (d1 <= 0.15f && d2 <= 0.15f)) return contour_push(c, x3, y3);
    {
        float x01 = 0.5f * (x0 + x1), y01 = 0.5f * (y0 + y1);
        float x12 = 0.5f * (x1 + x2), y12 = 0.5f * (y1 + y2);
        float x23 = 0.5f * (x2 + x3), y23 = 0.5f * (y2 + y3);
        float x012 = 0.5f * (x01 + x12), y012 = 0.5f * (y01 + y12);
        float x123 = 0.5f * (x12 + x23), y123 = 0.5f * (y12 + y23);
        float xm = 0.5f * (x012 + x123), ym = 0.5f * (y012 + y123);
        if (flatten_cubic(c, x0, y0, x01, y01, x012, y012, xm, ym, depth + 1)) return -1;
        return flatten_cubic(c, xm, ym, x123, y123, x23, y23, x3, y3, depth + 1);
    }
}

static int build_path(Path *out, const int32_t *ops, int nops, const float *pts, int npts, int close_all)
{
    int i, pi = 0;
    float cx = 0, cy = 0, sx = 0, sy = 0;
    int have = 0;
    memset(out, 0, sizeof(*out));
    for (i = 0; i < nops; i++) {
        int op = ops[i];
        if (op == OP_MOVE) {
            if (pi + 2 > npts) return -1;
            if (path_new_contour(out)) return -1;
            cx = pts[pi++]; cy = pts[pi++];
            sx = cx; sy = cy; have = 1;
            if (contour_push(&out->c[out->n - 1], cx, cy)) return -1;
        } else if (op == OP_LINE) {
            if (!have || pi + 2 > npts) return -1;
            cx = pts[pi++]; cy = pts[pi++];
            if (contour_push(&out->c[out->n - 1], cx, cy)) return -1;
        } else if (op == OP_CUBIC) {
            float x1, y1, x2, y2, x3, y3;
            if (!have || pi + 6 > npts) return -1;
            x1 = pts[pi++]; y1 = pts[pi++];
            x2 = pts[pi++]; y2 = pts[pi++];
            x3 = pts[pi++]; y3 = pts[pi++];
            if (flatten_cubic(&out->c[out->n - 1], cx, cy, x1, y1, x2, y2, x3, y3, 0)) return -1;
            cx = x3; cy = y3;
        } else if (op == OP_CLOSE) {
            if (!have) return -1;
            if (contour_push(&out->c[out->n - 1], sx, sy)) return -1;
            out->c[out->n - 1].closed = 1;
            cx = sx; cy = sy;
        } else return -1;
    }
    if (close_all) {
        for (i = 0; i < out->n; i++) {
            Contour *c = &out->c[i];
            if (c->n >= 2 && (c->p[0].x != c->p[c->n - 1].x || c->p[0].y != c->p[c->n - 1].y)) {
                if (contour_push(c, c->p[0].x, c->p[0].y)) return -1;
            }
            c->closed = 1;
        }
    }
    return 0;
}

static int edges_from_path(const Path *p, Edge **out, int *nout)
{
    int i, j, n = 0, cap = 0;
    Edge *e = NULL;
    for (i = 0; i < p->n; i++) {
        const Contour *c = &p->c[i];
        for (j = 0; j + 1 < c->n; j++) {
            float x0 = c->p[j].x, y0 = c->p[j].y, x1 = c->p[j + 1].x, y1 = c->p[j + 1].y;
            int wind = 1;
            if (y0 == y1) wind = 0;
            else if (y0 > y1) { float t; t = x0; x0 = x1; x1 = t; t = y0; y0 = y1; y1 = t; wind = -1; }
            if (n >= cap) {
                int nc = cap ? cap * 2 : 64;
                Edge *ne = (Edge *)realloc(e, (size_t)nc * sizeof(Edge));
                if (!ne) { free(e); return -1; }
                e = ne; cap = nc;
            }
            e[n].x0 = x0; e[n].y0 = y0; e[n].x1 = x1; e[n].y1 = y1; e[n].wind = wind;
            n++;
        }
    }
    *out = e; *nout = n;
    return 0;
}

static float edge_x_at(const Edge *e, float y)
{
    float t = (y - e->y0) / (e->y1 - e->y0);
    return e->x0 + t * (e->x1 - e->x0);
}

/* Exact coverage of one pixel by integrating filled x-length over the pixel square. */
static float pixel_coverage(const Edge *edges, int nedges, int even_odd, int ix, int iy)
{
    float y0 = (float)iy, y1 = (float)(iy + 1);
    float xs[256];
    int ws[256];
    int n = 0, i, k;
    float acc = 0.0f;
    float ys[64];
    int ny = 0;
    ys[ny++] = y0;
    ys[ny++] = y1;
    for (i = 0; i < nedges; i++) {
        const Edge *e = &edges[i];
        if (e->wind == 0) continue;
        if (e->y1 <= y0 || e->y0 >= y1) continue;
        if (e->y0 > y0 && e->y0 < y1 && ny < 64) ys[ny++] = e->y0;
        if (e->y1 > y0 && e->y1 < y1 && ny < 64) ys[ny++] = e->y1;
    }
    for (i = 0; i < ny; i++) {
        for (k = i + 1; k < ny; k++) if (ys[k] < ys[i]) { float t = ys[i]; ys[i] = ys[k]; ys[k] = t; }
    }
    for (i = 0; i + 1 < ny; i++) {
        float ya = ys[i], yb = ys[i + 1], ym, dy;
        int m = 0, wind = 0;
        float cover_a, cover_b;
        if (yb - ya < 1e-8f) continue;
        ym = 0.5f * (ya + yb);
        dy = yb - ya;
        n = 0;
        for (k = 0; k < nedges; k++) {
            const Edge *e = &edges[k];
            if (e->wind != 0 && e->y0 <= ym && e->y1 > ym) {
                if (n < 256) { xs[n] = edge_x_at(e, ym); ws[n] = e->wind; n++; }
            }
        }
        for (k = 0; k < n; k++) {
            int j;
            for (j = k + 1; j < n; j++) if (xs[j] < xs[k]) {
                float tx = xs[k]; int tw = ws[k];
                xs[k] = xs[j]; ws[k] = ws[j];
                xs[j] = tx; ws[j] = tw;
            }
        }
        cover_a = 0.0f; cover_b = 0.0f;
        /* coverage at ya and yb by measuring filled length inside [ix, ix+1] */
        {
            int pass;
            for (pass = 0; pass < 2; pass++) {
                float y = pass ? yb - 1e-5f : ya + 1e-5f;
                float xin[256];
                int win[256];
                int nn = 0, t;
                float filled = 0.0f;
                int winding = 0, inside = 0;
                float cursor = (float)ix;
                for (t = 0; t < nedges; t++) {
                    const Edge *e = &edges[t];
                    if (e->wind != 0 && e->y0 <= y && e->y1 > y) {
                        if (nn < 256) { xin[nn] = edge_x_at(e, y); win[nn] = e->wind; nn++; }
                    }
                }
                for (t = 0; t < nn; t++) {
                    int j;
                    for (j = t + 1; j < nn; j++) if (xin[j] < xin[t]) {
                        float tx = xin[t]; int tw = win[t];
                        xin[t] = xin[j]; win[t] = win[j];
                        xin[j] = tx; win[j] = tw;
                    }
                }
                for (t = 0; t < nn; t++) {
                    float x = xin[t];
                    int was = inside;
                    if (even_odd) inside = !inside;
                    else { winding += win[t]; inside = winding != 0; }
                    if (was && !inside) {
                        float a = cursor, b = x;
                        if (a < (float)ix) a = (float)ix;
                        if (b > (float)(ix + 1)) b = (float)(ix + 1);
                        if (b > a) filled += b - a;
                    }
                    if (!was && inside) cursor = x;
                }
                if (inside) {
                    float a = cursor, b = (float)(ix + 1);
                    if (a < (float)ix) a = (float)ix;
                    if (b > a) filled += b - a;
                }
                if (pass == 0) cover_a = filled; else cover_b = filled;
                (void)m; (void)wind;
            }
        }
        acc += 0.5f * (cover_a + cover_b) * dy;
    }
    return clampf(acc, 0.0f, 1.0f);
}

static int winding_at(const Edge *edges, int nedges, int even_odd, float x, float y)
{
    int i, wind = 0, cross = 0;
    for (i = 0; i < nedges; i++) {
        const Edge *e = &edges[i];
        float xx;
        if (e->wind == 0 || !(e->y0 <= y && e->y1 > y)) continue;
        xx = edge_x_at(e, y);
        if (xx > x) {
            if (even_odd) cross++;
            else wind += e->wind;
        }
    }
    return even_odd ? (cross & 1) : (wind != 0);
}

static int pixel_hits_edge(const Edge *edges, int nedges, int ix, int iy)
{
    int i;
    float x0 = (float)ix, x1 = (float)(ix + 1), y0 = (float)iy, y1 = (float)(iy + 1);
    for (i = 0; i < nedges; i++) {
        const Edge *e = &edges[i];
        float minx, maxx, miny, maxy;
        minx = e->x0 < e->x1 ? e->x0 : e->x1;
        maxx = e->x0 > e->x1 ? e->x0 : e->x1;
        miny = e->y0 < e->y1 ? e->y0 : e->y1;
        maxy = e->y0 > e->y1 ? e->y0 : e->y1;
        if (maxy <= y0 || miny >= y1) continue;
        if (maxx < x0 || minx > x1) continue;
        if (maxy < y0 || miny > y1) continue;
        return 1;
    }
    return 0;
}

typedef struct {
    float *cov;
    const Edge *edges;
    int nedges, even_odd, w, h;
    int x0, y0, x1, y1;
} CoverCtx;

static int row_edges(const Edge *edges, int nedges, int iy, Edge *out, int cap)
{
    int i, n = 0;
    float y0 = (float)iy, y1 = (float)(iy + 1);
    for (i = 0; i < nedges; i++) {
        {
            float ey0 = edges[i].y0 < edges[i].y1 ? edges[i].y0 : edges[i].y1;
            float ey1 = edges[i].y0 > edges[i].y1 ? edges[i].y0 : edges[i].y1;
            if (ey1 <= y0 || ey0 >= y1) continue;
        }
        if (n < cap) out[n++] = edges[i];
    }
    return n;
}

static void cover_rows(void *v, int y0, int y1);
static void cover_rows_bbox(void *v, int y0, int y1);
static void comp_rows(void *v, int y0, int y1);
static void comp_rows_avx2(void *v, int y0, int y1);
static void comp_rows_bbox(void *v, int y0, int y1);
static void comp_rows_bbox_avx2(void *v, int y0, int y1);

static void cover_rows(void *v, int y0, int y1)
{
    CoverCtx *c = (CoverCtx *)v;
    int y, x;
    Edge local[512];
    if (y0 < c->y0) y0 = c->y0;
    if (y1 > c->y1) y1 = c->y1;
    for (y = y0; y < y1; y++) {
        int nloc = row_edges(c->edges, c->nedges, y, local, 512);
        for (x = c->x0; x < c->x1; x++) {
            float cov;
            if (pixel_hits_edge(local, nloc, x, y)) cov = pixel_coverage(local, nloc, c->even_odd, x, y);
            else cov = winding_at(c->edges, c->nedges, c->even_odd, (float)x + 0.5f, (float)y + 0.5f) ? 1.0f : 0.0f;
            c->cov[(y - c->y0) * (c->x1 - c->x0) + (x - c->x0)] = cov;
        }
    }
}

static void feather_cov(float *cov, int w, int h, float radius)
{
    int r, x, y, k;
    float *tmp;
    if (radius <= 0.0f) return;
    r = (int)ceilf(radius);
    if (r < 1) r = 1;
    tmp = (float *)malloc((size_t)w * (size_t)h * sizeof(float));
    if (!tmp) return;
    for (y = 0; y < h; y++) {
        for (x = 0; x < w; x++) {
            float s = 0.0f, wsum = 0.0f;
            for (k = -r; k <= r; k++) {
                int xx = x + k;
                float wt = 1.0f - fabsf((float)k) / (radius + 1.0f);
                if (wt < 0.0f) wt = 0.0f;
                if (xx < 0) xx = 0;
                if (xx >= w) xx = w - 1;
                s += cov[y * w + xx] * wt;
                wsum += wt;
            }
            tmp[y * w + x] = s / wsum;
        }
    }
    for (y = 0; y < h; y++) {
        for (x = 0; x < w; x++) {
            float s = 0.0f, wsum = 0.0f;
            for (k = -r; k <= r; k++) {
                int yy = y + k;
                float wt = 1.0f - fabsf((float)k) / (radius + 1.0f);
                if (wt < 0.0f) wt = 0.0f;
                if (yy < 0) yy = 0;
                if (yy >= h) yy = h - 1;
                s += tmp[yy * w + x] * wt;
                wsum += wt;
            }
            cov[y * w + x] = s / wsum;
        }
    }
    free(tmp);
}

static void sample_grad(int type, const float *g, float x, float y, float *rgba)
{
    float t;
    int i;
    if (type == GRAD_LINEAR) {
        float dx = g[2] - g[0], dy = g[3] - g[1];
        float l2 = dx * dx + dy * dy;
        t = (l2 > 1e-12f) ? ((x - g[0]) * dx + (y - g[1]) * dy) / l2 : 0.0f;
    } else {
        float dx = x - g[0], dy = y - g[1];
        float r = g[2] > 1e-8f ? g[2] : 1e-8f;
        t = sqrtf(dx * dx + dy * dy) / r;
    }
    t = clampf(t, 0.0f, 1.0f);
    for (i = 0; i < 4; i++) rgba[i] = g[4 + i] + (g[8 + i] - g[4 + i]) * t;
}

typedef struct {
    float *dst;
    const float *cov;
    int ds, w, h;
    int cx0, cy0, cx1, cy1;
    int bx0, by0, bx1, by1;
    float color[4];
    int grad_type;
    const float *grad;
} CompCtx;

static void composite_pixel(CompCtx *c, int x, int y)
{
    float cov;
    if (x < c->bx0 || y < c->by0 || x >= c->bx1 || y >= c->by1) return;
    cov = c->cov[(y - c->by0) * (c->bx1 - c->bx0) + (x - c->bx0)];
    float src[4], a, ia;
    float *d;
    int i;
    if (cov <= 0.0f) return;
    if (x < c->cx0 || y < c->cy0 || x >= c->cx1 || y >= c->cy1) return;
    if (c->grad_type == GRAD_NONE) {
        src[0] = c->color[0]; src[1] = c->color[1]; src[2] = c->color[2]; src[3] = c->color[3];
    } else sample_grad(c->grad_type, c->grad, (float)x + 0.5f, (float)y + 0.5f, src);
    src[0] *= src[3]; src[1] *= src[3]; src[2] *= src[3];
    a = src[3] * cov;
    d = c->dst + (size_t)y * (size_t)c->ds + x * 4;
    for (i = 0; i < 4; i++) {
        if (!isfinite(d[i])) d[i] = 0.0f;
    }
    ia = 1.0f - a;
    for (i = 0; i < 3; i++) d[i] = src[i] * cov + d[i] * ia;
    d[3] = a + d[3] * ia;
}

static void comp_rows(void *v, int y0, int y1)
{
    CompCtx *c = (CompCtx *)v;
    int y, x;
    if (y0 < c->by0) y0 = c->by0;
    if (y1 > c->by1) y1 = c->by1;
    for (y = y0; y < y1; y++) for (x = c->bx0; x < c->bx1; x++) composite_pixel(c, x, y);
}

#if RASTER_X86
__attribute__((target("avx2,fma")))
static void comp_rows_avx2(void *v, int y0, int y1)
{
    CompCtx *c = (CompCtx *)v;
    int y, x;
    if (y0 < c->by0) y0 = c->by0;
    if (y1 > c->by1) y1 = c->by1;
    for (y = y0; y < y1; y++) {
        for (x = c->bx0; x < c->bx1; x++) composite_pixel(c, x, y);
    }
}
#else
static void comp_rows_avx2(void *v, int y0, int y1) { comp_rows(v, y0, y1); }
#endif

static int raster_cover_and_paint(float *dst, int ds, int w, int h, Path *path, int even_odd,
                                  const float *color, int clip_x, int clip_y, int clip_w, int clip_h,
                                  float feather, int grad_type, const float *grad, int threads)
{
    Edge *edges = NULL;
    int nedges = 0, i;
    float *cov;
    CoverCtx cc;
    CompCtx pc;
    float minx = 1e9f, miny = 1e9f, maxx = -1e9f, maxy = -1e9f;
    int x0, y0, x1, y1;
    if (edges_from_path(path, &edges, &nedges)) return -4;
    cov = NULL;
    for (i = 0; i < path->n; i++) {
        int j;
        for (j = 0; j < path->c[i].n; j++) {
            float x = path->c[i].p[j].x, y = path->c[i].p[j].y;
            if (x < minx) minx = x; if (y < miny) miny = y;
            if (x > maxx) maxx = x; if (y > maxy) maxy = y;
        }
    }
    if (feather > 0.0f) {
        minx -= feather + 1.0f; miny -= feather + 1.0f;
        maxx += feather + 1.0f; maxy += feather + 1.0f;
    }
    x0 = (int)floorf(minx); y0 = (int)floorf(miny);
    x1 = (int)ceilf(maxx); y1 = (int)ceilf(maxy);
    if (x0 < 0) x0 = 0; if (y0 < 0) y0 = 0;
    if (x1 > w) x1 = w; if (y1 > h) y1 = h;
    if (x1 > x0 && y1 > y0) {
        cov = (float *)calloc((size_t)(x1 - x0) * (size_t)(y1 - y0), sizeof(float));
        if (!cov) { free(edges); return -4; }
    }
    cc.cov = cov; cc.edges = edges; cc.nedges = nedges; cc.even_odd = even_odd;
    cc.w = w; cc.h = h; cc.x0 = x0; cc.y0 = y0; cc.x1 = x1; cc.y1 = y1;
    if (nedges > 0 && cov) parallel_rows(y1 - y0, threads, cover_rows_bbox, &cc);
    if (cov && feather > 0.0f) feather_cov(cov, x1 - x0, y1 - y0, feather);
    pc.dst = dst; pc.cov = cov; pc.ds = ds; pc.w = w; pc.h = h;
    pc.cx0 = clip_x; pc.cy0 = clip_y; pc.cx1 = clip_x + clip_w; pc.cy1 = clip_y + clip_h;
    pc.bx0 = x0; pc.by0 = y0; pc.bx1 = x1; pc.by1 = y1;
    pc.color[0] = color[0]; pc.color[1] = color[1]; pc.color[2] = color[2]; pc.color[3] = color[3];
    pc.grad_type = grad_type; pc.grad = grad;
    if (cov) {
        if (use_avx2()) parallel_rows(y1 - y0, threads, comp_rows_bbox_avx2, &pc);
        else parallel_rows(y1 - y0, threads, comp_rows_bbox, &pc);
    }
    free(cov); free(edges);
    return 0;
}

static void cover_rows_bbox(void *v, int y0, int y1)
{
    CoverCtx *c = (CoverCtx *)v;
    cover_rows(v, c->y0 + y0, c->y0 + y1);
}

static void comp_rows_bbox(void *v, int y0, int y1)
{
    CompCtx *c = (CompCtx *)v;
    comp_rows(v, c->by0 + y0, c->by0 + y1);
}

static void comp_rows_bbox_avx2(void *v, int y0, int y1)
{
    CompCtx *c = (CompCtx *)v;
    comp_rows_avx2(v, c->by0 + y0, c->by0 + y1);
}

API int raster_fill(float *dst, int ds, int w, int h,
                    const int32_t *ops, int nops, const float *pts, int npts,
                    const float *color, int even_odd,
                    int clip_x, int clip_y, int clip_w, int clip_h,
                    float feather, int grad_type, const float *grad, int threads)
{
    Path path;
    int rc;
    if (!dst || !ops || !pts || !color) return -2;
    if (w < 1 || h < 1 || ds < w * 4 || nops < 0 || npts < 0 || threads < 1) return -1;
    if (clip_w < 0 || clip_h < 0) return -1;
    if (build_path(&path, ops, nops, pts, npts, 1)) { path_free(&path); return -3; }
    rc = raster_cover_and_paint(dst, ds, w, h, &path, even_odd, color, clip_x, clip_y, clip_w, clip_h,
                                feather, grad_type, grad, threads);
    path_free(&path);
    return rc;
}

/* ---- stroke outline ---- */

static void norm_seg(float x0, float y0, float x1, float y1, float hw, float *nx, float *ny)
{
    float dx = x1 - x0, dy = y1 - y0;
    float l = sqrtf(dx * dx + dy * dy);
    if (l < 1e-8f) { *nx = 0; *ny = 0; return; }
    *nx = -dy / l * hw; *ny = dx / l * hw;
}

static int add_arc(Contour *c, float cx, float cy, float ax, float ay, float bx, float by, float hw,
                  float ox, float oy, int prefer_out)
{
    float a0 = atan2f(ay - cy, ax - cx);
    float a1 = atan2f(by - cy, bx - cx);
    float da = a1 - a0;
    float amid, mx, my;
    int n, i;
    while (da <= -3.14159265f) da += 6.2831853f;
    while (da > 3.14159265f) da -= 6.2831853f;
    if (prefer_out) {
        amid = a0 + 0.5f * da;
        mx = cosf(amid); my = sinf(amid);
        if (mx * ox + my * oy < 0.0f) {
            if (da > 0.0f) da -= 6.2831853f;
            else da += 6.2831853f;
        }
    }
    n = (int)ceilf(fabsf(da) / 0.3f);
    if (n < 2) n = 2;
    if (n > 64) n = 64;
    for (i = 1; i <= n; i++) {
        float t = (float)i / (float)n;
        float a = a0 + da * t;
        if (contour_push(c, cx + cosf(a) * hw, cy + sinf(a) * hw)) return -1;
    }
    return 0;
}

static int stroke_contour(const Contour *in, float width, int cap, int join, float miter_limit,
                          const float *dashes, int ndash, float dash_offset, Path *out)
{
    float hw = width * 0.5f;
    int n = in->n, i, closed = in->closed;
    Pt *pts;
    int np;
    if (n < 2 || hw <= 0.0f) return 0;
    pts = in->p; np = n;
    if (closed && np >= 2 && pts[0].x == pts[np - 1].x && pts[0].y == pts[np - 1].y) np--;
    if (np < 2) return 0;

    /* dash split */
    if (ndash > 0) {
        float total = 0, pos, acc;
        int di, on;
        float *len = (float *)malloc((size_t)np * sizeof(float));
        if (!len) return -1;
        for (i = 0; i < np - (closed ? 0 : 1); i++) {
            int j = (i + 1) % np;
            float dx = pts[j].x - pts[i].x, dy = pts[j].y - pts[i].y;
            len[i] = sqrtf(dx * dx + dy * dy);
            total += len[i];
        }
        if (closed) {
            float dx = pts[0].x - pts[np - 1].x, dy = pts[0].y - pts[np - 1].y;
            len[np - 1] = sqrtf(dx * dx + dy * dy);
            total += len[np - 1];
        }
        pos = dash_offset;
        while (pos < 0) pos += total > 0 ? total : 1;
        di = 0; acc = 0;
        while (acc + dashes[di] < pos && ndash > 0) {
            acc += dashes[di];
            di = (di + 1) % ndash;
            if (di == 0 && acc <= 0) break;
        }
        on = (di % 2) == 0;
        {
            float remain = dashes[di] - (pos - acc);
            float walked = 0;
            Contour piece;
            memset(&piece, 0, sizeof(piece));
            i = 0;
            {
                float x = pts[0].x, y = pts[0].y;
                int segs = closed ? np : np - 1;
                int s;
                if (on) contour_push(&piece, x, y);
                for (s = 0; s < segs; s++) {
                    int j = (s + 1) % np;
                    float sl = closed ? len[s] : len[s];
                    float dx = pts[j].x - pts[s].x, dy = pts[j].y - pts[s].y;
                    float used = 0;
                    if (!closed) sl = len[s];
                    while (used < sl - 1e-8f) {
                        float step = remain;
                        float t0, t1, x1, y1;
                        if (step > sl - used) step = sl - used;
                        if (step <= 1e-8f) break;
                        t0 = used / sl; t1 = (used + step) / sl;
                        x1 = pts[s].x + dx * t1; y1 = pts[s].y + dy * t1;
                        if (on) {
                            if (piece.n == 0) contour_push(&piece, pts[s].x + dx * t0, pts[s].y + dy * t0);
                            contour_push(&piece, x1, y1);
                        }
                        used += step; remain -= step; walked += step;
                        if (remain <= 1e-6f) {
                            if (on && piece.n >= 2) {
                                piece.closed = 0;
                                if (stroke_contour(&piece, width, cap, join, miter_limit, NULL, 0, 0, out)) {
                                    free(piece.p); free(len); return -1;
                                }
                            }
                            free(piece.p); memset(&piece, 0, sizeof(piece));
                            di = (di + 1) % ndash;
                            remain = dashes[di] > 1e-6f ? dashes[di] : 1e-6f;
                            on = !on;
                        }
                    }
                }
                if (on && piece.n >= 2) {
                    piece.closed = 0;
                    if (stroke_contour(&piece, width, cap, join, miter_limit, NULL, 0, 0, out)) {
                        free(piece.p); free(len); return -1;
                    }
                }
                free(piece.p);
            }
        }
        free(len);
        return 0;
    }

    /* build left and right offsets */
    {
        Contour left, right;
        memset(&left, 0, sizeof(left));
        memset(&right, 0, sizeof(right));
        for (i = 0; i < np; i++) {
            int i0 = (i - 1 + np) % np;
            int i1 = i;
            int i2 = (i + 1) % np;
            float nx0, ny0, nx1, ny1;
            if (!closed && i == 0) {
                norm_seg(pts[0].x, pts[0].y, pts[1].x, pts[1].y, hw, &nx1, &ny1);
                contour_push(&left, pts[0].x + nx1, pts[0].y + ny1);
                contour_push(&right, pts[0].x - nx1, pts[0].y - ny1);
                continue;
            }
            if (!closed && i == np - 1) {
                norm_seg(pts[np - 2].x, pts[np - 2].y, pts[np - 1].x, pts[np - 1].y, hw, &nx0, &ny0);
                contour_push(&left, pts[i].x + nx0, pts[i].y + ny0);
                contour_push(&right, pts[i].x - nx0, pts[i].y - ny0);
                continue;
            }
            norm_seg(pts[i0].x, pts[i0].y, pts[i1].x, pts[i1].y, hw, &nx0, &ny0);
            norm_seg(pts[i1].x, pts[i1].y, pts[i2].x, pts[i2].y, hw, &nx1, &ny1);
            if (join == JOIN_ROUND) {
                contour_push(&left, pts[i].x + nx0, pts[i].y + ny0);
                add_arc(&left, pts[i].x, pts[i].y, pts[i].x + nx0, pts[i].y + ny0, pts[i].x + nx1, pts[i].y + ny1, hw, 0, 0, 0);
                contour_push(&right, pts[i].x - nx0, pts[i].y - ny0);
                add_arc(&right, pts[i].x, pts[i].y, pts[i].x - nx0, pts[i].y - ny0, pts[i].x - nx1, pts[i].y - ny1, hw, 0, 0, 0);
            } else {
                float lx = nx0 + nx1, ly = ny0 + ny1;
                float ll = sqrtf(lx * lx + ly * ly);
                float mx, my, mlen;
                if (ll < 1e-6f) { lx = nx1; ly = ny1; ll = hw; }
                mx = lx / ll * hw; my = ly / ll * hw;
                mlen = sqrtf(mx * mx + my * my);
                if (join == JOIN_MITER && mlen <= miter_limit * hw + 1e-5f) {
                    /* miter point is intersection of offset lines */
                    float xA = pts[i0].x + nx0, yA = pts[i0].y + ny0;
                    float xB = pts[i1].x + nx0, yB = pts[i1].y + ny0;
                    float xC = pts[i1].x + nx1, yC = pts[i1].y + ny1;
                    float xD = pts[i2].x + nx1, yD = pts[i2].y + ny1;
                    float den = (xA - xB) * (yC - yD) - (yA - yB) * (xC - xD);
                    if (fabsf(den) > 1e-8f) {
                        float t = ((xA - xC) * (yC - yD) - (yA - yC) * (xC - xD)) / den;
                        float ix = xA + t * (xB - xA), iy = yA + t * (yB - yA);
                        float ddx = ix - pts[i].x, ddy = iy - pts[i].y;
                        if (sqrtf(ddx * ddx + ddy * ddy) <= miter_limit * hw + 1e-4f) {
                            contour_push(&left, ix, iy);
                        } else {
                            contour_push(&left, pts[i].x + nx0, pts[i].y + ny0);
                            contour_push(&left, pts[i].x + nx1, pts[i].y + ny1);
                        }
                    } else {
                        contour_push(&left, pts[i].x + nx0, pts[i].y + ny0);
                        contour_push(&left, pts[i].x + nx1, pts[i].y + ny1);
                    }
                    xA = pts[i0].x - nx0; yA = pts[i0].y - ny0;
                    xB = pts[i1].x - nx0; yB = pts[i1].y - ny0;
                    xC = pts[i1].x - nx1; yC = pts[i1].y - ny1;
                    xD = pts[i2].x - nx1; yD = pts[i2].y - ny1;
                    den = (xA - xB) * (yC - yD) - (yA - yB) * (xC - xD);
                    if (fabsf(den) > 1e-8f) {
                        float t = ((xA - xC) * (yC - yD) - (yA - yC) * (xC - xD)) / den;
                        float ix = xA + t * (xB - xA), iy = yA + t * (yB - yA);
                        float ddx = ix - pts[i].x, ddy = iy - pts[i].y;
                        if (sqrtf(ddx * ddx + ddy * ddy) <= miter_limit * hw + 1e-4f) {
                            contour_push(&right, ix, iy);
                        } else {
                            contour_push(&right, pts[i].x - nx0, pts[i].y - ny0);
                            contour_push(&right, pts[i].x - nx1, pts[i].y - ny1);
                        }
                    } else {
                        contour_push(&right, pts[i].x - nx0, pts[i].y - ny0);
                        contour_push(&right, pts[i].x - nx1, pts[i].y - ny1);
                    }
                } else {
                    contour_push(&left, pts[i].x + nx0, pts[i].y + ny0);
                    contour_push(&left, pts[i].x + nx1, pts[i].y + ny1);
                    contour_push(&right, pts[i].x - nx0, pts[i].y - ny0);
                    contour_push(&right, pts[i].x - nx1, pts[i].y - ny1);
                }
            }
        }
        if (path_new_contour(out)) { free(left.p); free(right.p); return -1; }
        {
            Contour *dst = &out->c[out->n - 1];
            int k;
            if (!closed) {
                float x0 = pts[0].x, y0 = pts[0].y, x1 = pts[np - 1].x, y1 = pts[np - 1].y;
                float nx, ny, tx, ty, l;
                for (k = 0; k < left.n; k++) contour_push(dst, left.p[k].x, left.p[k].y);
                /* end cap */
                norm_seg(pts[np - 2].x, pts[np - 2].y, x1, y1, hw, &nx, &ny);
                l = sqrtf((x1 - pts[np - 2].x) * (x1 - pts[np - 2].x) + (y1 - pts[np - 2].y) * (y1 - pts[np - 2].y));
                tx = (l > 1e-8f) ? (x1 - pts[np - 2].x) / l * hw : 0;
                ty = (l > 1e-8f) ? (y1 - pts[np - 2].y) / l * hw : 0;
                if (cap == CAP_SQUARE) {
                    contour_push(dst, x1 + nx + tx, y1 + ny + ty);
                    contour_push(dst, x1 - nx + tx, y1 - ny + ty);
                } else if (cap == CAP_ROUND) {
                    add_arc(dst, x1, y1, x1 + nx, y1 + ny, x1 - nx, y1 - ny, hw, tx, ty, 1);
                }
                for (k = right.n - 1; k >= 0; k--) contour_push(dst, right.p[k].x, right.p[k].y);
                norm_seg(x0, y0, pts[1].x, pts[1].y, hw, &nx, &ny);
                l = sqrtf((pts[1].x - x0) * (pts[1].x - x0) + (pts[1].y - y0) * (pts[1].y - y0));
                tx = (l > 1e-8f) ? (pts[1].x - x0) / l * hw : 0;
                ty = (l > 1e-8f) ? (pts[1].y - y0) / l * hw : 0;
                if (cap == CAP_SQUARE) {
                    contour_push(dst, x0 - nx - tx, y0 - ny - ty);
                    contour_push(dst, x0 + nx - tx, y0 + ny - ty);
                } else if (cap == CAP_ROUND) {
                    add_arc(dst, x0, y0, x0 - nx, y0 - ny, x0 + nx, y0 + ny, hw, -tx, -ty, 1);
                }
                contour_push(dst, dst->p[0].x, dst->p[0].y);
                dst->closed = 1;
            } else {
                /* closed: outer left, inner right reversed as a hole via two contours */
                for (k = 0; k < left.n; k++) contour_push(dst, left.p[k].x, left.p[k].y);
                contour_push(dst, left.p[0].x, left.p[0].y);
                dst->closed = 1;
                if (path_new_contour(out)) { free(left.p); free(right.p); return -1; }
                dst = &out->c[out->n - 1];
                for (k = right.n - 1; k >= 0; k--) contour_push(dst, right.p[k].x, right.p[k].y);
                contour_push(dst, right.p[right.n - 1].x, right.p[right.n - 1].y);
                dst->closed = 1;
            }
        }
        free(left.p); free(right.p);
    }
    return 0;
}

API int raster_stroke(float *dst, int ds, int w, int h,
                      const int32_t *ops, int nops, const float *pts, int npts,
                      const float *color, float width, int cap, int join, float miter_limit,
                      const float *dashes, int ndash, float dash_offset,
                      int clip_x, int clip_y, int clip_w, int clip_h,
                      float feather, int grad_type, const float *grad, int threads)
{
    Path path, outline;
    int i, rc;
    if (!dst || !ops || !pts || !color) return -2;
    if (w < 1 || h < 1 || ds < w * 4 || nops < 0 || npts < 0 || threads < 1 || width < 0) return -1;
    if (build_path(&path, ops, nops, pts, npts, 0)) { path_free(&path); return -3; }
    memset(&outline, 0, sizeof(outline));
    for (i = 0; i < path.n; i++) {
        if (stroke_contour(&path.c[i], width, cap, join, miter_limit, dashes, ndash, dash_offset, &outline)) {
            path_free(&path); path_free(&outline); return -4;
        }
    }
    rc = raster_cover_and_paint(dst, ds, w, h, &outline, 0, color, clip_x, clip_y, clip_w, clip_h,
                                feather, grad_type, grad, threads);
    path_free(&path); path_free(&outline);
    return rc;
}
