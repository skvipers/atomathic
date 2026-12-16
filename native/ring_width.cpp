// R599. Verify the 16/32-state ceiling on symmetric rings of sizes 7 and 8.
// g++ -O3 -std=c++17 -Wall -Wextra native/ring_width.cpp -o build/ring_width
// Bit x of the truth table is the answer at x. This is a separate
// enumerator from ring_width.py, which directly checks example tables.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <vector>

namespace {
using namespace std;
using U=uint32_t;
struct Entry {
    uint8_t rows[7][32]={};
    U anf=0;
    int weight=0;
};

template<int N> struct Ring {
    static constexpr int limit=1<<N;
    bool mirror;
    int index[limit]={},pair_index[limit]={},rep[limit]={};
    int vars=0;
    vector<int> pairs,triples;
    vector<array<int,3>> adjacent;

    int image(int x) const {
        int y=x;
        for(int k=0;k<N;k++) {
            y=min(y,x);
            if(mirror) {
                int z=0;
                for(int i=0;i<N;i++) z|=(x>>i&1)<<(N-1-i);
                y=min(y,z);
            }
            x=((x<<1)&(limit-1))+(x>>(N-1));
        }
        return y;
    }

    Ring(bool reflect):mirror(reflect) {
        for(int x=0;x<limit;x++) {
            int r=image(x);
            if(x==r) {
                index[x]=vars;
                rep[vars++]=x;
                if(__builtin_popcount(x)==3) triples.push_back(x);
                if(__builtin_popcount(x)==2) {
                    pair_index[x]=int(pairs.size());
                    pairs.push_back(x);
                }
            } else {
                index[x]=index[r];
                pair_index[x]=pair_index[r];
            }
        }
        if(vars>30 || triples.size()>7) throw logic_error("Larger tables required");
        for(int t:triples) {
            array<int,3> ends{};
            int a=0;
            for(int j=t;j;j&=j-1) ends[a++]=pair_index[t^(j&-j)];
            adjacent.push_back(ends);
        }
    }

    Entry entry(U w) const {
        Entry e;
        int a[limit]={};
        for(int x=0;x<limit;x++) {
            a[x]=(w>>index[x])&1;
            e.weight+=a[x];
        }
        for(unsigned t=0;t<triples.size();t++) {
            int u=0;
            for(int x=0;x<limit;x++) if(!(x&triples[t])) {
                int k=0,q=0;
                for(int y=0;y<limit;y++) if(!(y&~triples[t])) q|=a[x|y]<<k++;
                e.rows[t][u++]=uint8_t(q);
            }
        }
        // Coefficients in the algebraic normal form, one per orbit.
        for(int i=1;i<limit;i*=2) for(int x=0;x<limit;x++) if(x&i) a[x]^=a[x-i];
        for(int i=0;i<vars;i++) e.anf|=U(a[rep[i]])<<i;
        return e;
    }

    bool full_pair(U w,int pair) const {
        unsigned seen=0;
        for(int x=0;x<limit;x++) if(!(x&pair)) {
            int k=0,q=0;
            for(int y=0;y<limit;y++) if(!(y&~pair)) q|=((w>>index[x|y])&1)<<k++;
            seen|=1u<<q;
        }
        return seen==65535;
    }

    // Return 2 if all triple cuts alone reach the bound. At N=7 an
    // order can also be forced to width 16 by its last pair (return 1).
    int check(const Entry &a,const Entry &b,U w) const {
        int all=2;
        for(unsigned i=0;i<triples.size();i++) {
            uint64_t seen[4]={};
            for(int k=0;k<limit/8;k++) {
                int z=a.rows[i][k]^b.rows[i][k];
                auto &s=seen[z>>6];
                uint64_t t=uint64_t(1)<<(z&63);
                if(s&t) {
                    if constexpr(N==8) return 0;
                    for(int j:adjacent[i]) if(!full_pair(w,pairs[j])) return 0;
                    all=1;
                    break;
                }
                s|=t;
            }
        }
        return all;
    }

    void run() {
        int d=min(13,vars/2);
        // Fix f(0)=0 by complementation. Two lookups and XOR form
        // every row, since the low and high sets of orbits are disjoint.
        vector<Entry> L,H;
        for(U x=0;x<(1u<<d);x++) L.push_back(entry(2*x));
        for(U x=0;x<(1u<<(vars-1-d));x++) H.push_back(entry((2*x)<<d));
        int terms=99,min_degree=99,total=0,all=0,balanced=0;
        array<int,N+1> degrees{};
        for(U i=0;i<H.size();i++) for(U j=0;j<L.size();j++) {
            int test=check(H[i],L[j],(i<<(d+1))+(j<<1));
            if(!test) continue;
            total+=2;
            if(test==2) all+=2;
            if(H[i].weight+L[j].weight==limit/2) balanced+=2;
            U z=H[i].anf^L[j].anf;
            int deg=0;
            for(int k=0;k<vars;k++) if(z>>k&1) deg=max(deg,__builtin_popcount(rep[k]));
            degrees[deg]+=2;
            min_degree=min(min_degree,deg);
            terms=min(terms,__builtin_popcount(z));
        }
        cout<<"n "<<N<<" mirror "<<mirror<<" orbits "<<vars<<" width "<<limit/8
            <<" total "<<total<<" all triples "<<all<<" balanced "<<balanced
            <<" min degree "<<min_degree<<" min nonconstant terms by orbit "<<terms
            <<" counts by degree";
        for(int x:degrees) cout<<" "<<x;
        cout<<endl;
        if constexpr(N==8) {
            if(total!=2200 || all!=total || balanced!=56 || min_degree!=5 || terms!=8)
                throw logic_error("Unexpected octagon totals");
        }
    }
};
}
int main() {
    Ring<7>(false).run();
    Ring<7>(true).run();
    Ring<8>(true).run();
}
