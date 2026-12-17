// R844-845. Count distinct attained levels within short integer windows.
// The graph never needs to be expanded to its full width of 2^D cells.
#include "nested_mean_graph.hpp"
#include <map>

namespace {
using I = std::int64_t;

int ceil_log(int n) {
    int r = 0;
    while ((1 << r) < n) ++r;
    return r;
}

struct Windows : GraphSampler {
    const int bits;
    std::vector<unsigned char> seen;

    Windows(int d, U seed): GraphSampler(d, seed),
        bits(std::min(d,2+(ceil_log(d)+1)/2)) {}

    // [0,seen.size()) is the requested window relative to its lower bound.
    // The full continuation stays strictly below (|b|+1) units.
    void visit(int b, I base, int s) {
        const I scale = I{1} << s;
        if (base >= static_cast<I>(seen.size()) || base+(std::abs(b)+1)*scale <= 0)
            return;
        if (s == 1) {
            for (auto y : {base, base+(b == left ? 2 : b), base+2*std::abs(b)})
                if (y >= 0 && y < static_cast<I>(seen.size())) seen[y] = 1;
            return;
        }
        if (b == left) {
            visit(left,base,s-1);
            visit(1,base+scale/2,s-1);
        } else {
            visit(b+1,base,s-1);
            if (b) visit(b-1,base+(b+1)*(scale/2),s-1);
        }
    }

    // Only the first m = depth+1-s digits are used. Select [lo,hi) within it.
    int count(int s, int lo, int hi) {
        const int m = depth+1-s;
        prefix(m);
        seen.assign(hi-lo,0);
        for (auto [b,k] : live) visit(b,-(I{k} << s)-lo,s);
        if (!lo && std::none_of(digits.begin(),digits.begin()+m,[](int b){return b != 0;}))
            seen[0] = 0;
        return std::count(seen.begin(),seen.end(),1);
    }

    int edge(int h, int width) {
        if (!width) return 0;
        encode(h,0);
        const int s = ceil_log(2*width), size = 1 << s, m = depth+1-s;
        int k = 0;
        for (int i = m; i <= depth; ++i) k = 2*k+digits[i];
        const int lo = k+1, hi = lo+2*width;
        int total = count(s,lo,std::min(size,hi));
        if (hi > size) {
            int p = m-1;
            while (p >= 0 && digits[p]) digits[p--] = 0;
            if (p < 0) throw std::logic_error("Window exceeded the ordinate grid");
            digits[p] = 1;
            total += count(s,0,hi-size);
        }
        return total;
    }

    int block() {
        U word = 0;
        for (int i = 0; i < depth+1-bits; ++i) {
            if (!(i%64)) word = random();
            digits[i] = word & 1;
            word >>= 1;
        }
        return count(bits,0,1 << bits);
    }

    // Uniform horizontal edge, then a uniform dyadic cell between its
    // endpoints. The width is the importance weight of the draw.
    int internal(int h, int vertical) {
        encode(h,2*vertical);
        prefix(depth);
        return std::count_if(live.begin(),live.end(),
                             [](Graph v){return v.k < std::abs(v.b);});
    }

    void probe(int samples, U seed, bool all) {
        constexpr int mod = 24;
        std::map<int,I> hist;
        std::vector<I> residues(mod);
        const int length = depth+1-bits;
        auto tally = [&](int start) {
            for (int i = 0; i < static_cast<int>(seen.size()); ++i)
                residues[(start+i)%mod] += seen[i];
        };
        if (all) {
            if (depth > 15) throw std::invalid_argument("Exhaustive limit is 15");
            for (int h = 0; h <= depth; ++h) {
                const int p = std::max(0,h-1);
                for (int j = 0; j < (1 << p); ++j) {
                    path[0] = j;
                    const int b = 1+p-2*__builtin_popcount(static_cast<unsigned>(j));
                    for (int k = 0; k < std::abs(b); ++k) ++hist[internal(h,k)];
                }
            }
            for (int j = 0; j < (1 << length); ++j) {
                for (int i = 0; i < length; ++i) digits[i] = (j >> (length-1-i)) & 1;
                count(bits,0,1 << bits);
                tally((j << bits)%mod);
            }
        } else {
            for (int i = 0; i < samples; ++i) {
                const auto [h, width] = choose_edge();
                if (width) hist[internal(h,static_cast<int>(below(width)))] += width;
                block();
                int start = 0;
                for (int j = 0; j < length; ++j) start = (2*start+digits[j])%mod;
                tally((start << bits)%mod);
            }
        }
        auto dump = [&](const char* kind, int key, I value) {
            std::cout << depth << ',' << samples << ',' << seed << ','
                      << kind << ',' << key << ',' << value << '\n';
        };
        for (auto [k,v] : hist) dump("internal", k, v);
        for (int r = 0; r < mod; ++r) dump("residue", r, residues[r]);
    }

    void exhaustive() {
        if (depth > 15) throw std::invalid_argument("Exhaustive limit is 15");
        for (int h = 0; h <= depth; ++h) {
            const int p = std::max(0,h-1);
            for (int j = 0; j < (1 << p); ++j) {
                path[0] = j;
                const int b = 1+p-2*__builtin_popcount(static_cast<unsigned>(j));
                std::cout << "edge " << h << ' ' << j << ' ' << edge(h,std::abs(b)) << '\n';
            }
        }
        for (int s = 1; s <= depth; ++s) {
            const int m = depth+1-s;
            for (int j = 0; j < (1 << m); ++j) {
                for (int i = 0; i < m; ++i) digits[i] = (j >> (m-1-i)) & 1;
                std::cout << "block " << s << ' ' << j << ' ' << count(s,0,1 << s) << '\n';
            }
        }
    }

    void run(int samples, U seed) {
        std::map<int,int> edges, blocks, states;
        for (int i = 0; i < samples; ++i) {
            const auto [h, width] = choose_edge();
            ++edges[edge(h,width)];
            ++blocks[block()];
            ++states[static_cast<int>(live.size())];
        }
        auto dump = [&](const char* name, const auto& hist) {
            for (auto [k,v] : hist)
                std::cout << depth << ',' << samples << ',' << seed << ','
                          << name << ',' << k << ',' << v << '\n';
        };
        dump("edge",edges);
        dump("block",blocks);
        dump("states",states);
    }
};
}  // namespace

int main(int argc, char** argv) {
    if (argc < 3 || argc > 5) {
        std::cerr << "usage: nested_mean_windows DEPTH --check | DEPTH --probe-check | DEPTH SAMPLES SEED [--probe]\n";
        return 2;
    }
    const int d = std::stoi(argv[1]);
    if (d < 3 || d > max_depth) return 2;
    if (argc == 3 && std::string(argv[2]) == "--check") {
        Windows(d,0).exhaustive();
        return 0;
    }
    if (argc == 3 && std::string(argv[2]) == "--probe-check") {
        Windows(d,0).probe(0,0,true);
        return 0;
    }
    if (argc < 4 || (argc == 5 && std::string(argv[4]) != "--probe")) return 2;
    int samples = std::stoi(argv[2]);
    U seed = std::stoull(argv[3]);
    if (samples < 1) return 2;
    if (argc == 5) Windows(d,seed).probe(samples,seed,false);
    else Windows(d,seed).run(samples,seed);
}
