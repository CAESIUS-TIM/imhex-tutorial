#include <stdio.h>
#include <string.h>
#include <sys/ptrace.h>

int main(int argc, char **argv) {
    if (ptrace(PTRACE_TRACEME, 0, NULL, NULL) == -1) {
        puts("debugger detected");
        return 1;
    }
    if (argc != 2) {
        puts("DENIED");
        return 1;
    }
    if (strcmp(argv[1], "let-me-in") == 0) {
        puts("ACCESS GRANTED");
        return 0;
    }
    puts("DENIED");
    return 1;
}
