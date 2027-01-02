"""CAN Studio belge güvenliği (2.18.6, karar 0131): açma/kaydetme/kurtarma mantığı. Tkinter gerektirmez, bu yüzden testlidir.

- ac(): dosya okunamazsa belge değişmez (eskiden yol önce atanıp editör silindiği için Ctrl+S dosyayı boşaltabilirdi).
- kaydet(): aynı dizinde geçici dosyaya yazar, diske zorlar, sonra os.replace ile değiştirir (yarım dosya kalmaz); kip bitleri korunur.
  Dosya, açıldığından beri dışarıdan değiştiyse DiskteDegisti verir; çağıran kullanıcıya sorar, onaylarsa zorla=True ile yeniden dener.
- Kurtarma: kaydedilmemiş metin düzenli aralıkla `~/.local/state/can-studio/` altına yazılır (yalnızca değiştiyse, tek küçük dosya);
  temiz kayıt/çıkışta silinir. Çökme sonrası açılışta, sahibi artık çalışmayan süreçlerin dosyaları bulunur.
Sınırlar: özel ACL/genişletilmiş öznitelikler ve sabit bağlantılar yeni dosyada korunmaz; 2 MB üstü metin kurtarmaya yazılmaz."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from pathlib import Path

MAX_KURTARMA_BAYT = 2_000_000


class BelgeHatasi(Exception):
    """Kullanıcıya olduğu gibi gösterilebilecek açma/kaydetme hatası."""


class DiskteDegisti(BelgeHatasi):
    """Dosya açıldığından/kaydedildiğinden beri başka biri tarafından değiştirilmiş."""


def _ozet(metin: str) -> str:
    return hashlib.sha256(metin.encode("utf-8")).hexdigest()


class Belge:
    def __init__(self, metin: str = ""):
        self.yol = None
        self.kayitli = metin

    def degisti_mi(self, metin: str) -> bool:
        return metin != self.kayitli

    def yeni(self, metin: str = "") -> None:
        self.yol, self.kayitli = None, metin

    def ornek_olarak(self, metin: str) -> None:
        """Hazır örnek: dosya yolu yok (kaydedilmiş dosyanın üstüne yazılmaz), değişmemiş sayılır."""
        self.yeni(metin)

    def ac(self, yol) -> str:
        yol = Path(yol)
        try:
            metin = yol.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raise BelgeHatasi(f"{yol.name} UTF-8 metin değil; Studio yalnızca metin dosyası açar.") from None
        except OSError as exc:
            raise BelgeHatasi(f"{yol.name} açılamadı: {exc.strerror or exc}") from None
        self.yol, self.kayitli = yol.resolve(), metin  # başarılı okumadan SONRA değişir
        return metin

    def _diskte(self):
        try:
            return self.yol.read_text(encoding="utf-8")
        except FileNotFoundError:
            return None
        except (OSError, UnicodeError):
            return ""  # okunamayan ama var olan dosya: değişmiş say

    def kaydet(self, metin: str, yol=None, zorla: bool = False) -> Path:
        hedef = Path(yol).resolve() if yol is not None else self.yol
        if hedef is None:
            raise BelgeHatasi("Kaydedilecek dosya adı yok.")
        ayni_dosya = self.yol is not None and hedef == self.yol
        if ayni_dosya and not zorla:
            suan = self._diskte()
            if suan is None:
                raise DiskteDegisti("Dosya diskten silinmiş.")
            if _ozet(suan) != _ozet(self.kayitli):
                raise DiskteDegisti("Dosya açıldıktan sonra başka bir yerde değişmiş.")
        elif not ayni_dosya and not zorla and hedef.exists():
            raise DiskteDegisti(f"{hedef.name} zaten var.")
        gecici = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=hedef.parent, prefix=".can-studio-", suffix=".tmp",
                                             delete=False, newline="") as f:
                gecici = Path(f.name)
                f.write(metin)
                f.flush()
                os.fsync(f.fileno())
            if hedef.exists():
                os.chmod(gecici, hedef.stat().st_mode & 0o7777)
            os.replace(gecici, hedef)
            gecici = None
        except OSError as exc:
            raise BelgeHatasi(f"Kaydedilemedi: {exc.strerror or exc}") from None
        finally:
            if gecici is not None:
                try:
                    gecici.unlink()
                except OSError:
                    pass
        self.yol, self.kayitli = hedef, metin
        return hedef


def satir_numarasi(girdi, satir_sayisi: int):
    """Ctrl+G kutusuna yazılandan 1..satir_sayisi arasında satır; geçersizse None (üst sınırı aşan sayı son satıra gider)."""
    try:
        n = int(str(girdi).strip())
    except ValueError:
        return None
    if n < 1 or satir_sayisi < 1:
        return None
    return min(n, satir_sayisi)


class Kurtarma:
    """Kaydedilmemiş metin için küçük dosya. Her Studio süreci kendi dosyasını (pid ile) yazar."""

    def __init__(self, klasor=None, pid=None):
        taban = Path(klasor) if klasor else Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "can-studio"
        self.klasor, self.pid = taban, pid if pid is not None else os.getpid()
        self.son_ozet = None

    @property
    def dosya(self) -> Path:
        return self.klasor / f"kurtarma-{self.pid}.json"

    def yaz(self, yol, metin: str) -> bool:
        """Değişmemişse (ve zaten yazılmışsa) hiçbir şey yapmaz. Hata olursa sessizce False: kurtarma asla Studio'yu durdurmaz."""
        if len(metin.encode("utf-8")) > MAX_KURTARMA_BAYT:
            return False
        ozet = _ozet(f"{yol}\0{metin}")
        if ozet == self.son_ozet:
            return False
        try:
            self.klasor.mkdir(parents=True, exist_ok=True)
            os.chmod(self.klasor, 0o700)
            gecici = self.dosya.with_suffix(".tmp")
            gecici.write_text(json.dumps({"pid": self.pid, "yol": str(yol) if yol else None, "zaman": int(time.time()), "metin": metin}), encoding="utf-8")
            os.chmod(gecici, 0o600)
            os.replace(gecici, self.dosya)
        except OSError:
            return False
        self.son_ozet = ozet
        return True

    def temizle(self) -> None:
        self.son_ozet = None
        try:
            self.dosya.unlink()
        except OSError:
            pass

    def yetimler(self) -> list:
        """Artık çalışmayan süreçlerden kalan kurtarma kayıtları (en yeni önce): [{'dosya','yol','zaman','metin'}]."""
        sonuc = []
        for d in sorted(self.klasor.glob("kurtarma-*.json")) if self.klasor.is_dir() else []:
            try:
                k = json.loads(d.read_text(encoding="utf-8"))
                pid = int(k["pid"])
                if pid == self.pid or _calisiyor(pid):
                    continue
                if isinstance(k.get("metin"), str) and k["metin"].strip():
                    sonuc.append({"dosya": d, "yol": k.get("yol"), "zaman": int(k.get("zaman", 0)), "metin": k["metin"]})
            except (OSError, ValueError, KeyError, TypeError):
                continue
        return sorted(sonuc, key=lambda k: -k["zaman"])


def _calisiyor(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True
