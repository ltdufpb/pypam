// Reads and writes ZIP files, with the browser's own decompression.
async function openZip(data, limit) {
    const view = new DataView(data.buffer, data.byteOffset, data.byteLength), files = [];
    let end = data.length - 22;
    while (end >= 0 && view.getUint32(end, true) !== 0x06054b50) end--;
    if (end < 0) throw new Error("não é um arquivo ZIP.");
    let at = view.getUint32(end + 16, true), total = 0;
    for (let left = view.getUint16(end + 10, true); left > 0; left--) {
        if (view.getUint32(at, true) !== 0x02014b50) throw new Error("o arquivo está incompleto.");
        const flags = view.getUint16(at + 8, true), method = view.getUint16(at + 10, true), packed = view.getUint32(at + 20, true);
        const size = view.getUint32(at + 24, true), nameSize = view.getUint16(at + 28, true), start = view.getUint32(at + 42, true);
        const name = new TextDecoder(flags & 0x800 ? "utf-8" : "windows-1252").decode(data.subarray(at + 46, at + 46 + nameSize)).replaceAll("\\", "/");
        at += 46 + nameSize + view.getUint16(at + 30, true) + view.getUint16(at + 32, true);
        if (name.endsWith("/")) continue;
        if (flags & 1) throw new Error("ele tem senha.");
        if (method !== 0 && method !== 8) throw new Error("o tipo de compactação não é aceito.");
        if ((total += size) > limit) throw new Error(`ele passa do limite de ${limit / 2 ** 20} MB.`);
        const from = start + 30 + view.getUint16(start + 26, true) + view.getUint16(start + 28, true), content = data.subarray(from, from + packed);
        files.push({name, data: method ? await inflate(content, size) : content.slice()});
    }
    return files;
}

// Stops at the size that the ZIP declares, whatever its content is.
async function inflate(content, size) {
    const reader = new Blob([content]).stream().pipeThrough(new DecompressionStream("deflate-raw")).getReader(), result = new Uint8Array(size);
    let position = 0;
    for (;;) {
        const {done, value} = await reader.read();
        if (done) break;
        if (position + value.length > size) throw new Error("o arquivo está danificado.");
        result.set(value, position);
        position += value.length;
    }
    if (position !== size) throw new Error("o arquivo está danificado.");
    return result;
}

const CRC = Uint32Array.from({length: 256}, (_, value) => {
    for (let bit = 0; bit < 8; bit++) value = value & 1 ? (value >>> 1) ^ 0xedb88320 : value >>> 1;
    return value;
});

// Without compression, which is enough to download a folder.
function makeZip(files) {
    const parts = [], index = [];
    let position = 0;
    const record = (values) => {
        const bytes = new Uint8Array(values.reduce((sum, [size]) => sum + size, 0)), view = new DataView(bytes.buffer);
        let at = 0;
        for (const [size, value] of values) {
            if (size === 2) view.setUint16(at, value, true); else view.setUint32(at, value, true);
            at += size;
        }
        return bytes;
    };
    for (const {name, data} of files) {
        const path = new TextEncoder().encode(name);
        let crc = -1;
        for (const byte of data) crc = CRC[(crc ^ byte) & 255] ^ (crc >>> 8);
        const common = [[2, 20], [2, 0x800], [2, 0], [2, 0], [2, 0x5821], [4, (crc ^ -1) >>> 0], [4, data.length], [4, data.length], [2, path.length], [2, 0]];
        const header = record([[4, 0x04034b50], ...common]);
        index.push(record([[4, 0x02014b50], [2, 20], ...common, [2, 0], [2, 0], [2, 0], [4, 0], [4, position]]), path);
        parts.push(header, path, data);
        position += header.length + path.length + data.length;
    }
    const indexSize = index.reduce((sum, part) => sum + part.length, 0);
    return new Blob([...parts, ...index, record([[4, 0x06054b50], [2, 0], [2, 0], [2, files.length], [2, files.length], [4, indexSize], [4, position], [2, 0]])]);
}
