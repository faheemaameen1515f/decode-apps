/* S1_pixels: conversions and 38 blend modes. Plain C11, AVX2 at run time. */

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

#define MODE_COUNT 38
#define SRGB_TAB 8192
#define ALPHA_EPS 1.0e-8f

enum {
    MODE_NORMAL = 0,
    MODE_DISSOLVE,
    MODE_DANCING_DISSOLVE,
    MODE_DARKEN,
    MODE_MULTIPLY,
    MODE_COLOR_BURN,
    MODE_CLASSIC_COLOR_BURN,
    MODE_LINEAR_BURN,
    MODE_DARKER_COLOR,
    MODE_ADD,
    MODE_LIGHTEN,
    MODE_SCREEN,
    MODE_COLOR_DODGE,
    MODE_CLASSIC_COLOR_DODGE,
    MODE_LINEAR_DODGE,
    MODE_LIGHTER_COLOR,
    MODE_OVERLAY,
    MODE_SOFT_LIGHT,
    MODE_HARD_LIGHT,
    MODE_LINEAR_LIGHT,
    MODE_VIVID_LIGHT,
    MODE_PIN_LIGHT,
    MODE_HARD_MIX,
    MODE_DIFFERENCE,
    MODE_CLASSIC_DIFFERENCE,
    MODE_EXCLUSION,
    MODE_SUBTRACT,
    MODE_DIVIDE,
    MODE_HUE,
    MODE_SATURATION,
    MODE_COLOR,
    MODE_LUMINOSITY,
    MODE_STENCIL_ALPHA,
    MODE_STENCIL_LUMA,
    MODE_SILHOUETTE_ALPHA,
    MODE_SILHOUETTE_LUMA,
    MODE_ALPHA_ADD,
    MODE_LUMINESCENT_PREMUL
};

static float g_srgb_to_lin[SRGB_TAB + 1];
static float g_lin_to_srgb[SRGB_TAB + 1];
static int g_tables_ready = 0;

#ifdef _WIN32
static INIT_ONCE g_tables_once = INIT_ONCE_STATIC_INIT;
#else
static pthread_once_t g_tables_once = PTHREAD_ONCE_INIT;
#endif

static volatile int g_force_scalar = 0;

static float clampf(float x, float lo, float hi)
{
    if (x < lo) return lo;
    if (x > hi) return hi;
    return x;
}

static float srgb_to_lin_exact(float c)
{
    if (c <= 0.0f) return 0.0f;
    if (c >= 1.0f) return 1.0f;
    if (c <= 0.04045f) return c / 12.92f;
    return powf((c + 0.055f) / 1.055f, 2.4f);
}

static float lin_to_srgb_exact(float c)
{
    if (c <= 0.0f) return 0.0f;
    if (c >= 1.0f) return 1.0f;
    if (c <= 0.0031308f) return 12.92f * c;
    return 1.055f * powf(c, 1.0f / 2.4f) - 0.055f;
}

static void fill_tables(void)
{
    int i;
    for (i = 0; i <= SRGB_TAB; i++) {
        float x = (float)i / (float)SRGB_TAB;
        g_srgb_to_lin[i] = srgb_to_lin_exact(x);
        g_lin_to_srgb[i] = lin_to_srgb_exact(x);
    }
    g_tables_ready = 1;
}

#ifdef _WIN32
static BOOL CALLBACK tables_once_cb(PINIT_ONCE once, PVOID param, PVOID *ctx)
{
    (void)once;
    (void)param;
    (void)ctx;
    fill_tables();
    return TRUE;
}
static void init_tables(void)
{
    InitOnceExecuteOnce(&g_tables_once, tables_once_cb, NULL, NULL);
}
#else
static void init_tables(void)
{
    pthread_once(&g_tables_once, fill_tables);
}
#endif

static float table_lerp(const float *tab, float x)
{
    float t, f;
    int i;
    if (!(x > 0.0f)) return 0.0f;
    if (x >= 1.0f) return 1.0f;
    t = x * (float)SRGB_TAB;
    i = (int)t;
    if (i >= SRGB_TAB) return tab[SRGB_TAB];
    f = t - (float)i;
    return tab[i] + (tab[i + 1] - tab[i]) * f;
}

static float srgb_to_lin_fast(float c)
{
    if (c <= 0.0f || c >= 1.0f) return srgb_to_lin_exact(c);
    return table_lerp(g_srgb_to_lin, c);
}

static float lin_to_srgb_fast(float c)
{
    if (c <= 0.0f || c >= 1.0f) return lin_to_srgb_exact(c);
    return table_lerp(g_lin_to_srgb, c);
}

static int cpu_has_avx2(void)
{
#if defined(__GNUC__) && (defined(__x86_64__) || defined(__i386__))
    return __builtin_cpu_supports("avx2") && __builtin_cpu_supports("fma");
#else
    return 0;
#endif
}

static int use_avx2(void)
{
    return !g_force_scalar && cpu_has_avx2();
}

API int pixels_have_avx2(void)
{
    return cpu_has_avx2();
}

API void pixels_force_scalar(int on)
{
    g_force_scalar = on ? 1 : 0;
}

typedef void (*row_fn)(void *ctx, int y0, int y1);

#define POOL_MAX 64

typedef struct {
    row_fn fn;
    void *ctx;
    int y0;
    int y1;
} PoolSlice;

static struct {
#ifdef _WIN32
    CRITICAL_SECTION call_lock;
    CRITICAL_SECTION lock;
    HANDLE wake[POOL_MAX];
    HANDLE done;
    HANDLE workers[POOL_MAX];
#else
    pthread_mutex_t call_lock;
    pthread_mutex_t lock;
    pthread_cond_t wake;
    pthread_cond_t done;
    pthread_t workers[POOL_MAX];
#endif
    int started;
    int stop;
    int nworkers;
    int generation;
    int finished;
    int job_extra;
    PoolSlice slices[POOL_MAX];
} g_pool;

#ifdef _WIN32
static INIT_ONCE g_pool_once = INIT_ONCE_STATIC_INIT;
static BOOL CALLBACK pool_once_cb(PINIT_ONCE once, PVOID param, PVOID *ctx)
{
    (void)once; (void)param; (void)ctx;
    InitializeCriticalSection(&g_pool.call_lock);
    InitializeCriticalSection(&g_pool.lock);
    g_pool.done = CreateEvent(NULL, TRUE, FALSE, NULL);
    g_pool.started = 1;
    return TRUE;
}
static void pool_init(void)
{
    InitOnceExecuteOnce(&g_pool_once, pool_once_cb, NULL, NULL);
}
#else
static pthread_once_t g_pool_once = PTHREAD_ONCE_INIT;
static void pool_init_once(void)
{
    pthread_mutex_init(&g_pool.call_lock, NULL);
    pthread_mutex_init(&g_pool.lock, NULL);
    pthread_cond_init(&g_pool.wake, NULL);
    pthread_cond_init(&g_pool.done, NULL);
    g_pool.started = 1;
}
static void pool_init(void)
{
    pthread_once(&g_pool_once, pool_init_once);
}
#endif

#ifdef _WIN32
static DWORD WINAPI pool_worker(LPVOID p)
#else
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
        while (!g_pool.stop && g_pool.generation == seen) {
            pthread_cond_wait(&g_pool.wake, &g_pool.lock);
        }
#endif
        if (g_pool.stop) {
#ifdef _WIN32
            LeaveCriticalSection(&g_pool.lock);
            return 0;
#else
            pthread_mutex_unlock(&g_pool.lock);
            return NULL;
#endif
        }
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

static void pool_ensure_workers(int extra)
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
    if (threads == 1) {
        fn(ctx, 0, h);
        return;
    }
    pool_init();
#ifdef _WIN32
    EnterCriticalSection(&g_pool.call_lock);
#else
    pthread_mutex_lock(&g_pool.call_lock);
#endif
    n = threads;
    extra = n - 1;
    pool_ensure_workers(extra);
#ifdef _WIN32
    EnterCriticalSection(&g_pool.lock);
    ResetEvent(g_pool.done);
#else
    pthread_mutex_lock(&g_pool.lock);
#endif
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

static int check_wh(int w, int h)
{
    return (w >= 1 && h >= 1) ? 0 : -1;
}

static int ranges_overlap(const void *a, size_t na, const void *b, size_t nb)
{
    uintptr_t a0, a1, b0, b1;
    if (!a || !b || na == 0 || nb == 0) return 0;
    a0 = (uintptr_t)a;
    a1 = a0 + na;
    b0 = (uintptr_t)b;
    b1 = b0 + nb;
    return a0 < b1 && b0 < a1;
}

/* ---------- conversions: scalar ---------- */

typedef struct {
    const uint8_t *src;
    float *dst;
    int src_stride;
    int dst_stride;
    int w;
} U8F32Ctx;

static void u8_to_f32_rows_scalar(void *v, int y0, int y1)
{
    U8F32Ctx *c = (U8F32Ctx *)v;
    int y, x;
    const float inv = 1.0f / 255.0f;
    for (y = y0; y < y1; y++) {
        const uint8_t *s = c->src + (size_t)y * (size_t)c->src_stride;
        float *d = c->dst + (size_t)y * (size_t)c->dst_stride;
        for (x = 0; x < c->w * 4; x++) d[x] = (float)s[x] * inv;
    }
}

typedef struct {
    const float *src;
    uint8_t *dst;
    int src_stride;
    int dst_stride;
    int w;
} F32U8Ctx;

static uint8_t f32_to_u8_one(float x)
{
    int v;
    if (!(x > 0.0f)) return 0;
    if (x >= 1.0f) return 255;
    v = (int)(x * 255.0f + 0.5f);
    if (v < 0) v = 0;
    if (v > 255) v = 255;
    return (uint8_t)v;
}

static void f32_to_u8_rows_scalar(void *v, int y0, int y1)
{
    F32U8Ctx *c = (F32U8Ctx *)v;
    int y, x;
    for (y = y0; y < y1; y++) {
        const float *s = c->src + (size_t)y * (size_t)c->src_stride;
        uint8_t *d = c->dst + (size_t)y * (size_t)c->dst_stride;
        for (x = 0; x < c->w * 4; x++) d[x] = f32_to_u8_one(s[x]);
    }
}

typedef struct {
    const float *src;
    float *dst;
    int src_stride;
    int dst_stride;
    int w;
    int kind; /* 0 premul, 1 unpremul, 2 srgb->lin, 3 lin->srgb */
} MapCtx;

static void premul_pixel(const float *s, float *d)
{
    float a = s[3];
    d[0] = s[0] * a;
    d[1] = s[1] * a;
    d[2] = s[2] * a;
    d[3] = a;
}

static void unpremul_pixel(const float *s, float *d)
{
    float a = s[3];
    d[3] = a;
    if (a > ALPHA_EPS) {
        float ia = 1.0f / a;
        d[0] = s[0] * ia;
        d[1] = s[1] * ia;
        d[2] = s[2] * ia;
    } else {
        d[0] = 0.0f;
        d[1] = 0.0f;
        d[2] = 0.0f;
    }
}

static void srgb_to_lin_pixel(const float *s, float *d)
{
    float straight[4];
    unpremul_pixel(s, straight);
    d[0] = srgb_to_lin_fast(straight[0]) * straight[3];
    d[1] = srgb_to_lin_fast(straight[1]) * straight[3];
    d[2] = srgb_to_lin_fast(straight[2]) * straight[3];
    d[3] = s[3];
}

static void lin_to_srgb_pixel(const float *s, float *d)
{
    float straight[4];
    unpremul_pixel(s, straight);
    d[0] = lin_to_srgb_fast(straight[0]) * straight[3];
    d[1] = lin_to_srgb_fast(straight[1]) * straight[3];
    d[2] = lin_to_srgb_fast(straight[2]) * straight[3];
    d[3] = s[3];
}

static void map_rows_scalar(void *v, int y0, int y1)
{
    MapCtx *c = (MapCtx *)v;
    int y, x;
    for (y = y0; y < y1; y++) {
        const float *s = c->src + (size_t)y * (size_t)c->src_stride;
        float *d = c->dst + (size_t)y * (size_t)c->dst_stride;
        for (x = 0; x < c->w; x++) {
            const float *sp = s + x * 4;
            float *dp = d + x * 4;
            if (c->kind == 0) premul_pixel(sp, dp);
            else if (c->kind == 1) unpremul_pixel(sp, dp);
            else if (c->kind == 2) srgb_to_lin_pixel(sp, dp);
            else lin_to_srgb_pixel(sp, dp);
        }
    }
}

#if defined(__GNUC__) && (defined(__x86_64__) || defined(__i386__))

__attribute__((target("avx2,fma")))
static void u8_to_f32_rows_avx2(void *v, int y0, int y1)
{
    U8F32Ctx *c = (U8F32Ctx *)v;
    int y, x;
    const __m256 inv = _mm256_set1_ps(1.0f / 255.0f);
    for (y = y0; y < y1; y++) {
        const uint8_t *s = c->src + (size_t)y * (size_t)c->src_stride;
        float *d = c->dst + (size_t)y * (size_t)c->dst_stride;
        int n = c->w * 4;
        x = 0;
        for (; x + 8 <= n; x += 8) {
            __m128i b = _mm_loadl_epi64((const __m128i *)(s + x));
            __m256i i32 = _mm256_cvtepu8_epi32(b);
            __m256 f = _mm256_mul_ps(_mm256_cvtepi32_ps(i32), inv);
            _mm256_storeu_ps(d + x, f);
        }
        for (; x < n; x++) d[x] = (float)s[x] * (1.0f / 255.0f);
    }
}

__attribute__((target("avx2,fma")))
static void f32_to_u8_rows_avx2(void *v, int y0, int y1)
{
    F32U8Ctx *c = (F32U8Ctx *)v;
    int y, x;
    const __m256 zero = _mm256_setzero_ps();
    const __m256 one = _mm256_set1_ps(1.0f);
    const __m256 scale = _mm256_set1_ps(255.0f);
    const __m256 half = _mm256_set1_ps(0.5f);
    for (y = y0; y < y1; y++) {
        const float *s = c->src + (size_t)y * (size_t)c->src_stride;
        uint8_t *d = c->dst + (size_t)y * (size_t)c->dst_stride;
        int n = c->w * 4;
        x = 0;
        for (; x + 8 <= n; x += 8) {
            __m256 f = _mm256_loadu_ps(s + x);
            __m256i i32;
            __m128i i16, i8;
            f = _mm256_min_ps(_mm256_max_ps(f, zero), one);
            f = _mm256_add_ps(_mm256_mul_ps(f, scale), half);
            i32 = _mm256_cvttps_epi32(f);
            i16 = _mm_packs_epi32(_mm256_castsi256_si128(i32), _mm256_extracti128_si256(i32, 1));
            i8 = _mm_packus_epi16(i16, i16);
            _mm_storel_epi64((__m128i *)(d + x), i8);
        }
        for (; x < n; x++) d[x] = f32_to_u8_one(s[x]);
    }
}

__attribute__((target("avx2,fma")))
static void premul_rows_avx2(void *v, int y0, int y1)
{
    MapCtx *c = (MapCtx *)v;
    int y, x;
    for (y = y0; y < y1; y++) {
        const float *s = c->src + (size_t)y * (size_t)c->src_stride;
        float *d = c->dst + (size_t)y * (size_t)c->dst_stride;
        x = 0;
        for (; x + 2 <= c->w; x += 2) {
            __m256 p = _mm256_loadu_ps(s + x * 4);
            __m256 a = _mm256_shuffle_ps(p, p, _MM_SHUFFLE(3, 3, 3, 3));
            /* shuffle_ps works per 128-bit lane, so alpha of pixel 0 and 1 stay in their lanes. */
            __m256 m = _mm256_mul_ps(p, a);
            /* restore alpha lanes */
            m = _mm256_blend_ps(m, p, 0x88);
            _mm256_storeu_ps(d + x * 4, m);
        }
        for (; x < c->w; x++) premul_pixel(s + x * 4, d + x * 4);
    }
}

__attribute__((target("avx2,fma")))
static void unpremul_rows_avx2(void *v, int y0, int y1)
{
    MapCtx *c = (MapCtx *)v;
    int y, x;
    const __m256 eps = _mm256_set1_ps(ALPHA_EPS);
    for (y = y0; y < y1; y++) {
        const float *s = c->src + (size_t)y * (size_t)c->src_stride;
        float *d = c->dst + (size_t)y * (size_t)c->dst_stride;
        x = 0;
        for (; x + 2 <= c->w; x += 2) {
            __m256 p = _mm256_loadu_ps(s + x * 4);
            __m256 a = _mm256_shuffle_ps(p, p, _MM_SHUFFLE(3, 3, 3, 3));
            __m256 mask = _mm256_cmp_ps(a, eps, _CMP_GT_OQ);
            __m256 ia = _mm256_div_ps(_mm256_set1_ps(1.0f), a);
            __m256 out = _mm256_mul_ps(p, ia);
            out = _mm256_and_ps(out, mask);
            out = _mm256_blend_ps(out, p, 0x88);
            _mm256_storeu_ps(d + x * 4, out);
        }
        for (; x < c->w; x++) unpremul_pixel(s + x * 4, d + x * 4);
    }
}

#endif /* AVX2 */

static int convert_common_f32(const float *src, int src_stride, float *dst, int dst_stride,
                              int w, int h, int threads, int kind)
{
    MapCtx ctx;
    if (!src || !dst) return -2;
    if (check_wh(w, h) != 0) return -1;
    if (src_stride < w * 4 || dst_stride < w * 4) return -1;
    if (threads < 1) return -1;
    if (kind >= 2) init_tables();
    ctx.src = src;
    ctx.dst = dst;
    ctx.src_stride = src_stride;
    ctx.dst_stride = dst_stride;
    ctx.w = w;
    ctx.kind = kind;
#if defined(__GNUC__) && (defined(__x86_64__) || defined(__i386__))
    if (use_avx2() && kind == 0) {
        parallel_rows(h, threads, premul_rows_avx2, &ctx);
        return 0;
    }
    if (use_avx2() && kind == 1) {
        parallel_rows(h, threads, unpremul_rows_avx2, &ctx);
        return 0;
    }
#endif
    parallel_rows(h, threads, map_rows_scalar, &ctx);
    return 0;
}

API int pixels_u8_to_f32(const uint8_t *src, int src_stride, float *dst, int dst_stride,
                         int w, int h, int threads)
{
    U8F32Ctx ctx;
    if (!src || !dst) return -2;
    if (check_wh(w, h) != 0) return -1;
    if (src_stride < w * 4 || dst_stride < w * 4) return -1;
    if (threads < 1) return -1;
    ctx.src = src;
    ctx.dst = dst;
    ctx.src_stride = src_stride;
    ctx.dst_stride = dst_stride;
    ctx.w = w;
#if defined(__GNUC__) && (defined(__x86_64__) || defined(__i386__))
    if (use_avx2()) {
        parallel_rows(h, threads, u8_to_f32_rows_avx2, &ctx);
        return 0;
    }
#endif
    parallel_rows(h, threads, u8_to_f32_rows_scalar, &ctx);
    return 0;
}

API int pixels_f32_to_u8(const float *src, int src_stride, uint8_t *dst, int dst_stride,
                         int w, int h, int threads)
{
    F32U8Ctx ctx;
    if (!src || !dst) return -2;
    if (check_wh(w, h) != 0) return -1;
    if (src_stride < w * 4 || dst_stride < w * 4) return -1;
    if (threads < 1) return -1;
    ctx.src = src;
    ctx.dst = dst;
    ctx.src_stride = src_stride;
    ctx.dst_stride = dst_stride;
    ctx.w = w;
#if defined(__GNUC__) && (defined(__x86_64__) || defined(__i386__))
    if (use_avx2()) {
        parallel_rows(h, threads, f32_to_u8_rows_avx2, &ctx);
        return 0;
    }
#endif
    parallel_rows(h, threads, f32_to_u8_rows_scalar, &ctx);
    return 0;
}

API int pixels_premultiply(const float *src, int src_stride, float *dst, int dst_stride,
                           int w, int h, int threads)
{
    return convert_common_f32(src, src_stride, dst, dst_stride, w, h, threads, 0);
}

API int pixels_unpremultiply(const float *src, int src_stride, float *dst, int dst_stride,
                             int w, int h, int threads)
{
    return convert_common_f32(src, src_stride, dst, dst_stride, w, h, threads, 1);
}

API int pixels_srgb_to_linear(const float *src, int src_stride, float *dst, int dst_stride,
                              int w, int h, int threads)
{
    return convert_common_f32(src, src_stride, dst, dst_stride, w, h, threads, 2);
}

API int pixels_linear_to_srgb(const float *src, int src_stride, float *dst, int dst_stride,
                              int w, int h, int threads)
{
    return convert_common_f32(src, src_stride, dst, dst_stride, w, h, threads, 3);
}

/* ---------- blend math ---------- */

static float lum3(float r, float g, float b)
{
    return 0.30f * r + 0.59f * g + 0.11f * b;
}

static void clip_color(float *r, float *g, float *b)
{
    float l = lum3(*r, *g, *b);
    float n = *r;
    float x = *r;
    if (*g < n) n = *g;
    if (*b < n) n = *b;
    if (*g > x) x = *g;
    if (*b > x) x = *b;
    if (n < 0.0f) {
        float d = l - n;
        if (d > 1.0e-12f) {
            *r = l + (*r - l) * l / d;
            *g = l + (*g - l) * l / d;
            *b = l + (*b - l) * l / d;
        } else {
            *r = *g = *b = l;
        }
    }
    if (x > 1.0f) {
        float d = x - l;
        if (d > 1.0e-12f) {
            *r = l + (*r - l) * (1.0f - l) / d;
            *g = l + (*g - l) * (1.0f - l) / d;
            *b = l + (*b - l) * (1.0f - l) / d;
        } else {
            *r = *g = *b = l;
        }
    }
}

static void set_lum(float *r, float *g, float *b, float l)
{
    float d = l - lum3(*r, *g, *b);
    *r += d;
    *g += d;
    *b += d;
    clip_color(r, g, b);
}

static float sat3(float r, float g, float b)
{
    float mx = r, mn = r;
    if (g > mx) mx = g;
    if (b > mx) mx = b;
    if (g < mn) mn = g;
    if (b < mn) mn = b;
    return mx - mn;
}

static void set_sat(float *r, float *g, float *b, float s)
{
    float *c[3];
    float *tmp;
    c[0] = r;
    c[1] = g;
    c[2] = b;
    if (*c[0] > *c[1]) { tmp = c[0]; c[0] = c[1]; c[1] = tmp; }
    if (*c[1] > *c[2]) { tmp = c[1]; c[1] = c[2]; c[2] = tmp; }
    if (*c[0] > *c[1]) { tmp = c[0]; c[0] = c[1]; c[1] = tmp; }
    if (*c[2] > *c[0]) {
        *c[1] = (*c[1] - *c[0]) * s / (*c[2] - *c[0]);
        *c[2] = s;
    } else {
        *c[1] = 0.0f;
        *c[2] = 0.0f;
    }
    *c[0] = 0.0f;
}

static float blend_color_burn(float cb, float cs)
{
    if (cb >= 1.0f) return 1.0f;
    if (cs <= 0.0f) return 0.0f;
    return 1.0f - fminf(1.0f, (1.0f - cb) / cs);
}

static float blend_classic_color_burn(float cb, float cs)
{
    if (cs <= 0.0f) return 0.0f;
    return clampf(1.0f - (1.0f - cb) / cs, 0.0f, 1.0f);
}

static float blend_color_dodge(float cb, float cs)
{
    if (cb <= 0.0f) return 0.0f;
    if (cs >= 1.0f) return 1.0f;
    return fminf(1.0f, cb / (1.0f - cs));
}

static float blend_classic_color_dodge(float cb, float cs)
{
    if (cs >= 1.0f) return 1.0f;
    return clampf(cb / (1.0f - cs), 0.0f, 1.0f);
}

static float blend_soft_light(float cb, float cs)
{
    if (cs <= 0.5f) {
        return cb - (1.0f - 2.0f * cs) * cb * (1.0f - cb);
    }
    {
        float d = (cb <= 0.25f) ? (((16.0f * cb - 12.0f) * cb + 4.0f) * cb) : sqrtf(cb);
        return cb + (2.0f * cs - 1.0f) * (d - cb);
    }
}

static float blend_hard_light(float cb, float cs)
{
    if (cs <= 0.5f) return 2.0f * cb * cs;
    return 1.0f - 2.0f * (1.0f - cb) * (1.0f - cs);
}

static float blend_overlay(float cb, float cs)
{
    return blend_hard_light(cs, cb);
}

static float blend_vivid_light(float cb, float cs)
{
    if (cs <= 0.5f) return blend_color_burn(cb, 2.0f * cs);
    return blend_color_dodge(cb, 2.0f * (cs - 0.5f));
}

static float blend_pin_light(float cb, float cs)
{
    if (cs <= 0.5f) return fminf(cb, 2.0f * cs);
    return fmaxf(cb, 2.0f * (cs - 0.5f));
}

static float blend_hard_mix(float cb, float cs)
{
    return blend_vivid_light(cb, cs) < 0.5f ? 0.0f : 1.0f;
}

static float blend_channel(int mode, float cb, float cs)
{
    switch (mode) {
    case MODE_DARKEN: return fminf(cb, cs);
    case MODE_MULTIPLY: return cb * cs;
    case MODE_COLOR_BURN: return blend_color_burn(cb, cs);
    case MODE_CLASSIC_COLOR_BURN: return blend_classic_color_burn(cb, cs);
    case MODE_LINEAR_BURN: return cb + cs - 1.0f;
    case MODE_ADD: return cb + cs;
    case MODE_LIGHTEN: return fmaxf(cb, cs);
    case MODE_SCREEN: return cb + cs - cb * cs;
    case MODE_COLOR_DODGE: return blend_color_dodge(cb, cs);
    case MODE_CLASSIC_COLOR_DODGE: return blend_classic_color_dodge(cb, cs);
    case MODE_LINEAR_DODGE: return fminf(1.0f, cb + cs);
    case MODE_OVERLAY: return blend_overlay(cb, cs);
    case MODE_SOFT_LIGHT: return blend_soft_light(cb, cs);
    case MODE_HARD_LIGHT: return blend_hard_light(cb, cs);
    case MODE_LINEAR_LIGHT: return cb + 2.0f * cs - 1.0f;
    case MODE_VIVID_LIGHT: return blend_vivid_light(cb, cs);
    case MODE_PIN_LIGHT: return blend_pin_light(cb, cs);
    case MODE_HARD_MIX: return blend_hard_mix(cb, cs);
    case MODE_DIFFERENCE: return fabsf(cb - cs);
    case MODE_CLASSIC_DIFFERENCE: return fabsf(cb - cs);
    case MODE_EXCLUSION: return cb + cs - 2.0f * cb * cs;
    case MODE_SUBTRACT: return cb - cs;
    case MODE_DIVIDE:
        if (cs == 0.0f) return (cb == 0.0f) ? 0.0f : 1.0f;
        return cb / cs;
    default: return cs;
    }
}

static void blend_rgb(int mode, const float *cb, const float *cs, float *out)
{
    if (mode == MODE_DARKER_COLOR) {
        if (lum3(cs[0], cs[1], cs[2]) < lum3(cb[0], cb[1], cb[2])) {
            out[0] = cs[0]; out[1] = cs[1]; out[2] = cs[2];
        } else {
            out[0] = cb[0]; out[1] = cb[1]; out[2] = cb[2];
        }
        return;
    }
    if (mode == MODE_LIGHTER_COLOR) {
        if (lum3(cs[0], cs[1], cs[2]) > lum3(cb[0], cb[1], cb[2])) {
            out[0] = cs[0]; out[1] = cs[1]; out[2] = cs[2];
        } else {
            out[0] = cb[0]; out[1] = cb[1]; out[2] = cb[2];
        }
        return;
    }
    if (mode == MODE_HUE) {
        float r = cs[0], g = cs[1], b = cs[2];
        set_sat(&r, &g, &b, sat3(cb[0], cb[1], cb[2]));
        set_lum(&r, &g, &b, lum3(cb[0], cb[1], cb[2]));
        out[0] = r; out[1] = g; out[2] = b;
        return;
    }
    if (mode == MODE_SATURATION) {
        float r = cb[0], g = cb[1], b = cb[2];
        set_sat(&r, &g, &b, sat3(cs[0], cs[1], cs[2]));
        set_lum(&r, &g, &b, lum3(cb[0], cb[1], cb[2]));
        out[0] = r; out[1] = g; out[2] = b;
        return;
    }
    if (mode == MODE_COLOR) {
        float r = cs[0], g = cs[1], b = cs[2];
        set_lum(&r, &g, &b, lum3(cb[0], cb[1], cb[2]));
        out[0] = r; out[1] = g; out[2] = b;
        return;
    }
    if (mode == MODE_LUMINOSITY) {
        float r = cb[0], g = cb[1], b = cb[2];
        set_lum(&r, &g, &b, lum3(cs[0], cs[1], cs[2]));
        out[0] = r; out[1] = g; out[2] = b;
        return;
    }
    if (mode == MODE_CLASSIC_DIFFERENCE) {
        out[0] = fabsf(cb[0] - cs[0]);
        out[1] = fabsf(cb[1] - cs[1]);
        out[2] = fabsf(cb[2] - cs[2]);
        return;
    }
    if (mode == MODE_DIFFERENCE) {
        out[0] = fabsf(clampf(cb[0], 0.0f, 1.0f) - clampf(cs[0], 0.0f, 1.0f));
        out[1] = fabsf(clampf(cb[1], 0.0f, 1.0f) - clampf(cs[1], 0.0f, 1.0f));
        out[2] = fabsf(clampf(cb[2], 0.0f, 1.0f) - clampf(cs[2], 0.0f, 1.0f));
        return;
    }
    out[0] = blend_channel(mode, cb[0], cs[0]);
    out[1] = blend_channel(mode, cb[1], cs[1]);
    out[2] = blend_channel(mode, cb[2], cs[2]);
}

static uint32_t hash_u32(uint32_t x)
{
    x ^= x >> 16;
    x *= 0x7feb352dU;
    x ^= x >> 15;
    x *= 0x846ca68bU;
    x ^= x >> 16;
    return x;
}

static float hash01(int x, int y, uint32_t seed)
{
    uint32_t h = seed;
    h ^= (uint32_t)x * 0x9E3779B9U;
    h ^= (uint32_t)y * 0x85EBCA6BU;
    h = hash_u32(h);
    return (float)(h >> 8) * (1.0f / 16777216.0f);
}

static void composite_over(const float *dst_p, const float *src_straight, float src_a,
                           const float *blended, float *out)
{
    float dst_s[4];
    float as = src_a;
    float ab;
    float ao;
    unpremul_pixel(dst_p, dst_s);
    ab = dst_s[3];
    ao = as + ab * (1.0f - as);
    out[3] = ao;
    if (ao > ALPHA_EPS) {
        int i;
        for (i = 0; i < 3; i++) {
            float cs = src_straight[i];
            float cb = dst_s[i];
            float b = blended ? blended[i] : cs;
            float co = as * (1.0f - ab) * cs + as * ab * b + (1.0f - as) * ab * cb;
            out[i] = co; /* already premultiplied form of the W3C equation */
        }
    } else {
        out[0] = out[1] = out[2] = 0.0f;
    }
}

typedef struct {
    float *dst;
    const float *src;
    const float *matte;
    int dst_stride, src_stride, matte_stride;
    int dst_w, dst_h, src_w, src_h;
    int dst_x, dst_y;
    int x0, y0, x1, y1;
    int mode;
    float opacity;
    uint32_t seed;
} BlendCtx;

static void blend_one(BlendCtx *c, int dx, int dy)
{
    int sx = dx - c->dst_x;
    int sy = dy - c->dst_y;
    float *dp = c->dst + (size_t)dy * (size_t)c->dst_stride + dx * 4;
    const float *sp;
    float src_p[4];
    float src_s[4];
    float dst_s[4];
    float blended[3];
    float out[4];
    float opacity = c->opacity;
    float matte = 1.0f;
    float as;

    if (sx < 0 || sy < 0 || sx >= c->src_w || sy >= c->src_h) return;
    sp = c->src + (size_t)sy * (size_t)c->src_stride + sx * 4;
    if (c->matte) {
        matte = c->matte[(size_t)sy * (size_t)c->matte_stride + sx];
        if (!(matte > 0.0f)) matte = 0.0f;
        if (matte > 1.0f) matte = 1.0f;
    }
    if (!(opacity > 0.0f)) return;
    if (opacity > 1.0f) opacity = 1.0f;

    src_p[0] = sp[0] * opacity * matte;
    src_p[1] = sp[1] * opacity * matte;
    src_p[2] = sp[2] * opacity * matte;
    src_p[3] = sp[3] * opacity * matte;
    unpremul_pixel(src_p, src_s);
    as = src_s[3];

    if (c->mode == MODE_DISSOLVE || c->mode == MODE_DANCING_DISSOLVE) {
        float p = as;
        float h = hash01(dx, dy, c->seed);
        if (h >= p) return;
        /* Selected pixels are painted with the source colour at full chosen coverage. */
        src_s[3] = (sp[3] > 0.0f) ? 1.0f : 0.0f;
        if (src_s[3] <= 0.0f) return;
        unpremul_pixel(sp, src_s);
        src_s[3] = 1.0f;
        composite_over(dp, src_s, 1.0f, NULL, out);
        dp[0] = out[0]; dp[1] = out[1]; dp[2] = out[2]; dp[3] = out[3];
        return;
    }

    if (c->mode == MODE_STENCIL_ALPHA) {
        float f = as;
        dp[0] *= f; dp[1] *= f; dp[2] *= f; dp[3] *= f;
        return;
    }
    if (c->mode == MODE_SILHOUETTE_ALPHA) {
        float f = 1.0f - as;
        dp[0] *= f; dp[1] *= f; dp[2] *= f; dp[3] *= f;
        return;
    }
    if (c->mode == MODE_STENCIL_LUMA || c->mode == MODE_SILHOUETTE_LUMA) {
        float luma = lum3(src_s[0], src_s[1], src_s[2]) * as;
        float f = (c->mode == MODE_STENCIL_LUMA) ? luma : (1.0f - luma);
        dp[0] *= f; dp[1] *= f; dp[2] *= f; dp[3] *= f;
        return;
    }
    if (c->mode == MODE_ALPHA_ADD) {
        float a = dp[3] + src_p[3];
        dp[0] += src_p[0];
        dp[1] += src_p[1];
        dp[2] += src_p[2];
        dp[3] = a > 1.0f ? 1.0f : a;
        if (dp[0] > dp[3]) dp[0] = dp[3];
        if (dp[1] > dp[3]) dp[1] = dp[3];
        if (dp[2] > dp[3]) dp[2] = dp[3];
        return;
    }
    if (c->mode == MODE_LUMINESCENT_PREMUL) {
        dp[0] += src_p[0];
        dp[1] += src_p[1];
        dp[2] += src_p[2];
        dp[3] += src_p[3];
        if (dp[3] > 1.0f) dp[3] = 1.0f;
        return;
    }

    if (as <= 0.0f) return;

    unpremul_pixel(dp, dst_s);
    if (c->mode == MODE_NORMAL) {
        composite_over(dp, src_s, as, NULL, out);
    } else {
        blend_rgb(c->mode, dst_s, src_s, blended);
        composite_over(dp, src_s, as, blended, out);
    }
    dp[0] = out[0]; dp[1] = out[1]; dp[2] = out[2]; dp[3] = out[3];
}

static void blend_normal_span(BlendCtx *c, int y, int x0, int x1)
{
    int x;
    float opacity = c->opacity;
    if (!(opacity > 0.0f)) return;
    if (opacity > 1.0f) opacity = 1.0f;
    for (x = x0; x < x1; x++) {
        int sx = x - c->dst_x;
        int sy = y - c->dst_y;
        float *dp;
        const float *sp;
        float matte = 1.0f;
        float sa, ia;
        if (sx < 0 || sy < 0 || sx >= c->src_w || sy >= c->src_h) continue;
        dp = c->dst + (size_t)y * (size_t)c->dst_stride + x * 4;
        sp = c->src + (size_t)sy * (size_t)c->src_stride + sx * 4;
        if (c->matte) {
            matte = c->matte[(size_t)sy * (size_t)c->matte_stride + sx];
            if (!(matte > 0.0f)) continue;
            if (matte > 1.0f) matte = 1.0f;
        }
        sa = sp[3] * opacity * matte;
        if (!(sa > 0.0f)) continue;
        ia = 1.0f - sa;
        dp[0] = sp[0] * opacity * matte + dp[0] * ia;
        dp[1] = sp[1] * opacity * matte + dp[1] * ia;
        dp[2] = sp[2] * opacity * matte + dp[2] * ia;
        dp[3] = sa + dp[3] * ia;
    }
}

#if defined(__GNUC__) && (defined(__x86_64__) || defined(__i386__))
__attribute__((target("avx2,fma")))
static void blend_normal_span_avx2(BlendCtx *c, int y, int x0, int x1)
{
    int x = x0;
    float opacity = c->opacity;
    if (!(opacity > 0.0f)) return;
    if (opacity > 1.0f) opacity = 1.0f;
    /* Fall back to scalar when the source window is clipped; the math is the same. */
    if (c->dst_x != 0 || c->dst_y != 0 || c->src_w != c->dst_w || c->src_h != c->dst_h ||
        c->dst_stride != c->dst_w * 4 || c->src_stride != c->src_w * 4) {
        blend_normal_span(c, y, x0, x1);
        return;
    }
    for (; x + 2 <= x1; x += 2) {
        float *dp = c->dst + (size_t)y * (size_t)c->dst_stride + x * 4;
        const float *sp = c->src + (size_t)y * (size_t)c->src_stride + x * 4;
        float m0 = 1.0f, m1 = 1.0f;
        __m256 s, d, sa, ia, out, om;
        if (c->matte) {
            m0 = c->matte[(size_t)y * (size_t)c->matte_stride + x];
            m1 = c->matte[(size_t)y * (size_t)c->matte_stride + x + 1];
            if (!(m0 > 0.0f)) m0 = 0.0f;
            if (!(m1 > 0.0f)) m1 = 0.0f;
            if (m0 > 1.0f) m0 = 1.0f;
            if (m1 > 1.0f) m1 = 1.0f;
        }
        s = _mm256_loadu_ps(sp);
        d = _mm256_loadu_ps(dp);
        om = _mm256_set_ps(opacity * m1, opacity * m1, opacity * m1, opacity * m1,
                           opacity * m0, opacity * m0, opacity * m0, opacity * m0);
        s = _mm256_mul_ps(s, om);
        sa = _mm256_shuffle_ps(s, s, _MM_SHUFFLE(3, 3, 3, 3));
        ia = _mm256_sub_ps(_mm256_set1_ps(1.0f), sa);
        out = _mm256_fmadd_ps(d, ia, s);
        _mm256_storeu_ps(dp, out);
    }
    if (x < x1) blend_normal_span(c, y, x, x1);
}
#endif

static void blend_rows(void *v, int y0, int y1)
{
    BlendCtx *c = (BlendCtx *)v;
    int y, x;
    int ya = y0;
    int yb = y1;
    if (ya < c->y0) ya = c->y0;
    if (yb > c->y1) yb = c->y1;
    for (y = ya; y < yb; y++) {
        if (c->mode == MODE_NORMAL) {
#if defined(__GNUC__) && (defined(__x86_64__) || defined(__i386__))
            if (use_avx2()) blend_normal_span_avx2(c, y, c->x0, c->x1);
            else blend_normal_span(c, y, c->x0, c->x1);
#else
            blend_normal_span(c, y, c->x0, c->x1);
#endif
        } else {
            for (x = c->x0; x < c->x1; x++) blend_one(c, x, y);
        }
    }
}

API int pixels_blend(float *dst, int dst_stride, int dst_w, int dst_h,
                     const float *src, int src_stride, int src_w, int src_h,
                     int dst_x, int dst_y,
                     int rect_x, int rect_y, int rect_w, int rect_h,
                     int mode, float opacity,
                     const float *matte, int matte_stride,
                     uint32_t seed, int frame, int threads)
{
    BlendCtx ctx;
    int x0, y0, x1, y1;
    size_t dst_bytes, src_bytes;

    if (!dst || !src) return -2;
    if (check_wh(dst_w, dst_h) != 0 || check_wh(src_w, src_h) != 0) return -1;
    if (dst_stride < dst_w * 4 || src_stride < src_w * 4) return -1;
    if (mode < 0 || mode >= MODE_COUNT) return -3;
    if (threads < 1) return -1;
    if (rect_w < 0 || rect_h < 0) return -1;
    if (matte && matte_stride < src_w) return -1;

    dst_bytes = (size_t)dst_h * (size_t)dst_stride * sizeof(float);
    src_bytes = (size_t)src_h * (size_t)src_stride * sizeof(float);
    if (ranges_overlap(dst, dst_bytes, src, src_bytes)) return -4;

    if (mode == MODE_DANCING_DISSOLVE) {
        seed ^= (uint32_t)frame * 0x9E3779B9U;
        seed = hash_u32(seed);
    }

    x0 = rect_x;
    y0 = rect_y;
    x1 = rect_x + rect_w;
    y1 = rect_y + rect_h;
    if (x0 < 0) x0 = 0;
    if (y0 < 0) y0 = 0;
    if (x1 > dst_w) x1 = dst_w;
    if (y1 > dst_h) y1 = dst_h;
    if (x0 >= x1 || y0 >= y1) return 0;

    ctx.dst = dst;
    ctx.src = src;
    ctx.matte = matte;
    ctx.dst_stride = dst_stride;
    ctx.src_stride = src_stride;
    ctx.matte_stride = matte_stride;
    ctx.dst_w = dst_w;
    ctx.dst_h = dst_h;
    ctx.src_w = src_w;
    ctx.src_h = src_h;
    ctx.dst_x = dst_x;
    ctx.dst_y = dst_y;
    ctx.x0 = x0;
    ctx.y0 = y0;
    ctx.x1 = x1;
    ctx.y1 = y1;
    ctx.mode = mode;
    ctx.opacity = opacity;
    ctx.seed = seed;

    parallel_rows(dst_h, threads, blend_rows, &ctx);
    return 0;
}
