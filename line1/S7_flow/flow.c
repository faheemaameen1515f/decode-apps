/* S7_flow: pyramid Lucas-Kanade flow, warp, in-between, block score. */

#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

#if defined(__GNUC__) && (defined(__x86_64__) || defined(__i386__))
#include <immintrin.h>
#define FLOW_X86 1
#else
#define FLOW_X86 0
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
    if (threads == 1 || h < 16) { fn(ctx, 0, h); return; }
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
#if FLOW_X86
    return __builtin_cpu_supports("avx2") && __builtin_cpu_supports("fma");
#else
    return 0;
#endif
}
static int use_avx2(void) { return !g_force_scalar && cpu_has_avx2(); }
API int flow_have_avx2(void) { return cpu_has_avx2(); }
API void flow_force_scalar(int on) { g_force_scalar = on ? 1 : 0; }

static float clampf(float x, float a, float b)
{
    if (x < a) return a;
    if (x > b) return b;
    return x;
}

static float luma_at(const float *img, int ss, int x, int y)
{
    const float *p = img + (size_t)y * (size_t)ss + x * 4;
    float a = p[3];
    float r = p[0], g = p[1], b = p[2];
    if (a > 1e-8f) { r /= a; g /= a; b /= a; }
    return 0.2126f * r + 0.7152f * g + 0.0722f * b;
}

static void to_luma(const float *img, int ss, int w, int h, float *out)
{
    int x, y;
    for (y = 0; y < h; y++) {
        const float *row = img + (size_t)y * (size_t)ss;
        float *dst = out + y * w;
        for (x = 0; x < w; x++) {
            const float *p = row + x * 4;
            float a = p[3];
            float r = p[0], g = p[1], b = p[2];
            if (a > 1e-8f) { r /= a; g /= a; b /= a; }
            dst[x] = 0.2126f * r + 0.7152f * g + 0.0722f * b;
        }
    }
}

static void downsample(const float *src, int w, int h, float *dst, int *ow, int *oh)
{
    int nw = w / 2, nh = h / 2, x, y;
    if (nw < 1) nw = 1;
    if (nh < 1) nh = 1;
    for (y = 0; y < nh; y++) {
        for (x = 0; x < nw; x++) {
            int x0 = x * 2, y0 = y * 2;
            int x1 = x0 + 1 < w ? x0 + 1 : x0;
            int y1 = y0 + 1 < h ? y0 + 1 : y0;
            dst[y * nw + x] = 0.25f * (src[y0 * w + x0] + src[y0 * w + x1] + src[y1 * w + x0] + src[y1 * w + x1]);
        }
    }
    *ow = nw; *oh = nh;
}

static float sample_luma(const float *im, int w, int h, float x, float y)
{
    int x0, y0, x1, y1;
    float fx, fy, a, b;
    if (x >= 0.0f && y >= 0.0f && x < (float)(w - 1) && y < (float)(h - 1)) {
        x0 = (int)x; y0 = (int)y;
        fx = x - (float)x0; fy = y - (float)y0;
        a = im[y0 * w + x0] + fx * (im[y0 * w + x0 + 1] - im[y0 * w + x0]);
        b = im[(y0 + 1) * w + x0] + fx * (im[(y0 + 1) * w + x0 + 1] - im[(y0 + 1) * w + x0]);
        return a + fy * (b - a);
    }
    if (x < 0.0f) x = 0.0f; if (y < 0.0f) y = 0.0f;
    if (x > (float)(w - 1)) x = (float)(w - 1);
    if (y > (float)(h - 1)) y = (float)(h - 1);
    x0 = (int)x; y0 = (int)y;
    x1 = x0 + 1 < w ? x0 + 1 : x0;
    y1 = y0 + 1 < h ? y0 + 1 : y0;
    fx = x - (float)x0; fy = y - (float)y0;
    a = im[y0 * w + x0] + fx * (im[y0 * w + x1] - im[y0 * w + x0]);
    b = im[y1 * w + x0] + fx * (im[y1 * w + x1] - im[y1 * w + x0]);
    return a + fy * (b - a);
}

static void gradients(const float *a, int w, int h, float *ix, float *iy)
{
    int x, y;
    for (y = 0; y < h; y++) {
        int ym = y > 0 ? y - 1 : y;
        int yp = y + 1 < h ? y + 1 : y;
        for (x = 0; x < w; x++) {
            int xm = x > 0 ? x - 1 : x;
            int xp = x + 1 < w ? x + 1 : x;
            ix[y * w + x] = 0.5f * (a[y * w + xp] - a[y * w + xm]);
            iy[y * w + x] = 0.5f * (a[yp * w + x] - a[ym * w + x]);
        }
    }
}

typedef struct {
    const float *a, *b, *ix, *iy;
    float *u, *v;
    int w, h;
} LkCtx;

static void lk_rows(void *p, int y0, int y1)
{
    LkCtx *c = (LkCtx *)p;
    int x, y, dx, dy;
    for (y = y0; y < y1; y++) {
        for (x = 0; x < c->w; x++) {
            float A11 = 0, A12 = 0, A22 = 0, b1 = 0, b2 = 0;
            float uu = c->u[y * c->w + x], vv = c->v[y * c->w + x];
            if (y > 0 && y + 1 < c->h && x > 0 && x + 1 < c->w &&
                (float)(x - 1) + uu >= 0.0f && (float)(y - 1) + vv >= 0.0f &&
                (float)(x + 1) + uu < (float)(c->w - 1) && (float)(y + 1) + vv < (float)(c->h - 1)) {
                int w = c->w;
                for (dy = -1; dy <= 1; dy++) {
                    int yy = y + dy;
                    for (dx = -1; dx <= 1; dx++) {
                        int xx = x + dx;
                        float ix = c->ix[yy * w + xx];
                        float iy = c->iy[yy * w + xx];
                        float sx = (float)xx + uu;
                        float sy = (float)yy + vv;
                        int x0 = (int)sx, y0 = (int)sy;
                        float fx = sx - (float)x0, fy = sy - (float)y0;
                        const float *p = c->b + y0 * w + x0;
                        float top = p[0] + fx * (p[1] - p[0]);
                        float bot = p[w] + fx * (p[w + 1] - p[w]);
                        float itm = (top + fy * (bot - top)) - c->a[yy * w + xx];
                        A11 += ix * ix; A12 += ix * iy; A22 += iy * iy;
                        b1 -= ix * itm; b2 -= iy * itm;
                    }
                }
            } else if (y > 0 && y + 1 < c->h && x > 0 && x + 1 < c->w) {
                int w = c->w;
                for (dy = -1; dy <= 1; dy++) {
                    int yy = y + dy;
                    for (dx = -1; dx <= 1; dx++) {
                        int xx = x + dx;
                        float ix = c->ix[yy * w + xx];
                        float iy = c->iy[yy * w + xx];
                        float itm = sample_luma(c->b, w, c->h, (float)xx + uu, (float)yy + vv) - c->a[yy * w + xx];
                        A11 += ix * ix; A12 += ix * iy; A22 += iy * iy;
                        b1 -= ix * itm; b2 -= iy * itm;
                    }
                }
            } else {
                for (dy = -1; dy <= 1; dy++) {
                    int yy = y + dy;
                    if (yy < 0 || yy >= c->h) continue;
                    for (dx = -1; dx <= 1; dx++) {
                        int xx = x + dx;
                        float ix, iy, itm;
                        if (xx < 0 || xx >= c->w) continue;
                        ix = c->ix[yy * c->w + xx];
                        iy = c->iy[yy * c->w + xx];
                        itm = sample_luma(c->b, c->w, c->h, (float)xx + uu, (float)yy + vv) - c->a[yy * c->w + xx];
                        A11 += ix * ix; A12 += ix * iy; A22 += iy * iy;
                        b1 -= ix * itm; b2 -= iy * itm;
                    }
                }
            }
            {
                float det = A11 * A22 - A12 * A12;
                if (det > 1e-6f) {
                    c->u[y * c->w + x] = uu + (A22 * b1 - A12 * b2) / det;
                    c->v[y * c->w + x] = vv + (A11 * b2 - A12 * b1) / det;
                }
            }
        }
    }
}

static void lk_level(const float *a, const float *b, int w, int h, float *u, float *v, int iters, int threads)
{
    float *ix = (float *)malloc((size_t)w * h * sizeof(float));
    float *iy = (float *)malloc((size_t)w * h * sizeof(float));
    LkCtx ctx;
    int it;
    if (!ix || !iy) { free(ix); free(iy); return; }
    gradients(a, w, h, ix, iy);
    ctx.a = a; ctx.b = b; ctx.ix = ix; ctx.iy = iy; ctx.u = u; ctx.v = v; ctx.w = w; ctx.h = h;
    for (it = 0; it < iters; it++) parallel_rows(h, threads, lk_rows, &ctx);
    free(ix); free(iy);
}

static void upsample_flow(const float *su, const float *sv, int sw, int sh, float *du, float *dv, int dw, int dh)
{
    int x, y;
    for (y = 0; y < dh; y++) {
        for (x = 0; x < dw; x++) {
            float sx = ((float)x + 0.5f) * (float)sw / (float)dw - 0.5f;
            float sy = ((float)y + 0.5f) * (float)sh / (float)dh - 0.5f;
            du[y * dw + x] = sample_luma(su, sw, sh, sx, sy) * 2.0f;
            dv[y * dw + x] = sample_luma(sv, sw, sh, sx, sy) * 2.0f;
        }
    }
}

API int flow_dense(const float *a, int sa, const float *b, int sb, int w, int h,
                   float *u, float *v, int threads)
{
    float *la, *lb, *pa[4], *pb[4], *pu[4], *pv[4];
    int pw[4], ph[4], levels = 0, i;
    (void)threads;
    if (!a || !b || !u || !v) return -2;
    if (w < 1 || h < 1 || sa < w * 4 || sb < w * 4 || threads < 1) return -1;
    la = (float *)malloc((size_t)w * h * sizeof(float));
    lb = (float *)malloc((size_t)w * h * sizeof(float));
    if (!la || !lb) { free(la); free(lb); return -4; }
    to_luma(a, sa, w, h, la);
    to_luma(b, sb, w, h, lb);
    pa[0] = la; pb[0] = lb; pw[0] = w; ph[0] = h; levels = 1;
    while (levels < 4 && pw[levels - 1] >= 32 && ph[levels - 1] >= 32) {
        int nw, nh;
        pa[levels] = (float *)malloc((size_t)(pw[levels - 1] / 2 + 1) * (ph[levels - 1] / 2 + 1) * sizeof(float));
        pb[levels] = (float *)malloc((size_t)(pw[levels - 1] / 2 + 1) * (ph[levels - 1] / 2 + 1) * sizeof(float));
        if (!pa[levels] || !pb[levels]) break;
        downsample(pa[levels - 1], pw[levels - 1], ph[levels - 1], pa[levels], &nw, &nh);
        downsample(pb[levels - 1], pw[levels - 1], ph[levels - 1], pb[levels], &nw, &nh);
        pw[levels] = nw; ph[levels] = nh; levels++;
    }
    for (i = 0; i < levels; i++) {
        pu[i] = (float *)calloc((size_t)pw[i] * ph[i], sizeof(float));
        pv[i] = (float *)calloc((size_t)pw[i] * ph[i], sizeof(float));
    }
    {
        int finest = 0;
        for (i = levels - 1; i >= finest; i--) {
            if (i < levels - 1) upsample_flow(pu[i + 1], pv[i + 1], pw[i + 1], ph[i + 1], pu[i], pv[i], pw[i], ph[i]);
            lk_level(pa[i], pb[i], pw[i], ph[i], pu[i], pv[i], i == finest ? 1 : 2, threads);
        }
        if (finest == 1) upsample_flow(pu[1], pv[1], pw[1], ph[1], pu[0], pv[0], pw[0], ph[0]);
    }
    memcpy(u, pu[0], (size_t)w * h * sizeof(float));
    memcpy(v, pv[0], (size_t)w * h * sizeof(float));
    for (i = 1; i < levels; i++) { free(pa[i]); free(pb[i]); }
    for (i = 0; i < levels; i++) { free(pu[i]); free(pv[i]); }
    free(la); free(lb);
    return 0;
}

static void sample_rgba(const float *src, int ss, int w, int h, float x, float y, float *out)
{
    int x0, y0, x1, y1, k;
    float fx, fy;
    const float *p00, *p10, *p01, *p11;
    if (x < 0 || y < 0 || x > w - 1 || y > h - 1) {
        out[0] = out[1] = out[2] = out[3] = 0;
        return;
    }
    x0 = (int)x; y0 = (int)y;
    x1 = x0 + 1 < w ? x0 + 1 : x0;
    y1 = y0 + 1 < h ? y0 + 1 : y0;
    fx = x - (float)x0; fy = y - (float)y0;
    p00 = src + (size_t)y0 * ss + x0 * 4;
    p10 = src + (size_t)y0 * ss + x1 * 4;
    p01 = src + (size_t)y1 * ss + x0 * 4;
    p11 = src + (size_t)y1 * ss + x1 * 4;
    for (k = 0; k < 4; k++) {
        out[k] = (1 - fx) * (1 - fy) * p00[k] + fx * (1 - fy) * p10[k] + (1 - fx) * fy * p01[k] + fx * fy * p11[k];
    }
}

typedef struct {
    const float *src, *u, *v; float *dst;
    int ss, ds, w, h;
} WarpCtx;

static void warp_rows(void *p, int y0, int y1)
{
    WarpCtx *c = (WarpCtx *)p;
    int x, y;
    for (y = y0; y < y1; y++) {
        for (x = 0; x < c->w; x++) {
            float sx = (float)x + c->u[y * c->w + x];
            float sy = (float)y + c->v[y * c->w + x];
            sample_rgba(c->src, c->ss, c->w, c->h, sx, sy, c->dst + (size_t)y * c->ds + x * 4);
        }
    }
}

#if FLOW_X86
__attribute__((target("avx2,fma")))
static void warp_rows_avx2(void *p, int y0, int y1) { warp_rows(p, y0, y1); }
#else
static void warp_rows_avx2(void *p, int y0, int y1) { warp_rows(p, y0, y1); }
#endif

API int flow_warp(const float *src, int ss, float *dst, int ds, int w, int h,
                  const float *u, const float *v, int threads)
{
    WarpCtx ctx;
    if (!src || !dst || !u || !v) return -2;
    if (w < 1 || h < 1 || ss < w * 4 || ds < w * 4 || threads < 1) return -1;
    ctx.src = src; ctx.u = u; ctx.v = v; ctx.dst = dst;
    ctx.ss = ss; ctx.ds = ds; ctx.w = w; ctx.h = h;
    if (use_avx2()) parallel_rows(h, threads, warp_rows_avx2, &ctx);
    else parallel_rows(h, threads, warp_rows, &ctx);
    return 0;
}

API int flow_occlusion(const float *uf, const float *vf, const float *ub, const float *vb,
                       int w, int h, float *mask, int threads)
{
    int x, y;
    (void)threads;
    if (!uf || !vf || !ub || !vb || !mask) return -2;
    if (w < 1 || h < 1 || threads < 1) return -1;
    for (y = 0; y < h; y++) {
        for (x = 0; x < w; x++) {
            float fu = uf[y * w + x], fv = vf[y * w + x];
            float bx = (float)x + fu, by = (float)y + fv;
            float bu = sample_luma(ub, w, h, bx, by);
            float bv = sample_luma(vb, w, h, bx, by);
            float du = fu + bu, dv = fv + bv;
            float err = sqrtf(du * du + dv * dv);
            mask[y * w + x] = clampf(err / 2.0f, 0.0f, 1.0f);
        }
    }
    return 0;
}

API int flow_inbetween(const float *a, int sa, const float *b, int sb, int w, int h,
                       float t, float *dst, int ds, int threads)
{
    float *uf, *vf, *ub, *vb, *mask, *wa, *wb;
    int i, n;
    if (!a || !b || !dst) return -2;
    if (w < 1 || h < 1 || threads < 1) return -1;
    t = clampf(t, 0.0f, 1.0f);
    n = w * h;
    uf = (float *)malloc((size_t)n * sizeof(float));
    vf = (float *)malloc((size_t)n * sizeof(float));
    ub = (float *)malloc((size_t)n * sizeof(float));
    vb = (float *)malloc((size_t)n * sizeof(float));
    mask = (float *)malloc((size_t)n * sizeof(float));
    wa = (float *)malloc((size_t)n * 4 * sizeof(float));
    wb = (float *)malloc((size_t)n * 4 * sizeof(float));
    if (!uf || !vf || !ub || !vb || !mask || !wa || !wb) {
        free(uf); free(vf); free(ub); free(vb); free(mask); free(wa); free(wb); return -4;
    }
    if (flow_dense(a, sa, b, sb, w, h, uf, vf, threads)) return -4;
    if (flow_dense(b, sb, a, sa, w, h, ub, vb, threads)) return -4;
    flow_occlusion(uf, vf, ub, vb, w, h, mask, threads);
    for (i = 0; i < n; i++) { uf[i] *= t; vf[i] *= t; ub[i] *= (1.0f - t); vb[i] *= (1.0f - t); }
    flow_warp(a, sa, wa, w * 4, w, h, uf, vf, threads);
    flow_warp(b, sb, wb, w * 4, w, h, ub, vb, threads);
    for (i = 0; i < n; i++) {
        float ma = 1.0f - mask[i];
        float mb = 1.0f - mask[i];
        float wa_w = (1.0f - t) * ma;
        float wb_w = t * mb;
        float s = wa_w + wb_w;
        int k;
        if (s < 1e-6f) { wa_w = 1.0f - t; wb_w = t; s = 1.0f; }
        for (k = 0; k < 4; k++) dst[(size_t)i * 0 + (i / w) * ds + (i % w) * 4 + k] =
            (wa[i * 4 + k] * wa_w + wb[i * 4 + k] * wb_w) / s;
    }
    free(uf); free(vf); free(ub); free(vb); free(mask); free(wa); free(wb);
    return 0;
}

API int flow_block_score(const float *a, int sa, const float *b, int sb, int w, int h,
                         int block, float *scores, int sw, int sh, float *frame_score, int threads)
{
    int bx, by, x, y;
    double sum = 0;
    int count = 0;
    (void)threads;
    if (!a || !b || !scores || !frame_score) return -2;
    if (w < 1 || h < 1 || block < 1 || sw < 1 || sh < 1 || threads < 1) return -1;
    for (by = 0; by < sh; by++) {
        for (bx = 0; bx < sw; bx++) {
            int x0 = bx * block, y0 = by * block;
            int x1 = x0 + block, y1 = y0 + block;
            double acc = 0;
            int n = 0;
            if (x1 > w) x1 = w;
            if (y1 > h) y1 = h;
            for (y = y0; y < y1; y++) {
                for (x = x0; x < x1; x++) {
                    const float *pa = a + (size_t)y * sa + x * 4;
                    const float *pb = b + (size_t)y * sb + x * 4;
                    acc += fabsf(pa[0] - pb[0]) + fabsf(pa[1] - pb[1]) + fabsf(pa[2] - pb[2]) + fabsf(pa[3] - pb[3]);
                    n++;
                }
            }
            scores[by * sw + bx] = n ? (float)(acc / (double)(n * 4)) : 0.0f;
            sum += scores[by * sw + bx];
            count++;
        }
    }
    *frame_score = count ? (float)(sum / (double)count) : 0.0f;
    return 0;
}
