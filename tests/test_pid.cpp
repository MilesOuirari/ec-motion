#define CATCH_CONFIG_MAIN
#include <catch2/catch.hpp>

#include "../control/pid_controller.hpp"
#include "../control/cascade_controller.hpp"
#include "../sim/motor_sim.hpp"

using control::PidController;

TEST_CASE("PID proportional only", "[pid]")
{
    PidController<double>::Config cfg;
    cfg.kp = 2.0; cfg.ki = 0.0; cfg.kd = 0.0;
    cfg.out_min = -10.0; cfg.out_max = 10.0;
    PidController<double> pid(cfg);

    double out = pid.compute(5.0, 3.0, 0.001);
    REQUIRE(out == Approx(4.0)); /* kp * error = 2 * 2 */
}

TEST_CASE("PID output clamping", "[pid]")
{
    PidController<double>::Config cfg;
    cfg.kp = 100.0; cfg.out_min = -1.0; cfg.out_max = 1.0;
    PidController<double> pid(cfg);

    double out = pid.compute(10.0, 0.0, 0.001);
    REQUIRE(out == Approx(1.0));
}

TEST_CASE("PID integral anti-windup", "[pid]")
{
    PidController<double>::Config cfg;
    cfg.kp = 0.0; cfg.ki = 1.0; cfg.kd = 0.0;
    cfg.out_min = -0.5; cfg.out_max = 0.5;
    PidController<double> pid(cfg);

    /* Drive into saturation */
    for (int i = 0; i < 1000; i++)
        pid.compute(1.0, 0.0, 0.001);

    /* Integral should not be larger than what out_max / ki / dt allows */
    double integral = pid.integral();
    REQUIRE(integral < 600.0); /* without anti-windup it would be 1000 */
}

TEST_CASE("PID reset clears state", "[pid]")
{
    PidController<double>::Config cfg;
    cfg.kp = 1.0; cfg.ki = 1.0;
    PidController<double> pid(cfg);

    for (int i = 0; i < 100; i++)
        pid.compute(1.0, 0.0, 0.001);

    pid.reset();
    REQUIRE(pid.integral() == Approx(0.0));
}

TEST_CASE("Motor sim step response", "[simulation]")
{
    sim::MotorSim motor("test_motor");
    motor.init();
    motor.enable();

    /* Apply constant effort and verify velocity increases */
    for (int i = 0; i < 100; i++)
        motor.set_effort(1.0);

    auto st = motor.status();
    REQUIRE(st.velocity_rps > 0.0);
    REQUIRE(st.position_rad > 0.0);
    REQUIRE_FALSE(st.fault);
}

TEST_CASE("Cascade controller converges", "[cascade]")
{
    control::CascadeController::Config cfg;
    cfg.position.kp    = 5.0;
    cfg.position.ki    = 0.1;
    cfg.position.out_min = -10.0;
    cfg.position.out_max =  10.0;
    cfg.velocity.kp    = 1.0;
    cfg.velocity.ki    = 0.5;
    cfg.velocity.out_min = -1.0;
    cfg.velocity.out_max =  1.0;
    cfg.max_velocity   = 5.0;

    control::CascadeController ctrl(cfg);
    sim::MotorSim motor("cascade_test");
    motor.init();
    motor.enable();

    const double target = 1.0; /* 1 radian */
    for (int i = 0; i < 3000; i++) {
        auto st = motor.status();
        double effort = ctrl.compute(target, st.position_rad,
                                     st.velocity_rps, 0.001);
        motor.set_effort(effort);
    }

    auto final_st = motor.status();
    REQUIRE(std::abs(final_st.position_rad - target) < 0.05);
}
