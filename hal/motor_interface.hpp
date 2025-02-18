#pragma once

#include <cstdint>
#include <string>

namespace hal {

struct MotorStatus {
    double   position_rad  = 0.0;  /* encoder position */
    double   velocity_rps  = 0.0;  /* velocity rad/s */
    double   torque_nm     = 0.0;  /* actual torque */
    double   temperature_c = 0.0;
    uint16_t status_word   = 0;    /* CiA 402 status word */
    bool     fault         = false;
    bool     target_reached = false;
};

/**
 * Abstract motor interface (PIMPL pattern).
 * Concrete implementations: EtherCAT, simulation, CAN.
 *
 * Thread-safe: implementations must allow concurrent read/write.
 */
class MotorInterface {
public:
    virtual ~MotorInterface() = default;

    virtual bool  init()    = 0;
    virtual void  deinit()  = 0;
    virtual bool  enable()  = 0;
    virtual void  disable() = 0;

    /* Write torque/effort setpoint in range [-1.0, 1.0] */
    virtual void  set_effort(double effort) = 0;

    /* Read current state */
    virtual MotorStatus status() const = 0;

    virtual std::string name() const = 0;
};

} // namespace hal
