// R557, R559, R597. g++ -std=c++17 -O3 -Wall -Wextra native/small_lower.cpp -o build/small_lower
// Exhaust all shorter queries at every weight. At the first successful
// length, minimize the common weight and then the pitch with one common
// clearance. Redirect stdout to data/certificates/small_gates.txt to rebuild the witnesses.
#include "clean_search.hpp"
#include <cstdint>
#include <iostream>
#include <map>
#include <tuple>

namespace {
using namespace silent;
using Word=uint64_t;
struct Record {
    string after,output;
    int width;
};
Record run(string s,const string &h) {
    int width=int(s.size());
    string y;
    for(char c:h) {
        for(char &x:s) {
            const string &p=rule[(x-'0')*3+c-'0'];
            x=p[1];c=p[0];
        }
        if(c=='2') {s+='1';c='0';}
        width=max(width,int(s.size()));
        y+=c;
    }
    return {s,y,width};
}
string bits(Word w,int d) {
    string k;
    for(int j=d-1;j>=0;j--) k+=char('0'+(w>>j&1));
    return k;
}

template<int N> struct Solver {
    using States=array<int,N>;
    static constexpr int total=[](){int n=1;for(int i=0;i<N;i++) n*=N;return n;}();
    Graph g;
    string fresh;
    int duration,price;
    map<pair<int,int>,vector<bool>> found;
    // (minimum old gap, output offset, width of fresh section) per gate
    map<tuple<int,int,int>,Word> choice[total];
    long long visits=0;
    Solver(string s,int d,int cost):fresh(s),duration(d),price(cost) {}

    void save(int f,Word w) {
        string k=bits(w,duration);
        int a=4,j=0,b=0;
        for(int i=0;i<N;i++) {
            auto x=run(tiles[i+1],k),z=run(fresh,x.output);
            auto first=z.after.find_first_not_of('0');
            if(first==string::npos || x.after.find_first_not_of('0')!=string::npos
               || z.output.find_first_not_of('0')!=string::npos)
                throw logic_error("Invalid normalized witness");
            a=max(a,x.width);
            j=max(j,int(first));
            b=max(b,z.width);
        }
        choice[f].emplace(make_tuple(a,j,b),w);
    }
    void walk(States a,States z,int t,int w,Word h) {
        ++visits;
        if(!a[0]) {
            int f=0;bool ok=true;
            for(int i=0;i<N;i++) {
                if(a[i] || z[i]<1 || z[i]>N) {ok=false;break;}
                f=f*N+z[i]-1;
            }
            if(ok) {
                auto &v=found[{t,w}];
                if(v.empty()) v.resize(total);
                v[f]=true;
                if(t==duration && w==price) save(f,h);
            }
        }
        if(t==duration) return;
        for(int c=0;c<=1;c++) {
            States r,s;bool ok=true;
            for(int i=0;i<N;i++) {
                int p=g.step(a[i],c),q=g.step(z[i],p&1);
                r[i]=p>>1;s[i]=q>>1;
                // A leaked bit cannot be retrieved. With no remaining
                // symbols, neither piece can ever create another marker.
                if((q&1) || !(r[i]||s[i])) {ok=false;break;}
            }
            if(ok) walk(r,s,t+1,w+c,2*h+c);
        }
    }

    void verify() {
        States a,z;
        copy_n(g.start.begin(),N,a.begin());
        z.fill(g.put(fresh));
        walk(a,z,0,0,0);
        auto goal=make_pair(duration,price);
        int smaller=0;
        for(auto &[key,v]:found) if(key<goal)
            smaller=max(smaller,int(count(v.begin(),v.end(),true)));
        auto &v=found[goal];
        if(smaller>=total || count(v.begin(),v.end(),true)!=total)
            throw logic_error("Incorrect first successful duration or price");
        // For each common clearance, take the thinnest possible section
        // independently for every table. Then take the largest required width.
        int clearance=0,pitch=100000;
        vector<Word> selected;
        for(int a=4;a<=duration+4;a++) {
            int width=0;
            vector<Word> trial;
            for(auto &data:choice) {
                int best=100000;Word w=0;
                for(auto &[t,h]:data) {
                    auto [lo,j,b]=t;
                    int c=max(j+a,b);
                    if(lo<=a && c<best) {best=c;w=h;}
                }
                width=max(width,best);
                trial.push_back(w);
            }
            if(width<pitch) {selected=trial;clearance=a;pitch=width;}
        }
        if(!clearance) throw logic_error("No common clearance");
        cerr<<N<<" states, tile "<<fresh<<", duration "<<duration<<", price "<<price
            <<", pitch "<<pitch<<", clearance "<<clearance<<", below "<<smaller<<"/"
            <<total<<" prefixes "<<visits<<'\n';
        for(int f=0;f<total;f++) {
            string cmd(N,'0');
            for(int t=f,j=N-1;j>=0;j--,t/=N) cmd[j]+=t%N;
            cout<<cmd<<' '<<bits(selected[f],duration)<<'\n';
        }
    }
};
}
int main() {
    Solver<2>("11",10,5).verify();
    Solver<3>("11",16,8).verify();
    Solver<4>("111",22,10).verify();
    Solver<5>("11111",29,14).verify();
}
