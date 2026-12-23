#include "io/PipeAudioOut.h"

#include <cerrno>
#include <csignal>
#include <cstring>
#include <fcntl.h>
#include <sys/wait.h>
#include <unistd.h>

bool PipeAudioOut::start()
{
    int p[2];
    if (pipe(p))
    {
        perror("audio pipe: pipe");
        return false;
    }
    signal(SIGPIPE, SIG_IGN);   // a reader that quits shows up as EPIPE from write()
    child = fork();
    if (child < 0)
    {
        perror("audio pipe: fork");
        ::close(p[0]);
        ::close(p[1]);
        return false;
    }
    if (child == 0)
    {
        dup2(p[0], 0);
        ::close(p[0]);
        ::close(p[1]);
        signal(SIGPIPE, SIG_DFL);
        execl("/bin/sh", "sh", "-c", command.c_str(), (char*)nullptr);
        _exit(127);
    }
    ::close(p[0]);
    fd = p[1];
    fcntl(fd, F_SETFD, FD_CLOEXEC);
#ifdef F_SETPIPE_SZ
    fcntl(fd, F_SETPIPE_SZ, 4096);   // Linux rounds up to one page: the smallest pipe there is
#endif
#ifdef F_GETPIPE_SZ
    pipeBytes = fcntl(fd, F_GETPIPE_SZ);
#endif
    stopFlag = false;
    broken = false;
    done = false;
    thread = std::thread(&PipeAudioOut::run, this);
    fprintf(stderr, "audio out: pipe to '%s' (pid %d, pipe %d bytes)\n", command.c_str(), (int)child, pipeBytes);
    return true;
}

void PipeAudioOut::run()
{
    struct Done { std::atomic<bool>& d; ~Done() { d = true; } } markDone{ done };
    int16_t block[2 * AudioHost::kBlockFrames];
    while (!stopFlag.load())
    {
        host.renderBlock(block);
        const char* p = reinterpret_cast<const char*>(block);
        size_t left = sizeof(block);
        while (left && !stopFlag.load())
        {
            const ssize_t n = write(fd, p, left);   // blocks while the reader is behind: the pacing
            if (n < 0)
            {
                if (errno == EINTR) continue;
                fprintf(stderr, "audio out: pipe write failed: %s; audio stops\n", strerror(errno));
                broken = true;
                return;
            }
            p += n;
            left -= (size_t)n;
        }
        blocks++;
    }
}

void PipeAudioOut::stop()
{
    stopFlag = true;
    // The writer finishes within a block or two while the reader drains the pipe; a reader that
    // stopped reading is ended, so the blocked write returns EPIPE.
    for (int i = 0; i < 30 && thread.joinable() && !done.load(); i++)
        usleep(10000);
    if (thread.joinable() && !done.load() && child > 0)
        kill(child, SIGTERM);
    if (thread.joinable())
        thread.join();
    if (fd >= 0)
    {
        ::close(fd);   // EOF for the reader
        fd = -1;
    }
    if (child > 0)
    {
        for (int i = 0; i < 30; i++)
        {
            if (waitpid(child, nullptr, WNOHANG) == child) { child = -1; break; }
            usleep(10000);
        }
        if (child > 0)
        {
            kill(child, SIGTERM);
            waitpid(child, nullptr, 0);
            child = -1;
        }
    }
}

void PipeAudioOut::printStats(FILE* to) const
{
    fprintf(to, "audio out: pipe '%s', %llu blocks%s\n", command.c_str(), (unsigned long long)blocks.load(),
            broken.load() ? ", reader quit" : "");
}
