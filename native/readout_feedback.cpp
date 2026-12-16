// R574. Even arbitrary feedback cannot yield a faster answer.
// g++ -O3 -std=c++17 native/readout_feedback.cpp -o build/readout_feedback
#include "clean_search.hpp"
#include <iostream>

namespace {
using namespace silent;
struct Group {
    Seven v{};
    int n=0;
    bool push(int x) {
        for(int j=0;j<n;j++) if(v[j]==x) return false;
        v[n++]=x;
        return true;
    }
};

struct Solve {
    Graph graph;
    bool clean;
    long long visits=0;
    bool possible(Group g,int depth,int k) {
        ++visits;
        if(g.n==1 && (!clean || !g.v[0])) return true;
        if(!depth) return false;
        for(int x=0;x<=1;x++) {
            Group all,split[2];
            bool ok=true,merge=false;
            for(int i=0;i<g.n;i++) {
                auto u=graph.step(g.v[i],x);
                if(!split[u&1].push(u>>1)) {ok=false;break;}
                if(!all.push(u>>1)) merge=true;
            }
            if(!ok) continue;
            // Taking a sample allows independent future inputs and
            // measurement times on each of the two branches.
            if(k && split[0].n && split[1].n &&
               max(split[0].n,split[1].n)<=(1<<(k-1)) &&
               possible(split[0],depth-1,k-1) && possible(split[1],depth-1,k-1))
                return true;
            if(!merge && possible(all,depth-1,k)) return true;
        }
        return false;
    }
    void verify(int k,int limit,bool erase) {
        clean=erase;
        if(possible({graph.start,7},limit-1,k)) throw logic_error("Faster adaptive read");
        cout<<k<<" samples, clean "<<clean<<": at least "<<limit
            <<" steps. Prefixes "<<visits<<'\n';
    }
};

// Special case: 4 samples, fixed inputs, adaptive times, full cleanup.
// Padding by zeros preserves any earlier solution through step 22.
struct Fixed {
    Graph graph;
    int col[22];
    bool decode(int mask,int t,int rem) {
        if(!(mask&(mask-1))) return true;
        if(!rem) return false;
        for(int j=t;j<22;j++) {
            int m=mask&col[j];
            if(m && m!=mask && decode(m,j+1,rem-1) && decode(mask^m,j+1,rem-1))
                return true;
        }
        return false;
    }
    void run(Seven v,int t) {
        if(t==22) {
            if(all_of(v.begin(),v.end(),[](int a){return a==0;}) && decode(127,0,4))
                throw logic_error("Earlier fixed stream");
            return;
        }
        for(int c=0;c<2;c++) {
            Seven b;
            int m=0;
            for(int i=0;i<7;i++) {
                auto z=graph.step(v[i],c);
                m|=(z&1)<<i;
                b[i]=z>>1;
            }
            col[t]=m;
            run(b,t+1);
        }
    }
};
}
int main() {
    Solve().verify(6,8,false); Solve().verify(6,9,true);
    Solve().verify(5,15,false);Solve().verify(5,16,true);
    Solve().verify(4,21,false);Solve().verify(4,22,true);
    Solve().verify(3,51,false);Solve().verify(3,54,true);
    Fixed check;
    check.run(check.graph.start,0);
    cout<<"4 samples, fixed inputs, clean: at least 23 steps\n";
}
