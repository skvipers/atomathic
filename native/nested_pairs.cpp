// R784, R787. Complete minimax over physical registers, with exact finite state keys.
// Usage: nested_pairs depth [budget]. Keep the search on one core.
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <utility>
#include <vector>

using Word = std::uint64_t;
constexpr int MAX_N = 128;
constexpr int WIDTH = (2*MAX_N*MAX_N-MAX_N+1+63)/64;
using Script = std::array<Word,2*MAX_N/32>;
struct Group {
    std::array<Word,WIDTH> bits;
    std::array<int,WIDTH> index;
    int length = 0;
    void add(int i,Word mask) {
        if (mask) {
            index[length] = i;
            bits[length++] = mask;
        }
    }
};

struct Memo {
    Script key{};
    int status = 0;
};
constexpr int SLOTS = 1<<20;
std::vector<Memo> cache(SLOTS);
std::array<std::array<Word,2*MAX_N>,WIDTH> probes{};
int n;
Word calls = 0, hits = 0;
Script script{};

// R757, independently from the interval formula: first compute effective
// mismatches on every level, then remove the parity of the leaves below.
std::vector<int> column(int j) {
    std::vector<int> v(2*n);
    for (int w=1; w<=n; w*=2)
        for (int t=w; t<2*w; ++t) v[t] = t-w<j && j<=t;
    for (int w=2; w<n; w*=2)
        for (int t=w; t<2*w; ++t)
            for (int s=t-w; s<n; s+=w) v[t] ^= v[n+s];
    return v;
}

int init(Group& all) {
    std::vector<std::vector<int>> cols;
    for (int j=0; j<2*n; ++j) cols.push_back(column(j));
    int count = 1;
    // Bit 0 is the clean history.
    for (int a=0; a<2*n; ++a) for (int b=a+1; b<2*n; ++b) {
        Word flag = Word(1)<<(count%64);
        for (int t=1; t<2*n; ++t)
            if (cols[a][t]!=cols[b][t]) probes[count/64][t] |= flag;
        ++count;
    }
    for (int j=0; j<count; j+=64)
        all.add(j/64,~Word(0)>>std::max(0,j+64-count));
    return count;
}

Memo& slot(const Script& key) {
    Word h = 14695981039346656037ull;
    for (auto v: key) {
        h ^= v;
        h *= 1099511628211ull;
        h ^= h>>32;
        h *= 0x9e3779b97f4a7c15ull;
    }
    return cache[h>>(64-20)];
}

struct Cut {
    int t,ones,large;
};

bool solve(const Group& group,int size,int budget) {
    ++calls;
    // At most size-1 checks suffice because the full inverse is injective.
    if (size<=budget+1) return true;
    if (size>(1<<budget)) return false;
    // For small groups store the actual row indices. Register 0 is never
    // requested, so its two marker bits distinguish this key from a script.
    Script key = script;
    if (size<=int(4*key.size()-1)) {
        key.fill(0);
        key[0] = 1+4*budget+128*size;
        int j = 1;
        for (int i=0; i<group.length; ++i) {
            for (Word b=group.bits[i]; b; b&=b-1) {
                int row = group.index[i]*64+__builtin_ctzll(b);
                key[j/4] |= Word(row)<<(16*(j%4));
                ++j;
            }
        }
    }
    auto& memo = slot(key);
    if (memo.status && memo.key==key) {
        ++hits;
        return memo.status>0;
    }
    std::array<Cut,2*MAX_N> cuts;
    int total = 0,cap = 1<<(budget-1);
    std::array<int,2*MAX_N> counts{};
    for (int i=0; i<group.length; ++i) {
        const auto& row = probes[group.index[i]];
        for (int t=1; t<2*n; ++t)
            counts[t] += __builtin_popcountll(group.bits[i]&row[t]);
    }
    for (int t=1; t<2*n; ++t) {
        int ones = counts[t];
        int large = std::max(ones,size-ones);
        if (large<size && large<=cap) cuts[total++] = {t,ones,large};
    }
    std::sort(cuts.begin(),cuts.begin()+total,[](Cut a,Cut b) {
        return a.large==b.large ? a.t<b.t : a.large<b.large;
    });
    Group child;
    for (int index=0; index<total; ++index) {
        auto [t,ones,large] = cuts[index];
        bool ok = true;
        for (bool bit: {ones==large,ones!=large}) {
            int count = bit ? ones : size-ones;
            int shift = 2*(t%32);
            Word& part = script[t/32];
            part = (part & ~(Word(3)<<shift)) | (Word(1+bit)<<shift);
            child.length = 0;
            for (int i=0; i<group.length; ++i) {
                int word = group.index[i];
                Word row = probes[word][t];
                child.add(word,group.bits[i]&(bit ? row : ~row));
            }
            if (!solve(child,count,budget-1)) {
                ok = false;
                break;
            }
        }
        script[t/32] &= ~(Word(3)<<(2*(t%32)));
        if (ok) {
            memo = {key,1};
            return true;
        }
    }
    memo = {key,-1};
    return false;
}

int main(int argc,char** argv) {
    int depth = argc>1 ? std::atoi(argv[1]) : 6;
    if (depth<1 || depth>7) return 2;
    int budget = argc>2 ? std::atoi(argv[2]) : 2*depth+1;
    if (budget<1 || budget>2*depth+2) return 2;
    n = 1<<depth;
    Group all{};
    int count = init(all);
    auto start = std::chrono::steady_clock::now();
    bool result = solve(all,count,budget);
    auto elapsed = std::chrono::duration<double>(std::chrono::steady_clock::now()-start);
    std::cout << "D=" << depth << " candidates=" << count << " budget=" << budget
              << " possible=" << result << " calls=" << calls << " cache_hits=" << hits
              << " seconds=" << elapsed.count() << '\n';
}
