"""Simulated hardware for the VM and the IR evaluator (0.92.0, decision 0034).

A kernel written in CAN talks to memory and to I/O ports. On the bytecode VM there is no real hardware, so these
calls go to a `Machine`: a block of RAM and a few devices behind port numbers. Kernel code can then be run and
tested without booting anything; the same program, compiled for the freestanding x86 platform, uses the real
instructions instead.

Devices (the same port numbers a PC uses):
- RAM: a byte array, `size` bytes (default 16 MiB). Text-mode video memory is plain RAM at 0xB8000, so a program
  that writes characters there can be checked by reading `screen()`.
- serial port COM1 (0x3F8): writes append to `serial`; reading the line status (0x3FD) says "ready to send".
- keyboard controller (0x60 data, 0x64 status): scancodes put in `keys` come out of 0x60 one by one; bit 0 of
  0x64 says whether one is waiting.
- every other port: reads give 0, writes are remembered in `port_log`.
"""
from __future__ import annotations

from .core import IRRuntimeError

DEFAULT_SIZE = 1 << 24
VGA_BASE, VGA_COLUMNS, VGA_ROWS = 0xB8000, 80, 25


class Machine:
    def __init__(self, size: int = DEFAULT_SIZE):
        self.ram = bytearray(size)
        self.size = size
        self.serial: list[int] = []
        self.keys: list[int] = []
        self.mouse: list[int] = []                  # PS/2 mouse bytes, taken before keyboard bytes (0.100.0)
        self.port_log: list[tuple[int, int, int]] = []
        self.empty_status = 0xFF
        self.disk: bytearray | None = None          # an ATA disk on the primary bus (0.98.0); None: no drive, status reads 0xFF
        self._ata = {"count": 0, "lba": [0, 0, 0, 0], "words": [], "write_at": None, "buffer": [], "status": 0x50}

    # -- memory
    def _check(self, address: int, width: int):
        if not 0 <= address <= self.size - width:
            raise IRRuntimeError(f"Bellek adresi sınır dışı: {address}")

    def read(self, address: int, width: int) -> int:
        self._check(address, width)
        return int.from_bytes(self.ram[address:address + width], "little")

    def write(self, address: int, width: int, value: int) -> None:
        self._check(address, width)
        self.ram[address:address + width] = value.to_bytes(width, "little")

    # -- ports
    def port_read(self, port: int, width: int) -> int:
        if 0x1F0 <= port <= 0x1F7:
            return self._ata_read(port)
        if port == 0x60:
            if self.mouse:
                return self.mouse.pop(0)
            return self.keys.pop(0) if self.keys else 0
        if port == 0x64:
            return (1 | 0x20) if self.mouse else (1 if self.keys else 0)     # bit 5: the byte comes from the mouse
        if port == 0x3FD:
            return 0x60
        return 0

    def port_write(self, port: int, width: int, value: int) -> None:
        if 0x1F0 <= port <= 0x1F7:
            return self._ata_write(port, value)
        if port == 0x3F8:
            self.serial.append(value & 0xFF)
        else:
            self.port_log.append((port, width, value))

    # -- ATA disk, programmed I/O, one sector at a time (the part of the interface the kernel driver uses)
    def _ata_read(self, port):
        a = self._ata
        if self.disk is None:
            return self.empty_status if port == 0x1F7 else 0        # what an empty channel reads: 0xFF, or 0 (QEMU)
        if port == 0x1F7:
            return a["status"]
        if port == 0x1F2:
            return a["count"]
        if port == 0x1F3:
            return a["lba"][0]
        if port == 0x1F0 and a["words"]:
            word = a["words"].pop(0)
            if not a["words"]:
                a["status"] = 0x50
            return word
        return 0

    def _ata_write(self, port, value):
        a = self._ata
        if self.disk is None:
            return
        if port == 0x1F2:
            a["count"] = value
        elif port in (0x1F3, 0x1F4, 0x1F5):
            a["lba"][port - 0x1F3] = value & 0xFF
        elif port == 0x1F6:
            a["lba"][3] = value & 0x0F
        elif port == 0x1F7:
            lba = a["lba"][0] | a["lba"][1] << 8 | a["lba"][2] << 16 | a["lba"][3] << 24
            if value == 0x20 and (lba + 1) * 512 <= len(self.disk):
                chunk = self.disk[lba * 512:(lba + 1) * 512]
                a["words"] = [chunk[i] | chunk[i + 1] << 8 for i in range(0, 512, 2)]
                a["status"] = 0x58
            elif value == 0x30 and (lba + 1) * 512 <= len(self.disk):
                a["write_at"], a["buffer"], a["status"] = lba, [], 0x58
            elif value == 0xEC:                               # IDENTIFY: words 60-61 hold the sector count
                words = [0] * 256
                words[60], words[61] = (len(self.disk) // 512) & 0xFFFF, (len(self.disk) // 512) >> 16
                a["words"], a["status"] = words, 0x58
            elif value == 0xE7:
                a["status"] = 0x50
            else:
                a["status"] = 0x51                            # error
        elif port == 0x1F0 and a["write_at"] is not None:
            a["buffer"].append(value & 0xFFFF)
            if len(a["buffer"]) == 256:
                data = b"".join(w.to_bytes(2, "little") for w in a["buffer"])
                self.disk[a["write_at"] * 512:(a["write_at"] + 1) * 512] = data
                a["write_at"], a["status"] = None, 0x50

    # -- views for tests
    def serial_text(self) -> str:
        return bytes(self.serial).decode("utf-8", errors="replace")

    def screen(self) -> list[str]:
        """The 80x25 text screen as rows of characters (attribute bytes ignored), trailing blanks removed."""
        rows = []
        for r in range(VGA_ROWS):
            base = VGA_BASE + r * VGA_COLUMNS * 2
            rows.append("".join(chr(self.ram[base + 2 * c]) if self.ram[base + 2 * c] else " "
                                for c in range(VGA_COLUMNS)).rstrip())
        return rows
