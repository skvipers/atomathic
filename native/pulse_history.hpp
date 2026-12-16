// Exact column histories shared by the R507 and R509 searches.
#pragma once
#include <algorithm>
#include <array>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>

namespace histories {
using namespace std;

static const string rule[]={"00","10","01","01","02","22","22","00","10"};
static const string tiles[]={"0","1","2000","2100","2210","2020","2121","2202"};
static const string zero(6,'0');

struct History {
    string h;  // last six letters repeat forever, aligned to multiples of six
    int single;  // exact index if a single isolated 1, otherwise -1
    array<int,8> next{};
};
inline vector<History> nodes(1);  // index 0 reserved for an uncached transition
inline unordered_map<string,int> ids;
inline int identify(string h) {
    auto n=h.size();
    while(n>=12 && h.compare(n-12,6,h,n-6,6)==0) n-=6;
    h.resize(n);
    auto [p,ok]=ids.emplace(h,nodes.size());
    if(ok) {
        int at=-1;
        if(h.find('2')==string::npos && count(h.begin(),h.end(),'1')==1
           && h.compare(n-6,6,zero)==0) at=int(h.find('1'));
        nodes.push_back({h,at,{}});
    }
    return p->second;
}

// Verify the actual recurrence of each column instead of assuming period six.
// Failure to close aborts the entire proof.
inline int step(int id,int t) {
    if(nodes[id].next[t]) return nodes[id].next[t];
    string h=nodes[id].h;
    for(char c:tiles[t]) {
        string y;
        for(int i=0;;i+=6) {
            char before=c;
            int k=min(i,int(h.size())-6);
            for(int j=0;j<6;j++) {
                auto &r=rule[(c-'0')*3+h[k+j]-'0'];
                c=r[1]; y+=r[0];
            }
            if(k+6==int(h.size()) && before==c) break;
            if(i>int(h.size())+3*6) throw logic_error("Nonclosing history");
        }
        h.swap(y);
    }
    int out=identify(h);
    nodes[id].next[t]=out;
    return out;
}
}
