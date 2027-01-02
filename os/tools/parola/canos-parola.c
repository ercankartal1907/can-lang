/* canos-parola: bir program yönetici izni isteyince (pkexec, disk, ağ, yazıcı) parola penceresini açan bekçi.
   Pencereyi zenity çizer ve yalnız gerekince açılır; bu yüzden bekleyen kısım çok az bellek tutar. Parola yalnız polkit'e verilir, saklanmaz.
   Derleme: gcc -Os -s -Wall -o canos-parola canos-parola.c $(pkg-config --cflags --libs polkit-agent-1) */
#define POLKIT_AGENT_I_KNOW_API_IS_SUBJECT_TO_CHANGE
#include <polkitagent/polkitagent.h>
#include <string.h>
#include <unistd.h>

typedef struct { PolkitAgentListener ust; } Bekci;
typedef struct { PolkitAgentListenerClass ust; } BekciClass;
G_DEFINE_TYPE(Bekci, bekci, POLKIT_AGENT_TYPE_LISTENER)

typedef struct { GTask *gorev; PolkitIdentity *kim; char *cerez, *mesaj; PolkitAgentSession *oturum; GSubprocess *pencere; GCancellable *c; int deneme; gboolean vazgecti; } Is;

static void baslat(Is *i);

static void bitir(Is *i, gboolean oldu) {
    if (i->c) { g_signal_handlers_disconnect_by_data(i->c, i); g_object_unref(i->c); }
    if (oldu) g_task_return_boolean(i->gorev, TRUE);
    else g_task_return_new_error(i->gorev, POLKIT_ERROR, POLKIT_ERROR_CANCELLED, "vazgecildi");
    g_clear_object(&i->oturum); g_clear_object(&i->pencere); g_object_unref(i->gorev); g_object_unref(i->kim); g_free(i->cerez); g_free(i->mesaj); g_free(i);
}

static void parola_geldi(GObject *k, GAsyncResult *s, gpointer v) {
    Is *i = v; char *p = NULL;
    g_subprocess_communicate_utf8_finish(G_SUBPROCESS(k), s, &p, NULL, NULL);
    gboolean tamam = p && g_subprocess_get_if_exited(G_SUBPROCESS(k)) && g_subprocess_get_exit_status(G_SUBPROCESS(k)) == 0;
    g_clear_object(&i->pencere);
    if (tamam) { p[strcspn(p, "\n")] = 0; polkit_agent_session_response(i->oturum, p); }
    else { i->vazgecti = TRUE; polkit_agent_session_cancel(i->oturum); }
    if (p) { explicit_bzero(p, strlen(p)); g_free(p); }
}

static void istek(PolkitAgentSession *o, const char *soru, gboolean yanki, gpointer v) {
    Is *i = v; (void)o; (void)soru; (void)yanki;
    char *metin = g_strdup_printf("%s%s\n\nParolan:", i->deneme > 1 ? "Parola yanlış, yeniden dene.\n\n" : "", i->mesaj);
    i->pencere = g_subprocess_new(G_SUBPROCESS_FLAGS_STDOUT_PIPE | G_SUBPROCESS_FLAGS_STDERR_SILENCE, NULL,
        "zenity", "--entry", "--hide-text", "--title=Yönetici izni", "--width=420", "--text", metin, NULL);
    g_free(metin);
    if (i->pencere) g_subprocess_communicate_utf8_async(i->pencere, NULL, NULL, parola_geldi, i);
    else { i->vazgecti = TRUE; polkit_agent_session_cancel(o); }
}

static void sonuc(PolkitAgentSession *o, gboolean izin, gpointer v) {
    Is *i = v; (void)o;
    g_signal_handlers_disconnect_by_data(i->oturum, i);
    if (!izin && !i->vazgecti && i->deneme < 3) { g_clear_object(&i->oturum); baslat(i); return; }
    bitir(i, izin);
}

static void baslat(Is *i) {
    i->deneme++;
    i->oturum = polkit_agent_session_new(i->kim, i->cerez);
    g_signal_connect(i->oturum, "request", G_CALLBACK(istek), i);
    g_signal_connect(i->oturum, "completed", G_CALLBACK(sonuc), i);
    polkit_agent_session_initiate(i->oturum);
}

/* İsteyen program vazgeçti: açık pencere kapanır, parola_geldi oturumu iptal eder. */
static void iptal(GCancellable *c, gpointer v) { Is *i = v; (void)c; if (i->pencere) g_subprocess_send_signal(i->pencere, 15); }

static void sor(PolkitAgentListener *l, const gchar *eylem, const gchar *mesaj, const gchar *simge, PolkitDetails *d, const gchar *cerez,
                GList *kimler, GCancellable *c, GAsyncReadyCallback geri, gpointer v) {
    (void)eylem; (void)simge; (void)d;
    Is *i = g_new0(Is, 1); PolkitIdentity *kim = kimler->data;
    for (GList *k = kimler; k; k = k->next)       /* oturumun sahibi yöneticiyse onun parolası sorulur */
        if (POLKIT_IS_UNIX_USER(k->data) && polkit_unix_user_get_uid(POLKIT_UNIX_USER(k->data)) == (gint)getuid()) kim = k->data;
    i->gorev = g_task_new(l, NULL, geri, v); i->kim = g_object_ref(kim); i->cerez = g_strdup(cerez); i->mesaj = g_markup_escape_text(mesaj, -1);
    if (c) { i->c = g_object_ref(c); g_signal_connect(c, "cancelled", G_CALLBACK(iptal), i); }
    baslat(i);
}

static gboolean sor_bitti(PolkitAgentListener *l, GAsyncResult *s, GError **h) { (void)l; return g_task_propagate_boolean(G_TASK(s), h); }

static void bekci_init(Bekci *b) { (void)b; }
static void bekci_class_init(BekciClass *s) { s->ust.initiate_authentication = sor; s->ust.initiate_authentication_finish = sor_bitti; }

int main(void) {
    GError *h = NULL; PolkitSubject *o = polkit_unix_session_new_for_process_sync(getpid(), NULL, &h);
    if (!o) { g_printerr("oturum yok: %s\n", h->message); return 1; }
    if (!polkit_agent_listener_register(g_object_new(bekci_get_type(), NULL), POLKIT_AGENT_REGISTER_FLAGS_NONE, o, NULL, NULL, &h)) {
        g_printerr("%s\n", h->message); return 0;     /* başka bir parola bekçisi zaten çalışıyor */
    }
    g_main_loop_run(g_main_loop_new(NULL, FALSE));
}
