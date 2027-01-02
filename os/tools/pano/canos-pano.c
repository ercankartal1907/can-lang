/* canos-pano: pano geçmişi bekçisi. Kopyalanan son 25 yazıyı YALNIZ bellekte (XDG_RUNTIME_DIR, 0700) tutar; diske yazmaz, oturum kapanınca silinir.
   Parola yöneticilerinin "gizli" diye işaretlediği kopyalar (x-kde-passwordManagerHint) ve 256 KB'tan uzun yazılar alınmaz.
   Olay gelene kadar uyur. Liste penceresi: canos-pano-liste (Win+V).
   Derleme: gcc -Os -s -Wall -o canos-pano canos-pano.c -lX11 -lXfixes */
#include <X11/Xatom.h>
#include <X11/Xlib.h>
#include <X11/extensions/Xfixes.h>
#include <dirent.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <unistd.h>

enum { EN_COK = 25, SINIR = 256 * 1024 };
static Display *d;
static Window w;
static Atom PANO, HEDEF, UTF8, GIZLI, OZEL;

static int sessiz(Display *x, XErrorEvent *e) { (void)x; (void)e; return 0; }

/* Panoyu istenen türde ister; en çok 1 sn bekler. Dönen veri XFree ile bırakılır. */
static unsigned char *iste(Atom tur, Atom *gelen, unsigned long *n) {
    XEvent e;
    XDeleteProperty(d, w, OZEL);
    XConvertSelection(d, PANO, tur, OZEL, w, CurrentTime);
    XFlush(d);
    for (int i = 0; i < 100; i++) {
        if (XCheckTypedWindowEvent(d, w, SelectionNotify, &e)) {
            unsigned char *v = NULL; int bic; unsigned long kalan;
            if (e.xselection.property == None || e.xselection.target != tur) return NULL;
            if (XGetWindowProperty(d, w, OZEL, 0, SINIR / 4, True, AnyPropertyType, gelen, &bic, n, &kalan, &v) != Success) return NULL;
            if (kalan) { if (v) XFree(v); XDeleteProperty(d, w, OZEL); return NULL; }
            return v;
        }
        struct pollfd p = { ConnectionNumber(d), POLLIN, 0 };
        poll(&p, 1, 10);
    }
    return NULL;
}

static int sayi_mi(const struct dirent *g) { return g->d_name[0] >= '0' && g->d_name[0] <= '9'; }

static void sakla(const char *v, size_t n) {
    static unsigned long sira;
    struct dirent **l; char ad[32], gecici[] = ".yeni";
    if (strspn(v, " \t\r\n") >= n) return;
    int k = scandir(".", &l, sayi_mi, alphasort), kalan = 0;
    if (k < 0) return;
    for (int i = 0; i < k; i++) {               /* aynı yazı varsa eskisini sil, yenisi üste gelsin */
        struct stat s; int f = open(l[i]->d_name, O_RDONLY), ayni = 0;
        unsigned long no = strtoul(l[i]->d_name, NULL, 10);
        if (no >= sira) sira = no + 1;
        if (f >= 0) {
            if (!fstat(f, &s) && (size_t)s.st_size == n) { char *b = malloc(n); if (b) { ayni = read(f, b, n) == (ssize_t)n && !memcmp(b, v, n); free(b); } }
            close(f);
        }
        if (ayni) { unlink(l[i]->d_name); l[i]->d_name[0] = 0; } else kalan++;
    }
    for (int i = 0; i < k; i++) { if (l[i]->d_name[0] && kalan >= EN_COK) { unlink(l[i]->d_name); kalan--; } free(l[i]); }
    free(l);
    int f = open(gecici, O_WRONLY | O_CREAT | O_TRUNC, 0600);
    if (f < 0) return;
    snprintf(ad, sizeof ad, "%010lu", sira++);
    if (write(f, v, n) == (ssize_t)n) rename(gecici, ad); else unlink(gecici);
    close(f);
}

static void al(void) {
    Atom tur; unsigned long n = 0; int gizli = 0, yazi = 0;
    unsigned char *v = iste(HEDEF, &tur, &n);
    if (v && tur == XA_ATOM) for (unsigned long i = 0; i < n; i++) { Atom a = ((Atom *)v)[i]; gizli |= a == GIZLI; yazi |= a == UTF8; }
    if (v) XFree(v);
    if (gizli || !yazi) return;
    if ((v = iste(UTF8, &tur, &n))) { if (tur == UTF8 && n) sakla((char *)v, n); XFree(v); }
}

int main(void) {
    const char *k = getenv("XDG_RUNTIME_DIR"); char yol[512]; int o, h;
    if (!k || !(d = XOpenDisplay(NULL)) || !XFixesQueryExtension(d, &o, &h)) return 1;
    snprintf(yol, sizeof yol, "%s/canos-pano", k);
    mkdir(yol, 0700);
    if (chdir(yol)) return 1;
    int kilit = open(".kilit", O_CREAT | O_RDWR | O_CLOEXEC, 0600);
    if (kilit < 0 || flock(kilit, LOCK_EX | LOCK_NB)) return 0;     /* zaten çalışıyor */
    XSetErrorHandler(sessiz);
    w = XCreateSimpleWindow(d, DefaultRootWindow(d), 0, 0, 1, 1, 0, 0, 0);
    PANO = XInternAtom(d, "CLIPBOARD", False); HEDEF = XInternAtom(d, "TARGETS", False); UTF8 = XInternAtom(d, "UTF8_STRING", False);
    GIZLI = XInternAtom(d, "x-kde-passwordManagerHint", False); OZEL = XInternAtom(d, "CANOS_PANO", False);
    XFixesSelectSelectionInput(d, w, PANO, XFixesSetSelectionOwnerNotifyMask);
    for (;;) { XEvent e; XNextEvent(d, &e); if (e.type == o + XFixesSelectionNotify && ((XFixesSelectionNotifyEvent *)&e)->owner != None) al(); }
}
