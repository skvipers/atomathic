// R509. Exact width lower bounds in the class defined in PULSE_ADDER.md.
// g++ -O3 -std=c++17 native/pulse_search.cpp -o build/pulse_search
#include <algorithm>
#include <array>
#include <bitset>
#include <cstdint>
#include <iostream>
#include <map>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>
using namespace std;

#include "pulse_history.hpp"
using namespace histories;

using Cases=array<vector<string>,3>;
map<int,Cases> words;
int silent, gap, width;
uint64_t visits;
string word;
void visit(int x,int y,int n) {
    ++visits;
    int a=nodes[x].single,b=nodes[y].single;
    if(a>=6 && b>=a && a/6==b/6 && (a%6==0||a%6==gap) && (b%6==0||b%6==gap)) {
        int kind=(a%6+b%6)/gap;
        words[a/6*6][kind].push_back(string(width-n,'0')+word);
    }
    if(n==width) return;
    // A leading zero transmits every binary history unchanged. Restore those
    // positions when recording a candidate, including possible cuts in them.
    for(int t=(n==0);t<(n+4<=width ? 8:2);t++) {
        int u=step(x,t);
        if(u==silent) continue;  // a free suffix emits nothing on silence
        int v=step(y,t);
        if(v==silent) continue;
        word+=tiles[t];
        visit(u,v,int(word.size()));
        word.resize(n);
    }
}

using Mask=bitset<6*24>;
static char update(string &s,char c) {
    for(char &v:s) {
        auto &r=rule[(v-'0')*3+c-'0'];
        v=r[1]; c=r[0];
    }
    return c;
}

Mask taps(const string &word,int kind) {
    Mask result;
    result.set();
    for(int i=0;i<2;i++) {
        string w=word;
        // Final outputs were tested as infinite histories. Here we also
        // close the entire residual word, or fail explicitly.
        for(int t=0;t<6*(2*width+2);t++) update(w,t==gap*i?'1':'0');
        auto saved=w;
        for(int r=0;r<6;r++) {
            for(int j=0;j<width;j++) {
                if(w[j]!=char('0'+((i+kind)&1))) result.reset(r*24+j);
            }
            if(update(w,'0')!='0') throw logic_error("Late output");
        }
        if(w!=saved) throw logic_error("Unsettled residue");
    }
    for(int j=0;j<6*24;j++) if(j%24>=width) result.reset(j);
    return result;
}

int independent(const Cases &w) {
    // At a split, a0 b0 must be of kind 0, a0 b1 and a1 b0 of kind 1,
    // a1 b1 of kind 2. Use exact strings as keys in both directions.
    unordered_set<string> high(w[2].begin(),w[2].end());
    int hits=0;
    for(int k=1;k<width;k++) {
        unordered_map<string,vector<string>> left,right;
        for(auto &s:w[1]) {
            auto a=s.substr(0,k),b=s.substr(k);
            left[a].push_back(b);
            right[b].push_back(a);
        }
        for(auto &s:w[0]) {
            auto a=s.substr(0,k),b=s.substr(k);
            auto it=left.find(a),jt=right.find(b);
            if(it==left.end() || jt==right.end()) continue;
            for(auto &c:jt->second) for(auto &d:it->second) {
                if(!high.count(c+d)) continue;
                auto m=taps(s,0)&taps(a+d,1)&taps(c+b,1)&taps(c+d,2);
                if(m.any()) {
                    cout<<"split "<<k<<" "<<a<<" "<<c<<" "<<b<<" "<<d<<" "<<m.count()<<"\n";
                    ++hits;
                }
            }
        }
    }
    return hits;
}

int check(int n,bool split) {
    width=n;
    int found=0;
    for(gap=1;gap<=5;gap++) {
        words.clear(); visits=0;
        visit(identify("100000"+zero),identify(string(gap,'0')+'1'+string(5-gap,'0')+zero),0);
        int good=0;
        for(auto &[delay,row]:words) {
            if(row[0].empty() || row[1].empty() || row[2].empty()) continue;
            if(split) good+=independent(row);
            else {
                Mask all;
                all.set();
                for(int k=0;k<3;k++) {
                    Mask one;
                    for(auto &s:row[k]) one|=taps(s,k);
                    all&=one;
                }
                good+=int(all.count());
            }
        }
        cout<<width<<" "<<gap<<" "<<visits<<" "<<good<<endl;
        found+=good;
    }
    return found;
}

int main() {
    silent=identify(zero);
    if(check(13,false)!=0 || check(14,false)!=4 ||
       check(22,true)!=0 || check(23,true)!=2) throw logic_error("Width mismatch");
}
