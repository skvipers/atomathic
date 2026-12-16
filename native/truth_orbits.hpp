// Signed variable permutations for five-input truth tables.
// Each verifier is built as a single translation unit.
#pragma once
#include <algorithm>
#include <array>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <set>
#include <stdexcept>
#include <vector>

namespace truth {
using namespace std;
using U=uint32_t;
using I=uint16_t;
using Order=array<int,5>;
struct Perm {
    U tab[4][256]={};
    explicit Perm(Order p,int k=0) {
        for(int x=0;x<32;x++) {
            unsigned t=k;
            for(int i=0;i<5;i++) t^=((x>>i)&1)<<p[i];
            for(int y=0;y<256;y++) if(y>>(x%8)&1) tab[x/8][y]|=U(1)<<t;
        }
    }
    U operator()(U v) const {
        return tab[0][v&255]|tab[1][v>>8&255]|tab[2][v>>16&255]|tab[3][v>>24];
    }
};
vector<Perm> orders,swaps;
vector<array<int,4>> pairings;
vector<I> action[65536];
vector<int> best[65536];


void group() {
    if(!orders.empty()) return;
    Order p{0,1,2,3,4};
    do { orders.emplace_back(p); } while(next_permutation(p.begin(),p.end()));
    for(int i=0;i<5;i++) {
        swap(p[i],p[4]);
        swaps.emplace_back(p);
        swap(p[i],p[4]);
    }
    // Transformations fixing the last variable act on each 16-bit half
    // in the same way, including a possible negation of the result.
    do {
        pairings.push_back({p[0],p[1],p[2],p[3]});
        for(int k=0;k<16;k++) {
            Perm f(p,k);
            for(U x=0;x<65536;x++) {
                auto y=I(f(x));
                action[x].push_back(y);
                action[x].push_back(I(~y));
            }
        }
    } while(next_permutation(p.begin(),p.begin()+4));
    for(int x=0;x<65536;x++) {
        I m=*min_element(action[x].begin(),action[x].end());
        for(int i=0;i<768;i++) if(action[x][i]==m) best[x].push_back(i);
    }
}

// Return zero unless f is the least truth table in its full orbit.
// The ten choices of top variable and sign give disjoint cosets of
// 768 transformations each. Count stabilizers including all ties.
int orbit(U f) {
    U a=f>>16,b=I(f);
    int st=0;
    for(auto &s:swaps) {
        U w=s(f);
        for(unsigned j=0;j<2;j++,w=(w>>16)|(w<<16)) {
            U x=w>>16,y=I(w);
            U top=action[x][best[x][0]];
            if(top<a) return 0;
            if(top>a) continue;
            for(int i:best[x]) {
                U z=action[y][i];
                if(z<b) return 0;
                st+=z==b;
            }
        }
    }
    if(!st || 7680%st) throw logic_error("Invalid stabilizer");
    return 7680/st;
}

template<int width> int distinct(U f) {
    if constexpr(width==8) {
        array<int,4> a{};
        int d=0;
        for(int i=0;i<4;i++) {
            int x=f&255;
            if(find(a.begin(),a.begin()+d,x)==a.begin()+d) a[d++]=x;
            f>>=8;
        }
        return d;
    } else {
        unsigned seen=0;
        for(int i=0;i<32/width;i++) {
            seen|=1u<<(f&((1<<width)-1));
            f>>=width;
        }
        return __builtin_popcount(seen);
    }
}
} // namespace truth
