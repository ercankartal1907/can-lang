/* CAN OS görev çubuğu: sabit uygulamalar ile açık pencereler tek simgede birleşir.
   Tıkla: aç, öne getir ya da küçült. Orta tık: yenisini aç. Sağ tık: sabitle, kapat.
   Sabitler panel ayarındaki "pinned" yazısında durur ("a.desktop;b.desktop"). Boştayken zamanlayıcı çalışmaz. */
#define WNCK_I_KNOW_THIS_IS_UNSTABLE
#include <gio/gdesktopappinfo.h>
#include <libwnck/libwnck.h>
#include <libxfce4panel/libxfce4panel.h>
#include <string.h>
#include <xfconf/xfconf.h>

typedef struct { gchar *kimlik; GDesktopAppInfo *uyg; gchar **sinif; gboolean sabit; GtkWidget *d, *r; GList *pen; guint sure; struct Gorev *g; } Dugme;
typedef struct Gorev { XfcePanelPlugin *p; GtkWidget *kutu; WnckScreen *ekran; XfconfChannel *kanal; gchar *ozellik; GList *dugmeler; guint bekle; GAppInfoMonitor *izle; } Gorev;

static void yenile (Gorev *g);

static gchar **siniflar (GDesktopAppInfo *a)
{
  GPtrArray *s = g_ptr_array_new (); gchar *x = g_desktop_app_info_get_string (a, "X-CANOS-Sinif");
  if (x) { gchar **y = g_strsplit (x, ";", -1); for (gint i = 0; y[i]; i++) if (*y[i]) g_ptr_array_add (s, g_utf8_strdown (y[i], -1)); g_strfreev (y); g_free (x); }
  if (g_desktop_app_info_get_startup_wm_class (a)) g_ptr_array_add (s, g_utf8_strdown (g_desktop_app_info_get_startup_wm_class (a), -1));
  gchar *k = g_utf8_strdown (g_app_info_get_id (G_APP_INFO (a)) ? g_app_info_get_id (G_APP_INFO (a)) : "", -1);
  if (g_str_has_suffix (k, ".desktop")) k[strlen (k) - 8] = 0;
  if (*k) g_ptr_array_add (s, k); else g_free (k);
  const gchar *c = g_app_info_get_executable (G_APP_INFO (a));
  if (c) { gchar *t = g_path_get_basename (c); if (!g_str_has_prefix (t, "python") && strcmp (t, "env") && strcmp (t, "sh") && strcmp (t, "bash")) g_ptr_array_add (s, g_utf8_strdown (t, -1)); g_free (t); }
  g_ptr_array_add (s, NULL); return (gchar **) g_ptr_array_free (s, FALSE);
}

static gboolean uyar (gchar **s, WnckWindow *w)
{
  const gchar *a[2] = { wnck_window_get_class_instance_name (w), wnck_window_get_class_group_name (w) }; gboolean v = FALSE;
  for (gint i = 0; i < 2 && s; i++) if (a[i] && *a[i]) { gchar *k = g_utf8_strdown (a[i], -1); v = v || g_strv_contains ((const gchar *const *) s, k); g_free (k); }
  return v;
}

static GDesktopAppInfo *uygulama_bul (WnckWindow *w)
{
  GDesktopAppInfo *b = NULL; GList *l = g_app_info_get_all ();
  for (GList *i = l; i && !b; i = i->next)
    if (G_IS_DESKTOP_APP_INFO (i->data) && g_app_info_should_show (i->data)) { gchar **s = siniflar (i->data); if (uyar (s, w)) b = g_object_ref (i->data); g_strfreev (s); }
  g_list_free_full (l, g_object_unref); return b;
}

static void ac (Dugme *d)
{
  if (!d->uyg) return;
  GError *e = NULL; GdkAppLaunchContext *c = gdk_display_get_app_launch_context (gtk_widget_get_display (d->d));
  gdk_app_launch_context_set_timestamp (c, gtk_get_current_event_time ());
  if (!g_app_info_launch (G_APP_INFO (d->uyg), NULL, G_APP_LAUNCH_CONTEXT (c), &e)) { g_warning ("canos-gorev: %s", e->message); g_error_free (e); }
  g_object_unref (c);
}

static void one (WnckWindow *w, guint32 t)
{
  WnckWorkspace *a = wnck_window_get_workspace (w);
  if (a && a != wnck_screen_get_active_workspace (wnck_window_get_screen (w))) wnck_workspace_activate (a, t);
  wnck_window_activate (w, t);
}

/* menü açıkken pencere kapanabilir: numarasıyla yeniden bulunur */
static WnckWindow *pencere (GtkWidget *m) { return wnck_window_get (GPOINTER_TO_SIZE (g_object_get_data (G_OBJECT (m), "no"))); }
static void m_one (GtkWidget *m, gpointer u) { WnckWindow *w = pencere (m); if (w) one (w, gtk_get_current_event_time ()); }
static void m_kapat (GtkWidget *m, gpointer u)
{
  GArray *n = g_object_get_data (G_OBJECT (m), "nolar");
  for (guint i = 0; i < n->len; i++) { WnckWindow *w = wnck_window_get (g_array_index (n, gulong, i)); if (w) wnck_window_close (w, gtk_get_current_event_time ()); }
}
static void m_ac (GtkWidget *m, gpointer u)
{ Gorev *g = u; const gchar *k = g_object_get_data (G_OBJECT (m), "kimlik"); for (GList *l = g->dugmeler; l; l = l->next) if (!strcmp (((Dugme *) l->data)->kimlik, k)) { ac (l->data); return; } }

static gchar **sabitler (Gorev *g)
{ gchar *s = xfconf_channel_get_string (g->kanal, g->ozellik, ""), **v = g_strsplit (s, ";", -1); g_free (s); return v; }

static void m_sabit (GtkWidget *m, gpointer u)
{
  Gorev *g = u; const gchar *k = g_object_get_data (G_OBJECT (m), "masaustu"); gboolean var = FALSE; GString *y = g_string_new (NULL); gchar **v = sabitler (g);
  for (gint i = 0; v[i]; i++) if (!strcmp (v[i], k)) var = TRUE; else if (*v[i]) g_string_append_printf (y, "%s%s", y->len ? ";" : "", v[i]);
  if (!var) g_string_append_printf (y, "%s%s", y->len ? ";" : "", k);
  xfconf_channel_set_string (g->kanal, g->ozellik, y->str); g_string_free (y, TRUE); g_strfreev (v);
}

static GtkWidget *madde (GtkWidget *m, const gchar *ad, GCallback f, Gorev *g)
{
  GtkWidget *x = gtk_menu_item_new_with_label (ad), *e = gtk_bin_get_child (GTK_BIN (x));
  gtk_label_set_ellipsize (GTK_LABEL (e), PANGO_ELLIPSIZE_END); gtk_label_set_max_width_chars (GTK_LABEL (e), 45);
  g_signal_connect (x, "activate", f, g); gtk_menu_shell_append (GTK_MENU_SHELL (m), x); return x;
}
static void menu_bitti (GtkWidget *m, Gorev *g) { xfce_panel_plugin_block_autohide (g->p, FALSE); g_idle_add_full (G_PRIORITY_LOW, (GSourceFunc) (void (*)(void)) gtk_widget_destroy, g_object_ref_sink (m), g_object_unref); }
static void menu_goster (GtkWidget *m, Dugme *d, GdkEvent *e)
{
  gtk_menu_attach_to_widget (GTK_MENU (m), d->d, NULL); gtk_widget_show_all (m); xfce_panel_plugin_block_autohide (d->g->p, TRUE); g_signal_connect (m, "deactivate", G_CALLBACK (menu_bitti), d->g);
  gboolean dik = xfce_panel_plugin_get_orientation (d->g->p) == GTK_ORIENTATION_VERTICAL;
  gtk_menu_popup_at_widget (GTK_MENU (m), d->d, dik ? GDK_GRAVITY_NORTH_EAST : GDK_GRAVITY_NORTH, dik ? GDK_GRAVITY_NORTH_WEST : GDK_GRAVITY_SOUTH, e);
}
static void pencereler (GtkWidget *m, Dugme *d)
{
  for (GList *l = d->pen; l; l = l->next)
    { GtkWidget *x = madde (m, wnck_window_get_name (l->data), G_CALLBACK (m_one), d->g); g_object_set_data (G_OBJECT (x), "no", GSIZE_TO_POINTER (wnck_window_get_xid (l->data))); }
}

static gboolean bas (GtkWidget *w, GdkEventButton *e, Dugme *d)
{
  if (e->type != GDK_BUTTON_PRESS) return FALSE;
  if (e->button == 2) { ac (d); return TRUE; }
  if (e->button != 3 || (e->state & GDK_CONTROL_MASK)) return FALSE;      /* Ctrl + sağ tık: panelin kendi menüsü */
  GtkWidget *m = gtk_menu_new (), *x;
  if (d->pen) { pencereler (m, d); gtk_menu_shell_append (GTK_MENU_SHELL (m), gtk_separator_menu_item_new ()); }
  if (d->uyg)
    {
      x = madde (m, d->pen ? "Yeni pencere" : g_app_info_get_display_name (G_APP_INFO (d->uyg)), G_CALLBACK (m_ac), d->g); g_object_set_data_full (G_OBJECT (x), "kimlik", g_strdup (d->kimlik), g_free);
      const gchar *k = d->sabit ? d->kimlik : g_app_info_get_id (G_APP_INFO (d->uyg));
      if (k) { x = madde (m, d->sabit ? "Görev çubuğundan kaldır" : "Görev çubuğuna sabitle", G_CALLBACK (m_sabit), d->g); g_object_set_data_full (G_OBJECT (x), "masaustu", g_strdup (k), g_free); }
    }
  if (d->pen)
    {
      GArray *n = g_array_new (FALSE, FALSE, sizeof (gulong)); for (GList *l = d->pen; l; l = l->next) { gulong i = wnck_window_get_xid (l->data); g_array_append_val (n, i); }
      x = madde (m, d->pen->next ? "Hepsini kapat" : "Kapat", G_CALLBACK (m_kapat), d->g); g_object_set_data_full (G_OBJECT (x), "nolar", n, (GDestroyNotify) g_array_unref);
    }
  menu_goster (m, d, (GdkEvent *) e); return TRUE;
}

static void tik (GtkWidget *b, Dugme *d)
{
  guint32 t = gtk_get_current_event_time ();
  if (!d->pen) ac (d);
  else if (d->pen->next) { GtkWidget *m = gtk_menu_new (); pencereler (m, d); menu_goster (m, d, NULL); }
  else if (wnck_window_is_active (d->pen->data)) wnck_window_minimize (d->pen->data);
  else one (d->pen->data, t);
}

static gboolean ipucu (GtkWidget *w, gint x, gint y, gboolean k, GtkTooltip *i, Dugme *d)
{ gtk_tooltip_set_text (i, d->pen && !d->pen->next ? wnck_window_get_name (d->pen->data) : d->uyg ? g_app_info_get_display_name (G_APP_INFO (d->uyg)) : d->pen ? wnck_window_get_class_group_name (d->pen->data) : ""); return TRUE; }

/* dosya sürüklerken simgenin üstünde durunca pencere öne gelir; uygulamanın simgesine bırakılan dosya onunla açılır */
static gboolean surukle_one (gpointer u) { Dugme *d = u; d->sure = 0; if (d->pen) one (d->pen->data, gtk_get_current_event_time ()); return FALSE; }
static gboolean surukle (GtkWidget *w, GdkDragContext *c, gint x, gint y, guint t, Dugme *d)
{ if (!d->sure && d->pen) d->sure = g_timeout_add (600, surukle_one, d); gdk_drag_status (c, d->uyg && gtk_drag_dest_find_target (w, c, NULL) != GDK_NONE ? GDK_ACTION_COPY : 0, t); return TRUE; }
static void surukle_cik (GtkWidget *w, GdkDragContext *c, guint t, Dugme *d) { if (d->sure) { g_source_remove (d->sure); d->sure = 0; } }
static gboolean birak (GtkWidget *w, GdkDragContext *c, gint x, gint y, guint t, Dugme *d)
{ GdkAtom h = gtk_drag_dest_find_target (w, c, NULL); if (h == GDK_NONE) return FALSE; gtk_drag_get_data (w, c, h, t); return TRUE; }
static void birakildi (GtkWidget *w, GdkDragContext *c, gint x, gint y, GtkSelectionData *s, guint i, guint t, Dugme *d)
{
  gchar **u = gtk_selection_data_get_uris (s); GList *l = NULL;
  if (u && d->uyg) { for (gint n = 0; u[n]; n++) l = g_list_append (l, u[n]); g_app_info_launch_uris (G_APP_INFO (d->uyg), l, NULL, NULL); }
  g_list_free (l); gtk_drag_finish (c, u != NULL, FALSE, t); g_strfreev (u);
}

static void boyutla (Dugme *d)
{
  XfcePanelPlugin *p = d->g->p; gint b = xfce_panel_plugin_get_size (p) / xfce_panel_plugin_get_nrows (p), s = xfce_panel_plugin_get_icon_size (p);
  gtk_widget_set_size_request (d->d, b, b);
  if (d->uyg && g_app_info_get_icon (G_APP_INFO (d->uyg))) { gtk_image_set_from_gicon (GTK_IMAGE (d->r), g_app_info_get_icon (G_APP_INFO (d->uyg)), GTK_ICON_SIZE_BUTTON); gtk_image_set_pixel_size (GTK_IMAGE (d->r), s); }
  else if (d->pen)
    { GdkPixbuf *q = wnck_window_get_icon (d->pen->data); if (q) { q = gdk_pixbuf_scale_simple (q, s, s, GDK_INTERP_BILINEAR); gtk_image_set_from_pixbuf (GTK_IMAGE (d->r), q); g_object_unref (q); } }
}

static Dugme *dugme_yap (Gorev *g, const gchar *kimlik, GDesktopAppInfo *a, gboolean sabit)
{
  Dugme *d = g_new0 (Dugme, 1); d->g = g; d->kimlik = g_strdup (kimlik); d->uyg = a; d->sinif = a ? siniflar (a) : NULL; d->sabit = sabit;
  d->d = xfce_panel_create_button (); d->r = gtk_image_new (); gtk_container_add (GTK_CONTAINER (d->d), d->r); gtk_widget_set_has_tooltip (d->d, TRUE);
  g_signal_connect (d->d, "button-press-event", G_CALLBACK (bas), d); g_signal_connect (d->d, "clicked", G_CALLBACK (tik), d); g_signal_connect (d->d, "query-tooltip", G_CALLBACK (ipucu), d);
  gtk_drag_dest_set (d->d, 0, NULL, 0, GDK_ACTION_COPY); gtk_drag_dest_add_uri_targets (d->d);
  g_signal_connect (d->d, "drag-motion", G_CALLBACK (surukle), d); g_signal_connect (d->d, "drag-leave", G_CALLBACK (surukle_cik), d); g_signal_connect (d->d, "drag-drop", G_CALLBACK (birak), d); g_signal_connect (d->d, "drag-data-received", G_CALLBACK (birakildi), d);
  gtk_box_pack_start (GTK_BOX (g->kutu), d->d, FALSE, FALSE, 0); return d;
}
static void dugme_sil (Dugme *d)
{ if (d->sure) g_source_remove (d->sure); gtk_widget_destroy (d->d); g_list_free (d->pen); g_strfreev (d->sinif); g_clear_object (&d->uyg); g_free (d->kimlik); g_free (d); }

static void yenile (Gorev *g)
{
  WnckWorkspace *a = wnck_screen_get_active_workspace (g->ekran);
  for (GList *l = g->dugmeler; l; l = l->next) { Dugme *d = l->data; g_list_free (d->pen); d->pen = NULL; }
  for (GList *l = wnck_screen_get_windows (g->ekran); l; l = l->next)
    {
      WnckWindow *w = l->data; Dugme *h = NULL;
      if (wnck_window_is_skip_tasklist (w) || (a && !wnck_window_is_on_workspace (w, a))) continue;
      const gchar *s = wnck_window_get_class_group_name (w); gchar *k = s && *s ? g_strdup_printf ("sinif:%s", s) : g_strdup_printf ("no:%lu", wnck_window_get_xid (w));
      for (GList *i = g->dugmeler; i && !h; i = i->next) { Dugme *d = i->data; if (d->sabit ? uyar (d->sinif, w) : !strcmp (d->kimlik, k)) h = d; }
      if (!h) { h = dugme_yap (g, k, uygulama_bul (w), FALSE); g->dugmeler = g_list_append (g->dugmeler, h); }
      h->pen = g_list_append (h->pen, w); g_free (k);
    }
  for (GList *l = g->dugmeler, *s; l; l = s)
    {
      Dugme *d = l->data; gboolean etkin = FALSE, dikkat = FALSE; s = l->next;
      if (!d->pen && !d->sabit) { g->dugmeler = g_list_delete_link (g->dugmeler, l); dugme_sil (d); continue; }
      for (GList *i = d->pen; i; i = i->next) { etkin = etkin || wnck_window_is_active (i->data); dikkat = dikkat || wnck_window_needs_attention (i->data); }
      gtk_widget_set_name (d->d, d->pen ? "tasklist-button" : "canos-sabit");      /* temadaki altçizgi yalnız açık olanda */
      if (etkin) gtk_widget_set_state_flags (d->d, GTK_STATE_FLAG_CHECKED, FALSE); else gtk_widget_unset_state_flags (d->d, GTK_STATE_FLAG_CHECKED);
      GtkStyleContext *c = gtk_widget_get_style_context (d->d); if (dikkat && !etkin) gtk_style_context_add_class (c, "dikkat"); else gtk_style_context_remove_class (c, "dikkat");
      boyutla (d); gtk_widget_show_all (d->d);
    }
}
static gboolean simdi (gpointer u) { Gorev *g = u; g->bekle = 0; yenile (g); return FALSE; }
static void sonra (Gorev *g) { if (!g->bekle) g->bekle = g_idle_add (simdi, g); }

static void kapandi (WnckScreen *e, WnckWindow *w, Gorev *g) { for (GList *l = g->dugmeler; l; l = l->next) { Dugme *d = l->data; d->pen = g_list_remove (d->pen, w); } sonra (g); }
static void durum (WnckWindow *w, WnckWindowState d, WnckWindowState y, Gorev *g) { if (d & (WNCK_WINDOW_STATE_SKIP_TASKLIST | WNCK_WINDOW_STATE_DEMANDS_ATTENTION | WNCK_WINDOW_STATE_URGENT)) sonra (g); }
static void acildi (WnckScreen *e, WnckWindow *w, Gorev *g)
{
  g_signal_connect (w, "state-changed", G_CALLBACK (durum), g);
  g_signal_connect_swapped (w, "class-changed", G_CALLBACK (sonra), g); g_signal_connect_swapped (w, "workspace-changed", G_CALLBACK (sonra), g);
  g_signal_connect_swapped (w, "icon-changed", G_CALLBACK (sonra), g); sonra (g);
}

static void sabitleri_oku (Gorev *g)
{
  g_list_free_full (g->dugmeler, (GDestroyNotify) dugme_sil); g->dugmeler = NULL; gchar **v = sabitler (g);
  for (gint i = 0; v[i]; i++)
    { GDesktopAppInfo *a = !*v[i] ? NULL : *v[i] == '/' ? g_desktop_app_info_new_from_filename (v[i]) : g_desktop_app_info_new (v[i]); if (a) g->dugmeler = g_list_append (g->dugmeler, dugme_yap (g, v[i], a, TRUE)); }
  g_strfreev (v); yenile (g);
}
static gboolean boyut (XfcePanelPlugin *p, gint b, Gorev *g) { g_list_foreach (g->dugmeler, (GFunc) (void (*)(void)) boyutla, NULL); return TRUE; }
static void yon (XfcePanelPlugin *p, GtkOrientation o, Gorev *g) { gtk_orientable_set_orientation (GTK_ORIENTABLE (g->kutu), o); }
static void simge (GObject *p, GParamSpec *s, Gorev *g) { boyut (NULL, 0, g); }
static void birak_hepsi (XfcePanelPlugin *p, Gorev *g)
{ if (g->bekle) g_source_remove (g->bekle); g_signal_handlers_disconnect_by_data (g->ekran, g); g_signal_handlers_disconnect_by_data (g->kanal, g); g_signal_handlers_disconnect_by_data (g->izle, g);
  for (GList *l = wnck_screen_get_windows (g->ekran); l; l = l->next) g_signal_handlers_disconnect_by_data (l->data, g);
  g_list_free_full (g->dugmeler, (GDestroyNotify) dugme_sil); g_object_unref (g->kanal); g_object_unref (g->izle); g_free (g->ozellik); g_free (g); xfconf_shutdown (); }

static void kur (XfcePanelPlugin *p)
{
  if (!xfconf_init (NULL)) return;
  Gorev *g = g_new0 (Gorev, 1); g->p = p; g->kanal = g_object_ref (xfconf_channel_get (xfce_panel_get_channel_name ())); g->ozellik = g_strconcat (xfce_panel_plugin_get_property_base (p), "/pinned", NULL);
  g->kutu = gtk_box_new (xfce_panel_plugin_get_orientation (p), 0); gtk_container_add (GTK_CONTAINER (p), g->kutu); gtk_widget_show (g->kutu);
  wnck_set_client_type (WNCK_CLIENT_TYPE_PAGER); g->ekran = wnck_screen_get_default (); wnck_screen_force_update (g->ekran); g->izle = g_app_info_monitor_get ();
  sabitleri_oku (g);
  for (GList *l = wnck_screen_get_windows (g->ekran); l; l = l->next) acildi (g->ekran, l->data, g);
  g_signal_connect (g->ekran, "window-opened", G_CALLBACK (acildi), g); g_signal_connect (g->ekran, "window-closed", G_CALLBACK (kapandi), g);
  g_signal_connect_swapped (g->ekran, "active-window-changed", G_CALLBACK (sonra), g); g_signal_connect_swapped (g->ekran, "active-workspace-changed", G_CALLBACK (sonra), g);
  gchar *s = g_strconcat ("property-changed::", g->ozellik, NULL); g_signal_connect_swapped (g->kanal, s, G_CALLBACK (sabitleri_oku), g); g_free (s);
  g_signal_connect_swapped (g->izle, "changed", G_CALLBACK (sabitleri_oku), g);
  g_signal_connect (p, "size-changed", G_CALLBACK (boyut), g); g_signal_connect (p, "orientation-changed", G_CALLBACK (yon), g); g_signal_connect (p, "notify::icon-size", G_CALLBACK (simge), g); g_signal_connect (p, "free-data", G_CALLBACK (birak_hepsi), g);
}
XFCE_PANEL_PLUGIN_REGISTER (kur)
