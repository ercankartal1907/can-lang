"""UEFI boot (2.5.0, decision 0084): a 64-bit BOOTX64.EFI that carries the 32-bit kernel, and a hybrid disk image
(MBR with the BIOS loader of 2.4.0 + an EFI system partition holding \\EFI\\BOOT\\BOOTX64.EFI)."""
from __future__ import annotations

import os
import shutil
import struct
import subprocess
import tempfile

from .x86 import X86Error

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uefi")
ESP_LBA = 4096
ESP_SECTORS = 16384                     # 8 MB, FAT16 with 2 sectors per cluster = 8000+ clusters (firmware needs >= 4085 for FAT16)


def available() -> bool:
    return all(shutil.which(t) for t in ("clang", "nasm")) and bool(shutil.which("lld-link") or shutil.which("ld.lld"))


def build_efi(kernel: bytes) -> bytes:
    """BOOTX64.EFI (PE32+) with the kernel, the ROM font and the mode-switch trampoline inside."""
    with tempfile.TemporaryDirectory() as tmp:
        kfile, tbin = os.path.join(tmp, "kernel.bin"), os.path.join(tmp, "tramp.bin")
        with open(kfile, "wb") as fh: fh.write(kernel)
        proc = subprocess.run(["nasm", "-f", "bin", os.path.join(HERE, "tramp.asm"), "-o", tbin], capture_output=True, text=True)
        if proc.returncode != 0:
            raise X86Error(f"nasm hatası (UEFI geçişi): {proc.stderr.strip()}")
        obj, out = os.path.join(tmp, "loader.obj"), os.path.join(tmp, "BOOTX64.EFI")
        cc = ["clang", "-target", "x86_64-unknown-windows", "-ffreestanding", "-fshort-wchar", "-mno-red-zone", "-fno-stack-protector",
              "-fno-builtin", "-mno-sse", "-mno-mmx", "-O2", "-c", os.path.join(HERE, "loader.c"), "-o", obj,
              f'-DKERNEL_FILE="{kfile}"', f'-DFONT_FILE="{os.path.join(HERE, "font8x16.bin")}"', f'-DTRAMP_FILE="{tbin}"']
        cc = [s.replace("\\", "/") if s.startswith("-D") else s for s in cc]
        proc = subprocess.run(cc, capture_output=True, text=True)
        if proc.returncode != 0:
            raise X86Error(f"clang hatası: {proc.stderr.strip()}")
        linker = ["lld-link"] if shutil.which("lld-link") else [shutil.which("ld.lld") or "ld.lld", "-flavor", "link"]
        proc = subprocess.run(linker + ["/subsystem:efi_application", "/entry:efi_main", "/nodefaultlib", "/dynamicbase", "/highentropyva:no",
                               "/filealign:512", "/timestamp:0", f"/out:{out}", obj], capture_output=True, text=True)
        if proc.returncode != 0:
            raise X86Error(f"lld-link hatası: {proc.stderr.strip()}")
        with open(out, "rb") as fh: return fh.read()


def _dirent(name: bytes, attr: int, cluster: int, size: int) -> bytes:
    return name + struct.pack("<BBBHHHHHHHI", attr, 0, 0, 0, 0x5821, 0x5821, 0, 0x5821, 0x5821, cluster, size)


def build_fat16(files: dict[str, bytes], sectors: int = ESP_SECTORS, hidden: int = ESP_LBA) -> bytes:
    """A FAT16 volume holding `files` ({"EFI/BOOT/BOOTX64.EFI": data}); directories are created as needed."""
    spc, reserved, nfat, root_entries = 2, 4, 2, 512
    root_sectors = root_entries * 32 // 512
    fat_sectors = 1
    while True:
        data_sectors = sectors - reserved - nfat * fat_sectors - root_sectors
        clusters = data_sectors // spc
        need = -(-(clusters + 2) * 2 // 512)
        if need <= fat_sectors: break
        fat_sectors = need
    if not 4085 <= clusters < 65525:
        raise X86Error(f"FAT16 için küme sayısı uygun değil: {clusters}")
    fat = bytearray((clusters + 2) * 2 + 1024)
    fat[0:4] = b"\xF8\xFF\xFF\xFF"
    data = bytearray()
    cluster_bytes = spc * 512
    next_cluster = [2]

    def alloc(payload: bytes) -> int:
        n = max(1, -(-len(payload) // cluster_bytes))
        first = next_cluster[0]
        for i in range(n):
            c = first + i
            struct.pack_into("<H", fat, c * 2, c + 1 if i < n - 1 else 0xFFFF)
        data.extend(payload.ljust(n * cluster_bytes, b"\0"))
        next_cluster[0] += n
        return first

    def short(name: str) -> bytes:
        base, _, ext = name.upper().partition(".")
        return base.ljust(8)[:8].encode() + ext.ljust(3)[:3].encode()

    tree: dict = {}
    for path, content in files.items():
        node = tree
        parts = path.split("/")
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = content

    def write_dir(node: dict, parent_cluster: int, own_cluster_hint: bool) -> bytes:
        entries = []
        for name, value in node.items():
            if isinstance(value, dict):
                cl = write_dir_alloc(value)
                entries.append(_dirent(short(name), 0x10, cl, 0))
            else:
                cl = alloc(value)
                entries.append(_dirent(short(name), 0x20, cl, len(value)))
        return b"".join(entries)

    def write_dir_alloc(node: dict) -> int:
        # reserve the directory's own cluster first so "." and ".." can name it
        own = next_cluster[0]
        placeholder = bytes(cluster_bytes)
        alloc(placeholder)
        parent_ref = 0
        body = _dirent(b".          ", 0x10, own, 0) + _dirent(b"..         ", 0x10, parent_ref, 0) + write_dir(node, own, True)
        if len(body) > cluster_bytes:
            raise X86Error("dizin bir kümeye sığmıyor")
        start = (own - 2) * cluster_bytes
        data[start:start + cluster_bytes] = body.ljust(cluster_bytes, b"\0")
        return own

    root = write_dir(tree, 0, False)
    if len(root) > root_entries * 32:
        raise X86Error("kök dizin dolu")
    boot = bytearray(512)
    boot[0:3] = b"\xEB\x3C\x90"
    boot[3:11] = b"CAN OS  "
    struct.pack_into("<HBHBHHBHHHII", boot, 11, 512, spc, reserved, nfat, root_entries, sectors if sectors < 65536 else 0, 0xF8, fat_sectors, 32, 64, hidden, 0 if sectors < 65536 else sectors)
    struct.pack_into("<BBBI11s8s", boot, 36, 0x80, 0, 0x29, 0xCA210000, b"CAN OS ESP ", b"FAT16   ")
    boot[510:512] = b"\x55\xAA"
    fat_bytes = bytes(fat[:fat_sectors * 512]).ljust(fat_sectors * 512, b"\0")
    vol = bytes(boot) + bytes(reserved * 512 - 512) + fat_bytes * nfat + root.ljust(root_sectors * 512, b"\0") + bytes(data)
    if len(vol) > sectors * 512:
        raise X86Error("FAT16 birimi dolu")
    return vol.ljust(sectors * 512, b"\0")


def build_hybrid_image(module, grants) -> bytes:
    """One raw disk image for USB sticks: BIOS/CSM PCs boot the MBR code (kernel at LBA 64), UEFI PCs boot the EFI
    system partition (type 0xEF, from LBA 4096) that holds \\EFI\\BOOT\\BOOTX64.EFI."""
    from .bare import build_hdd_image, build_kernel
    kernel = build_kernel(module, grants)
    esp = build_fat16({"EFI/BOOT/BOOTX64.EFI": build_efi(kernel)})
    part = bytes([0x80, 0xFE, 0xFF, 0xFF, 0xEF, 0xFE, 0xFF, 0xFF]) + ESP_LBA.to_bytes(4, "little") + ESP_SECTORS.to_bytes(4, "little") + b"\0" * 48
    image = bytearray(build_hdd_image(module, grants, kernel=kernel, partitions=part))
    image = image.ljust(ESP_LBA * 512, b"\0")
    return bytes(image) + esp
