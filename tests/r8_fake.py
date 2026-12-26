"""Fake Realtek RTL8139 for Unicorn, written from the RTL8139 programming guide (I/O ports, 4 TX slots, ring RX buffer with 4-byte headers)."""
import struct
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_INSN, UC_PROT_ALL
from unicorn.x86_const import UC_X86_INS_IN, UC_X86_INS_OUT

IO = 0xC000
MAC = bytes([0x52, 0x54, 0x00, 0x12, 0x34, 0x56])
RING = 8192


class FakeR8:
    def __init__(self):
        self.uc = Uc(UC_ARCH_X86, UC_MODE_32)
        self.uc.mem_map(0, 0x2100000, UC_PROT_ALL)
        self.serial = bytearray()
        self.cf8 = 0
        self.pci_cmd = 0
        self.regs = bytearray(256)
        self.regs[0:6] = MAC
        self.regs[0x37] = 1                         # BUFE: receive buffer empty
        self.reset = False
        self.sent = []
        self.errors = []
        self.rx_queue = []
        self.wr = 0                                 # write offset in the ring
        self.rd = 0                                 # driver read offset (CAPR + 16)
        self.uc.hook_add(UC_HOOK_INSN, self._in, None, 1, 0, UC_X86_INS_IN)
        self.uc.hook_add(UC_HOOK_INSN, self._out, None, 1, 0, UC_X86_INS_OUT)

    def reg32(self, o): return struct.unpack("<I", bytes(self.regs[o:o + 4]))[0]

    def _slot(self): return (self.cf8 >> 16) & 255 == 0 and (self.cf8 >> 11) & 31 == 8 and (self.cf8 >> 8) & 7 == 0

    def _in(self, uc, port, size, user):
        if port == 0x3FD: return 0x20
        if port == 0xCF8: return self.cf8
        if port == 0xCFC:
            if not (self.cf8 >> 31) or not self._slot(): return 0xFFFFFFFF
            return {0: 0x813910EC, 4: self.pci_cmd, 8: 0x02000010, 12: 0, 0x10: IO | 1}.get(self.cf8 & 0xFC, 0)
        if IO <= port < IO + 0x100:
            if not self.pci_cmd & 1: self.errors.append("I/O before I/O space enable")
            o = port - IO
            return int.from_bytes(self.regs[o:o + size], "little")
        return 0xFF if size == 1 else 0xFFFF if size == 2 else 0xFFFFFFFF

    def _out(self, uc, port, size, v, user):
        if port == 0x3F8: self.serial.append(v & 255)
        elif port == 0xCF8: self.cf8 = v & 0xFFFFFFFF
        elif port == 0xCFC and (self.cf8 >> 31) and self._slot() and (self.cf8 & 0xFC) == 4: self.pci_cmd = v & 0xFFFF
        elif IO <= port < IO + 0x100:
            if not self.pci_cmd & 1: self.errors.append("I/O before I/O space enable")
            o = port - IO
            v &= (1 << (size * 8)) - 1
            if o == 0x37:
                if v & 0x10: self.reset = True; v &= ~0x10
                v = (v & ~1) | (self.regs[0x37] & 1)
            self.regs[o:o + size] = v.to_bytes(size, "little")
            if 0x10 <= o < 0x20 and o % 4 == 0 and size == 4: self._transmit((o - 0x10) // 4, v)
            if o == 0x38: self.rd = (v + 16) & 0xFFFF; self._update()
            if o == 0x37: self._deliver()

    def _transmit(self, slot, tsd):
        if not self.regs[0x37] & 4: self.errors.append("TX with CR.TE clear"); return
        if tsd & 0x2000: self.errors.append("TSD written with OWN set"); return
        addr = self.reg32(0x20 + slot * 4)
        if not addr: self.errors.append("TSAD not set"); return
        n = tsd & 0x1FFF
        if n < 60: self.errors.append(f"TX frame of {n} bytes < 60")
        self.sent.append(bytes(self.uc.mem_read(addr, n)))
        self.regs[0x10 + slot * 4:0x14 + slot * 4] = (tsd | 0x8000 | 0x2000).to_bytes(4, "little")  # TOK | OWN (DMA done)

    def inject(self, frame):
        self.rx_queue.append(frame)
        self._deliver()

    def _update(self):
        if self.wr == self.rd % RING: self.regs[0x37] |= 1
        else: self.regs[0x37] &= ~1

    def _deliver(self):
        base = self.reg32(0x30)
        if not self.regs[0x37] & 8 or not base: return
        while self.rx_queue:
            frame = self.rx_queue.pop(0)
            rec = struct.pack("<HH", 1, len(frame) + 4) + frame + b"\x00\x00\x00\x00"       # status ROK, length incl. CRC
            self.uc.mem_write(base + self.wr, rec)
            self.wr = (self.wr + len(rec) + 3) & ~3
            if self.wr >= RING: self.wr -= RING
        self._update()
