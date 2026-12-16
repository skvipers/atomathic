// R456. Independent lower bounds by simultaneous simulation of all lengths.
// g++ -O3 -std=c++17 native/live_lower.cpp -o build/live_lower
#include <array>
#include <cstdint>
#include <iostream>
#include <stdexcept>
using namespace std;

using Bits = uint32_t;
struct Cell { Bits one, two; };
constexpr int limit = 22;
constexpr int horizon = 2*limit + 10;
constexpr int width = 4*limit + horizon + 1;
Cell tape[horizon+1][width];
Bits mask;
int delay;
uint64_t nodes;
bool adaptive;

Bits advance_all(int t, int bit) {
    Bits a=bit ? mask : 0, b=0;
    for(int col=0;col<width;col++) {
        auto [p,q]=tape[t][col];
        Bits r=mask^(p|q), c=mask^(a|b);
        // Incoming pairs 02 and 10 produce a right one. 11, 12 and 20
        // produce a right two. The other axis has the opposite orientation.
        tape[t+1][col]={(r&b)|(p&c), (p&(a|b))|(q&c)};
        Bits next=(r&a)|(q&b);
        b=(p&b)|(q&c);
        a=next;
    }
    if(b) throw logic_error("Not enough vacuum");
    return a;
}

bool search(int t, const Bits* groups, int n) {
    if(!n) return true;
    nodes++;
    for(int i=0;i<n;++i)
        if(2*(1+__builtin_ctz(groups[i]))+delay<=t) return false;
    for(int bit=0;bit<=1;bit++) {
        Bits heard=advance_all(t,bit);
        Bits next[limit];
        int k=0;
        for(int i=0;i<n;i++)
            for(auto v : {groups[i]&heard,groups[i]&~heard})
                if(v&(v-1)) next[k++]=v;
        if(!adaptive) {
            if(search(t+1,next,k)) return true;
        } else {
            int j=0;
            while(j<k && search(t+1,next+j,1)) j++;
            if(j==k) return true;
        }
    }
    return false;
}

void check(int n, int d, bool feedback, bool expect) {
    nodes=0;
    delay=d;
    adaptive=feedback;
    mask=(1u<<n)-1;
    for(int col=0;col<width;col++){
        Bits v=col<4*n ? mask&~((1u<<(col/4))-1) : 0;
        tape[0][col]=col%2 ? Cell{v,0} : Cell{0,v};
    }
    bool ok=search(0,&mask,1);
    cout<<n<<" "<<d<<" "<<adaptive<<" "<<ok<<" "<<nodes<<endl;
    if(ok!=expect) throw logic_error("Lower bound mismatch");
}

int main() {
    check(10,7,true,true);
    check(11,7,true,false);
    check(21,9,false,true);
    check(22,9,false,false);
}
