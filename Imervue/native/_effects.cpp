// Later develop stages and the Paint brush blend: 3D LUT, local-mask alpha
// maps and blend, film-grain box blur and noise add, lens flare, split
// toning, channel mixer, threshold, gradient map, and the "normal" brush dab.
//
// As in _develop.cpp, the float32 / float64 mix of the NumPy reference is
// followed operation for operation (a NumPy float32 array meeting a Python
// float stays float32; meeting a float64 array, or an int32 array, it
// becomes float64). Lens flare calls exp(), whose rounding differs between
// NumPy's SIMD code and the C library; there the agreed rule (at most 1 per
// 8-bit channel) applies, everywhere else the output is meant to be equal.

#include "_common.hpp"

#include <array>
#include <cmath>

namespace {

using imervue_native::for_each_pixel;
using imervue_native::parallel_rows;
using imervue_native::rgba_pair;
using imervue_native::RowView;
using imervue_native::View;

constexpr float kMaxByte = 255.0f;

inline float clip01(float v) {
    return v < 0.0f ? 0.0f : (v > 1.0f ? 1.0f : v);
}

inline double clip01d(double v) {
    return v < 0.0 ? 0.0 : (v > 1.0 ? 1.0 : v);
}

inline std::uint8_t byte_of(float v) {
    v = v < 0.0f ? 0.0f : (v > kMaxByte ? kMaxByte : v);
    return static_cast<std::uint8_t>(v);
}

bool parse_triple(PyObject* seq, double out[3]) {
    return PyArg_ParseTuple(seq, "ddd", &out[0], &out[1], &out[2]) != 0;
}

// ---------------------------------------------------------------------------
// 3D LUT (image/lut._apply_3d and the blend of apply_cube_lut)
// ---------------------------------------------------------------------------

// lut3d(src, dst, table: float32[n, n, n, 3] (B, G, R, rgb), dmin, dmax, intensity)
PyObject* lut3d(PyObject*, PyObject* args) {
    PyObject* src_obj = nullptr;
    PyObject* dst_obj = nullptr;
    PyObject* table_obj = nullptr;
    PyObject* dmin_obj = nullptr;
    PyObject* dmax_obj = nullptr;
    double intensity = 1.0;
    if (!PyArg_ParseTuple(args, "OOOOOd", &src_obj, &dst_obj, &table_obj, &dmin_obj, &dmax_obj,
                          &intensity)) {
        return nullptr;
    }
    double dmin[3];
    double dmax[3];
    if (!parse_triple(dmin_obj, dmin) || !parse_triple(dmax_obj, dmax)) {
        return nullptr;
    }
    View src;
    View dst;
    View table;
    if (!rgba_pair(src_obj, dst_obj, src, dst) || !table.acquire(table_obj, 4, 4, false, "table")) {
        return nullptr;
    }
    const Py_ssize_t size = table.dim(0);
    if (size < 2 || table.dim(1) != size || table.dim(2) != size || table.dim(3) != 3) {
        PyErr_SetString(PyExc_ValueError, "table must be n x n x n x 3 with n >= 2");
        return nullptr;
    }
    const auto* t = table.data<const float>();
    std::array<float, 3> lo{};
    std::array<float, 3> span{};
    for (int c = 0; c < 3; ++c) {
        lo[c] = static_cast<float>(dmin[c]);
        const float width = static_cast<float>(dmax[c]) - lo[c];
        span[c] = std::max(width, static_cast<float>(1e-6));
    }
    const auto n = static_cast<int>(size - 1);
    const float n_f = static_cast<float>(n);
    const float keep = static_cast<float>(1.0 - intensity);
    Py_BEGIN_ALLOW_THREADS
    for_each_pixel(src, dst, [&](const std::uint8_t* p, std::uint8_t* q) {
        int i0[3];
        int i1[3];
        double f[3];
        for (int c = 0; c < 3; ++c) {
            const float unit = static_cast<float>(p[c]) / kMaxByte;
            const float scaled = clip01((unit - lo[c]) / span[c]) * n_f;
            i0[c] = static_cast<int>(std::floor(scaled));
            i1[c] = std::min(i0[c] + 1, n);
            f[c] = static_cast<double>(scaled) - static_cast<double>(i0[c]);
        }
        auto at = [&](int b, int g, int r, int ch) {
            return static_cast<double>(t[((static_cast<Py_ssize_t>(b) * size + g) * size + r) * 3 + ch]);
        };
        for (int ch = 0; ch < 3; ++ch) {
            const double c00 = at(i0[2], i0[1], i0[0], ch) * (1 - f[0]) + at(i0[2], i0[1], i1[0], ch) * f[0];
            const double c10 = at(i0[2], i1[1], i0[0], ch) * (1 - f[0]) + at(i0[2], i1[1], i1[0], ch) * f[0];
            const double c01 = at(i1[2], i0[1], i0[0], ch) * (1 - f[0]) + at(i1[2], i0[1], i1[0], ch) * f[0];
            const double c11 = at(i1[2], i1[1], i0[0], ch) * (1 - f[0]) + at(i1[2], i1[1], i1[0], ch) * f[0];
            const double c0 = c00 * (1 - f[1]) + c10 * f[1];
            const double c1 = c01 * (1 - f[1]) + c11 * f[1];
            const double applied = clip01d(c0 * (1 - f[2]) + c1 * f[2]);
            const float original = (static_cast<float>(p[ch]) / kMaxByte) * keep;
            const double blended = clip01d(static_cast<double>(original) + applied * intensity);
            q[ch] = static_cast<std::uint8_t>(blended * 255.0 + 0.5);
        }
    });
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

// ---------------------------------------------------------------------------
// Local masks (image/masks.py): alpha maps and the blend
// ---------------------------------------------------------------------------

constexpr double kFeatherMin = 1e-3;

// masks._feather_curve for one distance.
inline float feather_curve(float d, double inside, double outside) {
    if (outside - inside < kFeatherMin) {
        return d <= static_cast<float>(inside) ? 1.0f : 0.0f;
    }
    const float t = clip01((static_cast<float>(outside) - d) / static_cast<float>(outside - inside));
    return (t * t) * (3.0f - 2.0f * t);
}

enum MaskKind { kRadial = 0, kLinear = 1, kBrush = 2 };

void radial_alpha(float* out, Py_ssize_t h, Py_ssize_t w, const double* q) {
    const float cx = static_cast<float>(q[0]);
    const float cy = static_cast<float>(q[1]);
    const float rx = static_cast<float>(q[2]);
    const float ry = static_cast<float>(q[3]);
    const double inside = q[4];
    parallel_rows(h, [&](Py_ssize_t first, Py_ssize_t last) {
        for (Py_ssize_t y = first; y < last; ++y) {
            const float dy = (static_cast<float>(y) - cy) / ry;
            for (Py_ssize_t x = 0; x < w; ++x) {
                const float dx = (static_cast<float>(x) - cx) / rx;
                const float norm = std::sqrt(dx * dx + dy * dy);
                out[y * w + x] = feather_curve(norm, inside, 1.0);
            }
        }
    });
}

void linear_alpha(float* out, Py_ssize_t h, Py_ssize_t w, const double* q) {
    const float x0 = static_cast<float>(q[0]);
    const float y0 = static_cast<float>(q[1]);
    const float dx = static_cast<float>(q[2]);
    const float dy = static_cast<float>(q[3]);
    const float length_sq = static_cast<float>(q[4]);
    const float start = static_cast<float>(q[5]);
    const float end = static_cast<float>(q[6]);
    const float band = static_cast<float>(q[7]);
    parallel_rows(h, [&](Py_ssize_t first, Py_ssize_t last) {
        for (Py_ssize_t y = first; y < last; ++y) {
            const float along_y = (static_cast<float>(y) - y0) * dy;
            for (Py_ssize_t x = 0; x < w; ++x) {
                const float t = ((static_cast<float>(x) - x0) * dx + along_y) / length_sq;
                float a = 0.0f;
                if (t <= start) {
                    a = 1.0f;
                } else if (t < end) {
                    a = 1.0f - (t - start) / band;
                }
                out[y * w + x] = a;
            }
        }
    });
}

// Brush points (x, y, radius): only each point's bounding box can change.
void brush_alpha(float* out, Py_ssize_t h, Py_ssize_t w, const View& points, double feather) {
    const auto* pts = points.data<const double>();
    const Py_ssize_t count = points.rows();
    std::fill(out, out + h * w, 0.0f);
    for (Py_ssize_t k = 0; k < count; ++k) {
        const double px = pts[3 * k];
        const double py = pts[3 * k + 1];
        const double radius = pts[3 * k + 2];
        const double inside = radius * (1.0 - feather);
        const float fx = static_cast<float>(px);
        const float fy = static_cast<float>(py);
        const double x_lo = std::floor(px - radius) - 1.0;
        const double x_hi = std::ceil(px + radius) + 1.0;
        const double y_lo = std::floor(py - radius) - 1.0;
        const double y_hi = std::ceil(py + radius) + 1.0;
        if (x_hi < 0 || y_hi < 0 || x_lo >= static_cast<double>(w) || y_lo >= static_cast<double>(h)) {
            continue;
        }
        const Py_ssize_t x0 = std::max<Py_ssize_t>(0, static_cast<Py_ssize_t>(x_lo));
        const Py_ssize_t x1 = std::min<Py_ssize_t>(w - 1, static_cast<Py_ssize_t>(x_hi));
        const Py_ssize_t y0 = std::max<Py_ssize_t>(0, static_cast<Py_ssize_t>(y_lo));
        const Py_ssize_t y1 = std::min<Py_ssize_t>(h - 1, static_cast<Py_ssize_t>(y_hi));
        parallel_rows(y1 - y0 + 1, [&](Py_ssize_t first, Py_ssize_t last) {
            for (Py_ssize_t y = y0 + first; y < y0 + last; ++y) {
                const float ddy = static_cast<float>(y) - fy;
                for (Py_ssize_t x = x0; x <= x1; ++x) {
                    const float ddx = static_cast<float>(x) - fx;
                    const float dist = std::sqrt(ddx * ddx + ddy * ddy);
                    const float dab = feather_curve(dist, inside, radius);
                    float& cell = out[y * w + x];
                    cell = std::max(cell, dab);
                }
            }
        });
    }
}

// mask_alpha(out: float32[h, w], kind, params: tuple of float, points: float64[k, 3], feather)
// kind 0 radial (cx, cy, rx, ry, inside), 1 linear (x0, y0, dx, dy, length_sq, start, end,
// band), 2 brush (points (x, y, radius); params unused).
PyObject* mask_alpha(PyObject*, PyObject* args) {
    PyObject* out_obj = nullptr;
    int kind = 0;
    PyObject* params_obj = nullptr;
    PyObject* points_obj = nullptr;
    double feather = 0.0;
    if (!PyArg_ParseTuple(args, "OiO!Od", &out_obj, &kind, &PyTuple_Type, &params_obj,
                          &points_obj, &feather)) {
        return nullptr;
    }
    constexpr Py_ssize_t kMaxParams = 8;
    double q[kMaxParams] = {};
    const Py_ssize_t given = PyTuple_GET_SIZE(params_obj);
    if (given > kMaxParams) {
        PyErr_SetString(PyExc_ValueError, "too many mask parameters");
        return nullptr;
    }
    for (Py_ssize_t i = 0; i < given; ++i) {
        q[i] = PyFloat_AsDouble(PyTuple_GET_ITEM(params_obj, i));
        if (q[i] == -1.0 && PyErr_Occurred()) {
            return nullptr;
        }
    }
    View out;
    View points;
    if (!out.acquire(out_obj, 2, 4, true, "out")
        || !points.acquire(points_obj, 2, 8, false, "points")) {
        return nullptr;
    }
    if (points.cols() != 3 || kind < kRadial || kind > kBrush) {
        PyErr_SetString(PyExc_ValueError, "kind must be 0-2 and points k x 3");
        return nullptr;
    }
    auto* a = out.data<float>();
    const Py_ssize_t h = out.rows();
    const Py_ssize_t w = out.cols();
    Py_BEGIN_ALLOW_THREADS
    if (kind == kRadial) {
        radial_alpha(a, h, w, q);
    } else if (kind == kLinear) {
        linear_alpha(a, h, w, q);
    } else {
        brush_alpha(a, h, w, points, feather);
    }
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

// alpha_blend(base, dst, adjusted, alpha: float32[h, w]): base * (1 - a) + adjusted * a.
PyObject* alpha_blend(PyObject*, PyObject* args) {
    PyObject* base_obj = nullptr;
    PyObject* adj_obj = nullptr;
    PyObject* alpha_obj = nullptr;
    PyObject* dst_obj = nullptr;
    if (!PyArg_ParseTuple(args, "OOOO", &base_obj, &dst_obj, &adj_obj, &alpha_obj)) {
        return nullptr;
    }
    View base;
    View dst;
    View adjusted;
    View alpha;
    if (!rgba_pair(base_obj, dst_obj, base, dst) || !adjusted.acquire(adj_obj, 3, 1, false, "adjusted")
        || !alpha.acquire(alpha_obj, 2, 4, false, "alpha")) {
        return nullptr;
    }
    if (adjusted.rows() != base.rows() || adjusted.cols() != base.cols() || adjusted.dim(2) != 4
        || alpha.rows() != base.rows() || alpha.cols() != base.cols()) {
        PyErr_SetString(PyExc_ValueError, "adjusted and alpha must match base");
        return nullptr;
    }
    const auto* adj = adjusted.data<const std::uint8_t>();
    const auto* a = alpha.data<const float>();
    const auto* b = base.data<const std::uint8_t>();
    Py_BEGIN_ALLOW_THREADS
    for_each_pixel(base, dst, [&](const std::uint8_t* p, std::uint8_t* q) {
        const Py_ssize_t i = (p - b) / 4;
        const float weight = a[i];
        const float keep = 1.0f - weight;
        for (int c = 0; c < 3; ++c) {
            const float v = static_cast<float>(p[c]) * keep + static_cast<float>(adj[4 * i + c]) * weight;
            q[c] = byte_of(v);
        }
    });
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

// ---------------------------------------------------------------------------
// Film grain (image/film_grain.py): box blur and noise add
// ---------------------------------------------------------------------------

// box_blur(field: float32[h, w], out: float32[h, w], radius): the summed-area
// blur of film_grain._box_blur, with its edge padding and float32 running sums.
PyObject* box_blur(PyObject*, PyObject* args) {
    PyObject* src_obj = nullptr;
    PyObject* dst_obj = nullptr;
    Py_ssize_t radius = 1;
    if (!PyArg_ParseTuple(args, "OOn", &src_obj, &dst_obj, &radius)) {
        return nullptr;
    }
    View src;
    View dst;
    if (!src.acquire(src_obj, 2, 4, false, "field") || !dst.acquire(dst_obj, 2, 4, true, "out")
        || !imervue_native::same_shape(src, dst)) {
        return nullptr;
    }
    if (radius < 1 || src.rows() < 1 || src.cols() < 1) {
        PyErr_SetString(PyExc_ValueError, "radius must be at least 1 and the field non-empty");
        return nullptr;
    }
    const Py_ssize_t h = src.rows();
    const Py_ssize_t w = src.cols();
    const Py_ssize_t k = 2 * radius + 1;
    const Py_ssize_t pw = w + 2 * radius;
    const auto* in = src.data<const float>();
    auto* out = dst.data<float>();
    const float area = static_cast<float>(k * k);
    Py_BEGIN_ALLOW_THREADS
    // Pass 1, down each padded column: window sums of k rows (h x pw).
    std::vector<float> rows_summed(static_cast<std::size_t>(h * pw));
    parallel_rows(pw, [&](Py_ssize_t first, Py_ssize_t last) {
        std::vector<float> csum(static_cast<std::size_t>(h + 2 * radius + 1));
        for (Py_ssize_t px = first; px < last; ++px) {
            const Py_ssize_t x = std::min(std::max<Py_ssize_t>(px - radius, 0), w - 1);
            csum[0] = 0.0f;
            for (Py_ssize_t py = 0; py < h + 2 * radius; ++py) {
                const Py_ssize_t y = std::min(std::max<Py_ssize_t>(py - radius, 0), h - 1);
                csum[py + 1] = csum[py] + in[y * w + x];
            }
            for (Py_ssize_t y = 0; y < h; ++y) {
                rows_summed[y * pw + px] = csum[y + k] - csum[y];
            }
        }
    });
    // Pass 2, along each row: window sums of k columns, then the mean.
    parallel_rows(h, [&](Py_ssize_t first, Py_ssize_t last) {
        std::vector<float> csum(static_cast<std::size_t>(pw + 1));
        for (Py_ssize_t y = first; y < last; ++y) {
            csum[0] = 0.0f;
            for (Py_ssize_t px = 0; px < pw; ++px) {
                csum[px + 1] = csum[px] + rows_summed[y * pw + px];
            }
            for (Py_ssize_t x = 0; x < w; ++x) {
                out[y * w + x] = (csum[x + k] - csum[x]) / area;
            }
        }
    });
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

// add_noise(src, dst, noise: float32[h, w, 1 or 3]): rgb + noise, clipped.
PyObject* add_noise(PyObject*, PyObject* args) {
    PyObject* src_obj = nullptr;
    PyObject* dst_obj = nullptr;
    PyObject* noise_obj = nullptr;
    if (!PyArg_ParseTuple(args, "OOO", &src_obj, &dst_obj, &noise_obj)) {
        return nullptr;
    }
    View src;
    View dst;
    View noise;
    if (!rgba_pair(src_obj, dst_obj, src, dst) || !noise.acquire(noise_obj, 3, 4, false, "noise")) {
        return nullptr;
    }
    const Py_ssize_t channels = noise.dim(2);
    if (noise.rows() != src.rows() || noise.cols() != src.cols() || (channels != 1 && channels != 3)) {
        PyErr_SetString(PyExc_ValueError, "noise must be h x w x 1 or h x w x 3");
        return nullptr;
    }
    const auto* n = noise.data<const float>();
    const auto* b = src.data<const std::uint8_t>();
    Py_BEGIN_ALLOW_THREADS
    for_each_pixel(src, dst, [&](const std::uint8_t* p, std::uint8_t* q) {
        const Py_ssize_t i = (p - b) / 4;
        for (int c = 0; c < 3; ++c) {
            const float delta = n[i * channels + (channels == 3 ? c : 0)];
            q[c] = byte_of(static_cast<float>(p[c]) + delta);
        }
    });
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

// ---------------------------------------------------------------------------
// Lens flare (image/lens_flare.py)
// ---------------------------------------------------------------------------

// lens_flare(src, dst, (cx, cy, sun_den, halo_den, ghost_den, intensity),
//            ((gx, gy, weight) x 3), (r, g, b))
PyObject* lens_flare(PyObject*, PyObject* args) {
    PyObject* src_obj = nullptr;
    PyObject* dst_obj = nullptr;
    double cx = 0;
    double cy = 0;
    double sun_den = 1;
    double halo_den = 1;
    double ghost_den = 1;
    double intensity = 0;
    double g[3][3] = {};
    double colour[3] = {};
    if (!PyArg_ParseTuple(args, "OO(dddddd)((ddd)(ddd)(ddd))(ddd)", &src_obj, &dst_obj, &cx, &cy,
                          &sun_den, &halo_den, &ghost_den, &intensity, &g[0][0], &g[0][1], &g[0][2],
                          &g[1][0], &g[1][1], &g[1][2], &g[2][0], &g[2][1], &g[2][2], &colour[0],
                          &colour[1], &colour[2])) {
        return nullptr;
    }
    View src;
    View dst;
    if (!rgba_pair(src_obj, dst_obj, src, dst)) {
        return nullptr;
    }
    const Py_ssize_t w = src.cols();
    const auto* base = src.data<const std::uint8_t>();
    const float fcx = static_cast<float>(cx);
    const float fcy = static_cast<float>(cy);
    const float sun = static_cast<float>(sun_den);
    const float halo = static_cast<float>(halo_den);
    const float ghost = static_cast<float>(ghost_den);
    const float strength = static_cast<float>(intensity);
    const float halo_weight = 0.55f;
    float gx[3];
    float gy[3];
    float gw[3];
    float tint[3];
    for (int i = 0; i < 3; ++i) {
        gx[i] = static_cast<float>(g[i][0]);
        gy[i] = static_cast<float>(g[i][1]);
        gw[i] = static_cast<float>(g[i][2]);
        tint[i] = static_cast<float>(colour[i]);
    }
    Py_BEGIN_ALLOW_THREADS
    for_each_pixel(src, dst, [&](const std::uint8_t* p, std::uint8_t* q) {
        const Py_ssize_t i = (p - base) / 4;
        const float x = static_cast<float>(i % w);
        const float y = static_cast<float>(i / w);
        const float ex = x - fcx;
        const float ey = y - fcy;
        const float dist_sq = ex * ex + ey * ey;
        float weight = std::exp(-dist_sq / sun) + std::exp(-dist_sq / halo) * halo_weight;
        float ghosts = 0.0f;
        for (int k = 0; k < 3; ++k) {
            const float hx = x - gx[k];
            const float hy = y - gy[k];
            ghosts += gw[k] * std::exp(-(hx * hx + hy * hy) / ghost);
        }
        weight = clip01(weight + ghosts) * strength;
        for (int c = 0; c < 3; ++c) {
            q[c] = byte_of(static_cast<float>(p[c]) + tint[c] * weight);
        }
    });
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

// ---------------------------------------------------------------------------
// Split toning, channel mixer, threshold, gradient map
// ---------------------------------------------------------------------------

// split_toning(src, dst, pivot, (shadow rgb), (highlight rgb), shadow_scale, highlight_scale)
PyObject* split_toning(PyObject*, PyObject* args) {
    PyObject* src_obj = nullptr;
    PyObject* dst_obj = nullptr;
    double pivot = 0.5;
    double sh[3] = {};
    double hi[3] = {};
    double sh_scale = 0;
    double hi_scale = 0;
    if (!PyArg_ParseTuple(args, "OOd(ddd)(ddd)dd", &src_obj, &dst_obj, &pivot, &sh[0], &sh[1],
                          &sh[2], &hi[0], &hi[1], &hi[2], &sh_scale, &hi_scale)) {
        return nullptr;
    }
    View src;
    View dst;
    if (!rgba_pair(src_obj, dst_obj, src, dst)) {
        return nullptr;
    }
    const float fpivot = static_cast<float>(pivot);
    const float above = static_cast<float>(1.0 - pivot);
    const float ksh = static_cast<float>(sh_scale);
    const float khi = static_cast<float>(hi_scale);
    float sh_off[3];
    float hi_off[3];
    for (int c = 0; c < 3; ++c) {
        sh_off[c] = static_cast<float>(sh[c]) - 0.5f;
        hi_off[c] = static_cast<float>(hi[c]) - 0.5f;
    }
    Py_BEGIN_ALLOW_THREADS
    for_each_pixel(src, dst, [&](const std::uint8_t* p, std::uint8_t* q) {
        float rgb[3];
        for (int c = 0; c < 3; ++c) {
            rgb[c] = static_cast<float>(p[c]) / kMaxByte;
        }
        const float luma = (0.2126f * rgb[0] + 0.7152f * rgb[1]) + 0.0722f * rgb[2];
        const float highlight_w = clip01((luma - fpivot) / above);
        const float shadow_w = clip01((fpivot - luma) / fpivot);
        for (int c = 0; c < 3; ++c) {
            const float toned = clip01((rgb[c] + (sh_off[c] * shadow_w) * ksh)
                                       + (hi_off[c] * highlight_w) * khi);
            q[c] = static_cast<std::uint8_t>(toned * kMaxByte + 0.5f);
        }
    });
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

// channel_mixer(src, dst, matrix (9 floats, row = output), offsets (3 floats, already x 255))
PyObject* channel_mixer(PyObject*, PyObject* args) {
    PyObject* src_obj = nullptr;
    PyObject* dst_obj = nullptr;
    double m[9] = {};
    double off[3] = {};
    if (!PyArg_ParseTuple(args, "OO(ddddddddd)(ddd)", &src_obj, &dst_obj, &m[0], &m[1], &m[2],
                          &m[3], &m[4], &m[5], &m[6], &m[7], &m[8], &off[0], &off[1], &off[2])) {
        return nullptr;
    }
    View src;
    View dst;
    if (!rgba_pair(src_obj, dst_obj, src, dst)) {
        return nullptr;
    }
    float fm[9];
    float fo[3];
    for (int i = 0; i < 9; ++i) {
        fm[i] = static_cast<float>(m[i]);
    }
    for (int i = 0; i < 3; ++i) {
        fo[i] = static_cast<float>(off[i]);
    }
    Py_BEGIN_ALLOW_THREADS
    for_each_pixel(src, dst, [&](const std::uint8_t* p, std::uint8_t* q) {
        const float r = p[0];
        const float g = p[1];
        const float b = p[2];
        for (int k = 0; k < 3; ++k) {
            const float mixed = ((r * fm[3 * k] + g * fm[3 * k + 1]) + b * fm[3 * k + 2]) + fo[k];
            q[k] = byte_of(mixed);
        }
    });
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

// Rec.709 luma of a byte triple in float64, as NumPy computes it for uint8 arrays.
inline double luma709(const std::uint8_t* p) {
    return (0.2126 * p[0] + 0.7152 * p[1]) + 0.0722 * p[2];
}

// threshold(src, dst, level): white where luma >= level, black elsewhere.
PyObject* threshold(PyObject*, PyObject* args) {
    PyObject* src_obj = nullptr;
    PyObject* dst_obj = nullptr;
    double level = 128;
    if (!PyArg_ParseTuple(args, "OOd", &src_obj, &dst_obj, &level)) {
        return nullptr;
    }
    View src;
    View dst;
    if (!rgba_pair(src_obj, dst_obj, src, dst)) {
        return nullptr;
    }
    Py_BEGIN_ALLOW_THREADS
    for_each_pixel(src, dst, [level](const std::uint8_t* p, std::uint8_t* q) {
        const std::uint8_t v = luma709(p) >= level ? 255 : 0;
        q[0] = q[1] = q[2] = v;
    });
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

// gradient_map(src, dst, lut: uint8[256, 3], intensity, full): luma through the lut,
// blended with the original unless ``full``.
PyObject* gradient_map(PyObject*, PyObject* args) {
    PyObject* src_obj = nullptr;
    PyObject* dst_obj = nullptr;
    PyObject* lut_obj = nullptr;
    double intensity = 1.0;
    int full = 1;
    if (!PyArg_ParseTuple(args, "OOOdp", &src_obj, &dst_obj, &lut_obj, &intensity, &full)) {
        return nullptr;
    }
    View src;
    View dst;
    View lut;
    if (!rgba_pair(src_obj, dst_obj, src, dst) || !lut.acquire(lut_obj, 2, 1, false, "lut")) {
        return nullptr;
    }
    if (lut.rows() != 256 || lut.cols() != 3) {
        PyErr_SetString(PyExc_ValueError, "lut must be 256 x 3");
        return nullptr;
    }
    const auto* table = lut.data<const std::uint8_t>();
    const float keep = static_cast<float>(1.0 - intensity);
    const float take = static_cast<float>(intensity);
    Py_BEGIN_ALLOW_THREADS
    for_each_pixel(src, dst, [&](const std::uint8_t* p, std::uint8_t* q) {
        const std::uint8_t* mapped = table + 3 * static_cast<int>(static_cast<std::uint8_t>(luma709(p)));
        for (int c = 0; c < 3; ++c) {
            q[c] = full ? mapped[c]
                        : byte_of(static_cast<float>(p[c]) * keep + static_cast<float>(mapped[c]) * take);
        }
    });
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

// ---------------------------------------------------------------------------
// Paint brush, "normal" blend (paint/brush_dab._composite_normal_u8)
// ---------------------------------------------------------------------------

// Floor division by 256, as NumPy's >>= 8 on int32.
inline int floor_div256(int v) {
    return v >= 0 ? v / 256 : -((-v + 255) / 256);
}

// brush_normal(dst: uint8[h, w, 4] view (any row stride), alpha: float32[h, w], r, g, b)
PyObject* brush_normal(PyObject*, PyObject* args) {
    PyObject* dst_obj = nullptr;
    PyObject* alpha_obj = nullptr;
    int fg[3] = {};
    if (!PyArg_ParseTuple(args, "OO(iii)", &dst_obj, &alpha_obj, &fg[0], &fg[1], &fg[2])) {
        return nullptr;
    }
    RowView dst;
    View alpha;
    if (!dst.acquire(dst_obj, "dst") || !alpha.acquire(alpha_obj, 2, 4, false, "alpha")) {
        return nullptr;
    }
    if (alpha.rows() != dst.rows() || alpha.cols() != dst.cols()) {
        PyErr_SetString(PyExc_ValueError, "alpha must match dst");
        return nullptr;
    }
    const Py_ssize_t w = dst.cols();
    const auto* a = alpha.data<const float>();
    Py_BEGIN_ALLOW_THREADS
    parallel_rows(dst.rows(), [&](Py_ssize_t first, Py_ssize_t last) {
        for (Py_ssize_t y = first; y < last; ++y) {
            std::uint8_t* row = dst.row(y);
            for (Py_ssize_t x = 0; x < w; ++x) {
                std::uint8_t* px = row + 4 * x;
                // Clamped before the cast: NumPy clips after an int cast that is
                // defined for any float, a C++ cast of NaN or 1e30 is not.
                float scaled = a[y * w + x] * 256.0f;
                scaled = scaled > 0.0f ? (scaled < 256.0f ? scaled : 256.0f) : 0.0f;
                const int weight = static_cast<int>(scaled);
                // Only a pixel the dab reaches takes the colour in place of its old RGB.
                const bool transparent = px[3] == 0 && weight > 0;
                for (int c = 0; c < 3; ++c) {
                    const int bg = transparent ? fg[c] : px[c];
                    const int v = bg + floor_div256((fg[c] - bg) * weight);
                    px[c] = static_cast<std::uint8_t>(std::min(255, std::max(0, v)));
                }
                const int a8 = px[3] + (((256 - px[3]) * weight) >> 8);
                px[3] = static_cast<std::uint8_t>(std::min(255, a8));
            }
        }
    });
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

PyMethodDef kEffectsMethods[] = {
    {"lut3d", lut3d, METH_VARARGS, "lut3d(src, dst, table, dmin, dmax, intensity): trilinear 3D LUT."},
    {"mask_alpha", mask_alpha, METH_VARARGS,
     "mask_alpha(out, kind, params, points, feather): radial / linear / brush mask alpha."},
    {"alpha_blend", alpha_blend, METH_VARARGS, "alpha_blend(base, dst, adjusted, alpha)."},
    {"box_blur", box_blur, METH_VARARGS, "box_blur(field, out, radius): summed-area box blur."},
    {"add_noise", add_noise, METH_VARARGS, "add_noise(src, dst, noise): film-grain add."},
    {"lens_flare", lens_flare, METH_VARARGS, "lens_flare(src, dst, params, ghosts, colour)."},
    {"split_toning", split_toning, METH_VARARGS, "split_toning(src, dst, pivot, sh, hi, ksh, khi)."},
    {"channel_mixer", channel_mixer, METH_VARARGS, "channel_mixer(src, dst, matrix, offsets)."},
    {"threshold", threshold, METH_VARARGS, "threshold(src, dst, level): Rec.709 binarise."},
    {"gradient_map", gradient_map, METH_VARARGS, "gradient_map(src, dst, lut, intensity, full)."},
    {"brush_normal", brush_normal, METH_VARARGS, "brush_normal(dst, alpha, colour): normal dab blend."},
    {nullptr, nullptr, 0, nullptr},
};

}  // namespace

PyMethodDef* imervue_native::effects_methods() {
    return kEffectsMethods;
}
