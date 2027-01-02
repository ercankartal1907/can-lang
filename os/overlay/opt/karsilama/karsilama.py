#!/usr/bin/python3
"""Ilk aciliste bir kez gorunen kisa karsilama. Kapaninca bellekte bir sey birakmaz."""
import os, subprocess
import gi
gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
import canos_ortak

ISARET = os.path.expanduser("~/.config/can-os/karsilandi")
CANLI = os.path.isdir("/run/casper") or "boot=casper" in open("/proc/cmdline").read()
ISLER = [i for i in canos_ortak.ayar("karsilama.json") if CANLI or not i.get("yalniz_canli")]


def yazi(metin, sinif):
    e = Gtk.Label(label=metin, xalign=0)
    e.get_style_context().add_class(sinif)
    return e


def main():
    os.makedirs(os.path.dirname(ISARET), exist_ok=True)
    open(ISARET, "w").close()
    p = Gtk.Window(title="CAN OS", resizable=False, window_position=Gtk.WindowPosition.CENTER, icon_name="canos")
    canos_ortak.tema_uygula(p)
    p.connect("destroy", Gtk.main_quit)
    k = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=32, width_request=520)
    p.add(k)
    ust = Gtk.Box(spacing=16)
    ust.pack_start(Gtk.Image.new_from_icon_name("canos", Gtk.IconSize.DIALOG), False, False, 0)
    yz = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
    yz.pack_start(yazi("HOŞ GELDİN", "altbaslik"), False, False, 0)
    yz.pack_start(yazi("CAN OS", "baslik"), False, False, 0)
    ust.pack_start(yz, False, False, 0)
    k.pack_start(ust, False, False, 0)
    k.pack_start(yazi("Nereden başlamak istersin?", "soluk"), False, False, 6)
    animli = [ust]
    for i in ISLER:
        d = Gtk.Button()
        d.get_style_context().add_class("is")
        s = Gtk.Box(spacing=16)
        r = Gtk.Image.new_from_icon_name(i["simge"], Gtk.IconSize.DIALOG)
        r.set_pixel_size(40)
        s.pack_start(r, False, False, 0)
        y = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
        y.pack_start(yazi(i["ad"], "deger"), False, False, 0)
        y.pack_start(yazi(i["aciklama"], "soluk"), False, False, 0)
        s.pack_start(y, True, True, 0)
        d.add(s)
        d.connect("clicked", lambda _b, c=i["komut"]: (subprocess.Popen(c, start_new_session=True), p.destroy()))
        k.pack_start(d, False, False, 0)
        animli.append(d)
    b = Gtk.Button(label="Masaüstüne geç", halign=Gtk.Align.END, margin_top=8)
    b.get_style_context().add_class("ana")
    b.connect("clicked", lambda _b: p.destroy())
    k.pack_start(b, False, False, 0)
    animli.append(b)
    p.show_all()
    b.grab_focus()
    canos_ortak.belir([p], aralik=0, sure=240)
    canos_ortak.belir(animli, aralik=70, sure=300, gecikme=120)
    canos_ortak.nefes(b)
    Gtk.main()


if __name__ == "__main__":
    main()
