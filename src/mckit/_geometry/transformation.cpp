#include "transformation.h"

#include <cmath>
#include <numbers>
#include <stdexcept>

namespace
{
constexpr double ANGLE_TOLERANCE = 0.001;
const double COS_TH = std::sin(ANGLE_TOLERANCE);
constexpr double ZERO_COS_TOLERANCE = 2.0e-16;

std::array<double, NDIM * NDIM> identity_matrix()
{
    return {1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0};
}

bool is_identity_matrix(std::span<const double, NDIM * NDIM> m)
{
    const auto identity = identity_matrix();
    for (size_t i = 0; i < NDIM * NDIM; ++i)
        if (m[i] != identity[i])
            return false;
    return true;
}

coords column(std::span<const double, NDIM * NDIM> m, size_t j)
{
    return {m[j], m[NDIM + j], m[2 * NDIM + j]};
}

void set_column(std::array<double, NDIM * NDIM> &m, size_t j, coords_span c)
{
    m[j] = c[0];
    m[NDIM + j] = c[1];
    m[2 * NDIM + j] = c[2];
}

double sign_of(double value)
{
    return (value > 0.0) - (value < 0.0);
}

/// Orthonormalizes the columns of a 3x3 matrix with modified Gram-Schmidt.
///
/// This mirrors the NumPy/LAPACK path in the former Python implementation:
/// the diagonal of R carries the direction of the corrected basis vectors,
/// and the non-diagonal entries bound the pairwise non-orthogonality.
std::array<double, NDIM * NDIM> orthonormalize(std::span<const double, NDIM * NDIM> matrix)
{
    const coords c0 = column(matrix, 0);
    const coords c1 = column(matrix, 1);
    const coords c2 = column(matrix, 2);

    const double r00 = norm_l2(c0);
    if (r00 == 0.0)
        throw std::invalid_argument("Transformation: non-orthogonality is greater than 0.001 rad.");
    coords q0 = (1.0 / r00) * c0;

    const double r01 = q0 * c1;
    coords q1 = c1 - r01 * q0;
    const double r11 = norm_l2(q1);
    if (r11 == 0.0)
        throw std::invalid_argument("Transformation: non-orthogonality is greater than 0.001 rad.");
    q1 = (1.0 / r11) * q1;

    const double r02 = q0 * c2;
    const double r12 = q1 * c2;
    coords q2 = c2 - r02 * q0 - r12 * q1;
    const double r22 = norm_l2(q2);
    if (r22 == 0.0)
        throw std::invalid_argument("Transformation: non-orthogonality is greater than 0.001 rad.");
    q2 = (1.0 / r22) * q2;

    if (std::abs(r01) > COS_TH || std::abs(r02) > COS_TH || std::abs(r12) > COS_TH)
        throw std::invalid_argument("Transformation: non-orthogonality is greater than 0.001 rad.");

    // Preserve the input directions, as NumPy's QR path does with sign(R[i, i]).
    q0 = sign_of(r00) * q0;
    q1 = sign_of(r11) * q1;
    q2 = sign_of(r22) * q2;

    std::array<double, NDIM * NDIM> result{};
    set_column(result, 0, q0);
    set_column(result, 1, q1);
    set_column(result, 2, q2);
    return result;
}

coords mat_vec(std::span<const double, NDIM * NDIM> m, coords_span v)
{
    return {m[0] * v[0] + m[1] * v[1] + m[2] * v[2], m[NDIM] * v[0] + m[NDIM + 1] * v[1] + m[NDIM + 2] * v[2],
            m[2 * NDIM] * v[0] + m[2 * NDIM + 1] * v[1] + m[2 * NDIM + 2] * v[2]};
}

std::array<double, NDIM * NDIM> mat_mat(std::span<const double, NDIM * NDIM> a, std::span<const double, NDIM * NDIM> b)
{
    std::array<double, NDIM * NDIM> result{};
    for (size_t i = 0; i < NDIM; ++i)
        for (size_t j = 0; j < NDIM; ++j)
            for (size_t k = 0; k < NDIM; ++k)
                result[i * NDIM + j] += a[i * NDIM + k] * b[k * NDIM + j];
    return result;
}

std::array<double, NDIM * NDIM> transpose(std::span<const double, NDIM * NDIM> m)
{
    std::array<double, NDIM * NDIM> result{};
    for (size_t i = 0; i < NDIM; ++i)
        for (size_t j = 0; j < NDIM; ++j)
            result[i * NDIM + j] = m[j * NDIM + i];
    return result;
}
} // namespace

Transformation::Transformation(coords_span translation, bool inverted)
    : u(identity_matrix()), t(to_array(translation)), is_identity_rotation(true)
{
    if (inverted)
        t = -1.0 * t;
}

Transformation::Transformation(coords_span translation, std::span<const double, NDIM * NDIM> rotation, bool indegrees,
                               bool inverted)
    : u(to_array(rotation)), t{}, is_identity_rotation(false)
{
    if (indegrees)
    {
        for (double &value : u)
            value = std::cos(value * std::numbers::pi / 180.0);
    }

    for (double &value : u)
        if (std::abs(value) < ZERO_COS_TOLERANCE)
            value = 0.0;

    if (is_identity_matrix(u))
    {
        u = identity_matrix();
        is_identity_rotation = true;
    }
    else
    {
        u = orthonormalize(u);
    }

    if (inverted)
    {
        if (is_identity_rotation)
            t = -1.0 * to_array(translation);
        else
            t = -1.0 * mat_vec(u, translation);
    }
    else
    {
        t = to_array(translation);
    }
}

const Transformation &Transformation::identity()
{
    static const coords origin{0.0, 0.0, 0.0};
    static const Transformation result(origin);
    return result;
}

Transformation Transformation::from_normalized(coords_span translation, std::span<const double, NDIM * NDIM> rotation)
{
    Transformation result(translation);
    result.u = to_array(rotation);
    result.is_identity_rotation = is_identity_matrix(rotation);
    return result;
}

std::array<double, NDIM * NDIM> Transformation::rotation_degrees() const
{
    constexpr double RADIANS_TO_DEGREES = 180.0 / std::numbers::pi;
    std::array<double, NDIM * NDIM> result{};
    for (size_t i = 0; i < NDIM; ++i)
        for (size_t j = 0; j < NDIM; ++j)
            result[i * NDIM + j] = std::acos(u[j * NDIM + i]) * RADIANS_TO_DEGREES;
    return result;
}

coords Transformation::apply2point(coords_span p) const
{
    return mat_vec(u, p) + t;
}

coords Transformation::apply2vector(coords_span v) const
{
    return mat_vec(u, v);
}

coords Transformation::inverse_apply2point(coords_span p) const
{
    return mat_vec(transpose(u), p - t);
}

coords Transformation::inverse_apply2vector(coords_span v) const
{
    return mat_vec(transpose(u), v);
}

bool Transformation::is_identity() const
{
    return is_identity_rotation && t[0] == 0.0 && t[1] == 0.0 && t[2] == 0.0;
}

void Transformation::hash(Hasher &hasher) const
{
    hasher.add_byte(0x54);
    hasher.add_doubles(u);
    hasher.add_doubles(t);
    hasher.add_byte(static_cast<std::uint8_t>(is_identity_rotation ? 1 : 0));
}

bool Transformation::equals(const Transformation &other) const
{
    if (this == &other)
        return true;
    return u == other.u && t == other.t && is_identity_rotation == other.is_identity_rotation;
}

std::pair<coords, double> Transformation::apply2plane(coords_span v, double k) const
{
    const coords rotated = mat_vec(u, v);
    return {rotated, k - rotated * t};
}

std::tuple<std::array<double, NDIM * NDIM>, coords, double> Transformation::apply2gq(
    std::span<const double, NDIM * NDIM> m, coords_span v, double k) const
{
    const auto rotated_m = mat_mat(mat_mat(u, m), transpose(u));
    const coords rotated_v = mat_vec(u, v) - 2.0 * mat_vec(rotated_m, t);
    const coords m_t = mat_vec(rotated_m, t);
    const double rotated_k = k - rotated_v * t - t * m_t;
    return {rotated_m, rotated_v, rotated_k};
}

Transformation Transformation::apply2transform(const Transformation &tr) const
{
    const auto rotated = mat_mat(u, tr.u);
    const coords translated = apply2point(tr.t);
    return Transformation(translated, rotated, false, false);
}

Transformation Transformation::reverse() const
{
    const auto inverse_rotation = transpose(u);
    const coords inverse_translation = -1.0 * mat_vec(inverse_rotation, t);
    return Transformation(inverse_translation, inverse_rotation, false, false);
}
