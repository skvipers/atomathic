// R719. Direct ternary-tree orbit. No phase compression or predicted period as input.
#include <array>
#include <cstdint>
#include <iostream>
#include <vector>

struct Head {
    int pos = 0, dir = 0;
};
struct Tree {
    std::array<Head,13> head{};
    std::array<int,27> bits{};
    int parity(int first, int size) const {
        int p = 0;
        for (int j = first; j < first+size; ++j) p ^= bits[j];
        return p;
    }
    void step() {
        int node = 0, offset = 0;
        for (int width : {9, 3, 1}) {
            auto &h = head[node];
            int child = 3*node + 1 + h.pos;
            offset += width*h.pos;
            h.dir ^= parity(offset, width) ^ (width == 1 ? 0 : head[child].dir);
            h.pos = (h.pos + (h.dir ? 2 : 1)) % 3;
            node = child;
        }
        bits[offset] ^= 1;
    }
    bool blank() const {
        for (auto h : head) if (h.pos || h.dir) return false;
        for (auto b : bits) if (b) return false;
        return true;
    }
    uint8_t visible() const {
        int s = 2*head[0].pos+head[0].dir;
        for (int j=0; j<3; ++j) s = 2*s+parity(9*j,9);
        return static_cast<uint8_t>(s);
    }
};
int main() {
    Tree tree;
    std::vector<uint8_t> states;
    do {
        states.push_back(tree.visible());
        tree.step();
    } while (!tree.blank());
    // Minimize the period by removing prime factors when the shorter word tiles it.
    size_t period = states.size(), left = period;
    auto repeats = [&](size_t p) {
        for (size_t j=p; j<states.size(); ++j)
            if (states[j] != states[j-p]) return false;
        return true;
    };
    for (size_t f=2; f<=left; ++f) {
        if (left % f) continue;
        while (left % f == 0) left /= f;
        while (period % f == 0 && repeats(period/f)) period /= f;
    }
    std::cout << "full " << states.size() << " visible " << period << "\n";
}
