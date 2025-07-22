#include "realtime_thread.hpp"

#include <pthread.h>
#include <sched.h>
#include <sys/mman.h>
#include <stdexcept>
#include <cerrno>
#include <cstring>

namespace master {

RealtimeThread::RealtimeThread(Config cfg, LoopFunction fn)
    : cfg_(cfg), fn_(std::move(fn))
{}

RealtimeThread::~RealtimeThread()
{
    stop();
}

void RealtimeThread::start()
{
    if (running_.load()) return;
    running_.store(true);

    thread_ = std::thread([this] { thread_entry(); });

    pthread_t handle = thread_.native_handle();

    /* Set SCHED_FIFO priority */
    struct sched_param param{};
    param.sched_priority = cfg_.priority;
    if (pthread_setschedparam(handle, SCHED_FIFO, &param) != 0)
        throw std::runtime_error(std::string("setschedparam: ") + strerror(errno));

    /* Pin to CPU */
    cpu_set_t cpuset;
    CPU_ZERO(&cpuset);
    CPU_SET(cfg_.cpu_affinity, &cpuset);
    if (pthread_setaffinity_np(handle, sizeof(cpu_set_t), &cpuset) != 0)
        throw std::runtime_error(std::string("setaffinity: ") + strerror(errno));
}

void RealtimeThread::stop()
{
    running_.store(false);
    if (thread_.joinable())
        thread_.join();
}

void RealtimeThread::thread_entry()
{
    /* Lock all current and future memory to prevent page faults */
    if (mlockall(MCL_CURRENT | MCL_FUTURE) != 0)
        return;

    /* Pre-fault the stack */
    char stack_prefault[65536];
    memset(stack_prefault, 0, sizeof(stack_prefault));

    struct timespec next;
    clock_gettime(CLOCK_MONOTONIC, &next);

    const long period_ns = cfg_.period_us * 1000L;

    while (running_.load()) {
        /* Advance next wakeup */
        next.tv_nsec += period_ns;
        while (next.tv_nsec >= 1000000000L) {
            next.tv_nsec -= 1000000000L;
            next.tv_sec++;
        }

        fn_();

        clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &next, nullptr);
    }
}

} // namespace master
