/* Enumerate the unlabelled six-input orbits meeting a chosen prefix.
   Input from orbit_scan.py. Only the states matching the prefix need storage. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <inttypes.h>

enum { MAX_EDGES = 78 };
static int vertex[MAX_EDGES], next_edge[MAX_EDGES][2];
static int read_edge(int m) {
    int x;
    if (scanf("%d", &x) != 1 || x < 0 || x >= m) exit(2);
    return x;
}
int main(void) {
    int m, count;
    if (scanf("%d%d", &m, &count) != 2 || m < 1 || m > MAX_EDGES || count < 1) return 2;
    for (int i = 0; i < m; ++i) {
        vertex[i] = read_edge(m);
        next_edge[i][0] = read_edge(m);
        next_edge[i][1] = read_edge(m);
    }
    const int prefix = read_edge(m);
    const int size = m*m*m;
    uint64_t *period = calloc(size, sizeof(*period));
    int *members = malloc(size*sizeof(*members));
    if (!period || !members) return 3;
    for (int k = 0; k < count; ++k) {
        int x = read_edge(m), y = read_edge(m), z = read_edge(m);
        int start = (x*m+y)*m+z;
        if (!period[start]) {
            int a = prefix, b = prefix, c = prefix, d = x, e = y, f = z;
            int n = 0;
            uint64_t steps = 0;
            do {
                if (a == prefix && b == prefix && c == prefix) {
                    if (n >= size) return 4;
                    members[n++] = (d*m+e)*m+f;
                }
                int v = vertex[a];
                int hit = (v == vertex[b]) | (v == vertex[c]) | (v == vertex[d])
                        | (v == vertex[e]) | (v == vertex[f]);
                int g = next_edge[a][hit];
                a = b; b = c; c = d; d = e; e = f; f = g;
                ++steps;
            } while (a != prefix || b != prefix || c != prefix || d != x || e != y || f != z);
            for (int i = 0; i < n; ++i) period[members[i]] = steps;
        }
        printf("%" PRIu64 "\n", period[start]);
    }
    free(period);
    free(members);
    return 0;
}
