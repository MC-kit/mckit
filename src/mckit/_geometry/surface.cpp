#include "surface.h"
#include "nlopt.h"
#include <cmath>
#include <limits>
#include <math.h>
#include <stdexcept>
#include <stdlib.h>

#include "vecops.h"

/*
 *  In all surf_func functions the first argument is space dimension. This
 * argument introduced for the purposes of compatibility with NLOPT library.
 */

/// Calculates deviation of point x from the plane.
double Plane::func_local(unsigned int n,     // Space dimension (must be NDIM)
                         const double *x,    // Point to be checked
                         double *grad) const // Gradient - calculated if not NULL
{
    if (grad != nullptr)
    {
        vec_copy(norm, std::span<double, NDIM>(grad, NDIM));
    }
    return vec_dot(std::span(x, NDIM), norm) + offset;
}

/// Calculates deviation of point x from the sphere.
double Sphere::func_local(unsigned int n, const double *x, double *grad) const
{
    const std::span<const double, NDIM> x_span(x, NDIM);
    auto delta = x_span - center;
    if (grad != nullptr)
    {
        std::span<double, NDIM> grad_span(grad, NDIM);
        vec_copy(2 * delta, grad_span);
    }
    return norm_l2_square(delta) - pow(radius, 2);
}

double Cylinder::func_local(unsigned int n, const double *x, double *grad) const
{
    const coords a = std::span<const double, NDIM>(x, NDIM) - point;
    const double an = vec_dot(a, axis);
    if (grad != nullptr)
        vec_copy(2 * (a - an * axis), std::span<double, NDIM>(grad, NDIM));
    return vec_dot(a, a) - pow(an, 2) - pow(radius, 2);
}

double RCC::func_local(unsigned int n, const double *x, double *grad) const
{
    double gcyl[NDIM];
    double gtop[NDIM];
    double gbot[NDIM];
    for (int i = 0; i < NDIM; ++i)
    {
        gcyl[i] = 0;
        gtop[i] = 0;
        gbot[i] = 0;
    }
    double cyl_obj = cyl->func(n, x, gcyl);
    double top_obj = top->func(n, x, gtop);
    double bot_obj = bot->func(n, x, gbot);

    // The macrobody is the intersection of the cylinder and the two half-spaces,
    // so its function is the maximum of the three. The gradient must therefore
    // be the gradient of the active (maximum) term, not a weighted average of
    // all three: an averaged gradient can point in the wrong direction and
    // makes the box test optimizer stall.
    const double *active_grad = gcyl;
    double result = cyl_obj;
    if (top_obj > result)
    {
        result = top_obj;
        active_grad = gtop;
    }
    if (bot_obj > result)
    {
        result = bot_obj;
        active_grad = gbot;
    }

    if (grad != nullptr)
        vec_copy(std::span<const double, NDIM>(active_grad, NDIM), std::span<double, NDIM>(grad, NDIM));

    return result;
}

double BOX::func_local(unsigned int n, const double *x, double *grad) const
{
    double gp[NDIM * BOX_PLANE_NUM];
    double result[BOX_PLANE_NUM];
    for (int i = 0; i < NDIM * BOX_PLANE_NUM; ++i)
        gp[i] = 0;

    int index = 0;
    for (int i = 0; i < BOX_PLANE_NUM; ++i)
    {
        result[i] = planes[i]->func(n, x, gp + i * NDIM);
        if (result[i] > result[index])
            index = i;
    }

    if (grad != nullptr)
    {
        vec_copy(std::span<const double, NDIM>(gp + index * NDIM, NDIM), std::span<double, NDIM>(grad, NDIM));
    }

    return result[index];
}

double Cone::func_local(unsigned int n, const double *x, double *grad) const
{
    const coords a = std::span<const double, NDIM>(x, NDIM) - apex;
    double an = vec_dot(a, axis);
    if (sheet != 0 && sheet * an < 0)
        an = 0;
    if (grad != nullptr)
        vec_copy(2 * (a - an * (1 + ta) * axis), std::span<double, NDIM>(grad, NDIM));
    return vec_dot(a, a) - pow(an, 2) * (1 + ta);
}

double GQuadratic::func_local(unsigned int n, const double *x, double *grad) const
{
    const std::span<const double, NDIM> x_span(x, NDIM);
    if (grad != nullptr)
    {
        coords grad_vec = v;
        mat_vec_add(2, m, x_span, grad_vec);
        vec_copy(factor * grad_vec, std::span<double, NDIM>(grad, NDIM));
    }
    coords y = v;
    mat_vec_add(1, m, x_span, y);
    return (vec_dot(y, x_span) + k) * factor;
}

double clip_negative_values(double value)
{
    return (value > 0.0) ? value : 0.0;
}

double Torus::func_local(unsigned int n, const double *x, double *grad) const
{
    const coords p = std::span<const double, NDIM>(x, NDIM) - center;
    const double pn = vec_dot(p, axis);
    const double pp = vec_dot(p, p);
    const double sq = sqrt(clip_negative_values(pp - pow(pn, 2)));
    if (grad != nullptr)
    {
        double add = 0;
        if (sq > 1.e-100)
            add = radius / sq;
        const coords grad_vec = 2 * (((1 - add) / pow(b, 2)) * (p - pn * axis) + (pn / pow(a, 2)) * axis);
        vec_copy(grad_vec, std::span<double, NDIM>(grad, NDIM));
    }
    return pow(pn / a, 2) + pow((sq - radius) / b, 2) - 1;
}

// Interface to all surface functions. Decides, which function to apply.
extern "C" double surface_func(unsigned int n,  // Space dimension (NDIM)
                               const double *x, // Point to be checked
                               double *grad,    // Gradient - calculated if not NULL (array of size NDIM)
                               void *f_data     // Surface data
)
{
    const Surface *surf = static_cast<const Surface *>(f_data);
    return surf->func(n, x, grad);
}

namespace
{
/// The torus degenerates (self-intersects) when the minor radius b exceeds
/// the major radius.
char torus_degenerate(double radius, double b)
{
    return b > radius ? 1 : 0;
}

/// Special points of a degenerate torus; zeros for a regular torus.
std::array<coords, 2> torus_specpts(coords_span center, coords_span axis, double radius, double a, double b)
{
    std::array<coords, 2> specpts{};
    if (b > radius)
    {
        const double offset = a * sqrt(1 - pow(radius / b, 2));
        specpts[0] = center + offset * axis;
        specpts[1] = center - offset * axis;
    }
    return specpts;
}

std::array<Plane *, BOX_PLANE_NUM> to_plane_array(std::span<Plane *, BOX_PLANE_NUM> planes)
{
    std::array<Plane *, BOX_PLANE_NUM> result{};
    for (int i = 0; i < BOX_PLANE_NUM; ++i)
        result[i] = planes[i];
    return result;
}

template <typename T> bool same_surface_ptr(const T *left, const T *right)
{
    if (left == nullptr || right == nullptr)
        return left == right;
    return left->equals(*right);
}
} // namespace

Plane::Plane(std::span<const double, NDIM> norm, double offset) : Surface(), norm(to_array(norm)), offset(offset)
{
}

Sphere::Sphere(std::span<const double, NDIM> center, double radius)
    : Surface(), center(to_array(center)), radius(radius)
{
    if (radius <= 0)
        throw std::invalid_argument("Sphere radius must be positive.");
}

Cylinder::Cylinder(std::span<const double, NDIM> point, std::span<const double, NDIM> axis, double radius)
    : Surface(), point(to_array(point)), axis(to_array(axis)), radius(radius)
{
    if (radius <= 0)
        throw std::invalid_argument("Cylinder radius must be positive.");
}

RCC::RCC(Cylinder *cyl, Plane *top, Plane *bot) : Surface(), cyl(cyl), top(top), bot(bot)
{
}

BOX::BOX(std::span<Plane *, BOX_PLANE_NUM> planes) : Surface(), planes(to_plane_array(planes))
{
}

Cone::Cone(std::span<const double, NDIM> apex, std::span<const double, NDIM> axis, double ta, int sheet)
    : Surface(), apex(to_array(apex)), axis(to_array(axis)), ta(ta), sheet(sheet)
{
    if (ta <= 0)
        throw std::invalid_argument("Cone angle tangent must be positive.");
}

Torus::Torus(std::span<const double, NDIM> center, std::span<const double, NDIM> axis, double radius, double a,
             double b)
    : Surface(), center(to_array(center)), axis(to_array(axis)), radius(radius), a(a), b(b),
      degenerate(torus_degenerate(radius, b)), specpts(torus_specpts(center, axis, radius, a, b))
{
    if (a <= 0 || b <= 0)
        throw std::invalid_argument("Torus minor radii must be positive.");
}

GQuadratic::GQuadratic(std::span<const double, NDIM * NDIM> m, std::span<const double, NDIM> v, double k, double factor)
    : Surface(), m(to_array(m)), v(to_array(v)), k(k), factor(factor)
{
}

SurfaceKind Plane::kind() const
{
    return SurfaceKind::Plane;
}

void Plane::hash_params(Hasher &hasher) const
{
    hasher.add_doubles(norm);
    hasher.add_double(offset);
}

bool Plane::equals_params(const Surface &other) const
{
    const auto &rhs = static_cast<const Plane &>(other);
    return norm == rhs.norm && offset == rhs.offset;
}

SurfaceKind Sphere::kind() const
{
    return SurfaceKind::Sphere;
}

void Sphere::hash_params(Hasher &hasher) const
{
    hasher.add_doubles(center);
    hasher.add_double(radius);
}

bool Sphere::equals_params(const Surface &other) const
{
    const auto &rhs = static_cast<const Sphere &>(other);
    return center == rhs.center && radius == rhs.radius;
}

SurfaceKind Cylinder::kind() const
{
    return SurfaceKind::Cylinder;
}

void Cylinder::hash_params(Hasher &hasher) const
{
    hasher.add_doubles(point);
    hasher.add_doubles(axis);
    hasher.add_double(radius);
}

bool Cylinder::equals_params(const Surface &other) const
{
    const auto &rhs = static_cast<const Cylinder &>(other);
    return point == rhs.point && axis == rhs.axis && radius == rhs.radius;
}

SurfaceKind Cone::kind() const
{
    return SurfaceKind::Cone;
}

void Cone::hash_params(Hasher &hasher) const
{
    hasher.add_doubles(apex);
    hasher.add_doubles(axis);
    hasher.add_double(ta);
    hasher.add_u64(static_cast<std::uint64_t>(static_cast<std::uint32_t>(sheet)));
}

bool Cone::equals_params(const Surface &other) const
{
    const auto &rhs = static_cast<const Cone &>(other);
    return apex == rhs.apex && axis == rhs.axis && ta == rhs.ta && sheet == rhs.sheet;
}

SurfaceKind Torus::kind() const
{
    return SurfaceKind::Torus;
}

void Torus::hash_params(Hasher &hasher) const
{
    hasher.add_doubles(center);
    hasher.add_doubles(axis);
    hasher.add_double(radius);
    hasher.add_double(a);
    hasher.add_double(b);
    hasher.add_byte(static_cast<std::uint8_t>(degenerate));
    for (const coords &point : specpts)
        hasher.add_doubles(point);
}

bool Torus::equals_params(const Surface &other) const
{
    const auto &rhs = static_cast<const Torus &>(other);
    return center == rhs.center && axis == rhs.axis && radius == rhs.radius && a == rhs.a && b == rhs.b &&
           degenerate == rhs.degenerate && specpts == rhs.specpts;
}

SurfaceKind GQuadratic::kind() const
{
    return SurfaceKind::GQuadratic;
}

void GQuadratic::hash_params(Hasher &hasher) const
{
    hasher.add_doubles(m);
    hasher.add_doubles(v);
    hasher.add_double(k);
    hasher.add_double(factor);
}

bool GQuadratic::equals_params(const Surface &other) const
{
    const auto &rhs = static_cast<const GQuadratic &>(other);
    return m == rhs.m && v == rhs.v && k == rhs.k && factor == rhs.factor;
}

SurfaceKind RCC::kind() const
{
    return SurfaceKind::RCC;
}

void RCC::hash_params(Hasher &hasher) const
{
    if (cyl != nullptr)
        cyl->hash(hasher);
    if (top != nullptr)
        top->hash(hasher);
    if (bot != nullptr)
        bot->hash(hasher);
}

bool RCC::equals_params(const Surface &other) const
{
    const auto &rhs = static_cast<const RCC &>(other);
    return same_surface_ptr(cyl, rhs.cyl) && same_surface_ptr(top, rhs.top) && same_surface_ptr(bot, rhs.bot);
}

SurfaceKind BOX::kind() const
{
    return SurfaceKind::BOX;
}

void BOX::hash_params(Hasher &hasher) const
{
    for (const Plane *plane : planes)
        if (plane != nullptr)
            plane->hash(hasher);
}

bool BOX::equals_params(const Surface &other) const
{
    const auto &rhs = static_cast<const BOX &>(other);
    for (size_t i = 0; i < BOX_PLANE_NUM; ++i)
        if (!same_surface_ptr(planes[i], rhs.planes[i]))
            return false;
    return true;
}

void surface_test_points(const Surface *surf, size_t npts, const double *points, char *result)
{
    for (int i = 0; i < npts; ++i)
    {
        double fval = surf->func(NDIM, points + NDIM * i, nullptr);
        result[i] = (int)copysign(1, fval);
    }
}

int Surface::test_box_corners(const Box &box) const
{
    // Test corner points of the box. Different senses mean the surface
    // definitely intersects the box.
    char corner_tests[NCOR];
    surface_test_points(this, NCOR, box.corners[0].data(), corner_tests);

    // surface_test_points produces only +1 (positive sense) or -1 (negative).
    const char first = corner_tests[0];
    for (int i = 1; i < NCOR; ++i)
        if (corner_tests[i] != first)
            return 0;
    return first;
}

bool Surface::is_box_test_conclusive(int & /*sign*/, const Box & /*box*/) const
{
    // By default the corner test is not enough: the numerical optimization
    // must refine it.
    return false;
}

bool Plane::is_box_test_conclusive(int & /*sign*/, const Box & /*box*/) const
{
    // A plane divides the space: corners on one side put the whole box there.
    return true;
}

bool Sphere::is_box_test_conclusive(int &sign, const Box & /*box*/) const
{
    // The inside of a sphere is convex, so all corners inside means the whole
    // box is inside.
    return sign < 0;
}

bool Cylinder::is_box_test_conclusive(int &sign, const Box & /*box*/) const
{
    // The inside of a cylinder is convex.
    return sign < 0;
}

bool Cone::is_box_test_conclusive(int &sign, const Box & /*box*/) const
{
    // A double cone (sheet == 0) consists of two nappes and is not convex, so
    // corners inside do not put the whole box inside.
    return sign < 0 && sheet != 0;
}

bool Torus::is_box_test_conclusive(int &sign, const Box &box) const
{
    // A degenerate torus has special points that reveal an intersection.
    if (!degenerate)
        return false;

    // The special points are stored in the torus local frame, while the box
    // is given in global coordinates.
    coords points[2] = {lcs_.apply2point(specpts[0]), lcs_.apply2point(specpts[1])};

    int test_res[2];
    box.test_points(2, points[0].data(), test_res);
    if (test_res[0] == 1 || test_res[1] == 1)
    {
        sign = 0;
        return true;
    }
    return false;
}

bool RCC::is_box_test_conclusive(int &sign, const Box & /*box*/) const
{
    // A right circular cylinder is convex.
    return sign < 0;
}

bool BOX::is_box_test_conclusive(int &sign, const Box & /*box*/) const
{
    // A box macrobody is convex.
    return sign < 0;
}

int Surface::test_box_inconclusive(const Box &box, int sign) const
{
    // General test. The purpose is to clarify if there is a point inside
    // the box with positive sense if all corner results are negative; or a
    // point with negative sense exists inside the box if all corner results
    // are positive. SLSQP optimization method is used.
    double x[NDIM];
    double opt_val = std::numeric_limits<double>::quiet_NaN();
    double xtol[NDIM];
    nlopt_result opt_result;

    nlopt_opt opt;
    opt = nlopt_create(NLOPT_LD_SLSQP, NDIM);

    // @dvp observations:
    // 1) The following implies that the `box` is aligned in the surface coordinate system,
    //    i.e box->ex, box->ey, and box->ez are the coordinate system orts:
    //    [1, 0, 0], [0, 1, 0], [0, 0, 1]
    //    TODO @dvp: assert the `box` is aligned
    // 2) From the Box object we only need `lb` and `ub` data, probably we have to define
    //    only this attributes in Box class, omitting `center` and widthes
    // 3) Box ex, ey, ez is not complete definition of the Box object coordinate system.
    //    These vectors only define rotation. To define Local Coordinate System we need
    //    Transformation class with Rotation and Translation attributes. So:
    //    TODO @dvp: move Transformation class from Python to C++ code.
    //    If transformation is avaiable, we can include the `box` and `surf` local
    //    coordinate system (LCS) in the context of this function, if they differ from
    //    the global coordinate system (GCS).
    //    LCS is defined with a Transformation. GCS - transformation is absent or IdentityTransformation.
    //    If the case when LCS differ from GCS, we can transform the surface into the `box` coordinate system.
    //    ```math
    //    s' = T_b^{-1}*T_s*s,
    //    where:
    //    s - `surf` original surface
    //    T_s - transformation to the `surf` local coordinate system
    //    T_b - transformation to the `box` local coordinate system
    //    s' - resulting surface
    //    ```
    //    If a transformation is absent - it is IdentityTransformation
    //    If $T_s$ == $T_b$, then no transformation is required, and $s' == s$.
    nlopt_set_lower_bounds(opt, box.lb.data());
    nlopt_set_upper_bounds(opt, box.ub.data());

    if (sign > 0)
        nlopt_set_min_objective(opt, surface_func, const_cast<Surface *>(this));
    else
        nlopt_set_max_objective(opt, surface_func, const_cast<Surface *>(this));

    for (int i = 0; i < NDIM; ++i)
        xtol[i] = box.dims[i] / 1000;

    nlopt_add_inequality_mconstraint(opt, 6, box_ieqcons, (void *)&box, nullptr);
    nlopt_set_stopval(opt, 0);
    nlopt_set_maxeval(opt, 1000); // TODO @dvp: consider passing this as configurable parameter.
    // nlopt_set_xtol_abs(opt, xtol);

    // Because the problem is nonlinear, the points, where gradient is 0
    // exist. To avoid such trap we start optimization from several points -
    // box's corners.
    bool inconclusive = false;
    for (int i = 0; i < NCOR; ++i)
    {
        vec_copy(box.corners[i], x);
        opt_result = nlopt_optimize(opt, x, &opt_val);
        if (!std::isfinite(opt_val))
        {
            inconclusive = true;
            continue;
        }
        if (sign * opt_val < 0)
        {             // If sign and found opt_val have
                      // different signs - the surface
            sign = 0; // definitely intersects the box.
            break;
        }
        if (opt_result == NLOPT_FAILURE || opt_result == NLOPT_INVALID_ARGS || opt_result == NLOPT_OUT_OF_MEMORY ||
            opt_result == NLOPT_FORCED_STOP)
        {
            // The optimizer broke down, so the found value cannot prove
            // that the whole box lies on one side of the surface.
            // NLOPT_ROUNDOFF_LIMITED and the maxeval/max time stops are
            // normal termination reasons: the returned value is still the
            // best one found, so it is trusted below.
            inconclusive = true;
        }
    }
    nlopt_destroy(opt);

    // A failed optimization must not be read as "no intersection": that
    // would silently report an intersecting box as outside. Report
    // "can intersect" instead, which only costs extra subdivision.
    if (inconclusive && sign != 0)
        sign = 0;

    return sign;
}

int Surface::test_box(const Box &box, bool *already_tested)
{
    std::lock_guard<std::mutex> lock(cache_mutex);

    if (already_tested != nullptr)
        *already_tested = (last_box == box.subdiv);

    if (last_box != 0)
    {
        int bc = box.is_in(last_box);
        // if it is the box already tested (bc == 0) then returns cached result;
        // if it is inner box - then returns cached result only if it is not 0.
        // For inner box result may be different.
        if (bc == 0 || bc > 0 && last_box_result != 0)
            return last_box_result;
    }

    int sign = test_box_corners(box);

    // sign == 0 means both senses are present: the surface definitely crosses
    // the box. Otherwise the concrete surface may still prove that the corner
    // result is final; if it cannot, refine it numerically.
    if (sign != 0 && !is_box_test_conclusive(sign, box))
        sign = test_box_inconclusive(box, sign);

    // Cache test result;
    if (!(box.subdiv & HIGHEST_BIT))
    {
        last_box = box.subdiv;
        last_box_result = sign;
    }

    return sign;
}

int surface_test_box(Surface *surf, const Box *box, bool *already_tested)
{
    return surf->test_box(*box, already_tested);
}
