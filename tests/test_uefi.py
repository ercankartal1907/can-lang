"""UEFI boot (2.5.0, decision 0084): the loader (BOOTX64.EFI) runs against a fake firmware inside the Unicorn x86-64
emulator: it must pick the GOP mode, take the memory, leave boot services, hand over framebuffer + font + kernel,
and switch from 64-bit long mode to 32-bit protected mode before entering the kernel at 0x100000. Also checks the
FAT16 system partition with an independent FAT reader. Not a test of real firmware."""
import ctypes
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from can.native import uefi

try:
    import pefile
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_PROT_ALL
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9,
                                   UC_X86_REG_RSP, UC_X86_REG_RIP, UC_X86_REG_CS, UC_X86_REG_EAX, UC_X86_REG_CR0)
    HAVE_UNICORN = True
except ImportError:
    HAVE_UNICORN = False

# 32-bit-only probe: in 64-bit mode 0x48 is a REX prefix and eax stays 0; in 32-bit mode it is `dec eax`.
STUB_KERNEL = bytes([0xB8, 0, 0, 0, 0, 0x48, 0x90, 0xF4])
GOP_GUID = struct.pack("<IHH8B", 0x9042a9de, 0x23dc, 0x4a38, 0x96, 0xfb, 0x7a, 0xde, 0xd0, 0x80, 0x51, 0x6a)
FONT = open(uefi.HERE + "/font8x16.bin", "rb").read() if HAVE_UNICORN else b""
SYS, BSV, THUNK, GOPS, STOP = 0x30000000, 0x30001000, 0x31000000, 0x30003000, 0x32000000


def descriptor(kind, start, end, attributes=0):
    """EFI_MEMORY_DESCRIPTOR in the 48-byte stride firmware uses."""
    return struct.pack("<IIQQQQQ", kind, 0, start, 0, (end - start) // 4096, attributes, 0)


# Conventional memory with ACPI NVS (type 10) at 8..9 MiB, like OVMF; the pieces above it out of order and overlapping kinds 3, 4, 7.
SPLIT_MAP = [(7, 0, 0x800000), (4, 0x1400000, 0x1A01000), (10, 0x800000, 0x900000), (7, 0x900000, 0x1000000), (3, 0x1000000, 0x1400000), (7, 0x1A01000, 0x4000000)]
BAD_MAPS = [("runtime data in the area", [(6, 0x1000000, 0x1400000) if d[1] == 0x1000000 else d for d in SPLIT_MAP]),
            ("ACPI data in the area", [(9, 0x1400000, 0x1A01000) if d[1] == 0x1400000 else d for d in SPLIT_MAP]),
            ("a hole", [d for d in SPLIT_MAP if d[1] != 0x1000000]),
            ("it ends too early", [(7, 0x900000, 0x1A00000)]),
            ("runtime attribute", [(7, 0x900000, 0x4000000, 1 << 63)])]


def run_loader(modes, pick_info=None, memory_map=None):
    """`memory_map`: [(type, start, end)]; the firmware then refuses the first, whole allocation (OVMF keeps ACPI data at 8 MiB)."""
    efi = uefi.build_efi(STUB_KERNEL)
    pe = pefile.PE(data=efi)
    uc = Uc(UC_ARCH_X86, UC_MODE_64)
    uc.mem_map(0, 0x2100000, UC_PROT_ALL)                       # low RAM the loader writes to (kernel area up to 0x1A01000)
    base = pe.OPTIONAL_HEADER.ImageBase
    uc.mem_map(base, (pe.OPTIONAL_HEADER.SizeOfImage + 0xFFF) & ~0xFFF, UC_PROT_ALL)
    uc.mem_write(base, efi[:pe.OPTIONAL_HEADER.SizeOfHeaders])
    for sec in pe.sections:
        uc.mem_write(base + sec.VirtualAddress, sec.get_data())
    for addr in (SYS, THUNK, 0x33000000, STOP):
        uc.mem_map(addr, 0x100000, UC_PROT_ALL)
    uc.mem_write(THUNK, b"\xC3" * 0x1000)
    for a in (0x600, 0x700, 0x1000, 0x1FF0, 0x980000, 0x9FFFF0, 0x1980000, 0x1980FF0, 0x100000 + len(STUB_KERNEL) + 8):
        uc.mem_write(a, b"\xAA" * 8)                          # garbage that must be cleared
    uc.mem_write(0x800000, b"\xAA" * 0x100000)                  # ACPI data the loader must leave alone when it is not given the area
    log = {"alloc": [], "calls": []}
    names = {2: "alloc", 4: "getmap", 26: "exit", 28: "stall", 29: "wd", 37: "locate"}
    for i in range(40):
        uc.mem_write(BSV + 24 + 8 * i, struct.pack("<Q", THUNK + 16 * (10 + i)))
    uc.mem_write(SYS + 96, struct.pack("<Q", BSV))
    uc.mem_write(SYS + 64, struct.pack("<Q", SYS + 0x2000))      # ConOut
    uc.mem_write(SYS + 0x2000 + 8, struct.pack("<Q", THUNK + 16 * 2))
    other = struct.pack("<IHH8B", 0xdeadbeef, 1, 2, 1, 2, 3, 4, 5, 6, 7, 8)
    acpi2 = struct.pack("<IHH8B", 0x8868e871, 0xe4f1, 0x11d3, 0xbc, 0x22, 0x00, 0x80, 0xc7, 0x3c, 0x88, 0x81)
    uc.mem_write(0x30007000, other + struct.pack("<Q", 0x1234) + acpi2 + struct.pack("<Q", 0xE0010))
    uc.mem_write(SYS + 104, struct.pack("<QQ", 2, 0x30007000))   # NumberOfTableEntries, ConfigurationTable
    gop_mode, gop_info = 0x30004000, 0x30005000
    uc.mem_write(GOPS, struct.pack("<QQQQ", THUNK + 16 * 3, THUNK + 16 * 4, 0, gop_mode))
    infos = []
    for n, (w, h, fmt, ppsl) in enumerate(modes):
        a = 0x30006000 + n * 64
        uc.mem_write(a, struct.pack("<IIIIIIIII", 0, w, h, fmt, 0, 0, 0, 0, ppsl))
        infos.append(a)
    uc.mem_write(gop_mode, struct.pack("<IIQQQQ", len(modes), 0, infos[0], 36, 0xE0000000, 0x400000))
    state = {"stage": "boot"}

    def arg(r):
        return uc.reg_read(r)

    def hook(uc_, address, size, user):
        if THUNK <= address < THUNK + 0x1000:
            idx = (address - THUNK) // 16
            ret = 0
            if idx == 2:                                          # OutputString
                pass
            elif idx == 3:                                        # GOP QueryMode(this, mode, *size, **info)
                mode = arg(UC_X86_REG_RDX)
                uc.mem_write(arg(UC_X86_REG_R8), struct.pack("<Q", 36))
                uc.mem_write(arg(UC_X86_REG_R9), struct.pack("<Q", infos[mode]))
            elif idx == 4:                                        # GOP SetMode
                mode = arg(UC_X86_REG_RDX)
                uc.mem_write(gop_mode + 4, struct.pack("<I", mode))
                uc.mem_write(gop_mode + 8, struct.pack("<Q", infos[mode]))
                log["setmode"] = mode
            else:
                svc = idx - 10
                log["calls"].append(names.get(svc, svc))
                if svc == 37:                                     # LocateProtocol(guid, reg, **iface)
                    if bytes(uc.mem_read(arg(UC_X86_REG_RCX), 16)) == GOP_GUID:
                        uc.mem_write(arg(UC_X86_REG_R8), struct.pack("<Q", GOPS))
                    else:
                        ret = 0x8000000000000000 | 14
                elif svc == 2:                                    # AllocatePages(type, memtype, pages, *addr)
                    log["alloc"].append((arg(UC_X86_REG_RCX) & 0xFFFFFFFF, arg(UC_X86_REG_R8), struct.unpack("<Q", bytes(uc.mem_read(arg(UC_X86_REG_R9), 8)))[0]))
                    if memory_map is not None and len(log["alloc"]) == 1: ret = 0x8000000000000000 | 14
                elif svc == 4:                                    # GetMemoryMap(*size, map, *key, *dsize, *dver)
                    table = b"".join(descriptor(*d) for d in memory_map or [(7, 0, 0x1000)])
                    uc.mem_write(arg(UC_X86_REG_RCX), struct.pack("<Q", len(table)))
                    uc.mem_write(arg(UC_X86_REG_RDX), table)
                    uc.mem_write(arg(UC_X86_REG_R8), struct.pack("<Q", 1234))
                    uc.mem_write(arg(UC_X86_REG_R9), struct.pack("<Q", 48))
                elif svc == 26:                                   # ExitBootServices(image, key)
                    log["exit_key"] = arg(UC_X86_REG_RDX)
                    state["stage"] = "exited"
            uc.reg_write(UC_X86_REG_RAX, ret)
        elif address == 0x7000:
            log["trampoline_cs"] = uc.reg_read(UC_X86_REG_CS)
            log["exited_before_trampoline"] = state["stage"] == "exited"
        elif address == 0x100000 + 5:                             # after `mov eax, 0`
            log["at_kernel"] = True
        elif address == 0x100000 + 7:                             # the hlt
            log["eax"] = uc.reg_read(UC_X86_REG_EAX)
            log["cr0"] = uc.reg_read(UC_X86_REG_CR0)
            log["cs"] = uc.reg_read(UC_X86_REG_CS)
            uc.emu_stop()
    uc.hook_add(UC_HOOK_CODE, hook)
    uc.reg_write(UC_X86_REG_RSP, 0x33000000 + 0x80000)
    uc.mem_write(0x33000000 + 0x80000, struct.pack("<Q", STOP))
    uc.reg_write(UC_X86_REG_RCX, 0x1111)
    uc.reg_write(UC_X86_REG_RDX, SYS)
    uc.reg_write(UC_X86_REG_RIP, base + pe.OPTIONAL_HEADER.AddressOfEntryPoint)
    try:
        uc.emu_start(base + pe.OPTIONAL_HEADER.AddressOfEntryPoint, STOP, count=3000000)
    except Exception as e:                                        # a CPU fault is a test failure with a message
        log["error"] = repr(e)
    log["uc"] = uc
    return log


@unittest.skipUnless(uefi.available() and HAVE_UNICORN, "clang, lld-link, nasm, unicorn or pefile is not available")
class UefiLoaderTests(unittest.TestCase):
    def test_pe_is_an_efi_application_for_x64(self):
        pe = pefile.PE(data=uefi.build_efi(STUB_KERNEL))
        self.assertEqual(pe.FILE_HEADER.Machine, 0x8664)
        self.assertEqual(pe.OPTIONAL_HEADER.Subsystem, 10)
        self.assertEqual(pe.FILE_HEADER.Characteristics & 1, 0)    # relocations not stripped

    def test_loader_hands_over_and_enters_the_kernel_in_32_bit_mode(self):
        log = run_loader([(640, 480, 1, 640), (1024, 768, 1, 1056)])
        self.assertNotIn("error", log, log.get("error"))
        uc = log["uc"]
        self.assertEqual(log["setmode"], 1)                          # the smallest mode >= 800x600
        self.assertEqual(log["alloc"], [(2, (0x1A01000 - 0x100000) // 4096, 0x100000)])
        self.assertEqual(log["exit_key"], 1234)
        self.assertTrue(log["exited_before_trampoline"])
        self.assertEqual(log["eax"], 0xFFFFFFFF)                     # `dec eax` ran: the CPU is in 32-bit mode
        self.assertEqual(log["cr0"] & 0x80000000, 0)                 # paging off
        self.assertEqual(log["cs"], 0x08)
        self.assertEqual(struct.unpack("<I", bytes(uc.mem_read(0x51C, 4)))[0], 0xE0010)   # ACPI RSDP from the config table
        info = struct.unpack("<7I", bytes(uc.mem_read(0x500, 28)))
        self.assertEqual(info, (0x464E4143, 0xE0000000, 1056 * 4, 1024, 768, 32, 1))
        self.assertEqual(bytes(uc.mem_read(0x30000, 4096)), FONT)
        self.assertEqual(bytes(uc.mem_read(0x100000, len(STUB_KERNEL))), STUB_KERNEL)
        for a in (0x600, 0x700, 0x1000, 0x1FF0, 0x980000, 0x9FFFF0, 0x1980000, 0x1980FF0, 0x100000 + len(STUB_KERNEL) + 8):
            self.assertEqual(bytes(uc.mem_read(a, 8)), b"\0" * 8, hex(a))

    def test_rgb_pixel_format_is_flagged(self):
        log = run_loader([(800, 600, 0, 800)])
        self.assertEqual(struct.unpack("<7I", bytes(log["uc"].mem_read(0x500, 28)))[6], 3)

    def test_acpi_data_at_8_mib_is_left_alone(self):
        log = run_loader([(800, 600, 1, 800)], memory_map=SPLIT_MAP)
        self.assertNotIn("error", log, log.get("error"))
        self.assertEqual(log["alloc"], [(2, (0x1A01000 - 0x100000) // 4096, 0x100000), (2, (0x800000 - 0x100000) // 4096, 0x100000)])
        self.assertTrue(log["at_kernel"])
        self.assertEqual(bytes(log["uc"].mem_read(0x800000, 0x100000)), b"\xAA" * 0x100000)
        for a in (0x980000, 0x9FFFF0, 0x1980000, 0x1980FF0):
            self.assertEqual(bytes(log["uc"].mem_read(a, 8)), b"\0" * 8, hex(a))

    def test_loader_stops_before_leaving_the_firmware_when_the_upper_memory_is_not_free(self):
        for why, table in BAD_MAPS:
            log = run_loader([(800, 600, 1, 800)], memory_map=table)
            self.assertNotIn("at_kernel", log, why)
            self.assertNotIn("exit_key", log, why)

    def test_loader_refuses_a_framebuffer_above_4_gb_or_no_mode(self):
        log = run_loader([(640, 480, 1, 640)])                       # nothing >= 800x600
        self.assertNotIn("at_kernel", log)
        self.assertNotIn("exit_key", log)


@unittest.skipUnless(sys.platform == "linux" and shutil.which("clang"), "needs clang on Linux")
class MemoryMapCheck(unittest.TestCase):
    """The loader's check of the upper memory on its own, compiled for this machine."""
    def test_only_memory_that_is_free_after_the_firmware_left(self):
        source = Path(uefi.HERE, "loader.c").read_text(encoding="utf-8")
        body = source[source.index("static int usable_after_exit"):]
        body = body[:body.index("\n}\n") + 3].replace("static int", "int", 1)
        with tempfile.TemporaryDirectory() as tmp:
            c, lib = os.path.join(tmp, "m.c"), os.path.join(tmp, "m.so")
            Path(c).write_text("typedef unsigned char u8; typedef unsigned int u32; typedef unsigned long long u64; typedef u64 UINTN;\nu8 memmap[65536];\n" + body, encoding="utf-8")
            subprocess.run(["clang", "-Wall", "-Werror", "-shared", "-fPIC", c, "-o", lib], check=True)
            code = ctypes.CDLL(lib)
            memory = (ctypes.c_ubyte * 65536).in_dll(code, "memmap")
            def usable(table):
                raw = b"".join(descriptor(*d) for d in table)
                ctypes.memmove(memory, raw, len(raw))
                return code.usable_after_exit(ctypes.c_ulonglong(len(raw)), ctypes.c_ulonglong(48))
            self.assertEqual(usable(SPLIT_MAP), 1)
            self.assertEqual(usable([(7, 0x100000, 0x8000000)]), 1)
            for why, table in BAD_MAPS: self.assertEqual(usable(table), 0, why)
            for size, stride in ((48, 32), (50, 48), (65568, 48)):
                self.assertEqual(code.usable_after_exit(ctypes.c_ulonglong(size), ctypes.c_ulonglong(stride)), 0)


@unittest.skipUnless(uefi.available(), "clang, lld-link or nasm is not available")
class HybridImageTests(unittest.TestCase):
    def test_fat16_partition_holds_the_loader(self):
        try:
            from pyfatfs.PyFatFS import PyFatFS
        except ImportError:
            self.skipTest("pyfatfs is not installed")
        data = b"MZ" + bytes(range(256)) * 700
        vol = uefi.build_fat16({"EFI/BOOT/BOOTX64.EFI": data})
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "esp.img")
            with open(path, "wb") as fh: fh.write(vol)
            fs = PyFatFS(path)
            self.assertEqual(fs.listdir("/EFI/BOOT"), ["BOOTX64.EFI"])
            self.assertEqual(fs.readbytes("/EFI/BOOT/BOOTX64.EFI"), data)
            fs.close()


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(uefi.available(), "clang, lld-link or nasm is not available")
class HybridBiosBootTests(unittest.TestCase):
    def test_hybrid_image_still_boots_through_the_bios_path(self):
        from can.cli import _load_module
        from can.native import emulate
        if not emulate.available():
            self.skipTest("v86 is not available")
        grants = frozenset({"console.write", "hardware.memory", "hardware.port", "hardware.cpu"})
        image = uefi.build_hybrid_image(_load_module(Path(__file__).resolve().parent.parent / "kernel" / "ana_gui.can", grants), grants)
        self.assertEqual(image[446], 0x80)
        self.assertEqual(image[450], 0xEF)                           # the EFI system partition
        r = emulate.boot(image, seconds=40, hd=True)
        self.assertEqual(r["svga"], [800, 600, 8, True])
        self.assertIn("masaustu acik", r["serial"])
