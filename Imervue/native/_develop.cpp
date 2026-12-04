// Develop-pipeline kernels (Imervue/image/recipe_pixels.py,
// recipe_adjustments.py, tone_curve.py): one function per recipe stage,
// each reading an HxWx4 uint8 RGBA array and writing a new one, alpha copied
// through. Stages stay separate passes with uint8 in between, like the
// Python pipeline, so a renderer can still run any range of them.
//
// The float stages reproduce the NumPy float32 arithmetic operation for
// operation (a Python float meeting a float32 array is first rounded to
// float32), and the Pillow stages reproduce ImageEnhance: Image.blend
// truncates ``degenerate + factor * (image - degenerate)`` computed in
// float, clipping only when extrapolating. Rows are split across threads.

#include "_common.hpp"

#include <array>
#include <cstring>

namespace {

using imervue_native::band_count;
using imervue_native::parallel_bands;
using imervue_native::parallel_rows;
using imervue_native::View;

constexpr float kMaxByte = 255.0f;

// Acquire src (read) and dst (write) as matching HxWx4 uint8 arrays.
bool rgba_pair(PyObject* src_obj, PyObject* dst_obj, View& src, View& dst) {
    if (!src.acquire(src_obj, 3, 1, false, "src") || !dst.acquire(dst_obj, 3, 1, true, "dst")) {
        return false;
    }
    if (src.dim(2) != 4 || dst.dim(2) != 4 || src.rows() != dst.rows() || src.cols() != dst.cols()) {
        PyErr_SetString(PyExc_ValueError, "src and dst must be matching HxWx4 arrays");
        return false;
    }
    return true;
}

// Truncate a clipped float to a byte, as ndarray.astype(np.uint8) does after np.clip.
inline std::uint8_t to_byte(float v, float hi) {
    v = v < 0.0f ? 0.0f : (v > hi ? hi : v);
    return static_cast<std::uint8_t>(v);
}

// Run ``pixel(in, out)`` over every RGBA pixel, alpha copied first.
template <typename Pixel>
void for_each_pixel(const View& src, const View& dst, Pixel pixel) {
    const Py_ssize_t w = src.cols();
    const auto* in = src.data<const std::uint8_t>();
    auto* out = dst.data<std::uint8_t>();
    parallel_rows(src.rows(), [&](Py_ssize_t first, Py_ssize_t last) {
        for (Py_ssize_t i = first * w; i < last * w; ++i) {
            const std::uint8_t* p = in + 4 * i;
            std::uint8_t* q = out + 4 * i;
            q[3] = p[3];
            pixel(p, q);
        }
    });
}

// Per-channel byte tables: a stage whose output byte depends only on the
// same channel's input byte runs its float arithmetic once per possible
// value, which gives the same bytes as running it per pixel.
using ChannelTables = std::array<std::array<std::uint8_t, 256>, 3>;

void apply_tables(const View& src, const View& dst, const ChannelTables& tables) {
    for_each_pixel(src, dst, [&tables](const std::uint8_t* p, std::uint8_t* q) {
        q[0] = tables[0][p[0]];
        q[1] = tables[1][p[1]];
        q[2] = tables[2][p[2]];
    });
}

// channel_gain(src, dst, gain_r, gain_g, gain_b): white balance and exposure.
PyObject* channel_gain(PyObject*, PyObject* args) {
    PyObject* src_obj = nullptr;
    PyObject* dst_obj = nullptr;
    double gr = 1.0;
    double gg = 1.0;
    double gb = 1.0;
    if (!PyArg_ParseTuple(args, "OOddd", &src_obj, &dst_obj, &gr, &gg, &gb)) {
        return nullptr;
    }
    View src;
    View dst;
    if (!rgba_pair(src_obj, dst_obj, src, dst)) {
        return nullptr;
    }
    const std::array<float, 3> gain = {static_cast<float>(gr), static_cast<float>(gg),
                                       static_cast<float>(gb)};
    ChannelTables tables{};
    for (int c = 0; c < 3; ++c) {
        for (int v = 0; v < 256; ++v) {
            tables[c][v] = to_byte(static_cast<float>(v) * gain[c], kMaxByte);
        }
    }
    Py_BEGIN_ALLOW_THREADS
    apply_tables(src, dst, tables);
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

// highlights_shadows(src, dst, highlights, shadows)
PyObject* highlights_shadows(PyObject*, PyObject* args) {
    PyObject* src_obj = nullptr;
    PyObject* dst_obj = nullptr;
    double highlights = 0.0;
    double shadows = 0.0;
    if (!PyArg_ParseTuple(args, "OOdd", &src_obj, &dst_obj, &highlights, &shadows)) {
        return nullptr;
    }
    View src;
    View dst;
    if (!rgba_pair(src_obj, dst_obj, src, dst)) {
        return nullptr;
    }
    const float hi = static_cast<float>(highlights);
    const float sh = static_cast<float>(shadows);
    const float lr = 0.2126f;
    const float lg = 0.7152f;
    const float lb = 0.0722f;
    const float strength = 0.8f;
    Py_BEGIN_ALLOW_THREADS
    for_each_pixel(src, dst, [=](const std::uint8_t* p, std::uint8_t* q) {
        const float r = p[0];
        const float g = p[1];
        const float b = p[2];
        const float weighted = (lr * r + lg * g) + lb * b;
        const float luma = weighted / kMaxByte;
        const float shadow_weight = 1.0f - luma;
        const float shadow_gain = 1.0f + (sh * shadow_weight) * strength;
        const float highlight_gain = 1.0f + (hi * luma) * strength;
        const float gain = shadow_gain * highlight_gain;
        q[0] = to_byte(r * gain, kMaxByte);
        q[1] = to_byte(g * gain, kMaxByte);
        q[2] = to_byte(b * gain, kMaxByte);
    });
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

// whites_blacks(src, dst, black_out, black_in, scale):
// black_out + (v / 255 - black_in) * scale, clipped to [0, 1], times 255.
PyObject* whites_blacks(PyObject*, PyObject* args) {
    PyObject* src_obj = nullptr;
    PyObject* dst_obj = nullptr;
    double black_out = 0.0;
    double black_in = 0.0;
    double scale = 1.0;
    if (!PyArg_ParseTuple(args, "OOddd", &src_obj, &dst_obj, &black_out, &black_in, &scale)) {
        return nullptr;
    }
    View src;
    View dst;
    if (!rgba_pair(src_obj, dst_obj, src, dst)) {
        return nullptr;
    }
    const float bo = static_cast<float>(black_out);
    const float bi = static_cast<float>(black_in);
    const float k = static_cast<float>(scale);
    ChannelTables tables{};
    for (int v = 0; v < 256; ++v) {
        const float unit = static_cast<float>(v) / kMaxByte;
        const float moved = (unit - bi) * k;
        float out = bo + moved;
        out = out < 0.0f ? 0.0f : (out > 1.0f ? 1.0f : out);
        tables[0][v] = tables[1][v] = tables[2][v] = static_cast<std::uint8_t>(out * kMaxByte);
    }
    Py_BEGIN_ALLOW_THREADS
    apply_tables(src, dst, tables);
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

// vibrance(src, dst, amount)
PyObject* vibrance(PyObject*, PyObject* args) {
    PyObject* src_obj = nullptr;
    PyObject* dst_obj = nullptr;
    double amount = 0.0;
    if (!PyArg_ParseTuple(args, "OOd", &src_obj, &dst_obj, &amount)) {
        return nullptr;
    }
    View src;
    View dst;
    if (!rgba_pair(src_obj, dst_obj, src, dst)) {
        return nullptr;
    }
    const float vib = static_cast<float>(amount);
    const float tiny = static_cast<float>(1e-6);
    Py_BEGIN_ALLOW_THREADS
    for_each_pixel(src, dst, [=](const std::uint8_t* p, std::uint8_t* q) {
        const float r = static_cast<float>(p[0]) / kMaxByte;
        const float g = static_cast<float>(p[1]) / kMaxByte;
        const float b = static_cast<float>(p[2]) / kMaxByte;
        const float max_c = std::max(std::max(r, g), b);
        const float min_c = std::min(std::min(r, g), b);
        const float delta = max_c - min_c;
        const float sat = max_c > 0.0f ? delta / std::max(max_c, tiny) : 0.0f;
        const float gain = 1.0f + vib * (1.0f - sat);
        const float gray = ((r + g) + b) / 3.0f;
        const float channels[3] = {r, g, b};
        for (int c = 0; c < 3; ++c) {
            float v = gray + (channels[c] - gray) * gain;
            v = v < 0.0f ? 0.0f : (v > 1.0f ? 1.0f : v);
            q[c] = static_cast<std::uint8_t>(v * kMaxByte);
        }
    });
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

// Pillow's RGB -> L: (R * 19595 + G * 38470 + B * 7471 + 0x8000) >> 16.
inline std::uint8_t pil_luma(const std::uint8_t* p) {
    return static_cast<std::uint8_t>(
        (static_cast<std::uint32_t>(p[0]) * 19595U + static_cast<std::uint32_t>(p[1]) * 38470U
         + static_cast<std::uint32_t>(p[2]) * 7471U + 0x8000U) >> 16);
}

// Image.blend(degenerate, image, factor) for one byte.
inline std::uint8_t pil_blend(int degenerate, int image, float factor, bool extrapolate) {
    const float t = static_cast<float>(degenerate) + factor * static_cast<float>(image - degenerate);
    if (!extrapolate) {
        return static_cast<std::uint8_t>(t);
    }
    if (t <= 0.0f) {
        return 0;
    }
    if (t >= 255.0f) {
        return 255;
    }
    return static_cast<std::uint8_t>(t);
}

// The grey Contrast blends toward: Pillow's mean L, rounded half up.
int contrast_grey(const View& src) {
    const Py_ssize_t w = src.cols();
    const Py_ssize_t n = src.rows() * w;
    const auto* in = src.data<const std::uint8_t>();
    std::vector<std::uint64_t> band_sums(static_cast<std::size_t>(band_count(src.rows())), 0);
    parallel_bands(src.rows(), [&](Py_ssize_t band, Py_ssize_t first, Py_ssize_t last) {
        std::uint64_t sum = 0;
        for (Py_ssize_t i = first * w; i < last * w; ++i) {
            sum += pil_luma(in + 4 * i);
        }
        band_sums[static_cast<std::size_t>(band)] = sum;
    });
    std::uint64_t sum = 0;
    for (std::uint64_t part : band_sums) {
        sum += part;
    }
    const double mean = n > 0 ? static_cast<double>(sum) / static_cast<double>(n) : 0.0;
    return static_cast<int>(mean + 0.5);
}

enum EnhanceKind { kBrightness = 0, kContrast = 1, kColor = 2 };

// pil_enhance(src, dst, kind, factor): ImageEnhance Brightness (0),
// Contrast (1) or Color (2) of an RGBA image, alpha kept.
PyObject* pil_enhance(PyObject*, PyObject* args) {
    PyObject* src_obj = nullptr;
    PyObject* dst_obj = nullptr;
    int kind = 0;
    double factor_in = 1.0;
    if (!PyArg_ParseTuple(args, "OOid", &src_obj, &dst_obj, &kind, &factor_in)) {
        return nullptr;
    }
    if (kind < kBrightness || kind > kColor) {
        PyErr_SetString(PyExc_ValueError, "kind must be 0 (brightness), 1 (contrast) or 2 (color)");
        return nullptr;
    }
    View src;
    View dst;
    if (!rgba_pair(src_obj, dst_obj, src, dst)) {
        return nullptr;
    }
    const float factor = static_cast<float>(factor_in);
    const bool extrapolate = !(factor >= 0.0f && factor <= 1.0f);
    Py_BEGIN_ALLOW_THREADS
    const int grey = kind == kContrast ? contrast_grey(src) : 0;
    if (kind != kColor) {
        // Brightness and contrast blend toward a fixed byte: one table serves every channel.
        ChannelTables tables{};
        for (int v = 0; v < 256; ++v) {
            std::uint8_t out = static_cast<std::uint8_t>(v);
            if (factor == 0.0f) {
                out = static_cast<std::uint8_t>(grey);
            } else if (factor != 1.0f) {
                out = pil_blend(grey, v, factor, extrapolate);
            }
            tables[0][v] = tables[1][v] = tables[2][v] = out;
        }
        apply_tables(src, dst, tables);
    } else {
        // Color blends each pixel toward its own Pillow grey.
        for_each_pixel(src, dst, [=](const std::uint8_t* p, std::uint8_t* q) {
            const int degenerate = pil_luma(p);
            for (int c = 0; c < 3; ++c) {
                if (factor == 0.0f) {
                    q[c] = static_cast<std::uint8_t>(degenerate);
                } else if (factor == 1.0f) {
                    q[c] = p[c];
                } else {
                    q[c] = pil_blend(degenerate, p[c], factor, extrapolate);
                }
            }
        });
    }
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

// apply_luts(src, dst, rgb_lut, r_lut, g_lut, b_lut): the shared curve, then each channel's.
PyObject* apply_luts(PyObject*, PyObject* args) {
    PyObject* src_obj = nullptr;
    PyObject* dst_obj = nullptr;
    PyObject* lut_objs[4] = {nullptr, nullptr, nullptr, nullptr};
    if (!PyArg_ParseTuple(args, "OOOOOO", &src_obj, &dst_obj, &lut_objs[0], &lut_objs[1],
                          &lut_objs[2], &lut_objs[3])) {
        return nullptr;
    }
    View src;
    View dst;
    if (!rgba_pair(src_obj, dst_obj, src, dst)) {
        return nullptr;
    }
    View luts[4];
    std::array<std::array<std::uint8_t, 256>, 4> table{};
    for (int i = 0; i < 4; ++i) {
        if (!luts[i].acquire(lut_objs[i], 1, 1, false, "lut")) {
            return nullptr;
        }
        if (luts[i].dim(0) != 256) {
            PyErr_SetString(PyExc_ValueError, "each lut must have 256 entries");
            return nullptr;
        }
        std::memcpy(table[i].data(), luts[i].data<const std::uint8_t>(), 256);
    }
    std::array<std::array<std::uint8_t, 256>, 3> combined{};
    for (int c = 0; c < 3; ++c) {
        for (int v = 0; v < 256; ++v) {
            combined[c][v] = table[c + 1][table[0][v]];
        }
    }
    Py_BEGIN_ALLOW_THREADS
    for_each_pixel(src, dst, [&combined](const std::uint8_t* p, std::uint8_t* q) {
        for (int c = 0; c < 3; ++c) {
            q[c] = combined[c][p[c]];
        }
    });
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

PyMethodDef kDevelopMethods[] = {
    {"channel_gain", channel_gain, METH_VARARGS,
     "channel_gain(src, dst, r, g, b): per-channel float32 gain (white balance, exposure)."},
    {"highlights_shadows", highlights_shadows, METH_VARARGS,
     "highlights_shadows(src, dst, highlights, shadows): luminance-weighted gain."},
    {"whites_blacks", whites_blacks, METH_VARARGS,
     "whites_blacks(src, dst, black_out, black_in, scale): linear end-point remap."},
    {"vibrance", vibrance, METH_VARARGS,
     "vibrance(src, dst, amount): saturation-weighted colour boost."},
    {"pil_enhance", pil_enhance, METH_VARARGS,
     "pil_enhance(src, dst, kind, factor): ImageEnhance brightness / contrast / color."},
    {"apply_luts", apply_luts, METH_VARARGS,
     "apply_luts(src, dst, rgb, r, g, b): RGB tone curve then per-channel curves."},
    {nullptr, nullptr, 0, nullptr},
};

}  // namespace

PyMethodDef* imervue_native::develop_methods() {
    return kDevelopMethods;
}
