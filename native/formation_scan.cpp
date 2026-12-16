// R331. Count exactly one or two clean groups after a binary horizontal start.
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <string>
#include "pair_sweep.hpp"

struct Counts { Bits one=0, two=0, counter[6]={}; };
Counts totals[LIMIT+1][2*LIMIT+1][2];
int depth;
bool sparse;

// The leftmost occupied column at the current cut is permanent in silence.
// Once its M is settled, the same observation holds for the rest. No need
// to wait beyond step 18 for an outcome with at most two free groups.
void classify(Word s, Counts& z) {
    if (!s) return;
    s >>= 2*offset(s);
    if ((s&3)!=2) return;
    for (int t=0; t<=18; ++t) {
        int p=phase[unsigned(s)&255];
        if (p>=0) {
            Word tail=s>>8;
            if (!tail) { ++z.one; return; }
            int gap=offset(tail);
            tail >>= 2*gap;
            if ((tail&3)!=2) return;
            int q=phase[unsigned(tail)&255];
            if (q>=0) {
                if (tail<=255) {
                    ++z.two;
                    if (gap==0 && p==q) ++z.counter[(4+t-p+6)%6];
                }
                return;
            }
        }
        if (t==18) std::abort();
        if (advance(s,0)) return;
    }
}

void visit(int n, int weight, Word s, bool previous, bool first, bool last) {
    if (n>0) classify(s,totals[n][weight][first&&last]);
    if (n==depth) return;
    for (int a=0; a<2; ++a) for (int b=0; b<2; ++b) {
        if (sparse && a && (previous || b)) continue;
        Word next = 4*s+a;
        if (!advance(next,b))
            visit(n+1,weight+a+b,next,b,n==0?(a||b):first,a||b);
    }
}

int main(int argc, char** argv) {
    if (argc!=3) return 2;
    depth=std::atoi(argv[1]);
    sparse=std::string(argv[2])=="sparse";
    // At most 2n+18 columns in a local scan, fitting in 64 ternary slots.
    if (depth<1 || depth>22 || (!sparse && std::string(argv[2])!="all")) return 2;
    initialize();
    visit(0,0,0,false,false,false);
    for (int n=1; n<=depth; ++n) for (int k=0; k<=2*n; ++k)
        for (int edge=0; edge<2; ++edge) {
            auto z=totals[n][k][edge];
                if (z.one || z.two) {
                std::cout << n << ' ' << k << ' ' << edge << ' ' << z.one << ' '
                              << z.two;
                    for (auto v: z.counter) std::cout << ' ' << v;
                    std::cout << '\n';
                }
        }
}
