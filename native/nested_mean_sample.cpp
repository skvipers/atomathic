// R837. Two distributions of thresholds, each followed by exactly the same
// membership test. No big integers, no expansion of the horizontal profile.
#include "nested_mean_graph.hpp"

namespace {
struct Experiment : GraphSampler {
    using GraphSampler::GraphSampler;

    bool attained() {
        // Floor digits (not the crossing convention). Retain both endpoints.
        if (std::none_of(digits.begin(),digits.end(),[](int b){return b != 0;}))
            return false;
        prefix(depth);
        for (auto [b,k] : live) {
            const int z = 2*k + digits[depth];
            if (z == 0 || z == 2*std::abs(b) || z == b) return true;
        }
        return false;
    }

    // One of the 2n integer codes 0,...,2n-1, including those outside 1..P.
    bool ordinary() {
        U word = 0;
        for (int i = 0; i <= depth; ++i) {
            if (!(i%64)) word = random();
            digits[i] = word & 1;
            word >>= 1;
        }
        return attained();
    }

    // Each edge of a cell covers |slope| thresholds. Rejection proportional
    // to |slope| makes each crossing equally likely (before the n-1 fix).
    bool crossing() {
        for (;;) {
            const auto [h, width] = choose_edge();
            if (static_cast<int>(below(depth)) >= width) continue;
            encode(h,1+static_cast<int>(below(2*width)));
            return attained();
        }
    }

    void exhaustive() {
        if (depth > 15) throw std::invalid_argument("exhaustive limit is 15");
        std::vector<int> frequency(2 << depth);
        for (int h = 0; h <= depth; ++h) {
            const int p = std::max(0,h-1);
            for (int j = 0; j < (1 << p); ++j) {
                path[0] = j;
                const int slope = 1+p-2*__builtin_popcount(static_cast<unsigned>(j));
                for (int z = 1; z <= 2*std::abs(slope); ++z) {
                    encode(h,z);
                    int t = 0;
                    for (int b : digits) t = 2*t+b;
                    ++frequency.at(t);
                }
            }
        }
        for (int t = 0; t < static_cast<int>(frequency.size()); ++t) {
            for (int i = 0; i <= depth; ++i) digits[i] = (t >> (depth-i)) & 1;
            std::cout << t << ' ' << attained() << ' ' << frequency[t] << '\n';
        }
    }
};
}  // namespace

int main(int argc, char** argv) {
    if (argc != 3 && argc != 4) {
        std::cerr << "usage: nested_mean_sample DEPTH --check | DEPTH SAMPLES SEED\n";
        return 2;
    }
    const int d = std::stoi(argv[1]);
    if (d < 3 || d > max_depth) return 2;
    if (argc == 3 && std::string(argv[2]) == "--check") {
        Experiment(d,0).exhaustive();
        return 0;
    }
    if (argc != 4) return 2;
    const int samples = std::stoi(argv[2]);
    const U seed = std::stoull(argv[3]);
    if (samples < 1) return 2;
    Experiment trial(d,seed);
    int p = 0, q = 0;
    for (int i = 0; i < samples; ++i) {
        p += trial.ordinary();
        q += trial.crossing();
    }
    std::cout << d << ',' << samples << ',' << seed << ',' << p << ',' << q << '\n';
}
