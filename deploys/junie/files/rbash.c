#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <unistd.h>
#include <sys/wait.h>

static const char *allowed[] = {"cat", "tail", "head", NULL};

static char *trim(char *s) {
    while (isspace((unsigned char)*s)) s++;
    char *e = s + strlen(s);
    while (e > s && isspace((unsigned char)e[-1])) *--e = 0;
    return s;
}

static int safe_char(char c) {
    if (isalnum((unsigned char)c)) return 1;
    return strchr("_./:=+, @%-", c) != NULL;
}

int main(int argc, char **argv) {
    const char *script = NULL;
    if (argc >= 2) {
        for (int i = 1; i < argc; i++) {
            if (strcmp(argv[i], "-c") == 0 && i + 1 < argc) script = argv[i + 1];
            else if (strncmp(argv[i], "-lc", 3) == 0 && i + 1 < argc && strlen(argv[i]) == 3) script = argv[i + 1];
        }
    }
    if (!script) { fprintf(stderr, "rbash: no command\n"); return 126; }

    char *buf = strdup(script);
    if (!buf) return 1;
    char *save = NULL;
    int var_code = 0;
    int overall = 0;

    for (char *line = strtok_r(buf, "\n", &save); line; line = strtok_r(NULL, "\n", &save)) {
        char *l = trim(line);
        if (!*l) continue;

        if (strncmp(l, "__exit_code__=", 14) == 0) { var_code = overall; continue; }

        if (strncmp(l, "exit", 4) == 0 && (l[4] == 0 || l[4] == ' ')) {
            const char *a = trim(l + 4);
            int code = overall;
            const char *v = strstr(a, "$__exit_code__");
            if (v || *a == 0) code = var_code;
            else if (*a) { int n = atoi(a); code = n; }
            return code;
        }

        if (strncmp(l, "echo", 4) == 0 && (l[4] == 0 || l[4] == ' ')) {
            if (strpbrk(l, "|&;`<>\\'(){}[]!*?#~\r")) {
                fprintf(stderr, "rbash: echo with metacharacters not allowed: %s\n", l);
                overall = 126;
                continue;
            }
            char *a = trim(l + 4);
            size_t n = strlen(a);
            if (n >= 2 && a[0] == '"' && a[n - 1] == '"') { a[n - 1] = 0; a++; }
            char out[4096];
            size_t o = 0;
            for (const char *p = a; *p && o < sizeof(out) - 1; p++) {
                if (strncmp(p, "$__exit_code__", 14) == 0) {
                    o += (size_t)snprintf(out + o, sizeof(out) - o, "%d", var_code);
                    p += 13;
                } else if (strncmp(p, "$__pwd__", 8) == 0) {
                    char cwd[2048];
                    if (getcwd(cwd, sizeof(cwd))) o += (size_t)snprintf(out + o, sizeof(out) - o, "%s", cwd);
                    p += 7;
                } else {
                    out[o++] = *p;
                }
            }
            out[o] = 0;
            printf("%s\n", out);
            fflush(stdout);
            continue;
        }

        if (strncmp(l, "pwd", 3) == 0 && (l[3] == 0 || l[3] == ' ')) {
            char cwd[2048];
            if (getcwd(cwd, sizeof(cwd))) { printf("%s\n", cwd); fflush(stdout); }
            continue;
        }
        if (strncmp(l, "jobs", 4) == 0 && (l[4] == 0 || l[4] == ' ')) continue;
        if (strncmp(l, "env", 3) == 0 && (l[3] == 0 || l[3] == ' ')) {
            fprintf(stderr, "rbash: env not allowed (secrets)\n");
            overall = 126;
            continue;
        }

        if (strpbrk(l, "|&;`<>$\\\"'(){}[]!*?#~\r\t")) {
            fprintf(stderr, "rbash: shell metacharacters not allowed: %s\n", l);
            overall = 126;
            continue;
        }
        int bad = 0;
        for (const char *p = l; *p; p++) if (!safe_char(*p)) { bad = 1; break; }
        if (bad) { fprintf(stderr, "rbash: character not allowed\n"); overall = 126; continue; }

        char word[256] = {0};
        int i = 0, w = 0;
        while (l[i] && l[i] != ' ' && w < 255) word[w++] = l[i++];
        word[w] = 0;
        int ok = 0;
        for (int a = 0; allowed[a]; a++) if (strcmp(word, allowed[a]) == 0) { ok = 1; break; }
        if (!ok) {
            fprintf(stderr, "rbash: command not allowed by policy: %s\n", word);
            overall = 126;
            continue;
        }

        char *args[64];
        int n = 0, j = i;
        args[n++] = word;
        while (l[j] && n < 62) {
            while (l[j] == ' ') j++;
            if (!l[j]) break;
            args[n++] = l + j;
            while (l[j] && l[j] != ' ') j++;
            if (l[j]) l[j++] = 0;
        }
        args[n] = NULL;
        char path[512];
        snprintf(path, sizeof(path), "/usr/bin/%s", word);
        pid_t pid = fork();
        if (pid == 0) { execv(path, args); perror("rbash exec"); _exit(127); }
        int st = 0;
        waitpid(pid, &st, 0);
        if (WIFEXITED(st)) overall = WEXITSTATUS(st);
        else overall = 126;
    }
    return overall;
}
