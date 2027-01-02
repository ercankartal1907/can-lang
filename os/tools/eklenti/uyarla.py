#!/usr/bin/env python3
"""Hazır iki eklentiyi CAN OS'a uyarlar: ad, simge, Türkçe, oyun modu, Ayarlar bağlantısı, köşe yuvarlaklığı.
uyarla.py HIZLI_KAYNAK MENU_KAYNAK   (ikisi de temiz kaynak klasörü; yerinde değiştirir)"""
import os, re, shutil, sys
H, M = sys.argv[1:3]
BURA = os.path.dirname(os.path.abspath(__file__))


def deg(kok, yol, *ciftler):
    p = os.path.join(kok, yol)
    s = open(p, encoding="utf-8").read()
    for a, b in ciftler:
        assert a in s, (yol, a)
        s = s.replace(a, b)
    open(p, "w", encoding="utf-8").write(s)


def desktop(kok, eski, yeni, ad, aciklama, tek):
    os.remove(f"{kok}/data/{eski}.desktop.in")
    open(f"{kok}/data/{yeni}.desktop.in", "w").write(
        f"[Xfce Panel]\nType=X-XFCE-PanelPlugin\nName={ad}\nComment={aciklama}\nIcon=canos\nX-XFCE-Module={yeni}\nX-XFCE-Internal=TRUE\nX-XFCE-Unique={tek}\nX-XFCE-API=2.0\n")


def css(kok, yol):
    p = f"{kok}/src/resources/{yol}"
    s = open(p).read()
    s = s.replace("border-radius: 3px 3px 0 0", "border-radius: 12px 12px 0 0").replace("border-radius: 0 0 3px 3px", "border-radius: 0 0 12px 12px")
    s = re.sub(r"(-frame \{\n\s+border-radius: )3px", r"\g<1>12px", s)
    s = re.sub(r"\b3px 0 0 3px\b", "8px 0 0 8px", s)
    s = re.sub(r"\b0 3px 3px 0\b", "0 8px 8px 0", s)
    s = s.replace("border-radius: 3px;", "border-radius: 8px;")
    open(p, "w").write(s)


# ---- Hızlı Ayarlar ----
deg(H, "meson.build", ("'xfce4-shopno-quicksettings-plugin'", "'canos-hizli'"))
deg(H, "src/meson.build", ("  'shopno-quicksettings',\n", "  'canos-hizli',\n"), ("'shopno-qs-audio.c',", "'canos-oyun.c',\n    'shopno-qs-audio.c',"))
deg(H, "data/meson.build", ("'shopno-quicksettings.desktop.in'", "'canos-hizli.desktop.in'"), ("'shopno-quicksettings.desktop'", "'canos-hizli.desktop'"),
    ("60-shopno-quicksettings-i2c.rules", "60-canos-parlaklik.rules"), ("shopno-quicksettings-i2c.conf", "canos-parlaklik.conf"),
    ("install_data(\n  'icons/shopno-quicksettings.svg',\n  install_dir: datadir / 'icons' / 'hicolor' / 'scalable' / 'apps',\n)", ""),
    ("# The ShopnoOS logo for now, until the plugin has its own icon\n", ""))
os.rename(f"{H}/data/60-shopno-quicksettings-i2c.rules", f"{H}/data/60-canos-parlaklik.rules")
os.rename(f"{H}/data/shopno-quicksettings-i2c.conf", f"{H}/data/canos-parlaklik.conf")
desktop(H, "shopno-quicksettings", "canos-hizli", "CAN Hızlı Ayarlar", "Wi-Fi, Bluetooth, ses, parlaklık, pil, oyun modu ve tepsi", "SCREEN")
shutil.copy(f"{BURA}/canos-oyun.c", f"{H}/src/")
deg(H, "src/shopno-qs-features.h", ('#define SHOPNO_QS_TILE_NIGHT_LIGHT  "night-light"', '#define SHOPNO_QS_TILE_NIGHT_LIGHT  "night-light"\n#define CANOS_TILE_OYUN             "oyun"'),
    ("void shopno_qs_night_light_attach (ShopnoQsWindow *window);", "void shopno_qs_night_light_attach (ShopnoQsWindow *window);\nvoid canos_oyun_attach (ShopnoQsWindow *window);"))
deg(H, "src/shopno-qs-features.c", ("  shopno_qs_night_light_attach (window);", "  shopno_qs_night_light_attach (window);\n  canos_oyun_attach (window);"))
deg(H, "src/shopno-qs-dialog.c", ('{ SHOPNO_QS_TILE_NIGHT_LIGHT, N_("_Night light") },', '{ SHOPNO_QS_TILE_NIGHT_LIGHT, N_("_Night light") },\n  { CANOS_TILE_OYUN, N_("_Game mode") },'))
deg(H, "src/shopno-qs-footer.c", ('  "xfce4-settings-manager",', '  "canos-ayarlar",\n  "xfce4-settings-manager",'))
deg(H, "src/shopno-qs-plugin.c", ('"logo-icon-name", "shopno-quicksettings"', '"logo-icon-name", "canos"'), ('_("Shopno Quick Settings")', '_("CAN Quick Settings")'))
deg(H, "src/shopno-qs-plugin.c", ("  plugin_class->construct = shopno_qs_plugin_construct;", "  plugin_class->construct = shopno_qs_plugin_construct;\n  plugin_class->remote_event = canos_hizli_remote_event;"),
    ("static void\nshopno_qs_plugin_class_init (ShopnoQsPluginClass *klass)", """/* CAN OS: Win+A (canos-hizli-ac) */
static gboolean
canos_hizli_remote_event (XfcePanelPlugin *plugin,
                          const gchar     *name,
                          const GValue    *value)
{
  if (g_strcmp0 (name, "popup") != 0)
    return FALSE;

  shopno_qs_plugin_toggle ((ShopnoQsPlugin *) plugin);

  return TRUE;
}



static void
shopno_qs_plugin_class_init (ShopnoQsPluginClass *klass)"""))
open(f"{H}/po/POTFILES", "a").write("src/canos-oyun.c\n")
css(H, "shopno-quicksettings.css")
# ---- Başlat ----
deg(M, "meson.build", ("'xfce4-shopno-menu-plugin'", "'canos-baslat'"))
deg(M, "src/meson.build", ("shared_module(\n  'shopno-menu',", "shared_module(\n  'canos-baslat',"))
deg(M, "data/meson.build", ("'shopno-menu.desktop.in'", "'canos-baslat.desktop.in'"), ("'shopno-menu.desktop'", "'canos-baslat.desktop'"),
    ("install_data(\n  'icons/shopno-menu.svg',\n  install_dir: datadir / 'icons' / 'hicolor' / 'scalable' / 'apps',\n)", ""),
    ("# The ShopnoOS logo for now, until Shopno Menu has its own (#22)\n", ""), ("'xfce4-popup-shopno-menu'", "'canos-baslat-ac'"))
os.remove(f"{M}/data/xfce4-popup-shopno-menu")
open(f"{M}/data/canos-baslat-ac", "w").write("#!/bin/sh\n# Win tuşu: hangi başlat menüsü paneldeyse onu açar\nif [ \"$(canos-gorunum durum 2>/dev/null)\" = klasik ]; then exec xfce4-popup-whiskermenu; fi\n# panel henüz açılmadıysa sessizce geçer (xfce4-panel komutu hata penceresi gösterir)\nexec gdbus call --session --dest org.xfce.Panel --object-path /org/xfce/Panel --method org.xfce.Panel.PluginEvent canos-baslat popup '<false>' >/dev/null 2>&1\n")
desktop(M, "shopno-menu", "canos-baslat", "CAN Başlat", "Sabitlenen uygulamalar, arama ve tüm uygulamalar", "false")
deg(M, "src/shopno-menu-settings.h", ('"start-here"', '"canos"'))
deg(M, "src/shopno-menu-plugin.c", ('"logo-icon-name", "shopno-menu"', '"logo-icon-name", "canos"'), ('_("Shopno Menu")', '_("CAN Start")'),
    ("  shopno_menu_window_popup (SHOPNO_MENU_WINDOW (self->window), x, y);", """
  /* CAN OS: görev çubuğu ortalıysa menü de ekranın ortasında açılır */
  if (shopno_menu_plugin_centered (self))
    {
      GdkRectangle   area;
      GtkRequisition size;

      if (shopno_menu_plugin_get_workarea (self, &area))
        {
          gtk_widget_get_preferred_size (self->window, NULL, &size);
          x = area.x + MAX (POPUP_GAP, (area.width - size.width) / 2);
        }
    }

  shopno_menu_window_popup (SHOPNO_MENU_WINDOW (self->window), x, y);"""),
    ("static void\nshopno_menu_plugin_popup (ShopnoMenuPlugin *self)\n{", """/* The button is away from the edge of its monitor: the taskbar is centred */
static gboolean
shopno_menu_plugin_centered (ShopnoMenuPlugin *self)
{
  GdkRectangle area;
  gint         x, y;

  if (xfce_panel_plugin_get_orientation (XFCE_PANEL_PLUGIN (self)) != GTK_ORIENTATION_HORIZONTAL
      || !shopno_menu_plugin_get_workarea (self, &area))
    return FALSE;

  gdk_window_get_origin (gtk_widget_get_window (self->button), &x, &y);
  if (!gtk_widget_get_has_window (self->button))
    {
      GtkAllocation alloc;

      gtk_widget_get_allocation (self->button, &alloc);
      x += alloc.x;
    }

  return x - area.x > area.width / 10;
}



static void
shopno_menu_plugin_popup (ShopnoMenuPlugin *self)
{"""))
deg(M, "src/shopno-session.c", ('{ "users-admin", "mugshot", NULL }', '{ "canos-ayarlar hesap", "mugshot", NULL }'), ('{ "xfce4-settings-manager", NULL }', '{ "canos-ayarlar", "xfce4-settings-manager", NULL }'))
css(M, "shopno-menu.css")
for k, ad in ((H, "hizli"), (M, "baslat")):
    shutil.copy(f"{BURA}/tr-{ad}.po", f"{k}/po/tr.po")
    open(f"{k}/po/LINGUAS", "w").write("tr\n")
    open(f"{k}/CANOS-DEGISIKLIKLER.md", "w").write("CAN OS (2026) bu kaynağı değiştirdi: ad, simge, Türkçe çeviri, köşe yuvarlaklığı, Ayarlar bağlantısı"
        + (", oyun modu kutucuğu (src/canos-oyun.c).\n" if ad == "hizli" else ", ortada açılma.\n") + "Asıl yazar ve lisans: README.md, COPYING (GPL-2.0-or-later). Değişikliğin tamamı: uyarla.py\n")
print("uyarlandı")
