// Shared helpers of the Imervue native kernels (_core.cpp, _develop.cpp).
#ifndef IMERVUE_NATIVE_COMMON_HPP
#define IMERVUE_NATIVE_COMMON_HPP

#define PY_SSIZE_T_CLEAN
#include <Python.h>

#include <algorithm>
#include <cstdint>
#include <thread>
#include <vector>

namespace imervue_native {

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

inline bool same_shape(const View& a, const View& b) {
    if (a.rows() != b.rows() || a.cols() != b.cols()) {
        PyErr_SetString(PyExc_ValueError, "arrays must have the same shape");
        return false;
    }
    return true;
}

inline bool require_columns(const View& v, Py_ssize_t cols, const char* name) {
    if (v.cols() != cols) {
        PyErr_Format(PyExc_ValueError, "%s must have %zd columns", name, cols);
        return false;
    }
    return true;
}

// How many row bands parallel_bands splits ``rows`` into.
inline Py_ssize_t band_count(Py_ssize_t rows) {
    constexpr Py_ssize_t kMinRowsPerBand = 32;
    const Py_ssize_t hardware = std::max<Py_ssize_t>(1, std::thread::hardware_concurrency());
    return std::max<Py_ssize_t>(1, std::min(hardware, rows / kMinRowsPerBand));
}

// Run ``work(band, first_row, end_row)`` for each of band_count(rows) bands
// of [0, rows), one thread per band. Called with the GIL released; ``work``
// must not touch Python objects.
template <typename Work>
void parallel_bands(Py_ssize_t rows, Work work) {
    const Py_ssize_t bands = band_count(rows);
    const Py_ssize_t step = (rows + bands - 1) / std::max<Py_ssize_t>(bands, 1);
    std::vector<std::thread> threads;
    threads.reserve(static_cast<std::size_t>(bands));
    for (Py_ssize_t b = 1; b < bands; ++b) {
        const Py_ssize_t first = std::min(rows, b * step);
        const Py_ssize_t last = std::min(rows, first + step);
        threads.emplace_back([&work, b, first, last] { work(b, first, last); });
    }
    work(Py_ssize_t{0}, Py_ssize_t{0}, std::min(rows, step));
    for (std::thread& t : threads) {
        t.join();
    }
}

// Run ``work(first_row, end_row)`` over [0, rows) split into bands across threads.
template <typename Work>
void parallel_rows(Py_ssize_t rows, Work work) {
    parallel_bands(rows, [&work](Py_ssize_t, Py_ssize_t first, Py_ssize_t last) {
        if (first < last) {
            work(first, last);
        }
    });
}

// The develop-pipeline functions defined in _develop.cpp, added to the module at import.
PyMethodDef* develop_methods();

}  // namespace imervue_native

#endif  // IMERVUE_NATIVE_COMMON_HPP
