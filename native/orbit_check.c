/* Independent replay in fixed slots. The state stores one vertex mask per edge.
   Count directional corner packets by the starting slot, including the seam. */
#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>

typedef struct { uint32_t mask; int next[2]; } Edge;
static Edge edges[78];
static int read_id(int limit) {
    int a;
    return scanf("%d", &a) == 1 && a >= 0 && a < limit ? a : -1;
}

int main(void) {
    int m = read_id(79);
    if (m < 1) return 1;
    for (int i = 0; i < m; ++i) {
        int v = read_id(27), s = read_id(m), h = read_id(m);
        if (v < 0 || s < 0 || h < 0) return 1;
        edges[i] = (Edge){1u << v, {s, h}};
    }
    int start[6], q[6];
    for (int i = 0; i < 6; ++i) {
        start[i] = q[i] = read_id(m);
        if (q[i] < 0) return 1;
    }
    uint64_t counts[6][78] = {{0}}, first[6][78] = {{0}}, second[6][78] = {{0}};
    uint64_t round = 0;
    do {
        for (int i = 0; i < 6; ++i) {
            int id = q[i];
            Edge e = edges[id];
            /* If a corner is at the head, three equal inputs force three equal exits. */
            if (e.next[0] == e.next[1] && q[(i+1)%6] == id && q[(i+2)%6] == id) {
                if (!counts[i][id]) first[i][id] = 6*round+i+1;
                if (counts[i][id] == 1) second[i][id] = 6*round+i+1;
                ++counts[i][id];
            }
            uint32_t others = 0;
            for (int j = 0; j < 6; ++j) if (j != i) others |= edges[q[j]].mask;
            q[i] = e.next[(e.mask & others) != 0];
        }
        ++round;
    } while (q[0] != start[0] || q[1] != start[1] || q[2] != start[2] ||
             q[3] != start[3] || q[4] != start[4] || q[5] != start[5]);
    printf("%" PRIu64 "\n", round*6);
    for (int i = 0; i < 6; ++i) for (int j = 0; j < m; ++j) if (counts[i][j])
        printf("%d %d %" PRIu64 " %" PRIu64 " %" PRIu64 "\n",
               i, j, counts[i][j], first[i][j], second[i][j]);
}
