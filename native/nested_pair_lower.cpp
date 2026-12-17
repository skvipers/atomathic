// R789. Exhaustive lower bound for two batches, at most two wrong readings.
// See docs/logic/NESTED_PAIR_LOWER.md for the model and each rejection rule.
// Requires a 64-bit C++17 compiler with unsigned 128-bit integer support.
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <stdexcept>
#include <string>
#include <vector>

using namespace std;
using U = unsigned long long;
using V = __uint128_t;
static_assert(sizeof(U) == 8);

// A, F, L are the selected first-batch masks (31, 32, 64 bits).
// Their sizes are a, f, l. The second batch has budget b, the first costs k.
int a, f, l, b, k;
bool basic = false;
U nodes[31];            // supports of upper directions on the 64 early adjacent pairs
U bins[33], keep[33];   // bins before and after removing individually probed leaves
V col[128], deltaV[64]; // R760 columns S_j and adjacent differences
int cnt(U x) {
    return __builtin_popcountll(x);
}
int pc(V x) {
    return cnt(U(x)) + cnt(U(x >> 64));
}
int wt(U x) {
    return cnt(x) + cnt(x >> 32);
}
V low(V x) {
    return x & -x;
}
int first(V d) {
    return U(d) ? __builtin_ctzll(U(d)) : 64 + __builtin_ctzll(U(d >> 64));
}

struct Stats {
    U upper = 0, weighted = 0, packed = 0, adjacent = 0, survivors = 0;
    void add(Stats s) {
        upper += s.upper;
        weighted += s.weighted;
        packed += s.packed;
        adjacent += s.adjacent;
        survivors += s.survivors;
    }
    void show() const {
        printf("upper %llu weighted %llu packed %llu adjacent %llu survivors %llu\n", upper,
               weighted, packed, adjacent, survivors);
    }
} stats;

// A moving interval on a dyadic shell can only be distinguished by leaf cuts.
bool cuts(U d, int m) {
    int prev = 0;
    while (d) {
        int i = __builtin_ctzll(d) + 1;
        if (i - prev > b + 1) return false;
        prev = i;
        d &= d - 1;
    }
    return m - prev <= b;
}
bool ok_leaf(U L) {
    for (int m = 16; m > b; m >>= 1) {
        U d = ((L >> (2 * m)) | (L >> (3 * m))) & ((1ull << m) - 1);
        if (!cuts(d, m)) return false;
    }
    return true;
}

// A run of unhit neighbors creates extra endpoints within the same branch.
int fee[33], base[33];
inline int penalty(U edges, U unhit) {
    if (!unhit || !edges) return 0;
    U near = edges & ((unhit << 1) | (unhit >> 1));
    int q = 1;
    while (near) {
        int i = __builtin_ctzll(near);
        int right = __builtin_ctzll(~((unhit >> i) >> 1));
        int left = __builtin_clzll(~((unhit << (63 - i)) << 1));
        q = max(q, (left + 1) * (right + 1));
        near &= near - 1;
    }
    return q > 1 ? 32 - __builtin_clz(q - 1) : 0;
}

// An exact fallback when the minimal conflict list exceeds the fast 128-row table.
// Every branch chooses a probe from the same uncovered conflict.
bool solve_large(vector<V> &cl, int b, V exclude = 0) {
    if (cl.empty()) return true;
    if (!b) return false;
    V pack = 0, sel = cl.front() & ~exclude;
    int hits = 0, mn = pc(sel);
    for (V d : cl) {
        d &= ~exclude;
        int n = pc(d);
        if (n < mn) {
            mn = n;
            sel = d;
        }
        if (!d) return false;
        if (!(d & pack)) {
            pack |= d;
            if (++hits > b) return false;
        }
    }
    for (V d = sel; d; d &= d - 1) {
        V bit = low(d);
        vector<V> next;
        for (V e : cl)
            if (!(bit & e)) next.push_back(e);
        if (solve_large(next, b - 1, exclude)) return true;
        exclude |= bit;
    }
    return false;
}

// In the fast solver each bit of 'left' represents a pair of rows that still
// coincide. A probe with a superset of the remaining conflicts can be skipped.
struct Hitting {
    V conflict[128], incidence[128], touch[128];
    int n;
    void build() {
        fill(begin(incidence), end(incidence), V(0));
        for (int i = 0; i < n; i++)
            for (V z = conflict[i]; z; z &= z - 1)
                incidence[first(z)] |= V(1) << i;
        for (int i = 0; i < n; i++) {
            V m = 0;
            for (V z = conflict[i]; z; z &= z - 1)
                m |= incidence[first(z)];
            touch[i] = m;
        }
    }
    bool solve(V left, int remain) {
        if (!left) return true;
        V sel = conflict[first(left)];
        int spare = remain;
        for (V v = left; v;) {
            if (--spare < 0) return false;
            v &= ~touch[first(v)];
        }
        V options[128];
        int nopt = 0;
        for (V v = sel; v; v &= v - 1) {
            V rest = left & ~incidence[first(v)];
            bool skip = false;
            for (int i = 0; i < nopt; i++) {
                if (!(options[i] & ~rest)) {
                    skip = true;
                    break;
                }
                if (!(rest & ~options[i])) options[i--] = options[--nopt];
            }
            if (!skip) options[nopt++] = rest;
        }
        for (int i = 0; i < nopt; i++)
            if (solve(options[i], remain - 1)) return true;
        return false;
    }
};
Hitting table;
struct InputMask {
    V d;
    int next;
};
vector<InputMask> masks;

// An arbitrary packet given to --check can leave thousands of rows together.
// Avoid materializing a quadratic list for such a class. Adjacent rows in a
// sort by the current projection expose a collision unless all are distinct.
bool implicit_cover(const V *rows, int h, int budget, V chosen) {
    vector<V> order(rows, rows + h);
    sort(order.begin(), order.end(), [chosen](V x, V y) {
        return (x & chosen) != (y & chosen) ? (x & chosen) < (y & chosen) : x < y;
    });
    V shortest = 0, occupied = 0;
    int credits = budget;
    for (int i = 1; i < h; i++) {
        V diff = order[i] ^ order[i - 1];
        if (diff & chosen) continue;
        if (!shortest || pc(diff) < pc(shortest)) shortest = diff;
        if (!(diff & occupied)) {
            occupied |= diff;
            if (--credits < 0) return false;
        }
    }
    if (!shortest) return true;
    for (V z = shortest; z; z &= z - 1)
        if (implicit_cover(rows, h, budget - 1, chosen | low(z))) return true;
    return false;
}

// Each pairwise XOR lists all probes distinguishing those two versions.
// Supersets of earlier clauses are redundant. Greedy disjoint packs only
// reject. A positive answer always comes from a covering set.
bool feasible(V *rows, int h) {
    if (h <= b + 1) return true;
    if (h > (1 << b)) return false;
    if (h > 512) {
        int adjacent = 0;
        for (int i = 0; i < h; i++) {
            V row = rows[i];
            U leaves = U(row >> 64);
            if (!row || (cnt(leaves) == 1 && row == deltaV[__builtin_ctzll(leaves)]))
                adjacent++;
        }
        return adjacent <= b + 1 && implicit_cover(rows, h, b, 0);
    }
    masks.clear();
    int head[129];
    fill(begin(head), end(head), -1);
    int highest = 0;
    for (int i = 1; i < h; i++)
        for (int j = 0; j < i; j++) {
            V d = rows[i] ^ rows[j];
            int w = pc(d);
            highest = max(highest, w);
            masks.push_back({d, head[w]});
            head[w] = int(masks.size()) - 1;
        }
    vector<V> cl;
    table.n = 0;
    V pack = 0;
    int hits = 0;
    for (int j = 1; j <= highest; j++)
        for (int p = head[j]; p >= 0; p = masks[p].next) {
            V v = masks[p].d;
            if (!(pack & v)) {
                pack |= v;
                if (++hits > b) return false;
            }
            bool good = true;
            for (int i = 0; i < table.n; i++)
                if ((table.conflict[i] & v) == table.conflict[i]) {
                    good = false;
                    break;
                }
            if (!good) continue;
            if (table.n < 128)
                table.conflict[table.n++] = v;
            else
                cl.push_back(v);
        }
    table.build();
    if (!table.solve(table.n == 128 ? ~V(0) : (V(1) << table.n) - 1, b)) return false;
    if (cl.empty()) return true;
    cl.insert(cl.begin(), begin(table.conflict), end(table.conflict));
    return solve_large(cl, b);
}

// Optional independent replay in nested_pair_lower.py. The replay receives
// only the first packet, the answer to it, and the second packet budget.
bool audit = false;
bool list_packets = false;
U omitted_upper = 0; // R794: omit two upper registers and test only designated branches
void rejection(V first_packet, V row) {
    if (!audit) return;
    V answer = first_packet & row;
    printf("reject %d %016llx%016llx %016llx%016llx\n", b, U(first_packet >> 64),
           U(first_packet), U(answer >> 64), U(answer));
}

// Group all 8129 rows by the actual first response. Only classes larger
// than b+1 need a search, since one can always separate h distinct rows
// by h-1 binary probes. Start with the largest classes.
struct Groups {
    V rows[8129];
    int code[128], slot[8129], order[8130], pending[8129];
    int16_t num[1 << 20], head[1 << 20], prev[128];
    bool check(U A, U L, U F) {
        V q = V(A) | (V(F) << 31) | (V(L) << 64);
        if (k > 20) throw logic_error("first batch too wide");
        int size = 1 << k;
        fill(num, num + size, 0);
        fill(head, head + size, -1);
        for (int i = 0; i < 128; i++) {
            int y = 0, shift = 0;
            for (V d = q; d; d &= d - 1)
                y |= int(bool(col[i] & low(d))) << shift++;
            code[i] = y;
            prev[i] = head[y];
            head[y] = i;
        }
        int n = 0;
        num[0] = 1;
        for (int i = 1; i < 128; i++)
            for (int j = 0; j < i; j++) {
                int y = code[i] ^ code[j];
                if (++num[y] == b + 2) slot[n++] = y;
            }
        int maxh = 0;
        for (int i = 0; i < n; i++)
            maxh = max(maxh, int(num[slot[i]]));
        fill(order, order + maxh + 1, -1);
        for (int i = 0; i < n; i++) {
            int h = num[slot[i]];
            pending[i] = order[h];
            order[h] = i;
        }
        for (int h = maxh; h > b + 1; h--)
            for (int r = order[h]; r >= 0; r = pending[r]) {
                int y = slot[r], w = 0;
                if (!y) rows[w++] = 0;
                for (int i = 0; i < 128; i++) {
                    for (int t = head[code[i] ^ y]; t > i; t = prev[t])
                        rows[w++] = col[i] ^ col[t];
                }
                if (w != h) throw logic_error("incomplete group");
                if (!feasible(rows, w)) {
                    rejection(q, rows[0]);
                    return false;
                }
            }
        return true;
    }
} groups;

// R794. Test the complete classes containing the clean row, an early d,
// a K or a P. All preceding bounds depend only on such classes. The
// remaining classes will be ignored, even when they cannot be separated.
bool check_focus(V packet) {
    V sig[128], tested[165]; // 1 + 64 + 33 + (3+5+9+17+33)
    int bucket[256], prev[128], n = 0;
    fill(begin(bucket), end(bucket), -1);
    auto hash_code = [](V key) { return ((U(key) + 221 * U(key >> 64)) * 0x9E3779B97F4A7C15ULL) >> 56; };
    for (int i = 0; i < 128; i++) {
        sig[i] = col[i] & packet;
        int h = hash_code(sig[i]);
        prev[i] = bucket[h];
        bucket[h] = i;
    }
    auto branch = [&](int u, int v) {
        V y = sig[u] ^ sig[v];
        for (int t = 0; t < n; t++)
            if (tested[t] == y) return true;
        tested[n++] = y;
        int h = 0;
        if (!y) groups.rows[h++] = 0;
        for (int i = 0; i < 128; i++) {
            V target = sig[i] ^ y;
            for (int j = bucket[hash_code(target)]; j > i; j = prev[j])
                if (sig[j] == target) groups.rows[h++] = col[i] ^ col[j];
        }
        if (feasible(groups.rows, h)) return true;
        rejection(packet, y);
        return false;
    };
    for (int v = 0; v <= 32; v++)
        if (!branch(32 + v, (96 + v) % 128)) return false;
    for (int m = 32; m >= 2; m >>= 1)
        for (int v = 0; v <= m; v++)
            if (!branch(2 * m + v, (3 * m + v) % 128)) return false;
    for (int s = 1; s <= 64; s++)
        if (!branch(s - 1, s)) return false;
    return branch(0, 0);
}

vector<V> candidates[33];
V drows[33][8129];
int dcount[33];

// Registers varying on the adjacent subset, plus mandatory final directions.
V useful(U d, bool clean, U F = 0) {
    V any = V((d >> 32) & ~F) << 31, all = clean ? V(0) : ~V(0);
    for (U z = d; z; z &= z - 1) {
        V sel = deltaV[__builtin_ctzll(z)];
        any |= sel;
        all &= sel;
    }
    return any & ~all;
}

// Extra cost for collisions outside the useful probes of each adjacent class.
// The masks from prepare() now use the actual L and F. Collect the exact
// rows too, so expensive decisions can start with these specific classes.
bool slack(U A, U L, U F) {
    V q = V(A) | (V(F) << 31) | (V(L) << 64);
    for (int j = 0; j <= a; j++) {
        U d = keep[j];
        int c = cnt((d >> 32) & F);
        dcount[j] = 0;
        if (!d) continue;
        int budget = b + int(j != 0) + c - wt(d);
        V relevant = useful(d, j == 0, F);
        V y = j ? deltaV[__builtin_ctzll(d)] & q : 0;
        V extra = 0;
        V *rows = drows[j];
        int &h = dcount[j];
        for (V r : candidates[j]) {
            if ((r & q) != y) continue;
            for (int i = 0; i < h; i++) {
                V mask = rows[i] ^ r;
                if (!(mask & (relevant | extra))) {
                    if (--budget < 0) return false;
                    extra |= mask;
                }
            }
            rows[h++] = r;
        }
    }
    return true;
}

// A pair of rows with XOR diff and OR avoid remains in this response class
// while added probes avoid the OR. Keep only a subset for fast rejection.
struct Event {
    V diff, avoid;
};
vector<Event> events(const V *rows, int h, V relevant, int limit) {
    vector<Event> prep[17], out;
    for (int i = 1; i < h; i++)
        for (int j = 0; j < i; j++) {
            V diff = rows[i] ^ rows[j];
            if (!(diff & relevant) && pc(diff) <= 16)
                prep[pc(diff)].push_back({diff, rows[i] | rows[j]});
        }
    for (int t = 1; t <= 16; t++)
        for (Event z : prep[t]) {
            bool skip = false;
            for (Event v : out)
                if (!(v.diff & ~z.diff) && !(v.avoid & ~z.avoid)) {
                    skip = true;
                    break;
                }
            if (!skip) out.push_back(z);
            if (int(out.size()) == limit) return out;
        }
    return out;
}

struct Pack {
    U all, noF, offL[64], offF[32], cross[64], alive;
    void init(const vector<Event> &data) {
        *this = {};
        for (int i = 0; i < int(data.size()); i++) {
            U bit = 1ull << i;
            all |= bit;
            U l = U(data[i].avoid >> 64);
            U f = U(data[i].avoid) >> 31;
            if (!f) noF |= bit;
            for (; l; l &= l - 1)
                offL[__builtin_ctzll(l)] |= bit;
            for (; f; f &= f - 1)
                offF[__builtin_ctzll(f)] |= bit;
            for (int j = 0; j <= i; j++)
                if (data[i].diff & data[j].diff) {
                    cross[i] |= 1ull << j;
                    cross[j] |= bit;
                }
        }
    }
    void selectL(U L) {
        alive = all;
        for (; L; L &= L - 1)
            alive &= ~offL[__builtin_ctzll(L)];
    }
    int pack(U left) const {
        int q = 0;
        while (left) {
            left &= ~cross[__builtin_ctzll(left)];
            q++;
        }
        return q;
    }
    bool fits(U F, int free) const {
        U left = alive;
        for (; F; F &= F - 1)
            left &= ~offF[__builtin_ctzll(F)];
        while (left) {
            if (--free < 0) return false;
            left &= ~cross[__builtin_ctzll(left)];
        }
        return true;
    }
};
Pack packs[33];
U lastL;
bool okL;
bool prepared;
// Freeze A and cache up to 64 conflicts per bin. A smaller later bin has
// a subset of the useful probes, so any retained certificate remains valid.
void prepare(U A) {
    prepared = true;
    int P[128], bucket[128];
    U sig[128];
    fill(begin(bucket), end(bucket), -1);
    for (int j = 0; j < 128; j++) {
        U s = U(col[j]) & A;
        sig[j] = s;
        int z = (s * 0x9E3779B97F4A7C15ULL) >> 57;
        P[j] = bucket[z];
        bucket[z] = j;
    }
    for (int j = 0; j <= a; j++) {
        U d = bins[j];
        auto &rows = candidates[j];
        rows.clear();
        if (!d) {
            packs[j] = {};
            continue;
        }
        U y = j ? U(deltaV[__builtin_ctzll(d)]) & A : 0;
        if (!y) rows.push_back(0);
        for (int i = 0; i < 128; i++) {
            U s = U(sig[i]) ^ y;
            int z = (s * 0x9E3779B97F4A7C15ULL) >> 57;
            for (int t = bucket[z]; t > i; t = P[t]) {
                if (U(sig[t]) != s) continue;
                rows.push_back(col[t] ^ col[i]);
            }
        }
        packs[j].init(events(rows.data(), int(rows.size()), useful(d, j == 0), 64));
    }
    lastL = ~U(0);
}
// With leaves fixed, events without a final direction cannot disappear
// in the rest of the first batch. Reserve that amount of the second budget.
bool pushL(U L) {
    lastL = L;
    int need = 0;
    for (int j = 0; j <= a; j++) {
        U d = keep[j];
        if (!d) continue;
        Pack &s = packs[j];
        s.selectL(L);
        int delta = max(fee[j], s.pack(s.alive & s.noF));
        int up = b + int(j != 0);
        if (cnt(d) + delta > up) return okL = false;
        base[j] = wt(d) + delta;
        need += max(0, base[j] - up);
        if (need > f) return okL = false;
    }
    return okL = true;
}
bool quick(U A, U L, U F) {
    if (!prepared) prepare(A);
    if (lastL != L) pushL(L);
    if (!okL) return false;
    for (int j = 0; j <= a; j++) {
        U d = keep[j];
        if (!d) continue;
        int budget = b + int(j != 0) + cnt((d >> 32) & F) - wt(d);
        if (!packs[j].fits(F, budget)) return false;
    }
    return true;
}
void check(U A, U L, U F) {
    for (int j = 0; j <= a; j++) {
        U d = keep[j];
        int c = cnt((d >> 32) & F);
        if (base[j] - c > b + int(j != 0)) return;
    }
    stats.weighted++;
    if (!quick(A, L, F) || !slack(A, L, F)) return;
    stats.packed++;
    for (int j = 0; j <= a; j++) {
        if (!feasible(drows[j], dcount[j])) {
            // --focus --audit reports the exclusions after stats.adjacent only.
            if (!omitted_upper) rejection(V(A) | (V(F) << 31) | (V(L) << 64), drows[j][0]);
            return;
        }
    }
    stats.adjacent++;
    if (omitted_upper) {
        if (!check_focus(V(A) | (V(F) << 31) | (V(L) << 64))) return;
    } else if (!groups.check(A, L, F)) return;
    stats.survivors++;
    if (list_packets) {
        // R790 exports a conventional bit mask, with register T in bit T-1.
        V word = V(A) | (V(F) << 31) | (V(L) << 63);
        printf("packet %d %016llx%016llx\n", b, U(word >> 64), U(word));
    } else if (stats.survivors <= 4) {
        printf("solution b=%d U=%llx L=%llx F=%llx\n", b, A, L, F);
        fflush(stdout);
    }
}
int fneed[33], deficit[33], idx[64];
// Enumerate final-direction cuts in increasing order. When there are just
// enough cuts to meet the deficits, each remaining one must hit a deficit.
void choose_final(U A, U L, U F, int h, int pos, int need) {
    if (!h) {
        if (pos + b >= 32) check(A, L, F);
        return;
    }
    int lo = max(pos + 1, 33 - h * (b + 1));
    int hi = min(33 - h, pos + b + 1);
    for (int s = lo; s <= hi; s++) {
        int j = idx[s + 31];
        bool hit = fneed[j] > 0 && !(L & (1ull << (s + 31)));
        if (!hit && need == h) continue;
        fneed[j] -= hit;
        choose_final(A, L, F | (1ull << (s - 1)), h - 1, s, need - hit);
        fneed[j] += hit;
    }
}

// Restrict conflict generation to the first 33 vertices. Here T >= 16
// directions and the last 32 leaves are silent. All events are stored
// by the selected 15-bit prefix of A. The prefix limit records which
// conflicts can no longer be removed by future leaf choices.
struct Low {
    uint32_t off[32]{}, pref[33]{}, cross[32]{};
    int j = 0;
    int hits(uint32_t L, int pos) const {
        uint32_t m = pref[pos];
        for (; L; L &= L - 1)
            m &= ~off[__builtin_ctz(L)];
        int cnt = 0;
        while (m) {
            m &= ~cross[__builtin_ctz(m)];
            cnt++;
        }
        return cnt;
    }
};
vector<Low> lowtable[32768];
bool built[32768];
void low_init(int Q) {
    built[Q] = true;
    U left = ~U(0), part[16];
    int h = cnt(Q);
    for (int j = 14; j >= 0; j--)
        if (Q & (1 << j)) {
            part[h--] = left & nodes[j];
            left &= ~nodes[j];
        }
    part[0] = left;
    for (int j = 0; j <= cnt(Q); j++) {
        U d = part[j];
        if (!d) continue;
        U y = j ? U(deltaV[__builtin_ctzll(d)]) & Q : 0;
        V rows[529];
        int nr = 0;
        if (!y) rows[nr++] = 0;
        for (int i = 1; i <= 32; i++)
            for (int k = 0; k < i; k++) {
                V r = col[i] ^ col[k];
                if ((U(r) & Q) != y) continue;
                rows[nr++] = r;
            }
        auto ev = events(rows, nr, useful(d, j == 0), 32);
        int n = int(ev.size());
        if (!n) continue;
        lowtable[Q].emplace_back();
        Low &lp = lowtable[Q].back();
        lp.j = j;
        for (int i = 0; i < n; i++) {
            uint32_t e = uint32_t(ev[i].avoid >> 64);
            for (int p = e ? 32 - __builtin_clz(e) : 0; p <= 32; p++)
                lp.pref[p] |= 1u << i;
            for (; e; e &= e - 1)
                lp.off[__builtin_ctz(e)] |= 1u << i;
            for (int t = 0; t < n; t++)
                if (ev[i].diff & ev[t].diff) lp.cross[i] |= 1u << t;
        }
    }
}
inline bool low_check(U A, U L, int h, int pos, int need_now) {
    int q = A & 32767;
    if (!built[q]) low_init(q);
    int left = 2 * h + f - need_now;
    // With no spare credit every remaining leaf must remove two units.
    if (left == 0) pos = 32;
    for (auto &lp : lowtable[q]) {
        if (!lp.pref[pos]) continue;
        int j = lp.j;
        U d = bins[j] & ~L;
        if (!d) continue;
        int more = lp.hits(uint32_t(L), pos);
        left -= max(0, more - max(0, b + int(j != 0) - wt(d)));
        if (left < 0) return false;
    }
    return true;
}

// Visit the 32 residues. A residue can supply the low leaf, the high
// leaf or both. Each chosen leaf reduces one raw deficit by at most 1 or 2.
void choose_leaves(U A, U L, int h, int pos, int need_now) {
    if (need_now > 2 * h + f) return;
    if (!basic && h >= 2 && l >= 3 && !low_check(A, L, h, pos, need_now)) return;
    if (!h) {
        if (pos + b < 32 || (!basic && !ok_leaf(L))) return;
        int need = 0;
        for (int j = 0; j <= a; j++) {
            U d = keep[j] = bins[j] & ~L;
            int up = b + int(j != 0);
            if (cnt(d) > up) return;
            fee[j] = j && !basic ? penalty(d, keep[0]) : 0;
            base[j] = wt(d) + fee[j];
            need += max(0, base[j] - up);
            if (need > f) return;
        }
        if (prepared && !pushL(L)) return;
        int total = 0;
        for (int j = 0; j <= a; j++)
            total += fneed[j] = max(0, base[j] - b - int(j != 0));
        choose_final(A, L, 0, f, 0, total);
        return;
    }
    int lo = max(pos + 1, 33 - h * (b + 1));
    int hi = min(32, pos + b + 1);
    for (int s = lo; s <= hi; s++) {
        U bit = 1ull << (s - 1);
        int i = idx[s - 1], j = idx[s + 31];
        int save = deficit[i];
        if (need_now - min(1, save) <= 2 * (h - 1) + f) {
            deficit[i] = max(0, save - 1);
            choose_leaves(A, L | bit, h - 1, s, need_now - min(1, save));
            if (h >= 2) {
                int prev = deficit[j];
                deficit[j] = max(0, prev - 2);
                choose_leaves(A, L | bit | (bit << 32), h - 2, s,
                              need_now - min(1, save) - min(2, prev));
                deficit[j] = prev;
            }
            deficit[i] = save;
        }
        int prev = deficit[j];
        if (need_now - min(2, prev) <= 2 * (h - 1) + f) {
            deficit[j] = max(0, prev - 2);
            choose_leaves(A, L | (bit << 32), h - 1, s, need_now - min(2, prev));
            deficit[j] = prev;
        }
    }
}
// Process the laminar supports deepest first. Each selected support
// fixes one bin after all its selected descendants have been removed.
void choose_upper(int i, int h, U left, U A, int need) {
    int q = wt(left);
    // h upper arrows remain to be included
    if (need + max(0, q - b - h * (b + 1)) > 2 * l + f) return;
    if (!h) {
        bins[0] = left;
        stats.upper++;
        prepared = false;
        for (int i = 0; i <= a; i++) {
            deficit[i] = max(0, wt(bins[i]) - b - int(i != 0));
            for (U d = bins[i]; d; d &= d - 1)
                idx[__builtin_ctzll(d)] = i;
        }
        choose_leaves(A, 0, l, 0, need + deficit[0]);
        return;
    }
    for (int j = i; j >= h - 1; j--) {
        if (omitted_upper & (1ull << j)) continue;
        U taken = left & nodes[j];
        int w = wt(taken);
        if (need + max(0, w - b - 1) > 2 * l + f) continue;
        bins[h] = taken;
        choose_upper(j - 1, h - 1, left ^ taken, A | (1ull << j), need + max(0, w - b - 1));
    }
}

// Bits 0..62 are direction registers T=1..63, bit 63 is unused.
// Bits 64..127 are leaf registers T=64..127.
void initialize() {
    nodes[0] = 3;
    for (int m = 2; m <= 16; m *= 2)
        for (int r = 0; r < m; r++)
            for (int s = 2 * m + r; s < 64; s += m)
                nodes[m + r - 1] |= 1ull << s;
    for (int j = 0; j < 128; j++) {
        for (int t = 1; t < 64; t++) {
            int m = 1 << (31 - __builtin_clz(t)), x = j % (2 * m);
            if (t == 1 ? j == 1 : (j > 2 * m && t - m < x && x <= t)) col[j] |= V(1) << (t - 1);
        }
        for (int s = 1; s <= 64; s++)
            if (s <= j && j < s + 64) col[j] |= V(1) << (63 + s);
    }
    for (int j = 0; j < 64; j++) {
        deltaV[j] = col[j] ^ col[j + 1];
        for (int t = 0; t < 31; t++)
            if (((nodes[t] >> j) & 1) != ((deltaV[j] >> t) & 1)) throw logic_error("adjacency");
        if (j >= 32 && (deltaV[j] ^ col[j + 64] ^ col[(j + 65) % 128]) != (V(1) << (j - 1)))
            throw logic_error("late copy");
    }
    vector<V> masks{0};
    for (int i = 1; i < 128; i++)
        for (int j = 0; j < i; j++)
            masks.push_back(col[i] ^ col[j]);
    sort(masks.begin(), masks.end());
    if (adjacent_find(masks.begin(), masks.end()) != masks.end())
        throw logic_error("duplicate row");
}

int read_number(const char *s, int lo, int hi) {
    char *end = nullptr;
    long x = strtol(s, &end, 10);
    if (!*s || *end || x < lo || x > hi) throw invalid_argument("argument out of range");
    return int(x);
}

// Check a particular first batch directly, bypassing first-stage enumeration.
void check_first(int argc, char **argv) {
    if (argc < 4 || argc > 23)
        throw invalid_argument("use --check second_budget T1 ... Tk, 1 <= k <= 20");
    b = read_number(argv[2], 1, 26);
    k = argc - 3;
    V first_batch = 0;
    for (int i = 3; i < argc; i++) {
        int t = read_number(argv[i], 1, 127);
        first_batch |= V(1) << (t - int(t < 64));
    }
    if (pc(first_batch) != k) throw invalid_argument("duplicate register");
    bool ok =
        groups.check(U(first_batch) & 0x7fffffffull, U(first_batch >> 64), U(first_batch) >> 31);
    puts(ok ? "feasible" : "impossible");
}

int main(int argc, char **argv) try {
    initialize();
    if (argc == 2 && string(argv[1]) == "--columns") {
        for (V v : col)
            printf("%016llx%016llx\n", U(v >> 64), U(v));
        return 0;
    }
    if (argc >= 2 && string(argv[1]) == "--check") {
        check_first(argc, argv);
        return 0;
    }
    if (argc >= 2 && string(argv[1]) == "--focus") {
        if (argc < 5) throw invalid_argument("use --focus T1 T2 cost [first_b [last_b]]");
        int u = read_number(argv[2], 1, 31), v = read_number(argv[3], 1, 31);
        if (u == v) throw invalid_argument("duplicate register");
        omitted_upper = (1ull << (u - 1)) | (1ull << (v - 1));
        printf("focus excluding %d %d\n", u, v);
        argc -= 3;
        argv += 3;
    }
    while (argc >= 2 && (string(argv[1]) == "--audit" || string(argv[1]) == "--basic" ||
                         string(argv[1]) == "--list")) {
        if (string(argv[1]) == "--audit")
            audit = true;
        else if (string(argv[1]) == "--list")
            list_packets = true;
        else
            basic = true;
        argc--;
        argv++;
    }
    if (argc > 4) throw invalid_argument("use [--audit] [--basic] [--list] cost [first_b [last_b]]");
    int cost = argc > 1 ? read_number(argv[1], 15, 26) : 24;
    int first_b = argc > 2 ? read_number(argv[2], 1, cost - 1) : 1;
    int last_b = argc > 3 ? read_number(argv[3], first_b, cost - 1) : cost - 1;
    Stats total;
    printf("cost %d b %d..%d\n", cost, first_b, last_b);
    for (b = first_b; b <= last_b; b++) {
        k = cost - b;
        int minf = 32 / (b + 1);
        stats = {};
        for (f = minf; f <= k - minf; f++) {
            for (l = minf; l <= k - f; l++) {
                a = k - f - l;
                if ((a + 1) * (b + 1) + f + 2 * l < 97) continue;
                U prior = stats.survivors;
                choose_upper(30, a, ~U(0), 0, 0);
                if (list_packets) {
                    printf("profile %d %d %d %d %llu\n", b, a, f, l, stats.survivors - prior);
                    fflush(stdout);
                }
            }
        }
        printf("b %d ", b);
        stats.show();
        total.add(stats);
        fflush(stdout);
    }
    printf("total ");
    total.show();
    return total.survivors && !list_packets ? 1 : 0;
} catch (const exception &e) {
    fprintf(stderr, "%s\n", e.what());
    return 2;
}
