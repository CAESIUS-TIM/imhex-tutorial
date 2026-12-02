# Bypass crackme3_antidebug's PTRACE_TRACEME check.
# The breakpoint is on the PLT entry, before the syscall wrapper runs; returning
# zero from it makes the program believe it is not being traced.
set pagination off
set confirm off
set debuginfod enabled off

break ptrace@plt
commands
    silent
    return (long)0
    continue
end

run let-me-in
