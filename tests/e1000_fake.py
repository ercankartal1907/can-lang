"""Fake Intel e1000 (82540EM) with legacy descriptor rings for Unicorn, written from the 8254x software developer's manual."""
import struct
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_INSN, UC_PROT_ALL
from unicorn.x86_const import UC_X86_INS_IN, UC_X86_INS_OUT

BAR = 0xFEBC0000
MAC = bytes([0x52, 0x54, 0x00, 0x12, 0x34, 0x56])


class FakeE1000:
    def __init__(self):
        self.uc = Uc(UC_ARCH_X86, UC_MODE_32)
        self.uc.mem_map(0, 0x2100000, UC_PROT_ALL)
        self.uc.mmio_map(BAR, 0x20000, self._rd, None, self._wr, None)
        self.serial = bytearray()
        self.cf8 = 0
        self.pci_cmd = 0
        self.regs = {}
        self.reset_done = False
        self.sent = []
        self.errors = []
        self.rx_queue = []
        self.uc.hook_add(UC_HOOK_INSN, self._in, None, 1, 0, UC_X86_INS_IN)
        self.uc.hook_add(UC_HOOK_INSN, self._out, None, 1, 0, UC_X86_INS_OUT)

    def r32(self, a): return struct.unpack("<I", bytes(self.uc.mem_read(a, 4)))[0]

    def _slot(self): return (self.cf8 >> 16) & 255 == 0 and (self.cf8 >> 11) & 31 == 6 and (self.cf8 >> 8) & 7 == 0

    def _in(self, uc, port, size, user):
        if port == 0x3FD: return 0x20
        if port == 0xCF8: return self.cf8
        if port == 0xCFC:
            if not (self.cf8 >> 31) or not self._slot(): return 0xFFFFFFFF
            return {0: 0x100E8086, 4: self.pci_cmd, 8: 0x02000003, 12: 0, 0x10: BAR}.get(self.cf8 & 0xFC, 0)
        return 0xFF if size == 1 else 0xFFFF if size == 2 else 0xFFFFFFFF

    def _out(self, uc, port, size, v, user):
        if port == 0x3F8: self.serial.append(v & 255)
        elif port == 0xCF8: self.cf8 = v & 0xFFFFFFFF
        elif port == 0xCFC and (self.cf8 >> 31) and self._slot() and (self.cf8 & 0xFC) == 4: self.pci_cmd = v & 0xFFFF

    def _rd(self, uc, off, size, user):
        if not self.pci_cmd & 2: self.errors.append("MMIO before memory space enable")
        if off == 0x8: return 0x80080783
        if off == 0x5400: return int.from_bytes(MAC[:4], "little")
        if off == 0x5404: return int.from_bytes(MAC[4:], "little") | 1 << 31
        return self.regs.get(off, 0)

    def _wr(self, uc, off, size, v, user):
        if not self.pci_cmd & 2: self.errors.append("MMIO before memory space enable")
        if off == 0:
            if v & (1 << 26):
                self.regs.clear(); self.reset_done = True
                v &= ~(1 << 26)
        elif off == 0x3818: self.regs[off] = v; self._transmit(); return
        elif off == 0x2818: self.regs[off] = v; self._deliver(); return
        self.regs[off] = v

    def _transmit(self):
        base, n = self.regs[0x3800], self.regs[0x3808] // 16
        head, tail = self.regs.get(0x3810, 0), self.regs[0x3818]
        if head != tail and not self.regs.get(0x400, 0) & 2: self.errors.append("TX with TCTL.EN clear"); return
        while head != tail:
            d = base + head * 16
            addr, length, cmd = self.r32(d), self.r32(d + 8) & 0xFFFF, (self.r32(d + 8) >> 24) & 255
            if not cmd & 1 or not cmd & 2: self.errors.append(f"TX cmd {cmd:#x} lacks EOP/IFCS")
            if not cmd & 8: self.errors.append("TX cmd lacks RS")
            self.sent.append(bytes(self.uc.mem_read(addr, length)))
            self.uc.mem_write(d + 12, b"\x01")                      # status DD
            head = (head + 1) % n
        self.regs[0x3810] = head

    def inject(self, frame):
        self.rx_queue.append(frame)
        self._deliver()

    def _deliver(self):
        if not self.regs.get(0x100, 0) & 2 or 0x2800 not in self.regs: return
        base, n = self.regs[0x2800], self.regs[0x2808] // 16
        head, tail = self.regs.get(0x2810, 0), self.regs.get(0x2818, 0)
        while self.rx_queue and head != tail:
            d = base + head * 16
            addr = self.r32(d)
            frame = self.rx_queue.pop(0)
            self.uc.mem_write(addr, frame)
            self.uc.mem_write(d + 8, struct.pack("<HH", len(frame), 0))
            self.uc.mem_write(d + 12, b"\x03\x00\x00\x00")           # DD | EOP
            head = (head + 1) % n
        self.regs[0x2810] = head

    def run(self, kernel, count=40000000):
        self.uc.mem_write(0x100000, kernel)
        self.uc.emu_start(0x100000, 0xFFFFFFFF, count=count)
