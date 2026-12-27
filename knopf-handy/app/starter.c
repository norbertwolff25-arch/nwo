/* Startprogramm der Mini-App „Knopf-Handy“. macOS vergibt die Freigabe für Google Drive je App, deshalb
   läuft handy.py als Kind dieser App. Gestartet wird nur die Datei handy.py im selben Ordner wie die App. */
#include <limits.h>
#include <mach-o/dyld.h>
#include <signal.h>
#include <spawn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>

extern char **environ;
static volatile pid_t kind = 0;

static void weitergeben(int s) { if (kind > 0) kill(kind, s); }

int main(int argc, char **argv) {
    char roh[PATH_MAX], pfad[PATH_MAX], skript[PATH_MAX + 16];
    uint32_t n = sizeof roh;
    if (_NSGetExecutablePath(roh, &n) || !realpath(roh, pfad)) return 1;
    for (int i = 0; i < 4; i++) {  /* Knopf-Handy.app/Contents/MacOS/Knopf-Handy */
        char *s = strrchr(pfad, '/');
        if (!s) return 1;
        *s = 0;
    }
    snprintf(skript, sizeof skript, "%s/handy.py", pfad);
    int frage = argc > 1 && !strcmp(argv[1], "--freigabe");
    char *args[] = {"/usr/bin/python3", skript, frage ? "--freigabe" : NULL, NULL};
    signal(SIGTERM, weitergeben);
    signal(SIGINT, weitergeben);
    pid_t p;
    if (posix_spawn(&p, args[0], NULL, NULL, args, environ)) return 1;
    kind = p;
    int st;
    while (waitpid(p, &st, 0) < 0) {}
    return WIFEXITED(st) ? WEXITSTATUS(st) : 1;
}
