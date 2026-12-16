// R567. g++ -std=c++17 -O3 native/contact_lower.cpp -o build/contact_lower
// Rule-level negative test for fixed binary queries and at most k fixed
// sample positions. The matching constructive upper bounds are in
// clean_readout.py. No a priori bound on the size of the evolving tape.
#include "clean_search.hpp"
#include <iostream>

namespace {
using namespace silent;
struct Search {
    Graph graph;
    int read,clear;
    long long visits=0;
    void walk(Seven cells, Seven selected, int t, int left) {
        ++visits;
        // The size constraint on each measurement ensures all seven
        // accumulated strings are distinct when no samples remain.
        if(!left) {
            if(t<read) throw logic_error("Earlier decision");
            if(all_of(cells.begin(),cells.end(),[](int a){return a==0;}))
                throw logic_error("Earlier clean decision");
        }
        // Every shorter solution with fewer samples can also sample more
        // positions, or has already used every bit, checked separately.
        if(t+max(1,left)>=clear) return;
        for(int x=0;x<=1;x++) {
            Seven next{},extra{};
            bool skip=true,sample=left>0;
            for(int i=0;i<7 && (skip||sample);i++) {
                int h=graph.step(cells[i],x);
                next[i]=h>>1;
                extra[i]=selected[i]*2+(h&1);
                int same=1;
                for(int j=0;j<i;j++) {
                    if(extra[i]==extra[j]) {
                        ++same;
                        if(next[i]==next[j]) sample=false;
                    }
                    if(selected[i]==selected[j] && next[i]==next[j]) skip=false;
                }
                // A class with more than 2^r members cannot be split by
                // the r remaining measurements. Equal tapes in a class
                // will remain equal under every future common input.
                if(sample && same>(1<<(left-1))) sample=false;
            }
            if(sample) walk(next,extra,t+1,left-1);
            if(skip) walk(next,selected,t+1,left);
        }
    }
    void verify(int k,int a,int b) {
        read=a;clear=b;
        walk(graph.start,Seven{},0,k);
        cout<<k<<" samples: read >= "<<read<<", read and clear >= "<<clear
            <<", prefixes "<<visits<<'\n';
    }
};
}
int main() {
    // A solution of length <k with k<=6 would also be visible in the
    // complete first seven letters, including arbitrary continuation.
    for(int mask=0;mask<128;mask++) {
        Graph g;
        Seven values{};
        for(int i=0;i<7;i++) {
            int v=g.start[i];
            for(int j=0;j<7;j++) {
                int z=g.step(v,(mask>>j)&1);
                v=z>>1;values[i]=2*values[i]+(z&1);
            }
        }
        sort(values.begin(),values.end());
        if(adjacent_find(values.begin(),values.end())==values.end())
            throw logic_error("Earlier decision with all bits");
    }
    Search().verify(6,8,9);
    Search().verify(5,15,16);
    Search().verify(4,21,23);
    Search().verify(3,57,60);
}
