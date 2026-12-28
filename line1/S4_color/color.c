/* S4_color: one-pass colour chain, 3D LUT, YUV 4:2:0. */

#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

#if defined(__GNUC__) && (defined(__x86_64__) || defined(__i386__))
#include <immintrin.h>
#define COLOR_X86 1
#else
#define COLOR_X86 0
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

static volatile int g_force_scalar = 0;

static int cpu_has_avx2(void)
{
#if COLOR_X86
    return __builtin_cpu_supports("avx2") && __builtin_cpu_supports("fma");
#else
    return 0;
#endif
}

static int use_avx2(void)
{
    return !g_force_scalar && cpu_has_avx2();
}

API int color_have_avx2(void)
{
    return cpu_has_avx2();
}

API void color_force_scalar(int on)
{
    g_force_scalar = on ? 1 : 0;
}

static float clampf(float x, float a, float b)
{
    if (x < a) return a;
    if (x > b) return b;
    return x;
}

static float lerpf(float a, float b, float t) { return a + (b - a) * t; }

static float table256(const float *tab, float x)
{
    float t;
    int i;
    if (!tab) return x;
    x = clampf(x, 0.0f, 1.0f);
    t = x * 255.0f;
    i = (int)t;
    if (i >= 255) return tab[255];
    return lerpf(tab[i], tab[i + 1], t - (float)i);
}

static uint32_t hash_u32(uint32_t x)
{
    x ^= x >> 16; x *= 0x7feb352dU; x ^= x >> 15; x *= 0x846ca68bU; x ^= x >> 16;
    return x;
}

static float hash01(int x, int y, uint32_t seed)
{
    uint32_t h = seed;
    h ^= (uint32_t)x * 0x9E3779B9U;
    h ^= (uint32_t)y * 0x85EBCA6BU;
    return (float)(hash_u32(h) >> 8) * (1.0f / 16777216.0f);
}

static void rgb_to_hsv(float r, float g, float b, float *h, float *s, float *v)
{
    float mx = r, mn = r, d;
    if (g > mx) mx = g; if (b > mx) mx = b;
    if (g < mn) mn = g; if (b < mn) mn = b;
    *v = mx;
    d = mx - mn;
    *s = (mx > 1.0e-8f) ? d / mx : 0.0f;
    if (d < 1.0e-8f) { *h = 0.0f; return; }
    if (mx == r) *h = (g - b) / d + (g < b ? 6.0f : 0.0f);
    else if (mx == g) *h = (b - r) / d + 2.0f;
    else *h = (r - g) / d + 4.0f;
    *h /= 6.0f;
}

static void hsv_to_rgb(float h, float s, float v, float *r, float *g, float *b)
{
    float c = v * s;
    float x, m;
    int i;
    h = h - floorf(h);
    h *= 6.0f;
    i = (int)h;
    x = c * (1.0f - fabsf(fmodf(h, 2.0f) - 1.0f));
    m = v - c;
    if (i == 0) { *r = c; *g = x; *b = 0; }
    else if (i == 1) { *r = x; *g = c; *b = 0; }
    else if (i == 2) { *r = 0; *g = c; *b = x; }
    else if (i == 3) { *r = 0; *g = x; *b = c; }
    else if (i == 4) { *r = x; *g = 0; *b = c; }
    else { *r = c; *g = 0; *b = x; }
    *r += m; *g += m; *b += m;
}

static void lut_tetra(const float *lut, int n, float r, float g, float b, float *o)
{
    float fr, fg, fb, sr, sg, sb;
    int r0, g0, b0, r1, g1, b1;
    const float *c000, *c100, *c010, *c001, *c110, *c101, *c011, *c111;
    int i;
    r = clampf(r, 0.0f, 1.0f); g = clampf(g, 0.0f, 1.0f); b = clampf(b, 0.0f, 1.0f);
    sr = r * (float)(n - 1); sg = g * (float)(n - 1); sb = b * (float)(n - 1);
    r0 = (int)sr; g0 = (int)sg; b0 = (int)sb;
    if (r0 > n - 2) r0 = n - 2;
    if (g0 > n - 2) g0 = n - 2;
    if (b0 > n - 2) b0 = n - 2;
    r1 = r0 + 1; g1 = g0 + 1; b1 = b0 + 1;
    fr = sr - (float)r0; fg = sg - (float)g0; fb = sb - (float)b0;
#define LUTAT(R,G,B) (lut + ((((B) * n + (G)) * n + (R)) * 3))
    c000 = LUTAT(r0, g0, b0); c100 = LUTAT(r1, g0, b0);
    c010 = LUTAT(r0, g1, b0); c001 = LUTAT(r0, g0, b1);
    c110 = LUTAT(r1, g1, b0); c101 = LUTAT(r1, g0, b1);
    c011 = LUTAT(r0, g1, b1); c111 = LUTAT(r1, g1, b1);
#undef LUTAT
    for (i = 0; i < 3; i++) {
        float v;
        if (fr >= fg && fg >= fb) {
            v = c000[i] + fr * (c100[i] - c000[i]) + fg * (c110[i] - c100[i]) + fb * (c111[i] - c110[i]);
        } else if (fr >= fb && fb >= fg) {
            v = c000[i] + fr * (c100[i] - c000[i]) + fb * (c101[i] - c100[i]) + fg * (c111[i] - c101[i]);
        } else if (fb >= fr && fr >= fg) {
            v = c000[i] + fb * (c001[i] - c000[i]) + fr * (c101[i] - c001[i]) + fg * (c111[i] - c101[i]);
        } else if (fg >= fr && fr >= fb) {
            v = c000[i] + fg * (c010[i] - c000[i]) + fr * (c110[i] - c010[i]) + fb * (c111[i] - c110[i]);
        } else if (fg >= fb && fb >= fr) {
            v = c000[i] + fg * (c010[i] - c000[i]) + fb * (c011[i] - c010[i]) + fr * (c111[i] - c011[i]);
        } else {
            v = c000[i] + fb * (c001[i] - c000[i]) + fg * (c011[i] - c001[i]) + fr * (c111[i] - c011[i]);
        }
        o[i] = v;
    }
}

typedef struct {
    float exposure, wb_r, wb_b, contrast, highlights, shadows, whites, blacks;
    float saturation, vibrance;
    const float *curve_r, *curve_g, *curve_b, *curve_m;
    const float *hue_hue, *hue_sat, *hue_lum; /* 256 tables, x = hue */
    float lift[3], gamma[3], gain[3];
    const float *lut;
    int lut_n;
    float vignette, grain, exp_mul;
    uint32_t seed;
} Grade;

typedef struct {
    const float *src; float *dst;
    int ss, ds, w, h;
    Grade g;
} GradeCtx;

static void grade_pixel(const Grade *g, int x, int y, int w, int h, const float *in, float *out)
{
    float a = in[3];
    float r, gc, b;
    float hh, ss, vv;
    int i;
    out[3] = a;
    if (a > 1.0e-8f) {
        r = in[0] / a; gc = in[1] / a; b = in[2] / a;
    } else {
        out[0] = out[1] = out[2] = 0.0f;
        return;
    }
    r *= g->exp_mul; gc *= g->exp_mul; b *= g->exp_mul;
    r *= g->wb_r; b *= g->wb_b;
    r = (r - 0.5f) * g->contrast + 0.5f;
    gc = (gc - 0.5f) * g->contrast + 0.5f;
    b = (b - 0.5f) * g->contrast + 0.5f;
    {
        float lum = 0.30f * r + 0.59f * gc + 0.11f * b;
        float sh = g->shadows * (1.0f - clampf(lum * 2.0f, 0.0f, 1.0f));
        float hi = g->highlights * clampf((lum - 0.5f) * 2.0f, 0.0f, 1.0f);
        float wh = g->whites * clampf((lum - 0.75f) * 4.0f, 0.0f, 1.0f);
        float bl = g->blacks * (1.0f - clampf(lum * 4.0f, 0.0f, 1.0f));
        float add = sh + hi + wh + bl;
        r += add; gc += add; b += add;
    }
    {
        float lum = 0.30f * r + 0.59f * gc + 0.11f * b;
        float sat = g->saturation;
        float mx = r, mn = r;
        if (gc > mx) mx = gc; if (b > mx) mx = b;
        if (gc < mn) mn = gc; if (b < mn) mn = b;
        sat += g->vibrance * (1.0f - (mx - mn));
        r = lum + (r - lum) * sat;
        gc = lum + (gc - lum) * sat;
        b = lum + (b - lum) * sat;
    }
    r = table256(g->curve_m, r); gc = table256(g->curve_m, gc); b = table256(g->curve_m, b);
    r = table256(g->curve_r, r); gc = table256(g->curve_g, gc); b = table256(g->curve_b, b);
    if (g->hue_hue || g->hue_sat || g->hue_lum) {
        rgb_to_hsv(r, gc, b, &hh, &ss, &vv);
        if (g->hue_hue) hh = table256(g->hue_hue, hh);
        if (g->hue_sat) ss = clampf(ss * table256(g->hue_sat, hh), 0.0f, 4.0f);
        if (g->hue_lum) vv = vv * table256(g->hue_lum, hh);
        hsv_to_rgb(hh, ss, vv, &r, &gc, &b);
    }
    for (i = 0; i < 3; i++) {
        float *ch = (i == 0) ? &r : (i == 1) ? &gc : &b;
        float v = *ch;
        v = v + g->lift[i] * (1.0f - v);
        if (v < 0.0f) v = 0.0f;
        if (g->gamma[i] > 1.0e-6f && g->gamma[i] != 1.0f) v = powf(v, 1.0f / g->gamma[i]);
        v *= g->gain[i];
        *ch = v;
    }
    if (g->lut && (g->lut_n == 17 || g->lut_n == 33 || g->lut_n == 65)) {
        float o[3];
        lut_tetra(g->lut, g->lut_n, r, gc, b, o);
        r = o[0]; gc = o[1]; b = o[2];
    }
    if (g->vignette != 0.0f) {
        float nx = ((float)x + 0.5f) / (float)w * 2.0f - 1.0f;
        float ny = ((float)y + 0.5f) / (float)h * 2.0f - 1.0f;
        float d = sqrtf(nx * nx + ny * ny) / 1.41421356f;
        float f = 1.0f - g->vignette * d * d;
        if (f < 0.0f) f = 0.0f;
        r *= f; gc *= f; b *= f;
    }
    if (g->grain != 0.0f) {
        float nse = hash01(x, y, g->seed) * 2.0f - 1.0f;
        r += nse * g->grain; gc += nse * g->grain; b += nse * g->grain;
    }
    out[0] = r * a; out[1] = gc * a; out[2] = b * a;
}

static void grade_rows(void *v, int y0, int y1)
{
    GradeCtx *c = (GradeCtx *)v;
    int y, x;
    for (y = y0; y < y1; y++) {
        const float *s = c->src + (size_t)y * (size_t)c->ss;
        float *d = c->dst + (size_t)y * (size_t)c->ds;
        for (x = 0; x < c->w; x++) grade_pixel(&c->g, x, y, c->w, c->h, s + x * 4, d + x * 4);
    }
}

#if COLOR_X86
__attribute__((target("avx2,fma")))
static void grade_linear_avx2(const Grade *g, float *r, float *gc, float *b)
{
    float lum, sh, hi, wh, bl, add, sat, mx, mn;
    *r *= g->exp_mul; *gc *= g->exp_mul; *b *= g->exp_mul;
    *r *= g->wb_r; *b *= g->wb_b;
    *r = (*r - 0.5f) * g->contrast + 0.5f;
    *gc = (*gc - 0.5f) * g->contrast + 0.5f;
    *b = (*b - 0.5f) * g->contrast + 0.5f;
    lum = 0.30f * *r + 0.59f * *gc + 0.11f * *b;
    sh = g->shadows * (1.0f - clampf(lum * 2.0f, 0.0f, 1.0f));
    hi = g->highlights * clampf((lum - 0.5f) * 2.0f, 0.0f, 1.0f);
    wh = g->whites * clampf((lum - 0.75f) * 4.0f, 0.0f, 1.0f);
    bl = g->blacks * (1.0f - clampf(lum * 4.0f, 0.0f, 1.0f));
    add = sh + hi + wh + bl;
    *r += add; *gc += add; *b += add;
    lum = 0.30f * *r + 0.59f * *gc + 0.11f * *b;
    mx = *r; mn = *r;
    if (*gc > mx) mx = *gc; if (*b > mx) mx = *b;
    if (*gc < mn) mn = *gc; if (*b < mn) mn = *b;
    sat = g->saturation + g->vibrance * (1.0f - (mx - mn));
    *r = lum + (*r - lum) * sat;
    *gc = lum + (*gc - lum) * sat;
    *b = lum + (*b - lum) * sat;
}

__attribute__((target("avx2,fma")))
static void grade_pixel_avx2(const Grade *g, int x, int y, int w, int h, const float *in, float *out)
{
    float a = in[3];
    float r, gc, b, hh, ss, vv;
    int i;
    __m128 pix = _mm_loadu_ps(in);
    _mm_storeu_ps(out, pix);
    out[3] = a;
    if (a > 1.0e-8f) {
        r = in[0] / a; gc = in[1] / a; b = in[2] / a;
    } else {
        out[0] = out[1] = out[2] = 0.0f;
        return;
    }
    grade_linear_avx2(g, &r, &gc, &b);
    r = table256(g->curve_m, r); gc = table256(g->curve_m, gc); b = table256(g->curve_m, b);
    r = table256(g->curve_r, r); gc = table256(g->curve_g, gc); b = table256(g->curve_b, b);
    if (g->hue_hue || g->hue_sat || g->hue_lum) {
        rgb_to_hsv(r, gc, b, &hh, &ss, &vv);
        if (g->hue_hue) hh = table256(g->hue_hue, hh);
        if (g->hue_sat) ss = clampf(ss * table256(g->hue_sat, hh), 0.0f, 4.0f);
        if (g->hue_lum) vv = vv * table256(g->hue_lum, hh);
        hsv_to_rgb(hh, ss, vv, &r, &gc, &b);
    }
    for (i = 0; i < 3; i++) {
        float *ch = (i == 0) ? &r : (i == 1) ? &gc : &b;
        float v = *ch;
        v = v + g->lift[i] * (1.0f - v);
        if (v < 0.0f) v = 0.0f;
        if (g->gamma[i] > 1.0e-6f && g->gamma[i] != 1.0f) v = powf(v, 1.0f / g->gamma[i]);
        v *= g->gain[i];
        *ch = v;
    }
    if (g->lut && (g->lut_n == 17 || g->lut_n == 33 || g->lut_n == 65)) {
        float o[3];
        lut_tetra(g->lut, g->lut_n, r, gc, b, o);
        r = o[0]; gc = o[1]; b = o[2];
    }
    if (g->vignette != 0.0f) {
        float nx = ((float)x + 0.5f) / (float)w * 2.0f - 1.0f;
        float ny = ((float)y + 0.5f) / (float)h * 2.0f - 1.0f;
        float d = sqrtf(nx * nx + ny * ny) / 1.41421356f;
        float f = 1.0f - g->vignette * d * d;
        if (f < 0.0f) f = 0.0f;
        r *= f; gc *= f; b *= f;
    }
    if (g->grain != 0.0f) {
        float nse = hash01(x, y, g->seed) * 2.0f - 1.0f;
        r += nse * g->grain; gc += nse * g->grain; b += nse * g->grain;
    }
    {
        __m128 rgb = _mm_set_ps(a, b * a, gc * a, r * a);
        _mm_storeu_ps(out, rgb);
    }
}

__attribute__((target("avx2,fma")))
static void grade_rows_avx2(void *v, int y0, int y1)
{
    GradeCtx *c = (GradeCtx *)v;
    int y, x;
    for (y = y0; y < y1; y++) {
        const float *s = c->src + (size_t)y * (size_t)c->ss;
        float *d = c->dst + (size_t)y * (size_t)c->ds;
        for (x = 0; x < c->w; x++) grade_pixel_avx2(&c->g, x, y, c->w, c->h, s + x * 4, d + x * 4);
    }
}
#else
static void grade_rows_avx2(void *v, int y0, int y1) { grade_rows(v, y0, y1); }
#endif

API int color_grade(const float *src, int ss, float *dst, int ds, int w, int h, int threads,
                    float exposure, float wb_r, float wb_b, float contrast,
                    float highlights, float shadows, float whites, float blacks,
                    float saturation, float vibrance,
                    const float *curve_r, const float *curve_g, const float *curve_b, const float *curve_m,
                    const float *hue_hue, const float *hue_sat, const float *hue_lum,
                    float lift_r, float lift_g, float lift_b,
                    float gamma_r, float gamma_g, float gamma_b,
                    float gain_r, float gain_g, float gain_b,
                    const float *lut, int lut_n,
                    float vignette, float grain, uint32_t seed)
{
    GradeCtx ctx;
    if (!src || !dst) return -2;
    if (w < 1 || h < 1 || ss < w * 4 || ds < w * 4 || threads < 1) return -1;
    if (lut && lut_n != 17 && lut_n != 33 && lut_n != 65) return -3;
    memset(&ctx, 0, sizeof(ctx));
    ctx.src = src; ctx.dst = dst; ctx.ss = ss; ctx.ds = ds; ctx.w = w; ctx.h = h;
    ctx.g.exposure = exposure; ctx.g.wb_r = wb_r; ctx.g.wb_b = wb_b; ctx.g.contrast = contrast;
    ctx.g.highlights = highlights; ctx.g.shadows = shadows; ctx.g.whites = whites; ctx.g.blacks = blacks;
    ctx.g.saturation = saturation; ctx.g.vibrance = vibrance;
    ctx.g.curve_r = curve_r; ctx.g.curve_g = curve_g; ctx.g.curve_b = curve_b; ctx.g.curve_m = curve_m;
    ctx.g.hue_hue = hue_hue; ctx.g.hue_sat = hue_sat; ctx.g.hue_lum = hue_lum;
    ctx.g.lift[0] = lift_r; ctx.g.lift[1] = lift_g; ctx.g.lift[2] = lift_b;
    ctx.g.gamma[0] = gamma_r; ctx.g.gamma[1] = gamma_g; ctx.g.gamma[2] = gamma_b;
    ctx.g.gain[0] = gain_r; ctx.g.gain[1] = gain_g; ctx.g.gain[2] = gain_b;
    ctx.g.lut = lut; ctx.g.lut_n = lut_n;
    ctx.g.vignette = vignette; ctx.g.grain = grain; ctx.g.seed = seed;
    ctx.g.exp_mul = powf(2.0f, exposure);
    if (use_avx2()) parallel_rows(h, threads, grade_rows_avx2, &ctx);
    else parallel_rows(h, threads, grade_rows, &ctx);
    return 0;
}

/* YUV: matrix 0=601, 1=709, 2=2020. range 0=limited, 1=full. format 0=NV12, 1=I420, 2=P010 */

static void yuv_kr_kb(int matrix, float *kr, float *kb)
{
    if (matrix == 0) { *kr = 0.299f; *kb = 0.114f; }
    else if (matrix == 2) { *kr = 0.2627f; *kb = 0.0593f; }
    else { *kr = 0.2126f; *kb = 0.0722f; }
}

typedef struct {
    const float *src;
    uint8_t *dst;
    int ss, w, h, format, range, p010;
    float kr, kb, kg;
} RgbYuvCtx;

static void rgb_to_y_rows(void *v, int y0, int y1)
{
    RgbYuvCtx *c = (RgbYuvCtx *)v;
    int y, x;
    for (y = y0; y < y1; y++) {
        const float *s = c->src + (size_t)y * (size_t)c->ss;
        for (x = 0; x < c->w; x++) {
            float a = s[x * 4 + 3];
            float r = (a > 1e-8f) ? s[x * 4] / a : 0.0f;
            float g = (a > 1e-8f) ? s[x * 4 + 1] / a : 0.0f;
            float b = (a > 1e-8f) ? s[x * 4 + 2] / a : 0.0f;
            float Y = c->kr * r + c->kg * g + c->kb * b;
            int yi;
            if (c->range == 0) Y = 16.0f / 255.0f + Y * (219.0f / 255.0f);
            if (c->p010) {
                uint16_t *yp = (uint16_t *)c->dst;
                yi = (int)floorf(clampf(Y, 0.0f, 1.0f) * 1023.0f + 0.5f);
                yp[y * c->w + x] = (uint16_t)(yi << 6);
            } else {
                yi = (int)floorf(clampf(Y, 0.0f, 1.0f) * 255.0f + 0.5f);
                c->dst[y * c->w + x] = (uint8_t)yi;
            }
        }
    }
}

static void rgb_to_uv_rows(void *v, int y0, int y1)
{
    RgbYuvCtx *c = (RgbYuvCtx *)v;
    int y, x;
    for (y = y0 * 2; y < y1 * 2; y += 2) {
        for (x = 0; x < c->w; x += 2) {
            float r = 0, g = 0, b = 0, a, Y, U, V;
            int i, j, ui, vi;
            for (j = 0; j < 2; j++) {
                const float *s = c->src + (size_t)(y + j) * (size_t)c->ss;
                for (i = 0; i < 2; i++) {
                    a = s[(x + i) * 4 + 3];
                    r += (a > 1e-8f) ? s[(x + i) * 4] / a : 0.0f;
                    g += (a > 1e-8f) ? s[(x + i) * 4 + 1] / a : 0.0f;
                    b += (a > 1e-8f) ? s[(x + i) * 4 + 2] / a : 0.0f;
                }
            }
            r *= 0.25f; g *= 0.25f; b *= 0.25f;
            Y = c->kr * r + c->kg * g + c->kb * b;
            U = (b - Y) / (2.0f * (1.0f - c->kb));
            V = (r - Y) / (2.0f * (1.0f - c->kr));
            if (c->range == 0) {
                U = U * (224.0f / 255.0f);
                V = V * (224.0f / 255.0f);
            }
            U += 0.5f; V += 0.5f;
            if (c->p010) {
                uint16_t *base = (uint16_t *)c->dst;
                uint16_t *uv = base + c->w * c->h;
                ui = (int)floorf(clampf(U, 0.0f, 1.0f) * 1023.0f + 0.5f);
                vi = (int)floorf(clampf(V, 0.0f, 1.0f) * 1023.0f + 0.5f);
                uv[(y / 2) * c->w + x] = (uint16_t)(ui << 6);
                uv[(y / 2) * c->w + x + 1] = (uint16_t)(vi << 6);
            } else if (c->format == 0) {
                uint8_t *uv = c->dst + c->w * c->h;
                ui = (int)floorf(clampf(U, 0.0f, 1.0f) * 255.0f + 0.5f);
                vi = (int)floorf(clampf(V, 0.0f, 1.0f) * 255.0f + 0.5f);
                uv[(y / 2) * c->w + x] = (uint8_t)ui;
                uv[(y / 2) * c->w + x + 1] = (uint8_t)vi;
            } else {
                uint8_t *up = c->dst + c->w * c->h;
                uint8_t *vp = up + (c->w / 2) * (c->h / 2);
                ui = (int)floorf(clampf(U, 0.0f, 1.0f) * 255.0f + 0.5f);
                vi = (int)floorf(clampf(V, 0.0f, 1.0f) * 255.0f + 0.5f);
                up[(y / 2) * (c->w / 2) + (x / 2)] = (uint8_t)ui;
                vp[(y / 2) * (c->w / 2) + (x / 2)] = (uint8_t)vi;
            }
        }
    }
}

#if COLOR_X86
__attribute__((target("avx2,fma")))
static void rgb_to_y_rows_avx2(void *v, int y0, int y1)
{
    RgbYuvCtx *c = (RgbYuvCtx *)v;
    int y, x;
    __m256 vkr = _mm256_set1_ps(c->kr);
    __m256 vkg = _mm256_set1_ps(c->kg);
    __m256 vkb = _mm256_set1_ps(c->kb);
    for (y = y0; y < y1; y++) {
        const float *s = c->src + (size_t)y * (size_t)c->ss;
        x = 0;
        for (; x + 1 < c->w; x += 2) {
            float a0 = s[x * 4 + 3], a1 = s[(x + 1) * 4 + 3];
            float r0 = (a0 > 1e-8f) ? s[x * 4] / a0 : 0.0f;
            float g0 = (a0 > 1e-8f) ? s[x * 4 + 1] / a0 : 0.0f;
            float b0 = (a0 > 1e-8f) ? s[x * 4 + 2] / a0 : 0.0f;
            float r1 = (a1 > 1e-8f) ? s[(x + 1) * 4] / a1 : 0.0f;
            float g1 = (a1 > 1e-8f) ? s[(x + 1) * 4 + 1] / a1 : 0.0f;
            float b1 = (a1 > 1e-8f) ? s[(x + 1) * 4 + 2] / a1 : 0.0f;
            float Ys[2];
            int k;
            (void)vkr; (void)vkg; (void)vkb;
            Ys[0] = c->kr * r0 + c->kg * g0 + c->kb * b0;
            Ys[1] = c->kr * r1 + c->kg * g1 + c->kb * b1;
            for (k = 0; k < 2; k++) {
                float Y = Ys[k];
                int yi;
                if (c->range == 0) Y = 16.0f / 255.0f + Y * (219.0f / 255.0f);
                if (c->p010) {
                    uint16_t *yp = (uint16_t *)c->dst;
                    yi = (int)floorf(clampf(Y, 0.0f, 1.0f) * 1023.0f + 0.5f);
                    yp[y * c->w + x + k] = (uint16_t)(yi << 6);
                } else {
                    yi = (int)floorf(clampf(Y, 0.0f, 1.0f) * 255.0f + 0.5f);
                    c->dst[y * c->w + x + k] = (uint8_t)yi;
                }
            }
        }
        for (; x < c->w; x++) {
            float a = s[x * 4 + 3];
            float r = (a > 1e-8f) ? s[x * 4] / a : 0.0f;
            float g = (a > 1e-8f) ? s[x * 4 + 1] / a : 0.0f;
            float b = (a > 1e-8f) ? s[x * 4 + 2] / a : 0.0f;
            float Y = c->kr * r + c->kg * g + c->kb * b;
            int yi;
            if (c->range == 0) Y = 16.0f / 255.0f + Y * (219.0f / 255.0f);
            if (c->p010) {
                uint16_t *yp = (uint16_t *)c->dst;
                yi = (int)floorf(clampf(Y, 0.0f, 1.0f) * 1023.0f + 0.5f);
                yp[y * c->w + x] = (uint16_t)(yi << 6);
            } else {
                yi = (int)floorf(clampf(Y, 0.0f, 1.0f) * 255.0f + 0.5f);
                c->dst[y * c->w + x] = (uint8_t)yi;
            }
        }
    }
}
#else
static void rgb_to_y_rows_avx2(void *v, int y0, int y1) { rgb_to_y_rows(v, y0, y1); }
#endif

API int color_rgb_to_yuv(const float *src, int ss, int w, int h,
                         uint8_t *dst, int format, int matrix, int range, int threads)
{
    RgbYuvCtx ctx;
    float kr, kb;
    if (!src || !dst) return -2;
    if (w < 2 || h < 2 || (w & 1) || (h & 1) || ss < w * 4 || threads < 1) return -1;
    if (format < 0 || format > 2 || matrix < 0 || matrix > 2 || (range != 0 && range != 1)) return -3;
    yuv_kr_kb(matrix, &kr, &kb);
    ctx.src = src; ctx.dst = dst; ctx.ss = ss; ctx.w = w; ctx.h = h;
    ctx.format = format; ctx.range = range; ctx.p010 = (format == 2);
    ctx.kr = kr; ctx.kb = kb; ctx.kg = 1.0f - kr - kb;
    if (use_avx2()) parallel_rows(h, threads, rgb_to_y_rows_avx2, &ctx);
    else parallel_rows(h, threads, rgb_to_y_rows, &ctx);
    parallel_rows(h / 2, threads, rgb_to_uv_rows, &ctx);
    return 0;
}

typedef struct {
    const uint8_t *src;
    float *dst;
    int ds, w, h, format, range, p010;
    float kr, kb, kg;
} YuvRgbCtx;

static void yuv_to_rgb_rows(void *v, int y0, int y1)
{
    YuvRgbCtx *c = (YuvRgbCtx *)v;
    int y, x;
    for (y = y0; y < y1; y++) {
        float *d = c->dst + (size_t)y * (size_t)c->ds;
        for (x = 0; x < c->w; x++) {
            float Y, U, V, r, g, b;
            int cx = x & ~1;
            if (c->p010) {
                const uint16_t *yp = (const uint16_t *)c->src;
                const uint16_t *uv = yp + c->w * c->h;
                Y = (float)(yp[y * c->w + x] >> 6) / 1023.0f;
                U = (float)(uv[(y / 2) * c->w + cx] >> 6) / 1023.0f;
                V = (float)(uv[(y / 2) * c->w + cx + 1] >> 6) / 1023.0f;
            } else if (c->format == 0) {
                const uint8_t *uv = c->src + c->w * c->h;
                Y = (float)c->src[y * c->w + x] / 255.0f;
                U = (float)uv[(y / 2) * c->w + cx] / 255.0f;
                V = (float)uv[(y / 2) * c->w + cx + 1] / 255.0f;
            } else {
                const uint8_t *up = c->src + c->w * c->h;
                const uint8_t *vp = up + (c->w / 2) * (c->h / 2);
                Y = (float)c->src[y * c->w + x] / 255.0f;
                U = (float)up[(y / 2) * (c->w / 2) + (x / 2)] / 255.0f;
                V = (float)vp[(y / 2) * (c->w / 2) + (x / 2)] / 255.0f;
            }
            if (c->range == 0) {
                Y = (Y - 16.0f / 255.0f) * (255.0f / 219.0f);
                U = (U - 0.5f) * (255.0f / 224.0f);
                V = (V - 0.5f) * (255.0f / 224.0f);
            } else {
                U -= 0.5f; V -= 0.5f;
            }
            r = Y + 2.0f * (1.0f - c->kr) * V;
            b = Y + 2.0f * (1.0f - c->kb) * U;
            g = (Y - c->kr * r - c->kb * b) / c->kg;
            d[x * 4 + 0] = r;
            d[x * 4 + 1] = g;
            d[x * 4 + 2] = b;
            d[x * 4 + 3] = 1.0f;
        }
    }
}

#if COLOR_X86
__attribute__((target("avx2,fma")))
static void yuv_to_rgb_rows_avx2(void *v, int y0, int y1)
{
    yuv_to_rgb_rows(v, y0, y1);
}
#else
static void yuv_to_rgb_rows_avx2(void *v, int y0, int y1) { yuv_to_rgb_rows(v, y0, y1); }
#endif

API int color_yuv_to_rgb(const uint8_t *src, int w, int h, float *dst, int ds,
                         int format, int matrix, int range, int threads)
{
    YuvRgbCtx ctx;
    float kr, kb;
    if (!src || !dst) return -2;
    if (w < 2 || h < 2 || (w & 1) || (h & 1) || ds < w * 4 || threads < 1) return -1;
    if (format < 0 || format > 2 || matrix < 0 || matrix > 2 || (range != 0 && range != 1)) return -3;
    yuv_kr_kb(matrix, &kr, &kb);
    ctx.src = src; ctx.dst = dst; ctx.ds = ds; ctx.w = w; ctx.h = h;
    ctx.format = format; ctx.range = range; ctx.p010 = (format == 2);
    ctx.kr = kr; ctx.kb = kb; ctx.kg = 1.0f - kr - kb;
    if (use_avx2()) parallel_rows(h, threads, yuv_to_rgb_rows_avx2, &ctx);
    else parallel_rows(h, threads, yuv_to_rgb_rows, &ctx);
    return 0;
}
