"""CAN OS dağıtımı. Python 3.10+ ve NASM. Fiziksel sürücülere erişmez."""
from pathlib import Path
import argparse
import hashlib
import re
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from can.cli import _load_module, BARE_GRANTS
from can.native.bare import build_kernel, build_image, MAX_KERNEL

B = 2048
VERSION = re.search(r'let OS_SURUM = "([\d.]+)"', (ROOT/"kernel/gui.can").read_text("utf8"))[1]


def hybrid(kernel):
    """Use the same prebuilt BIOS, FAT16 and EFI sectors as the in-OS installer."""
    src = (ROOT / "kernel/kurulum_veri.can").read_text("utf8")
    val = {key: int(n) for key, n in re.findall(r"let KV_(\w+) = (\d+)", src)}
    lba = [int(n) for n in re.findall(r"return (\d+)\s+end", src.split("fn kv_hex")[0])]
    data = [bytes.fromhex(h) for h in re.findall(r'return "([a-f0-9]{1024})"', src)]
    if len(lba) != len(data) or len(data) != val["SAYI"] or len(set(lba)) != len(lba):
        raise ValueError("Eksik kurulum sektörü")
    out = bytearray(10*1024*1024)
    for sector, block in zip(lba, data):
        if not 0 <= sector < len(out)//512:
            raise ValueError("Sektör sınırı")
        out[sector*512:(sector+1)*512] = block
    if (val["KERNEL_SEKTOR"]*512 != MAX_KERNEL or len(kernel)>MAX_KERNEL
        or val["ESP_LBA"] != 4096 or val["KERNEL_LBA"] != 64
        or val["ARKA_LBA"]-val["YUVA_LBA"] != val["KERNEL_SEKTOR"]):
        raise ValueError("Beklenmeyen kurulum düzeni")
    for sector in (val["KERNEL_LBA"], val["YUVA_LBA"]):
        p = sector*512
        if p+MAX_KERNEL>len(out) or any(out[p:p+MAX_KERNEL]):
            raise ValueError("Çekirdek alanı dolu")
        out[p:p+len(kernel)] = kernel
    if out[510:512]!=b"\x55\xaa" or b"BOOTX64 EFI" not in out[4096*512:]:
        raise ValueError("Eksik önyükleyici")
    return bytes(out)


def both(n, kind="I"):
    return struct.pack("<"+kind,n) + struct.pack(">"+kind,n)


def record(name, sector, size, directory=False):
    ts = bytes([126,12,24,0,0,0,0])
    fields = (b"\0\0" + both(sector) + both(size) + ts + bytes([2 if directory else 0,0,0])
              + both(1, "H") + bytes([len(name)]) + name)
    if len(fields)%2:
        fields += b"\0"
    return bytes([len(fields)]) + fields[1:]


def iso9660(floppy, esp):
    """ISO 9660 / El Torito. 1.44 MiB floppy emulation and EFI no-emulation."""
    if len(floppy)!=1474560 or len(esp)!=8388608:
        raise ValueError("Açılış imajı boyutu")
    # descriptors 16..18, path tables 19..20, root 21, catalog 22, images 23+
    bios = 23
    efi = bios + len(floppy)//B
    count = efi + len(esp)//B
    vol = bytearray(count*B)
    def put(sector, payload):
        pos=sector*B
        vol[pos:pos+len(payload)] = payload
    def path(endian):
        return struct.pack(endian+"BBIHBB",1,0,21,1,0,0)
    p = bytearray(B)
    p[:7] = b"\x01CD001\x01"
    p[8:40] = b"CAN OS".ljust(32)
    p[40:72] = ("CAN_OS_"+VERSION.replace(".","_")).encode().ljust(32)
    p[80:88] = both(count)
    p[120:132] = both(1,"H")+both(1,"H")+both(B,"H")
    p[132:140] = both(10)
    p[140:144] = struct.pack("<I",19)
    p[148:152] = struct.pack(">I",20)
    p[156:190] = record(b"\0",21,B,True)
    p[190:813] = b" " * 623
    p[574:580] = b"CAN OS"
    p[813:881] = (b"2026122400000000\0"*2 + b"0000000000000000\0"*2)
    p[881] = 1
    put(16,p)
    put(17,b"\0CD001\x01"+b"EL TORITO SPECIFICATION".ljust(64,b"\0")+struct.pack("<I",22))
    put(18,b"\xffCD001\x01")
    put(19,path("<"))
    put(20,path(">"))
    put(21,record(b"\0",21,B,True)+record(b"\1",21,B,True)+
        record(b"BIOS.IMG;1",bios,len(floppy))+record(b"BOOT.CAT;1",22,B)+
        record(b"EFI.IMG;1",efi,len(esp)))
    cat = bytearray(B)
    cat[0]=1
    cat[4:10]=b"CAN OS"
    cat[30:32]=b"\x55\xaa"
    struct.pack_into("<H",cat,28,(-sum(struct.unpack("<16H",cat[:32]))) & 65535)
    struct.pack_into("<BBHBBHI",cat,32,0x88,2,0,0,0,1,bios)
    struct.pack_into("<BBH",cat,64,0x91,0xef,1)
    struct.pack_into("<BBHBBHI",cat,96,0x88,0,0,0,0,len(esp)//512,efi)
    put(22,cat)
    put(bios,floppy)
    put(efi,esp)
    return bytes(vol)


def main():
    par=argparse.ArgumentParser(description=__doc__)
    par.add_argument("-o", "--output", type=Path, default=ROOT/"dist")
    folder=par.parse_args().output
    folder.mkdir(parents=True, exist_ok=True)
    mod=_load_module(ROOT/"kernel/ana_gui.can", BARE_GRANTS)
    kernel=build_kernel(mod,BARE_GRANTS)
    print("Çekirdek",len(kernel),"/",MAX_KERNEL,flush=True)
    fd=build_image(mod,BARE_GRANTS,kernel=kernel)
    usb=hybrid(kernel)
    # The El Torito FAT volume starts at logical sector 0, not HDD LBA 4096.
    esp=bytearray(usb[4096*512:])
    struct.pack_into("<I", esp, 28, 0)
    cd=iso9660(fd,esp)
    prefix="canos-"+VERSION+"-x86"
    lines=[]
    for suffix,data in ((".iso",cd),("-usb.img",usb),("-disket.img",fd)):
        name=prefix+suffix
        (folder/name).write_bytes(data)
        line=hashlib.sha256(data).hexdigest()+"  "+name
        print(line)
        lines.append(line)
    template=(ROOT/"tools/baslat.bat.in").read_text("ascii")
    (folder/"CAN_OS_Baslat.bat").write_text(template.replace("@VERSION@", VERSION).replace("@SHA256@",lines[0].split()[0]),encoding="ascii",newline="\r\n")
    (folder/"SHA256SUMS.txt").write_text("\n".join(lines)+"\n",encoding="ascii")


if __name__=="__main__":
    main()

