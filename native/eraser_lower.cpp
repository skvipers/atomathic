// R550. All shorter binary inputs fail on explicit finite examples.
// Run from the repository root, no solver. g++ -std=c++17 -O3 native/eraser_lower.cpp -o build/eraser_lower
#include "pulse_history.hpp"
#include <cstdint>
#include <fstream>
#include <iostream>

namespace {
using namespace std;
using histories::rule;
using histories::tiles;

int H[3][729], transfer[3][729];

void setup() {
    // Reconstruct H of R278 from scratch. A context is uniquely indexed
    // by the initial state c and the six inputs x. Costs use E on seven.
    ifstream in("data/certificates/run_weights.txt");
    int E[2187]={};
    for(int i=729;i<2187;i++) {
        char c;
        if(!(in>>c) || c<'0' || c>'4') throw runtime_error("Bad run weights");
        E[i]=c-'1';
    }
    bool changed=true;
    for(int round=0;changed;round++) {
        if(round>2187) throw logic_error("Infeasible local inequalities");
        changed=false;
        for(int c=0;c<3;c++) for(int x=0;x<2187;x++) {
            int y=0,d=c;
            int first=rule[3*c+x/729][1]-'0';
            for(int j=729;j;j/=3) {
                auto &z=rule[3*d+(x/j)%3];
                y=3*y+(z[0]-'0');
                d=z[1]-'0';
            }
            transfer[c][x/3]=y/3;
            int next=H[c][x/3]+E[y]-E[x];
            if(H[first][x%729]<next) {
                changed=true;
                H[first][x%729]=next;
            }
        }
    }
    int base=H[0][0];
    for(auto &row:H) for(int &v:row) v=base-v;  // B is minus the potential
}

int energy(const string &s) {
    int x=0,b=0;
    for(char c:s) {
        b+=H[c-'0'][x];
        x=transfer[c-'0'][x];
    }
    for(int j=0;j<7;j++) {
        b+=H[0][x];
        x=transfer[0][x];
    }
    return b;
}

bool free_word(const string &s) {
    const string t=s+"000";
    for(size_t i=0;i<s.size();) {
        if(t[i]!='2') { i++;continue; }
        if(find(tiles+2,tiles+8,t.substr(i,4))==tiles+8) return false;
        i+=4;
    }
    return true;
}

struct Tape {
    string s;
    int next[2]={-1,-1};
    int b=-1;
};
vector<Tape> tapes;
unordered_map<string,int> ids;
int store(const string &s) {
    auto [it,ok]=ids.emplace(s,int(tapes.size()));
    if(ok) tapes.push_back({s});
    return it->second;
}

int step(int t,int x) {
    if(tapes[t].next[x]!=-1) return tapes[t].next[x];
    auto s=tapes[t].s;
    int y=x;
    for(char &c:s) {
        auto &z=rule[3*(c-'0')+y];
        c=z[1];
        y=z[0]-'0';
    }
    if(y==2) s+='1'; // first vacuum column
    if(!s.empty() && s.front()=='0') s.erase(0,s.find_first_not_of('0'));
    if(!s.empty() && s.back()=='0') s.erase(s.find_last_not_of('0')+1);
    int id=store(s);
    tapes[t].next[x]=id;
    return id;
}

void exclude(int n,bool free_only) {
    ifstream in("data/certificates/erase_examples.txt");
    string w;
    vector<int> left;
    for(int k=0;k<(1<<n);k++) left.push_back(k);
    bool raw=false;
    int count=0;
    while(in>>w) {
        if(w=="free") continue;
        if(w=="raw") { raw=true;continue; }
        if(free_only==raw) continue;
        if(w.find_first_not_of("012")!=string::npos || w.find_first_not_of('0')==string::npos
                || (free_only && !free_word(w))) throw runtime_error("Bad witness");
        if(tapes.size()>400000) { tapes.clear();ids.clear(); }
        store("");
        int root=store(w),b=energy(w),keep=0;
        for(int word:left) {
            int t=root;
            for(int j=n-1;j>=0 && t;j--) t=step(t,(word>>j)&1);
            if(tapes[t].b<0) tapes[t].b=energy(tapes[t].s);
            if(tapes[t].b<b) left[keep++]=word;
        }
        left.resize(keep);
        count++;
    }
    if(free_only) {
        if(left.size()!=1 || left.front()!=0b11011011101011011)
            throw logic_error("Unexpected candidates on free trains");
    } else if(!left.empty()) throw logic_error("Unexpected candidates on arbitrary tapes");
    cout<<n<<" inputs bits, "<<count<<" witnesses, survivors "<<left.size()<<endl;
}
}

int main() {
    setup();
    exclude(17,true);
    exclude(22,false);
}
