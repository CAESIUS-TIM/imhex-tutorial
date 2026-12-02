# Schema-less Serialization

> Week 6 · ~90 min · Prerequisites: [Unknown Format Methodology](18-unknown-format.md)

## What you will learn

- Decode Protobuf wire data without a `.proto` file by reading field keys, wire types and varints.
- Recognise MessagePack type bytes and decode a small map by hand.
- Explain the structural markers that identify an Apple binary property list, and why it needs a different approach.
- Validate a decoder against the length prefixes stored in a wrapper file.

## Why it matters

Real programs rarely send you the schema for the data they serialise. A game save may hold a Protobuf message whose `.proto` was never shipped, and a macOS artifact may be a binary plist. If you assume every integer is a fixed-width little-endian word, you will misread length prefixes, run off the end of the buffer, or silently produce plausible garbage. The three formats in this chapter look different, but they share one discipline: parse the framing first, then interpret the payload, and validate every length before you trust it. That discipline carries directly into the capstone, where an unknown container must be mapped from bytes alone.

## Background

A serialisation format is *self-describing* when the bytes say how to interpret themselves, and *schema-driven* when an external definition supplies the field names and types. MessagePack and binary plists are largely self-describing. Protobuf is schema-driven: the wire format carries field numbers and wire types, but not names, so field 1 is just "field 1" until a schema tells you it is `id`.

### Protobuf wire format

Every Protobuf field starts with a *key* varint:

```text
key = (field_number << 3) | wire_type
```

The wire type tells you how many bytes follow:

```text
0  varint            base-128, little-endian groups
1  I64               fixed 8 bytes
2  LEN               varint length, then that many bytes
3  SGROUP            deprecated group start
4  EGROUP            deprecated group end
5  I32               fixed 4 bytes
```

A varint stores seven payload bits per byte; the high bit means "another byte follows". The number 150 is encoded as `96 01`: `0x96` has the continuation bit set and carries `0x16` (22), and the final `0x01` contributes `1 << 7`, giving `128 + 22 = 150`. For a LEN field, the length itself is a varint, so a five-byte string has the byte `05` in front of it. Nothing in the wire format says whether those five bytes are UTF-8 text, a nested message, or an opaque blob; only context and validation can tell you.

### MessagePack

MessagePack packs the type into the first byte. Values below `0x80` are non-negative fixints; `0x80`–`0x8f` are fixmaps with the low four bits giving the pair count; `0xa0`–`0xbf` are fixstrs with the low five bits giving the byte length; `0xc2` and `0xc3` are false and true. A map is a sequence of key/value pairs, and keys are themselves MessagePack values, so a decoder must be recursive.

### Binary plists

An Apple binary plist begins with `bplist00` and ends with a 32-byte trailer. The trailer records the offset-integer size, the object-reference size, the object count, the top object, and the offset of the offset table. Objects use marker bytes such as `0x10` for integers, `0x60` for ASCII strings, `0xa0` for arrays and `0xd0` for dictionaries. There is no bplist fixture in this course; recognise the header and trailer, and follow the offset table before interpreting any object. A parser that treats `bplist00` as a simple tag-length-value stream will fail.

### The wrapper file

`src/assets/samples/serialization.bin` wraps two independent blobs so that both can be studied from one file:

```text
0x00  char magic[4]    "SER1"
0x04  u32  protobuf_len 16
0x08  u32  msgpack_len  18
0x0c  protobuf bytes
0x1c  msgpack bytes
```

All integers here are little-endian; there is no padding. The total size is 46 bytes. The wrapper is a lab convenience: the rest of the file is not one blob.

## Walkthrough

Start with a hex dump from the repository root:

```bash
xxd src/assets/samples/serialization.bin
```

```text
00000000: 5345 5231 1000 0000 1200 0000 0896 0112  SER1............
00000010: 0569 6d68 6578 1a04 dead beef 83a2 6964  .imhex........id
00000020: 07a4 6e61 6d65 a372 6576 a26f 6bc3       ..name.rev.ok.
```

Bytes `0x00`–`0x03` are the ASCII magic `SER1`. At `0x04`, `10 00 00 00` is 16, and at `0x08`, `12 00 00 00` is 18. The Protobuf payload therefore occupies `0x0c`–`0x1b`, and the MessagePack payload begins at `0x1c`.

Decode the first payload by hand:

```text
08          key 0x08  -> field 1, wire 0 (varint)
96 01       varint   -> 150
12          key 0x12  -> field 2, wire 2 (LEN)
05          length   -> 5
69 6d 68 65 78      -> "imhex"
1a          key 0x1a  -> field 3, wire 2 (LEN)
04          length   -> 4
de ad be ef         -> four opaque bytes
```

The second payload starts with `83`, a fixmap of three pairs. `a2 69 64` is the fixstr `id`, followed by `07`, the fixint 7. `a4 6e 61 6d 65` is `name`, followed by `a3 72 65 76`, the string `rev`. `a2 6f 6b` is `ok`, followed by `c3`, which is true. The map ends exactly at the end of the 18-byte blob.

In ImHex, open the file and set the Data Inspector to a little-endian `u32` at offsets `0x04` and `0x08`. Bookmark `0x0c` as the Protobuf start and `0x1c` as the MessagePack start. When you select `0x83`, the inspector will show it as a byte; the meaning comes from the MessagePack specification, not from ImHex. The hex view guarantees the byte; format knowledge supplies the meaning.

## Lab

Work from the repository root.

1. Confirm the wrapper fields and the total size:

   ```bash
   xxd -l 12 src/assets/samples/serialization.bin
   stat -c '%s bytes' src/assets/samples/serialization.bin
   ```

   ```text
   00000000: 5345 5231 1000 0000 1200 0000            SER1........
   46 bytes
   ```

2. Run a decoder that reads the wrapper, checks the bounds, and walks both payloads. Save nothing; the heredoc runs in memory:

   ```bash
   python3 - <<'PY'
   import struct
   blob = open("src/assets/samples/serialization.bin", "rb").read()
   assert blob[:4] == b"SER1", blob[:4]
   pb_len, mp_len = struct.unpack_from("<II", blob, 4)
   print("protobuf_len", pb_len, "msgpack_len", mp_len)
   assert 12 + pb_len + mp_len == len(blob)
   pb = blob[12:12 + pb_len]
   mp = blob[12 + pb_len:12 + pb_len + mp_len]

   def varint(b, i):
       shift = value = 0
       while True:
           byte = b[i]; i += 1
           value |= (byte & 0x7f) << shift
           if not byte & 0x80:
               return value, i
           shift += 7

   i = 0
   while i < len(pb):
       key, i = varint(pb, i)
       field, wire = key >> 3, key & 7
       if wire == 0:
           val, i = varint(pb, i)
           print(f"protobuf field {field} wire 0: {val}")
       elif wire == 2:
           n, i = varint(pb, i)
           raw = pb[i:i + n]; i += n
           print(f"protobuf field {field} wire 2: {raw!r}")

   def mp_item(b, i):
       t = b[i]; i += 1
       if t <= 0x7f: return t, i
       if 0x80 <= t <= 0x8f:
           obj = {}
           for _ in range(t & 0x0f):
               k, i = mp_item(b, i); v, i = mp_item(b, i); obj[k] = v
           return obj, i
       if 0xa0 <= t <= 0xbf:
           n = t & 0x1f; return b[i:i + n].decode(), i + n
       if t == 0xc2: return False, i
       if t == 0xc3: return True, i
       raise SystemExit(f"unhandled msgpack byte 0x{t:02x}")

   obj, end = mp_item(mp, 0)
   print("msgpack", obj, "consumed", end, "of", len(mp))
   PY
   ```

   ```text
   protobuf_len 16 msgpack_len 18
   protobuf field 1 wire 0: 150
   protobuf field 2 wire 2: b'imhex'
   protobuf field 3 wire 2: b'\xde\xad\xbe\xef'
   msgpack {'id': 7, 'name': 'rev', 'ok': True} consumed 18 of 18
   ```

3. Prove the length fields matter. Change the first length in a copy and confirm the decoder either rejects the file or splits it at the wrong place:

   ```bash
   cp src/assets/samples/serialization.bin /tmp/serialization-bad.bin
   printf '\x11' | dd of=/tmp/serialization-bad.bin bs=1 seek=4 conv=notrunc status=none
   xxd -l 40 /tmp/serialization-bad.bin
   ```

   The second command changes the low byte of `protobuf_len` from 16 to 17. The boundary now falls one byte late, so the MessagePack blob starts with `a2` instead of `83`. The decoder reads a bare two-character string (`id`) and stops after three bytes instead of consuming the map. Restore correctness by deleting the copy; the repository file was never touched.

4. Open `serialization.bin` in ImHex, bookmark `0x0c` and `0x1c`, and note the byte at `0x0e` (`0x01`). That byte is the last byte of the varint for 150, not a length. Reading it as "length 1" is the classic Protobuf mistake.

## Checkpoint

1. Why does `96 01` decode to 150 rather than to two separate values?
   <details><summary>Answer</summary>
   The high bit of `0x96` is set, so it carries seven bits and asks for another byte. Its low seven bits are 22, and `0x01` contributes 128, giving 150. A varint is not a sequence of one-byte integers.
   </details>

2. A key byte is `0x1a`. What field number and wire type does it describe, and how many bytes follow the key?
   <details><summary>Answer</summary>
   `0x1a >> 3` is 3, and `0x1a & 7` is 2. It is field 3, wire type LEN. A varint length follows, then exactly that many bytes.
   </details>

3. Why can the MessagePack payload not be parsed as Protobuf?
   <details><summary>Answer</summary>
   Its first byte `0x83` would be a Protobuf key for field 16 with wire type 3, a deprecated group start, not a length or a scalar. The formats use incompatible framing, so the decoder must know which blob it is reading.
   </details>

4. Which part of a binary plist tells you where the object table starts?
   <details><summary>Answer</summary>
   The trailer, the last 32 bytes. Its final eight bytes give the offset table's offset; follow that table to locate objects.
   </details>

5. Why check `12 + protobuf_len + msgpack_len == len(blob)` before decoding?
   <details><summary>Answer</summary>
   Length prefixes can be stale or truncated. The equality catches a wrong boundary before a short slice yields a misleading parse.
   </details>

## Troubleshooting

- **`IndexError` or a short slice while reading a string.** The length was read from the wrong level, usually because a wrapper length or a nested message length was mistaken for the string length. Print the offsets and lengths before slicing, and assert that `i + n <= len(payload)`.
- **The decoder prints 22 and 1 instead of 150.** The loop stopped after the first byte because it tested the wrong bit. Test `byte & 0x80`, not `byte & 0x7f`, and keep shifting by seven per continuation byte.
- **A file starts with `bplist00` but every field looks like nonsense.** You are reading object bytes at fixed offsets. Read the trailer, follow the offset table, and only then interpret object markers. Do not treat the format as TLV.

## Further reading

- [Protobuf encoding guide](https://protobuf.dev/programming-guides/encoding/) — wire types, varints and length-delimited fields.
- [MessagePack specification](https://msgpack.org/) — the type-byte table used in the lab.
- [ImHex documentation](https://docs.werwolv.net/) — Data Inspector, bookmarks and project files.
