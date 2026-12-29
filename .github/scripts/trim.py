#!/usr/bin/env python3
# Binabawasan ang ramdisk at ibinabalik ang boot header sa stock (Android 12, 2022-09).
import sys, gzip, hashlib, struct, fnmatch

REMOVE = [
    'system/bin/update_engine_sideload',
    'system/bin/bash',
    'system/bin/sload_f2fs',
    'system/bin/exfat-fuse',
    'system/lib64/libclang_rt.ubsan_standalone-*.so',
    'system/usr/share/zoneinfo/tzdata',
    'vendor/lib/modules/fmradio_drv_mt6631.ko',
    'sbin/fsck.f2fs',
]
STOCK_OSV = 0x18000169

img = sys.argv[1]
d = open(img, 'rb').read()
assert d[:8] == b'ANDROID!'
ks, _, rs, _, ss, _, _, page, hv, _ = struct.unpack('<10I', d[8:48])
assert hv == 2
dbs = struct.unpack('<I', d[1632:1636])[0]
dts = struct.unpack('<I', d[1648:1652])[0]
up = lambda n: (n + page - 1) // page * page
parts, off = [], page
for size in (ks, rs, ss, dbs, dts):
    parts.append(d[off:off + size])
    off += up(size)

cpio = gzip.decompress(parts[1])
out, o, removed = bytearray(), 0, []

def pad(b):
    b += b'\0' * (-len(b) % 4)

while True:
    assert cpio[o:o + 6] == b'070701'
    f = [int(cpio[o + 6 + i * 8:o + 14 + i * 8], 16) for i in range(13)]
    fsize, nlen = f[6], f[11]
    name = cpio[o + 110:o + 110 + nlen - 1].decode()
    start = (o + 110 + nlen + 3) & ~3
    data = cpio[start:start + fsize]
    header = cpio[o:o + 110]
    o = (start + fsize + 3) & ~3
    if any(fnmatch.fnmatch(name, p) for p in REMOVE):
        removed.append(name)
        continue
    if name == 'twres/ui.xml':  # alisin ang orasan sa status bar
        data = data.replace(b'%tw_time%', b' ')
        header = header[:54] + b'%08x' % len(data) + header[62:]
    out += header + name.encode() + b'\0'
    pad(out)
    out += data
    pad(out)
    if name == 'TRAILER!!!':
        break

parts[1] = gzip.compress(bytes(out), 9, mtime=0)
head = bytearray(d[:page])
head[16:20] = struct.pack('<I', len(parts[1]))
head[44:48] = struct.pack('<I', STOCK_OSV)
sha = hashlib.sha1()
for p in parts:
    sha.update(p)
    sha.update(struct.pack('<I', len(p)))
head[576:608] = sha.digest().ljust(32, b'\0')
new = bytes(head) + b''.join(p + b'\0' * (up(len(p)) - len(p)) for p in parts)
open(img, 'wb').write(new)
print('tinanggal:', *removed, sep='\n  ')
print('laki:', len(new), 'limit:', 33554432 - 69632, 'palugit:', 33554432 - 69632 - len(new))
