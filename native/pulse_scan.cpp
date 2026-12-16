// R385. Certificate search over all waiting times. Compile as C++17.
// The seven-step column data on stdin are supplied by pulse_budget.py.
// Full string keys, with one byte per four columns. No width cutoff.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>

namespace {
using namespace std;
struct Cell { int next, signal, loss; };
Cell column[3][2187], tile[81][2187];
int binary[128];
constexpr char A = 70;  // 2121 in base 3
constexpr char SEP = 81;
enum Mode { PREFIX, WAIT, DIFFERENT, POSSIBLE };

void require(bool ok) {
    if (!ok) throw logic_error("Invalid pulse search state");
}

void initialize() {
    // All ternary histories of height seven which arise at an open cut.
    for (auto& row : column) for (auto& e : row) e.loss = -1;
    int count;
    if (!(cin >> count) || count != 1554) throw runtime_error("Missing column table");
    while (count--) {
        int a, x, b, y, d;
        cin >> a >> x >> b >> y >> d;
        require(cin && 0<=a && a<3 && 0<=b && b<3 && 0<=x && x<2187
                && 0<=y && y<2187 && d>=0 && column[a][x].loss<0);
        column[a][x] = {b,y,d};
    }
    for (int x=0; x<128; ++x)
        binary[x] = 3*binary[x/2] + x%2;
    for (int x=0; x<2187; ++x) if (column[0][x].loss>=0) {
        for (int w=0; w<81; ++w) {
            Cell e{0,x,0};
            for (int k : {27,9,3,1}) {
                Cell u = column[(w/k)%3][e.signal];
                require(u.loss>=0);
                e.next = 3*e.next+u.next;
                e.signal = u.signal;
                e.loss += u.loss;
            }
            tile[w][x] = e;
        }
    }
}

string digits(const string& tiles) {
    string s;
    for (char c : tiles) {
        require(c>=0 && c<81);
        for (int k : {27,9,3,1}) s += char('0'+(c/k)%3);
    }
    return s;
}

// 0 = insufficient, 1 = at least m M, 2 = exact synchronized return.
int restored(const string& key, int m) {
    if (key[0] || key[1]<DIFFERENT) return 0;
    string s = digits(key.substr(2))+"000";
    size_t i = s.find_first_not_of('0');
    int amount = 0;
    string phase;
    bool clean = true;
    while (i<s.size()) {
        if (s[i]=='0') {
            i = s.find_first_not_of('0',i);
            if (i<s.size()) clean=false;
        } else if (s[i]=='1') {
            ++i;
            clean=false;
        } else {
            auto t = s.substr(i,4);
            if (t!="2000" && t!="2100" && t!="2210"
                && t!="2020" && t!="2121" && t!="2202") return 0;
            if (amount && phase!=t) clean=false;
            phase=t;
            ++amount;
            i+=4;
        }
    }
    if (clean && amount==m) return 2;
    return amount>=m ? 1 : 0;
}

// A finite blank continuation. Two extra tiles cover all seven updates.
// The first sweep can grow by one cell, so trailing empty tiles are implicit.
int tail(const string& key, size_t start, size_t stop, int y, string& result, int& loss) {
    const size_t base = result.size();
    for (size_t j=start; j<stop+2; ++j) {
        auto e=tile[j<stop ? int(key[j]) : 0][y];
        y=e.signal;
        loss+=e.loss;
        result+=char(e.next);
    }
    while (result.size()>base && result.back()==0) result.pop_back();
    return y;
}

string step(const string& key, int c, int m, int more, int& charge) {
    int bits = 2*key[0]+c, y=binary[bits];
    int mode=key[1];
    // Two adjacent ones use up a pulse but add no input run.
    charge = (bits%4==3);
    string result;
    result.reserve(key.size()+3);
    result += char(bits%64);
    result += char(mode);
    if (mode>=DIFFERENT) {
        y=tail(key,2,key.size(),y,result,charge);
        charge += y/243==3; // binary 10 at the output
        return result;
    }

    // Every longer tape has the same first 4m columns.
    for (int i=0; i<m; ++i) {
        auto e=tile[int(key[2+i])][y];
        result+=char(e.next);
        y=e.signal;
        charge+=e.loss;
    }
    if (mode==PREFIX) {
        auto e=tile[int(key.back())][y];
        result+=char(e.next);
        if (e.signal%3!=y%3) result[1]=POSSIBLE;
        return result;
    }

    // The true tail at length m, followed by a delimiter, the next more+1
    // tiles in the unbounded chain and the tails at m+1 through m+more.
    size_t split=key.find(SEP,2+m);
    require(split!=string::npos && split+more+1<key.size());
    int out=tail(key,2+m,split,y,result,charge);
    charge += out/243==3;
    size_t boundary=result.size();
    result+=SEP;
    result.resize(result.size()+more+1);
    size_t start=split+more+2;
    for (int i=1; i<=more; ++i) {
        auto e=tile[int(key[split+i])][y];
        result[boundary+i]=char(e.next);
        y=e.signal;
        size_t stop=key.find(SEP,start);
        require(stop!=string::npos);
        int unused=0;
        int other=tail(key,start,stop,y,result,unused);
        if (out/729!=other/729) {
            result.resize(boundary);
            result[1]=DIFFERENT;
            return result;
        }
        result+=SEP;
        start=stop+1;
    }
    auto e=tile[int(key[split+more+1])][y];
    result[boundary+more+1]=char(e.next);
    // When the next two cuts disagree, we no longer exclude a difference
    // farther away. This flag can block a negative proof, never prove a hit.
    if (e.signal/729!=y/729) {
        result.resize(boundary);
        result[1]=POSSIBLE;
    }
    return result;
}

struct Work { const string* key; int ones, charge; size_t path; };
struct Pulse { size_t parent, time; };
struct Record {
    int ones, charge;
};

void search(int m, int limit, int more) {
    require(m>0 && limit>=0 && more>=-1);
    string first(1,0);
    if (more<0) first+=char(PREFIX)+string(m+1,A);
    else first+=char(WAIT)+string(m,A)+SEP+string(more+1,A)+string(more,SEP);
    unordered_map<string, Record> reached;
    unordered_map<string, vector<Record>> alternatives;
    auto first_it = reached.emplace(first,Record{0,0}).first;
    vector<Work> q{{&first_it->first,0,0,0}}, next;
    vector<Pulse> path{{0,0}};
    size_t time=0;
    int best[2][2]={{limit+1,limit+1},{limit+1,limit+1}};
    size_t witness[2][2]={};
    while (!q.empty()) {
        next.clear();
        for (const auto& entry : q) {
            const string& key=*entry.key;
            int kind=key[1];
            if (kind>=DIFFERENT) {
                if (more<0) {
                    cout<<"prefix "<<m<<" possible "<<reached.size()<<endl;
                    return;
                }
                int level=restored(key,m);
                for (int a=0;a<level;++a) if (entry.ones<best[kind-DIFFERENT][a]) {
                    best[kind-DIFFERENT][a]=entry.ones;
                    witness[kind-DIFFERENT][a]=entry.path;
                }
            }
            for (int c=0; c<=1 && entry.ones+c<=limit; ++c) {
                int extra;
                string z=step(key,c,m,more,extra);
                int p=entry.ones+c, l=entry.charge+extra;
                if (l>limit) continue;
                auto [it, fresh] = reached.try_emplace(move(z),Record{p,l});
                if (!fresh) {
                    auto& r=it->second;
                    if (r.ones<=p && r.charge<=l) continue;
                    if (p>r.ones || l>r.charge) {
                        auto& other=alternatives[it->first];
                        if (any_of(other.begin(),other.end(),[&](const Record& a) {
                                return a.ones<=p && a.charge<=l;
                            })) continue;
                        other.push_back({p,l});
                    } else r={p,l};
                }
                size_t id=entry.path;
                if (c) {
                    id=path.size();
                    path.push_back({entry.path,time});
                }
                next.push_back({&it->first,p,l,id});
            }
        }
        ++time;
        q.swap(next);
    }
    if (more<0) {
        cout<<"prefix "<<m<<" excluded "<<reached.size()<<endl;
        return;
    }
    cout<<"chain "<<m<<" states "<<reached.size();
    for (int flag=0;flag<2;++flag) for (int i=0;i<2;++i) {
        size_t id=witness[flag][i];
        cout<<' '<<(flag?"uncertain":"found")<<(i?"_sync":"_mass")<<' ';
        if (!id) {cout<<'-';continue;}
        string w(path[id].time+1,'0');
        for (;id;id=path[id].parent) w[path[id].time]='1';
        cout<<w;
    }
    cout<<endl;
}
}

int main(int argc, char** argv) {
    if (argc!=5) return 2;
    initialize();
    int limit=stoi(argv[1]), low=stoi(argv[2]), high=stoi(argv[3]), more=stoi(argv[4]);
    for (int m=high;m>=low;--m) search(m,limit,more);
}
