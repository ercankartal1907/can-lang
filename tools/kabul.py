"""QEMU acceptance test for disposable media. No host drive is attached."""
import argparse
import hashlib
import struct
import tempfile
from pathlib import Path
import time

from qemu_test import VM
from surum import VERSION


def expect(ok, reason):
    if not ok:
        raise AssertionError(reason)


def key(vm, name):
    vm.hmp("sendkey " + name + " 40")
    time.sleep(.45)


def read32(vm, addr):
    return int(vm.hmp(f"xp /1wx {addr:#x}").strip().split()[-1],16)


def start(image, path, mode, efi):
    vm = VM(image, path, mode, efi)
    try:
        vm.wait("can> ")
        vm.wait("CAN OS "+VERSION)
        vm.wait("masaustu acik")
        expect(read32(vm,0x9A1000)==1,"Grafik masaüstü açılmadı")
        print(mode, "UEFI" if efi else "BIOS", "masaüstü açıldı",flush=True)
        return vm
    except BaseException:
        print(vm.serial()[-1000:])
        vm.close()
        raise


def session(folder, shots):
    fmt = "canos-"+VERSION+"-x86"
    iso=folder/(fmt+".iso")
    for row in (folder/"SHA256SUMS.txt").read_text().splitlines():
        hexd, name = row.split()
        expect(hashlib.sha256((folder/name).read_bytes()).hexdigest()==hexd,name)
    cat = iso.read_bytes()[22*2048:23*2048]
    expect(sum(struct.unpack("<16H",cat[:32]))%65536==0, "El Torito doğrulaması")
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        vm=start(iso,root,"iso",False)
        try:
            vm.snap(shots/"BIOS.png")
            for n in (2,3,4,1):
                key(vm, "f"+str(n))
                expect(read32(vm,0x9A1050+20)==n-1,"Kısayol F"+str(n))
                if n==4:
                    vm.snap(shots/"Sistem.png")
            key(vm,"f6")
            expect(read32(vm,0x9A1940)==0,"F6")
            vm.type("sinama\n")
            vm.wait("sinama: hepsi tamam",8)
            vm.type("edit not\n")
            time.sleep(.65)
            vm.type("can os 219")
            key(vm,"esc")
            vm.wait("kaydedildi: 10 bayt",5)
            vm.type("dosya sinama.tmp koru\nsinama\n")
            vm.wait("sinama.tmp var",6)
            vm.type("goster sinama.tmp\n")
            vm.wait("\nkoru\n",6)
            vm.type("kaydet\n")
            vm.wait("kaydedildi: 2 dosya",6)
            vm.snap(shots/"Kayit.png")
            print("F1-F4, F6, sinama, edit, dosya koruması, kaydet tamam",flush=True)
        except BaseException:
            print(vm.serial()[-1200:])
            raise
        finally:
            vm.close()
        vm=start(iso,root,"iso",True)
        try:
            vm.wait("diskten yuklendi: 2 dosya")
            vm.type("goster not\n")
            vm.wait("\ncan os 219\n",8)
            vm.snap(shots/"UEFI.png")
            print("UEFI yeniden açılışta veri doğrulandı",flush=True)
        finally:
            vm.close()
        for mode,efi,suffix in [("disk",False,"-usb.img"),("disk",True,"-usb.img"),("floppy",False,"-disket.img")]:
            vm=start(folder/(fmt+suffix),root,mode,efi)
            try:
                vm.type("surum\n")
                vm.wait("surum\nCAN OS "+VERSION,6)
            finally:
                vm.close()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("--shots",type=Path,default=Path("kontrol"))
    args=p.parse_args()
    args.shots.mkdir(exist_ok=True,parents=True)
    session(args.folder,args.shots)

