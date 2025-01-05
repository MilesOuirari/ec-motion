cmake_minimum_required(VERSION 3.16)
project(ethercat-motion-controller VERSION 1.0.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

add_compile_options(-Wall -Wextra -Wpedantic -Werror)

# ── Simulation (no hardware required) ────────────────────────────────
add_library(motor_sim STATIC
    sim/motor_sim.cpp
)
target_include_directories(motor_sim PUBLIC sim hal)

# ── Control library ───────────────────────────────────────────────────
add_library(control_lib STATIC
    control/cascade_controller.cpp
)
target_include_directories(control_lib PUBLIC control)

# ── Real-time thread ──────────────────────────────────────────────────
add_library(rt_thread STATIC
    master/realtime_thread.cpp
)
target_include_directories(rt_thread PUBLIC master)
target_link_libraries(rt_thread PUBLIC pthread)

# ── Main executable (requires SOEM EtherCAT library) ─────────────────
find_library(SOEM_LIB soem PATHS /usr/local/lib /opt/etherlab/lib)
if(SOEM_LIB)
    add_executable(ethercat_controller master/ec_master.cpp)
    target_link_libraries(ethercat_controller
        PRIVATE control_lib motor_sim rt_thread ${SOEM_LIB}
    )
endif()

# ── Tests ─────────────────────────────────────────────────────────────
option(BUILD_TESTS "Build unit tests" ON)
if(BUILD_TESTS)
    find_package(Catch2 QUIET)
    if(Catch2_FOUND)
        enable_testing()
        add_executable(test_pid tests/test_pid.cpp)
        target_link_libraries(test_pid PRIVATE control_lib motor_sim Catch2::Catch2)
        add_test(NAME pid_controller COMMAND test_pid)
    endif()
endif()
