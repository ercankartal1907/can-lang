"""CAN OS QEMU smoke tests. Only disposable raw disk files are attached."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import time
import tempfile
import threading
import queue
import os

QEMU = shutil.which("qemu-system-x86_64") or r"C:\Program Files\qemu\qemu-system-x86_64.exe"


class VM:
    def __init__(self, image, folder, mode="iso", uefi=False):
        self.folder = folder
        self.log = folder / "serial.txt"
        cmd = [QEMU, "-accel", "tcg", "-m", "512", "-smp", "1", "-vga", "std",
               "-display", "none", "-nic", "none", "-no-reboot", "-rtc", "base=localtime",
               "-qmp", "stdio", "-serial", "file:serial.txt"]
        if uefi:
            lib = Path(QEMU).parent / "share"
            shutil.copyfile(lib / "edk2-i386-vars.fd", folder / "vars.fd")
            shutil.copyfile(lib / "edk2-x86_64-code.fd", folder / "code.fd")
            cmd += ["-drive", "if=pflash,format=raw,unit=0,readonly=on,file=code.fd",
                    "-drive", "if=pflash,format=raw,unit=1,file=vars.fd"]
        shutil.copyfile(image, folder / "boot.img")
        if mode == "disk":
            cmd += ["-drive", "if=ide,index=0,format=raw,file=boot.img,snapshot=on", "-boot", "order=c"]
        else:
            if not (folder / "veri.img").exists():
                (folder / "veri.img").write_bytes(bytes(1048576))
            cmd += ["-drive", "if=ide,index=0,format=raw,file=veri.img"]
            if mode == "iso":
                cmd += ["-cdrom", "boot.img", "-boot", "order=d"]
            else:
                cmd += ["-drive", "file=boot.img,if=floppy,format=raw,readonly=on", "-boot", "order=a"]
        self.p = subprocess.Popen(cmd, cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  text=True, encoding="utf8")
        self.events = queue.Queue()
        def reader():
            for line in self.p.stdout:
                self.events.put(json.loads(line))
            self.events.put(None)
        threading.Thread(target=reader, daemon=True).start()
        try:
            self.response("QMP")
            self.call("qmp_capabilities")
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.p.poll() is None:
            try:
                self.p.stdin.write('{"execute":"quit"}\n')
                self.p.stdin.flush()
                self.p.wait(4)
            except (OSError, subprocess.TimeoutExpired):
                self.p.kill()
                self.p.wait()

    def response(self, key):
        while True:
            msg = self.events.get(timeout=12)
            if msg is None or "error" in msg:
                raise RuntimeError(msg or "QEMU sonlandı")
            if key in msg:
                return msg[key]

    def call(self, op, **args):
        self.p.stdin.write(json.dumps({"execute": op, "arguments": args}) + "\n")
        self.p.stdin.flush()
        return self.response("return")

    def hmp(self, cmd):
        return self.call("human-monitor-command", **{"command-line": cmd})

    def snap(self, path):
        time.sleep(.55)
        self.call("screendump", filename="screen.png", format="png")
        shutil.copyfile(self.folder / "screen.png", path)

    def serial(self):
        return self.log.read_bytes().decode("utf8","replace").replace("\r","")

    def wait(self, needle, timeout=30):
        end = time.monotonic()+timeout
        while time.monotonic()<end:
            if needle in self.serial():
                return
            time.sleep(.15)
        raise AssertionError((needle,self.serial()[-700:]))

    def type(self, text):
        for c in text:
            key = {" ":"spc","\n":"ret","/":"slash",".":"dot","\x1b":"esc"}.get(c,c)
            self.hmp("sendkey "+key+" 30")
            time.sleep(.08)


if __name__ == "__main__":
    arg = argparse.ArgumentParser()
    arg.add_argument("image", type=Path)
    arg.add_argument("--mode", choices=["iso","disk","floppy"], default="iso")
    arg.add_argument("--uefi", action="store_true")
    arg.add_argument("--png", type=Path, default=Path("masaustu.png"))
    args = arg.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        vm = VM(args.image, Path(tmp), args.mode, args.uefi)
        try:
            vm.wait("can> ")
            vm.snap(args.png)
            vm.type("surum\n")
            time.sleep(.65)
            print(vm.serial()[-420:])
        except BaseException:
            vm.snap(args.png)
            raise
        finally:
            vm.close()

