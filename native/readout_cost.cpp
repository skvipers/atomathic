// R575. Exclude fewer varying output positions for every binary query.
// g++ -O3 -std=c++17 native/readout_cost.cpp -o build/readout_cost
#include "clean_search.hpp"
#include <iostream>

namespace {
using namespace silent;
struct Hash {
    size_t operator()(const Seven &a) const {
        size_t v=0xeed9;
        for(unsigned q:a) {v=(v*862189)^q;v^=(v>>24);}
        return v;
    }
};

// The low bit terminates a class of still indistinguishable labels. Its
// members are normalized tape IDs, sorted within the class. Different
// classes may contain the same tape. In a single class this is fatal.
struct Proof {
    Graph graph;
    unordered_map<Seven,int,Hash> seen[7];
    long long nodes=0;
    bool clean;
    void walk(Seven p,int samples,int remaining) {
        bool done=true;
        for(int x:p) if(!(x&1)||(clean && x>1)) {done=false;break;}
        if(done) throw logic_error("A shorter-support record exists");

        // For each vertex, certify all extensions at its largest reachable
        // budget. The search must close; there is no cutoff on query time.
        auto [it,inserted]=seen[samples].emplace(p,remaining);
        if(!inserted) {
            if(it->second>=remaining) return;
            it->second=remaining;
        }
        ++nodes;
        for(int c=0;c<=1;c++) {
            Seven b;
            int outputs=0;
            for(int i=0;i<7;i++) {
                b[i]=graph.step(p[i]>>1,c);
                outputs|=1<<(b[i]&1);
            }
            int q=remaining-(outputs==3);
            if(q<0) continue;
            for(int pick=0;pick<=int(samples>0 && outputs==3);pick++) {
                int cap=1<<min(q,samples-pick);
                Seven y{};
                int a=0,offset=0;
                bool ok=true,split=false;
                for(int i=0;i<7 && ok;i++) if(p[i]&1) {
                    int old=offset;
                    for(int bit=0;bit<=pick;bit++) {
                        int start=offset;
                        for(int j=a;j<=i;j++) if(!pick || (b[j]&1)==bit) {
                            int val=b[j]&~1;
                            if(offset-start>=cap ||
                               find(y.begin()+start,y.begin()+offset,val)!=y.begin()+offset) {
                                ok=false;break;
                            }
                            y[offset++]=val;
                        }
                        if(!ok) break;
                        if(offset!=start) {
                            if(start>old) split=true;
                            sort(y.begin()+start,y.begin()+offset);
                            y[offset-1]++;
                        }
                    }
                    a=i+1;
                }
                if(!ok || (pick && !split)) continue;
                if(offset!=7) throw logic_error("Lost a label");
                walk(y,samples-pick,q);
            }
        }
    }
    void run(int n,int width,bool clear) {
        clean=clear;
        Seven root=graph.start;
        for(int &x:root) x*=2;
        root[6]++;
        walk(root,n,width-1);
        cout<<n<<" samples, clean "<<clear<<": at least "<<width
            <<" varying positions. Expansions "<<nodes<<'\n';
    }
};
}
int main() {
    // At most six useful binary observations are needed to separate
    // seven labels: each retained observation splits at least one class.
    // The bound for six therefore also applies to reading every position.
    Proof().run(6,6,false);
    Proof().run(4,8,false);
    Proof().run(4,10,true);
    Proof().run(3,15,false);
    Proof().run(3,17,true);
}
