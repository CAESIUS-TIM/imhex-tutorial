#pragma endian little
import std.hash;

enum EntryType : u8 {
    U32 = 1,
    String = 2,
    Blob = 3
};

struct EntryV1 {
    u16 name_len;
    char name[name_len];
    EntryType type;
    if (type == EntryType::U32) {
        u32 value;
    } else if (type == EntryType::String) {
        u16 value_len;
        char value[value_len];
    } else if (type == EntryType::Blob) {
        u32 value_len;
        u8 value[value_len];
    }
};

struct EntryV2 {
    u16 name_len;
    char name[name_len];
    u16 tags;
    EntryType type;
    if (type == EntryType::U32) {
        u32 value;
    } else if (type == EntryType::String) {
        u16 value_len;
        char value[value_len];
    } else if (type == EntryType::Blob) {
        u32 value_len;
        u8 value[value_len];
    }
};

struct Data {
    char magic[4];
    u16 version;
    u16 flags;
    u64 timestamp;
    u32 entry_count;
    if (version == 1) {
        EntryV1 entries[entry_count];
    } else if (version == 2) {
        EntryV2 entries[entry_count];
    }
    u32 crc;
};

Data data @ 0x00;
u8 body[addressof(data.crc)] @ 0x00 [[hidden]];
u32 computed_crc = std::hash::crc32(body, 0xFFFFFFFF, 0x04C11DB7, 0xFFFFFFFF, true, true) [[export]];
bool crc_ok = computed_crc == data.crc [[export]];
