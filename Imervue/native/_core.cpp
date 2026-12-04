// Imervue native kernels: the pixel loops that are slow as Python code.
//
// Built as the optional extension ``Imervue.native._core`` (see setup.py).
// Every kernel works on NumPy arrays passed through the buffer protocol, so
// the build needs only a C++17 compiler and the Python headers: no NumPy
// headers, no binding library. Inputs are checked (dimensions, C-contiguous,
// item size, matching shapes) before the GIL is released for the
// computation. ``Imervue/native/__init__.py`` wraps these functions and falls
// back to the Python code when the extension is missing.
//
// Each kernel reproduces its Python reference exactly, including the order of
// floating-point operations; setup.py turns off floating-point contraction
// (fused multiply-add) so the compiler cannot change a rounding.

#define PY_SSIZE_T_CLEAN
#include <Python.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <deque>
#include <unordered_map>
#include <utility>
#include <vector>

namespace {

// A held buffer view, released on scope exit.
class View {
public:
    View() = default;
    View(const View&) = delete;
    View& operator=(const View&) = delete;
    ~View() {
        if (held_) {
            PyBuffer_Release(&buf_);
        }
    }

    // Acquire a C-contiguous view of ``ndim`` dimensions with the given item size.
    bool acquire(PyObject* obj, int ndim, Py_ssize_t itemsize, bool writable, const char* name) {
        int flags = PyBUF_C_CONTIGUOUS | PyBUF_FORMAT;
        if (writable) {
            flags |= PyBUF_WRITABLE;
        }
        if (PyObject_GetBuffer(obj, &buf_, flags) != 0) {
            return false;
        }
        held_ = true;
        if (buf_.ndim != ndim) {
            PyErr_Format(PyExc_ValueError, "%s must be %d-D", name, ndim);
            return false;
        }
        if (buf_.itemsize != itemsize) {
            PyErr_Format(PyExc_TypeError, "%s must have %zd-byte items", name, itemsize);
            return false;
        }
        return true;
    }

    Py_ssize_t dim(int i) const { return buf_.shape[i]; }
    Py_ssize_t rows() const { return buf_.shape[0]; }
    Py_ssize_t cols() const { return buf_.shape[1]; }
    template <typename T>
    T* data() const { return static_cast<T*>(buf_.buf); }

private:
    Py_buffer buf_{};
    bool held_ = false;
};

bool same_shape(const View& a, const View& b) {
    if (a.rows() != b.rows() || a.cols() != b.cols()) {
        PyErr_SetString(PyExc_ValueError, "arrays must have the same shape");
        return false;
    }
    return true;
}

bool require_columns(const View& v, Py_ssize_t cols, const char* name) {
    if (v.cols() != cols) {
        PyErr_Format(PyExc_ValueError, "%s must have %zd columns", name, cols);
        return false;
    }
    return true;
}

// ---------------------------------------------------------------------------
// Flood fill and connected-component labelling (paint/fill.py,
// paint/auto_region_fill.py, paint/auto_base_color.py)
// ---------------------------------------------------------------------------

// Scanline 4-connected flood. ``open(i)`` says whether pixel ``i`` may be
// entered, ``visited(i)`` whether it was already stamped, ``stamp(l, r, y)``
// marks the inclusive run [l, r] on row y. Returns the pixels stamped.
template <typename Open, typename Visited, typename Stamp>
Py_ssize_t scanline_flood(Py_ssize_t h, Py_ssize_t w, Py_ssize_t sx, Py_ssize_t sy,
                          Open open, Visited visited, Stamp stamp) {
    Py_ssize_t count = 0;
    std::vector<std::pair<Py_ssize_t, Py_ssize_t>> stack;
    stack.emplace_back(sx, sy);
    while (!stack.empty()) {
        auto [x, y] = stack.back();
        stack.pop_back();
        const Py_ssize_t row = y * w;
        if (visited(row + x) || !open(row + x)) {
            continue;
        }
        Py_ssize_t left = x;
        while (left > 0 && open(row + left - 1) && !visited(row + left - 1)) {
            --left;
        }
        Py_ssize_t right = x;
        while (right < w - 1 && open(row + right + 1) && !visited(row + right + 1)) {
            ++right;
        }
        stamp(left, right, y);
        count += right - left + 1;
        for (Py_ssize_t ny : {y - 1, y + 1}) {
            if (ny < 0 || ny >= h) {
                continue;
            }
            const Py_ssize_t nrow = ny * w;
            bool in_run = false;
            for (Py_ssize_t nx = left; nx <= right; ++nx) {
                const bool fresh = open(nrow + nx) && !visited(nrow + nx);
                if (fresh && !in_run) {
                    stack.emplace_back(nx, ny);
                }
                in_run = fresh;
            }
        }
    }
    return count;
}

// flood_fill4(candidates: uint8/bool[h, w], out: uint8/bool[h, w], sx, sy) -> int
PyObject* flood_fill4(PyObject*, PyObject* args) {
    PyObject* src_obj = nullptr;
    PyObject* dst_obj = nullptr;
    Py_ssize_t sx = 0;
    Py_ssize_t sy = 0;
    if (!PyArg_ParseTuple(args, "OOnn", &src_obj, &dst_obj, &sx, &sy)) {
        return nullptr;
    }
    View src;
    View dst;
    if (!src.acquire(src_obj, 2, 1, false, "candidates")
        || !dst.acquire(dst_obj, 2, 1, true, "out") || !same_shape(src, dst)) {
        return nullptr;
    }
    const Py_ssize_t h = src.rows();
    const Py_ssize_t w = src.cols();
    if (sx < 0 || sy < 0 || sx >= w || sy >= h) {
        PyErr_SetString(PyExc_IndexError, "seed outside the array");
        return nullptr;
    }
    const auto* in = src.data<const std::uint8_t>();
    auto* out = dst.data<std::uint8_t>();
    Py_ssize_t count = 0;
    Py_BEGIN_ALLOW_THREADS
    count = scanline_flood(
        h, w, sx, sy,
        [in](Py_ssize_t i) { return in[i] != 0; },
        [out](Py_ssize_t i) { return out[i] != 0; },
        [out, w](Py_ssize_t l, Py_ssize_t r, Py_ssize_t y) {
            for (Py_ssize_t x = l; x <= r; ++x) {
                out[y * w + x] = 1;
            }
        });
    Py_END_ALLOW_THREADS
    return PyLong_FromSsize_t(count);
}

// label4(mask: uint8/bool[h, w], labels: int32[h, w] (zeroed)) -> int
// Labels are numbered 1..N in raster order of each component's first pixel.
PyObject* label4(PyObject*, PyObject* args) {
    PyObject* src_obj = nullptr;
    PyObject* dst_obj = nullptr;
    if (!PyArg_ParseTuple(args, "OO", &src_obj, &dst_obj)) {
        return nullptr;
    }
    View src;
    View dst;
    if (!src.acquire(src_obj, 2, 1, false, "mask") || !dst.acquire(dst_obj, 2, 4, true, "labels")
        || !same_shape(src, dst)) {
        return nullptr;
    }
    const Py_ssize_t h = src.rows();
    const Py_ssize_t w = src.cols();
    const auto* in = src.data<const std::uint8_t>();
    auto* labels = dst.data<std::int32_t>();
    std::int32_t next = 0;
    Py_BEGIN_ALLOW_THREADS
    for (Py_ssize_t i = 0; i < h * w; ++i) {
        if (in[i] == 0 || labels[i] != 0) {
            continue;
        }
        ++next;
        const std::int32_t label = next;
        scanline_flood(
            h, w, i % w, i / w,
            [in](Py_ssize_t j) { return in[j] != 0; },
            [labels](Py_ssize_t j) { return labels[j] != 0; },
            [labels, w, label](Py_ssize_t l, Py_ssize_t r, Py_ssize_t y) {
                for (Py_ssize_t x = l; x <= r; ++x) {
                    labels[y * w + x] = label;
                }
            });
    }
    Py_END_ALLOW_THREADS
    return PyLong_FromLong(next);
}

// ---------------------------------------------------------------------------
// Even-odd polygon fill (paint/selection.polygon_mask)
// ---------------------------------------------------------------------------

// polygon_fill(points: float64[n, 2], out: uint8/bool[h, w] (zeroed)) -> None
PyObject* polygon_fill(PyObject*, PyObject* args) {
    PyObject* pts_obj = nullptr;
    PyObject* dst_obj = nullptr;
    if (!PyArg_ParseTuple(args, "OO", &pts_obj, &dst_obj)) {
        return nullptr;
    }
    View pts;
    View dst;
    if (!pts.acquire(pts_obj, 2, 8, false, "points") || !require_columns(pts, 2, "points")
        || !dst.acquire(dst_obj, 2, 1, true, "out")) {
        return nullptr;
    }
    const Py_ssize_t n = pts.rows();
    const Py_ssize_t h = dst.rows();
    const Py_ssize_t w = dst.cols();
    const auto* p = pts.data<const double>();
    auto* out = dst.data<std::uint8_t>();
    Py_BEGIN_ALLOW_THREADS
    std::vector<double> crossings;
    for (Py_ssize_t y = 0; y < h; ++y) {
        const double yf = static_cast<double>(y);
        crossings.clear();
        for (Py_ssize_t i = 0; i < n; ++i) {
            const Py_ssize_t j = (i + 1) % n;
            const double x0 = p[2 * i];
            const double y0 = p[2 * i + 1];
            const double x1 = p[2 * j];
            const double y1 = p[2 * j + 1];
            if ((y0 <= yf && yf < y1) || (y1 <= yf && yf < y0)) {
                const double t = (yf - y0) / (y1 - y0);
                const double dx = x1 - x0;
                const double step = t * dx;
                crossings.push_back(x0 + step);
            }
        }
        std::sort(crossings.begin(), crossings.end());
        for (std::size_t i = 0; i + 1 < crossings.size(); i += 2) {
            const double lo = std::max(0.0, std::ceil(crossings[i]));
            const double hi = std::min(static_cast<double>(w), std::floor(crossings[i + 1]) + 1.0);
            if (hi > lo) {
                std::fill(out + y * w + static_cast<Py_ssize_t>(lo),
                          out + y * w + static_cast<Py_ssize_t>(hi), std::uint8_t{1});
            }
        }
    }
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

// ---------------------------------------------------------------------------
// Marching-squares contours (paint/image_trace.find_contours)
// ---------------------------------------------------------------------------

// Points are kept as doubled integer coordinates (every endpoint lies on a
// whole or half pixel), so equality tests are exact.
struct Point2 {
    std::int64_t x;
    std::int64_t y;
    bool operator==(const Point2& o) const { return x == o.x && y == o.y; }
};

std::uint64_t point_key(const Point2& p) {
    return (static_cast<std::uint64_t>(p.y) << 32) ^ static_cast<std::uint64_t>(p.x);
}

// Cell-local edge midpoints, doubled: top, right, bottom, left.
constexpr int kTop[2] = {1, 0};
constexpr int kRight[2] = {2, 1};
constexpr int kBottom[2] = {1, 2};
constexpr int kLeft[2] = {0, 1};

struct CellSegment {
    const int* start;
    const int* end;
};

// image_trace._PATTERNS, entry for entry.
const std::vector<CellSegment>& cell_segments(int pattern) {
    static const std::vector<CellSegment> table[16] = {
        {},
        {{kLeft, kTop}},
        {{kTop, kRight}},
        {{kLeft, kRight}},
        {{kRight, kBottom}},
        {{kLeft, kTop}, {kRight, kBottom}},
        {{kTop, kBottom}},
        {{kLeft, kBottom}},
        {{kLeft, kBottom}},
        {{kTop, kBottom}},
        {{kLeft, kBottom}, {kTop, kRight}},
        {{kRight, kBottom}},
        {{kLeft, kRight}},
        {{kTop, kRight}},
        {{kLeft, kTop}},
        {},
    };
    return table[pattern];
}

struct Contours {
    std::vector<double> points;          // x, y pairs
    std::vector<std::int64_t> offsets;   // polyline k is points[offsets[k] .. offsets[k+1])
};

// Walk from ``start`` along unconsumed segments, as image_trace._walk_chain.
void walk_chain(std::deque<Point2>& line, Point2 start, bool append,
                const std::vector<std::pair<Point2, Point2>>& segments,
                const std::unordered_map<std::uint64_t, std::vector<std::int64_t>>& adjacency,
                std::vector<char>& consumed) {
    Point2 current = start;
    while (true) {
        const auto found = adjacency.find(point_key(current));
        std::int64_t next = -1;
        if (found != adjacency.end()) {
            for (std::int64_t idx : found->second) {
                if (!consumed[idx]) {
                    next = idx;
                    break;
                }
            }
        }
        if (next < 0) {
            return;
        }
        consumed[next] = 1;
        const auto& seg = segments[next];
        const Point2 other = seg.first == current ? seg.second : seg.first;
        if (append) {
            line.push_back(other);
            if (other == line.front()) {
                return;
            }
        } else {
            line.push_front(other);
            if (other == line.back()) {
                return;
            }
        }
        current = other;
    }
}

Contours trace_contours(const std::uint8_t* mask, Py_ssize_t h, Py_ssize_t w) {
    std::vector<std::pair<Point2, Point2>> segments;
    for (Py_ssize_t y = 0; y + 1 < h; ++y) {
        const std::uint8_t* top = mask + y * w;
        const std::uint8_t* bottom = top + w;
        for (Py_ssize_t x = 0; x + 1 < w; ++x) {
            const int pattern = (top[x] != 0) | ((top[x + 1] != 0) << 1)
                                | ((bottom[x + 1] != 0) << 2) | ((bottom[x] != 0) << 3);
            for (const CellSegment& s : cell_segments(pattern)) {
                segments.push_back({{2 * x + s.start[0], 2 * y + s.start[1]},
                                    {2 * x + s.end[0], 2 * y + s.end[1]}});
            }
        }
    }
    std::unordered_map<std::uint64_t, std::vector<std::int64_t>> adjacency;
    adjacency.reserve(segments.size() * 2);
    for (std::size_t i = 0; i < segments.size(); ++i) {
        adjacency[point_key(segments[i].first)].push_back(static_cast<std::int64_t>(i));
        adjacency[point_key(segments[i].second)].push_back(static_cast<std::int64_t>(i));
    }
    Contours out;
    out.offsets.push_back(0);
    std::vector<char> consumed(segments.size(), 0);
    for (std::size_t seed = 0; seed < segments.size(); ++seed) {
        if (consumed[seed]) {
            continue;
        }
        consumed[seed] = 1;
        std::deque<Point2> line{segments[seed].first, segments[seed].second};
        walk_chain(line, segments[seed].second, true, segments, adjacency, consumed);
        walk_chain(line, segments[seed].first, false, segments, adjacency, consumed);
        for (const Point2& p : line) {
            out.points.push_back(static_cast<double>(p.x) / 2.0);
            out.points.push_back(static_cast<double>(p.y) / 2.0);
        }
        out.offsets.push_back(static_cast<std::int64_t>(out.points.size() / 2));
    }
    return out;
}

// contours(mask: uint8/bool[h, w]) -> (points: bytes of float64 pairs, offsets: bytes of int64)
PyObject* contours(PyObject*, PyObject* args) {
    PyObject* src_obj = nullptr;
    if (!PyArg_ParseTuple(args, "O", &src_obj)) {
        return nullptr;
    }
    View src;
    if (!src.acquire(src_obj, 2, 1, false, "mask")) {
        return nullptr;
    }
    const Py_ssize_t h = src.rows();
    const Py_ssize_t w = src.cols();
    if (w >= (Py_ssize_t{1} << 30) || h >= (Py_ssize_t{1} << 30)) {
        PyErr_SetString(PyExc_ValueError, "mask too large");
        return nullptr;
    }
    const auto* in = src.data<const std::uint8_t>();
    Contours result;
    Py_BEGIN_ALLOW_THREADS
    result = trace_contours(in, h, w);
    Py_END_ALLOW_THREADS
    PyObject* points = PyBytes_FromStringAndSize(
        reinterpret_cast<const char*>(result.points.data()),
        static_cast<Py_ssize_t>(result.points.size() * sizeof(double)));
    PyObject* offsets = PyBytes_FromStringAndSize(
        reinterpret_cast<const char*>(result.offsets.data()),
        static_cast<Py_ssize_t>(result.offsets.size() * sizeof(std::int64_t)));
    if (points == nullptr || offsets == nullptr) {
        Py_XDECREF(points);
        Py_XDECREF(offsets);
        return nullptr;
    }
    return Py_BuildValue("(NN)", points, offsets);
}

// ---------------------------------------------------------------------------
// Copy-move block features (image/copy_move._block_features)
// ---------------------------------------------------------------------------

// block_features(gray: float64[h, w], block, pool, step, std_min,
//                feats: int16[max, pool*pool], positions: int64[max, 2]) -> int
// For every block x block patch on a step grid (raster order) whose standard
// deviation is at least ``std_min``: the rounded means of its pool x pool
// sub-blocks, and its (y, x). Returns how many rows were written.
PyObject* block_features(PyObject*, PyObject* args) {
    PyObject* gray_obj = nullptr;
    PyObject* feats_obj = nullptr;
    PyObject* pos_obj = nullptr;
    Py_ssize_t block = 0;
    Py_ssize_t pool = 0;
    Py_ssize_t step = 0;
    double std_min = 0.0;
    if (!PyArg_ParseTuple(args, "OnnndOO", &gray_obj, &block, &pool, &step, &std_min,
                          &feats_obj, &pos_obj)) {
        return nullptr;
    }
    if (block <= 0 || pool <= 0 || step <= 0 || block % pool != 0) {
        PyErr_SetString(PyExc_ValueError, "block, pool and step must be positive, pool dividing block");
        return nullptr;
    }
    View gray;
    View feats;
    View pos;
    if (!gray.acquire(gray_obj, 2, 8, false, "gray")
        || !feats.acquire(feats_obj, 2, 2, true, "feats")
        || !require_columns(feats, pool * pool, "feats")
        || !pos.acquire(pos_obj, 2, 8, true, "positions")
        || !require_columns(pos, 2, "positions")) {
        return nullptr;
    }
    const Py_ssize_t h = gray.rows();
    const Py_ssize_t w = gray.cols();
    const Py_ssize_t ny = h >= block ? (h - block) / step + 1 : 0;
    const Py_ssize_t nx = w >= block ? (w - block) / step + 1 : 0;
    if (feats.rows() < ny * nx || pos.rows() < ny * nx) {
        PyErr_SetString(PyExc_ValueError, "output arrays are too small");
        return nullptr;
    }
    const auto* g = gray.data<const double>();
    auto* f = feats.data<std::int16_t>();
    auto* q = pos.data<std::int64_t>();
    const Py_ssize_t cell = block / pool;
    const double area = static_cast<double>(block * block);
    const double cell_area = static_cast<double>(cell * cell);
    Py_ssize_t written = 0;
    Py_BEGIN_ALLOW_THREADS
    for (Py_ssize_t by = 0; by < ny; ++by) {
        for (Py_ssize_t bx = 0; bx < nx; ++bx) {
            const Py_ssize_t y0 = by * step;
            const Py_ssize_t x0 = bx * step;
            double sum = 0.0;
            for (Py_ssize_t y = y0; y < y0 + block; ++y) {
                for (Py_ssize_t x = x0; x < x0 + block; ++x) {
                    sum += g[y * w + x];
                }
            }
            const double mean = sum / area;
            double sq = 0.0;
            for (Py_ssize_t y = y0; y < y0 + block; ++y) {
                for (Py_ssize_t x = x0; x < x0 + block; ++x) {
                    const double d = g[y * w + x] - mean;
                    sq += d * d;
                }
            }
            if (std::sqrt(sq / area) < std_min) {
                continue;
            }
            std::int16_t* row = f + written * pool * pool;
            for (Py_ssize_t py = 0; py < pool; ++py) {
                for (Py_ssize_t px = 0; px < pool; ++px) {
                    double s = 0.0;
                    for (Py_ssize_t y = y0 + py * cell; y < y0 + (py + 1) * cell; ++y) {
                        for (Py_ssize_t x = x0 + px * cell; x < x0 + (px + 1) * cell; ++x) {
                            s += g[y * w + x];
                        }
                    }
                    row[py * pool + px] = static_cast<std::int16_t>(std::nearbyint(s / cell_area));
                }
            }
            q[2 * written] = y0;
            q[2 * written + 1] = x0;
            ++written;
        }
    }
    Py_END_ALLOW_THREADS
    return PyLong_FromSsize_t(written);
}

// ---------------------------------------------------------------------------
// Minimum-energy vertical seam (plugins/ai_smart_resize/seam_carving.py)
// ---------------------------------------------------------------------------

// Index of the smallest value in [first, first + n), as numpy.argmin: the
// first NaN wins, otherwise the first of equal minima.
Py_ssize_t argmin(const float* first, Py_ssize_t n) {
    Py_ssize_t best = 0;
    for (Py_ssize_t i = 0; i < n; ++i) {
        if (std::isnan(first[i])) {
            return i;
        }
        if (first[i] < first[best]) {
            best = i;
        }
    }
    return best;
}

// min_vertical_seam(energy: float32[h, w], seam: int32[h]) -> None
// Dynamic programme over 8-connected downward paths, accumulated in float32.
PyObject* min_vertical_seam(PyObject*, PyObject* args) {
    PyObject* energy_obj = nullptr;
    PyObject* seam_obj = nullptr;
    if (!PyArg_ParseTuple(args, "OO", &energy_obj, &seam_obj)) {
        return nullptr;
    }
    View energy;
    View seam;
    if (!energy.acquire(energy_obj, 2, 4, false, "energy")
        || !seam.acquire(seam_obj, 1, 4, true, "seam")) {
        return nullptr;
    }
    const Py_ssize_t h = energy.rows();
    const Py_ssize_t w = energy.cols();
    if (seam.dim(0) != h || w < 1) {
        PyErr_SetString(PyExc_ValueError, "seam must have one entry per row of a non-empty energy map");
        return nullptr;
    }
    const auto* e = energy.data<const float>();
    auto* out = seam.data<std::int32_t>();
    Py_BEGIN_ALLOW_THREADS
    std::vector<float> dp(e, e + h * w);
    std::vector<std::int32_t> back(static_cast<std::size_t>(h * w), 0);
    for (Py_ssize_t y = 1; y < h; ++y) {
        const float* above = dp.data() + (y - 1) * w;
        for (Py_ssize_t x = 0; x < w; ++x) {
            const Py_ssize_t lo = x > 0 ? x - 1 : 0;
            const Py_ssize_t hi = std::min(w, x + 2);
            const Py_ssize_t pick = lo + argmin(above + lo, hi - lo);
            back[y * w + x] = static_cast<std::int32_t>(pick);
            dp[y * w + x] = dp[y * w + x] + above[pick];
        }
    }
    out[h - 1] = static_cast<std::int32_t>(argmin(dp.data() + (h - 1) * w, w));
    for (Py_ssize_t y = h - 2; y >= 0; --y) {
        out[y] = back[(y + 1) * w + out[y + 1]];
    }
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

// ---------------------------------------------------------------------------
// Diffusion inpainting (image/inpaint.inpaint_diffusion)
// ---------------------------------------------------------------------------

// diffuse(image: float64[h, w, c] (updated in place), mask: uint8/bool[h, w], iterations)
// Each iteration replaces every masked pixel by the mean of its four
// edge-clamped neighbours from the previous iteration; others stay fixed.
PyObject* diffuse(PyObject*, PyObject* args) {
    PyObject* img_obj = nullptr;
    PyObject* mask_obj = nullptr;
    Py_ssize_t iterations = 0;
    if (!PyArg_ParseTuple(args, "OOn", &img_obj, &mask_obj, &iterations)) {
        return nullptr;
    }
    View img;
    View mask;
    if (!img.acquire(img_obj, 3, 8, true, "image") || !mask.acquire(mask_obj, 2, 1, false, "mask")
        || !same_shape(img, mask)) {
        return nullptr;
    }
    const Py_ssize_t h = img.rows();
    const Py_ssize_t w = img.cols();
    const Py_ssize_t c = img.dim(2);
    auto* cur = img.data<double>();
    const auto* m = mask.data<const std::uint8_t>();
    Py_BEGIN_ALLOW_THREADS
    std::vector<Py_ssize_t> holes;
    for (Py_ssize_t i = 0; i < h * w; ++i) {
        if (m[i] != 0) {
            holes.push_back(i);
        }
    }
    std::vector<double> next(holes.size() * static_cast<std::size_t>(c));
    for (Py_ssize_t it = 0; it < iterations; ++it) {
        for (std::size_t k = 0; k < holes.size(); ++k) {
            const Py_ssize_t y = holes[k] / w;
            const Py_ssize_t x = holes[k] % w;
            const double* up = cur + ((y > 0 ? y - 1 : y) * w + x) * c;
            const double* down = cur + ((y < h - 1 ? y + 1 : y) * w + x) * c;
            const double* left = cur + (y * w + (x > 0 ? x - 1 : x)) * c;
            const double* right = cur + (y * w + (x < w - 1 ? x + 1 : x)) * c;
            for (Py_ssize_t ch = 0; ch < c; ++ch) {
                const double sum = ((up[ch] + down[ch]) + left[ch]) + right[ch];
                next[k * c + ch] = sum * 0.25;
            }
        }
        for (std::size_t k = 0; k < holes.size(); ++k) {
            std::copy(next.begin() + k * c, next.begin() + (k + 1) * c, cur + holes[k] * c);
        }
    }
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

// ---------------------------------------------------------------------------
// Grow / shrink by whole pixels (paint/selection_ops, layer stroke, shape
// border)
// ---------------------------------------------------------------------------

// One 4-neighbour step over a bit-packed mask (64 pixels per word, pixel x
// of a row at bit x % 64 of word x / 64). Grow ORs each pixel with its four
// neighbours; shrink ANDs them, with every off-canvas neighbour clear, as
// selection_ops._dilate_once / _erode_once do.
void step4(const std::vector<std::uint64_t>& cur, std::vector<std::uint64_t>& next,
           Py_ssize_t h, Py_ssize_t words, std::uint64_t tail, bool shrink) {
    for (Py_ssize_t y = 0; y < h; ++y) {
        const std::uint64_t* row = cur.data() + y * words;
        const std::uint64_t* up = y > 0 ? row - words : nullptr;
        const std::uint64_t* down = y + 1 < h ? row + words : nullptr;
        std::uint64_t* out = next.data() + y * words;
        for (Py_ssize_t k = 0; k < words; ++k) {
            const std::uint64_t from_left = (row[k] << 1) | (k > 0 ? row[k - 1] >> 63 : 0);
            const std::uint64_t from_right = (row[k] >> 1) | (k + 1 < words ? row[k + 1] << 63 : 0);
            const std::uint64_t above = up != nullptr ? up[k] : 0;
            const std::uint64_t below = down != nullptr ? down[k] : 0;
            out[k] = shrink ? (row[k] & from_left & from_right & above & below)
                            : (row[k] | from_left | from_right | above | below);
        }
        out[words - 1] &= tail;    // bits past the last column stay clear
    }
}

// grow_bits(words: uint64[h, n] (updated in place), width, radius, shrink) -> None
// ``radius`` grow steps, or ``radius`` shrink steps, of a mask packed 64
// pixels per word (``width`` of the n * 64 bit columns are pixels; the rest
// must be clear and stay so).
PyObject* grow_bits(PyObject*, PyObject* args) {
    PyObject* obj = nullptr;
    Py_ssize_t width = 0;
    Py_ssize_t radius = 0;
    int shrink = 0;
    if (!PyArg_ParseTuple(args, "Onnp", &obj, &width, &radius, &shrink)) {
        return nullptr;
    }
    View bits;
    if (!bits.acquire(obj, 2, 8, true, "words")) {
        return nullptr;
    }
    const Py_ssize_t h = bits.rows();
    const Py_ssize_t words = bits.cols();
    if (radius < 0 || width < 1 || width > words * 64 || width <= (words - 1) * 64) {
        PyErr_SetString(PyExc_ValueError, "radius must not be negative and width must fill the last word");
        return nullptr;
    }
    auto* data = bits.data<std::uint64_t>();
    Py_BEGIN_ALLOW_THREADS
    const Py_ssize_t spare = words * 64 - width;
    const std::uint64_t tail = spare == 0 ? ~std::uint64_t{0} : (~std::uint64_t{0} >> spare);
    std::vector<std::uint64_t> cur(data, data + h * words);
    std::vector<std::uint64_t> next(cur.size(), 0);
    // Past h + width steps nothing can change any more.
    for (Py_ssize_t i = 0; i < radius && i < h + width; ++i) {
        step4(cur, next, h, words, tail, shrink != 0);
        cur.swap(next);
    }
    std::copy(cur.begin(), cur.end(), data);
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

PyMethodDef kMethods[] = {
    {"flood_fill4", flood_fill4, METH_VARARGS,
     "flood_fill4(candidates, out, sx, sy) -> int: 4-connected scanline flood from the seed."},
    {"label4", label4, METH_VARARGS,
     "label4(mask, labels) -> int: number 4-connected components 1..N in raster order."},
    {"polygon_fill", polygon_fill, METH_VARARGS,
     "polygon_fill(points, out) -> None: even-odd scanline fill of a closed polygon."},
    {"contours", contours, METH_VARARGS,
     "contours(mask) -> (points, offsets): marching-squares polylines as float64 / int64 bytes."},
    {"block_features", block_features, METH_VARARGS,
     "block_features(gray, block, pool, step, std_min, feats, positions) -> int."},
    {"min_vertical_seam", min_vertical_seam, METH_VARARGS,
     "min_vertical_seam(energy, seam) -> None: lowest-energy top-to-bottom seam."},
    {"diffuse", diffuse, METH_VARARGS,
     "diffuse(image, mask, iterations) -> None: neighbour-mean diffusion of masked pixels."},
    {"grow_bits", grow_bits, METH_VARARGS,
     "grow_bits(words, width, radius, shrink) -> None: 4-neighbour grow / shrink of a packed mask."},
    {nullptr, nullptr, 0, nullptr},
};

PyModuleDef kModule = {
    PyModuleDef_HEAD_INIT, "_core", "Imervue native pixel kernels.", -1, kMethods,
    nullptr, nullptr, nullptr, nullptr,
};

}  // namespace

PyMODINIT_FUNC PyInit__core() {
    return PyModule_Create(&kModule);
}
