#include "stats.h"

#include <atomic>
#include <cstdint>
#include <utility>

#include "hash.h"
#include "shape.h"
#include "surface.h"

namespace
{
void hash_shape(const Shape &shape, Hasher &hasher)
{
    hasher.add_u64(static_cast<std::uint64_t>(shape.opc()));
    const size_t n = shape.alen();
    hasher.add_u64(static_cast<std::uint64_t>(n));

    if (const Surface *surface = shape.surface())
    {
        hasher.add_byte(1);
        surface->hash(hasher);
    }
    else
    {
        hasher.add_byte(0);
    }

    for (size_t i = 0; i < n; ++i)
    {
        const Shape *child = shape.child(i);
        if (child != nullptr)
        {
            hasher.add_byte(2);
            hash_shape(*child, hasher);
        }
        else
        {
            hasher.add_byte(3);
        }
    }
}

std::uint64_t next_collection_id()
{
    static std::atomic<std::uint64_t> counter{1};
    return counter.fetch_add(1, std::memory_order_relaxed);
}

template <size_t N> std::array<std::uint64_t, N> bits_of(const std::array<double, N> &values)
{
    std::array<std::uint64_t, N> result{};
    for (size_t i = 0; i < N; ++i)
        result[i] = double_bits(values[i]);
    return result;
}
} // namespace

size_t StatisticsKeyHash::operator()(const StatisticsKey &key) const noexcept
{
    std::uint64_t hash = key.model_hash_a;
    auto mix = [&hash](std::uint64_t value) { hash ^= value + 0x9e3779b97f4a7c15ull + (hash << 6) + (hash >> 2); };
    mix(key.model_hash_b);
    mix(key.algorithm_version);
    mix(key.min_vol);
    mix(key.box_subdiv);
    for (std::uint64_t value : key.box_center)
        mix(value);
    for (std::uint64_t value : key.box_ex)
        mix(value);
    for (std::uint64_t value : key.box_ey)
        mix(value);
    for (std::uint64_t value : key.box_ez)
        mix(value);
    for (std::uint64_t value : key.box_dims)
        mix(value);
    return static_cast<size_t>(hash);
}

ShapeStatistics::ShapeStatistics(const Box &root_box, double min_vol, StatisticsKey key)
    : root_box_(root_box), min_vol_(min_vol), key_(key), collection_id_(next_collection_id())
{
}

void ShapeStatistics::record(const NodePath &path, std::vector<char> child_results, double volume)
{
    StatsMap &table = tables_[path];
    if (table.entries.emplace(std::move(child_results), volume).second)
        ++entry_count_;
}

std::vector<char> ShapeStatistics::get_stat_table(const NodePath &path, size_t ncols, size_t &nrows) const
{
    const auto it = tables_.find(path);
    if (it == tables_.end())
    {
        nrows = 0;
        return {};
    }

    nrows = it->second.entries.size();
    std::vector<char> table(nrows * ncols, '\0');
    size_t i = 0;
    for (const auto &entry : it->second.entries)
    {
        const std::vector<char> &key = entry.first;
        const size_t n = key.size() < ncols ? key.size() : ncols;
        for (size_t j = 0; j < n; ++j)
            table[i * ncols + j] = key[j];
        ++i;
    }
    return table;
}

MemoryStatisticsStore::MemoryStatisticsStore(size_t capacity) : capacity_(capacity)
{
}

std::shared_ptr<ShapeStatistics> MemoryStatisticsStore::find(const StatisticsKey &key) const
{
    std::lock_guard<std::mutex> lock(mutex_);
    const auto it = entries_.find(key);
    return it == entries_.end() ? nullptr : it->second;
}

void MemoryStatisticsStore::store(const StatisticsKey &key, std::shared_ptr<ShapeStatistics> statistics)
{
    if (capacity_ == 0)
        return;
    std::lock_guard<std::mutex> lock(mutex_);
    const auto [it, inserted] = entries_.insert_or_assign(key, std::move(statistics));
    (void)it;
    if (inserted)
    {
        order_.push_back(key);
        while (entries_.size() > capacity_ && !order_.empty())
        {
            entries_.erase(order_.front());
            order_.pop_front();
        }
    }
}

void MemoryStatisticsStore::clear()
{
    std::lock_guard<std::mutex> lock(mutex_);
    entries_.clear();
    order_.clear();
}

size_t MemoryStatisticsStore::size() const
{
    std::lock_guard<std::mutex> lock(mutex_);
    return entries_.size();
}

StatisticsKey make_statistics_key(const Shape &shape, const Box &root_box, double min_vol)
{
    Hasher hasher;
    hash_shape(shape, hasher);

    StatisticsKey key;
    key.model_hash_a = hasher.a;
    key.model_hash_b = hasher.b;
    key.box_center = bits_of(root_box.center);
    key.box_ex = bits_of(root_box.ex);
    key.box_ey = bits_of(root_box.ey);
    key.box_ez = bits_of(root_box.ez);
    key.box_dims = bits_of(root_box.dims);
    key.box_subdiv = root_box.subdiv;
    key.min_vol = double_bits(min_vol);
    key.algorithm_version = ShapeStatistics::ALGORITHM_VERSION;
    return key;
}

StatisticsStore &global_statistics_store()
{
    static MemoryStatisticsStore store;
    return store;
}

void clear_statistics_cache()
{
    static_cast<MemoryStatisticsStore &>(global_statistics_store()).clear();
}

size_t statistics_cache_size()
{
    return static_cast<MemoryStatisticsStore &>(global_statistics_store()).size();
}
