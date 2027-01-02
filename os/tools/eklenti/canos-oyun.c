/*
 * Copyright (C) 2026 CAN OS
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 */

/* Oyun modu kutucuğu: canos-oyun-an'ı çağırır. Durum, onun bıraktığı dosyadan okunur ve dosya izlenir. */

#include "config.h"

#include <glib/gi18n-lib.h>

#include "shopno-qs-features.h"
#include "shopno-qs-tile.h"

#define KOMUT "canos-oyun-an"

typedef struct
{
  GtkWidget    *tile;
  GFile        *file;
  GFileMonitor *monitor;
} Oyun;



static void
oyun_update (Oyun *oyun)
{
  shopno_qs_tile_set_active (SHOPNO_QS_TILE (oyun->tile), g_file_query_exists (oyun->file, NULL));
}



static void
oyun_toggled (Oyun *oyun)
{
  gchar *argv[] = { KOMUT, g_file_query_exists (oyun->file, NULL) ? "bitir" : "basla", NULL };

  g_spawn_async (NULL, argv, NULL, G_SPAWN_SEARCH_PATH | G_SPAWN_STDOUT_TO_DEV_NULL | G_SPAWN_STDERR_TO_DEV_NULL,
                 NULL, NULL, NULL, NULL);
}



static void
oyun_free (gpointer data)
{
  Oyun *oyun = data;

  if (oyun->monitor != NULL)
    {
      g_signal_handlers_disconnect_by_data (oyun->monitor, oyun);
      g_object_unref (oyun->monitor);
    }
  g_object_unref (oyun->file);
  g_free (oyun);
}



void
canos_oyun_attach (ShopnoQsWindow *window)
{
  gchar *program = g_find_program_in_path (KOMUT);
  gchar *path;
  Oyun  *oyun;

  if (program == NULL)
    return;
  g_free (program);

  oyun = g_new0 (Oyun, 1);
  path = g_build_filename (g_get_user_cache_dir (), "canos-oyun-an", NULL);
  oyun->file = g_file_new_for_path (path);
  g_free (path);
  g_object_set_data_full (G_OBJECT (window), "canos-oyun", oyun, oyun_free);

  oyun->tile = shopno_qs_tile_new ("applications-games-symbolic", _("Game mode"), FALSE);
  g_signal_connect_swapped (oyun->tile, "toggled", G_CALLBACK (oyun_toggled), oyun);
  shopno_qs_window_add_tile (window, CANOS_TILE_OYUN, oyun->tile);

  oyun->monitor = g_file_monitor_file (oyun->file, G_FILE_MONITOR_NONE, NULL, NULL);
  if (oyun->monitor != NULL)
    g_signal_connect_swapped (oyun->monitor, "changed", G_CALLBACK (oyun_update), oyun);
  oyun_update (oyun);
}
