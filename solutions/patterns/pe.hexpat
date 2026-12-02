#pragma endian little

struct SectionHeader {
    char name[8];
    u32 virtual_size;
    u32 virtual_address;
    u32 size_of_raw_data;
    u32 pointer_to_raw_data;
    u32 pointer_to_relocations;
    u32 pointer_to_linenumbers;
    u16 number_of_relocations;
    u16 number_of_linenumbers;
    u32 characteristics;
};

struct OptionalHeader {
    u16 magic;
    u8 major_linker_version;
    u8 minor_linker_version;
    u32 size_of_code;
    u32 size_of_initialized_data;
    u32 size_of_uninitialized_data;
    u32 address_of_entry_point;
    u32 base_of_code;
    u64 image_base;
    u32 section_alignment;
    u32 file_alignment;
    u16 major_os_version;
    u16 minor_os_version;
    u16 major_image_version;
    u16 minor_image_version;
    u16 major_subsystem_version;
    u16 minor_subsystem_version;
    u32 win32_version_value;
    u32 size_of_image;
    u32 size_of_headers;
    u32 checksum;
    u16 subsystem;
    u16 dll_characteristics;
    u64 size_of_stack_reserve;
    u64 size_of_stack_commit;
    u64 size_of_heap_reserve;
    u64 size_of_heap_commit;
    u32 loader_flags;
    u32 number_of_rva_and_sizes;
    u8 data_directories[128];
};

struct CoffHeader {
    char signature[4];
    u16 machine;
    u16 number_of_sections;
    u32 timestamp;
    u32 pointer_to_symbol_table;
    u32 number_of_symbols;
    u16 optional_header_size;
    u16 characteristics;
};

struct Data {
    u16 dos_magic;
    u8 dos_stub_1[0x3A];
    u32 e_lfanew;
    u8 dos_stub_2[e_lfanew - 0x40];
    CoffHeader coff;
    OptionalHeader optional;
    SectionHeader sections[coff.number_of_sections];
};

Data data @ 0x00;
