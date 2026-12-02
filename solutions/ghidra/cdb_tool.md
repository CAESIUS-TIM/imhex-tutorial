# Ghidra worksheet: cdb_tool

This worksheet documents the parser contract you should recover from
`labs/build/cdb_tool`. It is not a screenshot of a Ghidra session.

## Symbols worth starting from

```bash
nm -S -C labs/build/cdb_tool | grep -E ' main$| read_u| crc32| encode| parse'
```

The binary is built with `-O0 -g`, so `main`, `read_u16`, `read_u32` and `crc32_ieee`
should be present. Rename them if Ghidra's auto-analysis invents names.

## Structures to create

```text
CdbHeader {
    char magic[4];
    u16 version;
    u16 flags;
    u64 timestamp;
    u32 entry_count;
}

CdbEntryV1 {
    u16 name_len;
    char name[name_len];
    u8 type;
    union {
        u32 u32_value;
        struct { u16 len; char value[len]; } string;
        struct { u32 len; u8 value[len]; } blob;
    };
}
```

Version 2 inserts `u16 tags` after the name and before `type`. The trailer is a
little-endian `u32` CRC32 over all preceding bytes.

## Function contract

- `read_u16(const unsigned char *)` and `read_u32(const unsigned char *)` perform
  explicit little-endian loads.
- `crc32_ieee(const unsigned char *, size_t)` implements the reflected IEEE polynomial
  `0xEDB88320`, init/xor `0xFFFFFFFF`.
- `main` validates `argc == 3`, `argv[1] == "read"`, reads the whole file, checks `CDB1`,
  walks `entry_count` entries, prints each decoded value, then prints the stored CRC and
  `ok`/`BAD`.

## Check your recovery

Use the source as the answer key only after you have written the types yourself. Confirm
the behavior with:

```bash
./labs/build/cdb_tool read src/assets/samples/cdb-v1.cdb
./labs/build/cdb_tool read src/assets/samples/cdb-v2.cdb
```

The v2 output includes `tags=` on each line; v1 does not.
