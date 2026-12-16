// R369-370, R450. Exhaustive symbolic binary input census, using bounded RAM.
// Independent implementation of length_search.lower_bound. No hash-only merges.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <tuple>
#include <unordered_map>
#include <utility>
#include <vector>

using namespace std;
using Count = uint64_t;
struct Shape {
    string head, tile, tail;
    auto key() const { return tie(head,tile,tail); }
};
struct Node {
    Shape x;
    Count count, path;
};
constexpr const char *blocks[] = {"2000","2100","2210","2020","2121","2202"};

// One diagonal u. State digits are rightward inputs, y the leftward signal.
// Without an open end we pass the outgoing ternary digit on to the next part.
char sweep(string& w, char y, bool open=false) {
    for(char& c : w) {
        const int i = 3*(c-'0')+(y-'0');
        c = "001122200"[i];
        y = "010002201"[i];
    }
    if(open) {
        if(y=='2') { w += '1'; y = '0'; }
        while(!w.empty() && w.back()=='0') w.pop_back();
    }
    return y;
}

void advance(Shape& x, char b) {
    char y=sweep(x.head,b);
    for(int i=0;;i++) {
        if(i>2) throw logic_error("No homogeneous fixed point");
        string tile=x.tile;
        char z=sweep(tile,y);
        if(z==y) {
            x.tile=move(tile);
            break;
        }
        x.head+=tile;
        y=z;
    }
    while(x.head.size()>=4 && x.head.compare(x.head.size()-4,4,x.tile)==0)
        x.head.resize(x.head.size()-4);
    x.head.erase(0,x.head.find_first_not_of('0'));
    sweep(x.tail,y,true);
}

// Empty sites, free rightward units and full M tiles send no pulse onward.
size_t skip(const string& s, size_t limit) {
    size_t i=0;
    while(i<limit) {
        if(s[i]!='2') { i++; continue; }
        bool found=false;
        for(auto block: blocks) if(s.compare(i,4,block)==0) { found=true; break; }
        if(!found) break;
        i+=4;
    }
    return i;
}

array<int,3> settle(string& w, vector<int>* trace=nullptr) {
    int first=-1, last=-1, cap=int(w.size())*9;
    for(int t=0;t<=cap;t++) {
        if(skip(w+"000", w.size())>=w.size()) return {first,last,t};
        if(sweep(w,'0',true)=='1') {
            if(first<0) first=t;
            last=t;
            // Shift by a whole number of periods so that the first pulse
            // is in 0..5. Equality now means equality up to a 6-step shift.
            if(trace) trace->push_back(t-6*(first/6));
        }
    }
    throw logic_error("Relaxation bound failed");
}
struct Result { bool wave=false, last=false, first=false, full=false; };
unordered_map<string,Result> endings;
Result endpoint(const string& suffix) {
    auto it=endings.find(suffix);
    if(it!=endings.end()) return it->second;
    string end=suffix;
    int wait=settle(end)[2];
    while(wait++ % 6) if(sweep(end,'0',true)!='0')
        throw logic_error("A free word emitted a signal");
    int first=0,last=0;
    string p="200";
    array<vector<int>,3> traces;
    bool full=true;
    for(int i=0;i<3;i++,p+="2020") {
        string w=p+end;
        auto out=settle(w,&traces[i]);
        if(traces[i].empty()) full=false;
        for(int j=0;j<i;j++) if(traces[i]==traces[j]) full=false;
        if(out[0]>=0) {
            first|=1<<(out[0]%6);
            last|=1<<(out[1]%6);
        }
    }
    Result a{true, __builtin_popcount(last)==3, __builtin_popcount(first)==3, full};
    endings.emplace(suffix,a);
    return a;
}
Result eventual(Shape x, int width) {
    for(;width%6!=5;width++) advance(x,'0');
    for(int j=0;j<64;j++) {
        if(x.tile!="2020" && x.tile!="0202") throw logic_error("Unexpected tile");
        string p=x.head+x.tile+x.tile+x.tile;
        size_t i=skip(p,x.head.size()+4);
        if(i>=x.head.size()+4) return {};
        if(p.compare(i,3,"200")==0) {
            size_t k=i+3;
            while(k<p.size() && p[k]=="20"[(k-i-3)%2]) k++;
            if(k==p.size()) return endpoint(p.substr(i+3,(p.size()-i-3)%4)+x.tail);
        }
        for(int k=0;k<6;k++) advance(x,'0');
    }
    throw logic_error("No normal form within the strobe budget");
}

int width;
size_t batch;
Count processed=0, total=0, waves=0, last_ok=0, first_ok=0, full_ok=0;
int lightest[3]={100,100,100};

bool lighter(Count a, Count b) {
    return make_pair(__builtin_popcountll(a),a)<make_pair(__builtin_popcountll(b),b);
}
string bits(Count path,int length) {
    string s(length,'0');
    for(int i=0;i<length;i++) s[length-1-i]+=((path>>i)&1);
    return s;
}

void explore(vector<Node> q,int depth) {
    while(depth<width) {
        // Split a large layer into disjoint sets of histories. A shape may
        // then be visited twice, but no schedule is lost or counted twice.
        if(q.size()>batch) {
            size_t half=q.size()/2;
            vector<Node> right(make_move_iterator(q.begin()+half),make_move_iterator(q.end()));
            q.resize(half);
            explore(move(right),depth);
            continue;
        }
        vector<Node> next;
        next.reserve(q.size()*2);
        for(auto& n:q) {
            for(int b:{0,1}) {
                Shape y=b ? move(n.x) : n.x;
                advance(y,char('0'+b));
                next.push_back({move(y),n.count,2*n.path+b});
            }
        }
        sort(next.begin(),next.end(),[](auto& a,auto& b){return a.x.key()<b.x.key();});
        size_t j=0;
        for(size_t i=0;i<next.size();i++) {
            if(j && next[j-1].x.key()==next[i].x.key()) {
                auto& n=next[j-1];
                n.count+=next[i].count;
                if(lighter(next[i].path,n.path)) n.path=next[i].path;
            } else {
                if(j!=i) next[j]=move(next[i]);
                j++;
            }
        }
        next.resize(j);
        q=move(next);
        depth++;
    }
    for(auto& n:q) {
        auto z=eventual(move(n.x),depth);
        total+=n.count;
        waves+=n.count*z.wave;
        int weight=__builtin_popcountll(n.path);
        for(int i=0;i<3;i++) if((i==2 ? z.full : i ? z.first : z.last) && weight<lightest[i]) {
            lightest[i]=weight;
            cout<<"candidate "<<bits(n.path,width)<<" weight "<<weight
                <<" for "<<(i==2 ? "full" : i ? "first" : "last")<<endl;
        }
        full_ok+=n.count*z.full;
        last_ok+=n.count*z.last;
        first_ok+=n.count*z.first;
    }
    processed+=q.size();
    static Count percent=0;
    Count done=Count(100.0*total/(Count(1)<<width));
    if(width>=42 && done>=percent+5) {
        cerr<<"tested "<<total<<" of "<<(Count(1)<<width)<<", visited "<<processed<<endl;
        percent=done;
    }
}
int main(int argc,char** argv) {
    width=argc>1 ? stoi(argv[1]) : 23;
    batch=argc>2 ? stoull(argv[2]) : 500000;
    if(width<0 || width>62 || !batch) return 2;
    explore({{{"","2121",""},1,0}},0);
    if(total!=(Count(1)<<width)) throw logic_error("Schedule count mismatch");
    cout<<"width "<<width<<" visited "<<processed<<" stationary "<<total-waves
        <<" wave "<<waves<<" possible_last "<<last_ok<<" possible_first "<<first_ok
        <<" possible_full "<<full_ok<<endl;
}
