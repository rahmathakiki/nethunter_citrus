#!/usr/bin/env python3
"""Pack Android boot.img (header v2) and DTBO image (header v0). Pure python3."""
import argparse, struct, sys
from pathlib import Path

PAGE = 4096

def pad(n, page=PAGE):
    return (n + page - 1) // page * page

def pack_boot(kernel, out, *, ramdisk=None, base, kernel_off, ramdisk_off, second_off,
              tags_off, cmdline=None, os_version=503316883, name=b'', dtb=None, dtb_addr=0,
              header_version=2, template=None):
    k = Path(kernel).read_bytes()
    t = Path(template).read_bytes() if template else None
    if ramdisk:
        r = Path(ramdisk).read_bytes()
    else:
        ro = pad(struct.unpack_from('<I', t, 8)[0]) + PAGE   # ramdisk follows kernel
        r = t[ro:ro + struct.unpack_from('<I', t, 16)[0]]
    if not cmdline:
        cmdline = t[64:576].split(b'\0')[0].decode()
    d = Path(dtb).read_bytes() if dtb else b''
    hdr = bytearray(PAGE)
    hdr[0:8] = b'ANDROID!'
    struct.pack_into('<I', hdr, 8, len(k))
    struct.pack_into('<I', hdr, 12, base + kernel_off)
    struct.pack_into('<I', hdr, 16, len(r))
    struct.pack_into('<I', hdr, 20, base + ramdisk_off)
    struct.pack_into('<I', hdr, 24, 0)
    struct.pack_into('<I', hdr, 28, base + second_off)
    struct.pack_into('<I', hdr, 32, base + tags_off)
    struct.pack_into('<I', hdr, 36, PAGE)
    struct.pack_into('<I', hdr, 40, header_version)
    struct.pack_into('<I', hdr, 44, os_version)
    hdr[48:64] = name[:16].ljust(16, b'\0')
    cl = cmdline.encode()[:511]
    hdr[64:64 + len(cl)] = cl
    struct.pack_into('<I', hdr, 1648, len(d))
    struct.pack_into('<Q', hdr, 1652, dtb_addr)
    struct.pack_into('<I', hdr, 1644, 1660)
    if t is not None:
        hdr[576:1660] = t[576:1660]   # id, extra cmdline, recovery dtbo, header_size, dtb_addr
        struct.pack_into('<I', hdr, 1648, len(d))
    body = bytearray(hdr)
    body += k.ljust(pad(len(k)), b'\0')
    body += r.ljust(pad(len(r)), b'\0')
    if d:
        body += d.ljust(pad(len(d)), b'\0')
    Path(out).write_bytes(bytes(body))
    return len(body)

def pack_dtbo(overlays, out, page=PAGE):
    entries = [Path(p).read_bytes() for p in overlays]
    if not entries:
        sys.exit('no overlays given')
    hdr_size, ent_size = 32, 32
    ent_off = hdr_size
    data_start = pad(hdr_size + ent_size * len(entries), page)
    table = bytearray()
    blobs = bytearray()
    cur = data_start
    for i, e in enumerate(entries):
        table += struct.pack('<IIIIIIII', len(e), cur, i, 0, 0, 0, 0, 0)
        padded = e.ljust(pad(len(e), page), b'\0')
        blobs += padded
        cur += len(padded)
    total = data_start + len(blobs)
    header = struct.pack('<IIIIIIII', 0xD7B7AB1E, total, hdr_size, ent_size,
                         len(entries), ent_off, page, 0)
    buf = bytearray(data_start)
    buf[0:hdr_size] = header
    buf[ent_off:ent_off + len(table)] = table
    buf += blobs
    Path(out).write_bytes(bytes(buf))
    return total

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('boot')
    b.add_argument('--kernel', required=True); b.add_argument('--ramdisk')
    b.add_argument('--out', required=True); b.add_argument('--dtb')
    b.add_argument('--cmdline')
    b.add_argument('--base', type=lambda x: int(x, 0), default=0)
    b.add_argument('--kernel-offset', type=lambda x: int(x, 0), default=0x8000)
    b.add_argument('--ramdisk-offset', type=lambda x: int(x, 0), default=0x1000000)
    b.add_argument('--second-offset', type=lambda x: int(x, 0), default=0xF00000)
    b.add_argument('--tags-offset', type=lambda x: int(x, 0), default=0x100)
    b.add_argument('--os-version', type=lambda x: int(x, 0), default=503316883)
    b.add_argument('--template')
    b.add_argument('--dtb-addr', type=lambda x: int(x, 0), default=0)
    d = sub.add_parser('dtbo')
    d.add_argument('--out', required=True); d.add_argument('overlays', nargs='+')
    a = ap.parse_args()
    if a.cmd == 'boot':
        n = pack_boot(a.kernel, a.out, ramdisk=a.ramdisk, base=a.base,
                      kernel_off=a.kernel_offset - a.base, ramdisk_off=a.ramdisk_offset - a.base,
                      second_off=a.second_offset - a.base, tags_off=a.tags_offset - a.base,
                      cmdline=a.cmdline, os_version=a.os_version, dtb=a.dtb,
                      dtb_addr=a.dtb_addr, template=a.template)
        print('boot.img', n, 'bytes')
    else:
        print('dtbo.img', pack_dtbo(a.overlays, a.out), 'bytes')
