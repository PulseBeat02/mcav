/*
 * This file is part of mcav, a media playback library for Java
 * Copyright (C) Brandon Li <https://brandonli.me/>
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with this program.  If not, see <https://www.gnu.org/licenses/>.
 */

#ifndef MCAV_MCV3_GLSL
#define MCAV_MCV3_GLSL

const int MCV3_PAGE_PIXELS = 4096;
const int MCV3_PAGE_HEADER = 32;
const int MCV3_PAGE_CAPACITY = 12256;
const int MCV3_DESCRIPTOR_PIXELS = 64;

const int MCV3_HEADER_BYTES = 20;
const int MCV3_MAX_FRAME_BYTES = 131071;
const uint MCV3_KEYFRAME = 1u;
const uint MCV3_SKIP = 0u;
const uint MCV3_MOTION = 1u;
const uint MCV3_SOLID = 2u;
const uint MCV3_PALETTE = 3u;
const uint MCV3_PATTERN = 4u;
const uint MCV3_COMPACT = 5u;
const uint MCV3_SPLIT = 6u;
const uint MCV3_CELL_INVALID = 0xffffffffu;
const uint MCV3_CELL_OFFSET = 0x1ffffu;

int mcv3RowsPerPage(int width) {
    return (MCV3_PAGE_PIXELS + width - 1) / width;
}

int mcv3SlotRow(int width, int slot) {
    return slot * mcv3RowsPerPage(width);
}

int mcv3DescriptorRowOf(int width, int screen) {
    return mcv3SlotRow(width, MCV3_TOTAL_SLOTS) + screen;
}

int mcv3StripRows(int width) {
    return mcv3DescriptorRowOf(width, MCV3_SCREENS);
}

bool mcv3StripFits(ivec2 size) {
    return mcv3StripRows(size.x) < size.y;
}

ivec2 mcv3FromTop(ivec2 size, int columnIndex, int row) {
    return ivec2(columnIndex, size.y - 1 - row);
}

uint mcv3ByteFromChannel(float value) {
    return uint(value * 255.0 + 0.5);
}

vec4 mcv3Texel(uvec4 bytes) {
    return vec4(bytes) / 255.0;
}

vec4 mcv3WordTexel(uint value) {
    return mcv3Texel(uvec4(value & 255u, (value >> 8u) & 255u, (value >> 16u) & 255u, value >> 24u));
}

uint mcv3TexelWord(vec4 texel) {
    uvec4 channels = uvec4(texel * 255.0 + 0.5);
    return channels.x | (channels.y << 8u) | (channels.z << 16u) | (channels.w << 24u);
}

#if defined(MCV3_PASS_BYTES) || defined(MCV3_PASS_CRC) || defined(MCV3_PASS_PAGES) || defined(MCV3_PASS_STATUS)

const int MCV3_BANK_FIRST_SLOT = MCV3_KEY_BANK ? MCV3_FIRST_SLOT : MCV3_FIRST_SLOT + MCV3_KEY_SLOTS;
const int MCV3_BANK_SLOTS = MCV3_KEY_BANK ? MCV3_KEY_SLOTS : MCV3_PAGE_SLOTS - MCV3_KEY_SLOTS;

ivec3 mcv3PageByteAt(ivec2 size, int pageIndex, int byteIndex) {
    int pixel = byteIndex / 3;
    int row = mcv3SlotRow(size.x, MCV3_BANK_FIRST_SLOT + pageIndex) + pixel / size.x;
    return ivec3(mcv3FromTop(size, pixel % size.x, row), byteIndex % 3);
}
#endif

#if defined(MCV3_PASS_BYTES) || defined(MCV3_PASS_CRC) || defined(MCV3_PASS_PAGES) || defined(MCV3_PASS_VIEW)

int mcv3DescriptorRow(int width) {
    return mcv3DescriptorRowOf(width, MCV3_SCREEN_INDEX);
}
#endif

#if defined(MCV3_PASS_STATUS) || defined(MCV3_PASS_RESOLVE) || defined(MCV3_PASS_DECODE)
uniform sampler2D BytesSampler;
int DataBytes = 0;

bool mcv3Range(int offset, int count) {
    return offset >= 0 && count >= 0 && offset <= DataBytes && count <= DataBytes - offset;
}

uvec4 mcv3ReadTexel(int offset) {
    if (!mcv3Range(offset, 1)) return uvec4(0u);
    int index = offset >> 2;
    if (index / MCV3_BYTES_WIDTH >= MCV3_BYTES_HEIGHT) return uvec4(0u);
    return uvec4(texelFetch(BytesSampler, ivec2(index % MCV3_BYTES_WIDTH, index / MCV3_BYTES_WIDTH), 0) * 255.0 + 0.5);
}

uint mcv3ReadByte(int offset) {
    return mcv3ReadTexel(offset)[offset & 3];
}

uint mcv3ReadWord(int offset) {
    if (!mcv3Range(offset, 4)) return 0u;
    uvec4 firstChannels = mcv3ReadTexel(offset);
    uint word = firstChannels.x | (firstChannels.y << 8u) | (firstChannels.z << 16u) | (firstChannels.w << 24u);
    uint shift = uint(offset & 3) * 8u;
    if (shift == 0u) return word;
    uvec4 nextChannels = mcv3ReadTexel((offset & ~3) + 4);
    uint next = nextChannels.x | (nextChannels.y << 8u) | (nextChannels.z << 16u) | (nextChannels.w << 24u);
    return (word >> shift) | (next << (32u - shift));
}

vec3 mcv3ReadColor(int offset) {
    if (!mcv3Range(offset, 3)) return vec3(0.0);
    uvec4 first = mcv3ReadTexel(offset);
    int lane = offset & 3;
    if (lane == 0) return vec3(first.rgb);
    if (lane == 1) return vec3(first.gba);
    uvec4 second = mcv3ReadTexel((offset & ~3) + 4);
    return lane == 2 ? vec3(first.ba, second.r) : vec3(first.a, second.rg);
}

int mcv3Signed(uint value, uint width) {
    uint sign = 1u << (width - 1u);
    return int((value & ((1u << width) - 1u)) ^ sign) - int(sign);
}
#endif

#ifdef MCV3_PASS_BYTES
uniform sampler2D MainSampler;

layout(location = 0) out vec4 fragColor;

uint mcv3FrameByte(ivec2 size, int offset) {
    int page = offset / MCV3_PAGE_CAPACITY;
    ivec3 position = mcv3PageByteAt(size, page, MCV3_PAGE_HEADER + offset % MCV3_PAGE_CAPACITY);
    return mcv3ByteFromChannel(texelFetch(MainSampler, position.xy, 0)[position.z]);
}

void main() {
    ivec2 size = textureSize(MainSampler, 0);
    ivec2 texel = ivec2(gl_FragCoord.xy);
    int offset = (texel.y * MCV3_BYTES_WIDTH + texel.x) * 4;
    if (offset + 3 >= MCV3_BANK_SLOTS * MCV3_PAGE_CAPACITY || !mcv3StripFits(size)) {
        fragColor = vec4(0.0);
        return;
    }
    fragColor = mcv3Texel(uvec4(mcv3FrameByte(size, offset), mcv3FrameByte(size, offset + 1),
        mcv3FrameByte(size, offset + 2), mcv3FrameByte(size, offset + 3)));
}
#endif

#if defined(MCV3_PASS_CRC) || defined(MCV3_PASS_PAGES)

const uint MCV3_CRC_TABLE[256] = uint[256](
    0x00000000u, 0x77073096u, 0xEE0E612Cu, 0x990951BAu, 0x076DC419u, 0x706AF48Fu,
    0xE963A535u, 0x9E6495A3u, 0x0EDB8832u, 0x79DCB8A4u, 0xE0D5E91Eu, 0x97D2D988u,
    0x09B64C2Bu, 0x7EB17CBDu, 0xE7B82D07u, 0x90BF1D91u, 0x1DB71064u, 0x6AB020F2u,
    0xF3B97148u, 0x84BE41DEu, 0x1ADAD47Du, 0x6DDDE4EBu, 0xF4D4B551u, 0x83D385C7u,
    0x136C9856u, 0x646BA8C0u, 0xFD62F97Au, 0x8A65C9ECu, 0x14015C4Fu, 0x63066CD9u,
    0xFA0F3D63u, 0x8D080DF5u, 0x3B6E20C8u, 0x4C69105Eu, 0xD56041E4u, 0xA2677172u,
    0x3C03E4D1u, 0x4B04D447u, 0xD20D85FDu, 0xA50AB56Bu, 0x35B5A8FAu, 0x42B2986Cu,
    0xDBBBC9D6u, 0xACBCF940u, 0x32D86CE3u, 0x45DF5C75u, 0xDCD60DCFu, 0xABD13D59u,
    0x26D930ACu, 0x51DE003Au, 0xC8D75180u, 0xBFD06116u, 0x21B4F4B5u, 0x56B3C423u,
    0xCFBA9599u, 0xB8BDA50Fu, 0x2802B89Eu, 0x5F058808u, 0xC60CD9B2u, 0xB10BE924u,
    0x2F6F7C87u, 0x58684C11u, 0xC1611DABu, 0xB6662D3Du, 0x76DC4190u, 0x01DB7106u,
    0x98D220BCu, 0xEFD5102Au, 0x71B18589u, 0x06B6B51Fu, 0x9FBFE4A5u, 0xE8B8D433u,
    0x7807C9A2u, 0x0F00F934u, 0x9609A88Eu, 0xE10E9818u, 0x7F6A0DBBu, 0x086D3D2Du,
    0x91646C97u, 0xE6635C01u, 0x6B6B51F4u, 0x1C6C6162u, 0x856530D8u, 0xF262004Eu,
    0x6C0695EDu, 0x1B01A57Bu, 0x8208F4C1u, 0xF50FC457u, 0x65B0D9C6u, 0x12B7E950u,
    0x8BBEB8EAu, 0xFCB9887Cu, 0x62DD1DDFu, 0x15DA2D49u, 0x8CD37CF3u, 0xFBD44C65u,
    0x4DB26158u, 0x3AB551CEu, 0xA3BC0074u, 0xD4BB30E2u, 0x4ADFA541u, 0x3DD895D7u,
    0xA4D1C46Du, 0xD3D6F4FBu, 0x4369E96Au, 0x346ED9FCu, 0xAD678846u, 0xDA60B8D0u,
    0x44042D73u, 0x33031DE5u, 0xAA0A4C5Fu, 0xDD0D7CC9u, 0x5005713Cu, 0x270241AAu,
    0xBE0B1010u, 0xC90C2086u, 0x5768B525u, 0x206F85B3u, 0xB966D409u, 0xCE61E49Fu,
    0x5EDEF90Eu, 0x29D9C998u, 0xB0D09822u, 0xC7D7A8B4u, 0x59B33D17u, 0x2EB40D81u,
    0xB7BD5C3Bu, 0xC0BA6CADu, 0xEDB88320u, 0x9ABFB3B6u, 0x03B6E20Cu, 0x74B1D29Au,
    0xEAD54739u, 0x9DD277AFu, 0x04DB2615u, 0x73DC1683u, 0xE3630B12u, 0x94643B84u,
    0x0D6D6A3Eu, 0x7A6A5AA8u, 0xE40ECF0Bu, 0x9309FF9Du, 0x0A00AE27u, 0x7D079EB1u,
    0xF00F9344u, 0x8708A3D2u, 0x1E01F268u, 0x6906C2FEu, 0xF762575Du, 0x806567CBu,
    0x196C3671u, 0x6E6B06E7u, 0xFED41B76u, 0x89D32BE0u, 0x10DA7A5Au, 0x67DD4ACCu,
    0xF9B9DF6Fu, 0x8EBEEFF9u, 0x17B7BE43u, 0x60B08ED5u, 0xD6D6A3E8u, 0xA1D1937Eu,
    0x38D8C2C4u, 0x4FDFF252u, 0xD1BB67F1u, 0xA6BC5767u, 0x3FB506DDu, 0x48B2364Bu,
    0xD80D2BDAu, 0xAF0A1B4Cu, 0x36034AF6u, 0x41047A60u, 0xDF60EFC3u, 0xA867DF55u,
    0x316E8EEFu, 0x4669BE79u, 0xCB61B38Cu, 0xBC66831Au, 0x256FD2A0u, 0x5268E236u,
    0xCC0C7795u, 0xBB0B4703u, 0x220216B9u, 0x5505262Fu, 0xC5BA3BBEu, 0xB2BD0B28u,
    0x2BB45A92u, 0x5CB36A04u, 0xC2D7FFA7u, 0xB5D0CF31u, 0x2CD99E8Bu, 0x5BDEAE1Du,
    0x9B64C2B0u, 0xEC63F226u, 0x756AA39Cu, 0x026D930Au, 0x9C0906A9u, 0xEB0E363Fu,
    0x72076785u, 0x05005713u, 0x95BF4A82u, 0xE2B87A14u, 0x7BB12BAEu, 0x0CB61B38u,
    0x92D28E9Bu, 0xE5D5BE0Du, 0x7CDCEFB7u, 0x0BDBDF21u, 0x86D3D2D4u, 0xF1D4E242u,
    0x68DDB3F8u, 0x1FDA836Eu, 0x81BE16CDu, 0xF6B9265Bu, 0x6FB077E1u, 0x18B74777u,
    0x88085AE6u, 0xFF0F6A70u, 0x66063BCAu, 0x11010B5Cu, 0x8F659EFFu, 0xF862AE69u,
    0x616BFFD3u, 0x166CCF45u, 0xA00AE278u, 0xD70DD2EEu, 0x4E048354u, 0x3903B3C2u,
    0xA7672661u, 0xD06016F7u, 0x4969474Du, 0x3E6E77DBu, 0xAED16A4Au, 0xD9D65ADCu,
    0x40DF0B66u, 0x37D83BF0u, 0xA9BCAE53u, 0xDEBB9EC5u, 0x47B2CF7Fu, 0x30B5FFE9u,
    0xBDBDF21Cu, 0xCABAC28Au, 0x53B39330u, 0x24B4A3A6u, 0xBAD03605u, 0xCDD70693u,
    0x54DE5729u, 0x23D967BFu, 0xB3667A2Eu, 0xC4614AB8u, 0x5D681B02u, 0x2A6F2B94u,
    0xB40BBE37u, 0xC30C8EA1u, 0x5A05DF1Bu, 0x2D02EF8Du
);

uint mcv3UpdateChecksum(uint checksum, uint value) {
    return MCV3_CRC_TABLE[(checksum ^ value) & 255u] ^ (checksum >> 8u);
}

// Linear CRC advancement makes zero-initialized chunk checksums compose exactly.
const int MCV3_CRC_CHUNK_BYTES = 192;
const int MCV3_CRC_CHUNKS = 64;
const uint MCV3_CRC_SHIFT[32] = uint[32](
    0x596C8D81u, 0xB2D91B02u, 0xBEC33045u, 0xA6F766CBu, 0x969FCBD7u, 0xF64E91EFu,
    0x37EC259Fu, 0x6FD84B3Eu, 0xDFB0967Cu, 0x64102AB9u, 0xC8205572u, 0x4B31ACA5u,
    0x9663594Au, 0xF7B7B4D5u, 0x341E6FEBu, 0x683CDFD6u, 0xD079BFACu, 0x7B827919u,
    0xF704F232u, 0x3578E225u, 0x6AF1C44Au, 0xD5E38894u, 0x70B61769u, 0xE16C2ED2u,
    0x19A95BE5u, 0x3352B7CAu, 0x66A56F94u, 0xCD4ADF28u, 0x41E4B811u, 0x83C97022u,
    0xDCE3E605u, 0x62B6CA4Bu
);

uint mcv3AdvanceChecksum(uint checksum) {
    uint shifted = 0u;
    for (int bitIndex = 0; bitIndex < 32; ++bitIndex) {
        shifted ^= MCV3_CRC_SHIFT[bitIndex] & (0u - ((checksum >> uint(bitIndex)) & 1u));
    }
    return shifted;
}
#endif

#ifdef MCV3_PASS_CRC
uniform sampler2D MainSampler;

layout(location = 0) out vec4 fragColor;

void main() {
    ivec2 size = textureSize(MainSampler, 0);
    if (!mcv3StripFits(size)) {
        fragColor = vec4(0.0);
        return;
    }
    int columnIndex = int(gl_FragCoord.x);
    int page = columnIndex / MCV3_CRC_CHUNKS;
    if (page >= MCV3_BANK_SLOTS) {
        fragColor = vec4(0.0);
        return;
    }
    int first = (columnIndex % MCV3_CRC_CHUNKS) * MCV3_CRC_CHUNK_BYTES;
    uint checksum = 0u;
    for (int byteIndex = first; byteIndex < first + MCV3_CRC_CHUNK_BYTES; byteIndex += 3) {
        ivec3 position = mcv3PageByteAt(size, page, byteIndex);
        vec4 texel = texelFetch(MainSampler, position.xy, 0);
        for (int channelIndex = 0; channelIndex < 3; ++channelIndex) {
            int offset = byteIndex + channelIndex;
            checksum = mcv3UpdateChecksum(checksum, offset >= 28 && offset < 32 ? 0u : mcv3ByteFromChannel(texel[channelIndex]));
        }
    }
    fragColor = mcv3WordTexel(checksum);
}
#endif

#ifdef MCV3_PASS_PAGES
uniform sampler2D MainSampler;
uniform sampler2D CrcSampler;

layout(location = 0) out vec4 fragColor;

uint mcv3PageByte(ivec2 size, int page, int byteIndex) {
    ivec3 position = mcv3PageByteAt(size, page, byteIndex);
    return mcv3ByteFromChannel(texelFetch(MainSampler, position.xy, 0)[position.z]);
}

uint mcv3PageWord(ivec2 size, int page, int byteIndex) {
    return mcv3PageByte(size, page, byteIndex) | (mcv3PageByte(size, page, byteIndex + 1) << 8u)
        | (mcv3PageByte(size, page, byteIndex + 2) << 16u) | (mcv3PageByte(size, page, byteIndex + 3) << 24u);
}

void main() {
    ivec2 size = textureSize(MainSampler, 0);
    if (!mcv3StripFits(size)) {

        fragColor = vec4(0.0);
        return;
    }
    int columnIndex = int(gl_FragCoord.x);
    int page = columnIndex / 4;
    if (page >= MCV3_BANK_SLOTS) {
        fragColor = vec4(0.0);
        return;
    }
    int field = columnIndex % 4;
    if (field == 1) {
        fragColor = mcv3WordTexel(mcv3PageWord(size, page, 12));
        return;
    }
    if (field == 2) {
        fragColor = mcv3WordTexel(mcv3PageWord(size, page, 20));
        return;
    }
    if (field == 3) {
        fragColor = mcv3WordTexel(mcv3PageWord(size, page, 24));
        return;
    }
    uint type = mcv3PageByte(size, page, 6) | (mcv3PageByte(size, page, 7) << 8u);
    uint number = mcv3PageByte(size, page, 16) | (mcv3PageByte(size, page, 17) << 8u);
    uint count = mcv3PageByte(size, page, 18) | (mcv3PageByte(size, page, 19) << 8u);
    uint total = mcv3PageWord(size, page, 24);
    uint capacity = uint(MCV3_PAGE_CAPACITY);
    bool valid = mcv3PageWord(size, page, 0) == 0x3350434Du && mcv3PageByte(size, page, 4) == 1u
        && mcv3PageByte(size, page, 5) == 6u && type <= 1u && mcv3PageWord(size, page, 8) == MCV3_STREAM_ID
        && number == uint(page) && number < count && total >= uint(MCV3_HEADER_BYTES) && total <= uint(MCV3_MAX_FRAME_BYTES)
        && total <= uint(MCV3_BANK_SLOTS) * capacity
        && count == (total + capacity - 1u) / capacity;
    if (valid) {
        int length = MCV3_PAGE_HEADER + int(min(capacity, total - number * capacity));

        int chunks = length / MCV3_CRC_CHUNK_BYTES;
        uint checksum = 0xFFFFFFFFu;
        for (int chunk = 0; chunk < MCV3_CRC_CHUNKS; ++chunk) {
            if (chunk >= chunks) break;
            checksum = mcv3AdvanceChecksum(checksum) ^ mcv3TexelWord(texelFetch(CrcSampler, ivec2(page * MCV3_CRC_CHUNKS + chunk, 0), 0));
        }
        for (int byteIndex = chunks * MCV3_CRC_CHUNK_BYTES; byteIndex < length; ++byteIndex) {

            checksum = mcv3UpdateChecksum(checksum, byteIndex >= 28 && byteIndex < 32 ? 0u : mcv3PageByte(size, page, byteIndex));
        }
        valid = ~checksum == mcv3PageWord(size, page, 28);
    }
    fragColor = mcv3Texel(uvec4(valid ? 1u : 0u, type, count & 255u, 255u));
}
#endif

#ifdef MCV3_PASS_STATUS
bool mcv3HeaderValid(uint frameId, uint referenceId, uint type);

uniform sampler2D PagesSampler;
uniform sampler2D StateSampler;

layout(location = 0) out vec4 fragColor;

uvec4 mcv3Bytes(sampler2D source, int columnIndex) {
    return uvec4(texelFetch(source, ivec2(columnIndex, 0), 0) * 255.0 + 0.5);
}

uint mcv3Word(sampler2D source, int columnIndex) {
    return mcv3TexelWord(texelFetch(source, ivec2(columnIndex, 0), 0));
}

void main() {
    uvec4 first = mcv3Bytes(PagesSampler, 0);
    uint frameId = mcv3Word(PagesSampler, 1);
    uint referenceId = mcv3Word(PagesSampler, 2);
    uint total = mcv3Word(PagesSampler, 3);
    int count = int(first.z);
    bool valid = first.x == 1u && first.y == (MCV3_KEY_BANK ? 1u : 0u) && count >= 1 && count <= MCV3_BANK_SLOTS;
    for (int page = 1; page < MCV3_BANK_SLOTS; ++page) {
        if (page < count) {
            uvec4 head = mcv3Bytes(PagesSampler, page * 4);
            valid = valid && head.x == 1u && head.y == first.y && head.z == first.z
                && mcv3Word(PagesSampler, page * 4 + 1) == frameId && mcv3Word(PagesSampler, page * 4 + 2) == referenceId
                && mcv3Word(PagesSampler, page * 4 + 3) == total;
        }
    }
    uvec4 state = mcv3Bytes(StateSampler, 0);
    bool shownValid = (state.x & 1u) != 0u;
    bool keyValid = (state.y & 1u) != 0u;
    uint lastId = mcv3Word(StateSampler, 1);
    uint keyId = mcv3Word(StateSampler, 2);
    uint delta = frameId - lastId;
    // A keyframe can restart the sender without a resource reload.
    bool newKey = !keyValid || frameId != keyId;
    bool newer = !shownValid || (delta > 0u && delta < 0x80000000u);
    bool fromKey = keyValid && referenceId == keyId && newer;
    DataBytes = int(total);
    bool accepted = valid && (MCV3_KEY_BANK ? newKey : fromKey)
        && mcv3HeaderValid(frameId, referenceId, first.y);
    bool success = accepted || (!MCV3_KEY_BANK && state.z == 1u);
    bool keyframeOnly = !MCV3_KEY_BANK && success && !accepted;
    uint shownId = keyframeOnly ? keyId : frameId;
    int columnIndex = int(gl_FragCoord.x);
    if (columnIndex == 0) {
        fragColor = mcv3Texel(uvec4(success ? 1u : 0u, MCV3_KEY_BANK ? 1u : 0u, accepted ? 1u : 0u, uint(count)));
    } else if (columnIndex == 1) {
        fragColor = mcv3WordTexel(shownId);
    } else if (columnIndex == 2) {
        fragColor = mcv3WordTexel(total);
    } else {
        fragColor = mcv3WordTexel(referenceId);
    }
}
#endif

#if defined(MCV3_PASS_STATUS) || defined(MCV3_PASS_RESOLVE)
struct Mcv3Frame {
    bool keyframe;
    int payloadStart;
    int groups;
    int descriptorBase;
    int walkBase;
    int rootDescriptors;
    int childDescriptors;
    int descriptors;
};

bool mcv3FrameIndex(out Mcv3Frame frame) {
    frame.keyframe = mcv3ReadWord(12) == mcv3ReadWord(16);
    int roots = ((MCV3_VIDEO_WIDTH + 31) / 32) * ((MCV3_VIDEO_HEIGHT + 31) / 32);
    frame.groups = (roots + 31) / 32;
    int directory = MCV3_HEADER_BYTES + 4 * frame.groups;
    int levels = directory + 4 * ((frame.groups + 7) / 8);
    if (!mcv3Range(levels, 12)) return false;
    uint rootDescriptors = mcv3ReadWord(levels);
    uint childDescriptors = mcv3ReadWord(levels + 4);
    uint grandchildDescriptors = mcv3ReadWord(levels + 8);
    if (rootDescriptors > uint(roots) || childDescriptors > 4u * rootDescriptors || grandchildDescriptors > 4u * childDescriptors || ((childDescriptors | grandchildDescriptors) & 3u) != 0u) return false;
    frame.rootDescriptors = int(rootDescriptors);
    frame.childDescriptors = int(childDescriptors);
    frame.descriptors = int(rootDescriptors + childDescriptors + grandchildDescriptors);
    frame.descriptorBase = levels + 12;
    frame.walkBase = frame.descriptorBase + frame.descriptors;
    int indexEnd = frame.walkBase + 4 * ((frame.descriptors + 7) / 8);
    if (!mcv3Range(indexEnd, 0)) return false;
    frame.payloadStart = indexEnd;
    if (mcv3ReadWord(directory) != 0u) return false;
    if (frame.descriptors > 0 && mcv3ReadWord(frame.walkBase) != 0u) return false;
    uint last = mcv3ReadWord(MCV3_HEADER_BYTES + 4 * (frame.groups - 1));
    if ((roots & 31) != 0 && (last >> uint(roots & 31)) != 0u) return false;
    return frame.descriptors != 0 || frame.payloadStart == DataBytes;
}

bool mcv3HeaderValid(uint frameId, uint referenceId, uint type) {
    if (DataBytes < MCV3_HEADER_BYTES || DataBytes > MCV3_MAX_FRAME_BYTES || type > 1u
        || MCV3_VIDEO_WIDTH < 1 || MCV3_VIDEO_WIDTH > 4096 || MCV3_VIDEO_HEIGHT < 1 || MCV3_VIDEO_HEIGHT > 4096)
        return false;
    if (mcv3ReadWord(0) != 0x3356434du || mcv3ReadWord(4) != 3u
        || mcv3ReadWord(8) != (uint(MCV3_VIDEO_WIDTH) | (uint(MCV3_VIDEO_HEIGHT) << 16u))
        || mcv3ReadWord(12) != frameId || mcv3ReadWord(16) != referenceId || (type == 1u) != (referenceId == frameId))
        return false;
    Mcv3Frame frame;
    return mcv3FrameIndex(frame);
}
#endif

#ifdef MCV3_PASS_RESOLVE
uniform sampler2D StatusSampler;
layout(location = 0) out vec4 fragColor;

// GLSL 330 lacks core bitCount; SWAR also has a fixed cost for bit 31.
uint mcv3Popcount(uint value) {
    value -= (value >> 1u) & 0x55555555u;
    value = (value & 0x33333333u) + ((value >> 2u) & 0x33333333u);
    value = (value + (value >> 4u)) & 0x0f0f0f0fu;
    return (value * 0x01010101u) >> 24u;
}

int mcv3RecordBytes(Mcv3Frame frame, uint descriptor, int size) {
    uint mode = descriptor & 31u;
    if (mode > MCV3_SPLIT || descriptor >> 5u > (mode == MCV3_COMPACT ? 2u : 0u)) return -1;
    if (frame.keyframe && (mode == MCV3_MOTION || mode == MCV3_COMPACT)) return -1;
    if (mode == MCV3_SPLIT) return size > 8 ? 0 : -1;
    if (mode == MCV3_SKIP) return 0;
    if (mode == MCV3_MOTION) return 2;
    if (mode == MCV3_SOLID) return 3;
    if (mode == MCV3_PALETTE) return 6 + size * size / 8;
    if (mode == MCV3_PATTERN) return 7 + size / 8;
    return 10;
}

bool mcv3Walk(Mcv3Frame frame, int descriptor, out int cursor, out int splits) {
    uint checkpoint = mcv3ReadWord(frame.walkBase + (descriptor >> 3) * 4);
    cursor = int(checkpoint & 0x1ffffu);
    splits = int(checkpoint >> 17u);
    int anchor = descriptor & ~7;
    for (int step = 0; step < 7; ++step) {
        int index = anchor + step;
        if (index >= descriptor) break;
        uint value = mcv3ReadByte(frame.descriptorBase + index);
        int size = index < frame.rootDescriptors ? 32 : index < frame.rootDescriptors + frame.childDescriptors ? 16 : 8;
        int bytes = mcv3RecordBytes(frame, value, size);
        if (bytes < 0) return false;
        cursor += bytes;
        splits += (value & 31u) == MCV3_SPLIT ? 1 : 0;
    }
    return cursor <= DataBytes - frame.payloadStart && splits <= descriptor;
}

uint mcv3Resolve(ivec2 pixel, Mcv3Frame frame) {
    int root = (pixel.y >> 5) * ((MCV3_VIDEO_WIDTH + 31) / 32) + (pixel.x >> 5);
    int group = root >> 5;
    uint bit = uint(root & 31);
    uint mask = mcv3ReadWord(MCV3_HEADER_BYTES + group * 4);
    if ((mask & (1u << bit)) == 0u) return 0u;
    uint descriptor = mcv3ReadWord(MCV3_HEADER_BYTES + frame.groups * 4 + (group >> 3) * 4);
    int anchor = group & ~7;
    for (int step = 0; step < 7; ++step) {
        if (anchor + step >= group) break;
        descriptor += mcv3Popcount(mcv3ReadWord(MCV3_HEADER_BYTES + (anchor + step) * 4));
    }
    descriptor += mcv3Popcount(mask & ((1u << bit) - 1u));
    int size = 32;
    for (int level = 0; level < 3; ++level) {
        int first = level == 0 ? 0 : level == 1 ? frame.rootDescriptors : frame.rootDescriptors + frame.childDescriptors;
        int end = level == 0 ? frame.rootDescriptors : level == 1 ? frame.rootDescriptors + frame.childDescriptors : frame.descriptors;
        if (descriptor < uint(first) || descriptor >= uint(end)) return MCV3_CELL_INVALID;
        int cursor, splits;
        if (!mcv3Walk(frame, int(descriptor), cursor, splits)) return MCV3_CELL_INVALID;
        uint value = mcv3ReadByte(frame.descriptorBase + int(descriptor));
        uint mode = value & 31u;
        int offset = frame.payloadStart + cursor;
        int bytes = mcv3RecordBytes(frame, value, size);
        if (bytes < 0 || bytes > DataBytes - offset) return MCV3_CELL_INVALID;
        if (mode == MCV3_SPLIT) {
            size /= 2;
            ivec2 quadrant = (pixel / size) & ivec2(1);
            descriptor = uint(frame.rootDescriptors + 4 * splits + 2 * quadrant.y + quadrant.x);
            continue;
        }

        uint record = mode == MCV3_SKIP ? 0u : mode == MCV3_MOTION
            ? mcv3ReadByte(offset) | (mcv3ReadByte(offset + 1) << 8u) : uint(offset);
        return record | (uint(level) << 22u) | (value << 24u);
    }
    return MCV3_CELL_INVALID;
}

void main() {
    ivec2 cell = ivec2(gl_FragCoord.xy);
    uvec4 status = uvec4(texelFetch(StatusSampler, ivec2(0, 0), 0) * 255.0 + 0.5);
    if (status.z != 1u) {
        fragColor = vec4(0.0);
        return;
    }
    DataBytes = int(mcv3TexelWord(texelFetch(StatusSampler, ivec2(2, 0), 0)));
    Mcv3Frame frame;
    if (!mcv3FrameIndex(frame)) {
        fragColor = mcv3WordTexel(MCV3_CELL_INVALID);
        return;
    }
    uint word = 0u;
    if (cell.y == MCV3_CELLS_HEIGHT) {
        if (cell.x == 0) word = 0x80000000u | (frame.keyframe ? MCV3_KEYFRAME : 0u);
    } else if (cell.x * 8 < MCV3_VIDEO_WIDTH) {
        word = mcv3Resolve(cell * 8, frame);
    }
    fragColor = mcv3WordTexel(word);
}
#endif

#ifdef MCV3_PASS_DECODE_VERTEX
uniform sampler2D StatusSampler;
uniform sampler2D CellsSampler;
layout(location = 1) flat out uvec4 DecodeStatus;
layout(location = 2) flat out uvec2 DecodeFrame;

uint mcv3FrameFlags() {
    return mcv3TexelWord(texelFetch(CellsSampler, ivec2(0, MCV3_CELLS_HEIGHT), 0));
}

void main() {
    vec2 textureCoordinates = vec2((gl_VertexIndex << 1) & 2, gl_VertexIndex & 2);
    gl_Position = vec4(textureCoordinates * 2.0 - 1.0, 0.0, 1.0);
    DecodeStatus = uvec4(texelFetch(StatusSampler, ivec2(0, 0), 0) * 255.0 + 0.5);
    DecodeFrame = uvec2(mcv3FrameFlags(), mcv3TexelWord(texelFetch(StatusSampler, ivec2(2, 0), 0)));
}
#endif

#ifdef MCV3_PASS_DECODE
uniform sampler2D CellsSampler;
uniform sampler2D PreviousSampler;
uniform sampler2D KeySampler;
layout(location = 1) flat in uvec4 DecodeStatus;
layout(location = 2) flat in uvec2 DecodeFrame;
layout(location = 0) out vec4 fragColor;

vec3 mcv3Predict(ivec2 pixel, ivec2 motion) {
    ivec2 position = clamp(pixel + motion, ivec2(0), ivec2(MCV3_VIDEO_WIDTH, MCV3_VIDEO_HEIGHT) - 1);
    return floor(texelFetch(KeySampler, position, 0).rgb * 255.0 + 0.5);
}

float mcv3CompactNode(int offset, ivec2 node) {
    int index = node.y * 4 + node.x;
    uint value = mcv3ReadByte(offset + index / 2);
    return float(mcv3Signed(value >> uint((index & 1) * 4), 4u));
}

float mcv3CompactGrid(int offset, ivec2 local, int size) {
    vec2 position = clamp((vec2(local) + 0.5) * 4.0 / float(size) - 0.5, vec2(0.0), vec2(3.0));
    ivec2 lower = ivec2(floor(position)), upper = min(lower + 1, ivec2(3));
    vec2 fraction = fract(position);
    float top = mix(mcv3CompactNode(offset, lower), mcv3CompactNode(offset, ivec2(upper.x, lower.y)), fraction.x);
    float bottom = mix(mcv3CompactNode(offset, ivec2(lower.x, upper.y)), mcv3CompactNode(offset, upper), fraction.x);
    return mix(top, bottom, fraction.y);
}

vec3 mcv3Compact(int offset, uint quantizer, ivec2 pixel, int size) {
    ivec2 motion = ivec2(mcv3Signed(mcv3ReadByte(offset), 8u), mcv3Signed(mcv3ReadByte(offset + 1), 8u));
    return mcv3Predict(pixel, motion) + float(1u << quantizer) * mcv3CompactGrid(offset + 2, pixel % size, size);
}

vec3 mcv3Pattern(int offset, ivec2 pixel, int size) {
    uint orientation = mcv3ReadByte(offset + 6);
    if (orientation > 1u) return mcv3Predict(pixel, ivec2(0));
    int axis = (orientation == 0u ? pixel.x : pixel.y) % size;
    int selector = int((mcv3ReadByte(offset + 7 + axis / 8) >> uint(axis & 7)) & 1u);
    return mcv3ReadColor(offset + selector * 3);
}

vec3 mcv3Decode(ivec2 pixel) {
    uint cell = mcv3TexelWord(texelFetch(CellsSampler, pixel / 8, 0));
    if ((DecodeFrame.x & 0x80000000u) == 0u || cell == MCV3_CELL_INVALID) return mcv3Predict(pixel, ivec2(0));
    uint mode = (cell >> 24u) & 31u;
    if (mode == MCV3_SKIP) return (DecodeFrame.x & MCV3_KEYFRAME) == 0u ? mcv3Predict(pixel, ivec2(0)) : vec3(0.0);
    if (mode == MCV3_MOTION)
        return mcv3Predict(pixel, ivec2(mcv3Signed(cell, 8u), mcv3Signed(cell >> 8u, 8u)));
    DataBytes = int(DecodeFrame.y);
    int offset = int(cell & MCV3_CELL_OFFSET);
    int size = 32 >> int((cell >> 22u) & 3u);
    if (mode == MCV3_SOLID) return mcv3ReadColor(offset);
    if (mode == MCV3_PALETTE) {
        ivec2 local = pixel % size;
        // Exact float products avoid Intel's GLSL 330 dynamic-shift/multiply miscompile.
        int index = int(float(local.y) * float(size)) + local.x;
        uint selector = (mcv3ReadByte(offset + 6 + index / 8) >> uint(index & 7)) & 1u;
        return mcv3ReadColor(offset + int(selector) * 3);
    }
    if (mode == MCV3_PATTERN) return mcv3Pattern(offset, pixel, size);
    if (mode == MCV3_COMPACT) return mcv3Compact(offset, cell >> 29u, pixel, size);
    return mcv3Predict(pixel, ivec2(0));
}

void main() {
    ivec2 pixel = ivec2(gl_FragCoord.xy);
    if (DecodeStatus.z != 1u) {
        fragColor = texelFetch(PreviousSampler, pixel, 0);
        if (DecodeStatus.x == 1u) {
            fragColor = texelFetch(KeySampler, pixel, 0);
        }
        return;
    }
    vec3 color = mcv3Decode(pixel);
    fragColor = vec4(clamp(floor(color + 0.5), 0.0, 255.0) / 255.0, 1.0);
}
#endif

#ifdef MCV3_PASS_STATE
uniform sampler2D StateSampler;
uniform sampler2D StatusSampler;

layout(location = 0) out vec4 fragColor;

void main() {
    int columnIndex = int(gl_FragCoord.x);
    vec4 kept = texelFetch(StateSampler, ivec2(columnIndex, 0), 0);
    uvec4 status = uvec4(texelFetch(StatusSampler, ivec2(0, 0), 0) * 255.0 + 0.5);
    bool keyBank = status.y == 1u;
    if (keyBank && columnIndex == 0) {
        kept.b = 0.0;
    }
    if (status.z != 1u) {
        fragColor = kept;
        return;
    }
    uint frameId = mcv3TexelWord(texelFetch(StatusSampler, ivec2(1, 0), 0));
    vec4 frameTexel = mcv3WordTexel(frameId);
    if (columnIndex == 0) {
        uvec4 keptBytes = uvec4(kept * 255.0 + 0.5);
        fragColor = mcv3Texel(uvec4(1u, keyBank ? 1u : keptBytes.g, keyBank ? 1u : keptBytes.b, 255u));
    } else if (columnIndex == 1) {
        fragColor = frameTexel;
    } else if (columnIndex == 2) {
        fragColor = keyBank ? frameTexel : kept;
    } else {
        fragColor = mcv3WordTexel(mcv3TexelWord(kept) + 1u);
    }
}
#endif

#ifdef MCV3_PASS_COPY
uniform sampler2D InSampler;

layout(location = 0) out vec4 fragColor;

void main() {
    fragColor = texelFetch(InSampler, ivec2(gl_FragCoord.xy), 0);
}
#endif

#ifdef MCV3_PASS_VIEW
uniform sampler2D MainSampler;
uniform sampler2D StateSampler;

layout(location = 0) out vec4 fragColor;

const int MCV3_VIEW_FLOATS = 3;
// Projected-corner rounding requires a margin around the screen's convex hull.
const int MCV3_VIEW_MARGIN = 2;

ivec3 mcv3DescriptorBytes(ivec2 size, int row, int columnIndex) {
    return ivec3(texelFetch(MainSampler, mcv3FromTop(size, columnIndex, row), 0).rgb * 255.0 + 0.5);
}

float mcv3DescriptorFloat(ivec2 size, int row, int index) {
    ivec3 low = mcv3DescriptorBytes(size, row, 2 + index * 2);
    ivec3 high = mcv3DescriptorBytes(size, row, 3 + index * 2);
    return uintBitsToFloat(uint(low.r) | (uint(low.g) << 8u) | (uint(low.b) << 16u) | (uint(high.r) << 24u));
}

mat4 mcv3Projection(ivec2 size, int row) {
    mat4 projection;
    for (int index = 0; index < 16; ++index) {
        projection[index / 4][index % 4] = mcv3DescriptorFloat(size, row, 12 + index);
    }
    return projection;
}

void main() {
    ivec2 size = textureSize(MainSampler, 0);
    if (!mcv3StripFits(size)) {

        fragColor = vec4(0.0);
        return;
    }
    int columnIndex = int(gl_FragCoord.x);
    int row = mcv3DescriptorRow(size.x);
    if (columnIndex >= MCV3_VIEW_FLOATS) {
        fragColor = mcv3WordTexel(floatBitsToUint(mcv3DescriptorFloat(size, row, columnIndex - MCV3_VIEW_FLOATS)));
        return;
    }
    bool shown = (uint(texelFetch(StateSampler, ivec2(0, 0), 0).x * 255.0 + 0.5) & 1u) != 0u;
    bool present = mcv3DescriptorBytes(size, row, 0) == ivec3(0x4D, 0x43, 0x56) && mcv3DescriptorBytes(size, row, 1).r == 0xA1;

    vec3 topLeft = vec3(mcv3DescriptorFloat(size, row, 0), mcv3DescriptorFloat(size, row, 1), mcv3DescriptorFloat(size, row, 2));
    vec3 right = vec3(mcv3DescriptorFloat(size, row, 4), mcv3DescriptorFloat(size, row, 5), mcv3DescriptorFloat(size, row, 6));
    vec3 down = vec3(mcv3DescriptorFloat(size, row, 8), mcv3DescriptorFloat(size, row, 9), mcv3DescriptorFloat(size, row, 10));
    vec2 cells = vec2(mcv3DescriptorFloat(size, row, 3), mcv3DescriptorFloat(size, row, 7));
    mat4 projection = mcv3Projection(size, row);
    bool front = true;
    vec2 low = vec2(1e9);
    vec2 high = vec2(-1e9);
    for (int corner = 0; corner < 4; ++corner) {
        vec2 position = vec2(corner & 1, corner >> 1) * cells;
        vec4 clip = projection * vec4(topLeft + right * position.x + down * position.y, 1.0);
        front = front && clip.w > 0.0;
        vec2 pixel = (clip.xy / clip.w + 1.0) * 0.5 * vec2(size) - 0.5;
        low = min(low, pixel);
        high = max(high, pixel);
    }

    front = front && all(greaterThan(low, vec2(-65536.0))) && all(lessThan(high, vec2(65536.0)));
    ivec2 first = clamp(ivec2(floor(low)) - MCV3_VIEW_MARGIN, ivec2(0), size - 1);
    ivec2 last = clamp(ivec2(ceil(high)) + MCV3_VIEW_MARGIN, ivec2(0), size - 1);
    if (columnIndex == 0) {
        fragColor = mcv3WordTexel((shown ? 1u : 0u) | (present ? 2u : 0u) | (front ? 4u : 0u));
    } else if (columnIndex == 1) {
        fragColor = mcv3WordTexel(uint(first.x) | (uint(first.y) << 16u));
    } else {
        fragColor = mcv3WordTexel(uint(last.x) | (uint(last.y) << 16u));
    }
}
#endif

#ifdef MCV3_PASS_SCREEN_VERTEX
uniform sampler2D ViewSampler;

layout(location = 1) flat out uvec4 ScreenView;
layout(location = 2) flat out vec4 ScreenTopLeft;
layout(location = 3) flat out vec4 ScreenRight;
layout(location = 4) flat out vec4 ScreenDown;
layout(location = 5) flat out vec4 ScreenProjection0;
layout(location = 6) flat out vec4 ScreenProjection1;
layout(location = 7) flat out vec4 ScreenProjection2;
layout(location = 8) flat out vec4 ScreenProjection3;

uint mcv3View(int columnIndex) {
    return mcv3TexelWord(texelFetch(ViewSampler, ivec2(columnIndex, 0), 0));
}

float mcv3DescriptorFloat(int index) {
    return uintBitsToFloat(mcv3View(3 + index));
}

void main() {
    vec2 textureCoordinates = vec2((gl_VertexIndex << 1) & 2, gl_VertexIndex & 2);
    gl_Position = vec4(textureCoordinates * vec2(2, 2) + vec2(-1, -1), 0, 1);
    ScreenView = uvec4(mcv3View(0), mcv3View(1), mcv3View(2), 0u);

    ScreenTopLeft = vec4(mcv3DescriptorFloat(0), mcv3DescriptorFloat(1), mcv3DescriptorFloat(2), mcv3DescriptorFloat(3));
    ScreenRight = vec4(mcv3DescriptorFloat(4), mcv3DescriptorFloat(5), mcv3DescriptorFloat(6), mcv3DescriptorFloat(7));
    ScreenDown = vec4(mcv3DescriptorFloat(8), mcv3DescriptorFloat(9), mcv3DescriptorFloat(10), 0.0);
    mat4 projection;
    for (int index = 0; index < 16; ++index) {
        projection[index / 4][index % 4] = mcv3DescriptorFloat(12 + index);
    }
    ScreenProjection0 = projection[0];
    ScreenProjection1 = projection[1];
    ScreenProjection2 = projection[2];
    ScreenProjection3 = projection[3];
}
#endif

#ifdef MCV3_PASS_SCREEN
uniform sampler2D MainSampler;
uniform sampler2D MainDepthSampler;
uniform sampler2D PictureSampler;
uniform sampler2D StateSampler;
uniform sampler2D KeyPagesSampler;
uniform sampler2D PagesSampler;
uniform sampler2D StatusSampler;
uniform sampler2D ViewSampler;

layout(location = 1) flat in uvec4 ScreenView;
layout(location = 2) flat in vec4 ScreenTopLeft;
layout(location = 3) flat in vec4 ScreenRight;
layout(location = 4) flat in vec4 ScreenDown;
layout(location = 5) flat in vec4 ScreenProjection0;
layout(location = 6) flat in vec4 ScreenProjection1;
layout(location = 7) flat in vec4 ScreenProjection2;
layout(location = 8) flat in vec4 ScreenProjection3;

layout(location = 0) out vec4 fragColor;

vec4 mcv3Picture(ivec2 position) {
    return vec4(texelFetch(PictureSampler, position, 0).rgb, 1.0);
}

void main() {
    ivec2 size = textureSize(MainSampler, 0);
    ivec2 pixel = ivec2(gl_FragCoord.xy);
    int fromTop = size.y - 1 - pixel.y;
    int strip = mcv3StripRows(size.x);

    ivec2 source = fromTop < strip && mcv3StripFits(size) && !MCV3_DEBUG_VIEW ? mcv3FromTop(size, pixel.x, strip) : pixel;
    // Only the first screen's pass covers the strip: covering it again would smear the earlier screens' pictures.
    vec4 scene = texelFetch(MainSampler, MCV3_SCREEN_INDEX == 0 ? source : pixel, 0);
    fragColor = scene;
    int debugRow = fromTop - strip - MCV3_DEBUG_TOP;
    if (MCV3_DEBUG_VIEW && debugRow >= 0 && debugRow < 24 && pixel.x >= MCV3_VIDEO_WIDTH + 8) {
        int square = (pixel.x - MCV3_VIDEO_WIDTH - 8) / 24;
        if ((pixel.x - MCV3_VIDEO_WIDTH - 8) % 24 < 20 && debugRow < 20) {
            if (square < MCV3_PAGE_SLOTS) {
                vec4 page = (square < MCV3_KEY_SLOTS)
                    ? texelFetch(KeyPagesSampler, ivec2(square * 4, 0), 0)
                    : texelFetch(PagesSampler, ivec2((square - MCV3_KEY_SLOTS) * 4, 0), 0);
                bool valid = mcv3ByteFromChannel(page.x) == 1u;
                fragColor = valid ? vec4(0.0, 1.0, 0.0, 1.0) : vec4(1.0, 0.0, 0.0, 1.0);
                return;
            }
            if (square == MCV3_PAGE_SLOTS) {
                uvec4 status = uvec4(texelFetch(StatusSampler, ivec2(0, 0), 0) * 255.0 + 0.5);
                bool valid = mcv3ByteFromChannel(texelFetch(KeyPagesSampler, ivec2(0, 0), 0).x) == 1u
                    || mcv3ByteFromChannel(texelFetch(PagesSampler, ivec2(0, 0), 0).x) == 1u;
                fragColor = status.x == 1u ? vec4(0.0, 1.0, 0.0, 1.0) : valid ? vec4(0.0, 0.0, 1.0, 1.0) : vec4(1.0, 0.0, 0.0, 1.0);
                return;
            }
            if (square <= MCV3_PAGE_SLOTS + 4) {
                vec4 count = texelFetch(StateSampler, ivec2(3, 0), 0);
                fragColor = vec4(vec3(count[square - MCV3_PAGE_SLOTS - 1]), 1.0);
                return;
            }
        }
    }
    uint view = ScreenView.x;
    if ((view & 1u) == 0u) {
        return;
    }
    if (MCV3_DEBUG_VIEW && debugRow >= 0 && debugRow < MCV3_VIDEO_HEIGHT && pixel.x < MCV3_VIDEO_WIDTH) {
        fragColor = mcv3Picture(ivec2(pixel.x, debugRow));
        return;
    }
    if ((view & 2u) == 0u) {
        return;
    }

    if ((view & 4u) != 0u) {
        uint first = ScreenView.y;
        uint last = ScreenView.z;
        if (pixel.x < int(first & 65535u) || pixel.y < int(first >> 16u) || pixel.x > int(last & 65535u) || pixel.y > int(last >> 16u)) {
            return;
        }
    }
    vec3 topLeft = ScreenTopLeft.xyz;
    vec3 right = ScreenRight.xyz;
    vec3 down = ScreenDown.xyz;
    vec2 cells = vec2(ScreenTopLeft.w, ScreenRight.w);
    mat4 projection = mat4(ScreenProjection0, ScreenProjection1, ScreenProjection2, ScreenProjection3);

    vec2 normalizedCoordinates = (vec2(pixel) + 0.5) / vec2(size) * 2.0 - 1.0;
    vec4 far = inverse(projection) * vec4(normalizedCoordinates, 0.5, 1.0);
    vec3 direction = far.xyz / far.w;
    vec3 normal = cross(right, down);
    float denominator = dot(direction, normal);
    if (abs(denominator) < 1e-12) {
        return;
    }
    float rayDistance = dot(topLeft, normal) / denominator;
    vec3 hit = direction * rayDistance;
    vec3 local = hit - topLeft;
    vec2 textureCoordinates = vec2(dot(local, right) / dot(right, right), dot(local, down) / dot(down, down)) / cells;
    if (rayDistance <= 0.0 || any(lessThan(textureCoordinates, vec2(0.0))) || any(greaterThanEqual(textureCoordinates, vec2(1.0)))) {
        return;
    }
    vec4 clip = projection * vec4(hit, 1.0);
    float depth = clip.z / clip.w;
    // Projection depth may use zero-to-one or negative-one-to-one clip coordinates.
    float planeDepth = abs(projection[2][2]) < 0.5 ? depth : depth * 0.5 + 0.5;
    float sceneDepth = texelFetch(MainDepthSampler, source, 0).r;
    // Minecraft uses reversed depth: larger values are nearer.
    if (sceneDepth > planeDepth * 1.00001) {
        return;
    }
    ivec2 video = ivec2(MCV3_VIDEO_WIDTH, MCV3_VIDEO_HEIGHT);
    fragColor = mcv3Picture(min(ivec2(floor(textureCoordinates * vec2(video))), video - 1));
}
#endif

#ifdef MCV3_PASS_OUTLINE
uniform sampler2D OutlineSampler;

layout(location = 0) out vec4 fragColor;

void main() {
    vec4 outline = texelFetch(OutlineSampler, ivec2(gl_FragCoord.xy), 0);
    ivec3 color = ivec3(outline.rgb * 255.0 + 0.5);
    fragColor = outline.a > 0.0 && color == MCV3_OUTLINE_COLOR ? vec4(0.0) : outline;
}
#endif

#if defined(MCV3_PASS_TEXT_VERTEX) || defined(MCV3_PASS_TEXT_FRAGMENT)

// One table read (Mcv3Pack.alphabet) instead of a search of the 64 colors; a color outside the alphabet finds another color or none.
int mcv3Symbol(vec4 texel) {
    ivec3 texelColor = ivec3(texel.rgb * 255.0 + 0.5);
    uint key = uint(texelColor.r << 16 | texelColor.g << 8 | texelColor.b);
    uint entry = MCV3_SYMBOLS[(key * MCV3_SYMBOL_HASH) >> MCV3_SYMBOL_SHIFT];
    return entry >> 6u == key ? int(entry & 63u) : -1;
}

int mcv3SymbolAt(sampler2D map, int index) {
    return mcv3Symbol(texelFetch(map, ivec2(index % 128, index / 128), 0));
}

int mcv3PageBits(sampler2D map, int bit, int width) {
    int value = 0;
    for (int index = 0; index < width; ++index) {
        int bitOffset = bit + index;
        int symbol = max(mcv3SymbolAt(map, bitOffset / 6), 0);
        value |= ((symbol >> (bitOffset % 6)) & 1) << index;
    }
    return value;
}

int mcv3ScreenOf(uint stream) {
    for (int screen = 0; screen < MCV3_SCREENS; ++screen) {
        if (MCV3_SCREEN_STREAMS[screen] == stream) {
            return screen;
        }
    }
    return -1;
}

int mcv3PageScreen(sampler2D map) {
    if (mcv3SymbolAt(map, 0) != 13 || mcv3SymbolAt(map, 1) != 13 || mcv3SymbolAt(map, 2) != 4
        || mcv3SymbolAt(map, 3) != 20 || mcv3SymbolAt(map, 4) != 51 || mcv3SymbolAt(map, 5) != 4
        || mcv3SymbolAt(map, 6) != 32) {
        return -1;
    }
    uint stream = uint(mcv3PageBits(map, 64, 16)) | (uint(mcv3PageBits(map, 80, 16)) << 16u);
    return mcv3ScreenOf(stream);
}

bool mcv3IsAnchor(sampler2D map) {
    return mcv3SymbolAt(map, 0) == 21 && mcv3SymbolAt(map, 1) == 3 && mcv3SymbolAt(map, 2) == 58
        && mcv3SymbolAt(map, 3) == 44 && mcv3SymbolAt(map, 4) == 9 && mcv3SymbolAt(map, 5) == 37
        && mcv3SymbolAt(map, 6) == 60 && mcv3SymbolAt(map, 7) == 17;
}
#endif

#ifdef MCV3_PASS_TEXT_VERTEX

layout(location = 4) flat out int mcv3Kind;
layout(location = 5) flat out int mcv3Slot;
layout(location = 6) flat out vec4 mcv3TopLeft;
layout(location = 7) flat out vec4 mcv3Right;
layout(location = 8) flat out vec4 mcv3Down;
// Mesa llvmpipe crashes with a flat mat4 varying; pass the columns separately.
layout(location = 9) flat out vec4 mcv3ProjectionColumn0;
layout(location = 10) flat out vec4 mcv3ProjectionColumn1;
layout(location = 11) flat out vec4 mcv3ProjectionColumn2;
layout(location = 12) flat out vec4 mcv3ProjectionColumn3;

vec4 mcv3Place(vec2 textureCoordinates, float leftPixel, float topPixel, float rightPixel, float bottomPixel) {
    vec2 size = ScreenSize;
    float left = leftPixel / size.x * 2.0 - 1.0;
    float right = rightPixel / size.x * 2.0 - 1.0;
    float top = 1.0 - topPixel / size.y * 2.0;
    float bottom = 1.0 - bottomPixel / size.y * 2.0;
    return vec4(mix(left, right, textureCoordinates.x), mix(top, bottom, textureCoordinates.y), 0.999, 1.0);
}

void mcv3TextVertex() {
    mcv3Kind = 0;
    mcv3Slot = 0;
    mcv3TopLeft = vec4(0.0);
    mcv3Right = vec4(0.0);
    mcv3Down = vec4(0.0);
    mcv3ProjectionColumn0 = vec4(0.0);
    mcv3ProjectionColumn1 = vec4(0.0);
    mcv3ProjectionColumn2 = vec4(0.0);
    mcv3ProjectionColumn3 = vec4(0.0);
#if !defined(IS_GUI) && !defined(IS_SEE_THROUGH) && !defined(IS_GRAYSCALE)
    if (textureSize(Sampler0, 0) != ivec2(128, 128)) {
        return;
    }
    int width = int(ScreenSize.x);
    if (!mcv3StripFits(ivec2(ScreenSize))) {
        return;
    }
    int pageScreen = mcv3PageScreen(Sampler0);
    if (pageScreen >= 0) {

        int page = mcv3PageBits(Sampler0, 128, 16);
        bool keyframe = mcv3PageBits(Sampler0, 48, 16) == 1;
        int keySlots = MCV3_SCREEN_KEY_SLOTS[pageScreen];
        int bankSlots = keyframe ? keySlots : MCV3_SCREEN_SLOTS[pageScreen] - keySlots;
        int bankOffset = keyframe ? 0 : keySlots;
        if (page < bankSlots) {
            int slot = MCV3_SCREEN_FIRST_SLOTS[pageScreen] + bankOffset + page;
            gl_Position = mcv3Place(UV0, 0.0, float(mcv3SlotRow(width, slot)), float(width), float(mcv3SlotRow(width, slot + 1)));
            mcv3Kind = 1;
            mcv3Slot = slot;
        }
        return;
    }
    if (!mcv3IsAnchor(Sampler0)) {
        return;
    }
    int column = mcv3SymbolAt(Sampler0, 8);
    int row = mcv3SymbolAt(Sampler0, 9);
    int columns = mcv3SymbolAt(Sampler0, 10);
    int screenRows = mcv3SymbolAt(Sampler0, 11);
    int facing = mcv3SymbolAt(Sampler0, 12);
    int streamLow = mcv3SymbolAt(Sampler0, 13);
    int streamHigh = mcv3SymbolAt(Sampler0, 14);
    int check = mcv3SymbolAt(Sampler0, 15);
    if (((column + row + columns + screenRows + facing + streamLow + streamHigh) & 63) != check || facing > 3) {
        return;
    }
    int anchorScreen = mcv3ScreenOf(uint(streamLow | (streamHigh << 6)));
    if (anchorScreen < 0) {
        return;
    }

    vec3 right = facing == 0 ? vec3(1.0, 0.0, 0.0) : facing == 1 ? vec3(0.0, 0.0, 1.0)
        : facing == 2 ? vec3(-1.0, 0.0, 0.0) : vec3(0.0, 0.0, -1.0);
    vec3 down = vec3(0.0, -1.0, 0.0);
    vec3 corner = (ModelViewMat * vec4(Position, 1.0)).xyz;
    vec3 projectedRight = (ModelViewMat * vec4(right, 0.0)).xyz;
    vec3 projectedDown = (ModelViewMat * vec4(down, 0.0)).xyz;
    vec3 tileTopLeft = corner - UV0.x * projectedRight - UV0.y * projectedDown;
    vec3 screenTopLeft = tileTopLeft - float(column) * projectedRight - float(row) * projectedDown;
    mcv3TopLeft = vec4(screenTopLeft, float(columns));
    mcv3Right = vec4(projectedRight, float(screenRows));
    mcv3Down = vec4(projectedDown, float(column * 64 + row));
    mcv3ProjectionColumn0 = ProjMat[0];
    mcv3ProjectionColumn1 = ProjMat[1];
    mcv3ProjectionColumn2 = ProjMat[2];
    mcv3ProjectionColumn3 = ProjMat[3];
    float descriptor = float(mcv3DescriptorRowOf(width, anchorScreen));
    gl_Position = mcv3Place(UV0, 0.0, descriptor, float(MCV3_DESCRIPTOR_PIXELS), descriptor + 1.0);
    mcv3Kind = 2;
#endif
}
#endif

#ifdef MCV3_PASS_TEXT_FRAGMENT
layout(location = 4) flat in int mcv3Kind;
layout(location = 5) flat in int mcv3Slot;
layout(location = 6) flat in vec4 mcv3TopLeft;
layout(location = 7) flat in vec4 mcv3Right;
layout(location = 8) flat in vec4 mcv3Down;
layout(location = 9) flat in vec4 mcv3ProjectionColumn0;
layout(location = 10) flat in vec4 mcv3ProjectionColumn1;
layout(location = 11) flat in vec4 mcv3ProjectionColumn2;
layout(location = 12) flat in vec4 mcv3ProjectionColumn3;

#if !defined(OIT_ALPHA_ONLY) && !defined(OIT_ACCUMULATE)

float mcv3DescriptorFloat(int index) {
    if (index < 12) {
        vec4 descriptorVector = index < 4 ? mcv3TopLeft : index < 8 ? mcv3Right : mcv3Down;
        return descriptorVector[index % 4];
    }
    int projectionIndex = index - 12;
    vec4 column = projectionIndex < 4 ? mcv3ProjectionColumn0 : projectionIndex < 8 ? mcv3ProjectionColumn1 : projectionIndex < 12 ? mcv3ProjectionColumn2 : mcv3ProjectionColumn3;
    return column[projectionIndex % 4];
}

void mcv3WritePage() {
    // Alpha 1 prevents translucent blending from changing the page bytes.
    int width = int(ScreenSize.x);
    int row = int(ScreenSize.y) - 1 - int(gl_FragCoord.y) - mcv3SlotRow(width, mcv3Slot);
    int pixel = row * width + int(gl_FragCoord.x);
    if (row < 0 || pixel >= MCV3_PAGE_PIXELS) {
        discard;
    }
    uint bits = 0u;
    for (int index = 0; index < 4; ++index) {
        bits |= uint(max(mcv3SymbolAt(Sampler0, pixel * 4 + index), 0)) << uint(6 * index);
    }
    fragColor = mcv3Texel(uvec4(bits & 255u, (bits >> 8u) & 255u, bits >> 16u, 255u));
}

void mcv3WriteDescriptor() {
    int columnIndex = int(gl_FragCoord.x);
    if (columnIndex == 0) {
        fragColor = mcv3Texel(uvec4(0x4Du, 0x43u, 0x56u, 255u));
    } else if (columnIndex == 1) {
        fragColor = mcv3Texel(uvec4(0xA1u, 0u, 0u, 255u));
    } else if ((columnIndex - 2) / 2 < 28) {
        uint bits = floatBitsToUint(mcv3DescriptorFloat((columnIndex - 2) / 2));
        fragColor = columnIndex % 2 == 0 ? mcv3Texel(uvec4(bits & 255u, (bits >> 8u) & 255u, (bits >> 16u) & 255u, 255u))
            : mcv3Texel(uvec4(bits >> 24u, 0u, 0u, 255u));
    } else {
        fragColor = mcv3Texel(uvec4(0u, 0u, 0u, 255u));
    }
}
#endif

bool mcv3TextFragment() {
    if (mcv3Kind != 0) {
        #if defined(OIT_ALPHA_ONLY) || defined(OIT_ACCUMULATE)
        // Improved transparency redirects text to targets that cannot carry exact page bytes.
        discard;
        #else
        if (mcv3Kind == 1) {
            mcv3WritePage();
        } else {
            mcv3WriteDescriptor();
        }
        return true;
        #endif
    }

    return false;
}
#endif

#endif
