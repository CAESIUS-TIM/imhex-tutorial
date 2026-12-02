#pragma endian big
import std.mem;
import std.hash;

struct Chunk {
    u32 length;
    char type[4];
    u8 payload[length];
    u32 crc;

    u8 crc_input[4 + length] @ addressof(this.type) [[hidden]];
    u32 computed_crc = std::hash::crc32(crc_input, 0xFFFFFFFF, 0x04C11DB7, 0xFFFFFFFF, true, true) [[export]];
    bool crc_ok = computed_crc == crc [[export]];
};

struct Data {
    u8 signature[8];
    Chunk chunks[while(std::mem::read_string($ + 4, 4) != "IEND")];
    Chunk iend;
};

Data data @ 0x00;
