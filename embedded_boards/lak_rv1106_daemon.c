/*
 * lak_rv1106_daemon.c — Ultra-Lightweight Native C CNC Motion & GPIO HTTP Daemon for Stock Luckfox RV1106 Buildroot
 * Zero Python required! Runs in <1.5 MB RAM alongside `rkipc` (which streams SC3336 3MP RTSP at rtsp://172.32.0.93/live/0).
 *
 * Cross-compile with Luckfox RV1106 SDK toolchain:
 *   arm-rockchip830-linux-uclibcgnueabihf-gcc -O2 -pthread lak_rv1106_daemon.c -lm -o lak_rv1106_daemon
 * Or compile directly on Luckfox Ubuntu:
 *   gcc -O2 -pthread lak_rv1106_daemon.c -lm -o lak_rv1106_daemon
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <math.h>
#include <pthread.h>
#include <arpa/inet.h>
#include <sys/socket.h>

/* Rockchip RV1106 Linux Sysfs GPIO Numbers (`bank*32 + group*8 + index`) */
#define PIN_ENA          55  /* GPIO1_C7 -> ULN2803A -> 3x A4988 EN */
#define PIN_Y1_STEP      54  /* GPIO1_C6 */
#define PIN_Y1_DIR       53  /* GPIO1_C5 */
#define PIN_Y2_STEP      52  /* GPIO1_C4 */
#define PIN_Y2_DIR       57  /* GPIO1_D1 */
#define PIN_X_STEP       56  /* GPIO1_D0 */
#define PIN_X_DIR        58  /* GPIO1_D2 */
#define PIN_LED_RELAY    59  /* GPIO1_D3 -> 5V Relay Ring LED Ø66mm */

#define PIN_KW11_Y1_HOME 64  /* GPIO2_A0 (NC -> HIGH when triggered) */
#define PIN_KW11_Y2_HOME 65  /* GPIO2_A1 */
#define PIN_KW11_Y_MAX   66  /* GPIO2_A2 */
#define PIN_KW11_X_HOME  67  /* GPIO2_A3 */
#define PIN_KW11_X_MAX   68  /* GPIO2_A4 */

#define STEPS_PER_MM     80.0

static int g_fds[128];
static volatile int g_abort = 0;
static volatile int g_x_steps = 0;
static volatile int g_y_steps = 0;
static volatile int g_motors_on = 1;
static volatile int g_led_on = 0;
static volatile int g_is_homed = 0;
static char g_state[16] = "IDLE";
static pthread_mutex_t g_lock = PTHREAD_MUTEX_INITIALIZER;

static void gpio_export_setup(int pin, int is_out) {
    char path[64], buf[16];
    snprintf(path, sizeof(path), "/sys/class/gpio/gpio%d", pin);
    if (access(path, F_OK) != 0) {
        int efd = open("/sys/class/gpio/export", O_WRONLY);
        if (efd >= 0) {
            int n = snprintf(buf, sizeof(buf), "%d", pin);
            (void)write(efd, buf, n);
            close(efd);
            usleep(15000);
        }
    }
    snprintf(path, sizeof(path), "/sys/class/gpio/gpio%d/direction", pin);
    int dfd = open(path, O_WRONLY);
    if (dfd >= 0) {
        (void)write(dfd, is_out ? "out" : "in", is_out ? 3 : 2);
        close(dfd);
    }
    snprintf(path, sizeof(path), "/sys/class/gpio/gpio%d/value", pin);
    g_fds[pin] = open(path, is_out ? O_RDWR : O_RDONLY);
}

static inline void gpio_set(int pin, int val) {
    int fd = g_fds[pin];
    if (fd >= 0) {
        lseek(fd, 0, SEEK_SET);
        (void)write(fd, val ? "1" : "0", 1);
    }
}

static inline int gpio_get(int pin) {
    int fd = g_fds[pin];
    char c = '0';
    if (fd >= 0) {
        lseek(fd, 0, SEEK_SET);
        if (read(fd, &c, 1) == 1) return (c == '1') ? 1 : 0;
    }
    return 0;
}

typedef struct { double tx, ty, spd; } MoveArgs;

static void move_linear_raw(double tx_mm, double ty_mm, double spd_mm_s, int ignore_limits) {
    int nx = (int)llround(tx_mm * STEPS_PER_MM) - g_x_steps;
    int ny = (int)llround(ty_mm * STEPS_PER_MM) - g_y_steps;
    int ax = abs(nx), ay = abs(ny);
    int total = (ax > ay) ? ax : ay;
    if (total <= 0) return;

    double dist = hypot((double)nx / STEPS_PER_MM, (double)ny / STEPS_PER_MM);
    if (spd_mm_s < 2.0) spd_mm_s = 2.0;
    if (spd_mm_s > 150.0) spd_mm_s = 150.0;
    useconds_t dt_us = (useconds_t)((dist / spd_mm_s / (double)total) * 1e6);
    if (dt_us < 8) dt_us = 8;

    gpio_set(PIN_X_DIR, nx >= 0 ? 1 : 0);
    gpio_set(PIN_Y1_DIR, ny >= 0 ? 1 : 0);
    gpio_set(PIN_Y2_DIR, ny >= 0 ? 1 : 0);

    int acc_x = 0, acc_y = 0;
    int sx = (nx >= 0) ? 1 : -1;
    int sy = (ny >= 0) ? 1 : -1;

    for (int i = 0; i < total; ++i) {
        if (g_abort) return;
        if (!ignore_limits && ((i & 15) == 0)) {
            if ((nx > 0 && gpio_get(PIN_KW11_X_MAX)) || (nx < 0 && gpio_get(PIN_KW11_X_HOME)) ||
                (ny > 0 && gpio_get(PIN_KW11_Y_MAX)) || (ny < 0 && gpio_get(PIN_KW11_Y1_HOME))) {
                pthread_mutex_lock(&g_lock);
                strcpy(g_state, "ALARM");
                pthread_mutex_unlock(&g_lock);
                return;
            }
        }
        acc_x += ax; acc_y += ay;
        int do_x = (acc_x >= total), do_y = (acc_y >= total);
        if (do_x) { acc_x -= total; gpio_set(PIN_X_STEP, 1); g_x_steps += sx; }
        if (do_y) { acc_y -= total; gpio_set(PIN_Y1_STEP, 1); gpio_set(PIN_Y2_STEP, 1); g_y_steps += sy; }
        usleep(5);
        if (do_x) gpio_set(PIN_X_STEP, 0);
        if (do_y) { gpio_set(PIN_Y1_STEP, 0); gpio_set(PIN_Y2_STEP, 0); }
        usleep(dt_us - 5);
    }
}

static void *thread_move(void *arg) {
    MoveArgs *m = (MoveArgs *)arg;
    move_linear_raw(m->tx, m->ty, m->spd, 0);
    free(m);
    pthread_mutex_lock(&g_lock);
    if (strcmp(g_state, "ALARM") != 0) strcpy(g_state, "IDLE");
    pthread_mutex_unlock(&g_lock);
    return NULL;
}

static void *thread_home(void *arg) {
    (void)arg;
    double speeds[2] = {40.0, 6.0};
    double backoffs[2] = {6.0, 0.0};
    for (int s = 0; s < 2 && !g_abort; ++s) {
        gpio_set(PIN_Y1_DIR, 0); gpio_set(PIN_Y2_DIR, 0);
        useconds_t dt = (useconds_t)(1e6 / (speeds[s] * STEPS_PER_MM));
        int y1_ok = 0, y2_ok = 0;
        for (int i = 0; i < 160000 && !g_abort; ++i) {
            if (!y1_ok && gpio_get(PIN_KW11_Y1_HOME)) y1_ok = 1;
            if (!y2_ok && gpio_get(PIN_KW11_Y2_HOME)) y2_ok = 1;
            if (y1_ok && y2_ok) break;
            if (!y1_ok) gpio_set(PIN_Y1_STEP, 1);
            if (!y2_ok) gpio_set(PIN_Y2_STEP, 1);
            usleep(5);
            gpio_set(PIN_Y1_STEP, 0); gpio_set(PIN_Y2_STEP, 0);
            usleep(dt > 6 ? dt - 5 : 5);
        }
        g_y_steps = 0;
        if (backoffs[s] > 0.0) move_linear_raw(g_x_steps / STEPS_PER_MM, backoffs[s], 20.0, 1);
    }
    for (int s = 0; s < 2 && !g_abort; ++s) {
        gpio_set(PIN_X_DIR, 0);
        useconds_t dt = (useconds_t)(1e6 / (speeds[s] * STEPS_PER_MM));
        for (int i = 0; i < 80000 && !g_abort; ++i) {
            if (gpio_get(PIN_KW11_X_HOME)) break;
            gpio_set(PIN_X_STEP, 1);
            usleep(5);
            gpio_set(PIN_X_STEP, 0);
            usleep(dt > 6 ? dt - 5 : 5);
        }
        g_x_steps = 0;
        if (backoffs[s] > 0.0) move_linear_raw(backoffs[s], 0.0, 20.0, 1);
    }
    g_is_homed = 1;
    pthread_mutex_lock(&g_lock);
    if (strcmp(g_state, "ALARM") != 0) strcpy(g_state, "IDLE");
    pthread_mutex_unlock(&g_lock);
    return NULL;
}

static double parse_json_num(const char *body, const char *key, double def_val) {
    char pat[32];
    snprintf(pat, sizeof(pat), "\"%s\"", key);
    const char *p = strstr(body, pat);
    if (!p) return def_val;
    p = strchr(p, ':');
    return p ? atof(p + 1) : def_val;
}

static int parse_json_bool(const char *body, const char *key, int def_val) {
    char pat[32];
    snprintf(pat, sizeof(pat), "\"%s\"", key);
    const char *p = strstr(body, pat);
    if (!p) return def_val;
    p = strchr(p, ':');
    if (!p) return def_val;
    while (*++p == ' ');
    if (*p == 't' || *p == '1') return 1;
    if (*p == 'f' || *p == '0') return 0;
    return def_val;
}

int main(int argc, char **argv) {
    int port = (argc > 1) ? atoi(argv[1]) : 8090;
    for (int i = 0; i < 128; ++i) g_fds[i] = -1;

    int outs[] = {PIN_ENA, PIN_Y1_STEP, PIN_Y1_DIR, PIN_Y2_STEP, PIN_Y2_DIR, PIN_X_STEP, PIN_X_DIR, PIN_LED_RELAY};
    int ins[]  = {PIN_KW11_Y1_HOME, PIN_KW11_Y2_HOME, PIN_KW11_Y_MAX, PIN_KW11_X_HOME, PIN_KW11_X_MAX};
    for (int i = 0; i < 8; ++i) gpio_export_setup(outs[i], 1);
    for (int i = 0; i < 5; ++i) gpio_export_setup(ins[i], 0);
    gpio_set(PIN_ENA, 1);
    gpio_set(PIN_LED_RELAY, 0);

    int srv = socket(AF_INET, SOCK_STREAM, 0);
    int opt = 1;
    setsockopt(srv, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt));
    struct sockaddr_in addr;
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = INADDR_ANY;
    addr.sin_port = htons((uint16_t)port);
    if (bind(srv, (struct sockaddr *)&addr, sizeof(addr)) < 0 || listen(srv, 8) < 0) {
        perror("bind/listen");
        return 1;
    }
    printf("[LAK-RV1106-DAEMON] Ready on http://0.0.0.0:%d\n", port);

    char req[2048], json[1024], resp[1400];
    while (1) {
        int cli = accept(srv, NULL, NULL);
        if (cli < 0) continue;
        int n = (int)read(cli, req, sizeof(req) - 1);
        if (n > 0) {
            req[n] = '\0';
            const char *body = strstr(req, "\r\n\r\n");
            body = body ? (body + 4) : "";

            if (strncmp(req, "POST /api/move", 14) == 0) {
                MoveArgs *m = (MoveArgs *)malloc(sizeof(MoveArgs));
                m->tx = parse_json_num(body, "x", 0.0);
                m->ty = parse_json_num(body, "y", 0.0);
                m->spd = parse_json_num(body, "speed", 75.0);
                g_abort = 0;
                pthread_mutex_lock(&g_lock); strcpy(g_state, "RUN"); pthread_mutex_unlock(&g_lock);
                pthread_t tid; pthread_create(&tid, NULL, thread_move, m); pthread_detach(tid);
            } else if (strncmp(req, "POST /api/home", 14) == 0) {
                g_abort = 0;
                pthread_mutex_lock(&g_lock); strcpy(g_state, "HOMING"); pthread_mutex_unlock(&g_lock);
                pthread_t tid; pthread_create(&tid, NULL, thread_home, NULL); pthread_detach(tid);
            } else if (strncmp(req, "POST /api/stop", 14) == 0) {
                g_abort = 1;
                pthread_mutex_lock(&g_lock); strcpy(g_state, "IDLE"); pthread_mutex_unlock(&g_lock);
            } else if (strncmp(req, "POST /api/reset_alarm", 21) == 0) {
                g_abort = 0;
                pthread_mutex_lock(&g_lock); strcpy(g_state, "IDLE"); pthread_mutex_unlock(&g_lock);
            } else if (strncmp(req, "POST /api/led", 13) == 0) {
                g_led_on = parse_json_bool(body, "enabled", 0);
                gpio_set(PIN_LED_RELAY, g_led_on);
            } else if (strncmp(req, "POST /api/motors", 16) == 0) {
                g_motors_on = parse_json_bool(body, "enabled", 1);
                gpio_set(PIN_ENA, g_motors_on);
            }

            snprintf(json, sizeof(json),
                "{\"ok\":true,\"board_id\":\"luckfox_rv1106\",\"hw_ready\":true,\"state\":\"%s\","
                "\"is_homed\":%s,\"mpos\":{\"x\":%.2f,\"y\":%.2f},\"motors_enabled\":%s,\"ring_led_on\":%s,"
                "\"switches\":{\"y1_home\":%s,\"y2_home\":%s,\"y_max\":%s,\"x_home\":%s,\"x_max\":%s}}",
                g_state, g_is_homed ? "true" : "false",
                g_x_steps / STEPS_PER_MM, g_y_steps / STEPS_PER_MM,
                g_motors_on ? "true" : "false", g_led_on ? "true" : "false",
                gpio_get(PIN_KW11_Y1_HOME) ? "true" : "false",
                gpio_get(PIN_KW11_Y2_HOME) ? "true" : "false",
                gpio_get(PIN_KW11_Y_MAX) ? "true" : "false",
                gpio_get(PIN_KW11_X_HOME) ? "true" : "false",
                gpio_get(PIN_KW11_X_MAX) ? "true" : "false");
            int rn = snprintf(resp, sizeof(resp),
                "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: %d\r\nConnection: close\r\n\r\n%s",
                (int)strlen(json), json);
            (void)write(cli, resp, rn);
        }
        close(cli);
    }
    return 0;
}
