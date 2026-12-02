# ImHex as a Workspace

> Week 1 · ~90 min · Prerequisites: [Bits, Bytes and Integers](02-data.md), [CPU, Memory and x86-64](03-asm.md)

## What you will learn

- Explain ImHex's provider model and how it differs from opening a file in a text editor.
- Navigate the hex view, data inspector and bookmarks to annotate an unknown file.
- Track byte edits as patches, revert them safely, and compare two versions.
- Save a project that preserves bookmarks and patches, and locate the YARA, disassembler and data-processor views.

## Why it matters

A hex editor shows bytes; a workspace shows relationships. ImHex keeps the raw file, your
annotations, patches and the pattern you are developing in one place. Once a file is larger
than a screen, you need to jump between a header, a length field and its data without
losing your place. Projects make the work reproducible, and a diff answers "what changed?"
faster than comparing offsets by hand. This chapter builds habits used by every later lab.

## Background

### Providers are data sources

ImHex does not edit a file directly. It opens a *provider*: an abstraction over bytes with
a name, size and read/write capabilities. A normal open creates a file provider; other
providers expose a raw disk, memory dump or running process, depending on platform and
build. The provider selector above the hex view names the source. Check it first when data
looks wrong: two providers can show different bytes at the same offset.

Course labs use file providers. The on-disk file is not rewritten just because the view
changed, which makes exploratory patching safe: change a byte, inspect the result, undo
before saving.

### The views you will use

```text
view             purpose
---------------  -------------------------------------------------------------
Hex view         raw bytes, selection, address navigation, editing
Data inspector   selected bytes as integers, floats, strings, timestamps
Pattern data     structured output from a .hexpat parser (weeks 2+)
Bookmarks        named offsets or ranges you want to return to
Patches          list of modified bytes and their original values
Diff             side-by-side or offset comparison of two providers
YARA             scan the current provider with YARA rules (chapter 24)
Disassembler     decode executable bytes as instructions (chapter 3)
Data processor   read-only transformations and measurements over a selection
```

The data inspector tests interpretations. Select four bytes, switch between `u16`, `u32`,
signed/unsigned and both endiannesses; the correct reading usually matches a length, count
or plausible string size. It shows candidates, not a format.

### Patches, saving and projects

Edits are tracked as patches. The Patches view lists changed bytes with original and
current values and can revert them. Saving the provider writes patched bytes to the file;
saving a *project* writes workspace metadata (providers, bookmarks, patches, pattern,
layout) to a `.hexproj`. Confusing the two loses work.

A project does not embed the file's bytes. It records where the provider came from and
the overlay of your annotations and patches. If you move the sample or the project, the
provider path may no longer resolve. Keep projects and samples in stable locations, or
reopen the file and reapply the project's patches when prompted.

### Diff, YARA and the other tools

Diff compares two providers and highlights changed regions. Use it on `cdb-v1` and
`cdb-v2`: version, timestamp, entry count and tags differ, so the structural change is
obvious. YARA scans the provider with pasted or loaded rules; chapter 24 makes them
durable. The disassembler is a quick check before Ghidra. The data processor applies
read-only operations such as hashing or entropy to a selection.

Menu labels and panel placement change between ImHex releases. The concepts above are
stable; if a label differs in your 1.38.x build, use the closest matching item. This
course names the view rather than promising an exact menu path.

## Walkthrough

Open the small CDB1 container and annotate its three regions. The header is `0x00`–`0x13`,
the entries begin at `0x14`, and the four-byte CRC trailer is at `0x41`. The first entry
(`player`, type `u32`, value 100) occupies `0x14`–`0x20`; the second (`mode`, string,
`campaign`) starts at `0x21`; the third (`seed`, blob, `de ad be ef`) ends just before the
trailer.

A useful workspace has three bookmarks:

```text
name          offset   why
------------  -------  ----------------------------------------------------
CDB header    0x00     magic, version, flags, timestamp, entry count
CDB entries   0x14     start of the variable-length entry list
CDB trailer   0x41     CRC32 over everything before it
```

With those in place, jumping from the entry count to the first entry is one click. The
bookmark names document your understanding when you return later. If a field means
something else, rename the bookmark; the history of your hypotheses is part of the
analysis.

For the patch exercise, change the first byte of the `player` value from `0x64` (100) to
`0x65` (101). The Patches view should show one modified byte. The data inspector now reads
101. Undo the edit (or revert the patch) before saving anything. If you accidentally save
the provider, regenerate the committed sample with `make samples`; do not hand-edit the
sample back.

## Lab

Run this lab from the repository root. It uses only the committed sample; no network is
required. The sample is benign. Only patch files you own or are authorized to modify, and
do not save changes over the committed sample.

1. Record the sample's hash so you can prove it is unchanged at the end.

   ```bash
   sha256sum src/assets/samples/cdb-v1.cdb
   ```

   Expected output (the hash is stable for the committed sample):

   ```text
   9708ab658b7997adc7626c1d01faf8229d1638324d91e4fb75e59a32828861cd  src/assets/samples/cdb-v1.cdb
   ```

2. Open the file.

   ```bash
   imhex src/assets/samples/cdb-v1.cdb
   ```

   Confirm the provider names the file, not a process or disk. The hex view starts at
   `0x00`. Enable editing if the toolbar says read-only.

3. Add the three bookmarks. Select `0x00`–`0x13`, open the Bookmarks view or the selection
   context menu, and add `CDB header`. Repeat for `CDB entries` at `0x14` and `CDB trailer`
   at `0x41`. If your build offers range bookmarks, use the same ranges; otherwise a
   one-byte bookmark at the start offset is enough.

4. Save the project to a temporary path so the repository stays clean.

   ```text
   File → Save Project As → /tmp/cdb-tour.hexproj
   ```

   Close and reopen it. The bookmarks should remain. If ImHex asks for the provider, point
   it at `src/assets/samples/cdb-v1.cdb`.

5. Patch one byte and revert it. Go to offset `0x1d` (the first value byte). Change `64`
   to `65`. Check that the data inspector reads 101 and that the Patches view lists one
   modified byte. Undo with `Ctrl+Z`, or select the patch and revert it. Do **not** save
   the provider; only the project metadata should be written.

6. Verify the sample is unchanged.

   ```bash
   sha256sum src/assets/samples/cdb-v1.cdb
   ```

   Expected output: exactly the hash from step 1. If it differs, run `make samples` to
   restore the deterministic sample.

7. Diff the two versions. Open the diff view, choose
   `src/assets/samples/cdb-v1.cdb` and `src/assets/samples/cdb-v2.cdb`, and inspect the
   highlighted regions. Confirm that the version field changes from 1 to 2, the timestamp
   changes, the entry count changes from 3 to 4, and every v2 entry gains a `tags` field.
   Do not patch either file here.

8. Explore the other views. Open `labs/build/hello_O0` in a second tab and use the
   disassembler view to reach `main` at `0x401136`. Select the CDB header and open the data
   processor; apply a read-only operation such as entropy or a hash. If your build has a
   YARA view, paste this rule and scan the CDB sample:

   ```text
   rule cdb1_magic {
       strings:
           $magic = "CDB1"
       condition:
           $magic at 0
   }
   ```

   The rule should match at offset 0. If the YARA view is not present in your build, skip
   this scan; chapter 24 uses the `yara` command instead.

## Checkpoint

1. What is a provider in ImHex, and why does it matter which one is selected?

   <details><summary>Answer</summary>
   A provider is the byte source behind the view: a file, disk, memory dump or process.
   Selecting the wrong provider shows different bytes at the same offsets, so always check
   the provider name before trusting the view.
   </details>

2. What is the difference between saving the provider and saving a project?

   <details><summary>Answer</summary>
   Saving the provider writes patched bytes to the underlying file. Saving a project writes
   workspace metadata — providers, bookmarks, patches and layout — to a `.hexproj` file
   without embedding the file's bytes.
   </details>

3. Why can a project fail to find its data after you move it?

   <details><summary>Answer</summary>
   The project stores a provider path, not a copy of the bytes. Moving the sample or the
   project can break that path; reopen the sample from its new location and reapply the
   project if prompted.
   </details>

4. Where does the first entry start, and how do you know?

   <details><summary>Answer</summary>
   At `0x14`. The header is 20 bytes: 4 magic + 2 version + 2 flags + 8 timestamp + 4 entry
   count, so the first entry starts immediately after offset `0x13`.
   </details>

5. Why is a bookmark useful even when you can type an offset?

   <details><summary>Answer</summary>
   It records the meaning of an offset, not just a number, and lets you return to it after
   navigating elsewhere. Named bookmarks also document hypotheses for later review.
   </details>

## Troubleshooting

### The hex view shows unexpected bytes or a huge address space

You probably opened the wrong provider: a raw disk, a process, or a different file. Check
the provider selector at the top of the hex view. Close the tab and use **File → Open** to
select `src/assets/samples/cdb-v1.cdb` explicitly.

### A patch disappears, or the file is unexpectedly modified

Patches and saved files are different states. If the patch vanished, you may have reverted
it, closed without saving the project, or reopened a different provider. If the sample
itself changed, you saved the provider; restore it with `make samples` rather than editing
it by hand. Keep the project in `/tmp` and only save the provider when you intend to
modify a copy.

### The project opens but bookmarks or patches are missing

The project may have been saved before the bookmarks were added, or it may be pointing at
a different provider. Reopen the project, confirm the provider path, and re-add the missing
annotations. Projects are workspace metadata, not a substitute for the sample; keep both
paths stable.

## Further reading

- [ImHex documentation](https://docs.werwolv.net/) — views, providers, bookmarks, patches
  and project handling.
- [ImHex repository](https://github.com/WerWolv/ImHex) — release notes and issue tracker
  when a menu label or behaviour differs.
- [WerWolv: file format reverse engineering](https://werwolv.net/posts/file_format_reverse_engineering/)
  — how the workspace supports an incremental format analysis.
