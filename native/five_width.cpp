// R577–582, R592. g++ -std=c++17 -O3 native/five_width.cpp -o build/five_width
// Complete classification of five-input truth tables. For a table of
// single-read width >4, also decide whether one repeated query suffices
// at width four. A separate construction proves width five always works.
#include "truth_orbits.hpp"

namespace {
using namespace truth;
vector<array<int,4>> injections[5][5];

void partial_matchings() {
    for(int i=1;i<=4;i++) for(int j=1;j<=4;j++) {
        array<int,4> x{-1,-1,-1,-1};
        set<array<int,4>> choices;
        for(auto perm:pairings) {
            for(int a=0;a<j;a++) x[a]=perm[a]<i?perm[a]:-1;
            choices.insert(x);
        }
        injections[i][j].assign(choices.begin(),choices.end());
    }
}

int once(U f) {
    if(!f) return 1; // constant 1 is in the orbit of 0
    int ans=8;
    for(auto &p:orders) {
        U w=p(f);
        int d=distinct<4>(w);
        if(d>=ans) continue;
        ans=min(ans,max({d,distinct<8>(w),distinct<2>(w),2}));
        if(ans==2) break;
    }
    return ans;
}

// A simple sufficient construction. Read a,b,z,c,d,z. For each value
// of z use a bijection from (a,b) to four states. After c, the remaining
// task is a pair of one-bit functions. Their number must be <=5.
int paired(U f) {
    int bound=8;
    for(auto &p:orders) {
        U w=p(f); // bits of the assignment in order z,a,b,c,d
        for(auto &perm:pairings) {
            unsigned seen=0;
            for(int j=0;j<4;j++) for(int x=0;x<2;x++) {
                int u=(w>>(4*j+2*x))&3,v=(w>>(16+4*perm[j]+2*x))&3;
                seen|=1u<<(4*u+v);
            }
            bound=min(bound,__builtin_popcount(seen));
            if(bound<=4) return 4;
        }
    }
    return bound;
}

// Exact width-four test when the single-read width exceeds four.
// The two copies of z must straddle the fourth query. Otherwise the
// eight assignments of some three variables need >4 distinct states.
// Equal residual rows on one side of z may use one state. Enumerate
// all partial matchings of the two sets of rows into four states.
bool four(U f) {
    for(auto &p:orders) {
        U w=p(f);
        int seen[2]={},out[2]={},n[2]={},a[2][4]{};
        for(int z=0;z<2;z++) for(int i=0;i<4;i++) {
            int u=(w>>(z*16+i*4))&15;
            if((seen[z]>>u)&1) continue;
            a[z][n[z]++]=u;
            seen[z]|=1<<u;
            out[z]|=1<<(u&3);
            out[z]|=1<<(u>>2);
        }
        for(auto m:injections[n[0]][n[1]]) {
            int pairs=0,u=out[0],v=out[1];
            for(int j=0;j<n[1];j++) if(m[j]>=0) {
                int x=a[0][m[j]],y=a[1][j];
                pairs|=(1<<(4*(x&3)+(y&3)))|(1<<(4*(x>>2)+(y>>2)));
                u&=~((1<<(x&3))|(1<<(x>>2)));
                v&=~((1<<(y&3))|(1<<(y>>2)));
            }
            // Unpaired rows require only one coordinate of a pair.
            // Match unused coordinates arbitrarily across the two sides.
            int extra=max(__builtin_popcount(u),__builtin_popcount(v));
            if(__builtin_popcount(pairs)+extra<=4) return true;
        }
    }
    return false;
}

// After a,b, the position represents the pair (a,b). Upon reading z
// and c choose different bijections depending on their values. Each
// (state,d) now specifies a truth table on (c,z). If there are <=4
// distinct such tables, store their index, then look up c and z.
bool twice(U f) {
    for(auto &p:orders) {
        U w=p(f); // z,c,a,b,d
        for(auto &v:pairings) {
            unsigned codes[2][4][2];
            for(int c=0;c<2;c++) for(int i=0;i<4;i++) for(int u=0;u<2;u++) {
                codes[c][i][u]=((w>>(8*c+2*i+u))&1)+2*((w>>(16+8*c+2*v[i]+u))&1);
            }
            for(auto &q:pairings) {
                unsigned seen=0;
                for(int i=0;i<4;i++) for(int u=0;u<2;u++)
                    seen|=1u<<(codes[0][i][u]+4*codes[1][q[i]][u]);
                if(__builtin_popcount(seen)<=4) return true;
            }
        }
    }
    return false;
}

}

int main() {
    group();
    partial_matchings();
    int hard=0;
    long long total=0,counts=0,hist[9]={},need_five[9]={};
    int classes[9]={};
    for(U a=0;a<65536;a++) if(action[a][best[a][0]]==a) {
        for(U b=0;b<65536;b++) {
            U f=(a<<16)|b;
            int t=orbit(f);
            if(!t) continue;
            int d=once(f);
            total+=t;counts++;hist[d]+=t;classes[d]++;
            if(d<=4) continue;
            int bound=paired(f);
            if(bound>5) throw logic_error("Six-step width-five construction failed");
            bool ok=bound==4 || four(f);
            if(!ok) {
                if(!twice(f)) throw logic_error("Seven-step width-four construction failed");
                ++hard;
                need_five[d]+=t;
            }
            if(d==8) cout<<hex<<setw(8)<<setfill('0')<<f<<dec<<" orbit "<<t
                         <<", four states with a repeated bit: "<<ok<<'\n';
        }
    }
    cout<<"Total "<<total<<" classes "<<counts<<'\n';
    if(total!=(1LL<<32) || counts!=616126) throw logic_error("Incomplete orbit cover");
    for(int k=1;k<=8;k++) {
        cout<<k<<" ways "<<hist[k]<<" classes "<<classes[k];
        if(k>4) cout<<" require five even with one repetition "<<need_five[k];
        cout<<'\n';
    }
    cout<<"Classes requiring seven queries at width four: "<<hard<<'\n';
    if(hard!=137 || hist[8]!=8064 || need_five[5]+need_five[6]+need_five[7]+need_five[8]!=670848)
        throw logic_error("Unexpected totals");
}
