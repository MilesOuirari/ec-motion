#pragma once

#include <thread>
#include <atomic>
#include <functional>

namespace master {

using LoopFunction = std::function<void()>;

/**
 * Real-time thread wrapper.
 *
 * Runs fn at `period_us` intervals using CLOCK_MONOTONIC + SCHED_FIFO.
 * Pins to `cpu_affinity` and locks all memory before the loop starts.
 */
class RealtimeThread {
public:
    struct Config {
        int  priority     = 90;   /* SCHED_FIFO priority (1-99) */
        int  cpu_affinity = 2;    /* isolcpus core */
        long period_us    = 1000; /* 1 ms = 1 kHz */
    };

    RealtimeThread(Config cfg, LoopFunction fn);
    ~RealtimeThread();

    RealtimeThread(const RealtimeThread&)            = delete;
    RealtimeThread& operator=(const RealtimeThread&) = delete;

    void start();
    void stop();
    bool is_running() const { return running_.load(); }

private:
    void thread_entry();

    Config          cfg_;
    LoopFunction    fn_;
    std::thread     thread_;
    std::atomic<bool> running_{false};
};

} // namespace master
