#ifndef MCKIT_SURFACE_H
#define MCKIT_SURFACE_H

#include "box.h"
#include "common.h"
#include "vecops.h"
#include <array>
#include <mutex>
#include <span>
#include <stddef.h>
#include <stdint.h>

#define BOX_PLANE_NUM 6

typedef struct Surface Surface;
typedef struct Plane Plane;
typedef struct Sphere Sphere;
typedef struct Cylinder Cylinder;
typedef struct Cone Cone;
typedef struct Torus Torus;
typedef struct GQuadratic GQuadratic;
typedef struct RCC RCC;
typedef struct BOX BOX;

/// Base class of all surfaces.
///
/// Behaviour that differs between surface kinds (the geometry function, the
/// box-test shortcut, ...) is expressed with virtual methods, so algorithms do
/// not need to switch on the concrete surface type.
struct Surface
{
    Surface() = default;

    Surface(const Surface &) = delete;
    Surface &operator=(const Surface &) = delete;

    virtual ~Surface() = default;

    /// Deviation of the point x from the surface.
    ///
    /// @param n Space dimension (must be NDIM).
    /// @param x Point to be checked.
    /// @param grad Gradient - calculated if not nullptr.
    virtual double func(unsigned int n, const double *x, double *grad) const = 0;

    /// Tests the box against this surface.
    ///
    /// @param box Box to test.
    /// @param already_tested If not nullptr, receives true when @p box was the
    ///        last box tested by this surface (before this call).
    ///
    /// @return
    ///     0 - surface intersects the box;
    ///    +1 - box lies on the positive side of surface;
    ///    -1 - box lies on the negative side of surface.
    virtual int test_box(const Box &box, bool *already_tested = nullptr);

    /// Drops the cached box test result.
    void reset_cache()
    {
        std::lock_guard<std::mutex> lock(cache_mutex);
        reset_cache_unlocked();
    }

    /// Drops the cached box test result. The caller must hold cache_mutex.
    void reset_cache_unlocked()
    {
        last_box = 0;
        last_box_result = 0;
    }

    /// Checks whether the last tested box was @p subdiv and it intersected.
    bool has_zero_result(uint64_t subdiv) const
    {
        std::lock_guard<std::mutex> lock(cache_mutex);
        return last_box == subdiv && last_box_result == 0;
    }

    /// Overrides the cached result for @p subdiv (statistics collection).
    void override_result(uint64_t subdiv, int result)
    {
        std::lock_guard<std::mutex> lock(cache_mutex);
        last_box = subdiv;
        last_box_result = result;
    }

    uint64_t last_box = 0;   ///< subdivision code of last tested box
    int last_box_result = 0; ///< last test_box result
    /// Guards last_box and last_box_result: box tests may run without the GIL.
    mutable std::mutex cache_mutex;

  protected:
    /// Tests the senses of the box corners.
    ///
    /// @return +1/-1 when all corners share the same sense, 0 when they differ.
    int test_box_corners(const Box &box) const;

    /// Refines an inconclusive corner test with a numerical optimization.
    int test_box_inconclusive(const Box &box, int sign) const;

    /// Tells whether the corner test result @p sign already determines the box
    /// location, so the numerical optimization can be skipped.
    ///
    /// Derived classes override this with their geometric knowledge (convexity,
    /// degenerate cases, ...). An override may refine @p sign - for example a
    /// degenerate torus reports a definite intersection by setting it to 0.
    ///
    /// @param sign [in,out] non-zero corner test result.
    /// @param box Box being tested.
    /// @return true when @p sign is already the final result.
    virtual bool is_box_test_conclusive(int &sign, const Box &box) const;
};

struct Plane : Surface
{
    Plane(std::span<const double, NDIM> norm, double offset);

    double func(unsigned int n, const double *x, double *grad) const override;

    const coords norm;
    const double offset;

  protected:
    bool is_box_test_conclusive(int &sign, const Box &box) const override;
};

struct Sphere : Surface
{
    Sphere(std::span<const double, NDIM> center, double radius);

    double func(unsigned int n, const double *x, double *grad) const override;

    const coords center;
    const double radius;

  protected:
    bool is_box_test_conclusive(int &sign, const Box &box) const override;
};

struct Cylinder : Surface
{
    Cylinder(std::span<const double, NDIM> point, std::span<const double, NDIM> axis, double radius);

    double func(unsigned int n, const double *x, double *grad) const override;

    const coords point;
    const coords axis;
    const double radius;

  protected:
    bool is_box_test_conclusive(int &sign, const Box &box) const override;
};

struct Cone : Surface
{
    Cone(std::span<const double, NDIM> apex, std::span<const double, NDIM> axis, double ta, int sheet);

    double func(unsigned int n, const double *x, double *grad) const override;

    const coords apex;
    const coords axis;
    const double ta;
    const int sheet;

  protected:
    bool is_box_test_conclusive(int &sign, const Box &box) const override;
};

struct Torus : Surface
{
    Torus(std::span<const double, NDIM> center, std::span<const double, NDIM> axis, double radius, double a, double b);

    double func(unsigned int n, const double *x, double *grad) const override;

    const coords center;
    const coords axis;
    const double radius;
    const double a;
    const double b;
    const char degenerate;
    const std::array<coords, 2> specpts; ///< Special points, if present.

  protected:
    bool is_box_test_conclusive(int &sign, const Box &box) const override;
};

struct GQuadratic : Surface
{
    GQuadratic(std::span<const double, NDIM * NDIM> m, std::span<const double, NDIM> v, double k, double factor);

    double func(unsigned int n, const double *x, double *grad) const override;

    const std::array<double, NDIM * NDIM> m;
    const coords v;
    const double k;
    const double factor;
};

/// Right circular cylinder macrobody: a cylinder clipped by two planes.
struct RCC : Surface
{
    RCC(Cylinder *cyl, Plane *top, Plane *bot);

    double func(unsigned int n, const double *x, double *grad) const override;

    Cylinder *const cyl;
    Plane *const top;
    Plane *const bot;

  protected:
    bool is_box_test_conclusive(int &sign, const Box &box) const override;
};

/// Box macrobody: an intersection of six planes.
struct BOX : Surface
{
    explicit BOX(std::span<Plane *, BOX_PLANE_NUM> planes);

    double func(unsigned int n, const double *x, double *grad) const override;

    const std::array<Plane *, BOX_PLANE_NUM> planes;

  protected:
    bool is_box_test_conclusive(int &sign, const Box &box) const override;
};

// Methods //

/**
 * Interface to all surface functions. Decides, which function to apply.
 *
 * The function is passed as a callback to the C NLopt library,
 * so it must have C linkage.
 */
extern "C" double surface_func(unsigned int n,  // Space dimension (NDIM)
                               const double *x, // Point to be checked
                               double *grad,    // Gradient - calculated if not NULL (array of size NDIM)
                               void *f_data     // Surface data
);

/// Tests senses of points with respect to the surface.
void surface_test_points(const Surface *surf,  ///< Surface
                         size_t npts,          ///< The number of points to be tested
                         const double *points, ///< Points to be tested
                         char *result          ///< The result - +1 if point has positive
                                               ///< sense and -1 if negative.
);

/**
 * Tests if the surface intersects the box.
 *
 * @param surf Surface to test.
 * @param box Box to test.
 * @param already_tested If not nullptr, receives true when @p box was the last
 *        box tested by this surface (before this call).
 *
 * @return
 *     0 - surface intersects the box;
 *    +1 - box lies on the positive side of surface;
 *    -1 - box lies on the negative side of surface.
 */
int surface_test_box(Surface *surf,                 ///< surface to test
                     const Box *box,                ///< box to test
                     bool *already_tested = nullptr ///< whether box was tested before
);

#endif
