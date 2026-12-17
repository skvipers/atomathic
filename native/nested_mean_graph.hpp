// R837 and R844. Shared code to sample a horizontal edge, encode the
// ordinate of its low endpoint and follow a prefix of ordinate bits.
#pragma once
#include <algorithm>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <random>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace {
using U = std::uint64_t;
struct Graph {
    int b, k;
    bool operator==(const Graph& x) const { return b == x.b && k == x.k; }
};
constexpr int left = -1;
constexpr int max_depth = 1000001;

struct GraphSampler {
    const int depth;
    std::mt19937_64 random;
    std::vector<U> path;
    std::vector<int> offsets;
    std::vector<int> digits;
    std::vector<Graph> live, next;

    GraphSampler(int d, U seed): depth(d), random(seed), path((d+63)/64),
        offsets(d), digits(d+1) {}

    U below(U limit) {
        // Discard the incomplete residue interval of a 64-bit draw.
        const U skip = (U{0}-limit)%limit;
        U r;
        do r = random(); while (r < skip);
        return r%limit;
    }

    // After position m, live contains exactly the compatible fragments.
    // k is the ordinate of the current dyadic cell relative to the baseline.
    void prefix(int m) {
        live = {{left,digits[0]}, {1,digits[0]}};
        for (int i = 1; i < m && !live.empty(); ++i) {
            next.clear();
            auto add = [&](int b, int k) {
                const Graph piece{b,k};
                if (std::find(next.begin(),next.end(),piece) == next.end())
                    next.push_back(piece);
            };
            for (auto [b,k] : live) {
                const int u = 2*k + digits[i];
                if (b == left) {
                    if (u <= 1) add(left,u);
                    if (1 <= u && u <= 2) add(1,u-1);
                } else {
                    if (u <= b+1) add(b+1,u);
                    if (b && b+1 <= u && u <= 2*b) add(b-1,u-b-1);
                }
            }
            live.swap(next);
        }
    }

    // Given a horizontal cell in block h, encode one of the vertical
    // levels it crosses. Read the signed offsets backwards with carries.
    void encode(int h, int vertical) {
        int slope = 1;
        for (int i = 0; i < h-1; ++i) {
            const bool right = (path[i/64] >> (i%64)) & 1;
            offsets[i] = right ? slope+1 : 0;
            slope += right ? -1 : 1;
        }
        int carry = vertical + 2*std::min(slope,0);
        auto emit = [&](int i) {
            digits[i] = static_cast<unsigned>(carry) & 1;
            carry = (carry-digits[i])/2;
        };
        emit(depth);
        for (int i = h-2; i >= 0; --i) {
            carry += offsets[i];
            emit(depth-h+1+i);
        }
        if (h > 0 && h < depth) ++carry;
        for (int i = depth-std::max(h,1); i >= 0; --i) emit(i);
        if (carry != 0) throw std::logic_error("overflowed ordinate");
    }

    std::pair<int,int> choose_edge() {
        int h = depth;
        while (h && (random() & 1)) --h;
        const int length = std::max(0,h-1);
        int slope = length+1;
        for (int i = 0; i < length; i += 64) {
            const U word = random() >> (64-std::min(64,length-i));
            path[i/64] = word;
            slope -= 2*__builtin_popcountll(word);
        }
        return {h, std::abs(slope)};
    }
};
}  // namespace
