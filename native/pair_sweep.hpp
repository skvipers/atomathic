#pragma once
#include <cstdint>
#include <string>

using Word = __uint128_t; // two bits per v; the first column is least significant
using Bits = std::uint64_t;
constexpr int LIMIT = 24;
constexpr int BLOCK = 6;
constexpr int SIZE = 1 << (2*BLOCK);
struct Entry { unsigned short word, pulse; };
Entry table[3][SIZE];
int phase[256];
void initialize() {
    // Index: 3 * right-moving input + left-moving input.
    const std::string left = "010002201", right = "001122200";
    for (int bit=0; bit<3; ++bit) for (int n=0; n<SIZE; ++n) {
        unsigned y=bit, w=0;
        for (int j=0; j<BLOCK; ++j) {
            unsigned c = (n >> (2*j)) & 3;
            if (c==3) break; // an invalid word cannot be read
            unsigned i=3*c+y;
            w |= (right[i]-'0') << (2*j);
            y = left[i]-'0';
        }
        table[bit][n] = {static_cast<unsigned short>(w), static_cast<unsigned short>(y)};
    }
    for (auto& i: phase) i=-1;
    int p=0;
    for (std::string block: {"2","21","221","202","2121","2202"}) {
        unsigned w=0;
        for (int j=0; j<int(block.size()); ++j) w |= (block[j]-'0') << (2*j);
        phase[w]=p++;
    }
}

inline unsigned advance(Word& s, unsigned y) {
    Word result=0;
    int shift=0;
    while (s) {
        auto row = table[y][unsigned(s)&(SIZE-1)];
        y=row.pulse;
        result |= Word(row.word) << shift;
        shift += 2*BLOCK;
        s >>= 2*BLOCK;
    }
    if (y==2) { result |= Word(1)<<shift; y=0; }
    s=result;
    return y;
}

inline int offset(Word s) {
    return Bits(s) ? __builtin_ctzll(Bits(s))/2 : 32+__builtin_ctzll(Bits(s>>64))/2;
}
