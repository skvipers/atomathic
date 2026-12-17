// R836. Integer certificate for the exponential rate of the three moments.
// See docs/logic/NESTED_MEAN_RATE.md for the infinite exterior estimate.
// Requires a C++17 compiler with an unsigned 128-bit integer type.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <vector>

namespace {
using U = std::uint64_t;
using Wide = __uint128_t;
constexpr U denominator = 100000000000ULL;
constexpr U low = 231883580436ULL, high = 231883580438ULL;
constexpr U scale = 1000000000000000000ULL, base = 100000;
constexpr int core = 65, horizon = 14;
static_assert(core >= 2*horizon);

struct State {
    int a, b, delta;
};

struct Graph {
    // Index zero is a discarded pair. The root has index one.
    std::vector<State> keys{{0,0,0}};
    std::vector<std::array<int,4>> edges{{0,0,0,0}};
    std::vector<int> end;

    explicit Graph(int limit) {
        std::vector<std::vector<int>> offset(limit+1, std::vector<int>(limit+1));
        for (int a = 0; a <= limit; ++a) {
            for (int b = a%2; b <= a; b += 2) {
                const int start = a == b ? 0 : -a;
                offset[a][b] = static_cast<int>(keys.size())-start;
                for (int d = start; d <= b; ++d) keys.push_back({a,b,d});
            }
            end.push_back(static_cast<int>(keys.size()));
        }
        auto number = [&](int a, int b, int d) {
            if (b > a) {
                std::swap(a,b);
                d = -d;
            }
            if (a > limit || d < -a || d > b) return 0;
            if (a == b && d < 0) d = -d;
            return offset[a][b]+d;
        };
        for (std::size_t i = 1; i < keys.size(); ++i) {
            const auto [a,b,d] = keys[i];
            const int x = a ? a+1 : 0, y = b ? b+1 : 0;
            const int r = a ? a-1 : 1, s = b ? b-1 : 1;
            // Do not merge parallel edges. Reflections count separately.
            edges.push_back({number(a+1,b+1,2*d), number(a+1,s,2*d-y),
                             number(r,b+1,2*d+x), number(r,s,2*d+x-y)});
        }
    }

    U sum(int i, const std::vector<U>& v) const {
        const auto [a,b,c,d] = edges[i];
        return (v[a]+v[b]) + (v[c]+v[d]);
    }
};

U checked(Wide value) {
    // Every later sum or addition of two vectors fits in 64 bits.
    if (value > scale) throw std::overflow_error("certificate overflow");
    return static_cast<U>(value);
}
}  // namespace

int main() {
    // A row of A*w in the last checked shell needs the next shell and
    // horizon-1 more steps to evaluate w. Unused outer rows are harmless.
    const Graph g(core+horizon+2);
    const int n = g.end[core], limit = g.end.back();
    std::vector<U> u(limit), tmp(limit), w(limit);
    u[1] = scale;
    // Just a way to find an integer vector. The proof checks its final
    // entries independently, without assuming convergence or an eigenvalue.
    for (int t = 0; t < 700; ++t) {
        for (int i = 1; i < n; ++i)
            tmp[i] = checked(Wide(g.sum(i,u)+u[i])*denominator / (denominator+low+1));
        u.swap(tmp);
    }
    for (int t = 0; t < horizon; ++t) {
        for (int i = 1; i < limit; ++i)
            tmp[i] = checked(base + (Wide(g.sum(i,w))*denominator + high-1)/high);
        w.swap(tmp);
    }
    if (!u[1]) throw std::logic_error("zero at the root");
    for (int i = 1; i < g.end[core+1]; ++i) {
        if (Wide(g.sum(i,u))*denominator < Wide(u[i])*low)
            throw std::logic_error("lower inequality failed");
        if (Wide(g.sum(i,w)+g.sum(i,u))*denominator > Wide(w[i]+u[i])*high)
            throw std::logic_error("upper inequality failed");
    }
    std::cout << "core=" << n-1 << " checked=" << g.end[core+1]-1
              << " root=" << u[1] << " rate=[" << low << ',' << high
              << "]/" << 2*denominator << '\n';
}
