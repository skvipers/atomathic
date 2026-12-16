// R423 and R425. Classify all optimal 76-sample prefixes with only zeros.
// A cyclic word stores multiplicities indexed by four times the residue.
// Its translates of {0,3,4} and {0,4,13} must both have sum >= 2.
// On each edge charge 4 * (new multiplicity) - 3. Shortest path potentials
// prove that the price of every cycle is nonnegative. At length 101 and
// total multiplicity 76 the price is exactly one.
#include <algorithm>
#include <functional>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
constexpr int N = 1594323; // 3^13
struct Edge { int x, y, digit, cost; };

int minimum(int s) {
    // At step i the state's base-three digits store i-1, i-2, ..., i-13.
    return std::max({0, 2-s%3-(s/27)%3, 2-(s/6561)%3-s/531441});
}

std::vector<int> potentials() {
    // All vertices are possible sources. Check all edges again below, so
    // neither the number of rounds nor numerical convergence is assumed.
    std::vector<int> d(N), next(N);
    for (int pass=0; pass<60; ++pass) {
        next = d;
        for (int s=0; s<N; ++s) {
            for (int j=minimum(s); j<=2; ++j) {
                int& z = next[(3*s+j)%N];
                z = std::min(z, d[s]+4*j-3);
            }
        }
        if (d == next) break;
        d.swap(next);
    }
    return d;
}

std::vector<Edge> candidates() {
    auto d = potentials();
    std::vector<int> in(N), out(N);
    std::vector<Edge> edges;
    for (int s=0; s<N; ++s) {
        for (int j=minimum(s); j<=2; ++j) {
            int t = (3*s+j)%N;
            int cost = 4*j-3+d[s]-d[t];
            if (cost < 0) throw std::runtime_error("Negative reduced cost");
            if (cost <= 1) {
                edges.push_back({s,t,j,cost});
                ++in[t];
                ++out[s];
            }
        }
    }
    for (;;) {
        std::vector<Edge> keep;
        for (const auto& e : edges) {
            if (in[e.x] && out[e.y]) keep.push_back(e);
            else { --in[e.y]; --out[e.x]; }
        }
        if (keep.size() == edges.size()) return edges;
        edges.swap(keep);
    }
}
}

int main() {
    const auto edges = candidates();
    std::vector<int> id(N, -1);
    int count = 0;
    for (const auto& e : edges)
        if (id[e.x] < 0) id[e.x] = count++;
    std::vector<std::vector<Edge>> zero(count);
    for (const auto& e : edges)
        if (e.cost == 0) zero[id[e.x]].push_back(e);
    // One edge of cost 1 anchors the rotation. The rest all have cost 0.
    for (const auto& first : edges) {
        if (first.cost != 1) continue;
        std::string path(1, char('0'+first.digit));
        std::function<void(int)> visit = [&](int v) {
            if (path.size() == 101) {
                if (v == first.x) {
                    for (int i=0; i<101; ++i) std::cout << path[4*i%101];
                    std::cout << '\n';
                }
                return;
            }
            for (const auto& e : zero[id[v]]) {
                path.push_back(char('0'+e.digit));
                visit(e.y);
                path.pop_back();
            }
        };
        visit(first.y);
    }
}
