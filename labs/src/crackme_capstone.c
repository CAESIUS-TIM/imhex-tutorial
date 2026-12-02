#include <stdint.h>
#include <stdio.h>
#include <string.h>

static uint32_t fnv1a32(const char *s) {
    uint32_t hash = 2166136261u;
    while (*s) {
        hash ^= (unsigned char)*s++;
        hash *= 16777619u;
    }
    return hash;
}

int main(int argc, char **argv) {
    if (argc != 2) {
        puts("DENIED");
        return 1;
    }
    /* FNV1A32("capstone-rocks-2026") */
    const uint32_t expected = 0x5E1AA944u;
    if (fnv1a32(argv[1]) == expected) {
        puts("ACCESS GRANTED");
        return 0;
    }
    puts("DENIED");
    return 1;
}
