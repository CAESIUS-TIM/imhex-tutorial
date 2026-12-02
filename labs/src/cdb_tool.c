#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static uint32_t read_u32(const unsigned char *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static uint16_t read_u16(const unsigned char *p) {
    return (uint16_t)(p[0] | (p[1] << 8));
}

static uint32_t crc32_ieee(const unsigned char *data, size_t len) {
    uint32_t crc = 0xFFFFFFFFu;
    for (size_t i = 0; i < len; i++) {
        crc ^= data[i];
        for (int bit = 0; bit < 8; bit++)
            crc = (crc >> 1) ^ (0xEDB88320u & (uint32_t)-(int32_t)(crc & 1));
    }
    return crc ^ 0xFFFFFFFFu;
}

int main(int argc, char **argv) {
    if (argc != 3 || strcmp(argv[1], "read") != 0) {
        fprintf(stderr, "usage: %s read <file.cdb>\n", argv[0]);
        return 2;
    }
    FILE *f = fopen(argv[2], "rb");
    if (!f) {
        perror("fopen");
        return 1;
    }
    if (fseek(f, 0, SEEK_END) != 0) return 1;
    long size = ftell(f);
    if (size < 24) {
        fprintf(stderr, "file too short\n");
        fclose(f);
        return 1;
    }
    rewind(f);
    unsigned char *buf = malloc((size_t)size);
    if (!buf) return 1;
    if (fread(buf, 1, (size_t)size, f) != (size_t)size) return 1;
    fclose(f);

    if (memcmp(buf, "CDB1", 4) != 0) {
        fprintf(stderr, "bad magic\n");
        free(buf);
        return 1;
    }
    uint16_t version = read_u16(buf + 4);
    uint16_t flags = read_u16(buf + 6);
    uint64_t timestamp = 0;
    for (int i = 0; i < 8; i++)
        timestamp |= (uint64_t)buf[8 + i] << (8 * i);
    uint32_t count = read_u32(buf + 16);
    printf("CDB1 version=%u flags=%u entries=%u timestamp=%llu\n",
           version, flags, count, (unsigned long long)timestamp);

    size_t pos = 20;
    for (uint32_t i = 0; i < count; i++) {
        if (pos + 2 > (size_t)size) {
            fprintf(stderr, "truncated entry\n");
            free(buf);
            return 1;
        }
        uint16_t name_len = read_u16(buf + pos);
        pos += 2;
        if (pos + name_len > (size_t)size) {
            fprintf(stderr, "truncated name\n");
            free(buf);
            return 1;
        }
        char name[128];
        if (name_len >= sizeof(name)) {
            fprintf(stderr, "name too long\n");
            free(buf);
            return 1;
        }
        memcpy(name, buf + pos, name_len);
        name[name_len] = '\0';
        pos += name_len;

        uint16_t tags = 0;
        if (version == 2) {
            if (pos + 2 > (size_t)size) return 1;
            tags = read_u16(buf + pos);
            pos += 2;
        }
        if (pos >= (size_t)size) return 1;
        unsigned char type = buf[pos++];

        if (type == 1) {
            if (pos + 4 > (size_t)size) return 1;
            uint32_t value = read_u32(buf + pos);
            pos += 4;
            printf("%s u32 %u", name, value);
        } else if (type == 2) {
            if (pos + 2 > (size_t)size) return 1;
            uint16_t len = read_u16(buf + pos);
            pos += 2;
            if (pos + len > (size_t)size) return 1;
            printf("%s str %.*s", name, (int)len, (char *)(buf + pos));
            pos += len;
        } else if (type == 3) {
            if (pos + 4 > (size_t)size) return 1;
            uint32_t len = read_u32(buf + pos);
            pos += 4;
            if (pos + len > (size_t)size) return 1;
            printf("%s blob ", name);
            for (uint32_t j = 0; j < len; j++)
                printf("%02X", buf[pos + j]);
            pos += len;
        } else {
            fprintf(stderr, "unknown type %u\n", type);
            free(buf);
            return 1;
        }
        if (version == 2)
            printf(" tags=%u\n", tags);
        else
            printf("\n");
    }

    if (pos + 4 > (size_t)size) {
        fprintf(stderr, "missing trailer\n");
        free(buf);
        return 1;
    }
    uint32_t stored = read_u32(buf + pos);
    uint32_t actual = crc32_ieee(buf, pos);
    printf("crc=0x%08X %s\n", stored, stored == actual ? "ok" : "BAD");
    free(buf);
    return 0;
}
