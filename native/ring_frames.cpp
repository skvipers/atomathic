// R599, R603. Check all 16384 cyclic 6-input tables and larger witnesses.
#include "horizontal_check.hpp"
#include <map>
#include <unordered_set>
using namespace std;
using U=uint64_t;
int main() {
    horizontal::Simulator<U,6> simulator;
    map<int,int> counts;
    unordered_set<U> masks;
    string seed;
    U answer;
    int n;
    while(cin>>dec>>n>>hex>>answer>>seed) {
        int L=int(seed.size());
        if(n==6) {
            if(L!=1500 && L!=1740) throw logic_error("More than seven queries");
            if(!masks.insert(answer).second) throw logic_error("Duplicate truth table");
            for(int i=0;i<64;i++)
                if((answer>>i&1)!=(answer>>(((i<<1)&63)|(i>>5))&1))
                    throw logic_error("Rotation changed the answer");
        } else if(!((n==7 && L==7500) || (n==8 && L==15900)))
            throw logic_error("Unexpected large ring");
        simulator.check(answer,seed,40*((L-60)/240)+5);
        ++counts[L];
        if(!(masks.size()%2048) && n==6) cout<<"Verified "<<masks.size()<<" cyclic rules"<<endl;
    }
    if(!cin.eof() || counts[1500]!=4784 || counts[1740]!=11600 ||
       counts[7500]!=2 || counts[15900]!=4) throw logic_error("Incomplete cover");
    for(auto [L,n]:counts)
        cout<<L<<" half-ticks: "<<n*64<<" horizontal rows"<<endl;
}
