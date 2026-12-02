/* Minimal PE32+ fixture for the PE comparison lab.
 * Built without a C runtime: the entry point calls ExitProcess directly.
 * Source is course-owned; no third-party code or data.
 */
__declspec(dllimport) void __stdcall ExitProcess(unsigned int code);

static const char message[] = "hello, pe";

int mainCRTStartup(void) {
    (void)message;
    ExitProcess(0);
    return 0;
}
