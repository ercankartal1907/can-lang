"""`can test [dosya ya da klasör...]` (2.18.18, karar 0143): CAN programlarını sınar, sonunda "N geçti, M kaldı" yazar.

- *_test.can: adı `test_` ile başlayan, parametresiz, mantıksal döndüren her işlev bir sınamadır (doğru = geçti).
- .md: ```can bloğu ve hemen ardındaki ```text bloğu bir sınamadır (text = beklenen çıktı). Ardında ```text olmayan blok atlanır.
- ad.can yanında ad.beklenen varsa programın çıktısı onunla karşılaştırılır; ad.girdi varsa satır_oku oradan okur."""
from __future__ import annotations

import re
import sys
from pathlib import Path

from .engine import PROGRAM_STEPS, run_program
from .errors import CANError, shown

_BLOK = re.compile(r"```can\n(.*?)```(?:\s*```text\n(.*?)```)?", re.S)
_TEST = re.compile(r"^(?:fn|fonksiyon)\s+(test_\w*)\s*\(\s*\)\s*:\s*(?:mantıksal|bool|boolean)\s*$", re.M)


def _calistir(kaynak: str, kok: Path, girdi=()) -> tuple:
    """(çıktı metni, hata ya da None)"""
    satirlar, okunan = [], iter(girdi)

    def oku():
        try: return next(okunan)
        except StopIteration: raise CANError("girdi bitti") from None
    try:
        run_program(kaynak, frozenset({"console.write", "console.read"}), sandbox=kok / ".can_sandbox", output=lambda s: satirlar.append(str(s)), root=kok,
                    reader=oku, prompt_sink=lambda s: None, max_steps=PROGRAM_STEPS)
    except CANError as exc: return "\n".join(satirlar), shown(exc)
    return "\n".join(satirlar), None


def _fark(beklenen: str, cikti: str, hata) -> str | None:
    if hata: cikti = "\n".join(filter(None, (cikti, f"HATA: {hata}")))
    beklenen, cikti = beklenen.rstrip(), cikti.rstrip()
    if beklenen == cikti: return None
    b, c = beklenen.split("\n"), cikti.split("\n")
    n = next((i for i in range(max(len(b), len(c))) if i >= len(b) or i >= len(c) or b[i] != c[i]))
    return f"{n + 1}. satırda beklenen {b[n] if n < len(b) else '(yok)'!r}, gelen {c[n] if n < len(c) else '(yok)'!r}"


def sina(yol: Path):
    """Dosyadaki sınamalar: (ad, None ya da neden kaldığı)."""
    metin = yol.read_text(encoding="utf-8")
    if yol.suffix == ".md":
        for n, (kod, beklenen) in enumerate(((m[1], m[2]) for m in _BLOK.finditer(metin) if m[2] is not None), 1):
            yield f"{yol.name} #{n}", _fark(beklenen, *_calistir(kod, yol.resolve().parent))
        return
    beklenen, girdi = yol.with_suffix(".beklenen"), yol.with_suffix(".girdi")
    if beklenen.exists():
        satirlar = girdi.read_text(encoding="utf-8").splitlines() if girdi.exists() else ()
        yield yol.name, _fark(beklenen.read_text(encoding="utf-8"), *_calistir(metin, yol.resolve().parent, satirlar))
    for ad in _TEST.findall(metin):
        cikti, hata = _calistir(f'{metin}\nyazdır("")\nyazdır({ad}())\n', yol.resolve().parent)
        yield f"{yol.name} {ad}", hata or (None if cikti.endswith("True") else "yanlış döndü")


def main(argv: list) -> int:
    yollar = []
    for a in argv or ["."]:
        yol = Path(a)
        if yol.is_dir(): yollar += sorted(p for p in yol.rglob("*") if p.name.endswith((".md", "_test.can")) or p.suffix == ".can" and p.with_suffix(".beklenen").exists())
        elif yol.exists(): yollar.append(yol)
        else:
            print(f"Dosya bulunamadı: {a}", file=sys.stderr)
            return 2
    gecen = kalan = 0
    for yol in yollar:
        for ad, neden in sina(yol):
            if neden is None: gecen += 1
            else: kalan += 1
            print(f"{'✓' if neden is None else '✗'} {ad}" + (f": {neden}" if neden else ""))
    print(f"{gecen} geçti, {kalan} kaldı")
    return 1 if kalan or not gecen else 0
