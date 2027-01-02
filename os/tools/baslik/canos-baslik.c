/* Pencere başlığındaki eski adı tanıdık adla değiştirir ("Belgeler - Thunar" -> "Belgeler - Dosya Gezgini"). Bu adlar programların içinde
   sabit yazılı, çeviriyle değişmiyor. Yalnız thunar ve mousepad'e yüklenir; açtıkları programlara geçmez. Derleme: derle.sh */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct _GtkWindow GtkWindow;
__attribute__ ((constructor)) static void kur (void) { unsetenv ("LD_PRELOAD"); }
__attribute__ ((visibility ("default"))) void gtk_window_set_title (GtkWindow *p, const char *t)
{
  static void (*asil) (GtkWindow *, const char *); static const char *const A[][2] = { { " - Thunar", " - Dosya Gezgini" }, { " - Mousepad", " - Not Defteri" } };
  if (!asil) asil = (void (*) (GtkWindow *, const char *)) dlsym (RTLD_NEXT, "gtk_window_set_title");
  size_t n = t ? strlen (t) : 0;
  for (int i = 0; i < 2; i++) {
    size_t s = strlen (A[i][0]); char *y;
    if (n > s && !strcmp (t + n - s, A[i][0]) && asprintf (&y, "%.*s%s", (int) (n - s), t, A[i][1]) > 0) { asil (p, y); free (y); return; }
  }
  asil (p, t);
}
