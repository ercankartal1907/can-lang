"""Ortak yerel motor: CAN AI gibi programlar CAN Asistan'in modelini kullansin diye.
Tek model, tek sunucu (127.0.0.1:8080). Asistan pencereye gerek duymadan acilir; bosta kalinca ya da acan program kapaninca biter.
  --model : modelin adini yazar, bir sey yuklemez."""
import json, os, signal, sys, time, urllib.request

import donanim, motor


def sec():
    import can_asistan as a
    gpus = donanim.detect_gpus(); _, ram = donanim.ram_mb(); cpus = os.cpu_count() or 2
    yol = donanim.en_uygun(a.aday_modeller(), gpus, ram, cpus)
    return (yol if yol and os.path.exists(yol) else None), gpus, ram, cpus, a


def yerlestir(meta, gpus, ram, cpus):
    """CAN AI uzun metin yollar: sigiyorsa 8192'lik baglam, sigmiyorsa Asistan'in olagan plani."""
    p = donanim.plan(meta, gpus, ram, cpus, ctx_pref=8192)
    return p if p["full_gpu"] and p["ctx"] == 8192 else donanim.plan(meta, gpus, ram, cpus)


def main():
    yol, gpus, ram, cpus, a = sec()
    if not yol: print("model yok", file=sys.stderr); return 2
    if "--model" in sys.argv: print(os.path.basename(yol)); return 0
    if motor.saglik(8080): return 0
    meta = donanim.read_gguf(yol)
    if not meta or not os.path.exists(a.SERVER) or motor.bos_port() != 8080: return 3
    dk = int(a.conf().get("bosta_dk", 5)); acan = os.getppid()
    m = motor.Motor(port=8080, idle_s=0)
    bitti = []
    for s in (signal.SIGTERM, signal.SIGINT): signal.signal(s, lambda *_: (bitti.append(1), m._dur.set()))
    p = m.baslat(yol, donanim.attempts(a.SERVER, yol, 8080, yerlestir(meta, gpus, ram, cpus)))
    if not p: print(m.son_hata, file=sys.stderr); return 4
    motor.ortak_yaz({"pid": os.getpid(), "model": yol, "plan": p})
    son, eski, sure = time.monotonic(), None, motor.Sure(dk * 60)
    try:
        while m.calisiyor and not bitti:
            m._dur.wait(5)
            n = motor.is_durumu(8080)
            if n is None or n[0] or n[1] != eski: son = time.monotonic()
            eski = n and n[1]
            if sure.doldu(time.monotonic() - son): break
            if os.getppid() != acan and not (n and n[0]): break
    finally:
        motor.ortak_sil(); m.kapat()
    return 0


if __name__ == "__main__": sys.exit(main())
