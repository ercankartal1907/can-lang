/* Oturumdaki ilk GTK programı ekranın OpenGL biçimlerine bakıp sonucu kök pencereye (GDK_VISUALS) yazar; sonrakiler onu okur.
   İlk program xfce4-session olunca sürücü ve LLVM oturum boyunca onun belleğinde kalıyordu. Aynı işi bu kısa süreç yapar ve biter.
   Derleme: gcc -O2 -s -o gl-hazirla gl-hazirla.c -l:libgdk-3.so.0 */
#include <unistd.h>
int gdk_init_check(int *, char ***);
void *gdk_display_get_default(void);
void gdk_display_sync(void *);
int main(int n, char **a) {
  alarm(5);                       /* sürücü takılırsa oturum beklemesin; xfce4-session eskisi gibi kendisi bakar */
  if (gdk_init_check(&n, &a)) gdk_display_sync(gdk_display_get_default());
  _exit(0);
}
