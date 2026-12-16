// R579, R592, R597. Standalone horizontal simulator. No diagonal compiler, tables of
// instructions or graph quotient. Each bit plane runs 32 input assignments.
#include "horizontal_check.hpp"
#include <map>
#include <unordered_set>

using namespace std;
using U=uint32_t;

int main(int argc,char **argv) {
    int capacity=argc>1?stoi(argv[1]):7;
    // Length -> (number of functions, seed weight).
    map<int,pair<int,int>> expect;
    if(capacity==7) expect[1500]={8064,245};
    else if(capacity==5) expect[730]={8064,119};
    else if(capacity==4) {
        expect[534]={3840,83};
        expect[616]={4224,96};
    } else throw invalid_argument("Use 4, 5 or 7");
    horizontal::Simulator<U,5> simulator;
    map<int,int> counts;
    string seed;
    unordered_set<U> masks;
    U answer;
    while(cin>>hex>>answer>>seed) {
        int L=int(seed.size());
        if(!expect.count(L) || !masks.insert(answer).second) throw logic_error("Bad template");
        ++counts[L];
        simulator.check(answer,seed,expect.at(L).second);
    }
    if(!cin.eof() || masks.size()!=8064) throw logic_error("Missing truth tables");
    for(auto &[L,data]:expect) {
        if(counts[L]!=data.first) throw logic_error("Wrong count");
        cout<<capacity<<" states, "<<counts[L]<<" functions, "<<32*counts[L]<<" rows, "
            <<L<<" half-ticks each, weight "<<data.second<<'\n';
    }
}
