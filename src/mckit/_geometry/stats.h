//
// Statistics storage for Shape argument results.
//
// Replaces the former hand-written red-black tree (rbtree.c/rbtree.h).
// Keys are vectors of per-argument test results (+1/0/-1), values are
// volumes of the boxes these results were collected for.
//

#ifndef MCKIT_STATS_H
#define MCKIT_STATS_H

#include <array>
#include <cstddef>
#include <cstdint>
#include <deque>
#include <map>
#include <memory>
#include <mutex>
#include <unordered_map>
#include <utility>
#include <vector>

#include "box.h"

struct Shape;

/// Path of child indices from the root shape to a composite shape node.
///
/// A path is used instead of a raw Shape pointer because statistics can be
/// persisted and reused with an equivalent model tree created later.
using NodePath = std::vector<std::uint32_t>;

/// Strict weak ordering for statistics keys.
///
/// Replicates the ordering of the original reversed lexicographic comparator
/// from the removed red-black tree implementation, so that iteration over the
/// storage (and therefore row order of get_stat_table) stays exactly the same.
struct StatKeyLess
{
    bool operator()(const std::vector<char> &a, const std::vector<char> &b) const
    {
        const size_t n = a.size() < b.size() ? a.size() : b.size();
        for (size_t i = 0; i < n; ++i)
        {
            if (a[i] > b[i])
                return true;
            if (a[i] < b[i])
                return false;
        }
        return false;
    }
};

/// Storage of statistics about shape argument results.
///
/// On insertion of a duplicate key the first recorded volume is kept,
/// matching the behavior of the former red-black tree based implementation.
struct StatsMap
{
    std::map<std::vector<char>, double, StatKeyLess> entries;
};

/// Key identifying a cached statistics collection.
///
/// All floating point fields are stored as canonicalized bit patterns so that
/// the key is independent of the process and suitable for future disk
/// persistence.
struct StatisticsKey
{
    std::uint64_t model_hash_a = 0;
    std::uint64_t model_hash_b = 0;
    std::array<std::uint64_t, NDIM> box_center{};
    std::array<std::uint64_t, NDIM> box_ex{};
    std::array<std::uint64_t, NDIM> box_ey{};
    std::array<std::uint64_t, NDIM> box_ez{};
    std::array<std::uint64_t, NDIM> box_dims{};
    std::uint64_t box_subdiv = 0;
    std::uint64_t min_vol = 0;
    std::uint32_t algorithm_version = 0;

    bool operator==(const StatisticsKey &) const = default;
};

/// Hash for StatisticsKey.
struct StatisticsKeyHash
{
    size_t operator()(const StatisticsKey &key) const noexcept;
};

/// Statistics collected by one call to Shape::collect_statistics.
///
/// The object is immutable after collection: it contains the per-node result
/// tables keyed by stable node paths and the parameters of the collection run.
class ShapeStatistics
{
  public:
    /// Version of the statistics collection algorithm.
    ///
    /// Bump it whenever the collection algorithm or the recorded information
    /// changes incompatibly, so old cached statistics are not reused.
    static constexpr std::uint32_t ALGORITHM_VERSION = 1;

    ShapeStatistics(const Box &root_box, double min_vol, StatisticsKey key);

    /// Records a child-result combination observed for a composite node.
    void record(const NodePath &path, std::vector<char> child_results, double volume);

    /// Gets statistics table as a row-major char matrix for the node at path.
    std::vector<char> get_stat_table(const NodePath &path, size_t ncols, size_t &nrows) const;

    const Box &root_box() const
    {
        return root_box_;
    }

    double min_vol() const
    {
        return min_vol_;
    }

    const StatisticsKey &key() const
    {
        return key_;
    }

    std::uint64_t collection_id() const
    {
        return collection_id_;
    }

    size_t table_count() const
    {
        return tables_.size();
    }

    size_t entry_count() const
    {
        return entry_count_;
    }

    const std::map<NodePath, StatsMap> &tables() const
    {
        return tables_;
    }

  private:
    Box root_box_;
    double min_vol_;
    StatisticsKey key_;
    std::uint64_t collection_id_;
    size_t entry_count_ = 0;
    std::map<NodePath, StatsMap> tables_;
};

/// Accumulates statistics while walking a shape tree.
///
/// The collector tracks the current path from the root shape. Composite
/// shapes push the child index around recursive calls and record their own
/// table at the current path.
class StatisticsCollector
{
  public:
    explicit StatisticsCollector(ShapeStatistics &statistics) : statistics_(statistics)
    {
    }

    void push(std::uint32_t index)
    {
        path_.push_back(index);
    }

    void pop()
    {
        path_.pop_back();
    }

    void record(std::vector<char> child_results, double volume)
    {
        statistics_.record(path_, std::move(child_results), volume);
    }

  private:
    ShapeStatistics &statistics_;
    NodePath path_;
};

/// Abstract storage backend for collected statistics.
///
/// The in-memory implementation is used for the prototype. A disk-backed
/// implementation can be added later without changing the collection code.
class StatisticsStore
{
  public:
    virtual ~StatisticsStore() = default;

    virtual std::shared_ptr<ShapeStatistics> find(const StatisticsKey &key) const = 0;
    virtual void store(const StatisticsKey &key, std::shared_ptr<ShapeStatistics> statistics) = 0;
};

/// In-memory bounded statistics store.
class MemoryStatisticsStore final : public StatisticsStore
{
  public:
    explicit MemoryStatisticsStore(size_t capacity = 64);

    std::shared_ptr<ShapeStatistics> find(const StatisticsKey &key) const override;
    void store(const StatisticsKey &key, std::shared_ptr<ShapeStatistics> statistics) override;

    void clear();
    size_t size() const;

  private:
    size_t capacity_;
    mutable std::mutex mutex_;
    std::unordered_map<StatisticsKey, std::shared_ptr<ShapeStatistics>, StatisticsKeyHash> entries_;
    std::deque<StatisticsKey> order_;
};

/// Builds the cache key for a shape tree, root box and minimum volume.
StatisticsKey make_statistics_key(const Shape &shape, const Box &root_box, double min_vol);

/// The process-wide statistics store.
StatisticsStore &global_statistics_store();

/// Clears the process-wide statistics store.
void clear_statistics_cache();

/// Number of entries in the process-wide statistics store.
size_t statistics_cache_size();

#endif
