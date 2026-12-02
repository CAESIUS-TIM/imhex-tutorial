# Crackme 1, Statically

> Week 3 · ~90 min · Prerequisites: [Recovering Structures and Contracts](10-ghidra-structures.md)

## What you will learn

- Recover a hardcoded key from strings, disassembly, and decompiler output.
- Explain how `strcmp` becomes a conditional branch and which path is success.
- Patch the conditional jump in ImHex so any single argument is accepted.
- Search a candidate list against an FNV-1a hash with a small Rust program.

Safety: only analyze software you own or are authorized to test. Use an isolated VM for unknown samples. `crackme1` is course-owned, source-provided, and harmless.

## Why it matters

This is the first end-to-end static solve: find the check, understand it, change the outcome, and prove the change. The key is trivial, but the workflow applies to licence checks, feature gates, and validators. The patch teaches a discipline that survives later chapters: understand the branch before changing bytes, preserve the original, and verify with a command rather than a screenshot. The hash exercise adds a technique for checks that compare a digest instead of plaintext.

## Background

### From strcmp to a branch

`crackme1` requires one argument and compares `argv[1]` with `REV_IS_FUN_2026` using `strcmp`. `strcmp` returns zero on equality, negative when the first string sorts lower, and positive otherwise. The compiler only needs equal versus not equal.

At `-O0`, the key address sits in a stack slot. The code calls `strcmp`, executes `test eax,eax`, then `jne`. `test` sets the zero flag when `eax` is zero. The `jne` branches away on “not equal” and falls through to `puts("ACCESS GRANTED")` on a match.

Two patches are possible:

- Replace the two-byte conditional jump with `90 90` (`NOP`). Execution always falls through to success, so any single argument is accepted, including the real key.
- Change `jne` (`0x75`) to `je` (`0x74`). Equal inputs now fail and unequal inputs succeed. The real key stops working.

The first is the clearer demonstration: it removes the decision instead of reversing it and does not depend on flag polarity.

### File offsets and why the patch offset varies

A file patch uses the file offset, not Ghidra’s virtual address. For an ELF section:

```text
file_offset = section_file_offset + (virtual_address - section_virtual_address)
```

In this non-PIE build, `.text` has virtual address `0x401050` and file offset `0x1050`, so the delta is zero: virtual address `0x401190` maps to file offset `0x1190`. That is a property of this link, not a rule. A PIE build or different linker script changes the mapping.

The branch bytes are `75 11`: opcode `0x75` (`jne`) and displacement `0x11`. The next instruction is at `0x401192`, so the target is `0x4011a3`, the failure block. Replacing both bytes with `90 90` removes the branch and leaves the next instruction in place.

### What FNV-1a adds

Some checks hash the input and compare a digest. FNV-1a 32-bit starts at `0x811C9DC5`, XORs each byte, and multiplies by `0x01000193` modulo 2^32. You cannot decrypt the hash, but you can hash candidates from a small dictionary and compare.

The Rust program below does that. It is not how `crackme1` is solved — that key is visible through `strcmp` — but it is the technique for hash-based targets such as `crackme2`. A candidate search works only if the answer is in the list.

## Walkthrough

### Find the key

```bash
make labs
strings -a -t x labs/build/crackme1 | grep -E 'DENIED|REV_IS_FUN_2026|ACCESS GRANTED'
```

Expected:

```text
    2004 DENIED
    200b REV_IS_FUN_2026
    201b ACCESS GRANTED
```

These are file offsets. `.rodata` has file offset `0x2000` and virtual address `0x402000`, so the key at `0x200b` is at virtual address `0x40200b`. Ghidra and `objdump` show that address.

```bash
objdump -d --no-show-raw-insn labs/build/crackme1 | sed -n '/<main>:/,/^$/p'
```

Relevant part of this build:

```text
  40116c: movq   $0x40200b,-0x8(%rbp)
  40117f: mov    -0x8(%rbp),%rdx
  401189: call   401040 <strcmp@plt>
  40118e: test   %eax,%eax
  401190: jne    4011a3 <main+0x5d>
  401192: mov    $0x40201b,%edi
  401197: call   401030 <puts@plt>
  4011a3: mov    $0x402004,%edi
  4011a8: call   401030 <puts@plt>
```

The key is loaded at `0x40116c`, passed to `strcmp`, and the result is tested at `0x40118e`. The `jne` skips the `ACCESS GRANTED` address; the failure block loads `DENIED`. In Ghidra, this appears as a `strcmp` call and an `if (iVar1 == 0)`.

### Plan the patch

Copy first and keep the original.

```bash
cp labs/build/crackme1 labs/build/crackme1-patched
chmod +x labs/build/crackme1-patched
```

Open the copy in ImHex, jump to file offset `0x1190`, switch to edit mode, replace `75 11` with `90 90`, and save. The goto and edit controls are covered in [ImHex as a Workspace](04-imhex-tour.md).

If your build differs, find the branch by context: search for `85 c0 75` (`test eax,eax; jne`) near the `strcmp` call, or convert Ghidra’s address using the section mapping. The displacement may change; only the two-byte instruction must become `90 90`.

Verify the bytes:

```bash
xxd -g1 -s 0x118a -l 16 labs/build/crackme1-patched
```

Expected: `75 11` at `0x1190`–`0x1191` is now `90 90`.

```text
0000118a: b2 fe ff ff 85 c0 90 90 bf 1b 20 40 00 e8 94 fe
```

Surrounding bytes depend on the compiler; the branch must be gone and the next instruction must still start immediately after it.

### Verify behaviour

```bash
./labs/build/crackme1-patched wrong
./labs/build/crackme1-patched REV_IS_FUN_2026
./labs/build/crackme1-patched
```

Expected:

```text
ACCESS GRANTED
ACCESS GRANTED
DENIED
```

The third command has no argument, so the earlier `argc != 2` check still fails. The patch changes the key comparison, not the argument-count gate.

```bash
./labs/build/crackme1 wrong
./labs/build/crackme1 REV_IS_FUN_2026
```

Expected: `DENIED`, then `ACCESS GRANTED`.

### Search a hash candidate list in Rust

This complete program embeds an FNV-1a target and a candidate list, then prints the match. It uses only `std`, reads no files, and is deterministic.

```rust
fn fnv1a32(bytes: &[u8]) -> u32 {
    let mut hash = 0x811c9dc5u32;
    for &byte in bytes {
        hash ^= byte as u32;
        hash = hash.wrapping_mul(0x01000193);
    }
    hash
}

fn main() {
    // FNV-1a 32 of the real key, recovered from a hash-based check.
    const TARGET: u32 = 0xD7E1_63FC;

    let candidates = [
        "let-me-in",
        "imhex-rocks",
        "frida-rocks",
        "capstone-rocks-2026",
        "wrong",
        "REV_IS_FUN_2026",
    ];

    let mut checked = 0usize;
    for candidate in candidates {
        checked += 1;
        if fnv1a32(candidate.as_bytes()) == TARGET {
            println!("match: {candidate}");
            println!("fnv1a32: 0x{TARGET:08X}");
        }
    }
    println!("checked {checked} candidates");
}
```

Expected:

```text
match: REV_IS_FUN_2026
fnv1a32: 0xD7E163FC
checked 6 candidates
```

The decoys show the search does not print the first entry. A real target’s candidates would come from strings, a wordlist, or format-specific values.

## Lab

Work from the repository root.

1. Build and confirm the original behaviour.

   ```bash
   make labs
   ./labs/build/crackme1 REV_IS_FUN_2026
   ./labs/build/crackme1 wrong
   ```

   Expected: `ACCESS GRANTED`, then `DENIED`.

2. Recover the key and confirm its section.

   ```bash
   strings -a -t x labs/build/crackme1 | grep 'REV_IS_FUN_2026'
   readelf -S labs/build/crackme1 | grep -E '\.text|\.rodata'
   ```

   Expected: file offset `0x200b`, with `.rodata` at address offset `0x2000`.

3. In Ghidra, locate `main`, the key, the `strcmp` call, and the branch after `test eax,eax`. Record the branch as an anchor.

4. Compute the branch’s file offset from the section headers and verify it with `xxd`. This build gives `0x1190`; a rebuild may differ.

5. Copy to `crackme1-patched`, open the copy in ImHex, and replace the two-byte jump with `90 90`. Save and confirm with `xxd`.

6. Run the patched binary with a wrong key, the real key, and no argument. Expected: `ACCESS GRANTED`, `ACCESS GRANTED`, `DENIED`.

7. Explain why NOPing accepts any single argument, and why `jne`→`je` would reject the real key.

8. Optional: run the Rust program and confirm the candidate search.

## Checkpoint

1. Why does `test eax,eax` followed by `jne` send a wrong key to `DENIED`?

<details><summary>Answer</summary>
A wrong key makes `strcmp` return non-zero. `test` clears the zero flag, so `jne` jumps to the failure block. Equality returns zero, sets the flag, and the branch is not taken, so execution falls through to success.
</details>

2. What does `90 90` do, and why does the patched binary still deny no arguments?

<details><summary>Answer</summary>
The two `NOP`s remove the conditional branch, so execution always reaches the `ACCESS GRANTED` path. The earlier `argc != 2` check is a separate gate and still fails before the comparison when no argument is supplied.
</details>

3. A branch is at `0x401190`; `.text` has virtual address `0x401050` and file offset `0x1050`. What is the file offset, and why can it differ elsewhere?

<details><summary>Answer</summary>
It is `0x1050 + (0x401190 - 0x401050) = 0x1190`. The delta comes from the section headers and link layout; PIE, linker scripts, and alignment can change it, so compute it per binary.
</details>

4. What is the difference between NOPing and changing `jne` to `je`?

<details><summary>Answer</summary>
NOPing removes the decision, so every single argument reaches `ACCESS GRANTED`. Changing to `je` reverses it: the real key goes to `DENIED`, while wrong keys succeed.
</details>

5. When is an FNV candidate search useful, and what is its limitation?

<details><summary>Answer</summary>
It helps when the binary compares a hash with a constant and the key is likely in a small known set. It only finds a preimage present in the list; it does not invert the hash or handle arbitrary keys.
</details>

## Troubleshooting

**`strings` does not show the key contiguously.** The compiler may split or inline it, especially with optimisation. Search `.rodata` bytes in ImHex or inspect immediate values in the decompiler. This `-O0` build is contiguous, so a miss usually means a different or stripped binary.

**The Ghidra address does not match the file offset.** Ghidra shows virtual addresses and may rebase a PIE. Use `readelf -S` to get the section address and offset, then apply the mapping. Do not patch at the virtual address unless you have confirmed the mapping.

**The patched binary denies, crashes, or will not run.** You patched the wrong offset, overwrote the `strcmp` call, or lost execute permission. Restore from the copy, compare bytes around the branch, change only the two branch bytes, and run `chmod +x`.

## Further reading

- [Ghidra project site](https://ghidra-sre.org/) — decompiler and navigation documentation.
- [ImHex documentation](https://docs.werwolv.net/) — hex editing, patches, navigation.
- [NationalSecurityAgency/ghidra on GitHub](https://github.com/NationalSecurityAgency/ghidra) — source and releases.
