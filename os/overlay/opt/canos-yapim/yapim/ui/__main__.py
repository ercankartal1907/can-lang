"""canos-yapim [modul] [--istek METIN]: modul yoksa ana pencere. Her modul ayri surecte, yalniz o acilinca yuklenir."""
import argparse, importlib, sys

MODULLER = {"hub": "hub_ui", "sunum": "sunum_ui", "kurgu": "kurgu_ui", "foto": "foto_ui", "medya": "medya_ui", "klip": "klip_ui", "ses": "ses_ui", "baglanti": "baglanti_ui", "kutu": "kutu_ui", "tarif": "tarif_ui", "marka": "marka_ui"}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="canos-yapim")
    ap.add_argument("modul", nargs="?", default="hub", choices=sorted(MODULLER))
    ap.add_argument("--istek", default="")
    a = ap.parse_args(argv)
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk
    modul = importlib.import_module(f"yapim.ui.{MODULLER[a.modul]}")
    uyg = Gtk.Application(application_id=f"tr.canos.Yapim.{a.modul}")
    uyg.connect("activate", lambda u: modul.Pencere(u, a.istek).present())
    return uyg.run([sys.argv[0]])


if __name__ == "__main__":
    sys.exit(main())
