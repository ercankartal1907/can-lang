"""Marka Paketi: logo, renkler, yazi tipi, ses. Sunum, video ve kapak ayni markayi kullanir. Dosya: ~/.config/canos-yapim/marka.json"""
import json, os, re
from dataclasses import dataclass, field, asdict

_RENK = re.compile(r"^#[0-9a-fA-F]{6}$")


@dataclass
class Marka:
    ad: str = ""
    logo: "str | None" = None
    renkler: list = field(default_factory=lambda: ["#ff7a00", "#0b1f3a"])
    yazi_tipi: str = "DejaVu Sans"
    ses: "str | None" = None

    def __post_init__(self):
        for r in self.renkler:
            if not isinstance(r, str) or not _RENK.match(r):
                raise ValueError(f"Geçersiz renk: {r!r} (#rrggbb olmalı)")


def _yol():
    kok = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(kok, "canos-yapim", "marka.json")


def yukle():
    yol = _yol()
    try:
        with open(yol, encoding="utf-8") as f:
            return Marka(**json.load(f))
    except FileNotFoundError:
        return Marka()
    except (ValueError, TypeError, OSError):
        try:
            os.replace(yol, yol + ".bozuk")
        except OSError:
            pass
        return Marka()


def kaydet(m):
    Marka(**asdict(m))  # gecersiz renk burada ValueError verir
    yol = _yol()
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    gecici = yol + ".yeni"
    with open(gecici, "w", encoding="utf-8") as f:
        json.dump(asdict(m), f, ensure_ascii=False, indent=1)
    os.replace(gecici, yol)
