// R507. Width minima for pulse-to-pulse maps on all six residues.
// g++ -O3 -std=c++17 native/phase_lower.cpp -o build/phase_lower
#include "pulse_history.hpp"
#include <cstdint>
#include <iostream>
#include <unordered_map>
using namespace std;
using namespace histories;
using Six=array<int,6>;

struct Hash {
    size_t operator()(Six const &v) const {
        uint64_t h=0;
        for(int i:v) h=h*123456791+i;
        return h^(h>>27);
    }
};

vector<int> reduced;
int strip(int id) {
    if(id>=int(reduced.size())) reduced.resize(id+1024);
    if(!reduced[id]) {
        auto &h=nodes[id].h;
        auto j=h.find_first_not_of('0');
        // Cut only complete silent periods, separately for each input.
        reduced[id]=(j==string::npos||j<6)?id:identify(h.substr(j/6*6));
    }
    return reduced[id];
}

void canonical(Six &v) {
    // All conclusions below are invariant under rotating the six arguments.
    int best=0;
    for(int i=1;i<6;i++) for(int j=0;j<6;j++) {
        int a=v[(i+j)%6],b=v[(best+j)%6];
        if(a!=b) {
            if(a<b) best=i;
            break;
        }
    }
    rotate(v.begin(),v.begin()+best,v.end());
}

int rank_of(const Six &x) {
    int r=0;
    for(int j=0;j<6;j++)
        r+=(find(x.begin(),x.begin()+j,x[j])==x.begin()+j);
    return r;
}

void search(int threshold,int limit,bool normalize=true) {
    int silent=identify(zero);
    Six start{};
    for(int i=0;i<6;i++) start[i]=identify(string(i,'0')+'1'+string(5-i,'0')+zero);
    // Exact equality of all six temporal histories is used for merging.
    // Tile widths 1 and 4 require relaxation in increasing total width.
    unordered_map<Six,int,Hash> dist;
    vector<vector<Six>> queue(limit+1);
    auto push=[&](Six v,int width) {
        if(normalize) canonical(v);
        auto [it,ok]=dist.emplace(v,width);
        if(!ok && it->second<=width) return;
        it->second=width;
        queue[width].push_back(v);
    };
    push(start,0);
    uint64_t count=0;
    const int first[]={0,29,27,27,26,27};
    const int rotation[]={0,12,8,8,12,12};
    for(int n=0;n<=limit;n++) {
        for(auto &x:queue[n]) {
            if(dist.at(x)!=n) continue;
            count++;
            Six f;
            for(int j=0;j<6;j++) f[j]=nodes[x[j]].single;
            if(*min_element(f.begin(),f.end())>=0) {
                int rank=rank_of(f);
                if(rank<6) {
                    if(n<first[rank]) throw logic_error("Earlier irreversible map");
                } else {
                    bool cyclic=true;
                    for(int j=0;j<6;j++) {
                        if(f[j]!=(f[0]+j)%6) cyclic=false;
                        if((f[j]+3)%6!=f[(j+3)%6])
                            throw logic_error("Does not preserve opposite pairs");
                    }
                    if(n<29 && !cyclic) throw logic_error("Earlier nonrotation");
                    if(!normalize && n<rotation[f[0]]) throw logic_error("Earlier shift");
                }
            }
            for(int k=0;k<8;k++) {
                int target=n+int(tiles[k].size());
                if(target>limit) continue;
                Six y{};
                int j=0;
                for(;j<6;j++) {
                    y[j]=strip(step(x[j],k));
                    if(y[j]==silent) break;
                }
                // A free suffix cannot separate two identical normalized
                // histories, nor can it create a signal from silence.
                if(j==6 && rank_of(y)>=threshold) push(y,target);
            }
        }
        vector<Six>().swap(queue[n]);
    }
    cout<<"rank >= "<<threshold<<", width <= "<<limit<<", states "<<count<<endl;
}

int main() {
    search(6,11,false);  // exact rotation costs, no relabeling
    search(1,28);        // all ranks, including the first collapses
    search(6,30);        // up to width 30 every permutation respects i <-> i+3
}
