#pragma endian little
import std.mem;

struct PaletteEntry {
    u8 r;
    u8 g;
    u8 b;
};

struct Run {
    u16 length;
    u8 palette_index;
};

struct Data {
    char magic[4];
    u16 width;
    u16 height;
    u8 bpp;
    u8 flags;
    u16 palette_count;
    PaletteEntry palette[palette_count];
    Run runs[while(std::mem::read_unsigned($, 2) != 0)];
    u8 terminator[2];
};

Data data @ 0x00;
