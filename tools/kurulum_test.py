"""Yalnız test süresince oluşturulan 70 MiB sanal disklerde kurulum sınaması."""
from pathlib import Path
import tempfile
import sys
from kabul import start, expect, VERSION, key
import time
import hashlib


def run(image):
    for windows in (False, True):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            disk=root/"veri.img"
            with disk.open("xb") as f:
                f.truncate(70*1024*1024)
                if windows:
                    f.seek(450)
                    f.write(b"\x07")
                    f.seek(454)
                    f.write((2048).to_bytes(4,"little")+(69*2048).to_bytes(4,"little"))
                    f.seek(510)
                    f.write(b"\x55\xaa")
                    f.seek(1048576)
                    f.write(b"test-file-123")
            before=hashlib.sha256(disk.read_bytes()).digest()
            vm=start(image,root,"iso",False)
            try:
                key(vm,"f6")
                vm.type("kurulum ")
                for k in "evet":
                    vm.hmp("sendkey shift-"+k+" 45")
                    time.sleep(.15)
                vm.type("\n")
                vm.wait("kurulum EVET\n",4)
                if windows:
                    vm.wait("REDDEDILDI",8)
                else:
                    vm.wait("kurulum tamam",150)
                    vm.type("dosya not saglam\nkaydet\n")
                    vm.wait("kaydedildi: 1 dosya",10)
            except BaseException:
                print(vm.serial()[-900:])
                raise
            finally:
                vm.close()
            if windows:
                expect(before==hashlib.sha256(disk.read_bytes()).digest(),"Test diski değişti")
                print("MBR 07 tanındı, sanal disk baytları korundu")
            else:
                for efi in (False,True):
                    vm=start(disk,root,"disk",efi)
                    try:
                        vm.wait("diskten yuklendi: 1 dosya",8)
                        vm.type("goster not\n")
                        vm.wait("\nsaglam\n",8)
                        print("Kurulu sistem ve dosya tamam")
                    finally:
                        vm.close()

if __name__=="__main__":
    run(Path(sys.argv[1])/("canos-"+VERSION+"-x86.iso"))

