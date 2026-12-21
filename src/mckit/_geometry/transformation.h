#ifndef MCKIT_TRANSFORMATION_H
#define MCKIT_TRANSFORMATION_H

#include <array>
#include <span>
#include <utility>

#include "common.h"
#include "hash.h"
#include "vecops.h"

/// Rigid coordinate transformation: rotation followed by translation.
///
/// The rotation matrix `u` is stored row-major. Its columns are the basis
/// vectors of the local coordinate system expressed in the parent (global)
/// coordinate system, so
///
///     apply2point(p)    = u * p + t
///     apply2vector(v)   = u * v
///     apply2plane(v, k) = (u * v, k - (u * v) . t)
///
/// `is_identity_rotation` is kept separately from the matrix values: it
/// records that the rotation was specified as (or normalized to) the identity,
/// which matters for MCNP output and for the inverted-translation shortcut.
struct Transformation
{
    /// Creates an identity rotation with the given translation.
    explicit Transformation(coords_span translation, bool inverted = false);

    /// Creates a transformation from a row-major 3x3 rotation matrix.
    ///
    /// @param translation Translation vector.
    /// @param rotation Row-major 3x3 rotation matrix.
    /// @param indegrees If true, the rotation entries are cosine parameters in
    ///        degrees and are converted to cosines before normalization.
    /// @param inverted If true, the translation is interpreted as the origin of
    ///        the local coordinate system in the parent one.
    Transformation(coords_span translation, std::span<const double, NDIM * NDIM> rotation, bool indegrees,
                   bool inverted);

    /// Identity transformation.
    static const Transformation &identity();

    /// Creates a transformation from already-normalized data.
    ///
    /// The rotation matrix is copied as is and is not orthonormalized again.
    /// This is used to restore a transformation from serialized data without
    /// drifting in the last bits of the matrix.
    static Transformation from_normalized(coords_span translation, std::span<const double, NDIM * NDIM> rotation);

    coords apply2point(coords_span p) const;
    coords apply2vector(coords_span v) const;

    /// Rotation angles in degrees, laid out like the MCNP `*TR` parameters.
    ///
    /// The values are the arccosines of the transposed rotation matrix in
    /// row-major order (that is, the columns of `u`, one after another).
    std::array<double, NDIM * NDIM> rotation_degrees() const;

    /// Maps a point from the parent frame into the local frame.
    coords inverse_apply2point(coords_span p) const;

    /// Maps a vector from the parent frame into the local frame.
    coords inverse_apply2vector(coords_span v) const;

    /// True when the transformation leaves every point unchanged.
    bool is_identity() const;

    /// Adds the transformation content to @p hasher.
    void hash(Hasher &hasher) const;

    /// Exact content equality (rotation matrix, translation and identity flag).
    bool equals(const Transformation &other) const;

    std::pair<coords, double> apply2plane(coords_span v, double k) const;

    std::tuple<std::array<double, NDIM * NDIM>, coords, double> apply2gq(std::span<const double, NDIM * NDIM> m,
                                                                         coords_span v, double k) const;

    /// Composition: `self` is applied after `tr`.
    Transformation apply2transform(const Transformation &tr) const;

    /// Inverse transformation.
    Transformation reverse() const;

    /// Row-major rotation matrix; columns are local basis vectors.
    std::array<double, NDIM * NDIM> u{};

    /// Translation vector.
    coords t{};

    /// True when the rotation is the identity matrix.
    bool is_identity_rotation = true;
};

#endif
