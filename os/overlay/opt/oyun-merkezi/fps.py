"""Oyunun gercek FPS'ini olcer ve gerekirse bir kez oneride bulunur. MangoHud katmani ekrana bir sey yazmadan kaydeder.
  fps.py ortam OYUN : oyun acilmadan once kurulacak degiskenler
  fps.py bitti OYUN : oyun kapaninca kaydi okur, sonucu saklar, oyun akmiyorsa daha kucuk cozunurluk onerir
Kapatmak: oyun-ayarlari.json icinde "fps_olcumu": false."""
import csv, glob, json, os, re, shlex, shutil, statistics, subprocess, sys, time
import donanim

KAYIT = os.path.expanduser("~/.config/can-os/oyun-olcum.json")
KLASOR = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "can-os/fps")
AKICI, EN_AZ_ORNEK = 60, 60      # yarim saniyede bir ornek: 60 ornek = 30 saniye oyun


def olcumler():
    try:
        with open(KAYIT, encoding="utf-8") as f: d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError): return {}


def yaz(oyun, deger):
    d = olcumler(); d[oyun] = deger
    os.makedirs(os.path.dirname(KAYIT), exist_ok=True)
    with open(KAYIT + ".yeni", "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(KAYIT + ".yeni", KAYIT)


def ortam(oyun):
    if os.environ.get("MANGOHUD") or not re.fullmatch(r"[\w-]+", oyun): return {}
    if not glob.glob("/usr/share/vulkan/implicit_layer.d/MangoHud*.json"): return {}
    gorunum = "fps_only,position=top-left" if donanim.profiller().get(oyun, {}).get("goster") else "no_display"
    if not donanim.AYAR.get("fps_olcumu", True): return {"MANGOHUD": "1", "MANGOHUD_CONFIG": gorunum} if gorunum != "no_display" else {}
    k = os.path.join(KLASOR, oyun); shutil.rmtree(k, ignore_errors=True); os.makedirs(k)
    # MangoHud kaydi ancak sure dolunca dosyaya yazar: 2. ile 6. dakika arasi olculur, daha kisa oyunlar olculmez
    return {"MANGOHUD": "1", "MANGOHUD_CONFIG": f"{gorunum},output_folder={k},autostart_log=120,log_duration=240,log_interval=500"}


def kayit_oku(yol):
    """MangoHud kaydi -> {"fps": ortanca, "dusuk": en kotu %5'in siniri, "kart": kart kullanimi %} ya da None"""
    with open(yol, encoding="utf-8", errors="replace") as f: satir = f.read().splitlines()
    bas = next((i for i, s in enumerate(satir) if s.startswith("fps,")), None)
    if bas is None: return None
    fps, kart = [], []
    for s in csv.DictReader(satir[bas:]):
        try: f = float(s["fps"])
        except (TypeError, ValueError, KeyError): continue
        if f > 0: fps.append(f)
        try: kart.append(float(s["gpu_load"]))
        except (TypeError, ValueError, KeyError): pass
    if len(fps) < EN_AZ_ORNEK: return None
    return {"fps": round(statistics.median(fps)), "dusuk": round(sorted(fps)[len(fps) // 20]), "kart": round(statistics.median(kart)) if kart else 0}


def oner(o, eski, profil, simdi, kipler):
    """("kucult", "1600x900") | ("geri", "") | None.  eski: onceki olcum; "denendi": daha once sorulan cozunurlukler"""
    boy = profil.get("boy", ""); once = eski.get("once")
    if boy and once and eski.get("otomatik") == boy and o["fps"] < once * 1.1: return "geri", ""
    kare = profil.get("kare") or AKICI
    hedef = min(AKICI, round(simdi[2]) or AKICI, kare if isinstance(kare, int) else AKICI)
    if o["fps"] >= hedef * .8: return None
    if 0 < o["kart"] < 80: return None                 # kart bosta: islemci sinirliyor, cozunurluk ise yaramaz
    g, y = (int(x) for x in boy.split("x")) if boy else simdi[:2]
    uygun = sorted((k for k in donanim.kucuk_kipler(simdi, kipler) if k[0] * k[1] < g * y), key=lambda k: -k[0] * k[1])
    if not uygun: return None
    istenen = g * y * o["fps"] / hedef
    k = next((k for k in uygun if k[0] * k[1] <= istenen), uygun[-1]); ad = f"{k[0]}x{k[1]}"
    return None if ad in eski.get("denendi", []) else ("kucult", ad)


def bitti(oyun, sor=None):
    k = os.path.join(KLASOR, oyun); eski = olcumler().get(oyun, {})
    dosya = sorted((f for f in glob.glob(k + "/*.csv") if not f.endswith("_summary.csv")), key=os.path.getsize)
    o = kayit_oku(dosya[-1]) if dosya else None
    shutil.rmtree(k, ignore_errors=True)
    if not o: return None
    profil = donanim.profiller().get(oyun, {}); _, simdi, kipler = donanim.ekran_kipleri()
    yeni = {**o, "zaman": int(time.time()), "boy": profil.get("boy") or f"{simdi[0]}x{simdi[1]}", **{a: eski[a] for a in ("denendi", "otomatik", "once") if a in eski}}
    n = oner(o, eski, profil, simdi, kipler)
    if n and n[0] == "geri":
        profil.pop("boy"); donanim.profil_yaz(oyun, profil); yeni.pop("otomatik"); yeni.pop("once")
        bildir(f"Küçük çözünürlük oyunu hızlandırmadı ({o['fps']} FPS). Eski çözünürlüğe döndüm.")
    elif n:
        yeni["denendi"] = yeni.get("denendi", []) + [n[1]]; yaz(oyun, yeni)
        if (sor or soru)(o, n[1]):
            donanim.profil_yaz(oyun, {**profil, "boy": n[1]}); yeni.update(otomatik=n[1], once=o["fps"])
    yaz(oyun, yeni)
    return yeni


def bildir(m): subprocess.run(["notify-send", "-i", "applications-games", "Oyun Merkezi", m], stderr=subprocess.DEVNULL)


def soru(o, boy):
    m = (f"Oyun yaklaşık {o['fps']} FPS çalıştı, ekran kartı tam yükteydi.\n\nBir sonraki açılışta {boy} çözünürlüğü denensin mi? "
         "Oyun hızlanır, görüntü biraz bulanıklaşır. Ekran oyundan çıkınca eski hâline döner. Hızlanmazsa kendiliğinden geri alınır.")
    try: return subprocess.run(["zenity", "--question", "--title=Oyun Merkezi", "--width=420", "--ok-label=Dene", "--cancel-label=Böyle kalsın", "--text=" + m],
                               stderr=subprocess.DEVNULL, timeout=600).returncode == 0
    except (OSError, subprocess.TimeoutExpired): return False


if __name__ == "__main__" and len(sys.argv) == 3:
    if sys.argv[1] == "ortam":
        for a, d in ortam(sys.argv[2]).items(): print(f"export {a}={shlex.quote(d)}")
    elif sys.argv[1] == "bitti": bitti(sys.argv[2])
