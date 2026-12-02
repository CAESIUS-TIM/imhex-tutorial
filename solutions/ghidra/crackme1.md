# Ghidra worksheet: crackme1

This is a reference worksheet, not a recorded Ghidra session. Ghidra was not installed
in the environment used to build this repository; the anchors below were verified with
`nm`, `objdump`, `strings` and direct execution. Addresses change when the binary is
rebuilt.

## Import and analyze

1. Create a non-shared project and import `labs/build/crackme1` (ELF, x86-64).
2. Accept the default analysis options.
3. Open the program in CodeBrowser.

## Anchors

| Anchor | Value in this build | How to find it |
|---|---|---|
| Entry/main | `main` at `0x401146` | Symbol Tree > Functions > `main` |
| Key string | `REV_IS_FUN_2026` at `0x40200b` | Search > For Strings |
| Success string | `ACCESS GRANTED` | Search > For Strings, cross-reference |
| Failure string | `DENIED` | Search > For Strings, cross-reference |
| Comparison | call to `strcmp@plt` | Decompiler `strcmp(argv[1], key)` |
| Branch to patch | `jne` at file offset `0x1190` (`75 11`) | Listing / ImHex; NOP to accept any input |

## Expected decompiler shape

```text
if (argc != 2) {
    puts("DENIED");
    return 1;
}
if (strcmp(argv[1], "REV_IS_FUN_2026") == 0) {
    puts("ACCESS GRANTED");
    return 0;
}
puts("DENIED");
return 1;
```

The exact variable names and line layout are Ghidra's choices; the comparison and the
two branch targets are the stable facts.

## Verification

Before relying on a Ghidra address, confirm the bytes in ImHex or with:

```bash
objdump -d -M intel labs/build/crackme1 | sed -n '/<main>:/,/^$/p'
./labs/build/crackme1 REV_IS_FUN_2026
./labs/build/crackme1 wrong
```

Expected: `ACCESS GRANTED` and `DENIED`. The NOP patch is exercised in chapter 22.
