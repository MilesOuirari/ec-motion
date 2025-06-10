#pragma once

#include "../hal/motor_interface.hpp"
#include <string>

namespace sim {

/**
 * Second-order motor simulation for CI and offline testing.
 * Models: J * dω/dt = τ - B * ω
 *
 * No hardware required — allows full controller tests in GitHub Actions.
 */
class MotorSim : public hal::MotorInterface {
public:
    explicit MotorSim(const std::string& name = "sim_motor_0");
    ~MotorSim() override;

    bool  init()    override;
    void  deinit()  override;
    bool  enable()  override;
    void  disable() override;
    void  set_effort(double effort) override;
    hal::MotorStatus status() const override;
    std::string      name()   const override;

private:
    std::string name_;
    struct Impl;
    Impl *impl_;
};

} // namespace sim
