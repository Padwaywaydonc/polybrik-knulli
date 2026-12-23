#ifndef PLATFORMS_SDL_IO_PIPEAUDIOOUT_H_
#define PLATFORMS_SDL_IO_PIPEAUDIOOUT_H_

#include "io/AudioHost.h"
#include "io/IAudioOut.h"

#include <atomic>
#include <cstdint>
#include <cstdio>
#include <string>
#include <sys/types.h>
#include <thread>

// --audio-pipe CMD: raw 16-bit stereo 44100 Hz PCM written to the stdin of a shell command, such as
// "pw-cat --playback --raw --rate 44100 -" to reach a sound server (Bluetooth headphones on
// Knulli). The pipe is shrunk to one page, so the blocking write paces the render thread at the
// reader's rate with about 23 ms of buffering on top of the reader's own latency.
class PipeAudioOut final : public IAudioOut
{
  public:
    PipeAudioOut(AudioHost& host, const char* command) : host(host), command(command) {}
    ~PipeAudioOut() override { stop(); }
    bool start() override;
    void stop() override;
    void printStats(FILE* to) const override;

  private:
    void run();
    AudioHost& host;
    std::string command;
    int fd = -1;
    pid_t child = -1;
    int pipeBytes = 0;
    std::thread thread;
    std::atomic<bool> stopFlag{false};
    std::atomic<bool> broken{false};
    std::atomic<bool> done{false};
    std::atomic<uint64_t> blocks{0};
};

#endif
