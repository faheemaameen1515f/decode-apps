/* S6_audio: mix, resample, biquad, compressor, limiter, R128, stretch, peaks. */

#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

#if defined(__GNUC__) && (defined(__x86_64__) || defined(__i386__))
#include <immintrin.h>
#define AUDIO_X86 1
#else
#define AUDIO_X86 0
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
    if (threads == 1 || h < 256) { fn(ctx, 0, h); return; }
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
#if AUDIO_X86
    return __builtin_cpu_supports("avx2") && __builtin_cpu_supports("fma");
#else
    return 0;
#endif
}
static int use_avx2(void) { return !g_force_scalar && cpu_has_avx2(); }
API int audio_have_avx2(void) { return cpu_has_avx2(); }
API void audio_force_scalar(int on) { g_force_scalar = on ? 1 : 0; }

static float flush_denorm(float x)
{
    if (x > -1.0e-20f && x < 1.0e-20f) return 0.0f;
    return x;
}

static float clampf(float x, float a, float b)
{
    if (x < a) return a;
    if (x > b) return b;
    return x;
}

typedef struct {
    const float *src; float *dst;
    int n, ch;
    float g0, g1;
} MixCtx;

static void mix_rows(void *v, int y0, int y1)
{
    MixCtx *c = (MixCtx *)v;
    int i, k;
    for (i = y0; i < y1; i++) {
        float t = (c->n <= 1) ? 0.0f : (float)i / (float)(c->n - 1);
        float g = c->g0 + (c->g1 - c->g0) * t;
        for (k = 0; k < c->ch; k++) c->dst[i * c->ch + k] += c->src[i * c->ch + k] * g;
    }
}

#if AUDIO_X86
__attribute__((target("avx2,fma")))
static void mix_rows_avx2(void *v, int y0, int y1)
{
    MixCtx *c = (MixCtx *)v;
    int i;
    if (c->ch == 2) {
        for (i = y0; i < y1; i++) {
            float t = (c->n <= 1) ? 0.0f : (float)i / (float)(c->n - 1);
            float g = c->g0 + (c->g1 - c->g0) * t;
            c->dst[i * 2] += c->src[i * 2] * g;
            c->dst[i * 2 + 1] += c->src[i * 2 + 1] * g;
        }
    } else mix_rows(v, y0, y1);
}
#else
static void mix_rows_avx2(void *v, int y0, int y1) { mix_rows(v, y0, y1); }
#endif

API int audio_mix(const float *src, float *dst, int n, int ch, float g0, float g1, int threads)
{
    MixCtx ctx;
    if (!src || !dst) return -2;
    if (n < 0 || ch < 1 || ch > 8 || threads < 1) return -1;
    ctx.src = src; ctx.dst = dst; ctx.n = n; ctx.ch = ch; ctx.g0 = g0; ctx.g1 = g1;
    if (use_avx2()) parallel_rows(n, threads, mix_rows_avx2, &ctx);
    else parallel_rows(n, threads, mix_rows, &ctx);
    return 0;
}

static double sinc(double x)
{
    if (x > -1e-12 && x < 1e-12) return 1.0;
    x *= 3.141592653589793;
    return sin(x) / x;
}

static double window_blackman(double x, double half)
{
    double t;
    if (x <= -half || x >= half) return 0.0;
    t = 0.5 * (1.0 + x / half);
    return 0.42 - 0.5 * cos(2.0 * 3.141592653589793 * t) + 0.08 * cos(4.0 * 3.141592653589793 * t);
}

typedef struct {
    const float *src;
    float *dst;
    int n_in, n_out, ch;
    double ratio, cutoff;
} ResampleCtx;

static void resample_rows(void *v, int y0, int y1)
{
    ResampleCtx *c = (ResampleCtx *)v;
    int i, k, taps = 32;
    for (i = y0; i < y1; i++) {
        double center = (double)i * c->ratio;
        int j0 = (int)floor(center) - taps;
        int j1 = (int)floor(center) + taps;
        double wts[80];
        int idx[80];
        int ntap = 0, j;
        double wsum = 0.0;
        for (j = j0; j <= j1 && ntap < 80; j++) {
            double x = ((double)j - center) * c->cutoff;
            double w = sinc(x) * window_blackman((double)j - center, (double)taps) * c->cutoff;
            int jj = j;
            if (jj < 0) jj = 0;
            if (jj >= c->n_in) jj = c->n_in - 1;
            wts[ntap] = w;
            idx[ntap] = jj;
            wsum += w;
            ntap++;
        }
        for (k = 0; k < c->ch; k++) {
            double acc = 0.0;
            int t;
            for (t = 0; t < ntap; t++) acc += (double)c->src[idx[t] * c->ch + k] * wts[t];
            if (wsum > 1e-12 || wsum < -1e-12) acc /= wsum;
            c->dst[i * c->ch + k] = (float)acc;
        }
    }
}

API int audio_resample(const float *src, int n_in, int ch, float *dst, int n_out,
                       double sr_in, double sr_out, int threads)
{
    ResampleCtx ctx;
    if (!src || !dst) return -2;
    if (n_in < 1 || n_out < 1 || ch < 1 || ch > 8 || sr_in <= 0 || sr_out <= 0 || threads < 1) return -1;
    ctx.src = src; ctx.dst = dst; ctx.n_in = n_in; ctx.n_out = n_out; ctx.ch = ch;
    ctx.ratio = sr_in / sr_out;
    ctx.cutoff = (sr_out < sr_in) ? (sr_out / sr_in) : 1.0;
    parallel_rows(n_out, threads, resample_rows, &ctx);
    return 0;
}

typedef struct { float b0, b1, b2, a1, a2; float z1, z2; } Biquad;

static float biquad_tick(Biquad *q, float x)
{
    float y = q->b0 * x + q->z1;
    q->z1 = flush_denorm(q->b1 * x - q->a1 * y + q->z2);
    q->z2 = flush_denorm(q->b2 * x - q->a2 * y);
    return flush_denorm(y);
}

static void design_lowpass(Biquad *q, float sr, float freq, float qf)
{
    float w0 = 2.0f * 3.14159265f * freq / sr;
    float c = cosf(w0), s = sinf(w0);
    float alpha = s / (2.0f * qf);
    float b0 = (1.0f - c) * 0.5f, b1 = 1.0f - c, b2 = (1.0f - c) * 0.5f;
    float a0 = 1.0f + alpha, a1 = -2.0f * c, a2 = 1.0f - alpha;
    q->b0 = b0 / a0; q->b1 = b1 / a0; q->b2 = b2 / a0;
    q->a1 = a1 / a0; q->a2 = a2 / a0;
}

API int audio_biquad(const float *src, float *dst, int n, int ch, float sr,
                     float freq0, float freq1, float qf, int threads)
{
    int i, k;
    Biquad q0, q1, q;
    (void)threads;
    if (!src || !dst) return -2;
    if (n < 0 || ch < 1 || ch > 8 || sr <= 0 || qf <= 0 || threads < 1) return -1;
    design_lowpass(&q0, sr, freq0, qf);
    design_lowpass(&q1, sr, freq1, qf);
    for (k = 0; k < ch; k++) {
        q = q0; q.z1 = q.z2 = 0;
        for (i = 0; i < n; i++) {
            float t = (n <= 1) ? 0.0f : (float)i / (float)(n - 1);
            Biquad cur;
            float x = src[i * ch + k];
            cur.b0 = q0.b0 + (q1.b0 - q0.b0) * t;
            cur.b1 = q0.b1 + (q1.b1 - q0.b1) * t;
            cur.b2 = q0.b2 + (q1.b2 - q0.b2) * t;
            cur.a1 = q0.a1 + (q1.a1 - q0.a1) * t;
            cur.a2 = q0.a2 + (q1.a2 - q0.a2) * t;
            cur.z1 = q.z1; cur.z2 = q.z2;
            dst[i * ch + k] = biquad_tick(&cur, x);
            q.z1 = cur.z1; q.z2 = cur.z2;
        }
    }
    return 0;
}

API int audio_compress(const float *src, float *dst, int n, int ch,
                       float threshold_db, float ratio, float attack, float release, float sr, int threads)
{
    int i, k;
    float env = 0.0f;
    float atk, rel, thresh;
    (void)threads;
    if (!src || !dst) return -2;
    if (n < 0 || ch < 1 || ratio < 1.0f || sr <= 0 || threads < 1) return -1;
    atk = expf(-1.0f / (attack * sr + 1e-6f));
    rel = expf(-1.0f / (release * sr + 1e-6f));
    thresh = powf(10.0f, threshold_db / 20.0f);
    for (i = 0; i < n; i++) {
        float peak = 0.0f, g, level;
        for (k = 0; k < ch; k++) {
            float a = fabsf(src[i * ch + k]);
            if (a > peak) peak = a;
        }
        if (peak > env) env = atk * env + (1.0f - atk) * peak;
        else env = rel * env + (1.0f - rel) * peak;
        env = flush_denorm(env);
        level = env;
        if (level > thresh) {
            float over_db = 20.0f * log10f(level / thresh);
            float red_db = over_db * (1.0f - 1.0f / ratio);
            g = powf(10.0f, -red_db / 20.0f);
        } else g = 1.0f;
        for (k = 0; k < ch; k++) dst[i * ch + k] = src[i * ch + k] * g;
    }
    return 0;
}

static float true_peak_at(const float *src, int n, int ch, int i, int k)
{
    float a = fabsf(src[i * ch + k]);
    if (i + 1 < n) {
        int s;
        for (s = 1; s < 4; s++) {
            float t = (float)s / 4.0f;
            float v = src[i * ch + k] * (1.0f - t) + src[(i + 1) * ch + k] * t;
            float av = fabsf(v);
            if (av > a) a = av;
        }
    }
    return a;
}

API int audio_limit(const float *src, float *dst, int n, int ch, float ceiling, int lookahead, int threads)
{
    int i, k, j;
    float *gain;
    (void)threads;
    if (!src || !dst) return -2;
    if (n < 0 || ch < 1 || ceiling <= 0 || lookahead < 0 || threads < 1) return -1;
    gain = (float *)malloc((size_t)(n > 0 ? n : 1) * sizeof(float));
    if (!gain) return -4;
    for (i = 0; i < n; i++) {
        float peak = 0.0f;
        for (j = i; j < n && j <= i + lookahead; j++) {
            for (k = 0; k < ch; k++) {
                float p = true_peak_at(src, n, ch, j, k);
                if (p > peak) peak = p;
            }
        }
        gain[i] = (peak > ceiling) ? (ceiling / peak) : 1.0f;
    }
    /* smooth gain down immediately, recover slowly */
    {
        float g = 1.0f;
        for (i = 0; i < n; i++) {
            if (gain[i] < g) g = gain[i];
            else g = g + 0.001f * (gain[i] - g);
            for (k = 0; k < ch; k++) {
                int src_i = i - lookahead;
                float s = (src_i >= 0) ? src[src_i * ch + k] : 0.0f;
                dst[i * ch + k] = s * g;
            }
        }
    }
    free(gain);
    return 0;
}

/* BS.1770 K-weighting via bilinear transform of the published analog prototypes. */

static void bilinear_shelf(double sr, double *b, double *a)
{
    double f0 = 1681.974450955533;
    double G = 3.999843853973347;
    double Q = 0.7071752369554196;
    double K = tan(3.141592653589793 * f0 / sr);
    double Vh = pow(10.0, G / 20.0);
    double Vb = pow(Vh, 0.4996667741545416);
    double a0 = 1.0 + K / Q + K * K;
    b[0] = (Vh + Vb * K / Q + K * K) / a0;
    b[1] = 2.0 * (K * K - Vh) / a0;
    b[2] = (Vh - Vb * K / Q + K * K) / a0;
    a[0] = 1.0;
    a[1] = 2.0 * (K * K - 1.0) / a0;
    a[2] = (1.0 - K / Q + K * K) / a0;
}

static void bilinear_hp(double sr, double *b, double *a)
{
    double f0 = 38.13547087602444;
    double Q = 0.5003270373238773;
    double K = tan(3.141592653589793 * f0 / sr);
    double a0 = 1.0 + K / Q + K * K;
    b[0] = 1.0 / a0;
    b[1] = -2.0 / a0;
    b[2] = 1.0 / a0;
    a[0] = 1.0;
    a[1] = 2.0 * (K * K - 1.0) / a0;
    a[2] = (1.0 - K / Q + K * K) / a0;
}

static void apply_biquad_d(const double *b, const double *a, const float *src, double *dst, int n, int ch, int k)
{
    double z1 = 0, z2 = 0;
    int i;
    for (i = 0; i < n; i++) {
        double x = src[i * ch + k];
        double y = b[0] * x + z1;
        z1 = b[1] * x - a[1] * y + z2;
        z2 = b[2] * x - a[2] * y;
        if (z1 > -1e-20 && z1 < 1e-20) z1 = 0;
        if (z2 > -1e-20 && z2 < 1e-20) z2 = 0;
        dst[i] = y;
    }
}

API int audio_loudness(const float *src, int n, int ch, float sr, float *lufs_out)
{
    double b1[3], a1[3], b2[3], a2[3];
    double *tmp, *kw;
    int i, k, block, hop, nblocks, bi;
    double *block_power;
    double abs_gate = -70.0, rel_gate, sum, ungated;
    int used;
    if (!src || !lufs_out) return -2;
    if (n < 1 || ch < 1 || ch > 8 || sr <= 0) return -1;
    bilinear_shelf(sr, b1, a1);
    bilinear_hp(sr, b2, a2);
    tmp = (double *)malloc((size_t)n * sizeof(double));
    kw = (double *)malloc((size_t)n * (size_t)ch * sizeof(double));
    if (!tmp || !kw) { free(tmp); free(kw); return -4; }
    for (k = 0; k < ch; k++) {
        apply_biquad_d(b1, a1, src, tmp, n, ch, k);
        /* second stage on tmp as mono */
        {
            double z1 = 0, z2 = 0;
            for (i = 0; i < n; i++) {
                double x = tmp[i];
                double y = b2[0] * x + z1;
                z1 = b2[1] * x - a2[1] * y + z2;
                z2 = b2[2] * x - a2[2] * y;
                kw[i * ch + k] = y;
            }
        }
    }
    block = (int)(0.400 * sr + 0.5);
    hop = (int)(0.100 * sr + 0.5);
    if (block < 1) block = 1;
    if (hop < 1) hop = 1;
    if (n < block) {
        double p = 0;
        for (k = 0; k < ch; k++) {
            double s = 0;
            for (i = 0; i < n; i++) s += kw[i * ch + k] * kw[i * ch + k];
            p += s / (double)n;
        }
        *lufs_out = (float)(-0.691 + 10.0 * log10(p + 1e-20));
        free(tmp); free(kw);
        return 0;
    }
    nblocks = 1 + (n - block) / hop;
    block_power = (double *)malloc((size_t)nblocks * sizeof(double));
    if (!block_power) { free(tmp); free(kw); return -4; }
    for (bi = 0; bi < nblocks; bi++) {
        int start = bi * hop;
        double p = 0;
        for (k = 0; k < ch; k++) {
            double s = 0;
            for (i = 0; i < block; i++) {
                double v = kw[(start + i) * ch + k];
                s += v * v;
            }
            p += s / (double)block;
        }
        block_power[bi] = p;
    }
    sum = 0; used = 0;
    for (bi = 0; bi < nblocks; bi++) {
        double l = -0.691 + 10.0 * log10(block_power[bi] + 1e-20);
        if (l > abs_gate) { sum += block_power[bi]; used++; }
    }
    if (used == 0) {
        *lufs_out = -70.0f;
        free(tmp); free(kw); free(block_power);
        return 0;
    }
    ungated = sum / (double)used;
    rel_gate = -0.691 + 10.0 * log10(ungated + 1e-20) - 10.0;
    sum = 0; used = 0;
    for (bi = 0; bi < nblocks; bi++) {
        double l = -0.691 + 10.0 * log10(block_power[bi] + 1e-20);
        if (l > abs_gate && l > rel_gate) { sum += block_power[bi]; used++; }
    }
    if (used == 0) *lufs_out = -70.0f;
    else *lufs_out = (float)(-0.691 + 10.0 * log10(sum / (double)used + 1e-20));
    free(tmp); free(kw); free(block_power);
    return 0;
}

/* WSOLA pitch-preserving stretch. ratio = out_len / in_len. */
API int audio_stretch(const float *src, int n_in, int ch, float *dst, int n_out, int threads)
{
    int win = 1024, hop_out, hop_in, pos_out = 0, pos_in = 0;
    int i, k;
    (void)threads;
    if (!src || !dst) return -2;
    if (n_in < 1 || n_out < 1 || ch < 1 || threads < 1) return -1;
    if (n_in < win) win = n_in;
    hop_out = win / 4;
    if (hop_out < 1) hop_out = 1;
    hop_in = (int)((double)hop_out * (double)n_in / (double)n_out + 0.5);
    if (hop_in < 1) hop_in = 1;
    for (i = 0; i < n_out * ch; i++) dst[i] = 0.0f;
    while (pos_out < n_out) {
        int best = pos_in;
        int search = hop_in;
        int d, best_d = 0;
        double best_c = -1e300;
        if (pos_out > 0) {
            for (d = -search; d <= search; d++) {
                int cand = pos_in + d;
                double corr = 0;
                int t;
                if (cand < 0 || cand + win > n_in) continue;
                for (t = 0; t < hop_out && pos_out - hop_out + t >= 0 && cand + t < n_in; t++) {
                    corr += (double)dst[(pos_out - hop_out + t) * ch] * (double)src[(cand + t) * ch];
                }
                if (corr > best_c) { best_c = corr; best = cand; best_d = d; }
            }
            (void)best_d;
        }
        if (best < 0) best = 0;
        if (best + win > n_in) best = n_in - win;
        if (best < 0) best = 0;
        for (i = 0; i < win && pos_out + i < n_out; i++) {
            float w = 0.5f - 0.5f * cosf(2.0f * 3.14159265f * (float)i / (float)(win > 1 ? win - 1 : 1));
            for (k = 0; k < ch; k++) {
                float s = (best + i < n_in) ? src[(best + i) * ch + k] : 0.0f;
                dst[(pos_out + i) * ch + k] += s * w;
            }
        }
        pos_out += hop_out;
        pos_in += hop_in;
        if (pos_in >= n_in) pos_in = n_in - 1;
    }
    /* normalize overlap roughly by dividing by expected window sum ~1.5 for 75% overlap Hann? 
       Hann 75% overlap sums to about 2. Use a second pass estimate: divide by 2. */
    for (i = 0; i < n_out * ch; i++) dst[i] *= 0.5f;
    return 0;
}

API int audio_peaks(const float *src, int n, int ch, int bin, float *mins, float *maxs, int nbins, int threads)
{
    int b, i, k;
    (void)threads;
    if (!src || !mins || !maxs) return -2;
    if (n < 0 || ch < 1 || bin < 1 || nbins < 0 || threads < 1) return -1;
    for (b = 0; b < nbins; b++) {
        int start = b * bin;
        int end = start + bin;
        float mn = 0, mx = 0;
        int any = 0;
        if (end > n) end = n;
        for (i = start; i < end; i++) {
            for (k = 0; k < ch; k++) {
                float v = src[i * ch + k];
                if (!any) { mn = mx = v; any = 1; }
                else { if (v < mn) mn = v; if (v > mx) mx = v; }
            }
        }
        mins[b] = any ? mn : 0.0f;
        maxs[b] = any ? mx : 0.0f;
    }
    return 0;
}
