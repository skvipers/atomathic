// R779. Finite base for e >= (3/250) x - 2t - 200 at t <= 21.
// The exact recurrence is frontier() in nested_noisy_threshold.py.
// Here we round q down for upper bounds on the feasible left flank.
// No floating point, external data or search solver is used.
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <utility>
#include <vector>

using Cell = std::int16_t;
using Wide = std::int64_t;
constexpr int limit = 46000;
constexpr Cell missing = std::numeric_limits<Cell>::max();
constexpr Wide infinity = std::numeric_limits<Wide>::max() / 4;

struct Table {
    int t, stride, width, cap;
    // At grid column q store 2^t - (t+3)x - q - upper_bound.
    std::vector<std::vector<Cell>> rows;

    explicit Table(int horizon)
        : t(horizon), stride(t <= 15 ? 1 : 3 << (t - 16)),
          width(1 + std::min(limit, 1 << t) / stride),
          cap(t == 0 ? 1 : 0), rows(1) {}

    int upper(int x, int q) const {
        if (x + q > (1 << t) || x > cap) return -1;
        if (!x || !t) return (1 << t) - x - q;
        // Deleting spent candidates cannot make the game harder.
        int col = q / stride;
        if (col >= width) throw std::logic_error("column limit");
        Cell e = rows[x][col];
        if (e == missing) return -1;
        return (1 << t) - (t + 3) * x - col * stride - e;
    }

    void extend(const Table& prev) {
        // At most twice as many live candidates as in one child.
        for (int x = 1; x <= 2 * prev.cap; ++x) {
            if (x > limit) throw std::logic_error("row limit");
            const int h = (1 << (t - 1)) - x;
            if (h < 0) break;
            const int left = prev.upper(x, 0);
            rows.emplace_back(width, missing);
            int k = x;
            for (int col = 0; col < width; ++col) {
                const int q = col * stride;
                if (q + x > (1 << t)) break;
                int p;
                if (q <= left) {
                    // When rounding picked the wrong case the true p <= h.
                    int y = std::max(0, prev.upper(x, q));
                    p = h + y + (y & 1);
                } else if (q >= h) {
                    int d = q - h;
                    p = prev.upper(x, std::max(0, d - 1 + (d & 1)));
                } else {
                    // k never drops below the true largest feasible index.
                    while (k && prev.upper(k, x - k) < q) --k;
                    p = prev.upper(x - k, k);
                }
                if (p < 0) continue;
                int e = (1 << t) - (t + 3) * x - q - p;
                if (e <= -missing || e >= missing) throw std::logic_error("cell overflow");
                rows[x][col] = static_cast<Cell>(e);
            }
            if (rows[x][0] == missing) break;
            cap = x;
        }
    }

    Wide verify_splits() const {
        // For each rectangle of i,j, maximize the two directional terms
        // separately. Negative infinity marks an impossible child.
        int side = cap / stride + 1;
        std::vector<Wide> grid(side * side, -infinity);
        for (int i = 1; i <= cap; ++i) {
            for (int col = 0; col < side; ++col) {
                Cell e = rows[i][col];
                if (e == missing) continue;
                Wide term = 1000LL * (i - col * stride - e) + 12LL * i;
                Wide& best = grid[(i / stride) * side + col];
                best = std::max(best, term);
            }
        }

        Wide margin = infinity;
        int skip = t >= 15 ? ((1 << (t - 1)) - t) / (t + 3) : 0;
        for (int a = 0; a < side; ++a) {
            for (int b = a; b < side; ++b) {
                // In this entire block both exact frontiers were already
                // feasible at t-1. The preceding bound then carries forward.
                if ((a + b + 2) * stride - 2 <= skip) continue;
                Wide l = grid[a * side + b], r = grid[b * side + a];
                if (l == -infinity || r == -infinity) continue;
                Wide slack = 1000LL * (2 * (t + 1) + 200) - l - r;
                margin = std::min(margin, slack);
            }
        }
        if (margin < 0) throw std::logic_error("negative margin");
        return margin;
    }
};

int main() {
    Table prev(0);
    Wide least = infinity;
    for (int s = 1; s <= 20; ++s) {
        Table next(s);
        next.extend(prev);
        prev = std::move(next);
        Wide slack = prev.verify_splits();
        least = std::min(least, slack);
        std::cout << "t " << s + 1 << " child cap <= " << prev.cap
                  << " stride " << prev.stride;
        if (slack != infinity) std::cout << " margin >= " << slack;
        std::cout << '\n';
    }
    std::cout << "minimum certified margin " << least << '\n';
}
