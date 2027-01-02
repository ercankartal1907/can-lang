"""Fake AHCI (SATA) controller with one disk for Unicorn, written from the AHCI 1.3 specification. tests/test_ahci.py."""
import struct
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_INSN, UC_PROT_ALL
from unicorn.x86_const import UC_X86_INS_IN, UC_X86_INS_OUT, UC_X86_REG_EIP

BAR = 0xFEBF0000
PORT = 0x100 + 2 * 0x80


class FakeAhci:
    def __init__(self, sectors=2048):
        self.uc = Uc(UC_ARCH_X86, UC_MODE_32)
        self.uc.mem_map(0, 0x2100000, UC_PROT_ALL)
        self.uc.mmio_map(BAR, 0x2000, self._rd, None, self._wr, None)
        self.serial = bytearray()
        self.cf8 = 0
        self.pci_cmd = 0
        self.disk = bytearray(sectors * 512)
        self.disk[0:4] = b"CAN!"
        self.sectors = sectors
        self.ghc = 0
        self.p = {0x00: 0, 0x04: 0, 0x08: 0, 0x0C: 0, 0x10: 0, 0x14: 0, 0x18: 0, 0x30: 0}
        self.errors = []
        self.log = []
        self.uc.hook_add(UC_HOOK_INSN, self._in, None, 1, 0, UC_X86_INS_IN)
        self.uc.hook_add(UC_HOOK_INSN, self._out, None, 1, 0, UC_X86_INS_OUT)

    def r32(self, a): return struct.unpack("<I", bytes(self.uc.mem_read(a, 4)))[0]

    def _slot(self): return (self.cf8 >> 16) & 255 == 0 and (self.cf8 >> 11) & 31 == 5 and (self.cf8 >> 8) & 7 == 0

    def _in(self, uc, port, size, user):
        if port == 0x3FD: return 0x20
        if port == 0xCF8: return self.cf8
        if port == 0xCFC:
            if not (self.cf8 >> 31) or not self._slot(): return 0xFFFFFFFF
            reg = self.cf8 & 0xFC
            return {0: 0x29228086, 4: self.pci_cmd, 8: 0x01060102, 12: 0, 0x24: BAR}.get(reg, 0)
        return 0xFF if size == 1 else 0xFFFF if size == 2 else 0xFFFFFFFF

    def _out(self, uc, port, size, value, user):
        if port == 0x3F8: self.serial.append(value & 255)
        elif port == 0xCF8: self.cf8 = value & 0xFFFFFFFF
        elif port == 0xCFC and (self.cf8 >> 31) and self._slot() and (self.cf8 & 0xFC) == 4: self.pci_cmd = value & 0xFFFF

    def _rd(self, uc, off, size, user):
        if not self.pci_cmd & 2: self.errors.append("MMIO before memory space enable")
        if off == 0x00: return 0x40141F05
        if off == 0x04: return self.ghc
        if off == 0x0C: return 1 << 2
        if off == 0x10: return 0x10301
        if off >= 0x100 and (off - 0x100) // 0x80 != 2: return 0
        if off >= 0x100:
            r = off - PORT
            if r == 0x20: return 0x50
            if r == 0x24: return 0x101
            if r == 0x28: return 0x113
            if r == 0x38: return 0
            return self.p.get(r, 0)
        return 0

    def _wr(self, uc, off, size, v, user):
        if not self.pci_cmd & 2: self.errors.append("MMIO before memory space enable")
        if off == 0x04: self.ghc = v
        elif off >= 0x100 and (off - 0x100) // 0x80 == 2:
            r = off - PORT
            if r == 0x18:
                v = (v & ~0xC000) | (0x8000 if v & 1 else 0) | (0x4000 if v & 0x10 else 0)
                self.p[0x18] = v
            elif r == 0x10: self.p[0x10] &= ~v
            elif r == 0x38 and v & 1: self._run()
            elif r in (0, 4, 8, 0xC, 0x14, 0x30): self.p[r] = v

    def _run(self):
        if not self.ghc & 0x80000000: self.errors.append("command with AE clear")
        if self.p[0x18] & 0x11 != 0x11: self.errors.append("command without ST+FRE")
        clb = self.p[0]
        dw0, ctba = self.r32(clb), self.r32(clb + 8)
        cfl, prdtl, write = dw0 & 31, dw0 >> 16, bool(dw0 & 0x40)
        if cfl != 5: self.errors.append(f"CFL {cfl}")
        if prdtl != 1: self.errors.append(f"PRDTL {prdtl}")
        fis = bytes(self.uc.mem_read(ctba, 20))
        if fis[0] != 0x27 or not fis[1] & 0x80: self.errors.append("bad H2D FIS")
        cmd = fis[2]
        lba = fis[4] | fis[5] << 8 | fis[6] << 16 | fis[8] << 24
        dba, dbc = self.r32(ctba + 0x80), self.r32(ctba + 0x8C)
        self.log.append((cmd, lba))
        if cmd in (0x25, 0x35, 0xEC) and (dbc & 0x7FFFFFFF) != 511: self.errors.append(f"DBC {dbc:#x}")
        if cmd in (0x25, 0x35, 0xEC) and not dbc & 0x80000000: pass
        if cmd == 0x25:
            if write: self.errors.append("READ with W")
            self.uc.mem_write(dba, bytes(self.disk[lba * 512:lba * 512 + 512]))
        elif cmd == 0x35:
            if not write: self.errors.append("WRITE without W")
            self.disk[lba * 512:lba * 512 + 512] = bytes(self.uc.mem_read(dba, 512))
        elif cmd == 0xEC:
            ident = bytearray(512)
            ident[200:204] = struct.pack("<I", self.sectors)
            self.uc.mem_write(dba, bytes(ident))
        elif cmd == 0xEA: pass
        else:
            self.errors.append(f"unknown command {cmd:#x}")
            self.p[0x10] |= 0x40000000
        self.p[0x10] |= 1

    def run(self, kernel, count=300000000):
        self.uc.mem_write(0x100000, kernel)
        self.uc.emu_start(0x100000, 0xFFFFFFFF, count=count)
