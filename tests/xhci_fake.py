"""A small fake xHCI host controller with a USB keyboard and a mouse behind it, for the Unicorn x86 emulator.
Written from the xHCI specification (not a copy of the driver's assumptions): it checks the contexts the driver
programs, parses real TRB rings and answers control transfers with descriptors. Used by tests/test_usb_host.py."""
import struct

from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_INSN, UC_PROT_ALL
from unicorn.x86_const import UC_X86_INS_IN, UC_X86_INS_OUT, UC_X86_REG_EIP

BAR = 0xFEBF0000
CAP_LEN = 0x40
OP, RT, DB = BAR + CAP_LEN, BAR + 0x2000, BAR + 0x3000


def kbd_config():
    cfg = bytes([9, 2, 34, 0, 1, 1, 0, 0xA0, 50])
    cfg += bytes([9, 4, 0, 0, 1, 3, 1, 1, 0])                 # HID, boot subclass, keyboard
    cfg += bytes([9, 0x21, 0x11, 0x01, 0, 1, 0x22, 63, 0])
    cfg += bytes([7, 5, 0x81, 3, 8, 0, 10])                   # interrupt IN, 8 bytes, 10 ms
    return cfg


def mouse_config():
    cfg = bytes([9, 2, 34, 0, 1, 1, 0, 0xA0, 50])
    cfg += bytes([9, 4, 0, 0, 1, 3, 1, 2, 0])                 # HID, boot subclass, mouse
    cfg += bytes([9, 0x21, 0x11, 0x01, 0, 1, 0x22, 52, 0])
    cfg += bytes([7, 5, 0x81, 3, 4, 0, 8])
    return cfg


class FakeDevice:
    def __init__(self, name, speed, mps0, config):
        self.name, self.speed, self.mps0, self.config = name, speed, mps0, config
        self.slot = 0
        self.mps_in_ctx = 0
        self.ep0_deq = self.ep0_cyc = 0
        self.int_deq = self.int_cyc = 0
        self.configured = False
        self.addressed = False
        self.queue = []                                         # reports waiting to be delivered
        self.setups = []

    def descriptor(self):
        return bytes([18, 1, 0, 2, 0, 0, 0, self.mps0, 0x34, 0x12, 0x78, 0x56, 0, 1, 1, 2, 0, 1])


class FakeXhci:
    def __init__(self, devices):
        self.uc = Uc(UC_ARCH_X86, UC_MODE_32)
        self.uc.mem_map(0, 0x2100000, UC_PROT_ALL)
        self.uc.mmio_map(BAR, 0x10000, self._mmio_read, None, self._mmio_write, None)
        self.serial = bytearray()
        self.cf8 = 0
        self.pci_cmd = 0
        self.bar_value = BAR
        self.devices = {1: devices[0], 2: devices[1]}           # port number -> device
        self.port_state = {p: {"ped": 0, "prc": 0, "pp": 0} for p in range(1, 5)}
        self.usbcmd = 0
        self.hch = 1
        self.crcr = 0
        self.dcbaap = 0
        self.config_reg = 0
        self.erstsz = self.erstba = self.erdp = 0
        self.ev_idx = 0
        self.ev_cyc = 1
        self.cmd_deq = 0
        self.cmd_cyc = 1
        self.slots = {}
        self.next_slot = 1
        self.bios_owned = 1
        self.os_owned = 0
        self.errors = []
        self.uc.hook_add(UC_HOOK_INSN, self._in, None, 1, 0, UC_X86_INS_IN)
        self.uc.hook_add(UC_HOOK_INSN, self._out, None, 1, 0, UC_X86_INS_OUT)

    # ---- guest memory ----
    def r32(self, a): return struct.unpack("<I", bytes(self.uc.mem_read(a, 4)))[0]
    def w32(self, a, v): self.uc.mem_write(a, struct.pack("<I", v & 0xFFFFFFFF))
    def rd(self, a, n): return bytes(self.uc.mem_read(a, n))

    # ---- ports ----
    def _in(self, uc, port, size, user):
        if port == 0x3FD: return 0x20
        if port == 0xCF8: return self.cf8
        if port == 0xCFC:
            return self._pci_read(self.cf8 & 0xFC) if (self.cf8 >> 31) else 0xFFFFFFFF
        if port == 0x80: return 0xFF
        return 0xFF if size == 1 else 0xFFFFFFFF if size == 4 else 0xFFFF

    def _out(self, uc, port, size, value, user):
        if port == 0x3F8: self.serial.append(value & 0xFF)
        elif port == 0xCF8: self.cf8 = value & 0xFFFFFFFF
        elif port == 0xCFC and (self.cf8 >> 31) and self._is_xhci_slot():
            reg = self.cf8 & 0xFC
            if reg == 4: self.pci_cmd = value & 0xFFFF
            elif reg == 16: pass

    def _is_xhci_slot(self):
        return (self.cf8 >> 16) & 0xFF == 0 and (self.cf8 >> 11) & 31 == 3 and (self.cf8 >> 8) & 7 == 0

    def _pci_read(self, reg):
        if not self._is_xhci_slot(): return 0xFFFFFFFF
        return {0: 0x1E318086, 4: self.pci_cmd, 8: 0x0C033001, 12: 0x00000000, 16: self.bar_value, 20: 0}.get(reg, 0)

    # ---- MMIO ----
    def _mmio_read(self, uc, off, size, user):
        if not self.pci_cmd & 2: self.errors.append("MMIO read before memory space enable")
        v = self._reg_read(off)
        return v & ((1 << (size * 8)) - 1) if size < 4 else v

    def _mmio_write(self, uc, off, size, value, user):
        if not self.pci_cmd & 2: self.errors.append("MMIO write before memory space enable")
        self._reg_write(off, value & 0xFFFFFFFF)

    def _reg_read(self, off):
        if off == 0x00: return 0x01000000 | CAP_LEN
        if off == 0x04: return 8 | (1 << 8) | (4 << 24)
        if off == 0x08: return 2 << 27
        if off == 0x10: return (0x40 << 16)                      # CSZ=0, xECP at dword 0x40 (byte 0x100)
        if off == 0x14: return 0x3000
        if off == 0x18: return 0x2000
        if off == 0x100: return 1 | (self.bios_owned << 16) | (self.os_owned << 24)
        if off == 0x104: return 0
        if off == CAP_LEN + 4: return self.hch
        if off == CAP_LEN + 8: return 1
        if off == CAP_LEN + 0x38: return self.config_reg
        if off == CAP_LEN + 0x30: return self.dcbaap & 0xFFFFFFFF
        if CAP_LEN + 0x400 <= off < CAP_LEN + 0x400 + 0x40:
            n = (off - CAP_LEN - 0x400) // 16 + 1
            if (off - CAP_LEN - 0x400) % 16 == 0:
                st = self.port_state[n]
                v = 0
                if n in self.devices:
                    v |= 1 | (1 << 17)
                    v |= (st["ped"] << 1)
                    if st["ped"]: v |= self.devices[n].speed << 10
                if st["pp"]: v |= 0x200
                if st["prc"]: v |= 1 << 21
                return v
            return 0
        if off == 0x2000 + 0x28: return self.erstsz
        if off == 0x2000 + 0x30: return self.erstba & 0xFFFFFFFF
        if off == 0x2000 + 0x38: return self.erdp & 0xFFFFFFFF
        return 0

    def _reg_write(self, off, v):
        if off == 0x100:
            self.os_owned = (v >> 24) & 1
            if self.os_owned: self.bios_owned = 0
        elif off == CAP_LEN:
            self.usbcmd = v
            if v & 2:
                self.hch, self.usbcmd = 1, v & ~2
                self.cmd_deq = self.crcr = 0
                self.ev_idx, self.ev_cyc = 0, 1
            if v & 1: self.hch = 0
            else: self.hch = 1
        elif off == CAP_LEN + 0x18: self.crcr = (self.crcr & ~0xFFFFFFFF) | (v & ~0x3F); self.cmd_deq = v & ~0x3F; self.cmd_cyc = v & 1
        elif off == CAP_LEN + 0x30: self.dcbaap = v & ~0x3F
        elif off == CAP_LEN + 0x38: self.config_reg = v
        elif CAP_LEN + 0x400 <= off < CAP_LEN + 0x440 and (off - CAP_LEN - 0x400) % 16 == 0:
            n = (off - CAP_LEN - 0x400) // 16 + 1
            st = self.port_state[n]
            if v & 0x200: st["pp"] = 1
            if v & (1 << 4) and n in self.devices: st["ped"], st["prc"] = 1, 1
            if v & (1 << 21): st["prc"] = 0
            if v & 2: self.errors.append("driver wrote 1 to PED (would disable the port)")
        elif off == 0x2000 + 0x28: self.erstsz = v
        elif off == 0x2000 + 0x30: self.erstba = v
        elif off == 0x2000 + 0x38: self.erdp = v
        elif 0x3000 <= off < 0x3000 + 4 * 16:
            self._doorbell((off - 0x3000) // 4, v & 0xFF)

    # ---- event ring ----
    def post(self, p0, p1, status, control):
        if self.hch: return
        seg = self.r32(self.erstba)
        n = self.r32(self.erstba + 8)
        a = seg + self.ev_idx * 16
        self.w32(a, p0); self.w32(a + 4, p1); self.w32(a + 8, status)
        self.w32(a + 12, (control & ~1) | self.ev_cyc)
        self.ev_idx += 1
        if self.ev_idx == n:
            self.ev_idx, self.ev_cyc = 0, self.ev_cyc ^ 1

    def complete_cmd(self, trb_addr, code, slot=0):
        self.post(trb_addr, 0, code << 24, (33 << 10) | (slot << 24))

    # ---- commands ----
    def _doorbell(self, slot, target):
        if slot == 0: return self._run_commands()
        dev = self.slots.get(slot)
        if dev is None: self.errors.append(f"doorbell for unknown slot {slot}"); return
        if target == 1: self._run_ep0(dev)
        else: self._run_int(dev, target)

    def _run_commands(self):
        while True:
            a = self.cmd_deq
            ctl = self.r32(a + 12)
            if (ctl & 1) != self.cmd_cyc: return
            typ = (ctl >> 10) & 63
            p0 = self.r32(a)
            slot = (ctl >> 24) & 255
            if typ == 6:
                self.cmd_deq = p0 & ~0xF
                if ctl & 2: self.cmd_cyc ^= 1
                continue
            self.cmd_deq += 16
            if typ == 9:
                s = self.next_slot; self.next_slot += 1
                self.slots[s] = None
                self.complete_cmd(a, 1, s)
            elif typ == 11:
                self.complete_cmd(a, self._address_device(slot, p0), slot)
            elif typ == 13:
                self.complete_cmd(a, self._evaluate(slot, p0), slot)
            elif typ == 12:
                self.complete_cmd(a, self._configure(slot, p0), slot)
            else:
                self.errors.append(f"unknown command type {typ}")
                self.complete_cmd(a, 5, slot)

    def _port_device(self, port):
        return self.devices.get(port)

    def _address_device(self, slot, ictx):
        if slot not in self.slots: return 11
        add = self.r32(ictx + 4)
        if add != 3: self.errors.append(f"Address Device add flags {add:#x} != 3")
        s0, s1 = self.r32(ictx + 32), self.r32(ictx + 36)
        port = (s1 >> 16) & 255
        dev = self._port_device(port)
        if dev is None: self.errors.append(f"Address Device for empty port {port}"); return 4
        if (s0 >> 20) & 15 != dev.speed: self.errors.append(f"slot speed {(s0 >> 20) & 15} != {dev.speed}")
        if (s0 >> 27) != 1: self.errors.append("Address Device: context entries must be 1")
        ep0 = ictx + 64
        if (self.r32(ep0 + 4) >> 3) & 7 != 4: self.errors.append("EP0 type must be Control (4)")
        dev.mps_in_ctx = self.r32(ep0 + 4) >> 16
        dev.ep0_deq, dev.ep0_cyc = self.r32(ep0 + 8) & ~0xF, self.r32(ep0 + 8) & 1
        if self.r32(self.dcbaap + slot * 8) == 0: self.errors.append("DCBAA entry for slot is empty")
        dev.slot = slot
        dev.addressed = True
        self.slots[slot] = dev
        return 1

    def _evaluate(self, slot, ictx):
        dev = self.slots.get(slot)
        if dev is None: return 11
        if self.r32(ictx + 4) != 2: self.errors.append("Evaluate Context must add only EP0")
        dev.mps_in_ctx = self.r32(ictx + 64 + 4) >> 16
        return 1

    def _configure(self, slot, ictx):
        dev = self.slots.get(slot)
        if dev is None: return 11
        add = self.r32(ictx + 4)
        dci = 3                                                    # endpoint 1 IN
        if add != 1 + (1 << dci): self.errors.append(f"Configure Endpoint add flags {add:#x}")
        ep = ictx + 32 * (dci + 1)
        if (self.r32(ep + 4) >> 3) & 7 != 7: self.errors.append("endpoint type must be Interrupt IN (7)")
        if (self.r32(ictx + 32) >> 27) != dci: self.errors.append("context entries must equal the last DCI")
        dev.int_deq, dev.int_cyc = self.r32(ep + 8) & ~0xF, self.r32(ep + 8) & 1
        dev.int_mps = self.r32(ep + 4) >> 16
        dev.interval = (self.r32(ep) >> 16) & 255
        dev.configured = True
        return 1

    # ---- endpoint 0 ----
    def _next_trb(self, deq, cyc):
        """The next TRB at the ring position (following link TRBs); returns (addr, ctl, deq, cyc) or None."""
        while True:
            ctl = self.r32(deq + 12)
            if (ctl & 1) != cyc: return None
            if (ctl >> 10) & 63 == 6:
                deq = self.r32(deq) & ~0xF
                if ctl & 2: cyc ^= 1
                continue
            return deq, ctl, deq + 16, cyc

    def _run_ep0(self, dev):
        while True:
            t = self._next_trb(dev.ep0_deq, dev.ep0_cyc)
            if t is None: return
            addr, ctl, nxt, cyc = t
            if (ctl >> 10) & 63 != 2: self.errors.append("EP0 TD must start with a Setup stage"); return
            dev.ep0_deq, dev.ep0_cyc = nxt, cyc
            p0, p1 = self.r32(addr), self.r32(addr + 4)
            bm, req, val = p0 & 255, (p0 >> 8) & 255, p0 >> 16
            idx, length = p1 & 0xFFFF, p1 >> 16
            if not ctl & 64: self.errors.append("Setup TRB without IDT")
            trt = (ctl >> 16) & 3
            data_trb = None
            t = self._next_trb(dev.ep0_deq, dev.ep0_cyc)
            if t is None: self.errors.append("no stage after Setup"); return
            if (t[1] >> 10) & 63 == 3:
                data_trb = t
                dev.ep0_deq, dev.ep0_cyc = t[2], t[3]
                t = self._next_trb(dev.ep0_deq, dev.ep0_cyc)
                if t is None: self.errors.append("no Status stage"); return
            if (t[1] >> 10) & 63 != 4: self.errors.append("Status stage expected"); return
            st_addr, st_ctl = t[0], t[1]
            dev.ep0_deq, dev.ep0_cyc = t[2], t[3]
            if not st_ctl & 32: self.errors.append("Status TRB without IOC")
            dev.setups.append((bm, req, val, idx, length))
            code = 1
            if bm == 0x80 and req == 6:
                kind = val >> 8
                data = dev.descriptor() if kind == 1 else dev.config if kind == 2 else b""
                if data_trb is None: self.errors.append("GET_DESCRIPTOR without data stage")
                else:
                    want = min(length, len(data), data_trb[1] and (self.r32(data_trb[0] + 8) & 0x1FFFF))
                    if dev.mps_in_ctx and dev.mps_in_ctx < dev.mps0 and want > dev.mps_in_ctx:
                        want = dev.mps_in_ctx                      # real hardware stops at the first short packet
                    self.uc.mem_write(self.r32(data_trb[0]), data[:want])
                    if (trt != 3): self.errors.append("IN data stage needs TRT=3")
            elif bm == 0x00 and req == 9:
                dev.config_value = val
            self.post(st_addr, 0, code << 24, (32 << 10) | (dev.slot << 24) | (1 << 16))

    # ---- interrupt endpoint ----
    def _run_int(self, dev, dci):
        if dci != 3 or not dev.configured: self.errors.append(f"doorbell for dci {dci} not configured"); return
        self.deliver(dev)

    def deliver(self, dev):
        """Completes the next queued interrupt TRB with the next report, if both exist."""
        while dev.queue and dev.configured:
            t = self._next_trb(dev.int_deq, dev.int_cyc)
            if t is None: return
            addr, ctl, nxt, cyc = t
            if (ctl >> 10) & 63 != 1: self.errors.append("interrupt TRB must be Normal"); return
            dev.int_deq, dev.int_cyc = nxt, cyc
            report = dev.queue.pop(0)
            self.uc.mem_write(self.r32(addr), report)
            self.post(addr, 0, (1 << 24) | (8 - len(report)), (32 << 10) | (dev.slot << 24) | (3 << 16))

    def run(self, entry, count):
        self.uc.emu_start(entry, 0xFFFFFFFF, count=count)
        return self.uc.reg_read(UC_X86_REG_EIP)
