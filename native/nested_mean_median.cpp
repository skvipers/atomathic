// R826. An upper certificate for the absolute length with exactly two
// crossings on y in (0, peak(D)/(2n)]. See docs/logic/NESTED_MEAN_MEDIAN.md.
// Build with g++ -O3 -std=c++17 native/nested_mean_median.cpp -o build/median
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>

namespace {
using Mass = std::uint64_t;
constexpr Mass scale = Mass{1} << 61;
constexpr int depth = 6753;
constexpr int ignore = 511;
constexpr int none = 1023;
constexpr int first_limit = 56;
constexpr int second_limit = 180;
static_assert(first_limit < second_limit && second_limit < ignore);

struct Branch {
    // b=0 denotes the initial left profile, not a flat ordinary piece.
    int b, k;
    int code() const { return (b << 9) | k; }
};

struct State {
    Branch x, y;
    int pending;
    Mass key() const {
        return (Mass(x.code()) << 28) | (Mass(y.code()) << 10) | pending;
    }
};

// False means that the entire new ordinate interval has acquired
// at least two more crossings. A forgotten branch cannot cause rejection.
bool advance(State& s, int digit) {
    auto& r = s.pending;
    if (r == 0 && !digit) return false;
    if (r != none) r = digit ? (r == 0 ? 1 : none) : r-1;
    auto visit = [&](Branch& v) {
        const int b = v.b;
        if (b == ignore) return;
        if (!b) {
            if (digit) {
                v = {1, 0};
                r = std::min(r, 2);
            }
            return;
        }
        const int u = 2*v.k + digit;
        if (u == b+1) r = std::min(r, b+1);
        v = u < b+1 ? Branch{b+1, u} : Branch{b-1, u-b-1};
        if (v.b >= second_limit) v = {ignore, 0};
    };
    visit(s.x);
    visit(s.y);
    if (s.x.code() > s.y.code()) std::swap(s.x, s.y);
    if (s.y.b >= first_limit) s.y = {ignore, 0};
    return true;
}

using Edges = std::array<int, 2>;
class States {
    std::vector<State> states;
    std::unordered_map<Mass, int> indices;
public:
    std::vector<Edges> edges;
    int intern(State s) {
        if (states.size() >= std::numeric_limits<std::int32_t>::max())
            throw std::overflow_error("too many states");
        const auto result = indices.try_emplace(s.key(), static_cast<int>(states.size()));
        if (result.second) states.push_back(s);
        return result.first->second;
    }
    std::size_t expand() {
        const auto count = states.size();
        for (auto i = edges.size(); i < count; ++i) {
            Edges e;
            for (int digit : {0, 1}) {
                State s = states[i];
                e[digit] = advance(s, digit) ? intern(s) : -1;
            }
            edges.push_back(e);
        }
        return states.size();
    }
};
}  // namespace

int main(int argc, char** argv) {
    const bool small = argc == 2 && std::string(argv[1]) == "--small";
    if (argc != 1 && !small) {
        std::cerr << "usage: nested_mean_median [--small]\n";
        return 2;
    }
    States graph;
    const auto low = graph.intern({{0, 0}, {1, 0}, none});
    const auto high = graph.intern({{1, 0}, {1, 0}, 0});
    std::vector<Mass> mass(2), next;
    mass[low] = scale / 2;
    const int last = small ? 20 : depth;
    for (int d = 2; d <= last; ++d) {
        next.assign(graph.expand(), 0);
        // All masses together are <= (5/8)*scale + depth*2^31.
        // Each split contributes at most one unit of roundoff, always up.
        for (std::size_t i = 0; i < mass.size(); ++i) {
            if (!mass[i]) continue;
            const auto part = (mass[i]+1)/2;
            for (int j : graph.edges[i]) if (j >= 0) next[j] += part;
        }
        if (d == 3) next[high] += scale / 8;
        mass.swap(next);
        if (d < 3 || (!small && d != last)) continue;
        Mass sum = 0;
        for (Mass m : mass) sum += m;
        if (small) {
            // No branch can be cut off here. One y cell corresponds to
            // two adjacent integer thresholds, including the exception n-1.
            std::cout << d << ' ' << (sum >> (60-d)) << '\n';
        } else {
            std::cout << "D=" << d << " states=" << mass.size()
                      << " numerator=" << sum << " denominator=" << scale << '\n';
            if (3*sum >= scale) return 1;
        }
    }
}
