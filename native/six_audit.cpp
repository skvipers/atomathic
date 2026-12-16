// R591. Independent verification of the six-input obstruction.
// g++ -std=c++17 -O3 -Wall -Wextra native/six_audit.cpp -o build/six_audit
// On CPUs with BMI2, add -mbmi2 -mpopcnt to accelerate bit extraction.
// No shared orbit enumeration or recursive search code with six_width.cpp.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <stdexcept>
#include <vector>
#if defined(__BMI2__)
#include <immintrin.h>
#endif

namespace {
using namespace std;
using Half=uint32_t;
using Table=uint64_t;
struct Square {
    Table mask=0;
    int x[4]={};
    int get(Table f) const {
#if defined(__BMI2__)
        return int(_pext_u64(f,mask));
#else
        return int((f>>x[0]&1)+2*(f>>x[1]&1)+4*(f>>x[2]&1)+8*(f>>x[3]&1));
#endif
    }
};
struct Image {
    Half map[4][256]={};
    explicit Image(const array<int,5> &p) {
        for(int i=0;i<32;i++) {
            int t=0;
            for(int j=0;j<5;j++) t|=((i>>p[j])&1)<<j;
            for(int b=0;b<256;b++) if(b>>(i%8)&1) map[i/8][b]|=Half(1)<<t;
        }
    }
    Half operator()(Half v) const {
        return map[0][v&255]|map[1][v>>8&255]|map[2][v>>16&255]|map[3][v>>24];
    }
};

struct Orbits {
    // Normalize ONLY the top 16 bits by a direct four-input enumeration.
    // Later mark duplicates by explicitly generating their full orbits.
    vector<int> row=vector<int>(65536,-1);
    vector<int> top;
    vector<Image> reorder;
    vector<vector<bool>> marked;
    Orbits() {
        array<int,5> p={0,1,2,3,4};
        do {reorder.emplace_back(p);} while(next_permutation(p.begin(),p.end()));
        vector<bool> seen(65536);
        for(int f=0;f<65536;f++) if(!seen[f]) {
            row[f]=int(top.size());
            top.push_back(f);
            marked.emplace_back(65536,false);
            do {
                for(int s=0;s<16;s++) {
                    int y=0;
                    for(int i=0;i<16;i++) if(f>>i&1) {
                        int t=s;
                        for(int j=0;j<4;j++) t^=((i>>p[j])&1)<<j;
                        y|=1<<t;
                    }
                    seen[y]=seen[65535^y]=true;
                }
            } while(next_permutation(p.begin(),p.begin()+4));
        }
        if(top.size()!=222) throw logic_error("Four-input catalogue failed");
    }
    bool take(Half f) {
        if(marked[row[f>>16]][f&65535]) return false;
        // A Gray path visits all 32 input negations for each permutation.
        static constexpr Half low[]={0x55555555u,0x33333333u,0x0f0f0f0fu,0x00ff00ffu,0x0000ffffu};
        for(auto &p:reorder) {
            Half w=p(f);
            for(unsigned k=1;k<=32;k++) {
                int a=row[w>>16],b=row[65535^(w>>16)];
                if(a>=0) marked[a][w&65535]=true;
                if(b>=0) marked[b][65535^(w&65535)]=true;
                if(k==32) break;
                int j=__builtin_ctz(k);
                Half m=low[j];
                w=((w&m)<<(1<<j))|((w&~m)>>(1<<j));
            }
        }
        return true;
    }
};

struct Final {int pair;Square rows;int need;};
struct Audit {
    int d,max_sum;
    vector<Square> sets[15];
    vector<Final> close[32];
    Half seen[15]={};
    long long nodes=0,eligible=0,checked=0;
    Audit(int q):d(16-q),max_sum(15*array<int,4>{0,3,6,10}[d]/12) {
        int p=0;
        for(int a=1;a<64;a*=2) for(int b=2*a;b<64;b*=2) {
            for(int x=0;x<64;x++) if(!(x&(a|b))) {
                Square s{0,{x,x+a,x+b,x+a+b}};
                for(int i:s.x) s.mask|=Table(1)<<i;
                sets[p].push_back(s);
            }
            // Assign the unknown upper half from bit 63 to bit 32.
            int finished=0;
            for(auto &s:sets[p]) finished+=s.x[3]<32;
            for(auto it=sets[p].rbegin();it!=sets[p].rend();++it) {
                if(it->x[3]<32) continue;
                int t=32;
                // The first unknown in sorted order closes this square.
                for(int x:it->x) if(x>=32) {t=x;break;}
                close[t-32].push_back({p,*it,++finished-d});
            }
            if(finished!=16) throw logic_error("Incomplete set of rows");
            ++p;
        }
    }
    bool dfs(Table f,int t) {
        ++nodes;
        if(t<0) {
            cout<<"Witness "<<hex<<f<<dec<<endl;
            return true;
        }
        const auto &changes=close[t];
        for(Table y:{f,f|(Table(1)<<(32+t))}) {
            Half prev[15];
            unsigned j=0;
            for(;j<changes.size();j++) {
                auto &e=changes[j];
                Half old=seen[e.pair];
                Half mask=old|(1u<<e.rows.get(y));
                if(__builtin_popcount(mask)<e.need) break;
                prev[j]=old;
                seen[e.pair]=mask;
            }
            if(j==changes.size() && dfs(y,t-1)) return true;
            while(j) {--j;seen[changes[j].pair]=prev[j];}
        }
        return false;
    }

    bool test(Half f,Orbits &orbits) {
        int sum=0;
        for(int p=0;p<15;p++) {
            int m=0,excess=0,freq[4]={};
            for(auto &s:sets[p]) {
                if(s.x[3]<32) m|=1<<s.get(f);
                else if(s.x[1]<32 && ++freq[s.get(f)]>4) ++excess;
            }
            if(excess>d) return false;
            if(m) {
                int misses=8-__builtin_popcount(m);
                if(misses>d) return false;
                sum+=misses;
                if(sum>max_sum) return false;
            }
            seen[p]=m;
        }
        ++eligible;
        if(!orbits.take(f)) return false;
        if(!(++checked%5000)) cerr<<"Checked "<<checked<<" nodes "<<nodes<<endl;
        return dfs(f,31);
    }
};
}
int main(int argc,char **argv) {
    int q=argc==1?14:atoi(argv[1]);
    if(q<13 || q>16) throw invalid_argument("Use 13, 14, 15 or 16");
    Orbits orbits;
    Audit proof(q);
    for(int a:orbits.top) for(Half b=0;b<65536;b++) {
        if(proof.test((Half(a)<<16)|b,orbits)) return 1;
    }
    cout<<"q "<<q<<" half tables "<<proof.eligible<<" orbits "<<proof.checked
        <<" prefixes "<<proof.nodes<<": no witness"<<endl;
    if((q==14&&proof.checked!=3209) || (q==13&&proof.checked!=110658))
        throw logic_error("Orbit count differs from the first verifier");
}
