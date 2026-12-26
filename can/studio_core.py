"""CAN Studio'nun pencere dışı mantığı (2.8.3): çalıştırma ve yardımcı. Tkinter gerektirmez, bu yüzden test edilir."""
from __future__ import annotations

from pathlib import Path

from .engine import run_program
from .errors import CANError
from .security import SecurityPolicy
from . import yardimci


def run_source(source: str, grants=frozenset(), sandbox=None, root=None, output=print) -> None:
    """Programı çalıştırır (içe_aktar ve std/ kütüphaneleri dahil). Hata olursa metin olarak `output`a yazar,
    altına ipucu ekler. Çalışma motoru "auto" (VM, olmazsa yorumlayıcı)."""
    sandbox = sandbox if sandbox is not None else Path.cwd() / ".can_sandbox"
    try:
        SecurityPolicy(granted_capabilities=frozenset(grants))
        run_program(source, grants=frozenset(grants), sandbox=sandbox, root=root or Path.cwd(), output=output)
    except (CANError, ValueError, OSError) as exc:
        output("HATA: " + str(exc))
        hint = yardimci.hata_ipucu(str(exc), source)
        if hint:
            output(hint)
    except Exception as exc:  # derleme/IR hataları da kullanıcıya düz metin olarak gösterilir
        output(f"HATA: {exc}")
        hint = yardimci.hata_ipucu(str(exc), source)
        if hint:
            output(hint)


def helper_reply(request: str, source: str = "") -> str:
    """Yardım kutusuna yazılan metne cevap: boşsa programı kontrol eder; ? ile başlarsa ya da sözcük tek başınaysa tamamlar;
    "ai " ile başlarsa Claude'a sorar; yoksa niyeti anlayıp önerir."""
    request = request.strip()
    if not request:
        return yardimci.kontrol_metni(source)
    if request.lower().startswith(("ai ", "yz ")):
        return yardimci.yapay_zeka(request[3:])
    if " " not in request:
        olasi = yardimci.tamamla(request)
        if olasi:
            return "olası: " + ", ".join(olasi)
    return yardimci.plan_metni(request)


def insert_text_for(request: str) -> str:
    """"Ekle" düğmesi: isteğe en uygun önerinin örnek kodunu verir ("" = uygun öneri yok)."""
    found = yardimci.oner(request, 1)
    return found[0].oge.ornek + "\n" if found and found[0].oge.ornek else ""
