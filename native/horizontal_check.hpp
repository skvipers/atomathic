// Check all inputs in independent bit planes using only horizontal pairs.
#pragma once
#include <array>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

namespace horizontal {
using namespace std;

template<class U> struct Cell {U one,two;};

template<class U> inline void update(Cell<U> &a,Cell<U> &b) {
    // 00 01 02 10 11 12 20 21 22 -> 00 10 01 01 02 22 22 00 10
    U x=a.one,y=a.two,z=b.one,w=b.two;
    U u=~(x|y),v=~(z|w);
    a={ (u&z)|(y&w), (x&w)|(y&v) };
    b={ (u&w)|(x&v), (x&(z|w))|(y&v) };
}

template<class U,int Variables> struct Simulator {
    static constexpr int count=1<<Variables;
    static_assert(count==sizeof(U)*8);
    array<U,256> literals{};
    string alphabet="01";
    Simulator() {
        const string rules[]={"00","10","01","01","02","22","22","00","10"};
        for(int q=0;q<9;q++) {
            Cell<U> a{U(q/3==1),U(q/3==2)},b{U(q%3==1),U(q%3==2)};
            update(a,b);
            if(2*a.two+a.one!=U(rules[q][0]-'0') || 2*b.two+b.one!=U(rules[q][1]-'0'))
                throw logic_error("Rule mismatch");
        }
        literals['1']=~U(0);
        for(int j=0;j<Variables;j++) {
            for(int x=0;x<count;x++) if((x>>(Variables-1-j))&1) literals['A'+j]|=U(1)<<x;
            literals['a'+j]=~literals['A'+j];
            alphabet+=char('A'+j);
            alphabet+=char('a'+j);
        }
    }
    void check(U answer,const string &seed,int weight) const {
        int L=int(seed.size());
        if(!L || L%2) throw logic_error("Need a positive even width");
        // Index 0 is physical position -1, index L+1 is position L.
        vector<Cell<U>> row(L+2);
        array<int,count> weights{};
        for(int j=0;j<L;j++) {
            if(alphabet.find(seed[j])==string::npos) throw logic_error("Bad literal");
            U a=literals[static_cast<unsigned char>(seed[j])];
            row[j+1]={a,0};
            for(int x=0;x<count;x++) weights[x]+=(a>>x)&1;
        }
        for(int w:weights) if(w!=weight) throw logic_error("Unequal cost");
        for(int h=0;h<L;h++) {
            for(int j=1-(h&1);j<=L;j+=2) update(row[j],row[j+1]);
            // Since neither outer site has ever been occupied, everything
            // beyond the simulated range is exactly vacuum on this frame.
            if(row[0].one!=(h==L-1?answer:0u) || row[0].two ||
               row[L+1].one || row[L+1].two) throw logic_error("Unexpected exterior signal");
        }
        for(int j=1;j<=L;j++) if(row[j].one||row[j].two) throw logic_error("Residue");
    }
};
}
