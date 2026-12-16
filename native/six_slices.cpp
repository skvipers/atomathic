// R601. g++ -std=c++17 -O3 -Wall -Wextra native/six_slices.cpp -o build/six_slices
// For some z and some pair (d,e), BOTH restrictions z=0 and z=1
// have fewer than eight different rows on the SAME final pair.
// This is a necessary cut test, not a simultaneous program compiler.
#include "truth_orbits.hpp"

namespace {
using namespace truth;
struct Add {int pair,i,j;};
struct Search {
    int len[32]={};
    Add seq[32][15];
    int low_bits[15][32]={};
    int pos[64]={};
    int forced[15]={},seen[15][16]={};
    long long nodes=0,eligible=0;

    Search() {
        int p=0;
        for(int i=1;i<64;i*=2) for(int j=2*i;j<64;j*=2) {
            for(int x=32;x<64;x++) if((x&i)&&(x&j))
                seq[x-32][len[x-32]++]={p,i,j};
            ++p;
        }
        // Two six-bit fields. Bit k indicates that some row with
        // the given value has bit k set, respectively clear.
        for(int x=0;x<64;x++) pos[x]=x|((63-x)<<6);
    }
    bool step(int p,int r,int x) {
        // If another occurrence of row r has the same kth coordinate,
        // this restriction is known to have at most seven distinct rows.
        int v=forced[p]|(seen[p][r]&pos[x]);
        // Both signs of one coordinate give the required common pair.
        // The two coordinates in p are constant for every row index.
        if(v&(v>>6)) return false;
        forced[p]=v;
        seen[p][r]|=pos[x];
        return true;
    }
    bool walk(U w,int k) {
        ++nodes;
        if(k==32) return true;
        int m[15],saved[15],old[15];
        for(int j=0;j<len[k];j++) {
            auto [p,a,b]=seq[k][j];
            saved[j]=forced[p];
            m[j]=((w>>(k-a)&1)<<2)+(b==32?low_bits[p][k]:
                       2*(w>>(k-b)&1)+(w>>(k-a-b)&1));
        }
        for(int t=0;t<=8;t+=8) {
            int u=0;
            for(;u<len[k];u++) {
                int p=seq[k][u].pair;
                old[u]=seen[p][m[u]+t];
                if(!step(p,m[u]+t,k+32)) break;
            }
            if(u==len[k] && walk(w|(U(t>>3)<<k),k+1)) return true;
            for(int j=0;j<u;j++) {
                int p=seq[k][j].pair;
                forced[p]=saved[j];
                seen[p][m[j]+t]=old[j];
            }
        }
        return false;
    }
    bool test(U f) {
        for(int p=0;p<15;p++) {
            forced[p]=0;
            fill(begin(seen[p]),end(seen[p]),0);
        }
        int p=0,perfect=0;
        for(int i=1;i<64;i*=2) for(int j=2*i;j<64;j*=2) {
            if(j==32) {
                for(int x=0;x<32;x++) if(x&i)
                    low_bits[p][x]=(f>>(x-i)&1)+2*(f>>x&1);
            } else {
                unsigned mask=0;
                for(int x=0;x<32;x++) if((x&i)&&(x&j)) {
                    int r=(f>>(x-i-j)&1)+2*(f>>(x-j)&1)+4*(f>>(x-i)&1)+8*(f>>x&1);
                    if(!step(p,r,x)) return false;
                    mask|=1u<<r;
                }
                perfect+=(__builtin_popcount(mask)==8);
            }
            ++p;
        }
        // A counterexample must have a perfect half for each of the ten
        // pairs avoiding the last variable. Swap the halves if necessary.
        if(perfect<5) return false;
        ++eligible;
        return walk(0,0);
    }
};
}

int main() {
    group();
    Search s;
    long long covered=0;
    for(U a=0;a<65536;a++) if(action[a][best[a][0]]==a)
        for(U b=0;b<65536;b++) {
            U f=(a<<16)|b;
            int n=orbit(f);
            if(!n) continue;
            covered+=n;
            if(s.test(f)) throw logic_error("Both halves avoid the required cut");
        }
    cout<<"Eligible halves "<<s.eligible<<" nodes "<<s.nodes<<'\n';
    if(covered!=(1LL<<32) || s.eligible!=3620 || s.nodes!=110481519)
        throw logic_error("Incomplete cover");
}
