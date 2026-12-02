#pragma endian little

struct ElfHeader {
    char magic[4];
    u8 elf_class;
    u8 data_encoding;
    u8 version;
    u8 osabi;
    u8 abi_version;
    u8 reserved[7];
    u16 e_type;
    u16 e_machine;
    u32 e_version;
    u64 e_entry;
    u64 e_phoff;
    u64 e_shoff;
    u32 e_flags;
    u16 e_ehsize;
    u16 e_phentsize;
    u16 e_phnum;
    u16 e_shentsize;
    u16 e_shnum;
    u16 e_shstrndx;
};

ElfHeader data @ 0x00;
