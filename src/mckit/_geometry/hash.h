#ifndef MCKIT_HASH_H
#define MCKIT_HASH_H

#include <array>
#include <bit>
#include <cmath>
#include <cstddef>
#include <cstdint>

/// Canonical bit pattern of a double for hashing.
inline std::uint64_t double_bits(double value)
{
    if (value == 0.0)
        value = 0.0; // collapse -0.0 to +0.0
    if (std::isnan(value))
        return 0x7ff8000000000000ull; // canonical quiet NaN
    return std::bit_cast<std::uint64_t>(value);
}

/// Small deterministic 128-bit-ish hasher for geometry fingerprints.
struct Hasher
{
    std::uint64_t a = 14695981039346656037ull;
    std::uint64_t b = 0x9e3779b97f4a7c15ull;

    void add_byte(std::uint8_t byte)
    {
        a ^= byte;
        a *= 1099511628211ull;
        b ^= static_cast<std::uint64_t>(byte) + 0x9e3779b97f4a7c15ull + (b << 6) + (b >> 2);
    }

    void add_u64(std::uint64_t value)
    {
        for (int i = 0; i < 8; ++i)
            add_byte(static_cast<std::uint8_t>((value >> (8 * i)) & 0xffu));
    }

    void add_double(double value)
    {
        add_u64(double_bits(value));
    }

    template <std::size_t N> void add_doubles(const std::array<double, N> &values)
    {
        for (double value : values)
            add_double(value);
    }
};

#endif
