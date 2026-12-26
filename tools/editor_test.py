"""QEMU. 256 KiB belge, fare ve silme onayı. Geçici veri diski."""
from kabul import start, expect, key, read32, VERSION
from pathlib import Path
import sys
import tempfile
import time

from tests.test_disk import make_image


def click(vm,x,y):
    for _ in range(12):
        dx=x-read32(vm,0x700)
        dy=y-read32(vm,0x704)
        if abs(dx)+abs(dy)<3:
            break
        vm.hmp(f"mouse_move {max(-85,min(dx,85))} {max(-85,min(dy,85))}")
        time.sleep(.11)
    expect(abs(dx)+abs(dy)<3,(dx,dy))
    vm.hmp("mouse_button 1")
    time.sleep(.32)
    vm.hmp("mouse_button 0")
    time.sleep(.34)


def run(image):
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        content=b"0123456789abcde\n"*16384
        disk=make_image([("buyuk",content),("silinecek",b"not")],seq=1)
        (root/"veri.img").write_bytes(disk.ljust(1048576,b"\0"))
        vm=start(image,root,"iso",False)
        try:
            vm.wait("diskten yuklendi: 2 dosya")
            key(vm,"f6")
            vm.type("edit buyuk\n")
            time.sleep(1.3)
            expect(read32(vm,0x9BF000)==len(content),"Editör uzunluğu")
            expect(read32(vm,0x9CFFE8)==800,"Görüntü genişliği")
            expect(read32(vm,0x93FFFC)==int.from_bytes(content[-4:],"little"),"Son baytlar")
            key(vm,"f10")
            time.sleep(.4)
            key(vm,"f2")
            click(vm,220,149)
            expect(read32(vm,0x9A103C)==1,"Seçim")
            click(vm,244,360)
            expect(read32(vm,0x9A132C)==1,"Silme onayı")
            click(vm,226,152)
            expect(read32(vm,0x9A132C)==999,"İptal")
            click(vm,244,360)
            click(vm,244,360)
            vm.type("goster silinecek\n")
            vm.wait("dosya yok",5)
            print("256 KiB belge, fare, iptal ve silme onayı tamam")
        except BaseException:
            print(vm.serial()[-850:])
            raise
        finally:
            vm.close()

if __name__=="__main__":
    run(Path(sys.argv[1])/("canos-"+VERSION+"-x86.iso"))

