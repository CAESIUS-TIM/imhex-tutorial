# Binary Patching

> Week 6 · ~90 min · Prerequisites: [Crackme 1, Statically](11-crackme-static.md)

## What you will learn

- Distinguish a file patch from a live memory patch and predict what each one affects.
- Replace a conditional branch with NOPs and invert a short jump without changing instruction size.
- Repair a container checksum after editing a payload byte.
- Verify a patch by behaviour and by re-reading the bytes, and restore the original safely.

## Why it matters

Patching is the moment static analysis becomes proof. You claim the program compares your input with a hardcoded key; a two-byte change that makes every input succeed demonstrates that you understood the branch, the calling convention and the file layout. It also teaches caution: a patch that works in a debugger disappears when the process exits, while a patch written to disk survives but can invalidate a CRC, a signature or a self-check. Security work needs both kinds of change, and needs the discipline to back up, verify and restore.

> **Safety.** Only patch software you own or are explicitly authorized to test. Work on copies, keep a backup, and use an isolated VM for anything you did not build. `crackme1` and the CDB samples in this course are synthetic and benign.

## Background

A running program is a set of memory mappings, not a file. When the kernel loads `crackme1`, it maps the executable's segments at addresses chosen by the ELF program headers. Under GDB you can write to those mappings, but the change lives only in that process; restart and the original bytes return. ImHex edits the file on disk, so the change persists across runs, but the process must be restarted to see it, and any integrity check that covers those bytes will now fail.

x86-64 conditional jumps use a one-byte opcode plus a one-byte signed displacement when the target is within range:

```text
74 cb   JE  rel8    jump if equal          (ZF = 1)
75 cb   JNE rel8    jump if not equal      (ZF = 0)
EB cb   JMP rel8    unconditional short jump
90      NOP
```

`JE` and `JNE` are both two bytes, so swapping `74` for `75` keeps every following instruction at the same address. NOPing the opcode and its displacement is also length-preserving: the CPU simply falls through to the next instruction. Longer jumps use `0F 84`/`0F 85` with a four-byte displacement, and there the same idea applies with different byte counts. Changing instruction length in the middle of a function shifts everything after it and usually crashes.

Compilers commonly emit a comparison followed by a jump:

```text
call strcmp
test eax,eax
jne  denied
```

`strcmp` returns zero on equality. The caller tests the result and jumps away when it is non-zero. To accept any input, the safest minimal patch is to NOP the `jne` so execution always reaches the success path. Inverting the branch to `je` is a different statement: equal input would then be rejected and unequal input accepted, which is not "accept anything". Choose the patch that expresses the behaviour you actually want.

File offsets are not virtual addresses. In these non-PIE lab binaries `.text` is mapped at `0x401040` and stored at file offset `0x1040`, so the two differ by the same `0x400000` for this build. Do not bake that relationship into a script: use the byte pattern and the surrounding string references as anchors, because a rebuild, a different compiler, or a PIE build will move everything.

Finally, containers may carry checksums. The CDB format ends with a little-endian CRC32 computed over every byte before the trailer. ImHex will happily let you edit a payload byte; it does not know that the last four bytes are a CRC. Behavioural verification and checksum verification are separate steps.

## Walkthrough

Disassemble the unmodified binary and look at the comparison:

```bash
objdump -d -M intel labs/build/crackme1 | sed -n '/<main>:/,/^$/p'
```

The relevant part on the authoring build is:

```text
401189: e8 b2 fe ff ff        call   401040 <strcmp@plt>
40118e: 85 c0                 test   eax,eax
401190: 75 11                 jne    4011a3 <main+0x5d>
401192: bf 1b 20 40 00        mov    edi,0x40201b
401197: e8 94 fe ff ff        call   401030 <puts@plt>
40119c: b8 00 00 00 00        mov    eax,0x0
4011a1: eb 0f                 jmp    4011b2 <main+0x6c>
4011a3: bf 04 20 40 00        mov    edi,0x402004
4011a8: e8 83 fe ff ff        call   401030 <puts@plt>
```

The bytes at the jump are `75 11`: `JNE` with displacement `0x11`, which skips the `ACCESS GRANTED` block and lands on the `DENIED` path. The test instruction immediately before it is `85 c0`, the two-byte encoding of `test eax,eax`. The three-byte sequence `85 c0 75` is a useful anchor, but it is not unique in every binary; confirm that the following displacement lands on a `puts` call associated with the failure string, and confirm the success string nearby.

The patch is `90 90` in place of `75 11`. The conditional disappears and control always falls through to the success path.

## Lab

Work from the repository root. You will patch a copy of `crackme1` in place, verify it, then restore the original.

1. Back up the binary and confirm the baseline:

   ```bash
   cp labs/build/crackme1 /tmp/crackme1.orig
   ./labs/build/crackme1 wrong
   ```

   ```text
   DENIED
   ```

2. Find the anchor in the file and print its offset. Do not assume the offset from this chapter:

   ```bash
   python3 - <<'PY'
   b = open("labs/build/crackme1", "rb").read()
   i = b.find(b"\x85\xc0\x75")
   print(f"anchor at file offset 0x{i:x}: {b[i:i+4].hex()}")
   PY
   ```

   ```text
   anchor at file offset 0x118e: 85c07511
   ```

   The offset will differ if your binary was rebuilt with another compiler or flags. The four bytes should still show a `test` followed by a short `jne`.

3. Open `labs/build/crackme1` in ImHex. Use Search → Find (or `Ctrl+F`) in **Hex** mode for `85 C0 75 11`, and confirm that the following bytes look like a call to `puts`. Select the `75 11` pair immediately after `85 c0` and overwrite it with `90 90`. Type the hex over the selection, or use Edit → Fill twice with value `0x90`; the exact menu label varies by ImHex version. Save with `Ctrl+S` and confirm the overwrite prompt if one appears.

4. Verify both the bytes and the behaviour:

   ```bash
   python3 - <<'PY'
   b = open("labs/build/crackme1", "rb").read()
   i = b.find(b"\x85\xc0")
   print("after patch:", b[i:i+4].hex())
   PY
   ./labs/build/crackme1 wrong
   ./labs/build/crackme1 REV_IS_FUN_2026
   ```

   ```text
   after patch: 85c09090
   ACCESS GRANTED
   ACCESS GRANTED
   ```

5. Restore the original and prove the change is gone:

   ```bash
   cp /tmp/crackme1.orig labs/build/crackme1
   ./labs/build/crackme1 wrong
   ```

   ```text
   DENIED
   ```

6. Now repair a checksum. Copy the v1 container, open the copy `/tmp/cdb-edit.cdb` in ImHex (not the repository file), change the `player` value from 100 to 101 at offset `0x1d`, save, and let the existing parser report the damage:

   ```bash
   cp src/assets/samples/cdb-v1.cdb /tmp/cdb-edit.cdb
   ./labs/build/cdb_tool read /tmp/cdb-edit.cdb
   ```

   ```text
   CDB1 version=1 flags=1 entries=3 timestamp=1735689600
   player u32 101
   mode str campaign
   seed blob DEADBEEF
   crc=0x288E03D8 BAD
   ```

   The stored CRC is the original v1 trailer; the edited payload no longer matches it.

7. Recompute the trailer. The CRC covers bytes `[0, len-4)`, and the trailer is the last four bytes, little-endian:

   ```bash
   python3 - <<'PY'
   import struct, zlib
   p = "/tmp/cdb-edit.cdb"
   b = bytearray(open(p, "rb").read())
   crc = zlib.crc32(b[:-4]) & 0xffffffff
   b[-4:] = struct.pack("<I", crc)
   open(p, "wb").write(b)
   print(f"new trailer 0x{crc:08X}")
   PY
   ./labs/build/cdb_tool read /tmp/cdb-edit.cdb
   ```

   ```text
   new trailer 0xBDFED74D
   CDB1 version=1 flags=1 entries=3 timestamp=1735689600
   player u32 101
   mode str campaign
   seed blob DEADBEEF
   crc=0xBDFED74D ok
   ```

   The exact CRC changes if you edit a different byte. What must stay constant is the rule: compute over everything except the trailer, write four bytes little-endian, and do not resize the file.

## Checkpoint

1. Why is NOPing the `jne` better than changing it to `je` when the goal is "accept any input"?
   <details><summary>Answer</summary>
   NOP removes the conditional, so control always falls through to the success block for every input. Changing `jne` to `je` reverses the test: equal input would be rejected and unequal input accepted, which is not the stated goal.
   </details>

2. What happens to the displacement byte when you replace `75 11` with `90 90`, and why does that not shift later instructions?
   <details><summary>Answer</summary>
   Both forms are two bytes. The displacement `0x11` is discarded along with the opcode, and the next instruction remains at the same address. Instruction length is preserved, so no addresses after the patch move.
   </details>

3. Why does `cdb_tool` still report `BAD` if you repair the file but then edit another byte?
   <details><summary>Answer</summary>
   The CRC covers every byte before the trailer. Any later edit changes the input to the CRC, so the stored trailer no longer matches. Repair must be the last write before verification.
   </details>

4. A file patch and a GDB memory patch both change `jne` to `nop`. Which survives a restart, and which can affect an already running process?
   <details><summary>Answer</summary>
   The file patch survives a restart but only takes effect when the binary is loaded again. The GDB patch affects the current process immediately and is lost when that process exits.
   </details>

5. Why search for `85 C0 75` instead of hardcoding `0x1190`?
   <details><summary>Answer</summary>
   Addresses and file offsets change with compiler version, optimisation, PIE settings and linked libraries. The instruction pattern plus its surrounding strings is a stable anchor; the numeric offset is only valid for one build.
   </details>

## Troubleshooting

- **ImHex will not save, or saves somewhere unexpected.** The file may be read-only, or the provider may be a read-only view. Check permissions with `ls -l labs/build/crackme1`, copy to `/tmp` if needed, and make sure you opened the file rather than a memory-backed view.
- **The patched program crashes or prints nothing.** You patched the wrong occurrence of the anchor, changed a displacement byte instead of the opcode, or shifted code. Restore from `/tmp/crackme1.orig`, disassemble again, and select exactly the two bytes after `85 c0`.
- **`cdb_tool` still says `BAD` after the repair script.** The CRC was computed over the wrong range. Use `b[:-4]`, not the whole file, and write with `struct.pack("<I", ...)`; a big-endian write or an accidental size change will also fail.

## Further reading

- [ImHex documentation](https://docs.werwolv.net/) — editing, patches and saving providers.
- [Intel Software Developer's Manual](https://www.intel.com/content/www/us/en/developer/articles/technical/intel-sdm.html) — instruction encodings for `Jcc`, `JMP` and `NOP`.
- [GDB documentation](https://sourceware.org/gdb/documentation/) — the memory-patching counterpart used in the dynamic chapters.
