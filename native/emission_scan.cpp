// Exhaustive R333/R335/R337 search. Build with GCC or Clang on a 64-bit target.
// Each pair is added exactly once. A pulse which has escaped can never return.
#include <array>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <string>
#include <unordered_map>
#include <vector>

#include "pair_sweep.hpp"

int depth;
bool sparse;

struct Source { Bits bits; int position; };
struct Stats {
    Bits strict = 0, gap = 0, hits = 0, silent = 0, matches = 0, moves = 0, mutual = 0;
    Bits first = 0, firstGap = 0, zero = 0, one = 0, bothZero = 0, bothOne = 0;
    Bits anyZero = 0, anyOne = 0;
    std::unordered_map<Bits,int> zeros;
    std::unordered_map<int,Bits> classes;
    std::vector<Source> ones;
};
Stats stats[LIMIT+1];

inline int group(Bits bits, int position) {
    return (position*32+__builtin_popcountll(bits&0x5555555555555555ULL))*32
        + __builtin_popcountll(bits&0xAAAAAAAAAAAAAAAAULL);
}

void examine(int n, Bits bits, Word w, int a, int b) {
    if (!w) return;
    const int v=offset(w);
    w >>= 2*v;
    if ((w&3)!=2) return; // the first free unit would survive
    // R328. As soon as the first M is isolated, every nonempty suffix
    // leaves a unit or an M. Thus a clean lone M must appear by step 9.
    for (int t=0; t<=9; ++t) {
        int p=phase[unsigned(w)&255];
        if (p>=0) {
            if (w>255 || b<0) return;
            auto& z=stats[n];
            ++z.strict;
            if (b==a+4) {
                ++z.gap;
                if (!z.firstGap) z.firstGap=bits;
            }
            int position=6*v+((p+36-n-t)%6);
            if (a%6==4 && b==a+4) {
                ++z.hits;
                if (!z.first) z.first=bits;
                z.ones.push_back({bits,position});
            } else if (a%6==1 && b%6==3) {
                ++z.silent;
                z.zeros.emplace(bits,position);
                ++z.classes[group(bits,position)];
            }
            return;
        }
        if (t==9) std::abort();
        if (advance(w,0)) {
            if (b>=0) return;
            (a<0?a:b) = n+t;
        }
    }
}

void visit(int n, Bits bits, Word state, int a, int b, bool previous) {
    if (n>0) examine(n,bits,state,a,b);
    if (n==depth) return;
    for (int l=0; l<2; ++l) for (int r=0; r<2; ++r) {
        if (sparse && l && (previous || r)) continue;
        Word next = state*4+l;
        unsigned y = advance(next,r);
        if (y && (r || b>=0)) continue; // direct pulse or a third emission
        int t=y?n:-1;
        visit(n+1,bits|(Bits(l+2*r)<<(2*n)),next,a<0?t:a,a<0?b:(y?n:b),r);
    }
}

std::string word(Bits bits, int n) {
    if (!bits) return "-";
    std::string w;
    for (int i=0; i<2*n; ++i) w+=char('0'+((bits>>i)&1));
    return w;
}

bool vacant(Bits bits, Bits other, int n) {
    Word s=0;
    for (int u=0; u<n; ++u) {
        s=4*s+((bits>>(2*u))&1);
        if (advance(s,(bits>>(2*u+1))&1) && ((other>>(2*u+1))&1)) return false;
    }
    return true;
}

void report(int n) {
    auto& z=stats[n];
    for (const auto& one:z.ones) {
        auto k=z.classes.find(group(one.bits,one.position));
        if (k==z.classes.end()) continue;
        z.matches+=k->second;
        if (!z.anyOne) {
            for (auto entry:z.zeros) if (group(entry.first,entry.second)==k->first) {
                if (!z.anyOne || entry.first<z.anyZero) {
                    z.anyZero=entry.first;
                    z.anyOne=one.bits;
                }
            }
        }
        for (int i=0; i<2*n; ++i) if ((one.bits>>i)&1) {
            for (int j=i%2; j<2*n; j+=2) if (!((one.bits>>j)&1)) {
                Bits alt=one.bits^(Bits(1)<<i)^(Bits(1)<<j);
                auto it=z.zeros.find(alt);
                if (it==z.zeros.end() || it->second!=one.position) continue;
                if (!z.moves++) { z.zero=alt; z.one=one.bits; }
                if (vacant(alt,one.bits,n) && vacant(one.bits,alt,n)) {
                    if (!z.mutual++) { z.bothZero=alt; z.bothOne=one.bits; }
                }
            }
        }
    }
    std::cout << n << ' ' << z.strict << ' ' << z.gap << ' ' << z.hits << ' '
              << z.silent << ' ' << z.matches << ' ' << z.moves << ' ' << z.mutual;
    for (auto bits:{z.firstGap,z.first,z.anyZero,z.anyOne,z.zero,z.one,z.bothZero,z.bothOne})
        std::cout << ' ' << word(bits,n);
    std::cout << '\n';
}

int main(int argc, char** argv) {
    if (argc!=3) return 2;
    depth=std::atoi(argv[1]);
    sparse=std::string(argv[2])=="sparse";
    if (depth<1 || depth>LIMIT || (!sparse && std::string(argv[2])!="all")) return 2;
    initialize();
    visit(0,0,0,-1,-1,false);
    for (int n=1; n<=depth; ++n) report(n);
}
