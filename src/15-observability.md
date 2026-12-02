# Observability: strace, ltrace, /proc and LD_PRELOAD

> Week 4 · ~90 min · Prerequisites: [GDB Automation and Memory Patching](14-gdb-scripting.md)

## What you will learn

- Follow file and network activity with `strace` and library calls with `ltrace`.
- Read a process's memory map and open file descriptors from `/proc/<pid>`.
- Interpose a libc function with `LD_PRELOAD` and `dlsym(RTLD_NEXT, ...)`.
- Corroborate source, static strings, and runtime evidence for a benign sample.

## Why it matters

A debugger answers "what is this instruction doing"; observability tools answer "what is this program touching". Triage starts with file writes, sockets, and loaded libraries; those stay concrete when code is stripped or packed. `/proc` gives the same information without a tracer, which matters when `ptrace` is blocked. `LD_PRELOAD` logs or alters a library call without editing the binary and bridges to Frida.

## Background

### Three layers of evidence

`strace` reports system calls such as `openat`, `write`, `socket`, and `connect`. It sees the kernel boundary, so it works on stripped binaries and shows calls made by libraries. `ltrace` reports calls into shared libraries such as `fopen` and `connect`; it is closer to source-level behavior but depends on PLT tracing and can be confused by optimized or static code. `/proc` exposes kernel state without a tracer.

A `connect` syscall proves a network attempt, a library `connect(3, ...)` line proves the wrapper ran, and `/proc/<pid>/maps` names the file behind a mapping. `strings` only proves a literal exists somewhere in the file, not that it is used.

`strace -f` follows threads and children. `-e trace=file,network` limits output; add `write` for payload bytes. `-s 200` raises the string limit, `-tt` adds timestamps, and `-o` writes to a file. On this machine `strace` and `ltrace` are not installed; install them with your package manager, for example `sudo pacman -S strace ltrace` on Arch or `sudo apt install strace ltrace` on Debian/Ubuntu.

### /proc

`/proc/<pid>/maps` lists memory regions with permissions, offsets, inode, and backing path; the executable's `r-xp` mapping is where code runs, and `rw-p` anonymous regions are heap and stack. `/proc/<pid>/fd` contains symlinks: 0 is stdin, 1 stdout, 2 stderr, and higher numbers are files, sockets, or pipes. `readlink` resolves one. These files exist only while the process lives and are subject to permissions.

### LD_PRELOAD

The dynamic loader resolves symbols in this order: the executable, preloaded objects from `LD_PRELOAD`, then normal dependencies. A preloaded shared object that defines `connect` therefore intercepts calls before libc's version. Inside the shim, `dlsym(RTLD_NEXT, "connect")` finds the next definition, so the shim can log and then call the real function. Compile with `-shared -fPIC` and load with `LD_PRELOAD=/absolute/path/shim.so`.

Interposition is not universal. Static binaries have no dynamic loader. Programs that issue raw syscalls bypass libc entirely. Setuid binaries ignore `LD_PRELOAD` for security, and some runtimes call syscalls through their own stubs. Treat a missing log as evidence about the mechanism, not proof that nothing happened.


Only observe software you own or are explicitly authorized to test. `malware_like` is benign, its source is in `labs/src/malware_like.c`, and its fake C2 name is in the reserved `.invalid` TLD. Run unknown samples only in an isolated VM without real credentials or shared networks.

## Walkthrough

`malware_like` is small enough to read completely. The source shows one `fopen`/`fputs`/`fclose`, one `socket`, one `connect` to `127.0.0.1:9`, one `sleep(1)`, and five `puts` calls. The fake C2 string is printed but never resolved:

```bash
sed -n '17,44p' labs/src/malware_like.c
```

```text
FILE *f = fopen("labs/build/malware_like.tmp", "w");
addr.sin_port = htons(9);
inet_pton(AF_INET, "127.0.0.1", &addr.sin_addr);
printf("stage 3: contacting %s (no DNS)\n", fake_c2);
if (connect(fd, (struct sockaddr *)&addr, sizeof(addr)) == 0)
```

Strings corroborate the source and give IOCs without running anything:

```bash
strings -a labs/build/malware_like | grep -E 'stage|c2\.|127\.0\.0\.1|malware_like'
```

```text
c2.example.invalid
stage 1: initializing
labs/build/malware_like.tmp
stage 2: wrote labs/build/malware_like.tmp
127.0.0.1
stage 3: contacting %s (no DNS)
stage 4: localhost connection accepted
stage 4: localhost connection refused
stage 5: done
```

The dynamic symbol table confirms the entry points:

```bash
nm -D labs/build/malware_like | grep -E ' U (connect|fopen|fwrite|sleep|socket)'
```

```text
                 U connect@GLIBC_2.2.5
                 U fopen@GLIBC_2.2.5
                 U fwrite@GLIBC_2.2.5
                 U sleep@GLIBC_2.2.5
                 U socket@GLIBC_2.2.5
```

### Observe `/proc` while the sample runs

The sample sleeps for one second, a short window. Start it in the background, capture its PID, and read the map and descriptor table before it exits:

```bash
./labs/build/malware_like > /tmp/ml.out 2>&1 &
pid=$!
sleep 0.4
head -8 /proc/$pid/maps
ls -l /proc/$pid/fd
wait $pid
cat /tmp/ml.out
```

Representative output on this machine:

```text
00401000-00402000 r-xp 00001000 00:25 14587609  .../labs/build/malware_like
00c8e000-00cb0000 rw-p 00000000 00:00 0          [heap]
7f1a51000000-7f1a51024000 r--p 00000000 ...     /usr/lib/libc.so.6
lr-x------ 1 user user 64 ... 0 -> pipe:[2120786]
l-wx------ 1 user user 64 ... 1 -> /tmp/ml.out
```

The `r-xp` mapping is the code region, and libc shows where library calls resolve. This snapshot happened after the temporary file closed, so only standard descriptors appear; take it earlier, or break inside `fopen`, to see the extra one.

### Log `connect` with LD_PRELOAD

Create a shim that prints the destination and then calls the real function:

```bash
cat > /tmp/connect_log.c <<'EOF'
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>

typedef int (*connect_fn)(int, const struct sockaddr *, socklen_t);

int connect(int fd, const struct sockaddr *addr, socklen_t len) {
    static connect_fn real_connect;
    if (!real_connect)
        real_connect = (connect_fn)dlsym(RTLD_NEXT, "connect");
    if (addr && addr->sa_family == AF_INET) {
        const struct sockaddr_in *in = (const struct sockaddr_in *)addr;
        char ip[INET_ADDRSTRLEN];
        inet_ntop(AF_INET, &in->sin_addr, ip, sizeof ip);
        fprintf(stderr, "[shim] connect fd=%d to %s:%u\n", fd, ip, ntohs(in->sin_port));
    }
    return real_connect(fd, addr, len);
}
EOF
gcc -shared -fPIC -O2 -o /tmp/connect_log.so /tmp/connect_log.c -ldl
LD_PRELOAD=/tmp/connect_log.so ./labs/build/malware_like
```

Observed output:

```text
[shim] connect fd=3 to 127.0.0.1:9
stage 1: initializing
stage 2: wrote labs/build/malware_like.tmp
stage 3: contacting c2.example.invalid (no DNS)
stage 4: localhost connection refused
stage 5: done
```

The shim logs the connection, while the program's own messages show the write and the refused connection. The fake C2 name never appears in a DNS lookup because `inet_pton` parses the numeric address directly.

### If strace is installed

On a machine with `strace`, this command shows the file and network activity directly:

```bash
strace -f -e trace=file,network,write -s 200 ./labs/build/malware_like
```

The trace is not available on this machine, so the following is the expected shape, not an observed transcript; kernel versions and libc wrappers change the details:

```text
openat(AT_FDCWD, "labs/build/malware_like.tmp", O_WRONLY|O_CREAT|O_TRUNC, 0666) = 3
write(3, "course sample: no harmful payload\n", 34) = 34
socket(AF_INET, SOCK_STREAM, IPPROTO_IP) = 3
connect(3, {sa_family=AF_INET, sin_port=htons(9), sin_addr=inet_addr("127.0.0.1")}, 16) = -1 ECONNREFUSED (Connection refused)
```

The first two lines prove the file write; the `connect` line proves the localhost:9 attempt. `ltrace -e 'fopen+connect+sleep' ./labs/build/malware_like` would show the library-level equivalents when available.

## Lab

Work from the repository root. The sample and its source are part of the course.

1. Read `labs/src/malware_like.c`. List every external effect in order: file, socket, sleep, output. Identify which are visible in `strings` and which are not.
2. Run `strings` and `nm -D` as in the walkthrough. Record the file path, the numeric address, the port, and the fake C2 name.
3. Start the sample in the background and capture `/proc/<pid>/maps` and `/proc/<pid>/fd` before it exits. Explain why the temporary file descriptor may be missing.
4. Use GDB to catch the `connect` syscall:

   ```bash
   gdb -q -batch -ex 'set pagination off' -ex 'set debuginfod enabled off' \
     -ex 'catch syscall connect' -ex 'run' \
     -ex 'info registers rdi rsi rdx' -ex 'x/4xb $rsi' -ex 'continue' \
     ./labs/build/malware_like
   ```

   Expected evidence: `rdi = 3`, `rsi` points at a `sockaddr_in` beginning `02 00 00 09`, and the second `continue` reports the syscall return. `02 00` is `AF_INET`; `00 09` is port 9 in network byte order.
5. Break on `fopen` and `fwrite` to observe the write path:

   ```bash
   gdb -q -batch -ex 'set pagination off' -ex 'set debuginfod enabled off' \
     -ex 'break fopen' -ex 'run' -ex 'x/s $rdi' \
     -ex 'break fwrite' -ex 'continue' \
     -ex 'info registers rdi rsi rdx' -ex 'x/s $rdi' -ex 'continue' \
     ./labs/build/malware_like
   ```

   Expected: the path `labs/build/malware_like.tmp`, then a 34-byte write of `course sample: no harmful payload\n`.
6. Build and run the `LD_PRELOAD` shim exactly as shown. Confirm the destination `127.0.0.1:9`. Then unset `LD_PRELOAD` and show that the log line disappears.
7. If `strace` is installed, run the trace command and find the `openat`, `write`, `socket`, and `connect` lines. If it is not installed, say so explicitly and use steps 4–6 as the runtime evidence.
8. Write an IOC list for the file path, IP address, port, and fake domain. Mark which came from static strings and which from runtime observation.

Deliverable: a table of indicator, value, source (`strings`, `strace`, `/proc`, shim), and confidence.

## Checkpoint

1. What is the difference between what `strace` and `ltrace` observe?
2. Why can `/proc/<pid>/fd` show a socket as a symlink, and why does the number change?
3. How does a preloaded `connect` function reach the real libc implementation?
4. Why would `LD_PRELOAD` fail to log a syscall made by a statically linked binary?
5. Why is `c2.example.invalid` not evidence of real command-and-control traffic?

<details><summary>Answer</summary>

1. `strace` sees system calls at the kernel boundary, including library-issued ones. `ltrace` sees shared-library calls from the program, so it is closer to library behavior but can miss raw syscalls or static code.
2. Each open descriptor is a symlink; a socket appears as `socket:[inode]`. Numbers are per-process slots, so the same socket can be 3 or 4.
3. The shim is loaded before libc and defines the same symbol. `dlsym(RTLD_NEXT, "connect")` finds the next definition, libc's implementation, which it calls after logging.
4. A static binary contains its own libc and never uses the dynamic loader, so `LD_PRELOAD` is not consulted. Direct syscall instructions bypass libc even in dynamic binaries.
5. `.invalid` is reserved never to resolve. It is a teaching placeholder; the real connection is loopback `127.0.0.1`.

</details>

## Troubleshooting

- **`strace: command not found`.** The tool is not installed. Install `strace` and `ltrace` with your package manager, or use the GDB `catch syscall` and `break fopen` fallbacks in the lab. Do not report a failed trace as evidence about the sample.
- **`/proc/<pid>/maps: No such file or directory`.** The process already exited, or the PID was reused. Start the sample again and capture within its one-second sleep, or stop it in GDB before reading `/proc`.
- **The `LD_PRELOAD` shim never logs anything.** Check that the path is absolute, the binary is dynamically linked (`file` and `ldd`), and the symbol name matches. Setuid binaries ignore preloads, and a static binary cannot load one; confirm with `ldd ./labs/build/malware_like`.

## Further reading

- [GDB documentation](https://sourceware.org/gdb/documentation/) — `catch syscall`, breakpoints on library functions, and register inspection.
- [ImHex documentation](https://docs.werwolv.net/) — static inspection of strings and data before running a sample.
- [System V ABI on OSDev](https://wiki.osdev.org/System_V_ABI) — calling convention background for the shim and GDB registers.
