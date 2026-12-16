// Exact normalized open states for the R566, R567 and R573 certificates.
#pragma once
#include "pulse_history.hpp"
#include <utility>

namespace silent {
using namespace std;
using histories::rule;
using histories::tiles;
using Seven = array<int,7>;

struct Tape {
    string s;
    int next[2] = {-1,-1};
};

struct Graph {
    vector<Tape> tapes;
    unordered_map<string,int> ids;
    Seven start;
    Graph() {
        put("");
        for(int i=0;i<7;i++) start[i]=put(tiles[i+1]);
    }
    // A blank on the input side passes a binary letter without changing.
    // On the far side the vacuum is infinite. Removing both margins is exact.
    int put(string s) {
        size_t a=s.find_first_not_of('0');
        if(a==string::npos) s.clear();
        else s=s.substr(a,s.find_last_not_of('0')-a+1);
        auto [p,ok]=ids.emplace(s,int(tapes.size()));
        if(ok) tapes.push_back({s});
        return p->second;
    }
    int step(int v,int x) {
        if(tapes[v].next[x]!=-1) return tapes[v].next[x];
        string s=tapes[v].s;
        int y=x;
        for(char &c:s) {
            auto &z=rule[3*(c-'0')+y];
            c=z[1];y=z[0]-'0';
        }
        if(y==2) {s+='1';y=0;}
        int u=put(s); // put may reallocate tapes
        return tapes[v].next[x]=u*2+y;
    }
};
}
