// R578, R580. A second count of width-eight functions without orbit pruning.
// g++ -std=c++17 -O3 native/five_extreme.cpp -o build/five_extreme
#include <array>
#include <cstdint>
#include <iostream>
#include <stdexcept>

namespace {
using U=std::uint32_t;
U lut[10][4][256]={};
long long tested=0;
std::array<int,33> weights{};

// Place the selected two bits at the two low positions of every row index.
void setup() {
    int t=0;
    for(int i=0;i<5;i++) for(int j=i+1;j<5;j++) {
        for(int x=0;x<32;x++) {
            int z=0,m=0;
            for(int k=0;k<5;k++) if(k!=i && k!=j) z|=((x>>k)&1)<<m++;
            z=4*z+((x>>i)&1)+2*((x>>j)&1);
            for(int a=0;a<256;a++) if(a>>(x%8)&1) lut[t][x/8][a]|=U(1)<<z;
        }
        ++t;
    }
}

bool unique(U w) {
    unsigned seen=0;
    for(int j=0;j<8;j++,w>>=4) {
        unsigned b=1u<<(w&15u);
        if(seen&b) return false;
        seen|=b;
    }
    return true;
}

void walk(U w,int mask,int d) {
    if(d==8) {
        ++tested;
        for(int t=1;t<10;t++) {
            const auto &p=lut[t];
            U v=p[0][w&255u]|p[1][w>>8&255u]|p[2][w>>16&255u]|p[3][w>>24];
            if(!unique(v)) return;
        }
        int k=__builtin_popcount(w);
        ++weights[k];
        ++weights[32-k];
        return;
    }
    // Complementary tables have equal width. The high bit of the first
    // nibble is fixed to zero, the very last step counts its complement.
    for(int a=0;a<(d?16:8);a++) if(!(mask>>a&1))
        walk((w<<4)|a,mask|(1<<a),d+1);
}
}

int main() {
    setup();
    walk(0,0,0);
    int total=0;
    for(int i=0;i<=32;i++) if(weights[i]) {
        std::cout<<i<<" set bits: "<<weights[i]<<'\n';
        total+=weights[i];
    }
    std::cout<<tested<<" candidates plus complements: "<<total<<" exceptions\n";
    if(tested!=259459200 || total!=8064 || weights[16]!=384 || weights[14]!=1920 ||
       weights[18]!=1920 || weights[15]!=1920 || weights[17]!=1920)
        throw std::logic_error("Unexpected number of exceptional tables");
}
