#pragma once

#include <algorithm>
#include <chrono>
#include <cmath>

namespace control {

/**
 * Generic PID controller with anti-windup, derivative filtering,
 * and output clamping.
 *
 * Template parameter T is the numeric type (float or double).
 */
template<typename T = double>
class PidController {
public:
    struct Config {
        T kp       = T(1);
        T ki       = T(0);
        T kd       = T(0);
        T out_min  = T(-1);
        T out_max  = T(1);
        T dt_s     = T(0.001);  /* expected sample period in seconds */
        T d_filter = T(0.1);    /* derivative low-pass filter coeff (0=off, 1=no filt) */
    };

    explicit PidController(const Config& cfg) : cfg_(cfg) { reset(); }

    void reset()
    {
        integral_   = T(0);
        prev_error_ = T(0);
        prev_d_     = T(0);
    }

    void set_config(const Config& cfg) { cfg_ = cfg; reset(); }

    /**
     * Compute one control step.
     * @param setpoint  Desired value
     * @param measured  Current measurement
     * @param dt_s      Actual elapsed time (use cfg_.dt_s if 0)
     * @return          Control output, clamped to [out_min, out_max]
     */
    T compute(T setpoint, T measured, T dt_s = T(0))
    {
        if (dt_s <= T(0)) dt_s = cfg_.dt_s;

        T error = setpoint - measured;

        /* Proportional */
        T p = cfg_.kp * error;

        /* Integral with anti-windup (clamping) */
        T i_candidate = integral_ + cfg_.ki * error * dt_s;
        T out_before_clamp = p + i_candidate +
                             cfg_.kd * (error - prev_error_) / dt_s;

        bool clamped_high = out_before_clamp >= cfg_.out_max;
        bool clamped_low  = out_before_clamp <= cfg_.out_min;
        bool same_sign    = (error > T(0) && i_candidate > T(0)) ||
                            (error < T(0) && i_candidate < T(0));

        /* Only integrate when not saturated in the same direction */
        if (!((clamped_high || clamped_low) && same_sign))
            integral_ = i_candidate;

        /* Derivative with optional low-pass filter */
        T d_raw = cfg_.kd * (error - prev_error_) / dt_s;
        T d = prev_d_ + cfg_.d_filter * (d_raw - prev_d_);
        prev_d_     = d;
        prev_error_ = error;

        T output = p + integral_ + d;
        return std::clamp(output, cfg_.out_min, cfg_.out_max);
    }

    T integral() const { return integral_; }

private:
    Config cfg_;
    T      integral_   = T(0);
    T      prev_error_ = T(0);
    T      prev_d_     = T(0);
};

} // namespace control
