#include <stdio.h>
#include <string.h>

/* Deliberately simple for the first static-analysis lab. */
int main(int argc, char **argv) {
    if (argc != 2) {
        puts("DENIED");
        return 1;
    }
    const char *key = "REV_IS_FUN_2026";
    if (strcmp(argv[1], key) == 0) {
        puts("ACCESS GRANTED");
        return 0;
    }
    puts("DENIED");
    return 1;
}
