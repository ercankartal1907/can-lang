"""CAN Asistan: donanim algilama ve modeli donanima yerlestirme. Saf mantik, ekran yok, bagimlilik yok.
Buradaki bellek rakamlari TAHMINDIR (GGUF basligindan hesaplanir); gercek olcum icin README'deki komutlara bak."""
import glob, os, re, struct, subprocess

MB = 1048576
OVERHEAD_MB = 600          # GPU basina: surucu + masaustu + hesap tamponu (-ub 256 ile)
KV_BYTES = {"f16": 2.0, "q8_0": 34 / 32}
_T = {0: "<B", 1: "<b", 2: "<H", 3: "<h", 4: "<I", 5: "<i", 6: "<f", 7: "<?", 10: "<Q", 11: "<q", 12: "<d"}


def _skip(f, t):
    if t in _T: f.seek(struct.calcsize(_T[t]), 1)
    elif t == 8: f.seek(struct.unpack("<Q", f.read(8))[0], 1)
    elif t == 9:
        et, n = struct.unpack("<IQ", f.read(12))
        if et in _T: f.seek(n * struct.calcsize(_T[et]), 1)
        else:
            for _ in range(n): _skip(f, et)
    else: raise ValueError("bilinmeyen GGUF tipi")


def _read(f, t):
    if t in _T: return struct.unpack(_T[t], f.read(struct.calcsize(_T[t])))[0]
    if t == 8: return f.read(struct.unpack("<Q", f.read(8))[0]).decode("utf-8", "replace")
    if t == 9:
        et, n = struct.unpack("<IQ", f.read(12))
        if et in _T and n <= 4096: return [_read(f, et) for _ in range(n)]
        f.seek(-12, 1); _skip(f, 9); return None
    raise ValueError("bilinmeyen GGUF tipi")


def model_boyutu_mb(path):
    """Parcali model (-00001-of-00003.gguf) ise tum parcalari toplar."""
    m = re.match(r"(.*)-\d{5}-of-(\d{5})\.gguf$", path)
    if m:
        return sum(os.path.getsize(p) for p in glob.glob(m.group(1) + "-*-of-" + m.group(2) + ".gguf")) / MB
    return os.path.getsize(path) / MB


def read_gguf(path):
    """Sadece GGUF basligini okur (birkac KB); model belleğe alinmaz. Okunamazsa None."""
    need = {"block_count": "layers", "embedding_length": "emb", "attention.head_count": "heads",
            "attention.head_count_kv": "kv_heads", "context_length": "ctx_train", "attention.key_length": "key_len"}
    meta = {"size_mb": model_boyutu_mb(path), "arch": None}
    try:
        with open(path, "rb") as f:
            if f.read(4) != b"GGUF": return None
            _ver, _nt, nkv = struct.unpack("<IQQ", f.read(20))
            for _ in range(nkv):
                key = f.read(struct.unpack("<Q", f.read(8))[0]).decode("utf-8", "replace")
                if key.startswith("tokenizer."): break             # mimari bilgisi sozlukten once yazilir; sozluk uzun
                t = struct.unpack("<I", f.read(4))[0]
                want = None
                if meta["arch"] and key.startswith(meta["arch"] + "."):
                    want = need.get(key[len(meta["arch"]) + 1:])
                if key == "general.architecture" or want:
                    v = _read(f, t)
                    if key == "general.architecture": meta["arch"] = v
                    else: meta[want] = max(v) if isinstance(v, list) else v
                else:
                    _skip(f, t)
                if meta["arch"] and all(k in meta for k in need.values()): break
    except Exception:
        return None
    if not all(meta.get(k) for k in ("layers", "emb", "heads")): return None
    meta.setdefault("kv_heads", meta["heads"]); meta.setdefault("ctx_train", 8192)
    return meta


def parse_nvidia_smi(text):
    gpus = []
    for line in text.strip().splitlines():
        p = [x.strip() for x in line.split(",")]
        if len(p) >= 3 and p[1].isdigit() and p[2].isdigit():
            gpus.append({"name": p[0], "total_mb": int(p[1]), "free_mb": int(p[2]), "kind": "nvidia"})
    return gpus


def detect_gpus(sysroot="/sys"):
    """Ayrik (kendi bellegi olan) ekran kartlari. Tumlesik ekran karti (iGPU) ortak RAM kullanir; islemci yolu daha hafif ve guvenli, sayilmaz."""
    gpus = []
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,memory.free", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5).stdout
        gpus += parse_nvidia_smi(out)
    except Exception:
        pass
    for dev in sorted(glob.glob(os.path.join(sysroot, "class/drm/card[0-9]/device"))):
        try:
            if open(dev + "/vendor").read().strip() != "0x1002": continue
            tot = int(open(dev + "/mem_info_vram_total").read()) // MB
            used = int(open(dev + "/mem_info_vram_used").read()) // MB
        except Exception:
            continue
        if tot >= 3072:   # daha kucuk bellek = APU'nun ayrilmis payi, ortak RAM
            gpus.append({"name": "AMD " + os.path.basename(os.path.dirname(dev)), "total_mb": tot, "free_mb": tot - used, "kind": "amd"})
    return gpus


def ram_mb(meminfo="/proc/meminfo"):
    tot = avail = 0
    try:
        for l in open(meminfo):
            if l.startswith("MemTotal"): tot = int(l.split()[1]) // 1024
            elif l.startswith("MemAvailable"): avail = int(l.split()[1]) // 1024
    except Exception:
        pass
    return tot, avail


def bellek_dar(meminfo="/proc/meminfo"):
    """Bos RAM cok mu azaldi? Oyleyse bosta duran model suresi dolmadan indirilir."""
    tot, avail = ram_mb(meminfo)
    return bool(tot) and avail < max(900, tot * 0.1)


def vram_dar(gpus=None):
    """Baska bir program ekran kartini doldurmus mu? Model kendi basina bu kadar doldurmaz (plan pay birakir)."""
    return any(g["free_mb"] < g["total_mb"] * 0.06 for g in (detect_gpus() if gpus is None else gpus))


def kv_mb_per_token_layer(meta, kvq):
    return 2 * meta["kv_heads"] * (meta.get("key_len") or meta["emb"] / meta["heads"]) * KV_BYTES[kvq] / MB


def plan(meta, gpus, ram_avail_mb, cpus, ctx_pref=4096, kvq="q8_0"):
    """Modeli bu donanima yerlestirir: kac katman GPU'da, baglam boyu, is parcacigi sayisi. Tum MB degerleri tahmin."""
    L, size = meta["layers"], meta["size_mb"]
    per_layer = size / (L + 1)                              # +1: cikis katmani
    kvl = kv_mb_per_token_layer(meta, kvq)
    ctx_max = max(1024, min(8192, int(meta["ctx_train"])))
    use = [g for g in gpus if g["free_mb"] >= 1500]
    budget = sum(g["free_mb"] - OVERHEAD_MB for g in use) * 0.92
    notes = []

    def fit(ctx):
        per = per_layer + kvl * ctx
        return int(min(L + 1, budget // per)) if use and per > 0 else 0

    ctx = min(ctx_pref, ctx_max); n = fit(ctx)
    if use:
        if n < L + 1:                                       # tam sigmiyor: once baglami kucult, sonra katman birak
            for c in (2048, 1024):
                if c < ctx and fit(c) == L + 1: ctx, n = c, L + 1; notes.append(f"Bağlam {c} yapıldı: model tamamen ekran kartına sığsın diye.")
                if n == L + 1: break
        elif ctx_max >= 8192 and ctx_pref >= 8192 and budget - (per_layer + kvl * 8192) * (L + 1) > 1536:
            ctx = 8192
    if not use: n = 0
    full = n >= L + 1
    gpu_layers = min(n, L)
    cpu_layers = L + 1 - min(n, L + 1)
    if not use: notes.append("Ayrık ekran kartı yok ya da boş belleği 1,5 GB'tan az: işlemci (CPU) ile çalışacak.")
    elif not full and n == 0: notes.append("Ekran kartı belleği bu model için çok az: işlemci (CPU) ile çalışacak.")
    elif not full: notes.append(f"Model sığmıyor: {gpu_layers}/{L} katman ekran kartında, kalanı RAM'de (daha yavaş).")
    if cpu_layers and ctx > 2048 and (not use or n < L // 2): ctx = 2048   # CPU'da uzun baglam hem yavas hem RAM yer
    ram_need = cpu_layers * per_layer + kvl * ctx * cpu_layers + 600
    ok = ram_need <= ram_avail_mb * 0.85 if ram_avail_mb else True
    if not ok:
        ctx = 1024; notes.append(f"UYARI: ~{ram_need:.0f} MB RAM gerekir, boş RAM {ram_avail_mb} MB. Daha küçük model ya da daha çok sıkıştırılmış (Q4) sürüm seç.")
    ts = None
    if len(use) > 1:
        ts = [max(1, int(g["free_mb"] - OVERHEAD_MB)) for g in use]
    gpu_need = (min(n, L + 1) * (per_layer + kvl * ctx) + OVERHEAD_MB * len(use)) if use and n else 0
    cpus = max(1, cpus)
    threads = 2 if (full and not cpu_layers) else max(1, min(cpus - 1 if cpus > 1 else 1, max(4, cpus // 2)))
    return {"ngl": 99 if full else gpu_layers, "ctx": ctx, "kvq": kvq, "fa": kvq != "f16", "ts": ts, "threads": threads,
            "ok": ok, "full_gpu": full, "gpu_mb_est": round(gpu_need), "ram_mb_est": round(ram_need if cpu_layers else 600),
            "gpus": [g["name"] for g in use], "notes": notes}


def server_args(server, model, port, p):
    a = [server, "-m", model, "-c", str(p["ctx"]), "-ngl", str(p["ngl"]), "-np", "1", "-ub", "256", "-t", str(p["threads"]),
         "--host", "127.0.0.1", "--port", str(port),
         "--reasoning-budget", "0",   # dusunen modeller (Qwen3 gibi) cevabi sessizce bekletmesin
         "--cache-ram", "0", "--no-webui"]   # sunucu eski sohbetleri RAM'de tutmasin (varsayilani 8 GB'a kadar)
    if p["fa"]: a += ["-fa", "on", "--cache-type-k", p["kvq"], "--cache-type-v", p["kvq"]]
    if p["ts"]: a += ["-ts", ",".join(str(x) for x in p["ts"])]
    return a


def attempts(server, model, port, p):
    """Sirayla denenecek komutlar: 1) plan, 2) sikistirilmamis KV/flash-attn'siz, 3) sadece CPU. Biri acilinca digerleri denenmez."""
    out = [(p, server_args(server, model, port, p))]
    p2 = dict(p, fa=False, kvq="f16"); out.append((p2, server_args(server, model, port, p2)))
    if p["ngl"] > 0:
        p3 = dict(p2, ngl=0, ts=None, ctx=min(p["ctx"], 2048)); out.append((p3, server_args(server, model, port, p3)))
    return out


def en_uygun(paths, gpus, ram_avail_mb, cpus):
    """Birden cok .gguf varsa: kullanicinin kendi 'can_macro' modeli once; yoksa donanima tamamen sigan en buyuk, o yoksa en kucuk."""
    if not paths: return None
    own = [p for p in paths if "can_macro" in os.path.basename(p)]
    if own: return sorted(own)[0]
    scored = []
    for p in paths:
        m = read_gguf(p)
        if not m: continue
        pl = plan(m, gpus, ram_avail_mb, cpus)
        scored.append((pl["ok"] and (pl["full_gpu"] or not gpus), m["size_mb"], p))
    if not scored: return sorted(paths)[0]
    good = [s for s in scored if s[0]]
    return max(good)[2] if good else min(scored, key=lambda s: s[1])[2]
