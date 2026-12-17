// R829. Locate the change of median using two simultaneous finite observers.
// Bounds and algorithm in docs/logic/NESTED_MEAN_MEDIAN.md. All arithmetic
// affecting the result is integral. OpenMP is optional.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <numeric>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>

namespace {
using Mass = std::uint64_t;
using Trace = std::vector<std::array<Mass, 3>>;
constexpr Mass unit = Mass{1} << 61;
constexpr int no_pending = 1023;
constexpr int pending_limit = 40;
constexpr int joint_limit = 152;
constexpr int single_limit = 480;
constexpr int max_depth = 4100;
constexpr int reject = 0, accept = 1, left = 2, right = 3, high = 4;
static_assert(pending_limit < joint_limit && joint_limit < single_limit);
static_assert(single_limit < no_pending && max_depth < 10000);

struct Item {
    int b, k, r;
    Mass key() const { return (Mass(b) << 32) | (Mass(k) << 16) | r; }
};

class Graph {
    std::unordered_map<Mass, int> ids;
    const int limit, stop;
    int intern(Item s) {
        const auto result = ids.try_emplace(s.key(), static_cast<int>(states.size()));
        if (result.second) states.push_back(s);
        return result.first->second;
    }
    int step(Item s, int digit) {
        auto& [b, k, r] = s;
        if (!r && !digit) return reject;
        if (r != no_pending) r = digit ? (r == 0 ? 1 : no_pending) : r-1;
        if (!b) {  // Left staircase. All other internal pieces have b>0.
            if (digit) {
                b = 1;
                r = std::min(r, 2);
            }
        } else {
            const int u = 2*k + digit;
            if (u == b+1 && b+1 < pending_limit) r = std::min(r, b+1);
            if (u < b+1) {
                ++b;
                k = u;
            } else {
                k = u-b-1;
                --b;
            }
            if (b >= limit) return stop;
        }
        return intern(s);
    }
public:
    std::vector<Item> states;
    std::vector<std::array<int, 2>> next;
    Graph(int cap, int terminal): limit(cap), stop(terminal) {
        intern({no_pending, 0, 0});  // reject
        intern({no_pending, 1, 0});  // accept
        intern({0, 0, no_pending});  // left
        intern({1, 0, no_pending});  // right
        intern({1, 0, 0});           // high
        next = {{reject, reject}, {accept, accept}};
        for (std::size_t i = 2; i < states.size(); ++i)
            next.push_back({step(states[i], 0), step(states[i], 1)});
    }
};

// The low interval needs two observers reading the SAME digit. The two
// marginals give a rigorous union bound on the loss from truncation.
Trace singles(int depth) {
    const Graph g(single_limit, reject);
    std::vector<Mass> cur(g.states.size(), unit), tmp(cur);
    cur[reject] = 0;
    Trace hist{{unit, unit, unit}};
    for (int t = 1; t <= depth; ++t) {
        for (std::size_t i = 0; i < cur.size(); ++i) {
            const auto [p, q] = g.next[i];
            tmp[i] = (cur[p] + cur[q])/2;
        }
        cur.swap(tmp);
        hist.push_back({cur[left], cur[right], cur[high]});
    }
    return hist;
}

std::size_t index(int x, int y) {
    if (y > x) std::swap(x, y);
    return std::size_t(x)*(x+1)/2 + y;
}

// Store one triangle. Ordering states by slope allows most accesses to use
// a single row for each of the two digits. This changes no transition.
class Joint {
    std::vector<int> ids, zero, one, fast;
    std::vector<std::size_t> start;
    std::vector<Mass> cur, tmp;
public:
    explicit Joint(int limit) {
        const Graph g(limit, accept);
        const int n = static_cast<int>(g.states.size());
        std::vector<int> order(n), maxima(n);
        std::iota(order.begin(), order.end(), 0);
        std::sort(order.begin()+2, order.end(), [&](int a, int b) {
            const auto x = g.states[a], y = g.states[b];
            return std::array{x.b,x.r,x.k} < std::array{y.b,y.r,y.k};
        });
        ids.resize(n);
        for (int i = 0; i < n; ++i) ids[order[i]] = i;
        for (int i = 0; i < n; ++i) {
            start.push_back(index(i, 0));
            const auto [a,b] = g.next[order[i]];
            zero.push_back(ids[a]);
            one.push_back(ids[b]);
            maxima[i] = std::max({i ? maxima[i-1] : 0, ids[a], ids[b]});
            const int smallest = std::min(ids[a], ids[b]);
            const auto end = std::upper_bound(maxima.begin(), maxima.begin()+i+1, smallest);
            fast.push_back(static_cast<int>(end-maxima.begin()));
        }
        cur.assign(index(n, 0), unit);
        tmp.resize(cur.size());
        for (int i = 0; i < n; ++i) cur[start[i]] = 0;
    }
    Mass get(int x, int y) const { return cur[index(ids[x], ids[y])]; }

    void advance() {
        const int n = static_cast<int>(ids.size());
#ifdef _OPENMP
#pragma omp parallel for schedule(static, 32) num_threads(5)
#endif
        for (int i = 0; i < n; ++i) {
            const int u = zero[i], v = one[i];
            const Mass* a = cur.data()+start[u];
            const Mass* b = cur.data()+start[v];
            Mass* dest = tmp.data()+start[i];
            int j = 0;
            for (; j < fast[i]; ++j)
                dest[j] = (a[zero[j]] + b[one[j]] + 1)/2;
            for (; j <= i; ++j)
                dest[j] = (cur[index(u,zero[j])] + cur[index(v,one[j])] + 1)/2;
        }
        cur.swap(tmp);
    }
};

Mass omitted(int steps) {
    // At most one newly skipped exterior at each step of a single path.
    return steps >= pending_limit-1 ? steps*(unit >> pending_limit) : 0;
}
}  // namespace

int main(int argc, char** argv) {
    const bool small = argc == 2 && std::string(argv[1]) == "--small";
    if (argc != 1 && !small) {
        std::cerr << "usage: nested_mean_transition [--small]\n";
        return 2;
    }
    const int last = small ? 20 : max_depth;
    const auto lo = singles(last);
    Joint joint(small ? 22 : joint_limit);
    std::vector<Mass> upper_high{unit};
    Mass previous = 0;
    for (int t = 1; t < last; ++t) {
        joint.advance();
        upper_high.push_back(joint.get(high,high));
        if (t < 2) continue;
        const int d = t+1;
        const Mass pair = joint.get(left,right);
        const Mass x = joint.get(left,left), y = joint.get(right,right);
        if (x < lo[t][0] || y < lo[t][1]) throw std::logic_error("reversed bound");
        const Mass loss = (x-lo[t][0]) + (y-lo[t][1]) + 2*omitted(t) + t;
        if (pair < loss || lo[t-2][2] < omitted(t-2))
            throw std::logic_error("insufficient precision");
        const Mass lower = (pair-loss)/2 + (lo[t-2][2]-omitted(t-2))/8;
        const Mass upper = (pair+1)/2 + (upper_high[t-2]+7)/8;
        if (lower > upper || upper > unit) throw std::logic_error("bad interval");
        if (small) {
            std::cout << d << ' ' << (upper >> (60-d)) << '\n';
            continue;
        }
        if (d%500 == 0 || upper <= unit/3+(unit>>16))
            std::cout << d << ' ' << lower << ' ' << upper << std::endl;
        if (3*upper < unit && d >= 64) {
            std::cout << "D=" << d << " previousLower=" << previous
                      << " upper=" << upper << " denominator=" << unit << std::endl;
            return 3*previous > unit ? 0 : 1;
        }
        previous = lower;
    }
    return small ? 0 : 1;
}
