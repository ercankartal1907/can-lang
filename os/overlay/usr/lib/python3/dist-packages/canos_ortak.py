"""CAN OS uygulamalarinin ortak parcalari: ayar dosyasi okuma ve tema.
Her ayar /etc/can-os icinde durur; ~/.config/can-os icindeki ayni adli dosya one gecer."""
import json, os

SISTEM = "/etc/can-os"
KULLANICI = os.path.expanduser("~/.config/can-os")


def dosya(ad):
    yol = os.path.join(KULLANICI, ad)
    return yol if os.path.exists(yol) else os.path.join(SISTEM, ad)


def ayar(ad):
    """JSON ayari okur. Kullanicinin dosyasi bozuksa sistemdekine doner."""
    for yol in (dosya(ad), os.path.join(SISTEM, ad)):
        try:
            with open(yol, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            continue
    raise SystemExit(f"Ayar okunamadi: {ad}")


def tema_uygula(pencere):
    from gi.repository import Gdk, GLib, Gtk
    pencere.get_style_context().add_class("canos")
    css = Gtk.CssProvider()
    try:
        css.load_from_path(dosya("tema.css"))
    except GLib.Error:
        css.load_from_path(os.path.join(SISTEM, "tema.css"))
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


# ---- Animasyonlar: yalniz pencere acilirken ve kartlar belirirken calisir; bitince zamanlayici kalmaz. ----
def _yumusak(t):
    return 1 - (1 - t) ** 3          # ease-out cubic


def animasyon_acik():
    """Ayar: /etc/can-os/gorunum.json {"animasyon": false} ya da kullanicinin kopyasi. Varsayilan acik."""
    try:
        return bool(ayar("gorunum.json").get("animasyon", True))
    except SystemExit:
        return True


def belir(parcalar, aralik=45, sure=260, gecikme=0):
    """Verilen parcalari (pencere, kart, satir...) sirayla saydamdan opaga getirir. Her parca `aralik` ms sonra baslar.
    Tek bir 16 ms zamanlayici hepsini surer ve bitince kendini kapatir (bos duran ekran hicbir sey cizmez)."""
    from gi.repository import GLib
    parcalar = list(parcalar)
    if not parcalar or not animasyon_acik():
        return
    for p in parcalar:
        p.set_opacity(0)
    bas = GLib.get_monotonic_time() / 1000

    def adim():
        t0 = GLib.get_monotonic_time() / 1000 - bas - gecikme
        bitti = True
        for i, p in enumerate(parcalar):
            k = (t0 - i * aralik) / sure
            if k < 1:
                bitti = False
            p.set_opacity(_yumusak(min(max(k, 0), 1)))
        return not bitti
    GLib.timeout_add(16, adim)


def nefes(dugme, aralik=1100, kez=6):
    """Ana dugmenin etrafinda yumusak turuncu parlama (CSS sinifi "nefes" acilip kapanir; gecisi CSS yapar).
    Yalniz `kez` kez (ilk acilista ~3 nefes) calisir, sonra durur: yumusak golge gecisi bos pencerede surekli yeniden cizim
    ister, bu da islemciyi bosuna yorar (olculdu: surekli calisinca bos pencerede ~%25 cekirdek).
    Pencere gorunmuyorsa ya da arka plandaysa da durur."""
    from gi.repository import GLib
    if not animasyon_acik():
        return
    sc = dugme.get_style_context()
    sayac = [0]

    def don():
        sayac[0] += 1
        if sayac[0] > kez:
            sc.remove_class("nefes")
            return False
        if not dugme.get_mapped():
            sc.remove_class("nefes")
            return False
        top = dugme.get_toplevel()
        if hasattr(top, "is_active") and not top.is_active():
            sc.remove_class("nefes")
        elif sc.has_class("nefes"):
            sc.remove_class("nefes")
        else:
            sc.add_class("nefes")
        return True
    GLib.timeout_add(aralik, don)
