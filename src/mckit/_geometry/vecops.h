//
// Inline replacements for the MKL cblas functions formerly used by the
// geometry module.
//
// All former call sites operate on short (NDIM = 3) unit-stride vectors,
// for which plain inline loops are faster than dispatching into a BLAS
// library. This removes the MKL dependency from the module entirely.
// The functions accept std::span arguments, so both std::array vectors
// and windows into raw buffers can be passed.
//

#ifndef MCKIT_VECOPS_H
#define MCKIT_VECOPS_H

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <span>

#include "common.h"

using coords = std::array<double, NDIM>;
using coords_span = std::span<const double, NDIM>;

/// @brief Copies a fixed-size span into an owning array.
/// @param src source view
/// @return the copied array
template <size_t N> inline std::array<double, N> to_array(std::span<const double, N> src)
{
    std::array<double, N> result{};
    for (size_t i = 0; i < N; ++i)
        result[i] = src[i];
    return result;
}

inline coords operator+(coords_span a, coords_span b)
{
    return {a[0] + b[0], a[1] + b[1], a[2] + b[2]};
}

inline coords operator+(const coords &a, const coords &b)
{
    return {a[0] + b[0], a[1] + b[1], a[2] + b[2]};
}

inline coords operator-(coords_span a, coords_span b)
{
    return {a[0] - b[0], a[1] - b[1], a[2] - b[2]};
}

inline coords operator-(const coords &a, const coords &b)
{
    return {a[0] - b[0], a[1] - b[1], a[2] - b[2]};
}

inline coords operator*(double factor, coords_span b)
{
    return {factor * b[0], factor * b[1], factor * b[2]};
}

inline coords operator*(double factor, const coords &b)
{
    return {factor * b[0], factor * b[1], factor * b[2]};
}

inline double operator*(coords_span a, coords_span b)
{
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
}

inline double operator*(const coords &a, const coords &b)
{
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
}

inline double norm_l2_square(coords_span a)
{
    return a * a;
}

/// @brief L2 norm.
/// @param a vector
/// @return L2 norm of a
inline double norm_l2(coords_span a)
{
    return sqrt(norm_l2_square(a));
}

inline coords abs(coords_span a)
{
    return {std::fabs(a[0]), std::fabs(a[1]), std::fabs(a[2])};
}

inline double sum(coords_span a)
{
    return a[0] + a[1] + a[2];
}

/// @brief L1 norm
/// @param a - vector
/// @return L1 norm of a
inline double norm_l1(coords_span a)
{
    return sum(abs(a));
}

inline double max_of(coords_span a)
{
    double t = a[0];
    if (t < a[1])
        t = a[1];
    if (t < a[2])
        t = a[2];
    return t;
}

/// @brief L-infinity norm
/// @param a
/// @return L-infinity norm of a
inline double norm_linf(coords_span a)
{
    return max_of(abs(a));
}

inline coords upper_bound(coords_span a, coords_span b)
{
    return {std::max(a[0], b[0]), std::max(a[1], b[1]), std::max(a[2], b[2])};
}

inline coords lower_bound(coords_span a, coords_span b)
{
    return {std::min(a[0], b[0]), std::min(a[1], b[1]), std::min(a[2], b[2])};
}

inline double volume(coords_span a)
{
    return a[0] * a[1] * a[2];
}

/// Copies the vector src to dst. Replaces cblas_dcopy.
inline void vec_copy(std::span<const double, NDIM> src, std::span<double, NDIM> dst)
{
    for (size_t i = 0; i < NDIM; ++i)
        dst[i] = src[i];
}

/// Check if vectors are equal.
inline bool vec_equal(std::span<const double, NDIM> a, std::span<const double, NDIM> b)
{
    for (size_t i = 0; i < NDIM; ++i)
        if (a[i] != b[i])
            return false;
    return true;
}

/// Returns the dot product of x and y. Replaces cblas_ddot.
inline double vec_dot(std::span<const double> x, std::span<const double> y)
{
    double result = 0;
    for (size_t i = 0; i < x.size(); ++i)
        result += x[i] * y[i];
    return result;
}

/// Returns the index of the element with the maximal absolute value,
/// the first one on ties. Replaces cblas_idamax.
inline size_t vec_argmax_abs(std::span<const double> x)
{
    size_t index = 0;
    double max_abs = std::fabs(x[0]);
    for (size_t i = 1; i < x.size(); ++i)
    {
        const double abs_xi = std::fabs(x[i]);
        if (abs_xi > max_abs)
        {
            max_abs = abs_xi;
            index = i;
        }
    }
    return index;
}

/// Adds alpha * m * x to y, where m is a row-major n x n matrix
/// with n equal to the size of y. Replaces cblas_dgemv
/// with CblasRowMajor and CblasNoTrans.
inline void mat_vec_add(double alpha, std::span<const double> m, std::span<const double> x, std::span<double> y)
{
    const size_t n = y.size();
    for (size_t i = 0; i < n; ++i)
    {
        double sum = 0;
        for (size_t j = 0; j < n; ++j)
            sum += m[i * n + j] * x[j];
        y[i] += alpha * sum;
    }
}

#endif
