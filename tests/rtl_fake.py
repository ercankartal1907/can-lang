"""Fake Realtek RTL8169/8168 for Unicorn, written from the r8169 programming model (C+ mode descriptors, 16 bytes)."""
import struct
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_INSN, UC_PROT_ALL
from unicorn.x86_const import UC_X86_INS_IN, UC_X86_INS_OUT

BAR = 0xFEBB0000
MAC = bytes([0x00, 0xE0, 0x4C, 0x68, 0x16, 0x99])


class FakeRtl:
    def __init__(self):
        self.uc = Uc(UC_ARCH_X86, UC_MODE_32)
        self.uc.mem_map(0, 0x2100000, UC_PROT_ALL)
        self.uc.mmio_map(BAR, 0x1000, self._rd, None, self._wr, None)
        self.serial = bytearray()
        self.cf8 = 0
        self.pci_cmd = 0
        self.regs = bytearray(256)
        self.reset = False
        self.sent = []
        self.errors = []
        self.rx_queue = []
        self.txi = self.rxi = 0
        self.uc.hook_add(UC_HOOK_INSN, self._in, None, 1, 0, UC_X86_INS_IN)
        self.uc.hook_add(UC_HOOK_INSN, self._out, None, 1, 0, UC_X86_INS_OUT)
        self.regs[0:6] = MAC

    def r32(self, a): return struct.unpack("<I", bytes(self.uc.mem_read(a, 4)))[0]
    def w32(self, a, v): self.uc.mem_write(a, struct.pack("<I", v & 0xFFFFFFFF))
    def reg32(self, o): return struct.unpack("<I", bytes(self.regs[o:o + 4]))[0]

    def _slot(self): return (self.cf8 >> 16) & 255 == 0 and (self.cf8 >> 11) & 31 == 8 and (self.cf8 >> 8) & 7 == 0

    def _in(self, uc, port, size, user):
        if port == 0x3FD: return 0x20
        if port == 0xCF8: return self.cf8
        if port == 0xCFC:
            if not (self.cf8 >> 31) or not self._slot(): return 0xFFFFFFFF
            return {0: 0x816810EC, 4: self.pci_cmd, 8: 0x02000002, 12: 0, 0x10: 0x0000E001, 0x18: BAR}.get(self.cf8 & 0xFC, 0)
        return 0xFF if size == 1 else 0xFFFF if size == 2 else 0xFFFFFFFF

    def _out(self, uc, port, size, v, user):
        if port == 0x3F8: self.serial.append(v & 255)
        elif port == 0xCF8: self.cf8 = v & 0xFFFFFFFF
        elif port == 0xCFC and (self.cf8 >> 31) and self._slot() and (self.cf8 & 0xFC) == 4: self.pci_cmd = v & 0xFFFF

    def _rd(self, uc, off, size, user):
        if not self.pci_cmd & 2: self.errors.append("MMIO before memory space enable")
        return int.from_bytes(self.regs[off:off + size], "little")

    def _wr(self, uc, off, size, v, user):
        if not self.pci_cmd & 2: self.errors.append("MMIO before memory space enable")
        if off == 0x37:
            if v & 0x10: v &= ~0x10; self.reset = True
            if v & 0x0C and self.regs[0x50] & 0xC0 != 0 and (self.regs[0x50] & 0xC0) == 0xC0:
                pass
        self.regs[off:off + size] = (v & ((1 << (size * 8)) - 1)).to_bytes(size, "little")
        if off == 0x38 and v & 0x40: self._transmit()
        if off == 0x37: self._deliver()

    def _transmit(self):
        if not self.regs[0x37] & 4: self.errors.append("TX with CR.TE clear"); return
        base = self.reg32(0x20)
        if not base: self.errors.append("TNPDS not set"); return
        while True:
            d = base + self.txi * 16
            o = self.r32(d)
            if not o & 0x80000000: break
            if (o & 0x30000000) != 0x30000000: self.errors.append(f"TX opts1 {o:#x} lacks FS|LS")
            if self.txi == 7 and not o & 0x40000000: self.errors.append("last TX descriptor lacks EOR")
            self.sent.append(bytes(self.uc.mem_read(self.r32(d + 8), o & 0xFFFF)))
            self.w32(d, o & 0x4FFFFFFF & ~0x80000000)
            self.txi = (self.txi + 1) % 8

    def inject(self, frame):
        self.rx_queue.append(frame)
        self._deliver()

    def _deliver(self):
        if not self.regs[0x37] & 8 or not self.reg32(0xE4): return
        base = self.reg32(0xE4)
        while self.rx_queue:
            d = base + self.rxi * 16
            o = self.r32(d)
            if not o & 0x80000000: break
            frame = self.rx_queue.pop(0)
            self.uc.mem_write(self.r32(d + 8), frame + b"\x00\x00\x00\x00")
            self.w32(d, (o & 0x40000000) | 0x30000000 | (len(frame) + 4))
            self.rxi = (self.rxi + 1) % 8

    def run(self, kernel, count=40000000):
        self.uc.mem_write(0x100000, kernel)
        self.uc.emu_start(0x100000, 0xFFFFFFFF, count=count)
