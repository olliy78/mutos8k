// Terminal ioctls: struct sgttyb / tchars / ttiocb of the guest (tty.h, tty2.c ttioccomm) on termios of the host.
// The host terminal is only touched when the guest sets something; the old settings come back when m8krun ends.
#include "m8krun.h"

#include <cerrno>
#include <cstring>
#include <fcntl.h>
#include <sys/ioctl.h>
#include <termios.h>
#include <unistd.h>

namespace {
int ttyfd = -1;
struct termios saved;

enum { G_CBREAK = 02, G_ECHO = 010, G_CRMOD = 020, G_RAW = 040, G_XTABS = 02000 };

void apply(int fd, const TtyState& s) {
    struct termios t = ttyfd >= 0 ? saved : termios();
    if (ttyfd < 0 && tcgetattr(fd, &t)) return;
    if (s.flags & G_RAW) {
        cfmakeraw(&t);
    } else {
        if (s.flags & G_CBREAK) {
            t.c_lflag &= ~ICANON;
            t.c_cc[VMIN] = 1;
            t.c_cc[VTIME] = 0;
        }
        if (s.flags & G_CRMOD) {
            t.c_iflag |= ICRNL;
            t.c_oflag |= OPOST | ONLCR;
        } else {
            t.c_iflag &= ~ICRNL;
            t.c_oflag &= ~ONLCR;
        }
        if (s.flags & G_XTABS) t.c_oflag |= TAB3;
    }
    if (s.flags & G_ECHO) t.c_lflag |= ECHO;
    else t.c_lflag &= ~ECHO;
    tcsetattr(fd, TCSADRAIN, &t);
}
}  // namespace

void tty_init() {                            // supervisor, before the first guest process
    TtyState& s = shm->tty;
    s.erase = 0x7F;
    s.kill = 0x15;
    s.flags = 0x518;
    const uint8_t tc[6] = {003, 034, 021, 023, 032, 0377};
    memcpy(s.tc, tc, 6);
    for (int fd = 0; fd < 3; fd++)
        if (isatty(fd) && tcgetattr(fd, &saved) == 0) {
            ttyfd = fcntl(fd, F_DUPFD_CLOEXEC, 200);
            break;
        }
}

void tty_restore() {
    if (ttyfd >= 0 && shm->tty.changed && tcgetpgrp(ttyfd) == getpgrp()) tcsetattr(ttyfd, TCSADRAIN, &saved);
}

int tty_ioctl(int hfd, uint16_t cmd, uint16_t addr) {
    TtyState& s = shm->tty;
    uint8_t b[12] = {s.ispeed, s.ospeed, s.erase, s.kill, uint8_t(s.flags >> 8), uint8_t(s.flags),
                     s.dly[0], s.dly[1], s.dly[2], s.dly[3], s.width, s.length};
    auto take = [&](unsigned n) {
        uint8_t in[12];
        if (!gread(addr, in, n)) return false;
        s.ispeed = in[0];
        s.ospeed = in[1];
        s.erase = in[2];
        s.kill = in[3];
        s.flags = uint16_t(in[4] << 8 | in[5]);
        if (n == 12) {
            memcpy(s.dly, in + 6, 4);
            s.width = in[10];
            s.length = in[11] & 0177;
        }
        s.changed = 1;
        apply(hfd, s);
        return true;
    };
    switch (cmd) {
    case ('t' << 8) | 0:                    // TIOCGETD
        return sword(addr, 0) ? 0 : V_EFAULT;
    case ('t' << 8) | 1: {                  // TIOCSETD: there is only discipline 0
        uint16_t d;
        if (!gword(addr, d)) return V_EFAULT;
        return d == 0 ? 0 : V_ENXIO;
    }
    case ('t' << 8) | 2:                    // TIOCHPCL
    case ('t' << 8) | 13:                   // TIOCEXCL
    case ('t' << 8) | 14:                   // TIOCNXCL
        return 0;
    case ('t' << 8) | 8:                    // TIOCGETP
        return gwrite(addr, b, 6) ? 0 : V_EFAULT;
    case ('t' << 8) | 9:                    // TIOCSETP
        tcdrain(hfd);
        tcflush(hfd, TCIFLUSH);
        return take(6) ? 0 : V_EFAULT;
    case ('t' << 8) | 10:                   // TIOCSETN
        return take(6) ? 0 : V_EFAULT;
    case ('t' << 8) | 11:                   // TIOCSETA
        return take(12) ? 0 : V_EFAULT;
    case ('t' << 8) | 12:                   // TIOCGETA
        return gwrite(addr, b, 12) ? 0 : V_EFAULT;
    case ('t' << 8) | 15: {                 // TIOCNRD
        int n = 0;
        ioctl(hfd, FIONREAD, &n);
        return sword(addr, uint16_t(n)) ? 0 : V_EFAULT;
    }
    case ('t' << 8) | 16:                   // TIOCFLUSH
        tcflush(hfd, TCIOFLUSH);
        return 0;
    case ('t' << 8) | 17:                   // TIOCSETC
        if (!gread(addr, s.tc, 6)) return V_EFAULT;
        return 0;
    case ('t' << 8) | 18:                   // TIOCGETC
        return gwrite(addr, s.tc, 6) ? 0 : V_EFAULT;
    default:
        return V_ENOTTY;
    }
}
