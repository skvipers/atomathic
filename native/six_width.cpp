// R590–591. g++ -std=c++17 -O3 -Wall -Wextra native/six_width.cpp -o build/six_width
// Run with 14 (short), 13 (full) or an optional range of half sums.
// Tests whether any table has at least q distinct rows for EVERY final
// pair. There are exactly 16 rows of length four for each of the 15 pairs.
#include "truth_orbits.hpp"
#include <cstdlib>

namespace {
using namespace truth;
struct Add {
    int pair,i,j; // t, t-i, t-j, t-i-j. j=0 for a pair crossing both halves.
};
int value(U w,int x,int i,int j) {
    return (w>>x&1)+2*(w>>(x+i)&1)+4*(w>>(x+j)&1)+8*(w>>(x+i+j)&1);
}
int rows(U w,int i,int j) {
    int m=0;
    for(int x=0;x<32;x++) if(!(x&(i|j))) m|=1<<value(w,x,i,j);
    return m;
}

// A permutation is only a change of search order. Close the most
// constrained squares early. Every possible second half is still visited
// unless it has already exceeded some pair's entire duplicate budget.
U orient(U w) {
    int weights[5][5]={};
    for(int i=0;i<5;i++) for(int j=i+1;j<5;j++) {
        int d=8-__builtin_popcount(rows(w,1<<i,1<<j));
        weights[i][j]=weights[j][i]=1<<(2*d);
    }
    Order best_order={},p={0,1,2,3,4};
    int high=-1;
    do {
        int total=0;
        for(int k=1;k<5;k++) for(int t=0;t<k;t++)
            total+=weights[p[k]][p[t]]*(k==1?10:k==2?9:k==3?8:1);
        if(total>high) {high=total;best_order=p;}
    } while(next_permutation(p.begin(),p.end()));
    U result=0;
    for(int u=0;u<32;u++) {
        int t=0;
        for(int k=0;k<5;k++) if(u>>k&1) t|=1<<best_order[k];
        if(w>>t&1) result|=1u<<u;
    }
    return result;
}

struct Search {
    int budget,lo,hi;
    long long visited=0,eligible=0,tried=0;
    int len[32]={};
    Add add[32][15];
    int seen[15]={},remaining[15]={},first[5][32]={};
    U lower=0;
    Search(int q,int a,int b):budget(16-q),lo(a),hi(b) {
        int n=0;
        for(int i=1;i<32;i*=2) for(int j=2*i;j<32;j*=2) {
            for(int t=0;t<32;t++) if((t&i)&&(t&j)) add[t][len[t]++]={n,i,j};
            ++n;
        }
        for(int i=1;i<32;i*=2) {
            for(int t=0;t<32;t++) if(t&i) add[t][len[t]++]={n,i,0};
            ++n;
        }
    }

    bool walk(U x,int t) {
        ++visited;
        if(t==32) {
            cout<<"Witness "<<hex<<setw(8)<<setfill('0')<<x<<setw(8)<<lower<<dec<<endl;
            return true;
        }
        int pos[15];
        for(int k=0;k<len[t];k++) {
            auto [q,i,j]=add[t][k];
            int a=((x>>(t-i))&1)*4;
            if(j) a+=((x>>(t-j))&1)*2+((x>>(t-i-j))&1);
            else a+=first[q-10][t];
            pos[k]=1<<a;
        }
        for(int e=0;e<2;e++) {
            int rep=0,b=0;
            for(;b<len[t];b++) {
                int q=add[t][b].pair,m=pos[b]<<(8*e);
                if(seen[q]&m) {
                    if(!remaining[q]) break;
                    --remaining[q];
                    rep|=1<<b;
                } else seen[q]|=m;
            }
            if(b==len[t] && walk(x|(U(e)<<t),t+1)) return true;
            for(int k=0;k<b;k++) {
                int q=add[t][k].pair;
                if(rep>>k&1) ++remaining[q];
                else seen[q]^=pos[k]<<(8*e);
            }
        }
        return false;
    }

    bool test(U f) {
        int sum=0;
        for(int i=1;i<32;i*=2) for(int j=2*i;j<32;j*=2) {
            int d=8-__builtin_popcount(rows(f,i,j));
            if(d>budget) return false;
            sum+=d;
        }
        if(sum<lo || sum>hi) return false;
        ++eligible;
        lower=orient(f);
        int n=0;
        for(int i=1;i<32;i*=2) for(int j=2*i;j<32;j*=2) {
            int m=rows(lower,i,j);
            seen[n]=m;
            remaining[n++]=budget-8+__builtin_popcount(m);
        }
        for(int i=1;i<32;i*=2) {
            int freq[4]={},excess=0;
            for(int t=0;t<32;t++) if(t&i) {
                int id=(lower>>(t-i)&1)+2*(lower>>t&1);
                first[n-10][t]=id;
                // The two known low bits allow at most four distinct
                // completions. All surplus rows must repeat a pattern.
                if(++freq[id]>4) ++excess;
            }
            if(excess>budget) return false;
            seen[n]=0;
            remaining[n++]=budget;
        }
        ++tried;
        if(!(tried%5000)) cerr<<"Halves "<<tried<<" nodes "<<visited<<endl;
        return walk(0,0);
    }
};
}

int main(int argc,char **argv) {
    int q=argc>=2?atoi(argv[1]):14;
    if(q<13 || q>16) throw invalid_argument("Use 13, 14, 15 or 16");
    // Contributions per pair to all 12 half sums are bounded by 0,3,6,10.
    // Deficit 3 can come from four equal rows on a two-dimensional face.
    int bound=15*array<int,4>{0,3,6,10}[16-q]/12;
    int lo=argc>=3?atoi(argv[2]):0,hi=argc>=4?atoi(argv[3]):bound;
    if(lo<0 || lo>hi || hi>bound) throw invalid_argument("Bad half-sum range");
    group();
    Search s(q,lo,hi);
    long long covered=0,classes=0;
    for(U a=0;a<65536;a++) if(action[a][best[a][0]]==a)
        for(U b=0;b<65536;b++) {
            U f=(a<<16)|b;
            int n=orbit(f);
            if(!n) continue;
            covered+=n;
            ++classes;
            if(s.test(f)) return 0;
        }
    if(covered!=(1LL<<32) || classes!=616126) throw logic_error("Incomplete orbit cover");
    cout<<"q "<<q<<" half sums "<<lo<<".."<<hi<<" eligible "<<s.eligible
        <<" searched "<<s.tried<<" nodes "<<s.visited<<'\n';
    cout<<(lo==0 && hi==bound?"No witness":"No witness in this range")<<endl;
}
