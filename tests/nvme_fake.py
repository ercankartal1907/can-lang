"""Fake NVMe controller with one namespace for Unicorn, written from the NVMe 1.4 base specification. tests/test_nvme.py."""
import struct
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_INSN, UC_PROT_ALL
from unicorn.x86_const import UC_X86_INS_IN, UC_X86_INS_OUT

BAR = 0xFEBF0000


class Queue:
    def __init__(self, base, size, other=0):
        self.base, self.size, self.other = base, size, other
        self.head = self.tail = 0
        self.phase = 1


class FakeNvme:
    def __init__(self, sectors=4096):
        self.uc = Uc(UC_ARCH_X86, UC_MODE_32)
        self.uc.mem_map(0, 0x2100000, UC_PROT_ALL)
        self.uc.mmio_map(BAR, 0x4000, self._rd, None, self._wr, None)
        self.serial = bytearray()
        self.cf8 = 0
        self.pci_cmd = 0
        self.sectors = sectors
        self.disk = bytearray(sectors * 512)
        self.disk[0:4] = b"NVM!"
        self.cc = self.aqa = self.asq = self.acq = 0
        self.rdy = 0
        self.sq = {}
        self.cq = {}
        self.errors = []
        self.log = []
        self.uc.hook_add(UC_HOOK_INSN, self._in, None, 1, 0, UC_X86_INS_IN)
        self.uc.hook_add(UC_HOOK_INSN, self._out, None, 1, 0, UC_X86_INS_OUT)

    def r32(self, a): return struct.unpack("<I", bytes(self.uc.mem_read(a, 4)))[0]
    def w32(self, a, v): self.uc.mem_write(a, struct.pack("<I", v & 0xFFFFFFFF))

    def _slot(self): return (self.cf8 >> 16) & 255 == 0 and (self.cf8 >> 11) & 31 == 4 and (self.cf8 >> 8) & 7 == 0

    def _in(self, uc, port, size, user):
        if port == 0x3FD: return 0x20
        if port == 0xCF8: return self.cf8
        if port == 0xCFC:
            if not (self.cf8 >> 31) or not self._slot(): return 0xFFFFFFFF
            return {0: 0x0A538086, 4: self.pci_cmd, 8: 0x01080201, 12: 0, 0x10: BAR | 4, 0x14: 0}.get(self.cf8 & 0xFC, 0)
        return 0xFF if size == 1 else 0xFFFF if size == 2 else 0xFFFFFFFF

    def _out(self, uc, port, size, v, user):
        if port == 0x3F8: self.serial.append(v & 255)
        elif port == 0xCF8: self.cf8 = v & 0xFFFFFFFF
        elif port == 0xCFC and (self.cf8 >> 31) and self._slot() and (self.cf8 & 0xFC) == 4: self.pci_cmd = v & 0xFFFF

    def _rd(self, uc, off, size, user):
        if not self.pci_cmd & 2: self.errors.append("MMIO before memory space enable")
        return {0x00: 0x0100003F, 0x04: 0, 0x08: 0x10300, 0x14: self.cc, 0x1C: self.rdy, 0x24: self.aqa, 0x28: self.asq & 0xFFFFFFFF, 0x30: self.acq & 0xFFFFFFFF}.get(off, 0)

    def _wr(self, uc, off, size, v, user):
        if not self.pci_cmd & 2: self.errors.append("MMIO before memory space enable")
        if off == 0x14:
            if v & 1 and not self.cc & 1:
                if (v >> 16) & 15 != 6 or (v >> 20) & 15 != 4: self.errors.append(f"CC entry sizes {v:#x}")
                if (v >> 4) & 7 != 0: self.errors.append("CSS")
                if self.aqa != 15 | 15 << 16: self.errors.append(f"AQA {self.aqa:#x}")
                if not self.asq or not self.acq: self.errors.append("admin queue bases not set")
                self.sq[0] = Queue(self.asq, 16, 0)
                self.cq[0] = Queue(self.acq, 16)
                self.rdy = 1
            elif not v & 1:
                self.rdy = 0
            self.cc = v
        elif off == 0x24: self.aqa = v
        elif off == 0x28: self.asq = v
        elif off == 0x30: self.acq = v
        elif off >= 0x1000:
            idx = (off - 0x1000) // 4
            q = idx // 2
            if idx % 2 == 0: self._tail(q, v)
            else:
                if q in self.cq: self.cq[q].head_seen = v

    def _post(self, q, cid, sqhead, sqid, status=0):
        cq = self.cq[q]
        a = cq.base + cq.tail * 16
        self.w32(a, 0); self.w32(a + 4, 0); self.w32(a + 8, sqhead | sqid << 16)
        self.w32(a + 12, cid | cq.phase << 16 | status << 17)
        cq.tail += 1
        if cq.tail == cq.size:
            cq.tail, cq.phase = 0, cq.phase ^ 1

    def _tail(self, qid, tail):
        sq = self.sq.get(qid)
        if sq is None: self.errors.append(f"doorbell for missing SQ {qid}"); return
        while sq.head != tail:
            e = sq.base + sq.head * 64
            dw0, nsid, prp = self.r32(e), self.r32(e + 4), self.r32(e + 24)
            c10, c11, c12 = self.r32(e + 40), self.r32(e + 44), self.r32(e + 48)
            op, cid = dw0 & 255, dw0 >> 16
            sq.head = (sq.head + 1) % sq.size
            status = 0
            self.log.append((qid, op, c10))
            if qid == 0:
                if op == 5:
                    if c11 & 1 == 0: self.errors.append("CQ not physically contiguous")
                    self.cq[c10 & 0xFFFF] = Queue(prp, (c10 >> 16) + 1)
                elif op == 1:
                    if c11 & 1 == 0: self.errors.append("SQ not physically contiguous")
                    if (c11 >> 16) not in self.cq: self.errors.append("SQ bound to unknown CQ")
                    self.sq[c10 & 0xFFFF] = Queue(prp, (c10 >> 16) + 1, c11 >> 16)
                elif op == 6:
                    if nsid != 1 or c10 & 255: self.errors.append("identify args")
                    ident = bytearray(4096)
                    ident[0:8] = struct.pack("<Q", self.sectors)
                    ident[26] = 0
                    ident[128:132] = struct.pack("<I", 9 << 16)
                    self.uc.mem_write(prp, bytes(ident))
                else:
                    self.errors.append(f"admin opcode {op}")
                    status = 1
            else:
                lba = c10 | c11 << 32
                if op in (1, 2) and (c12 & 0xFFFF) != 0: self.errors.append("NLB != 0")
                if op in (1, 2) and nsid != 1: self.errors.append("NSID")
                if op == 2: self.uc.mem_write(prp, bytes(self.disk[lba * 512:lba * 512 + 512]))
                elif op == 1: self.disk[lba * 512:lba * 512 + 512] = bytes(self.uc.mem_read(prp, 512))
                elif op != 0: self.errors.append(f"io opcode {op}"); status = 1
            cqid = 0 if qid == 0 else sq.other
            self._post(cqid, cid, sq.head, qid, status)

    def run(self, kernel, count=40000000):
        self.uc.mem_write(0x100000, kernel)
        self.uc.emu_start(0x100000, 0xFFFFFFFF, count=count)
