#pragma endian little
import std.mem;
import std.hash;

struct Frame {
    char magic[4];
    u8 type;
    u8 flags;
    u16 length;
    u8 payload[length];
    u32 crc;

    u8 crc_input[4 + length] @ addressof(this.type) [[hidden]];
    u32 computed_crc = std::hash::crc32(crc_input, 0xFFFFFFFF, 0x04C11DB7, 0xFFFFFFFF, true, true) [[export]];
    bool crc_ok = computed_crc == crc [[export]];
};

struct Data {
    Frame frames[while(std::mem::read_string($, 4) == "REV1")];
};

Data data @ 0x00;
