// R566 and R573. g++ -O3 -std=c++17 native/clean_lower.cpp -o build/clean_lower
// Exhaust all binary histories of length <=31, counting distinct permutations
// separately at each length and weight. The incoming marker must vanish
// before the fresh section, even with arbitrarily long blank distances.
#include "clean_search.hpp"
#include <iostream>
#include <map>
#include <set>
#include <tuple>

namespace {
using namespace silent;
using Perm = array<unsigned char,7>;
struct Search {
    Graph graph;
    map<pair<int,int>,set<Perm>> functions;
    long long visits=0;
    void walk(Seven a,Seven z,int t,int w) {
        ++visits;
        if(!a[0] && z[0]>=1 && z[0]<=7) {
            Perm f{};
            bool ok=true;
            for(int i=0;i<7;i++) {
                if(a[i] || z[i]<1 || z[i]>7) {ok=false;break;}
                f[i]=z[i]-1;
            }
            if(ok) functions[{t,w}].insert(f);
        }
        if(t>=31) return;
        for(int c=0;c<=1;c++) {
            Seven x,y;
            bool ok=true;
            for(int i=0;i<7 && ok;i++) {
                int p=graph.step(a[i],c), q=graph.step(z[i],p&1);
                // Emitted bits cannot be taken back. Two empty pieces
                // can never become a surviving marker. Equal normalized
                // pairs cannot later give different output labels.
                x[i]=p>>1;y[i]=q>>1;
                if((q&1) || (!x[i]&&!y[i])) {ok=false;break;}
                for(int j=0;j<i;j++)
                    if(x[i]==x[j] && y[i]==y[j]) {ok=false;break;}
            }
            if(ok) walk(x,y,t+1,w+c);
        }
    }
    void run(const string &tile,int power,int bound,int expected) {
        Seven fresh;
        fresh.fill(graph.put(tile));
        walk(graph.start,fresh,0,0);
        if(power==3) {
            size_t largest=0;
            for(auto &entry:functions) largest=max(largest,entry.second.size());
            if(largest!=54) throw logic_error("Unexpected two-factor bound");
            cout<<tile<<" through 31, at most "<<largest*largest
                <<" permutations in two factors\n";
        }
        int most=0;
        for(auto &[key,P]:functions) {
            auto [len,cost]=key;
            if(len>bound) continue;
            // Each factor of a product giving a permutation must itself
            // be a permutation. A cardinality test suffices for small sets.
            size_t choices=P.size()*P.size()*(power==3?P.size():1);
            if(choices<5040) {most=max(most,int(choices));continue;}
            set<Perm> layer{Perm{0,1,2,3,4,5,6}};
            for(int d=0;d<power;d++) {
                set<Perm> next;
                for(auto &x:layer) for(auto &y:P) {
                    Perm z{};
                    for(int i=0;i<7;i++) z[i]=y[x[i]];
                    next.insert(z);
                }
                layer.swap(next);
            }
            most=max(most,int(layer.size()));
            cout<<tile<<" length "<<len<<" weight "<<cost<<" permutations "
                <<P.size()<<" power "<<power<<" covers "<<layer.size()<<'\n';
        }
        if(most!=expected || most>=5040) throw logic_error("Unexpected coverage");
        cout<<tile<<" through "<<bound<<", upper bound "<<most
            <<" of 5040. Prefixes "<<visits<<'\n';
    }
};
}
int main() {
    Search().run("11000111",3,30,5034);
    Search().run("111111",2,31,5019);
}
