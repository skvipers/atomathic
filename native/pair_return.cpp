// R387, R395-398, R404-405, R411. Fixed pulse budget and arbitrary delays.
// Arguments: first length, tape count, pulse limit, return tier, pair mask.
// Return tiers: >=m molecules, dense, same phase, same phase and translation.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <deque>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using namespace std;
using Id = uint32_t;
constexpr int N=5;
using Indices = array<Id,N>;
constexpr Id NONE = numeric_limits<Id>::max();
const string LEFT = "010002201", RIGHT = "001122200";

void require(bool ok) {
    if (!ok) throw runtime_error("Product search limit or invalid argument");
}

struct Tape {
    Id offset;
    Id next[2] = {NONE,NONE};
    signed char nodes=-1;
    signed char phase=-1;
    unsigned char cost[N] = {240,240,240,240,240};
    explicit Tape(const string& s, Id packed=0) : offset(packed) {
        // Count any free train. phase >= 0 only for a dense synchronized one.
        int n=0, p=-1;
        bool clean=true;
        for (size_t i=0;i<s.size();) {
            if (s[i]!='2') {clean=false; ++i; continue;}
            string tile=s.substr(i,4);
            tile.resize(4,'0');
            int t=0;
            for (const char* q : {"2000","2100","2210","2020","2121","2202"}) {
                if (q==tile) break;
                ++t;
            }
            if (t==6) return;
            if (n && t!=p) clean=false;
            p=t;
            ++n;
            i+=4;
        }
        require(n<=127);
        nodes=n;
        if (clean) phase=p;
    }
};

int simulate(const string& s, int c, string& result, int& shift) {
    result.clear();
    int u=c;
    for (char a:s) {
        int t=3*(a-'0')+u;
        result+=RIGHT[t];
        u=LEFT[t]-'0';
    }
    if (u==2) { result+='1';u=0; }
    while (!result.empty() && result.back()=='0') result.pop_back();
    shift=0;
    if (!result.empty()) {
        shift=int(result.find_first_not_of('0'));
        result.erase(0,shift);
    }
    return u;
}

// Five ternary cells per byte. Trailing zeros are implicit. Compare full
// words on collisions. Each cached transition carries an ID, shift and output.
struct Catalogue {
    vector<Id> slots=vector<Id>(8192);
    deque<Tape> all;
    vector<unsigned char> data;
    uint64_t hash(const unsigned char* s, int n) const {
        uint64_t h=0xcbf29ce484222325ULL;
        for(int i=0;i<n;++i) h=(h^s[i])*0x100000001b3ULL;
        return h^(h>>23);
    }
    void expand() {
        slots.assign(2*slots.size(),0);
        for(Id j=0;j<all.size();++j) {
            auto s=data.data()+all[j].offset;
            size_t i=hash(s+1,*s)&(slots.size()-1);
            while(slots[i])i=(i+1)&(slots.size()-1);
            slots[i]=j+1;
        }
    }
    string cells(Id i) const {
        auto s=data.data()+all[i].offset;
        string z;
        for (int j=1;j<=s[0];++j)
            for(int d:{81,27,9,3,1})z+=char('0'+(s[j]/d)%3);
        while(!z.empty()&&z.back()=='0')z.pop_back();
        return z;
    }
    Id id(const string& s) {
        if (10*all.size()>=7*slots.size())expand();
        unsigned char digits[256];
        int n=0;
        require(s.size()<=1275);
        for(size_t j=0;j<s.size();j+=5) {
            int k=0;
            for(size_t a=j;a<j+5;++a)k=k*3+(a<s.size()?s[a]-'0':0);
            digits[n++]=k;
        }
        size_t i=hash(digits,n)&(slots.size()-1);
        while(slots[i]) {
            Id j=slots[i]-1;
            auto p=data.data()+all[j].offset;
            if(*p==n && equal(p+1,p+1+n,digits))return j;
            i=(i+1)&(slots.size()-1);
        }
        require(data.size()+1+n<NONE && all.size()<0x7fffffffu);
        slots[i]=Id(all.size()+1);
        all.emplace_back(s,Id(data.size()));
        data.push_back(n);
        data.insert(data.end(),digits,digits+n);
        return Id(all.size()-1);
    }
    Id step(Id i,int c) {
        if (all[i].next[c]!=NONE)return all[i].next[c]&0x1ffffffu;
        string z;
        int shift=0; int u=simulate(cells(i),c,z,shift);
        Id target=id(z);
        require(shift<64 && target<0x1ffffffu);
        all[i].next[c]=target|(Id(shift)<<25)|(Id(u)<<31);
        return target;
    }
    int shift(Id i,int c) const { return (all[i].next[c]>>25)&63; }
    int out(Id i,int c) const {
        require(all[i].next[c]!=NONE);
        return int(all[i].next[c]>>31);
    }
    // Necessary condition: one tape alone must be able to return to its
    // own length. The two half-bytes store lower and upper bounds on cost.
    bool reachable(Id i, int target, int index, int remaining) {
        if (!i) return false;
        if (remaining>12)return true;
        auto& current=all[i];
        unsigned char& memo=current.cost[index];
        if ((memo&15)>remaining)return false;
        if ((memo>>4)<=remaining)return true;
        bool ok=false;
        if (current.nodes>=0) {
            ok=current.phase>=0 && current.nodes==target;
            if (!ok && remaining>0) {
                for (int j=0;j<6 && !ok;++j) {
                    ok=reachable(step(i,1),target,index,remaining-1);
                    i=step(i,0);
                }
            }
        } else {
            ok=reachable(step(i,0),target,index,remaining);
            if (!ok && remaining>0)
                ok=reachable(step(i,1),target,index,remaining-1);
        }
        if(ok)memo=(memo&15)|(remaining<<4);
        else memo=(memo&240)|(remaining+1);
        return ok;
    }
};


struct State {
    Indices tapes{};
    array<int,N-1> delta{}; // distance of each origin from the first
    int flags=0;
};
struct Entry {
    State state;
    int budget=-1;
};

struct Solver {
    int start, count, limit, tier, need;
    bool two_bits;
    vector<Entry> memo;
    Catalogue tape;
    string word;
    uint64_t expanded=0;
    Solver(int m, int n, int p, int t, int f, bool pair_code):
        start(m), count(n), limit(p), tier(t), need(f), two_bits(pair_code),
        memo(1u<<(p>=12 ? 22 : p>=9 ? 20 : 16)) {
        require(start>=1 && start<=100 && count>=2 && count<=N);
        require(limit>=0 && limit<128 && tier>=1 && tier<=4);
        require(need>0 && need<(1<<(count*(count-1)/2)));
        require(!two_bits || (count==4 && need==63));
    }

    // Eviction can only cause a second traversal. A smaller budget can use
    // only continuations already considered with the larger budget.
    bool covered(const State& s, int remaining) {
        uint64_t k=s.flags;
        for (auto v:s.delta) k=127*k+v;
        for (Id id:s.tapes) k=k*0xd6e8feb86659fd93ULL+id;
        k=(k^(k>>30))*0xbf58476d1ce4e5b9ULL;
        auto& e=memo[(k^(k>>29))&(memo.size()-1)];
        if (e.budget>=remaining && e.state.flags==s.flags &&
            e.state.tapes==s.tapes && e.state.delta==s.delta) return true;
        e={s,remaining};
        ++expanded;
        return false;
    }

    bool advance(const State& s, int bit, int budget, State& next) {
        next=s;
        for (int j=0;j<count;++j) {
            Id from=s.tapes[j];
            Id id=next.tapes[j]=tape.step(from,bit);
            if (!id) return false; // no right-moving cells can ever reappear
            for (int k=0;k<j;++k) {
                if (tier>=2 && id==next.tapes[k]) return false;
                if (tape.out(from,bit)!=tape.out(s.tapes[k],bit))
                    next.flags|=1<<(j*(j-1)/2+k);
            }
            if (tier==4 && j) {
                int& z=next.delta[j-1];
                require(z>-1000000000 && z<1000000000);
                z+=tape.shift(from,bit)-tape.shift(s.tapes[0],bit);
            }
            // This threshold only controls when to run the extra test.
            if (tier>=2 && count>=4 && budget<=7-j/2 &&
                !tape.reachable(id,start+j,j,budget)) return false;
        }
        if (two_bits) {
            // Four distinct two-bit words use all four codes. Each sampled
            // column splits the four tapes 2+2. Any two distinct such
            // bipartitions (ignoring complements) already separate all four.
            int ones=0;
            for (int j=0;j<count;++j) ones+=tape.out(s.tapes[j],bit);
            if (ones!=2) next.flags=s.flags;
        }
        next.flags&=need;
        return true;
    }

    bool success(const State& s) const {
        if (s.flags!=need || (tier==4 && s.delta!=array<int,N-1>{})) return false;
        for (int j=0;j<count;++j) {
            const Tape& z=tape.all[s.tapes[j]];
            if (z.nodes<start+j) return false;
            if (tier>=2 && (z.nodes!=start+j || z.phase<0)) return false;
            if (tier>=3 && z.phase!=tape.all[s.tapes[0]].phase) return false;
        }
        return true;
    }

    // Depth is bounded by the number of pulses. Enumerate every wait up to
    // settlement (R328), then one period of the whole free configuration.
    // After six free steps the tapes, shifts and output flags all repeat.
    bool search(State s, int remaining) {
        size_t mark=word.size();
        int free_steps=0;
        for (;;) {
            if (!free_steps && covered(s,remaining)) break;
            bool free=true;
            for (int j=0;j<count;++j)
                if (tape.all[s.tapes[j]].nodes<0) free=false;
            if (free) {
                if (success(s)) return true;
                if (!remaining) break;
                ++free_steps;
            }
            State next;
            if (remaining && advance(s,1,remaining-1,next)) {
                word+='1';
                if (search(next,remaining-1)) return true;
                word.pop_back();
            }
            if (free_steps==6 || !advance(s,0,remaining,next)) break;
            word+='0';
            s=next;
        }
        word.resize(mark);
        return false;
    }

    void run() {
        tape.id("");
        State init;
        string s;
        for (int j=1;j<start+count;++j) {
            s+="2121";
            if (j>=start) init.tapes[j-start]=tape.id(s);
        }
        bool found=search(init,limit);
        cout<<(found?"found":"closed")<<' '<<limit<<' '<<expanded<<' '
            <<tape.all.size()<<' '<<(found?word:"-")<<endl;
    }
};
}
int main(int argc, char** argv) {
    if (argc!=6 && !(argc==7 && string(argv[6])=="--two-bits")) return 2;
    Solver(stoi(argv[1]),stoi(argv[2]),stoi(argv[3]),stoi(argv[4]),stoi(argv[5]),argc==7).run();
}
