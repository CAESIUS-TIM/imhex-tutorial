#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Exported so Frida can resolve it by name. */
int check_license(const char *candidate) {
    return candidate != NULL && strcmp(candidate, "frida-rocks") == 0;
}

int main(void) {
    const char *candidate = getenv("LICENSE");
    if (check_license(candidate)) {
        puts("LICENSE OK");
        return 0;
    }
    puts("DENIED");
    return 1;
}
