"""Ilk acilista model onerisi: donanima gore secer, KULLANICI ONAYIYLA indirir (devam eder), sha256 dogrular."""
import hashlib, json, os, shutil, urllib.request
import donanim

KATALOG = "/etc/can-asistan/modeller.json"
HEDEF = os.path.expanduser("~/CAN-Asistan")


def katalog(yol=KATALOG):
    return json.load(open(yol, encoding="utf-8"))["modeller"]


def kapasite(gpus, ram_toplam_mb):
    """Oneri, o an acik programlara gore degil bilgisayarin kendisine gore verilir. RAM'de sisteme ve tarayiciya 2,5 GB kalir."""
    return [dict(g, free_mb=g["total_mb"]) for g in gpus], max(0, ram_toplam_mb - 2500)


def oner(kat, gpus, ram_avail_mb, cpus, disk_bos=None):
    """Tamamen ekran kartina sigan en buyuk model; ekran karti yoksa RAM'e rahat sigan en buyuk (en cok 7B, CPU'da 14B+ cok yavas)."""
    best = None
    for m in kat:
        meta = dict(layers=m["katman"], emb=m["emb"], heads=m["heads"], key_len=m.get("key_len"), kv_heads=m["kv_heads"], ctx_train=32768, size_mb=m["boyut"] / donanim.MB)
        p = donanim.plan(meta, gpus, ram_avail_mb, cpus)
        if disk_bos is not None and m["boyut"] * 1.05 > disk_bos: continue
        if (gpus and p["full_gpu"] and p["ok"]) or (not gpus and p["ok"] and m["boyut"] < 6e9 and m["boyut"] * 1.6 < ram_avail_mb * donanim.MB):
            best = m
    return best or (kat[0] if (disk_bos is None or kat[0]["boyut"] < disk_bos) else None)


def url(m): return f"https://huggingface.co/{m['repo']}/resolve/main/{m['dosya']}"


def ozet(m, opener=urllib.request.urlopen):
    """Dosyanin sha256'si: listede yoksa Hugging Face'in kendi dosya kaydindan (boyut listedekiyle ayni olmali)."""
    if m.get("sha256"): return m["sha256"]
    for d in json.load(opener(urllib.request.Request(f"https://huggingface.co/api/models/{m['repo']}/tree/main"), timeout=30)):
        if d.get("path") == m["dosya"] and d.get("size") == m["boyut"]: return d["lfs"]["oid"]
    raise IOError("Dosya kaynakta degismis ya da yok.")


def indir(m, hedef=HEDEF, ilerleme=lambda b, t: None, opener=urllib.request.urlopen):
    """Yarim kalani surdurur (.part). Bitince sha256 tutmazsa dosyayi siler ve hata verir. Dosya yolunu dondurur."""
    beklenen = ozet(m, opener)
    os.makedirs(hedef, exist_ok=True)
    son, part = os.path.join(hedef, m["dosya"]), os.path.join(hedef, m["dosya"] + ".part")
    have = os.path.getsize(part) if os.path.exists(part) else 0
    req = urllib.request.Request(url(m), headers={"Range": f"bytes={have}-"} if have else {})
    r = opener(req, timeout=60)
    if have and getattr(r, "status", 200) != 206: have = 0   # sunucu devam etmedi: bastan
    with open(part, "ab" if have else "wb") as f:
        n = have
        while True:
            b = r.read(1 << 20)
            if not b: break
            f.write(b); n += len(b); ilerleme(n, m["boyut"])
    h = hashlib.sha256()
    with open(part, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    if os.path.getsize(part) != m["boyut"] or h.hexdigest() != beklenen:
        os.remove(part); raise IOError("Indirilen dosya dogrulanamadi (boyut/sha256 tutmadi), silindi.")
    os.replace(part, son)
    return son


def disk_bos(yol=HEDEF):
    p = yol
    while not os.path.exists(p): p = os.path.dirname(p) or "/"
    return shutil.disk_usage(p).free
