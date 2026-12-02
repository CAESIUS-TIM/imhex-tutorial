#pragma endian little

struct Data {
    char magic[4];
    u32 protobuf_len;
    u32 msgpack_len;
    u8 protobuf[protobuf_len];
    u8 msgpack[msgpack_len];
};

Data data @ 0x00;
