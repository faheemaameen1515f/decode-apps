/* S3_blur: gaussian, box, directional, radial, zoom, unsharp, glow, median. */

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

enum { EDGE_TRANSPARENT = 0, EDGE_REPEAT = 1 };

#if defined(__GNUC__) && (defined(__x86_64__) || defined(__i386__))
#include <immintrin.h>
#define BLUR_X86 1
#else
#define BLUR_X86 0
#endif

static int blur_avx2(void)
{
#if BLUR_X86
    return __builtin_cpu_supports("avx2") && __builtin_cpu_supports("fma");
#else
    return 0;
#endif
}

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

static int clampi(int v, int lo, int hi)
{
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}

static void fetch(const float *img, int stride, int w, int h, int x, int y, int edge, float *o)
{
    if (edge == EDGE_REPEAT) {
        x = clampi(x, 0, w - 1);
        y = clampi(y, 0, h - 1);
    } else if (x < 0 || y < 0 || x >= w || y >= h) {
        o[0] = o[1] = o[2] = o[3] = 0.0f;
        return;
    }
    {
        const float *p = img + (size_t)y * (size_t)stride + x * 4;
        int c;
        for (c = 0; c < 4; c++) o[c] = isfinite(p[c]) ? p[c] : 0.0f;
    }
}

/* Horizontal box of odd width 2*r+1. r is integer radius. */
typedef struct {
    const float *src; float *dst;
    int ss, ds, w, h, r, edge;
} BoxCtx;

static void box_h_rows(void *v, int y0, int y1)
{
    BoxCtx *c = (BoxCtx *)v;
    int y, x, k, ch;
    int r = c->r;
    float inv = 1.0f / (float)(2 * r + 1);
    for (y = y0; y < y1; y++) {
        float acc[4] = {0, 0, 0, 0};
        float add[4], sub[4];
        for (k = -r; k <= r; k++) {
            fetch(c->src, c->ss, c->w, c->h, k, y, c->edge, add);
            for (ch = 0; ch < 4; ch++) acc[ch] += add[ch];
        }
        for (x = 0; x < c->w; x++) {
            float *d = c->dst + (size_t)y * (size_t)c->ds + x * 4;
            int xl = x - r, xr = x + r + 1;
            for (ch = 0; ch < 4; ch++) d[ch] = acc[ch] * inv;
            if (xl >= 0 && xr < c->w) {
                const float *ps = c->src + (size_t)y * (size_t)c->ss;
                for (ch = 0; ch < 4; ch++) acc[ch] += ps[xr * 4 + ch] - ps[xl * 4 + ch];
            } else {
                fetch(c->src, c->ss, c->w, c->h, xl, y, c->edge, sub);
                fetch(c->src, c->ss, c->w, c->h, xr, y, c->edge, add);
                for (ch = 0; ch < 4; ch++) acc[ch] += add[ch] - sub[ch];
            }
        }
    }
}

static void box_v_rows(void *v, int y0, int y1)
{
    BoxCtx *c = (BoxCtx *)v;
    int y, x, k, ch;
    int r = c->r;
    float inv = 1.0f / (float)(2 * r + 1);
    float *acc;
    float add[4], sub[4];
    (void)y0; (void)y1;
    acc = (float *)calloc((size_t)c->w * 4, sizeof(float));
    if (!acc) return;
    for (x = 0; x < c->w; x++) {
        for (k = -r; k <= r; k++) {
            fetch(c->src, c->ss, c->w, c->h, x, k, c->edge, add);
            for (ch = 0; ch < 4; ch++) acc[x * 4 + ch] += add[ch];
        }
    }
    for (y = 0; y < c->h; y++) {
        int yl = y - r, yr = y + r + 1;
        for (x = 0; x < c->w; x++) {
            float *d = c->dst + (size_t)y * (size_t)c->ds + x * 4;
            for (ch = 0; ch < 4; ch++) d[ch] = acc[x * 4 + ch] * inv;
        }
        for (x = 0; x < c->w; x++) {
            if (yl >= 0 && yr < c->h) {
                const float *a = c->src + (size_t)yr * (size_t)c->ss + x * 4;
                const float *b = c->src + (size_t)yl * (size_t)c->ss + x * 4;
                for (ch = 0; ch < 4; ch++) acc[x * 4 + ch] += a[ch] - b[ch];
            } else {
                fetch(c->src, c->ss, c->w, c->h, x, yl, c->edge, sub);
                fetch(c->src, c->ss, c->w, c->h, x, yr, c->edge, add);
                for (ch = 0; ch < 4; ch++) acc[x * 4 + ch] += add[ch] - sub[ch];
            }
        }
    }
    free(acc);
}

static int box_once(const float *src, int ss, float *dst, int ds, int w, int h, int r, int edge, int threads)
{
    float *tmp = (float *)malloc((size_t)h * (size_t)w * 4 * sizeof(float));
    BoxCtx ctx;
    if (!tmp) return -6;
    ctx.src = src; ctx.dst = tmp; ctx.ss = ss; ctx.ds = w * 4;
    ctx.w = w; ctx.h = h; ctx.r = r; ctx.edge = edge;
    parallel_rows(h, threads, box_h_rows, &ctx);
    ctx.src = tmp; ctx.dst = dst; ctx.ss = w * 4; ctx.ds = ds;
    box_v_rows(&ctx, 0, h);
    free(tmp);
    return 0;
}

API int blur_box(const float *src, int ss, float *dst, int ds, int w, int h,
                 float radius, int edge, int threads)
{
    int r;
    if (!src || !dst) return -2;
    if (w < 1 || h < 1 || ss < w * 4 || ds < w * 4) return -1;
    if (!isfinite(radius) || radius < 0.0f || radius > 500.0f) return -1;
    if (threads < 1) return -1;
    r = (int)floorf(radius + 0.5f);
    if (r < 1) {
        int y;
        for (y = 0; y < h; y++)
            memcpy(dst + (size_t)y * (size_t)ds, src + (size_t)y * (size_t)ss, (size_t)w * 4 * sizeof(float));
        return 0;
    }
    return box_once(src, ss, dst, ds, w, h, r, edge, threads);
}

typedef struct {
    const float *src; float *dst;
    int ss, ds, w, h, edge, r;
    const float *k;
} FirCtx;

#if BLUR_X86
__attribute__((target("avx2,fma")))
static void fir_h_rows_avx(void *v, int y0, int y1)
{
    FirCtx *c = (FirCtx *)v;
    int y, x, i;
    int r = c->r;
    for (y = y0; y < y1; y++) {
        const float *row = c->src + (size_t)y * (size_t)c->ss;
        for (x = 0; x < c->w; x++) {
            if (x >= r && x + r < c->w) {
                __m128 acc = _mm_setzero_ps();
                for (i = -r; i <= r; i++) {
                    __m128 p = _mm_loadu_ps(row + (x + i) * 4);
                    __m128 kv = _mm_set1_ps(c->k[i + r]);
                    acc = _mm_fmadd_ps(p, kv, acc);
                }
                _mm_storeu_ps(c->dst + (size_t)y * (size_t)c->ds + x * 4, acc);
            } else {
                float acc0 = 0, acc1 = 0, acc2 = 0, acc3 = 0;
                for (i = -r; i <= r; i++) {
                    float p[4];
                    float kv = c->k[i + r];
                    fetch(c->src, c->ss, c->w, c->h, x + i, y, c->edge, p);
                    acc0 += p[0] * kv; acc1 += p[1] * kv; acc2 += p[2] * kv; acc3 += p[3] * kv;
                }
                {
                    float *d = c->dst + (size_t)y * (size_t)c->ds + x * 4;
                    d[0] = acc0; d[1] = acc1; d[2] = acc2; d[3] = acc3;
                }
            }
        }
    }
}

__attribute__((target("avx2,fma")))
static void fir_v_rows_avx(void *v, int y0, int y1)
{
    FirCtx *c = (FirCtx *)v;
    int y, x, i;
    int r = c->r;
    for (y = y0; y < y1; y++) {
        for (x = 0; x < c->w; x++) {
            if (y >= r && y + r < c->h) {
                __m128 acc = _mm_setzero_ps();
                for (i = -r; i <= r; i++) {
                    __m128 p = _mm_loadu_ps(c->src + (size_t)(y + i) * (size_t)c->ss + x * 4);
                    __m128 kv = _mm_set1_ps(c->k[i + r]);
                    acc = _mm_fmadd_ps(p, kv, acc);
                }
                _mm_storeu_ps(c->dst + (size_t)y * (size_t)c->ds + x * 4, acc);
            } else {
                float acc0 = 0, acc1 = 0, acc2 = 0, acc3 = 0;
                for (i = -r; i <= r; i++) {
                    float p[4];
                    float kv = c->k[i + r];
                    fetch(c->src, c->ss, c->w, c->h, x, y + i, c->edge, p);
                    acc0 += p[0] * kv; acc1 += p[1] * kv; acc2 += p[2] * kv; acc3 += p[3] * kv;
                }
                {
                    float *d = c->dst + (size_t)y * (size_t)c->ds + x * 4;
                    d[0] = acc0; d[1] = acc1; d[2] = acc2; d[3] = acc3;
                }
            }
        }
    }
}
#endif

static void fir_h_rows(void *v, int y0, int y1)
{
    FirCtx *c = (FirCtx *)v;
    int y, x, i, ch;
    int r = c->r;
    for (y = y0; y < y1; y++) {
        const float *row = c->src + (size_t)y * (size_t)c->ss;
        for (x = 0; x < c->w; x++) {
            float acc0 = 0, acc1 = 0, acc2 = 0, acc3 = 0;
            if (x >= r && x + r < c->w) {
                for (i = -r; i <= r; i++) {
                    const float *p = row + (x + i) * 4;
                    float kv = c->k[i + r];
                    acc0 += p[0] * kv; acc1 += p[1] * kv; acc2 += p[2] * kv; acc3 += p[3] * kv;
                }
            } else {
                for (i = -r; i <= r; i++) {
                    float p[4];
                    float kv = c->k[i + r];
                    fetch(c->src, c->ss, c->w, c->h, x + i, y, c->edge, p);
                    acc0 += p[0] * kv; acc1 += p[1] * kv; acc2 += p[2] * kv; acc3 += p[3] * kv;
                }
            }
            {
                float *d = c->dst + (size_t)y * (size_t)c->ds + x * 4;
                d[0] = acc0; d[1] = acc1; d[2] = acc2; d[3] = acc3;
            }
        }
    }
}

static void fir_v_rows(void *v, int y0, int y1)
{
    FirCtx *c = (FirCtx *)v;
    int y, x, i;
    int r = c->r;
    for (y = y0; y < y1; y++) {
        for (x = 0; x < c->w; x++) {
            float acc0 = 0, acc1 = 0, acc2 = 0, acc3 = 0;
            if (y >= r && y + r < c->h) {
                for (i = -r; i <= r; i++) {
                    const float *p = c->src + (size_t)(y + i) * (size_t)c->ss + x * 4;
                    float kv = c->k[i + r];
                    acc0 += p[0] * kv; acc1 += p[1] * kv; acc2 += p[2] * kv; acc3 += p[3] * kv;
                }
            } else {
                for (i = -r; i <= r; i++) {
                    float p[4];
                    float kv = c->k[i + r];
                    fetch(c->src, c->ss, c->w, c->h, x, y + i, c->edge, p);
                    acc0 += p[0] * kv; acc1 += p[1] * kv; acc2 += p[2] * kv; acc3 += p[3] * kv;
                }
            }
            {
                float *d = c->dst + (size_t)y * (size_t)c->ds + x * 4;
                d[0] = acc0; d[1] = acc1; d[2] = acc2; d[3] = acc3;
            }
        }
    }
}

static int gauss_fir(const float *src, int ss, float *dst, int ds, int w, int h,
                     float sigma, int edge, int threads)
{
    int r = (int)ceilf(sigma * 5.0f);
    int n, i;
    float *k, *tmp, sum = 0.0f;
    FirCtx ctx;
    if (r < 1) r = 1;
    n = 2 * r + 1;
    k = (float *)malloc((size_t)n * sizeof(float));
    tmp = (float *)malloc((size_t)h * (size_t)w * 4 * sizeof(float));
    if (!k || !tmp) { free(k); free(tmp); return -6; }
    for (i = -r; i <= r; i++) {
        float v = expf(-0.5f * ((float)i * (float)i) / (sigma * sigma));
        k[i + r] = v;
        sum += v;
    }
    for (i = 0; i < n; i++) k[i] /= sum;
    ctx.src = src; ctx.dst = tmp; ctx.ss = ss; ctx.ds = w * 4;
    ctx.w = w; ctx.h = h; ctx.edge = edge; ctx.r = r; ctx.k = k;
#if BLUR_X86
    if (blur_avx2()) {
        parallel_rows(h, threads, fir_h_rows_avx, &ctx);
        ctx.src = tmp; ctx.dst = dst; ctx.ss = w * 4; ctx.ds = ds;
        parallel_rows(h, threads, fir_v_rows_avx, &ctx);
    } else
#endif
    {
        parallel_rows(h, threads, fir_h_rows, &ctx);
        ctx.src = tmp; ctx.dst = dst; ctx.ss = w * 4; ctx.ds = ds;
        parallel_rows(h, threads, fir_v_rows, &ctx);
    }
    free(k); free(tmp);
    return 0;
}

static void yvv_coeffs(float sigma, float *b0, float *b1, float *b2, float *b3, float *B)
{
    float q, q2, q3;
    if (sigma >= 2.5f) q = 0.98711f * sigma - 0.96330f;
    else q = 3.97156f - 4.14554f * sqrtf(1.0f - 0.26891f * sigma);
    q2 = q * q;
    q3 = q2 * q;
    *b0 = 1.57825f + 2.44413f * q + 1.4281f * q2 + 0.422205f * q3;
    *b1 = 2.44413f * q + 2.85619f * q2 + 1.26661f * q3;
    *b2 = -(1.4281f * q2 + 1.26661f * q3);
    *b3 = 0.422205f * q3;
    *B = 1.0f - (*b1 + *b2 + *b3) / *b0;
}

static void yvv_line(float *line, int n, float b0, float b1, float b2, float b3, float B, float *tmp)
{
    int i, c;
    float w0[4], w1[4], w2[4];
    /* causal */
    for (c = 0; c < 4; c++) {
        w0[c] = line[c];
        w1[c] = line[c];
        w2[c] = line[c];
    }
    for (i = 0; i < n; i++) {
        for (c = 0; c < 4; c++) {
            float in = line[i * 4 + c];
            float w = B * in + (b1 * w0[c] + b2 * w1[c] + b3 * w2[c]) / b0;
            tmp[i * 4 + c] = w;
            w2[c] = w1[c];
            w1[c] = w0[c];
            w0[c] = w;
        }
    }
    /* anti-causal */
    for (c = 0; c < 4; c++) {
        w0[c] = tmp[(n - 1) * 4 + c];
        w1[c] = w0[c];
        w2[c] = w0[c];
    }
    for (i = n - 1; i >= 0; i--) {
        for (c = 0; c < 4; c++) {
            float in = tmp[i * 4 + c];
            float w = B * in + (b1 * w0[c] + b2 * w1[c] + b3 * w2[c]) / b0;
            line[i * 4 + c] = w;
            w2[c] = w1[c];
            w1[c] = w0[c];
            w0[c] = w;
        }
    }
}

typedef struct {
    float *img;
    int w, h, horiz;
    float b0, b1, b2, b3, B;
} YvvCtx;

static void yvv_rows(void *v, int y0, int y1)
{
    YvvCtx *c = (YvvCtx *)v;
    int y, x, ch;
    int n = c->horiz ? c->w : c->h;
    float *line = (float *)malloc((size_t)n * 4 * sizeof(float));
    float *tmp = (float *)malloc((size_t)n * 4 * sizeof(float));
    if (!line || !tmp) { free(line); free(tmp); return; }
    if (c->horiz) {
        for (y = y0; y < y1; y++) {
            memcpy(line, c->img + (size_t)y * (size_t)c->w * 4, (size_t)c->w * 4 * sizeof(float));
            yvv_line(line, c->w, c->b0, c->b1, c->b2, c->b3, c->B, tmp);
            memcpy(c->img + (size_t)y * (size_t)c->w * 4, line, (size_t)c->w * 4 * sizeof(float));
        }
    } else {
        for (x = y0; x < y1; x++) {
            for (y = 0; y < c->h; y++) {
                float *p = c->img + ((size_t)y * (size_t)c->w + (size_t)x) * 4;
                for (ch = 0; ch < 4; ch++) line[y * 4 + ch] = p[ch];
            }
            yvv_line(line, c->h, c->b0, c->b1, c->b2, c->b3, c->B, tmp);
            for (y = 0; y < c->h; y++) {
                float *p = c->img + ((size_t)y * (size_t)c->w + (size_t)x) * 4;
                for (ch = 0; ch < 4; ch++) p[ch] = line[y * 4 + ch];
            }
        }
    }
    free(line); free(tmp);
}

static int gauss_yvv(const float *src, int ss, float *dst, int ds, int w, int h,
                     float sigma, int edge, int threads)
{
    int pad = (int)ceilf(sigma * 4.0f) + 3;
    int pw = w + 2 * pad, ph = h + 2 * pad;
    float *buf;
    int y, x;
    float b0, b1, b2, b3, B;
    YvvCtx ctx;
    if (pad > 2048) pad = 2048;
    pw = w + 2 * pad;
    ph = h + 2 * pad;
    buf = (float *)malloc((size_t)ph * (size_t)pw * 4 * sizeof(float));
    if (!buf) return -6;
    for (y = 0; y < ph; y++) {
        for (x = 0; x < pw; x++) {
            float p[4];
            fetch(src, ss, w, h, x - pad, y - pad, edge, p);
            buf[((size_t)y * (size_t)pw + (size_t)x) * 4 + 0] = p[0];
            buf[((size_t)y * (size_t)pw + (size_t)x) * 4 + 1] = p[1];
            buf[((size_t)y * (size_t)pw + (size_t)x) * 4 + 2] = p[2];
            buf[((size_t)y * (size_t)pw + (size_t)x) * 4 + 3] = p[3];
        }
    }
    yvv_coeffs(sigma, &b0, &b1, &b2, &b3, &B);
    ctx.img = buf; ctx.w = pw; ctx.h = ph; ctx.horiz = 1;
    ctx.b0 = b0; ctx.b1 = b1; ctx.b2 = b2; ctx.b3 = b3; ctx.B = B;
    parallel_rows(ph, threads, yvv_rows, &ctx);
    ctx.horiz = 0;
    parallel_rows(pw, threads, yvv_rows, &ctx);
    for (y = 0; y < h; y++) {
        memcpy(dst + (size_t)y * (size_t)ds,
               buf + ((size_t)(y + pad) * (size_t)pw + (size_t)pad) * 4,
               (size_t)w * 4 * sizeof(float));
    }
    free(buf);
    return 0;
}

static int gauss_large(const float *src, int ss, float *dst, int ds, int w, int h,
                       float sigma, int edge, int threads)
{
    int factor = (int)floorf(sigma / 16.0f);
    int sw, sh, x, y, c;
    float *small, *blurred, sig_s;
    int rc;
    if (factor < 2) factor = 2;
    sw = (w + factor - 1) / factor;
    sh = (h + factor - 1) / factor;
    small = (float *)calloc((size_t)sh * (size_t)sw * 4, sizeof(float));
    blurred = (float *)malloc((size_t)sh * (size_t)sw * 4 * sizeof(float));
    if (!small || !blurred) { free(small); free(blurred); return -6; }
    for (y = 0; y < sh; y++) {
        for (x = 0; x < sw; x++) {
            float acc[4] = {0, 0, 0, 0};
            int x0 = x * factor, y0 = y * factor;
            int x1 = x0 + factor, y1 = y0 + factor;
            int xx, yy, n = 0;
            if (x1 > w) x1 = w;
            if (y1 > h) y1 = h;
            for (yy = y0; yy < y1; yy++) {
                for (xx = x0; xx < x1; xx++) {
                    float p[4];
                    fetch(src, ss, w, h, xx, yy, edge, p);
                    for (c = 0; c < 4; c++) acc[c] += p[c];
                    n++;
                }
            }
            if (n < 1) n = 1;
            for (c = 0; c < 4; c++) small[((size_t)y * (size_t)sw + (size_t)x) * 4 + c] = acc[c] / (float)n;
        }
    }
    sig_s = sigma / (float)factor;
    if (sig_s < 0.1f) sig_s = 0.1f;
    rc = gauss_fir(small, sw * 4, blurred, sw * 4, sw, sh, sig_s, edge, threads);
    if (rc == 0) {
        for (y = 0; y < h; y++) {
            float fy = ((float)y + 0.5f) / (float)factor - 0.5f;
            int y0 = (int)floorf(fy);
            float ty = fy - (float)y0;
            for (x = 0; x < w; x++) {
                float fx = ((float)x + 0.5f) / (float)factor - 0.5f;
                int x0 = (int)floorf(fx);
                float tx = fx - (float)x0;
                float p00[4], p10[4], p01[4], p11[4];
                float *d = dst + (size_t)y * (size_t)ds + x * 4;
                fetch(blurred, sw * 4, sw, sh, x0, y0, edge, p00);
                fetch(blurred, sw * 4, sw, sh, x0 + 1, y0, edge, p10);
                fetch(blurred, sw * 4, sw, sh, x0, y0 + 1, edge, p01);
                fetch(blurred, sw * 4, sw, sh, x0 + 1, y0 + 1, edge, p11);
                for (c = 0; c < 4; c++) {
                    float a = p00[c] + (p10[c] - p00[c]) * tx;
                    float b = p01[c] + (p11[c] - p01[c]) * tx;
                    d[c] = a + (b - a) * ty;
                }
            }
        }
    }
    free(small); free(blurred);
    (void)gauss_yvv;
    return rc;
}

API int blur_gaussian(const float *src, int ss, float *dst, int ds, int w, int h,
                      float radius, int edge, int threads)
{
    if (!src || !dst) return -2;
    if (w < 1 || h < 1 || ss < w * 4 || ds < w * 4) return -1;
    if (!(radius >= 0.1f && radius <= 500.0f)) return -1;
    if (threads < 1) return -1;
    /* Full-resolution FIR is the path that meets the 0.5% error limit. */
    return gauss_fir(src, ss, dst, ds, w, h, radius, edge, threads);
}

typedef struct {
    const float *src; float *dst;
    int ss, ds, w, h, edge, samples;
    float dx, dy;
} DirCtx;

static void dir_rows(void *v, int y0, int y1)
{
    DirCtx *c = (DirCtx *)v;
    int y, x, s, ch;
    float inv = 1.0f / (float)c->samples;
    for (y = y0; y < y1; y++) {
        for (x = 0; x < c->w; x++) {
            float acc[4] = {0, 0, 0, 0};
            for (s = 0; s < c->samples; s++) {
                float t = (c->samples == 1) ? 0.0f : ((float)s / (float)(c->samples - 1) - 0.5f);
                float sx = (float)x + 0.5f + t * c->dx;
                float sy = (float)y + 0.5f + t * c->dy;
                int x0 = (int)floorf(sx - 0.5f);
                int y0s = (int)floorf(sy - 0.5f);
                float tx = (sx - 0.5f) - (float)x0;
                float ty = (sy - 0.5f) - (float)y0s;
                float p00[4], p10[4], p01[4], p11[4];
                fetch(c->src, c->ss, c->w, c->h, x0, y0s, c->edge, p00);
                fetch(c->src, c->ss, c->w, c->h, x0 + 1, y0s, c->edge, p10);
                fetch(c->src, c->ss, c->w, c->h, x0, y0s + 1, c->edge, p01);
                fetch(c->src, c->ss, c->w, c->h, x0 + 1, y0s + 1, c->edge, p11);
                for (ch = 0; ch < 4; ch++) {
                    float a = p00[ch] + (p10[ch] - p00[ch]) * tx;
                    float b = p01[ch] + (p11[ch] - p01[ch]) * tx;
                    acc[ch] += a + (b - a) * ty;
                }
            }
            {
                float *d = c->dst + (size_t)y * (size_t)c->ds + x * 4;
                for (ch = 0; ch < 4; ch++) d[ch] = acc[ch] * inv;
            }
        }
    }
}

API int blur_directional(const float *src, int ss, float *dst, int ds, int w, int h,
                         float radius, float angle_deg, int edge, int threads)
{
    DirCtx ctx;
    float ang;
    if (!src || !dst) return -2;
    if (w < 1 || h < 1 || ss < w * 4 || ds < w * 4) return -1;
    if (!isfinite(radius) || !isfinite(angle_deg) || radius < 0.0f || radius > 500.0f || threads < 1) return -1;
    ang = angle_deg * 0.01745329252f;
    ctx.src = src; ctx.dst = dst; ctx.ss = ss; ctx.ds = ds;
    ctx.w = w; ctx.h = h; ctx.edge = edge;
    ctx.dx = cosf(ang) * radius * 2.0f;
    ctx.dy = sinf(ang) * radius * 2.0f;
    ctx.samples = (int)floorf(radius * 2.0f) + 1;
    if (ctx.samples < 1) ctx.samples = 1;
    if (ctx.samples > 256) ctx.samples = 256;
    parallel_rows(h, threads, dir_rows, &ctx);
    return 0;
}

typedef struct {
    const float *src; float *dst;
    int ss, ds, w, h, edge, samples, zoom;
    float cx, cy, amount;
} RadCtx;

static void rad_rows(void *v, int y0, int y1)
{
    RadCtx *c = (RadCtx *)v;
    int y, x, s, ch;
    float inv = 1.0f / (float)c->samples;
    for (y = y0; y < y1; y++) {
        for (x = 0; x < c->w; x++) {
            float acc[4] = {0, 0, 0, 0};
            float px = (float)x + 0.5f;
            float py = (float)y + 0.5f;
            float vx = px - c->cx;
            float vy = py - c->cy;
            for (s = 0; s < c->samples; s++) {
                float t = (c->samples == 1) ? 0.0f : ((float)s / (float)(c->samples - 1));
                float sx, sy;
                if (c->zoom) {
                    float scale = 1.0f - c->amount * t;
                    sx = c->cx + vx * scale;
                    sy = c->cy + vy * scale;
                } else {
                    float ang = (t - 0.5f) * c->amount;
                    float ca = cosf(ang), sa = sinf(ang);
                    sx = c->cx + vx * ca - vy * sa;
                    sy = c->cy + vx * sa + vy * ca;
                }
                {
                    int x0, y0s;
                    if (!isfinite(sx) || !isfinite(sy) || sx < -1.0e8f || sx > 1.0e8f || sy < -1.0e8f || sy > 1.0e8f) {
                        continue;
                    }
                    x0 = (int)floorf(sx - 0.5f);
                    y0s = (int)floorf(sy - 0.5f);
                    float tx = (sx - 0.5f) - (float)x0;
                    float ty = (sy - 0.5f) - (float)y0s;
                    float p00[4], p10[4], p01[4], p11[4];
                    fetch(c->src, c->ss, c->w, c->h, x0, y0s, c->edge, p00);
                    fetch(c->src, c->ss, c->w, c->h, x0 + 1, y0s, c->edge, p10);
                    fetch(c->src, c->ss, c->w, c->h, x0, y0s + 1, c->edge, p01);
                    fetch(c->src, c->ss, c->w, c->h, x0 + 1, y0s + 1, c->edge, p11);
                    for (ch = 0; ch < 4; ch++) {
                        float a = p00[ch] + (p10[ch] - p00[ch]) * tx;
                        float b = p01[ch] + (p11[ch] - p01[ch]) * tx;
                        acc[ch] += a + (b - a) * ty;
                    }
                }
            }
            {
                float *d = c->dst + (size_t)y * (size_t)c->ds + x * 4;
                for (ch = 0; ch < 4; ch++) d[ch] = acc[ch] * inv;
            }
        }
    }
}

API int blur_radial(const float *src, int ss, float *dst, int ds, int w, int h,
                    float amount, float cx, float cy, int edge, int threads)
{
    RadCtx ctx;
    if (!src || !dst) return -2;
    if (w < 1 || h < 1 || ss < w * 4 || ds < w * 4 || threads < 1) return -1;
    if (!isfinite(amount) || !isfinite(cx) || !isfinite(cy)) return -1;
    ctx.src = src; ctx.dst = dst; ctx.ss = ss; ctx.ds = ds;
    ctx.w = w; ctx.h = h; ctx.edge = edge; ctx.zoom = 0;
    ctx.cx = cx; ctx.cy = cy; ctx.amount = amount;
    ctx.samples = 16;
    parallel_rows(h, threads, rad_rows, &ctx);
    return 0;
}

API int blur_zoom(const float *src, int ss, float *dst, int ds, int w, int h,
                  float amount, float cx, float cy, int edge, int threads)
{
    RadCtx ctx;
    if (!src || !dst) return -2;
    if (w < 1 || h < 1 || ss < w * 4 || ds < w * 4 || threads < 1) return -1;
    if (!isfinite(amount) || !isfinite(cx) || !isfinite(cy)) return -1;
    ctx.src = src; ctx.dst = dst; ctx.ss = ss; ctx.ds = ds;
    ctx.w = w; ctx.h = h; ctx.edge = edge; ctx.zoom = 1;
    ctx.cx = cx; ctx.cy = cy; ctx.amount = amount;
    ctx.samples = 16;
    parallel_rows(h, threads, rad_rows, &ctx);
    return 0;
}

API int blur_unsharp(const float *src, int ss, float *dst, int ds, int w, int h,
                     float radius, float amount, int edge, int threads)
{
    float *tmp;
    int y, x, rc;
    if (!src || !dst) return -2;
    tmp = (float *)malloc((size_t)h * (size_t)w * 4 * sizeof(float));
    if (!tmp) return -6;
    rc = blur_gaussian(src, ss, tmp, w * 4, w, h, radius, edge, threads);
    if (rc != 0) { free(tmp); return rc; }
    for (y = 0; y < h; y++) {
        const float *s = src + (size_t)y * (size_t)ss;
        const float *b = tmp + (size_t)y * (size_t)w * 4;
        float *d = dst + (size_t)y * (size_t)ds;
        for (x = 0; x < w * 4; x++) d[x] = s[x] + amount * (s[x] - b[x]);
    }
    free(tmp);
    return 0;
}

API int blur_glow(const float *src, int ss, float *dst, int ds, int w, int h,
                  float threshold, float radius, float intensity, int edge, int threads)
{
    float *hi, *acc, *tmp;
    int y, x, pass, rc = 0;
    float radii[3];
    if (!src || !dst) return -2;
    hi = (float *)malloc((size_t)h * (size_t)w * 4 * sizeof(float));
    acc = (float *)calloc((size_t)h * (size_t)w * 4, sizeof(float));
    tmp = (float *)malloc((size_t)h * (size_t)w * 4 * sizeof(float));
    if (!hi || !acc || !tmp) { free(hi); free(acc); free(tmp); return -6; }
    for (y = 0; y < h; y++) {
        const float *s = src + (size_t)y * (size_t)ss;
        float *d = hi + (size_t)y * (size_t)w * 4;
        for (x = 0; x < w; x++) {
            float lum = 0.30f * s[x * 4] + 0.59f * s[x * 4 + 1] + 0.11f * s[x * 4 + 2];
            float k = (lum > threshold && s[x * 4 + 3] > 0.0f) ? 1.0f : 0.0f;
            d[x * 4] = s[x * 4] * k;
            d[x * 4 + 1] = s[x * 4 + 1] * k;
            d[x * 4 + 2] = s[x * 4 + 2] * k;
            d[x * 4 + 3] = s[x * 4 + 3] * k;
        }
    }
    radii[0] = radius * 0.5f; radii[1] = radius; radii[2] = radius * 2.0f;
    if (radii[0] < 0.1f) radii[0] = 0.1f;
    if (radii[2] > 500.0f) radii[2] = 500.0f;
    for (pass = 0; pass < 3; pass++) {
        rc = blur_gaussian(hi, w * 4, tmp, w * 4, w, h, radii[pass], edge, threads);
        if (rc != 0) break;
        for (y = 0; y < h * w * 4; y++) acc[y] += tmp[y];
    }
    if (rc == 0) {
        for (y = 0; y < h; y++) {
            const float *s = src + (size_t)y * (size_t)ss;
            float *d = dst + (size_t)y * (size_t)ds;
            float *g = acc + (size_t)y * (size_t)w * 4;
            for (x = 0; x < w * 4; x++) d[x] = s[x] + intensity * g[x] / 3.0f;
        }
    }
    free(hi); free(acc); free(tmp);
    return rc;
}

static void swapf(float *a, float *b)
{
    float t;
    if (*a > *b) { t = *a; *a = *b; *b = t; }
}

static float median9(float *p)
{
    swapf(&p[1], &p[2]); swapf(&p[4], &p[5]); swapf(&p[7], &p[8]);
    swapf(&p[0], &p[1]); swapf(&p[3], &p[4]); swapf(&p[6], &p[7]);
    swapf(&p[1], &p[2]); swapf(&p[4], &p[5]); swapf(&p[7], &p[8]);
    swapf(&p[0], &p[3]); swapf(&p[5], &p[8]); swapf(&p[4], &p[7]);
    swapf(&p[3], &p[6]); swapf(&p[1], &p[4]); swapf(&p[2], &p[5]);
    swapf(&p[4], &p[7]); swapf(&p[4], &p[2]); swapf(&p[6], &p[4]);
    swapf(&p[4], &p[2]);
    return p[4];
}

static float median25(float *p)
{
    /* Sort 25 values with insertion sort: n is tiny and this is still far faster than qsort. */
    int i, j;
    for (i = 1; i < 25; i++) {
        float v = p[i];
        j = i;
        while (j > 0 && p[j - 1] > v) { p[j] = p[j - 1]; j--; }
        p[j] = v;
    }
    return p[12];
}

typedef struct {
    const float *src; float *dst;
    int ss, ds, w, h, r, edge;
} MedCtx;

static void median_rows(void *v, int y0, int y1)
{
    MedCtx *c = (MedCtx *)v;
    int y, x, dx, dy, ch, n;
    int r = c->r;
    int side = 2 * r + 1;
    float buf[4][25];
    for (y = y0; y < y1; y++) {
        for (x = 0; x < c->w; x++) {
            float *d = c->dst + (size_t)y * (size_t)c->ds + x * 4;
            n = 0;
            for (dy = -r; dy <= r; dy++) {
                for (dx = -r; dx <= r; dx++) {
                    int xx = x + dx, yy = y + dy;
                    if (xx >= 0 && yy >= 0 && xx < c->w && yy < c->h) {
                        const float *p = c->src + (size_t)yy * (size_t)c->ss + xx * 4;
                        buf[0][n] = p[0]; buf[1][n] = p[1]; buf[2][n] = p[2]; buf[3][n] = p[3];
                    } else {
                        float p[4];
                        fetch(c->src, c->ss, c->w, c->h, xx, yy, c->edge, p);
                        buf[0][n] = p[0]; buf[1][n] = p[1]; buf[2][n] = p[2]; buf[3][n] = p[3];
                    }
                    n++;
                }
            }
            for (ch = 0; ch < 4; ch++) d[ch] = (side == 3) ? median9(buf[ch]) : median25(buf[ch]);
        }
    }
}

API int blur_median(const float *src, int ss, float *dst, int ds, int w, int h,
                    int ksize, int edge, int threads)
{
    MedCtx ctx;
    if (!src || !dst) return -2;
    if (w < 1 || h < 1 || ss < w * 4 || ds < w * 4 || threads < 1) return -1;
    if (ksize != 3 && ksize != 5) return -1;
    ctx.src = src; ctx.dst = dst; ctx.ss = ss; ctx.ds = ds;
    ctx.w = w; ctx.h = h; ctx.edge = edge; ctx.r = ksize / 2;
    parallel_rows(h, threads, median_rows, &ctx);
    return 0;
}
