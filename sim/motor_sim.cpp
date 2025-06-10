#include "motor_sim.hpp"

#include <cmath>
#include <mutex>

namespace sim {

struct MotorSim::Impl {
    mutable std::mutex mu;
    double position  = 0.0;
    double velocity  = 0.0;
    double effort    = 0.0;
    bool   enabled   = false;
    bool   fault     = false;

    /* Second-order linear motor model:
       J * dω/dt = τ_cmd - B * ω
       J = inertia (kg·m²), B = damping (N·m·s) */
    double J = 0.01;  /* inertia */
    double B = 0.1;   /* viscous damping */

    void step(double dt_s)
    {
        if (!enabled || fault) return;
        /* τ = effort * max_torque (1 N·m max) */
        double tau = effort;
        double alpha = (tau - B * velocity) / J;
        velocity += alpha * dt_s;
        position += velocity * dt_s;
    }
};

MotorSim::MotorSim(const std::string& name)
    : name_(name), impl_(new Impl)
{}

MotorSim::~MotorSim() { delete impl_; }

bool MotorSim::init()   { return true; }
void MotorSim::deinit() { disable(); }

bool MotorSim::enable()
{
    std::lock_guard<std::mutex> lk(impl_->mu);
    impl_->enabled = true;
    return true;
}

void MotorSim::disable()
{
    std::lock_guard<std::mutex> lk(impl_->mu);
    impl_->enabled = false;
    impl_->effort  = 0.0;
}

void MotorSim::set_effort(double effort)
{
    std::lock_guard<std::mutex> lk(impl_->mu);
    impl_->effort = std::clamp(effort, -1.0, 1.0);
    impl_->step(0.001); /* advance simulation by 1 control step */
}

hal::MotorStatus MotorSim::status() const
{
    std::lock_guard<std::mutex> lk(impl_->mu);
    hal::MotorStatus s;
    s.position_rad = impl_->position;
    s.velocity_rps = impl_->velocity;
    s.torque_nm    = impl_->effort;
    s.fault        = impl_->fault;
    s.target_reached = std::abs(impl_->velocity) < 0.001;
    return s;
}

std::string MotorSim::name() const { return name_; }

} // namespace sim
