/* raster.c — Software 3D rasterizer (CPU-only, no GL).
 *
 * Real 3D pipeline: perspective transform -> triangle raster with z-buffer and
 * perspective-correct attribute interpolation -> per-pixel shading with 3-point
 * (or N-point) lighting, hard/PCF shadow map, PBR-ish metallic/rough specular,
 * emissive materials, distance fog, additive particle sprites, floor reflection
 * pass (blended), bloom (bright pass + separable blur), ACES tonemap, vignette,
 * supersample downsample to final resolution.
 *
 * Build: gcc -O2 -ffast-math -o raster raster.c -lm
 * Usage: raster <scene.bin> <out.raw RGB24>
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>

#define MAXLIGHTS 8

typedef struct { float x, y, z; } v3;

typedef struct {
    int type;          /* 0 = directional, 1 = point */
    v3 dir;            /* to-light dir (directional) or position (point) */
    v3 color;
    float intensity;
    float shadow;
    float radius;
} Light;

typedef struct {
    int mode;      /* 0 opaque, 1 alpha, 2 additive, 3 nocast, 4 decal(textura) */
    float alpha;
    int tex;       /* 1 = amostrar a textura no UV */
    int cull;      /* 1 = backface cull; 0 = two-sided (kits CC0 sao doubleSided) */
    int nverts, ntris;
    float *verts;  /* VSTRIDE floats per vertex */
    int32_t *tris; /* 3 int32 per tri */
} Batch;

typedef struct {
    int W, H, SS;
    v3 campos;
    float vp[16];
    int nlights;
    Light lights[MAXLIGHTS];
    v3 sky;
    float exposure, bloom, vignette, grain, fog_density;
    v3 fogcolor;
    int shadow_on, sm_w, sm_h;
    float lightvp[16];
    float shadow_bias, shadow_strength;
    int nbatch;
    Batch *batches;
    int tex_w, tex_h, tex_ch;
    unsigned char *texpix;
} Scene;

#define VSTRIDE 17
#define PX(i) ((i) * VSTRIDE)
#define POS(v, i) ((v) + PX(i))
#define NORM(v, i) ((v) + PX(i) + 3)
#define ALB(v, i) ((v) + PX(i) + 6)
#define EMI(v, i) ((v) + PX(i) + 9)
#define ROUGH(v, i) ((v)[PX(i) + 12])
#define METAL(v, i) ((v)[PX(i) + 13])
#define AOV(v, i) ((v)[PX(i) + 14])
#define UVU(v, i) ((v)[PX(i) + 15])
#define UVV(v, i) ((v)[PX(i) + 16])

static void die(const char *m) { fprintf(stderr, "raster error: %s\n", m); exit(2); }

static int rd_i32(FILE *f) { int32_t v; if (fread(&v, 4, 1, f) != 1) die("read i32"); return v; }
static float rd_f32(FILE *f) { float v; if (fread(&v, 4, 1, f) != 1) die("read f32"); return v; }
static void rd_v3(FILE *f, v3 *o) { o->x = rd_f32(f); o->y = rd_f32(f); o->z = rd_f32(f); }
static void rd_mat(FILE *f, float *m) { for (int i = 0; i < 16; i++) m[i] = rd_f32(f); }

/* textura RGBA crua: int32 w, int32 h, int32 ch, depois w*h*ch bytes */
static void load_texture(Scene *s, const char *path) {
    FILE *tf = fopen(path, "rb");
    if (!tf) { fprintf(stderr, "raster: sem textura (%s)\n", path); return; }
    int32_t w = 0, h = 0, ch = 0;
    if (fread(&w, 4, 1, tf) != 1 || fread(&h, 4, 1, tf) != 1 ||
        fread(&ch, 4, 1, tf) != 1 || w <= 0 || h <= 0 || ch < 3 || ch > 4) {
        fclose(tf); return;
    }
    size_t n = (size_t)w * h * ch;
    s->texpix = malloc(n);
    if (fread(s->texpix, 1, n, tf) != n) { free(s->texpix); s->texpix = NULL; }
    fclose(tf);
    s->tex_w = w; s->tex_h = h; s->tex_ch = ch;
}

static void sample_tex(const Scene *s, float u, float v, float *rgba) {
    if (!s->texpix) { rgba[0] = rgba[1] = rgba[2] = rgba[3] = 1.0f; return; }
    u = u - floorf(u); v = v - floorf(v);
    float fx = u * s->tex_w - 0.5f, fy = v * s->tex_h - 0.5f;
    int x0 = (int)floorf(fx), y0 = (int)floorf(fy);
    float tx = fx - x0, ty = fy - y0;
    int x1 = (x0 + 1) % s->tex_w, y1 = (y0 + 1) % s->tex_h;
    x0 = ((x0 % s->tex_w) + s->tex_w) % s->tex_w;
    y0 = ((y0 % s->tex_h) + s->tex_h) % s->tex_h;
    const int ch = s->tex_ch;
    const unsigned char *p00 = s->texpix + ((size_t)y0 * s->tex_w + x0) * ch;
    const unsigned char *p10 = s->texpix + ((size_t)y0 * s->tex_w + x1) * ch;
    const unsigned char *p01 = s->texpix + ((size_t)y1 * s->tex_w + x0) * ch;
    const unsigned char *p11 = s->texpix + ((size_t)y1 * s->tex_w + x1) * ch;
    for (int k = 0; k < 4; k++) {
        float c00 = (k < ch) ? p00[k] / 255.0f : 1.0f;
        float c10 = (k < ch) ? p10[k] / 255.0f : 1.0f;
        float c01 = (k < ch) ? p01[k] / 255.0f : 1.0f;
        float c11 = (k < ch) ? p11[k] / 255.0f : 1.0f;
        rgba[k] = (c00 * (1 - tx) + c10 * tx) * (1 - ty) +
                  (c01 * (1 - tx) + c11 * tx) * ty;
    }
}

static void load_scene(FILE *f, Scene *s) {
    char magic[4];
    if (fread(magic, 1, 4, f) != 4 || memcmp(magic, "S3D2", 4)) die("bad magic");
    s->W = rd_i32(f); s->H = rd_i32(f); s->SS = rd_i32(f);
    rd_v3(f, &s->campos);
    rd_mat(f, s->vp);
    s->nlights = rd_i32(f);
    if (s->nlights > MAXLIGHTS) die("too many lights");
    for (int i = 0; i < s->nlights; i++) {
        s->lights[i].type = rd_i32(f);
        rd_v3(f, &s->lights[i].dir);
        rd_v3(f, &s->lights[i].color);
        s->lights[i].intensity = rd_f32(f);
        s->lights[i].shadow = rd_f32(f);
        s->lights[i].radius = rd_f32(f);
    }
    rd_v3(f, &s->sky);
    s->exposure = rd_f32(f); s->bloom = rd_f32(f); s->vignette = rd_f32(f);
    s->grain = rd_f32(f); s->fog_density = rd_f32(f);
    rd_v3(f, &s->fogcolor);
    s->shadow_on = rd_i32(f); s->sm_w = rd_i32(f); s->sm_h = rd_i32(f);
    rd_mat(f, s->lightvp);
    s->shadow_bias = rd_f32(f); s->shadow_strength = rd_f32(f);
    /* caminho da textura RGBA crua (opcional) */
    {
        int tlen = rd_i32(f);
        if (tlen > 0 && tlen < 400) {
            char path[400];
            if (fread(path, 1, (size_t)tlen, f) != (size_t)tlen) die("read texpath");
            path[tlen] = 0;
            load_texture(s, path);
        }
    }
    s->nbatch = rd_i32(f);
    s->batches = calloc(s->nbatch, sizeof(Batch));
    for (int b = 0; b < s->nbatch; b++) {
        Batch *bb = &s->batches[b];
        bb->mode = rd_i32(f);
        bb->alpha = rd_f32(f);
        bb->tex = rd_i32(f);
        bb->cull = rd_i32(f);
        bb->nverts = rd_i32(f);
        bb->ntris = rd_i32(f);
        size_t nv = (size_t)bb->nverts * VSTRIDE;
        bb->verts = malloc(nv * sizeof(float));
        if (fread(bb->verts, sizeof(float), nv, f) != nv) die("read verts");
        size_t nt = (size_t)bb->ntris * 3;
        bb->tris = malloc(nt * sizeof(int32_t));
        if (fread(bb->tris, sizeof(int32_t), nt, f) != nt) die("read tris");
    }
}

/* ---------- math ---------- */
static inline void mat_apply(const float *m, const float *p, float *o) {
    /* row-major 4x4 * (x,y,z,1) */
    o[0] = m[0] * p[0] + m[1] * p[1] + m[2] * p[2] + m[3];
    o[1] = m[4] * p[0] + m[5] * p[1] + m[6] * p[2] + m[7];
    o[2] = m[8] * p[0] + m[9] * p[1] + m[10] * p[2] + m[11];
    o[3] = m[12] * p[0] + m[13] * p[1] + m[14] * p[2] + m[15];
}
static inline float vdot(const float *a, const float *b) { return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]; }
static inline void vnorm(float *a) {
    float l = sqrtf(vdot(a, a));
    if (l > 1e-12f) { a[0] /= l; a[1] /= l; a[2] /= l; }
}
static inline float clampf(float v, float a, float b) { return v < a ? a : (v > b ? b : v); }

/* ---------- framebuffers ---------- */
static int RW, RH;                 /* render size */
static float *pbuf;                /* buffer por amostra (acumula em cbuf) */
static float *cbuf;                /* rgb */
static float *zbuf;
static float *smbuf;               /* shadow depth (1/w-ish linear depth) */
static int SMW, SMH;

typedef struct { float x, y, z, w; } ClipV;

/* Rasterize a triangle given clip-space vertices (already divided handled inside). */
typedef struct {
    int w, h;
    float *depth;
    unsigned char *mask; /* optional coverage */
} DepthTarget;

/* Per-triangle prepared data */
typedef struct {
    float sx[3], sy[3];   /* screen px */
    float invw[3], z[3];
    int valid;
} Tri;

static int project(const float *vp, const float *pos, ClipV *out) {
    float c[4];
    mat_apply(vp, pos, c);
    /* near clip: keep samples with w > small positive */
    if (c[3] <= 1e-4f) return 0;
    float iw = 1.0f / c[3];
    out->x = (c[0] * iw * 0.5f + 0.5f);
    out->y = (1.0f - (c[1] * iw * 0.5f + 0.5f));
    out->z = c[2] * iw;
    out->w = c[3];
    return 1;
}

/* ---------------- shadow map pass ---------------- */
static void render_shadow(Scene *s) {
    if (!s->shadow_on) return;
    SMW = s->sm_w; SMH = s->sm_h;
    smbuf = malloc((size_t)SMW * SMH * sizeof(float));
    for (size_t i = 0; i < (size_t)SMW * SMH; i++) smbuf[i] = 1e30f;
    for (int b = 0; b < s->nbatch; b++) {
        Batch *bb = &s->batches[b];
        if (bb->mode != 0) continue;   /* only opaque casters */
        for (int t = 0; t < bb->ntris; t++) {
            int32_t *tri = bb->tris + t * 3;
            ClipV c0, c1, c2;
            if (!project(s->lightvp, POS(bb->verts, tri[0]), &c0)) continue;
            if (!project(s->lightvp, POS(bb->verts, tri[1]), &c1)) continue;
            if (!project(s->lightvp, POS(bb->verts, tri[2]), &c2)) continue;
            float x0 = c0.x * SMW, y0 = c0.y * SMH;
            float x1 = c1.x * SMW, y1 = c1.y * SMH;
            float x2 = c2.x * SMW, y2 = c2.y * SMH;
            /* backface cull in light space */
            float area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0);
            if (fabsf(area) < 1e-6f) continue;
            float d0 = c0.z, d1 = c1.z, d2 = c2.z;
            int minx = (int)floorf(fminf(x0, fminf(x1, x2)));
            int maxx = (int)ceilf(fmaxf(x0, fmaxf(x1, x2)));
            int miny = (int)floorf(fminf(y0, fminf(y1, y2)));
            int maxy = (int)ceilf(fmaxf(y0, fmaxf(y1, y2)));
            if (minx < 0) minx = 0; if (miny < 0) miny = 0;
            if (maxx > SMW - 1) maxx = SMW - 1;
            if (maxy > SMH - 1) maxy = SMH - 1;
            float inv = 1.0f / area;
            for (int py = miny; py <= maxy; py++) {
                float fy = py + 0.5f;
                for (int px = minx; px <= maxx; px++) {
                    float fx = px + 0.5f;
                    float w0 = ((x1 - fx) * (y2 - fy) - (x2 - fx) * (y1 - fy)) * inv;
                    float w1 = ((x2 - fx) * (y0 - fy) - (x0 - fx) * (y2 - fy)) * inv;
                    float w2 = 1.0f - w0 - w1;
                    if (w0 < 0.0f || w1 < 0.0f || w2 < 0.0f) continue;
                    float d = w0 * d0 + w1 * d1 + w2 * d2; /* linear NDC depth (ortho light) */
                    if (fabsf(d) > 1.0f) continue;   /* fora da faixa de profundidade da luz */
                    float *sp = smbuf + (size_t)py * SMW + px;
                    if (d < *sp) *sp = d;
                }
            }
        }
    }
}

/* PCF shadow lookup: returns visibility 0..1 */
static float shadow_lookup(const Scene *s, const float *P) {
    ClipV c;
    if (!project(s->lightvp, P, &c)) return 1.0f;
    float x = c.x * SMW - 0.5f, y = c.y * SMH - 0.5f;
    if (x < 0 || y < 0 || x >= SMW - 1 || y >= SMH - 1) return 1.0f;
    float ref = c.z + s->shadow_bias;
    int ix = (int)floorf(x), iy = (int)floorf(y);
    float fx = x - ix, fy = y - iy;
    float vis = 0.0f;
    for (int j = 0; j < 2; j++)
        for (int i = 0; i < 2; i++) {
            int px = ix + i, py = iy + j;
            if (px < 0) px = 0; if (py < 0) py = 0;
            if (px >= SMW) px = SMW - 1; if (py >= SMH) py = SMH - 1;
            float d = smbuf[(size_t)py * SMW + px];
            float f = (ref <= d) ? 1.0f : 0.0f;
            float wgt = (i ? fx : 1.0f - fx) * (j ? fy : 1.0f - fy);
            vis += f * wgt;
        }
    /* soften: mix toward 1 with strength */
    return 1.0f - (1.0f - vis) * s->shadow_strength;
}

/* ---------------- shading ---------------- */
static inline float aces(float x) {
    /* Narkowicz ACES approximation */
    const float a = 2.51f, b = 0.03f, c = 2.43f, d = 0.59f, e = 0.14f;
    return clampf((x * (a * x + b)) / (x * (c * x + d) + e), 0.0f, 1.0f);
}

#define SHADE
static void shade_pixel(const Scene *s, const float *P, float *N, const float *albedo,
                        const float *emi, float rough, float metal, float ao,
                        float *out) {
    float V[3] = { s->campos.x - P[0], s->campos.y - P[1], s->campos.z - P[2] };
    vnorm(V);
    float ndv = vdot(N, V);
    if (ndv < 0.0f) { N[0] = -N[0]; N[1] = -N[1]; N[2] = -N[2]; ndv = -ndv; }

    float spec_pow = 2.0f / (rough * rough * rough * rough + 1e-3f) - 2.0f;
    if (spec_pow < 1.0f) spec_pow = 1.0f;
    if (spec_pow > 4096.0f) spec_pow = 4096.0f;
    float spec_norm = (spec_pow + 8.0f) / 25.13f;

    float r = s->sky.x * albedo[0] * ao * 0.9f;
    float g = s->sky.y * albedo[1] * ao * 0.9f;
    float b = s->sky.z * albedo[2] * ao * 0.9f;

    /* cheap ambient gradient: brighter toward up */
    float up = 0.5f + 0.5f * N[1];
    r *= (0.45f + 0.75f * up);
    g *= (0.45f + 0.75f * up);
    b *= (0.55f + 0.75f * up);

    float diff_col[3] = { albedo[0] * (1.0f - metal), albedo[1] * (1.0f - metal), albedo[2] * (1.0f - metal) };
    float spec_tint[3] = { albedo[0] * metal + (1.0f - metal), albedo[1] * metal + (1.0f - metal), albedo[2] * metal + (1.0f - metal) };

    for (int li = 0; li < s->nlights; li++) {
        const Light *L = &s->lights[li];
        float lv[3];
        if (L->type == 0) {
            lv[0] = L->dir.x; lv[1] = L->dir.y; lv[2] = L->dir.z;
        } else {
            lv[0] = L->dir.x - P[0]; lv[1] = L->dir.y - P[1]; lv[2] = L->dir.z - P[2];
        }
        float dist = sqrtf(vdot(lv, lv)) + 1e-6f;
        vnorm(lv);
        float atten = 1.0f;
        if (L->type == 1) {
            atten = 1.0f / (1.0f + (dist * dist) / (L->radius * L->radius + 1e-4f));
        }
        float ndl = vdot(N, lv);
        if (ndl <= 0.0f) continue;
        float sh = 1.0f;
        if (L->shadow > 0.5f && s->shadow_on) sh = shadow_lookup(s, P);
        float spec = 0.0f;
        if (rough < 0.45f) {
            float H[3] = { lv[0] + V[0], lv[1] + V[1], lv[2] + V[2] };
            vnorm(H);
            spec = powf(fmaxf(vdot(N, H), 0.0f), spec_pow) * spec_norm;
            /* roughness attenuation: broad lobes on rough surfaces must not wash
               out the albedo (energy-conserving-ish; matte stays matte) */
            spec *= 1.0f / (1.0f + 22.0f * rough * rough);
        } else {
            /* matte: lobe já seria < 3% do diffuse — evita 3 powf por amostra */
            float H[3] = { lv[0] + V[0], lv[1] + V[1], lv[2] + V[2] };
            vnorm(H);
            float nh = fmaxf(vdot(N, H), 0.0f);
            spec = nh * nh * nh * nh / (1.0f + 22.0f * rough * rough) * 0.18f;
        }
        float k = atten * sh * L->intensity;
        r += (diff_col[0] * ndl + spec_tint[0] * spec) * k * L->color.x;
        g += (diff_col[1] * ndl + spec_tint[1] * spec) * k * L->color.y;
        b += (diff_col[2] * ndl + spec_tint[2] * spec) * k * L->color.z;
    }

    /* fog antes da emissão: o céu (emissivo) não é lavado pela neblina */
    float dist = sqrtf((P[0] - s->campos.x) * (P[0] - s->campos.x) +
                       (P[1] - s->campos.y) * (P[1] - s->campos.y) +
                       (P[2] - s->campos.z) * (P[2] - s->campos.z));
    float fog = (1.0f - expf(-dist * s->fog_density)) * ao;  /* ao=0 => sem neblina (céu) */
    if (fog > 0.0f) {
        r = r * (1 - fog) + s->fogcolor.x * fog;
        g = g * (1 - fog) + s->fogcolor.y * fog;
        b = b * (1 - fog) + s->fogcolor.z * fog;
    }

    r += emi[0]; g += emi[1]; b += emi[2];
    out[0] = r; out[1] = g; out[2] = b;
}

static void render_scene(Scene *s) {
    int NS = s->SS;
    if (NS < 1) NS = 1;
    if (NS > 4) NS = 4;
    RW = s->W; RH = s->H;
    size_t npix = (size_t)RW * RH;
    cbuf = calloc(npix * 3, sizeof(float));
    pbuf = calloc(npix * 3, sizeof(float));
    zbuf = malloc(npix * sizeof(float));

    float px_scale_x = (float)RW, px_scale_y = (float)RH;

    /* grade rotacionada: 1..4 amostras por pixel (AA real sem super-buffer) */
    static const float soff[4][2] = {{0.500f, 0.500f},
                                     {0.250f, 0.750f},
                                     {0.750f, 0.250f},
                                     {0.125f, 0.375f}};

  for (int sp = 0; sp < NS; sp++) {
    float sofx = soff[sp][0], sofy = soff[sp][1];
    for (size_t i = 0; i < npix; i++) zbuf[i] = 1e30f;
    memset(pbuf, 0, npix * 3 * sizeof(float));

    for (int b = 0; b < s->nbatch; b++) {
        Batch *bb = &s->batches[b];
        int additive = (bb->mode == 2);
        int alpha_mode = (bb->mode == 1);
        int decal = (bb->mode == 4);
        for (int t = 0; t < bb->ntris; t++) {
            int32_t *tri = bb->tris + t * 3;
            ClipV c[3];
            int ii[3] = { tri[0], tri[1], tri[2] };
            int ok = 1;
            for (int k = 0; k < 3; k++) {
                if (!project(s->vp, POS(bb->verts, tri[k]), &c[k])) { ok = 0; break; }
            }
            if (!ok) continue;
            float X[3], Y[3], IW[3], Z[3];
            for (int k = 0; k < 3; k++) {
                X[k] = c[k].x * px_scale_x;
                Y[k] = c[k].y * px_scale_y;
                IW[k] = 1.0f / c[k].w;
                Z[k] = c[k].z;
            }
            float area = (X[1] - X[0]) * (Y[2] - Y[0]) - (X[2] - X[0]) * (Y[1] - Y[0]);
            if (area <= 1e-6f) {
                /* face traseira: descarta se o batch pede culling; senao inverte a
                   ordem para rasterizar dos dois lados (kits CC0 sao doubleSided) */
                if (bb->cull || area > -1e-6f) continue;
                float t;
                t = X[1]; X[1] = X[2]; X[2] = t;
                t = Y[1]; Y[1] = Y[2]; Y[2] = t;
                t = IW[1]; IW[1] = IW[2]; IW[2] = t;
                t = Z[1]; Z[1] = Z[2]; Z[2] = t;
                int ti = ii[1]; ii[1] = ii[2]; ii[2] = ti;
                area = -area;
            }
            int minx = (int)floorf(fminf(X[0], fminf(X[1], X[2])));
            int maxx = (int)ceilf(fmaxf(X[0], fmaxf(X[1], X[2])));
            int miny = (int)floorf(fminf(Y[0], fminf(Y[1], Y[2])));
            int maxy = (int)ceilf(fmaxf(Y[0], fmaxf(Y[1], Y[2])));
            if (minx < 0) minx = 0; if (miny < 0) miny = 0;
            if (maxx > RW - 1) maxx = RW - 1;
            if (maxy > RH - 1) maxy = RH - 1;
            if (minx > maxx || miny > maxy) continue;
            float inv_area = 1.0f / area;
            const float *v0 = bb->verts + PX(ii[0]);
            const float *v1 = bb->verts + PX(ii[1]);
            const float *v2 = bb->verts + PX(ii[2]);
            for (int py = miny; py <= maxy; py++) {
                float fy = py + sofy;
                for (int px = minx; px <= maxx; px++) {
                    float fx = px + sofx;
                    float w0 = ((X[1] - fx) * (Y[2] - fy) - (X[2] - fx) * (Y[1] - fy)) * inv_area;
                    float w1 = ((X[2] - fx) * (Y[0] - fy) - (X[0] - fx) * (Y[2] - fy)) * inv_area;
                    float w2 = 1.0f - w0 - w1;
                    if (w0 < 0.0f || w1 < 0.0f || w2 < 0.0f) continue;
                    /* perspective-correct interpolation */
                    float iw = w0 * IW[0] + w1 * IW[1] + w2 * IW[2];
                    float z = w0 * Z[0] + w1 * Z[1] + w2 * Z[2];
                    size_t idx = (size_t)py * RW + px;
                    if (z < -1.0f || z > 1.0f) continue;
                    if (z >= zbuf[idx] - 1e-6f) continue;
                    float b0 = w0 * IW[0] / iw, b1 = w1 * IW[1] / iw, b2 = w2 * IW[2] / iw;
                    float P[3], N[3], alb[3], emi[3];
                    for (int k = 0; k < 3; k++) {
                        P[k] = b0 * v0[k] + b1 * v1[k] + b2 * v2[k];
                        N[k] = b0 * v0[3 + k] + b1 * v1[3 + k] + b2 * v2[3 + k];
                        alb[k] = b0 * v0[6 + k] + b1 * v1[6 + k] + b2 * v2[6 + k];
                        emi[k] = b0 * v0[9 + k] + b1 * v1[9 + k] + b2 * v2[9 + k];
                    }
                    vnorm(N);
                    float rough = b0 * v0[12] + b1 * v1[12] + b2 * v2[12];
                    float metal = b0 * v0[13] + b1 * v1[13] + b2 * v2[13];
                    float ao = b0 * v0[14] + b1 * v1[14] + b2 * v2[14];
                    float texa = 1.0f;
                    float tex_rgb[3] = {1.0f, 1.0f, 1.0f};
                    if (bb->tex) {
                        float uu = b0 * UVU(v0, 0) + b1 * UVU(v1, 0) + b2 * UVU(v2, 0);
                        float vv = b0 * UVV(v0, 0) + b1 * UVV(v1, 0) + b2 * UVV(v2, 0);
                        float rgba[4];
                        sample_tex(s, uu, vv, rgba);
                        tex_rgb[0] = rgba[0]; tex_rgb[1] = rgba[1]; tex_rgb[2] = rgba[2];
                        texa = rgba[3];
                    }
                    float col[3];
                    if (decal) {
                        /* rosto: o desenho do atlas entra tingido pela luz do
                           pixel (albedo branco), sem virar adesivo chapado */
                        float white[3] = {1.0f, 1.0f, 1.0f};
                        shade_pixel(s, P, N, white, emi, rough, metal, ao, col);
                        col[0] *= tex_rgb[0]; col[1] *= tex_rgb[1]; col[2] *= tex_rgb[2];
                    } else {
                        alb[0] *= tex_rgb[0]; alb[1] *= tex_rgb[1]; alb[2] *= tex_rgb[2];
                        shade_pixel(s, P, N, alb, emi, rough, metal, ao, col);
                    }
                    float *dst = pbuf + idx * 3;
                    if (decal) {
                        float a = texa * bb->alpha;
                        if (a <= 0.002f) continue;
                        dst[0] = dst[0] * (1 - a) + col[0] * a;
                        dst[1] = dst[1] * (1 - a) + col[1] * a;
                        dst[2] = dst[2] * (1 - a) + col[2] * a;
                    } else if (additive) {
                        dst[0] += col[0]; dst[1] += col[1]; dst[2] += col[2];
                    } else if (alpha_mode) {
                        float a = bb->alpha;
                        dst[0] = dst[0] * (1 - a) + col[0] * a;
                        dst[1] = dst[1] * (1 - a) + col[1] * a;
                        dst[2] = dst[2] * (1 - a) + col[2] * a;
                        if (z < zbuf[idx]) zbuf[idx] = z;
                    } else {
                        zbuf[idx] = z;
                        dst[0] = col[0]; dst[1] = col[1]; dst[2] = col[2];
                    }
                }
            }
        }
    }
    /* acumula a amostra */
    for (size_t i = 0; i < npix * 3; i++) cbuf[i] += pbuf[i];
  }
}

/* additive glow sprites are passed as batches of 2 tris (quads) already in
 * world space facing camera, so no special path needed. */

/* ---------------- bloom + tonemap + resolve ---------------- */
static void box_blur(float *src, float *dst, int w, int h, int r) {
    /* separable box blur, 2 passes */
    float *tmp = malloc((size_t)w * h * 3 * sizeof(float));
    for (int y = 0; y < h; y++) {
        for (int x = 0; x < w; x++) {
            float acc[3] = {0, 0, 0};
            int cnt = 0;
            for (int dx = -r; dx <= r; dx++) {
                int xx = x + dx; if (xx < 0) xx = 0; if (xx >= w) xx = w - 1;
                for (int c = 0; c < 3; c++) acc[c] += src[((size_t)y * w + xx) * 3 + c];
                cnt++;
            }
            for (int c = 0; c < 3; c++) tmp[((size_t)y * w + x) * 3 + c] = acc[c] / cnt;
        }
    }
    for (int y = 0; y < h; y++) {
        for (int x = 0; x < w; x++) {
            float acc[3] = {0, 0, 0};
            int cnt = 0;
            for (int dy = -r; dy <= r; dy++) {
                int yy = y + dy; if (yy < 0) yy = 0; if (yy >= h) yy = h - 1;
                for (int c = 0; c < 3; c++) acc[c] += tmp[((size_t)yy * w + x) * 3 + c];
                cnt++;
            }
            for (int c = 0; c < 3; c++) dst[((size_t)y * w + x) * 3 + c] = acc[c] / cnt;
        }
    }
    free(tmp);
}

static void write_output(Scene *s, const char *path) {
    int W = s->W, H = s->H, SS = s->SS;
    float *img = malloc((size_t)W * H * 3 * sizeof(float));

    /* resolve: média das NS amostras rotacionadas por pixel */
    int NS = SS < 1 ? 1 : (SS > 4 ? 4 : SS);
    float inv = 1.0f / (float)NS;
    for (size_t i = 0; i < (size_t)W * H * 3; i++) img[i] = cbuf[i] * inv;

    if (s->bloom > 0.0f) {
        int bw = W / 2, bh = H / 2;
        float *bright = calloc((size_t)bw * bh * 3, sizeof(float));
        for (int y = 0; y < bh; y++) {
            for (int x = 0; x < bw; x++) {
                float acc[3] = {0, 0, 0};
                for (int j = 0; j < 2; j++)
                    for (int i = 0; i < 2; i++) {
                        const float *p = img + (((size_t)(y * 2 + j)) * W + (x * 2 + i)) * 3;
                        acc[0] += p[0]; acc[1] += p[1]; acc[2] += p[2];
                    }
                for (int c = 0; c < 3; c++) {
                    float v = acc[c] * 0.25f;
                    float l = v - 1.05f;
                    bright[((size_t)y * bw + x) * 3 + c] = l > 0 ? l : 0.0f;
                }
            }
        }
        float *blur1 = malloc((size_t)bw * bh * 3 * sizeof(float));
        float *blur2 = malloc((size_t)bw * bh * 3 * sizeof(float));
        box_blur(bright, blur1, bw, bh, 5);
        box_blur(blur1, blur2, bw, bh, 11);
        for (int y = 0; y < H; y++) {
            int by = y / 2; if (by >= bh) by = bh - 1;
            for (int x = 0; x < W; x++) {
                int bx = x / 2; if (bx >= bw) bx = bw - 1;
                const float *p = blur2 + ((size_t)by * bw + bx) * 3;
                float *o = img + ((size_t)y * W + x) * 3;
                o[0] += p[0] * s->bloom; o[1] += p[1] * s->bloom; o[2] += p[2] * s->bloom;
            }
        }
        free(bright); free(blur1); free(blur2);
    }

    FILE *f = fopen(path, "wb");
    if (!f) die("cannot open output");
    unsigned char *row = malloc((size_t)W * 3);
    for (int y = 0; y < H; y++) {
        for (int x = 0; x < W; x++) {
            const float *p = img + ((size_t)y * W + x) * 3;
            float r = aces(p[0] * s->exposure);
            float g = aces(p[1] * s->exposure);
            float b = aces(p[2] * s->exposure);
            /* vignette */
            float nx = (x + 0.5f) / W - 0.5f, ny = (y + 0.5f) / H - 0.5f;
            float vig = 1.0f - s->vignette * (nx * nx + ny * ny) * 2.2f;
            if (vig < 0.0f) vig = 0.0f;
            r *= vig; g *= vig; b *= vig;
            /* gamma 2.2 encode */
            r = powf(fmaxf(r, 0.0f), 1.0f / 2.2f);
            g = powf(fmaxf(g, 0.0f), 1.0f / 2.2f);
            b = powf(fmaxf(b, 0.0f), 1.0f / 2.2f);
            /* dither/grain */
            if (s->grain > 0.0f) {
                unsigned hsh = (unsigned)(x * 73856093u ^ y * 19349663u);
                float n = ((hsh & 1023) / 512.0f - 1.0f) * s->grain;
                r += n; g += n; b += n;
            }
            row[x * 3 + 0] = (unsigned char)clampf(r * 255.0f + 0.5f, 0, 255);
            row[x * 3 + 1] = (unsigned char)clampf(g * 255.0f + 0.5f, 0, 255);
            row[x * 3 + 2] = (unsigned char)clampf(b * 255.0f + 0.5f, 0, 255);
        }
        fwrite(row, 3, W, f);
    }
    fclose(f);
    free(row);
    free(img);
}

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "usage: %s scene.bin out.raw\n", argv[0]); return 2; }
    FILE *f = fopen(argv[1], "rb");
    if (!f) die("cannot open scene");
    Scene s;
    memset(&s, 0, sizeof(s));
    load_scene(f, &s);
    fclose(f);
    render_shadow(&s);
    render_scene(&s);
    write_output(&s, argv[2]);
    return 0;
}
