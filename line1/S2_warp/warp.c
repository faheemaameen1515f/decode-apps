/* S2_warp: affine, perspective, remap, motion blur. Pixel centres at x+0.5. */

#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#define API __declspec(dllexport)
#else
#include <pthread.h>
#define API
#endif

#if defined(__GNUC__)
#include <immintrin.h>
#endif

enum { FILTER_NEAREST = 0, FILTER_BILINEAR = 1, FILTER_BICUBIC = 2, FILTER_AREA = 3 };

static volatile int g_force_scalar = 0;

static int cpu_has_avx2(void)
{
#if defined(__GNUC__) && (defined(__x86_64__) || defined(__i386__))
    return __builtin_cpu_supports("avx2") && __builtin_cpu_supports("fma");
#else
    return 0;
#endif
}

static int use_avx2(void) { return !g_force_scalar && cpu_has_avx2(); }

API int warp_have_avx2(void) { return cpu_has_avx2(); }
API void warp_force_scalar(int on) { g_force_scalar = on ? 1 : 0; }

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
    int id = (int)(intptr_t)p;
    int seen = 0;
    for (;;) {
        PoolSlice slice;
        int gen;
#ifdef _WIN32
        WaitForSingleObject(g_pool.wake[id], INFINITE);
        EnterCriticalSection(&g_pool.lock);
#else
        pthread_mutex_lock(&g_pool.lock);
        while (!g_pool.stop && g_pool.generation == seen)
            pthread_cond_wait(&g_pool.wake, &g_pool.lock);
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
    if (threads == 1) { fn(ctx, 0, h); return; }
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
    n = threads;
    extra = n - 1;
    for (i = 0; i < extra; i++) {
        g_pool.slices[i].fn = fn;
        g_pool.slices[i].ctx = ctx;
        g_pool.slices[i].y0 = (h * i) / n;
        g_pool.slices[i].y1 = (h * (i + 1)) / n;
    }
    g_pool.finished = 0;
    g_pool.job_extra = extra;
    g_pool.generation++;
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

static int invert3(const float *m, float *inv)
{
    float a = m[0], b = m[1], c = m[2];
    float d = m[3], e = m[4], f = m[5];
    float g = m[6], h = m[7], i = m[8];
    float A = e * i - f * h;
    float B = f * g - d * i;
    float C = d * h - e * g;
    float D = c * h - b * i;
    float E = a * i - c * g;
    float F = b * g - a * h;
    float G = b * f - c * e;
    float H = c * d - a * f;
    float I = a * e - b * d;
    float det = a * A + b * B + c * C;
    float id;
    int k;
    for (k = 0; k < 9; k++) {
        if (!isfinite(m[k])) return -1;
    }
    if (!isfinite(det) || fabsf(det) < 1.0e-12f) return -1;
    id = 1.0f / det;
    inv[0] = A * id; inv[1] = D * id; inv[2] = G * id;
    inv[3] = B * id; inv[4] = E * id; inv[5] = H * id;
    inv[6] = C * id; inv[7] = F * id; inv[8] = I * id;
    return 0;
}

static void map_point(const float *inv, float x, float y, float *sx, float *sy)
{
    float X = inv[0] * x + inv[1] * y + inv[2];
    float Y = inv[3] * x + inv[4] * y + inv[5];
    float W = inv[6] * x + inv[7] * y + inv[8];
    if (fabsf(W) < 1.0e-12f) {
        *sx = -1.0e30f;
        *sy = -1.0e30f;
        return;
    }
    *sx = X / W;
    *sy = Y / W;
}

static void load_px(const float *src, int stride, int w, int h, int x, int y, float *o)
{
    if (x < 0 || y < 0 || x >= w || y >= h) {
        o[0] = o[1] = o[2] = o[3] = 0.0f;
        return;
    }
    {
        const float *p = src + (size_t)y * (size_t)stride + x * 4;
        int c;
        for (c = 0; c < 4; c++) {
            o[c] = isfinite(p[c]) ? p[c] : 0.0f;
        }
    }
}

static int sample_ok(float sx, float sy)
{
    if (!isfinite(sx) || !isfinite(sy)) return 0;
    if (sx < -1.0e8f || sx > 1.0e8f || sy < -1.0e8f || sy > 1.0e8f) return 0;
    return 1;
}

static void sample_nearest(const float *src, int stride, int w, int h, float sx, float sy, float *o)
{
    int x, y;
    if (!sample_ok(sx, sy)) {
        o[0] = o[1] = o[2] = o[3] = 0.0f;
        return;
    }
    x = (int)floorf(sx);
    y = (int)floorf(sy);
    load_px(src, stride, w, h, x, y, o);
}

static void sample_bilinear(const float *src, int stride, int w, int h, float sx, float sy, float *o)
{
    float fx, fy;
    if (!sample_ok(sx, sy)) {
        o[0] = o[1] = o[2] = o[3] = 0.0f;
        return;
    }
    fx = sx - 0.5f;
    fy = sy - 0.5f;
    int x0 = (int)floorf(fx);
    int y0 = (int)floorf(fy);
    float tx = fx - (float)x0;
    float ty = fy - (float)y0;
    float p00[4], p10[4], p01[4], p11[4];
    int c;
    if (x0 >= 0 && y0 >= 0 && x0 + 1 < w && y0 + 1 < h) {
        const float *a = src + (size_t)y0 * (size_t)stride + x0 * 4;
        const float *b = a + stride;
        for (c = 0; c < 4; c++) {
            p00[c] = a[c]; p10[c] = a[4 + c]; p01[c] = b[c]; p11[c] = b[4 + c];
        }
    } else {
        load_px(src, stride, w, h, x0, y0, p00);
        load_px(src, stride, w, h, x0 + 1, y0, p10);
        load_px(src, stride, w, h, x0, y0 + 1, p01);
        load_px(src, stride, w, h, x0 + 1, y0 + 1, p11);
    }
    for (c = 0; c < 4; c++) {
        float a = p00[c] + (p10[c] - p00[c]) * tx;
        float b = p01[c] + (p11[c] - p01[c]) * tx;
        o[c] = a + (b - a) * ty;
    }
}

static float catrom(float t)
{
    float at = fabsf(t);
    if (at < 1.0f) return 1.5f * at * at * at - 2.5f * at * at + 1.0f;
    if (at < 2.0f) return -0.5f * at * at * at + 2.5f * at * at - 4.0f * at + 2.0f;
    return 0.0f;
}

static void sample_bicubic(const float *src, int stride, int w, int h, float sx, float sy, float *o)
{
    float fx, fy;
    if (!sample_ok(sx, sy)) {
        o[0] = o[1] = o[2] = o[3] = 0.0f;
        return;
    }
    fx = sx - 0.5f;
    fy = sy - 0.5f;
    int x1 = (int)floorf(fx);
    int y1 = (int)floorf(fy);
    float tx = fx - (float)x1;
    float ty = fy - (float)y1;
    float wx[4], wy[4];
    int i, j, c;
    wx[0] = catrom(tx + 1.0f); wx[1] = catrom(tx); wx[2] = catrom(tx - 1.0f); wx[3] = catrom(tx - 2.0f);
    wy[0] = catrom(ty + 1.0f); wy[1] = catrom(ty); wy[2] = catrom(ty - 1.0f); wy[3] = catrom(ty - 2.0f);
    o[0] = o[1] = o[2] = o[3] = 0.0f;
    for (j = 0; j < 4; j++) {
        for (i = 0; i < 4; i++) {
            float p[4];
            float wgt = wx[i] * wy[j];
            load_px(src, stride, w, h, x1 - 1 + i, y1 - 1 + j, p);
            for (c = 0; c < 4; c++) o[c] += p[c] * wgt;
        }
    }
}

static void sample_area(const float *src, int stride, int w, int h,
                        float sx, float sy, float dxdx, float dxdy, float dydx, float dydy, float *o)
{
    /* Footprint of one dest pixel in source space, from the inverse Jacobian. */
    float ax = 0.5f * (fabsf(dxdx) + fabsf(dxdy));
    float ay = 0.5f * (fabsf(dydx) + fabsf(dydy));
    float x0, y0, x1, y1;
    int ix0, iy0, ix1, iy1, x, y, c;
    float acc[4] = {0, 0, 0, 0};
    float area = 0.0f;
    if (!sample_ok(sx, sy) || !isfinite(ax) || !isfinite(ay)) {
        o[0] = o[1] = o[2] = o[3] = 0.0f;
        return;
    }
    if (ax < 0.5f) ax = 0.5f;
    if (ay < 0.5f) ay = 0.5f;
    if (ax <= 0.5001f && ay <= 0.5001f) {
        sample_bilinear(src, stride, w, h, sx, sy, o);
        return;
    }
    x0 = sx - ax; y0 = sy - ay; x1 = sx + ax; y1 = sy + ay;
    ix0 = (int)floorf(x0); iy0 = (int)floorf(y0);
    ix1 = (int)ceilf(x1); iy1 = (int)ceilf(y1);
    for (y = iy0; y < iy1; y++) {
        float yy0 = (float)y, yy1 = (float)(y + 1);
        float cy0 = yy0 > y0 ? yy0 : y0;
        float cy1 = yy1 < y1 ? yy1 : y1;
        float hy = cy1 - cy0;
        if (hy <= 0.0f) continue;
        for (x = ix0; x < ix1; x++) {
            float xx0 = (float)x, xx1 = (float)(x + 1);
            float cx0 = xx0 > x0 ? xx0 : x0;
            float cx1 = xx1 < x1 ? xx1 : x1;
            float hx = cx1 - cx0;
            float p[4];
            float a;
            if (hx <= 0.0f) continue;
            a = hx * hy;
            load_px(src, stride, w, h, x, y, p);
            for (c = 0; c < 4; c++) acc[c] += p[c] * a;
            area += a;
        }
    }
    if (area > 1.0e-12f) {
        for (c = 0; c < 4; c++) o[c] = acc[c] / area;
    } else {
        o[0] = o[1] = o[2] = o[3] = 0.0f;
    }
}

static void sample(int filter, const float *src, int stride, int w, int h,
                   float sx, float sy, float j00, float j01, float j10, float j11, float *o)
{
    if (filter == FILTER_NEAREST) sample_nearest(src, stride, w, h, sx, sy, o);
    else if (filter == FILTER_BICUBIC) sample_bicubic(src, stride, w, h, sx, sy, o);
    else if (filter == FILTER_AREA) sample_area(src, stride, w, h, sx, sy, j00, j01, j10, j11, o);
    else sample_bilinear(src, stride, w, h, sx, sy, o);
}

typedef struct {
    float *dst;
    const float *src;
    int dst_stride, src_stride, dst_w, dst_h, src_w, src_h;
    float inv[9];
    int filter;
    int x0, y0, x1, y1;
    int clear_outside_touch;
} WarpCtx;

static void jacobian_inv(const float *inv, float x, float y, float *j00, float *j01, float *j10, float *j11)
{
    float sx, sy, sx1, sy1, sx2, sy2;
    map_point(inv, x, y, &sx, &sy);
    map_point(inv, x + 1.0f, y, &sx1, &sy1);
    map_point(inv, x, y + 1.0f, &sx2, &sy2);
    *j00 = sx1 - sx;
    *j10 = sy1 - sy;
    *j01 = sx2 - sx;
    *j11 = sy2 - sy;
}

static void warp_rows(void *v, int y0, int y1)
{
    WarpCtx *c = (WarpCtx *)v;
    int y, x;
    int ya = y0 < c->y0 ? c->y0 : y0;
    int yb = y1 > c->y1 ? c->y1 : y1;
    for (y = ya; y < yb; y++) {
        for (x = c->x0; x < c->x1; x++) {
            float sx, sy, o[4];
            float j00, j01, j10, j11;
            float *dp = c->dst + (size_t)y * (size_t)c->dst_stride + x * 4;
            map_point(c->inv, (float)x + 0.5f, (float)y + 0.5f, &sx, &sy);
            if (c->filter == FILTER_AREA) {
                jacobian_inv(c->inv, (float)x + 0.5f, (float)y + 0.5f, &j00, &j01, &j10, &j11);
            } else {
                j00 = 1.0f; j01 = 0.0f; j10 = 0.0f; j11 = 1.0f;
            }
            sample(c->filter, c->src, c->src_stride, c->src_w, c->src_h, sx, sy, j00, j01, j10, j11, o);
            dp[0] = o[0]; dp[1] = o[1]; dp[2] = o[2]; dp[3] = o[3];
        }
    }
}

static void dest_bbox(const float *fwd, int src_w, int src_h, int dst_w, int dst_h,
                      int *x0, int *y0, int *x1, int *y1)
{
    float xs[4] = {0.0f, (float)src_w, (float)src_w, 0.0f};
    float ys[4] = {0.0f, 0.0f, (float)src_h, (float)src_h};
    float minx = 1.0e30f, miny = 1.0e30f, maxx = -1.0e30f, maxy = -1.0e30f;
    int i;
    for (i = 0; i < 4; i++) {
        float X = fwd[0] * xs[i] + fwd[1] * ys[i] + fwd[2];
        float Y = fwd[3] * xs[i] + fwd[4] * ys[i] + fwd[5];
        float W = fwd[6] * xs[i] + fwd[7] * ys[i] + fwd[8];
        float dx, dy;
        if (fabsf(W) < 1.0e-12f) continue;
        dx = X / W;
        dy = Y / W;
        if (dx < minx) minx = dx;
        if (dy < miny) miny = dy;
        if (dx > maxx) maxx = dx;
        if (dy > maxy) maxy = dy;
    }
    /* Grow by 2 pixels so bicubic and area footprints are covered. */
    *x0 = (int)floorf(minx) - 2;
    *y0 = (int)floorf(miny) - 2;
    *x1 = (int)ceilf(maxx) + 2;
    *y1 = (int)ceilf(maxy) + 2;
    if (*x0 < 0) *x0 = 0;
    if (*y0 < 0) *y0 = 0;
    if (*x1 > dst_w) *x1 = dst_w;
    if (*y1 > dst_h) *y1 = dst_h;
}

API int warp_matrix(float *dst, int dst_stride, int dst_w, int dst_h,
                    const float *src, int src_stride, int src_w, int src_h,
                    const float *m3, int filter, int threads,
                    int *out_x0, int *out_y0, int *out_x1, int *out_y1)
{
    WarpCtx ctx;
    float inv[9];
    int x0, y0, x1, y1;
    if (!dst || !src || !m3) return -2;
    if (dst_w < 1 || dst_h < 1 || src_w < 1 || src_h < 1) return -1;
    if (dst_stride < dst_w * 4 || src_stride < src_w * 4) return -1;
    if (filter < 0 || filter > 3) return -3;
    if (threads < 1) return -1;
    if (invert3(m3, inv) != 0) return -5;
    dest_bbox(m3, src_w, src_h, dst_w, dst_h, &x0, &y0, &x1, &y1);
    if (out_x0) *out_x0 = x0;
    if (out_y0) *out_y0 = y0;
    if (out_x1) *out_x1 = x1;
    if (out_y1) *out_y1 = y1;
    if (x0 >= x1 || y0 >= y1) return 0;
    ctx.dst = dst; ctx.src = src;
    ctx.dst_stride = dst_stride; ctx.src_stride = src_stride;
    ctx.dst_w = dst_w; ctx.dst_h = dst_h; ctx.src_w = src_w; ctx.src_h = src_h;
    memcpy(ctx.inv, inv, sizeof(inv));
    ctx.filter = filter;
    ctx.x0 = x0; ctx.y0 = y0; ctx.x1 = x1; ctx.y1 = y1;
    parallel_rows(dst_h, threads, warp_rows, &ctx);
    return 0;
}

typedef struct {
    float *dst;
    const float *src;
    const float *mapx, *mapy;
    int dst_stride, src_stride, map_stride;
    int dst_w, dst_h, src_w, src_h;
    int filter;
} RemapCtx;

static void remap_rows(void *v, int y0, int y1)
{
    RemapCtx *c = (RemapCtx *)v;
    int y, x;
    for (y = y0; y < y1; y++) {
        for (x = 0; x < c->dst_w; x++) {
            float sx = c->mapx[(size_t)y * (size_t)c->map_stride + x];
            float sy = c->mapy[(size_t)y * (size_t)c->map_stride + x];
            float o[4];
            float *dp = c->dst + (size_t)y * (size_t)c->dst_stride + x * 4;
            sample(c->filter, c->src, c->src_stride, c->src_w, c->src_h, sx, sy, 1, 0, 0, 1, o);
            dp[0] = o[0]; dp[1] = o[1]; dp[2] = o[2]; dp[3] = o[3];
        }
    }
}

API int warp_remap(float *dst, int dst_stride, int dst_w, int dst_h,
                   const float *src, int src_stride, int src_w, int src_h,
                   const float *mapx, const float *mapy, int map_stride,
                   int filter, int threads)
{
    RemapCtx ctx;
    if (!dst || !src || !mapx || !mapy) return -2;
    if (dst_w < 1 || dst_h < 1 || src_w < 1 || src_h < 1) return -1;
    if (dst_stride < dst_w * 4 || src_stride < src_w * 4 || map_stride < dst_w) return -1;
    if (filter < 0 || filter > 3) return -3;
    if (threads < 1) return -1;
    ctx.dst = dst; ctx.src = src; ctx.mapx = mapx; ctx.mapy = mapy;
    ctx.dst_stride = dst_stride; ctx.src_stride = src_stride; ctx.map_stride = map_stride;
    ctx.dst_w = dst_w; ctx.dst_h = dst_h; ctx.src_w = src_w; ctx.src_h = src_h;
    ctx.filter = filter;
    parallel_rows(dst_h, threads, remap_rows, &ctx);
    return 0;
}

API int warp_motion(float *dst, int dst_stride, int dst_w, int dst_h,
                    const float *src, int src_stride, int src_w, int src_h,
                    const float *mats, int n, int filter, int threads)
{
    float *acc, *tmp;
    int i, y, x;
    size_t nfloat;
    if (!dst || !src || !mats) return -2;
    if (n < 1) return -1;
    nfloat = (size_t)dst_h * (size_t)dst_stride;
    acc = (float *)calloc(nfloat, sizeof(float));
    tmp = (float *)malloc(nfloat * sizeof(float));
    if (!acc || !tmp) { free(acc); free(tmp); return -6; }
    for (i = 0; i < n; i++) {
        int rc;
        memset(tmp, 0, nfloat * sizeof(float));
        rc = warp_matrix(tmp, dst_stride, dst_w, dst_h, src, src_stride, src_w, src_h,
                         mats + i * 9, filter, threads, NULL, NULL, NULL, NULL);
        if (rc != 0) { free(acc); free(tmp); return rc; }
        for (y = 0; y < dst_h; y++) {
            for (x = 0; x < dst_w * 4; x++) {
                acc[(size_t)y * (size_t)dst_stride + x] += tmp[(size_t)y * (size_t)dst_stride + x];
            }
        }
    }
    {
        float invn = 1.0f / (float)n;
        for (y = 0; y < dst_h; y++) {
            float *dp = dst + (size_t)y * (size_t)dst_stride;
            float *ap = acc + (size_t)y * (size_t)dst_stride;
            for (x = 0; x < dst_w * 4; x++) dp[x] = ap[x] * invn;
        }
    }
    free(acc);
    free(tmp);
    (void)use_avx2;
    return 0;
}
