// R606. Width on nine cells with rotations and reflection.
// g++ -std=c++17 -O3 -Wall -Wextra native/nine_ring.cpp -o build/nine_ring
// Argument is the target width. The only possible peak above 32 is
// the set of 64 continuations on the final triple.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <stdexcept>
#include <utility>
#include <vector>

namespace {
using namespace std;
using Mask=uint64_t;
using Cost=uint32_t;
using Row=array<int,8>;
constexpr int patterns[]={7,21,35,73,11,19,37};

int weight(int x) {return __builtin_popcount(x);}
int transform(int x,int a,int sign) {
    int y=0;
    for(int j=0;j<9;j++) if(x>>j&1) y|=1<<((a+sign*j+9)%9);
    return y;
}
int representative(int x) {
    int y=x;
    for(int a=0;a<9;a++) for(int s:{1,-1}) y=min(y,transform(x,a,s));
    return y;
}

struct Collision {
    Mask first,second;
    Cost unit;
};
struct Group {
    int size;
    int data[20];
};
struct Shape {Mask bits;Cost cost;};

struct Proof {
    int defect;
    int classes=0,id[512]={},rep[46]={};
    vector<Mask> layer[10];
    Mask full[10]={};
    vector<Collision> events[7];
    vector<Row> slots[7][7];
    int shifts[1024][7]={};
    Group groups[7][7];
    int extra[7]={};
    Mask witness=0;
    long long survived=0,local=0,signs=0;
    bool stop;

    explicit Proof(int q,bool first):defect(64-q),stop(first) {
        for(auto &v:layer) v.push_back(0);
        for(int x=0;x<512;x++) {
            int m=representative(x);
            if(x!=m) {id[x]=id[m];continue;}
            if(classes>=46) throw logic_error("Too many variables");
            int k=weight(x);
            rep[classes]=x;
            id[x]=classes++;
            auto &a=layer[k];
            Mask bit=Mask(1)<<id[x];
            if(full[k]) {
                // Normalize one representative per weight to zero.
                int count=int(a.size());
                for(int i=0;i<count;i++) a.push_back(a[i]|bit);
            }
            full[k]|=bit;
        }
        if(classes!=46) throw logic_error("Wrong orbit count");
        for(int x=0;x<512;x++) if(weight(x)==3 &&
             find(begin(patterns),end(patterns),representative(x))==end(patterns))
            throw logic_error("Missing triple");
        for(int i=0;i<7;i++) {
            int p=patterns[i],axis=0;
            if(i<4) {
                while(axis<9 && transform(p,axis,-1)!=p) ++axis;
                if(axis==9) throw logic_error("No reflection");
            }
            for(int x=0;x<512;x++) if(!(x&p)) {
                int k=weight(x);
                Row r{};
                int j=0;
                for(int t=0;t<512;t++) if(!(t&~p)) r[j++]=id[x|t];
                slots[i][k].push_back(r);
                if(i>=4 || x>=transform(x,axis,-1)) continue;
                // The reflection exchanges two of the three free sites.
                // Thus only two pairs of truth values can differ between
                // the row for x and the row for its reflected partner.
                Mask unequal[2]={};
                int count=0;
                for(int t=0;t<512;t++) if(!(t&~p) && t<transform(t,axis,-1)) {
                    int a=id[x|t],b=id[x|transform(t,axis,-1)];
                    if(weight(rep[a])!=weight(rep[b]) || weight(t)<1 || weight(t)>2)
                        throw logic_error("Invalid weight");
                    unequal[weight(t)-1]=(Mask(1)<<a)^(Mask(1)<<b);
                    ++count;
                }
                if(count!=2 || k<1 || k>5) throw logic_error("Wrong reflection");
                events[k].push_back({unequal[0],unequal[1],1u<<(8*i)});
            }
        }
        // A sign per Hamming weight is a fixed XOR translation of every
        // eight-bit row with the same prefix weight.
        for(int t=0;t<1024;t++) for(int k=0;k<=6;k++)
            for(int y=0;y<8;y++) if(t>>(k+weight(y))&1) shifts[t][k]|=1<<y;
    }
    bool over(Cost x) const {
        // Four independent bytes. No count can exceed 28.
        return (x+Cost(127-defect)*0x01010101u)&0x80808080u;
    }
    Cost price(int k,Mask bits) const {
        Cost x=0;
        for(auto e:events[k])
            if(!__builtin_parityll(bits&e.first) && !__builtin_parityll(bits&e.second))
                x+=e.unit;
        return x;
    }

    bool within(Mask z) {
        for(int i=0;i<7;i++) {
            extra[i]=defect;
            for(int k=0;k<=6;k++) {
                Mask seen[4]={};
                auto &g=groups[i][k];
                g.size=0;
                for(auto &r:slots[i][k]) {
                    unsigned m=0;
                    for(int j=0;j<8;j++) m|=((z>>r[j])&1)<<j;
                    auto &s=seen[m>>6];
                    Mask b=Mask(1)<<(m&63);
                    if(s&b) {
                        if(--extra[i]<0) return false;
                    } else {
                        s|=b;g.data[g.size++]=m;
                    }
                }
            }
        }
        return true;
    }
    bool complete(int t) const {
        for(int i=0;i<7;i++) {
            Mask seen[4]={};
            int remaining=extra[i];
            for(int k:{3,2,4,1,5,0,6}) {
                auto &g=groups[i][k];
                for(int j=0;j<g.size;j++) {
                    int v=g.data[j]^shifts[t][k];
                    auto &s=seen[v>>6];
                    Mask b=Mask(1)<<(v&63);
                    if((s&b) && --remaining<0) return false;
                    s|=b;
                }
            }
        }
        return true;
    }
    bool test(Mask z) {
        ++survived;
        if(!within(z)) return false;
        ++local;
        // A global output complement preserves all equality tests.
        for(int t=0;t<1024;t+=2) {
            ++signs;
            if(!complete(t)) continue;
            witness=z;
            for(int k=1;k<=9;k++) if(t>>k&1) witness^=full[k];
            cout<<"Rule";
            for(int j=0;j<classes;j++) if(witness>>j&1) cout<<" "<<rep[j];
            cout<<endl;
            if(stop) return true;
        }
        return false;
    }

    vector<vector<Shape>> sides(int i,int dir) {
        vector<vector<Shape>> result;
        for(auto u:layer[i]) {
            auto &a=result.emplace_back();
            for(auto v:layer[i+dir]) {
                Cost c=price(min(i,i+dir)-1,u|v);
                if(over(c)) continue;
                for(auto w:layer[i+2*dir]) {
                    Cost d=c+price(min(i+dir,i+2*dir)-1,v|w);
                    if(!over(d)) a.push_back({u|v|w,d});
                }
            }
        }
        return result;
    }
    bool run() {
        auto left=sides(4,-1),right=sides(5,1);
        for(unsigned i=0;i<left.size();i++) for(unsigned j=0;j<right.size();j++) {
            Cost c=price(3,layer[4][i]|layer[5][j]);
            if(over(c)) continue;
            for(auto a:left[i]) {
                Cost d=c+a.cost;
                if(over(d)) continue;
                for(auto b:right[j]) if(!over(d+b.cost) && test(a.bits|b.bits)) return true;
            }
        }
        return witness!=0;
    }
};
}
int main(int argc,char **argv) {
    int q=argc==1?61:atoi(argv[1]);
    if(q<58 || q>64) throw invalid_argument("Use a target from 58 to 64");
    Proof s(q,argc<3);
    bool found=s.run();
    cout<<"Target "<<q<<" passed reflection "<<s.survived<<" inside layers "<<s.local
        <<" signed tests "<<s.signs<<(found?" witness":" no witness")<<endl;
}
