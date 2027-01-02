"""ATA disk driver and the saved file system (0.98.0, decision 0040).

On the VM the kernel code talks to a small simulated ATA disk (`Machine.disk`); the format it writes is parsed here
by an independent Python reader and a Python writer produces images the kernel must load. The same kernel then
saves and loads through the v86 emulator's real IDE controller across two separate boots."""
import random
import struct
import tempfile
import unittest
from pathlib import Path

from can.engine import load_program, lower_statements, run_program
from can.ir.machine import Machine
from can.native import emulate
try:
    from test_x86 import HAVE, HAVE_NASM
except ImportError:
    from tests.test_x86 import HAVE, HAVE_NASM

ROOT = Path(__file__).resolve().parent.parent
KERNEL = ROOT / "kernel"
GRANTS = frozenset({"console.write", "hardware.memory", "hardware.port"})
MAGIC = 0x43414E46


def make_image(files, version=1, magic=MAGIC, fix_checksum=True, seq=0):
    """What `kaydet` should write, built independently."""
    body = b""
    for name, data in files:
        body += name.encode().ljust(32, b"\0") + struct.pack("<I", len(data)) + data + b"\0" * (-len(data) % 4)
    padded = body + b"\0" * (-len(body) % 512)
    checksum = sum(struct.unpack("<%dI" % (len(padded) // 4), padded)) & 0xFFFFFFFF if fix_checksum else 12345
    header = struct.pack("<6I", magic, version, len(files), len(body), checksum, seq).ljust(512, b"\0")
    return header + padded


def parse_image(disk):
    magic, version, count, length, checksum = struct.unpack("<5I", disk[:20])
    assert (magic, version) == (MAGIC, 1)
    padded = disk[512:512 + ((length + 511) // 512) * 512]
    assert sum(struct.unpack("<%dI" % (len(padded) // 4), padded)) & 0xFFFFFFFF == checksum
    files, at = [], 0
    for _ in range(count):
        name = padded[at:at + 32].split(b"\0")[0].decode()
        size = struct.unpack("<I", padded[at + 32:at + 36])[0]
        files.append((name, padded[at + 36:at + 36 + size]))
        at += 36 + size + (-size % 4)
    assert at == length
    return files


def source(body):
    return 'içe_aktar "kalici.can"\nyigin_hazirla()\nyazdır(fs_hazirla())\n' + body


def run_vm(body, disk=None):
    machine = Machine()
    machine.disk = disk
    out = []
    run_program(source(body), grants=GRANTS, output=out.append, engine="vm", machine=machine, root=KERNEL, max_steps=20_000_000)
    return out[1:], machine


def put(files):
    return "".join(f'yazdır(fs_yaz_metin("{n}", "{d.decode()}", 0))\n' for n, d in files)


class Driver(unittest.TestCase):
    def test_sector_round_trip_and_errors(self):
        body = ("yazdır(disk_var())\nbellek_yaz32(0x800000, 305419896)\nyazdır(disk_yaz(3, 0x800000))\n"
                "yazdır(disk_oku(3, 0x801000))\nyazdır(bellek_oku32(0x801000))\nyazdır(disk_oku(99999, 0x801000))\n"
                "yazdır(disk_yaz(99999, 0x800000))\nyazdır(disk_oku(0 - 1, 0x801000))\n")
        out, machine = run_vm(body, bytearray(64 * 512))
        self.assertEqual(out, ["1", "0", "0", "305419896", "1", "1", "1"])
        self.assertEqual(bytes(machine.disk[3 * 512:3 * 512 + 4]), bytes.fromhex("78563412"))
        self.assertEqual(sum(machine.disk), sum(bytes.fromhex("78563412")))        # nothing else was touched

    def test_high_sector_numbers_use_all_address_bytes(self):
        body = ("bellek_yaz32(0x800000, 2864434397)\nyazdır(disk_yaz(70000, 0x800000))\nyazdır(disk_yaz(256, 0x800000))\n"
                "yazdır(disk_oku(70000, 0x801000))\nyazdır(bellek_oku32(0x801000))\nyazdır(disk_oku(65536, 0x802000))\n"
                "yazdır(bellek_oku32(0x802000))\n")
        out, machine = run_vm(body, bytearray(70001 * 512))
        self.assertEqual(out, ["0", "0", "0", "2864434397", "0", "0"])
        self.assertEqual(bytes(machine.disk[70000 * 512:70000 * 512 + 4]), bytes.fromhex("ddccbbaa"))
        self.assertEqual(bytes(machine.disk[256 * 512:256 * 512 + 4]), bytes.fromhex("ddccbbaa"))

    def test_an_empty_channel_is_no_disk_whatever_it_reads(self):
        # real buses float to 0xFF, QEMU answers 0, some controllers answer a plausible 0x50 but keep no registers
        for status in (0xFF, 0x00):
            machine = Machine()
            machine.empty_status = status
            out = []
            run_program(source("yazdır(disk_var())\nyazdır(kaydet())\nyazdır(yukle())\n"), grants=GRANTS, output=out.append,
                        engine="vm", machine=machine, root=KERNEL)
            self.assertEqual(out[1:], ["0", "1", "1"], status)

    def test_a_status_register_alone_does_not_make_a_disk(self):
        class Ghost(Machine):                  # status says ready, but the other registers do not hold values
            def port_read(self, port, width):
                return 0x50 if port == 0x1F7 else 0
        out = []
        run_program(source("yazdır(disk_var())\nyazdır(kaydet())\n"), grants=GRANTS, output=out.append, engine="vm",
                    machine=Ghost(), root=KERNEL)
        self.assertEqual(out[1:], ["0", "1"])

    def test_registers_must_hold_two_different_values(self):
        class Latch(Machine):
            """Registers that remember writes: `status` is what 0x1F7 reads; `sticky` keeps only the first value written."""
            def __init__(self, status, sticky=False, only=None):
                super().__init__()
                self.status, self.sticky, self.only, self.regs = status, sticky, only, {}

            def port_write(self, port, width, value):
                if port in (0x1F2, 0x1F3) and not (self.sticky and port in self.regs) and port in (self.only or (0x1F2, 0x1F3)):
                    self.regs[port] = value

            def port_read(self, port, width):
                return self.status if port == 0x1F7 else self.regs.get(port, 0)
        cases = [("status 0 with working registers", Latch(0)), ("registers keep the first value", Latch(0x50, sticky=True)),
                 ("sector count register missing", Latch(0x50, only=(0x1F3,))), ("LBA register missing", Latch(0x50, only=(0x1F2,))),
                 ("a real-looking disk", Latch(0x50))]
        for label, machine in cases:
            out = []
            run_program(source("yazdır(disk_var())\n"), grants=GRANTS, output=out.append, engine="vm", machine=machine, root=KERNEL, max_steps=20_000_000)
            self.assertEqual(out[1:], ["1" if label.startswith("a real") else "0"], label)

    def test_no_disk(self):
        out, _ = run_vm("yazdır(disk_var())\nyazdır(disk_oku(0, 0x800000))\nyazdır(kaydet())\nyazdır(yukle())\n")
        self.assertEqual(out, ["0", "1", "1", "1"])


class Persistence(unittest.TestCase):
    FILES = [("a.txt", b"merhaba"), ("bos", b""), ("b", b"dunya!"), ("x" * 31, bytes(range(32, 127)).replace(b'"', b"'").replace(b"\\", b"/"))]

    def test_saved_image_is_what_an_independent_reader_expects(self):
        out, machine = run_vm(put(self.FILES) + "yazdır(kaydet())\n", bytearray(512 * 64))
        self.assertEqual(out[-1], "0")
        self.assertEqual(sorted(parse_image(bytes(machine.disk))), sorted(self.FILES))
        # the whole image, byte for byte, in the order the directory holds the files (creation order here)
        want = make_image(self.FILES, seq=1)
        self.assertEqual(bytes(machine.disk[:len(want)]), want)

    def test_an_image_made_in_python_is_loaded(self):
        disk = bytearray(make_image(self.FILES[:3]).ljust(512 * 64, b"\0"))
        out, _ = run_vm('yazdır(fs_yaz_metin("alt", "gider", 0))\nyazdır(yukle())\nyazdır(fs_say())\n'
                        'yazdır(fs_oku_metin("a.txt"))\nyazdır(fs_oku_metin("b"))\nyazdır(fs_oku_metin("alt"))\n'
                        'yazdır(yigin_dogrula())\n', disk)
        self.assertEqual(out, ["0", "0", "3", "merhaba", "dunya!", "", "0"])

    def test_random_round_trips(self):
        rng = random.Random(3)
        for _ in range(5):
            files = {f"f{rng.randrange(40)}": "".join(rng.choice("abcxyz019 ") for _ in range(rng.randrange(0, 90)))
                     for _ in range(rng.randrange(1, 25))}
            k = len(files)
            body = "".join(f'yazdır(fs_yaz_metin("{n}", "{t}", 0))\n' for n, t in files.items())
            body += "yazdır(kaydet())\n" + "".join(f'yazdır(fs_sil_metin("{n}"))\n' for n in files)
            body += "yazdır(fs_say())\nyazdır(yukle())\nyazdır(fs_say())\n"
            body += "".join(f'yazdır(fs_oku_metin("{n}"))\n' for n in files) + "yazdır(yigin_dogrula())\n"
            out, machine = run_vm(body, bytearray(512 * 200))
            # k writes, kaydet, k deletes, count after deleting, yukle, count after loading, k reads, chain check
            self.assertEqual(out[:k + 1], ["0"] * (k + 1))
            self.assertEqual(out[k + 1:2 * k + 1], ["0"] * k)
            self.assertEqual(out[2 * k + 1:2 * k + 4], ["0", "0", str(k)], out)
            self.assertEqual(out[-1 - k:-1], list(files.values()))
            self.assertEqual(out[-1], "0")
            self.assertEqual(sorted(parse_image(bytes(machine.disk))), sorted((n, t.encode()) for n, t in files.items()))

    def test_bad_images_are_refused_and_change_nothing(self):
        good = make_image(self.FILES[:3]).ljust(512 * 64, b"\0")
        bad = {"magic": make_image(self.FILES[:3], magic=1), "version": make_image(self.FILES[:3], version=2),
               "checksum": make_image(self.FILES[:3], fix_checksum=False), "blank": bytes(512 * 64)}
        flipped = bytearray(good)
        flipped[512 + 40] ^= 1
        bad["flipped data bit"] = bytes(flipped)
        huge = bytearray(good)
        huge[12:16] = struct.pack("<I", 2 ** 31)
        bad["length"] = bytes(huge)
        many = bytearray(good)
        many[8:12] = struct.pack("<I", 129)
        bad["count"] = bytes(many)
        noterm = bytearray(good)                                     # a record whose name has no end, with a sum that still matches
        noterm[512 + 31] = 65
        body = bytes(noterm[512:512 + 512 * ((struct.unpack("<5I", good[:20])[3] + 511) // 512)])
        noterm[16:20] = struct.pack("<I", sum(struct.unpack("<%dI" % (len(body) // 4), body)) & 0xFFFFFFFF)
        bad["name without end"] = bytes(noterm)
        too_many = make_image([(f"n{i}", b"x") for i in range(129)])           # every record is fine, there are just too many
        bad["129 files"] = too_many
        # the size field of the last record is one too big: the data would end up to four bytes behind the end
        records = make_image(self.FILES[:3])
        grown = bytearray(records)
        at = 512 + (36 + 8) + (36 + 0) + 32                                         # size field of the third record ("b", 6 bytes)
        grown[at:at + 4] = struct.pack("<I", 9)                                      # pads to 12 instead of 8
        body = bytes(grown[512:])
        grown[16:20] = struct.pack("<I", sum(struct.unpack("<%dI" % (len(body) // 4), body)) & 0xFFFFFFFF)
        bad["record runs past the end"] = bytes(grown)
        for label, image in bad.items():
            out, _ = run_vm('yazdır(fs_yaz_metin("mevcut", "dosya", 0))\nyazdır(yukle())\nyazdır(fs_say())\n'
                            'yazdır(fs_oku_metin("mevcut"))\n', bytearray(image.ljust(512 * 64, b"\0")))
            self.assertEqual(out, ["0", "2", "1", "dosya"], label)


class TwoSlots(unittest.TestCase):
    """1.1.0, decision 0069: `kaydet` alternates between slot A (sector 0) and slot B (sector 1024)."""
    SIZE = 512 * 2100

    @staticmethod
    def seq(disk, slot):
        head = struct.unpack("<6I", bytes(disk[slot * 512 * 1024:slot * 512 * 1024 + 24]))
        return head[5] if head[0] == MAGIC else None

    def test_saves_alternate_and_the_newest_wins(self):
        body = ('yazdır(fs_yaz_metin("a", "bir", 0))\nyazdır(kaydet())\nyazdır(fs_yaz_metin("a", "iki", 0))\nyazdır(kaydet())\n'
                'yazdır(fs_yaz_metin("a", "uc", 0))\nyazdır(kaydet())\nyazdır(fs_yaz_metin("a", "yerel", 0))\n'
                'yazdır(yukle())\nyazdır(fs_oku_metin("a"))\n')
        out, machine = run_vm(body, bytearray(self.SIZE))
        self.assertEqual(out, ["0", "0", "0", "0", "0", "0", "0", "0", "uc"])
        self.assertEqual((self.seq(machine.disk, 0), self.seq(machine.disk, 1)), (3, 2))

    def test_a_torn_newest_slot_falls_back_to_the_older_one(self):
        out, machine = run_vm('yazdır(fs_yaz_metin("a", "eski", 0))\nyazdır(kaydet())\nyazdır(fs_yaz_metin("a", "yeni", 0))\nyazdır(kaydet())\n',
                              bytearray(self.SIZE))
        self.assertEqual((self.seq(machine.disk, 0), self.seq(machine.disk, 1)), (1, 2))
        torn = bytearray(machine.disk)
        torn[1024 * 512 + 512 + 36] ^= 0xFF                                  # slot B (the newest): a data byte did not reach the disk
        out, _ = run_vm('yazdır(yukle())\nyazdır(fs_oku_metin("a"))\n', torn)
        self.assertEqual(out, ["0", "eski"])
        both = bytearray(torn)
        both[36 + 512] ^= 0xFF
        out, _ = run_vm('yazdır(fs_yaz_metin("m", "x", 0))\nyazdır(yukle())\nyazdır(fs_oku_metin("m"))\n', both)
        self.assertEqual(out, ["0", "2", "x"])

    def test_saving_after_a_torn_slot_never_touches_the_good_one(self):
        out, machine = run_vm('yazdır(fs_yaz_metin("a", "eski", 0))\nyazdır(kaydet())\nyazdır(fs_yaz_metin("a", "yeni", 0))\nyazdır(kaydet())\n',
                              bytearray(self.SIZE))
        torn = bytearray(machine.disk)
        torn[1024 * 512 + 512 + 36] ^= 0xFF                                  # B (seq 2) is damaged, A (seq 1) is good
        good_a = bytes(torn[:512 * 1024])
        _, machine = run_vm('yazdır(fs_yaz_metin("a", "ucuncu", 0))\nyazdır(kaydet())\n', torn)
        self.assertEqual(bytes(machine.disk[:512 * 1024]), good_a)           # the write went to the damaged slot
        out, _ = run_vm('yazdır(yukle())\nyazdır(fs_oku_metin("a"))\n', machine.disk)
        self.assertEqual(out, ["0", "ucuncu"])


class SlowDisk(Machine):
    """A disk with a write cache that needs time: after the last word of a sector DRQ stays up for two status reads, then
    BSY for three. A command that arrives before the last one has ended is ignored and noted, as a real drive may do."""
    def __init__(self, disk):
        super().__init__()
        self.disk, self.wait, self.early, self.log = disk, [], [], []

    def port_read(self, port, width):
        if port == 0x1F7 and self.wait: return self.wait.pop(0)
        return super().port_read(port, width)

    def port_write(self, port, width, value):
        if port == 0x1F7:
            if self.wait or self._ata["status"] & 0x88: self.early.append(value); return
            lba = self._ata["lba"]
            if value == 0x30: self.log.append(lba[0] | lba[1] << 8 | lba[2] << 16 | lba[3] << 24)
            if value == 0xE7: self.log.append("flush")
        super().port_write(port, width, value)
        if port == 0x1F7: self.wait = [0x80] * 3
        elif port == 0x1F0 and self._ata["status"] == 0x50: self.wait = [0x58] * 2 + [0x80] * 3


class WriteOrder(unittest.TestCase):
    """2.18.17, decision 0141: wait for the drive, and the block that makes the rest valid goes last."""

    def test_no_command_before_the_drive_is_ready_and_the_header_goes_last(self):
        files = [(f"d{i}", bytes([97 + i]) * 190) for i in range(8)]
        machine = SlowDisk(bytearray(2 << 20))
        out = []
        for _ in range(2):                                      # both slots
            run_program(source(put(files) + "yazdır(kaydet())\n"), grants=GRANTS, output=out.append, engine="vm", machine=machine,
                        root=KERNEL, max_steps=20_000_000)
            self.assertEqual((out[-1], machine.early), ("0", []))
            header = min(e for e in machine.log if e != "flush")
            self.assertEqual(machine.log[-3:], ["flush", header, "flush"])
            self.assertEqual(len([e for e in machine.log if e not in ("flush", header)]), 4)
            machine.log.clear()
        self.assertEqual(parse_image(machine.disk), files)

    def test_the_installer_writes_the_boot_sector_last(self):
        with tempfile.TemporaryDirectory() as tmp:              # the real installer with a 1 KB kernel, to stay quick on the VM
            for f in KERNEL.glob("*.can"):
                text = f.read_text(encoding="utf-8")
                if f.name == "kurulum_veri.can": text = text.replace("let KV_KERNEL_SEKTOR = 2048\n", "let KV_KERNEL_SEKTOR = 2\n")
                (Path(tmp) / f.name).write_text(text, encoding="utf-8")
            machine = SlowDisk(bytearray(70 << 20))
            out = []
            run_program('içe_aktar "kabuk.can"\nyigin_hazirla()\nyazdır(kurulum_yaz())\n', grants=GRANTS, output=out.append, engine="vm",
                        machine=machine, root=Path(tmp), max_steps=60_000_000)
        self.assertEqual((out[-1], machine.early), ("0", []))
        self.assertEqual(machine.log[-3:], ["flush", 0, "flush"])
        self.assertNotIn(0, machine.log[:-2])
        self.assertEqual(machine.disk[510:512], b"\x55\xaa")


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class Emulator(unittest.TestCase):
    def boot(self, cmds, disk=None):
        from can.cli import _load_module
        from can.native.bare import build_image
        keys = [(300 if i == 0 else 100, c + "\n", "can> ") for i, c in enumerate(cmds)]
        return emulate.boot(build_image(_load_module(KERNEL / "ana.can", GRANTS), GRANTS), seconds=40, keys=keys, disk=disk)

    def test_files_survive_a_reboot(self):
        first = self.boot(["disk", "dosya a.txt merhaba disk", "dosya b 12345", "kaydet", "dur"], bytes(2048 * 512))
        self.assertTrue(first["ended"], first)
        self.assertIn("can> disk\ndisk var\n", first["serial"])
        self.assertIn("kaydedildi: 2 dosya\n", first["serial"])
        self.assertEqual(sorted(parse_image(first["disk"])), [("a.txt", b"merhaba disk"), ("b", b"12345")])
        second = self.boot(["dizin", "yukle", "dizin", "goster a.txt", "dur"], first["disk"])
        self.assertTrue(second["ended"], second)
        s = second["serial"]
        self.assertIn("diskten yuklendi: 2 dosya\n", s)                # since 0.110.0 the boot loads the disk itself
        self.assertIn("can> dizin\na.txt  12 bayt\nb  5 bayt\n2 dosya\n", s)
        self.assertIn("yuklendi: 2 dosya\n", s)
        self.assertIn("a.txt  12 bayt\nb  5 bayt\n2 dosya\n", s)
        self.assertIn("can> goster a.txt\nmerhaba disk\n", s)
        self.assertEqual(second["disk"], first["disk"])                # loading never writes

    def test_no_disk_and_blank_disk(self):
        r = self.boot(["disk", "kaydet", "yukle", "dur"])
        self.assertIn("can> disk\ndisk yok\n", r["serial"])
        self.assertIn("can> kaydet\nhata: disk yok\n", r["serial"])
        r = self.boot(["yukle", "dur"], bytes(64 * 512))
        self.assertIn("hata: diskte gecerli bir dosya sistemi yok ya da bozuk\n", r["serial"])

    def test_too_much_data_is_refused_and_a_big_file_round_trips(self):
        from can.native.bare import build_image
        prog = ('içe_aktar "kalici.can"\nyigin_hazirla()\nyazdır(fs_hazirla())\n'
                'bellek_yaz8(0x1100, 97)\nyazdır(fs_yaz(0x1100, 1, 0x800000, 2200000, 0))\n'
                'bellek_yaz8(0x1100, 98)\nyazdır(fs_yaz(0x1100, 1, 0x800000, 2200000, 0))\nyazdır(kaydet())\n'
                'yazdır(fs_sil(0x1100, 1))\nyazdır(kaydet())\n'
                'bellek_yaz8(0x1100, 97)\nbellek_yaz32(0x800000, 7)\nyazdır(fs_sil(0x1100, 1))\nyazdır(fs_say())\n'
                'yazdır(yukle())\nyazdır(fs_say())\nyazdır(fs_boyut(0x1100, 1))\n')
        module = lower_statements(load_program(prog, KERNEL))
        r = emulate.boot(build_image(module, GRANTS), seconds=60, disk=bytes(8192 * 512))
        self.assertTrue(r["ended"], r)
        # fs_hazirla 0, a 0, b 0, kaydet 2 (4.4 MB is over the 4 MiB limit), delete b 0, kaydet 0, delete a 0, 0 files, load 0, 1 file, 2200000 bytes
        self.assertEqual(r["serial"].split("\n")[:11], ["0", "0", "0", "2", "0", "0", "0", "0", "0", "1", "2200000"])


if __name__ == "__main__":
    unittest.main()
