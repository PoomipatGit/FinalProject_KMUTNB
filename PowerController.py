
import math


class PowerController:

    def __init__(self):

        self.active_mode = "Standby"

        # Regulation detection parameters
        self.voltage_tolerance_ratio = 0.01
        self.current_tolerance_ratio = 0.02

        self.min_voltage_tolerance = 0.5
        self.min_current_tolerance = 0.02

        # Hysteresis
        self.hysteresis_ratio = 1.5
        # Constant Power control parameters
        self.cp_alpha = 0.7
        self.cp_min_voltage = 10.0
        self.cp_startup_current = 0.5
        self.cp_current_deadband = 0.001
        self.cp_current_slew_rate = 1000.0  # A/s
        # CP Method B - Dual setpoint control
        self.cp_dual_alpha = 1.0

        self.cp_min_feedback_current = 0.05
        self.cp_voltage_deadband = 0.1

        self.cp_voltage_slew_rate = 10000.0  # V/s
    def reset(self):

        self.active_mode = "Standby"

    def detect_regulation(
        self,
        voltage,
        current,
        voltage_ref,
        current_ref,
        running=True,
        feedback_valid=True
    ):

        if not running:
            self.reset()
            return self.active_mode

        if not feedback_valid:
            self.active_mode = "Unknown"
            return self.active_mode

        values = (
            voltage,
            current,
            voltage_ref,
            current_ref
        )

        if not all(
            isinstance(x, (int, float))
            and math.isfinite(x)
            for x in values
        ):
            self.active_mode = "Unknown"
            return self.active_mode

        if (
            voltage_ref <= 0
            or current_ref <= 0
            or voltage < 0
            or current < 0
        ):
            self.active_mode = "Unknown"
            return self.active_mode

        # Calculate tolerances
        v_tol = max(
            self.min_voltage_tolerance,
            voltage_ref * self.voltage_tolerance_ratio
        )

        i_tol = max(
            self.min_current_tolerance,
            current_ref * self.current_tolerance_ratio
        )

        # Wider exit tolerance prevents rapid switching
        v_band = v_tol
        i_band = i_tol

        if self.active_mode == "CV":
            v_band *= self.hysteresis_ratio

        elif self.active_mode == "CC":
            i_band *= self.hysteresis_ratio

        # Calculate regulation errors
        v_error = voltage_ref - voltage
        i_error = current_ref - current

        voltage_reached = abs(v_error) <= v_band
        current_reached = abs(i_error) <= i_band

        # Outside expected operating envelope
        if v_error < -v_band or i_error < -i_band:

            self.active_mode = "Unknown"

        # CV/CC boundary
        elif voltage_reached and current_reached:

            if self.active_mode not in ("CV", "CC"):
                self.active_mode = "Transition"

        # Constant voltage
        elif voltage_reached:

            self.active_mode = "CV"

        # Constant current
        elif current_reached:

            self.active_mode = "CC"

        # Neither reference reached
        else:

            self.active_mode = "Transition"

        return self.active_mode
    def calculate_cp_startup_current(self,power_ref,voltage_limit,current_limit):
        values = (
            power_ref,
            voltage_limit,
            current_limit
        )

        if not all(
            isinstance(x, (int, float))
            and math.isfinite(x)
            for x in values
        ):
            raise ValueError("Invalid CP startup parameters")

        if (
            power_ref <= 0
            or voltage_limit <= 0
            or current_limit <= 0
        ):
            raise ValueError("CP references must be positive")

        return min(
            self.cp_startup_current,
            current_limit,
            power_ref / voltage_limit
        )
    def calculate_cp_current(self,power_ref,voltage,voltage_limit,current_limit,previous_current,dt=0.1,feedback_valid=False):
        # Do not calculate using invalid feedback
        if not feedback_valid:
            return None

        values = (
            power_ref,
            voltage,
            voltage_limit,
            current_limit,
            previous_current,
            dt
        )

        if not all(
            isinstance(x, (int, float))
            and math.isfinite(x)
            for x in values
        ):
            return None

        if (
            power_ref <= 0
            or voltage < 0
            or voltage_limit <= 0
            or current_limit <= 0
            or previous_current < 0
            or dt <= 0
        ):
            return None

        # Do not increase current using near-zero voltage
        if voltage < self.cp_min_voltage:
            return None

        # Calculate ideal current reference
        target_current = power_ref / voltage

        # Apply current limit
        target_current = min(
            target_current,
            current_limit
        )

        # Smooth the current reference
        new_current = previous_current + (
            self.cp_alpha
            * (target_current - previous_current)
        )

        # Limit current command slew rate
        max_change = self.cp_current_slew_rate * dt

        change = new_current - previous_current

        change = max(
            -max_change,
            min(change, max_change)
        )

        new_current = previous_current + change

        # Final current saturation
        new_current = max(
            0.0,
            min(new_current, current_limit)
        )

        # Avoid unnecessary CAN updates
        if (
            previous_current <= current_limit
            and abs(new_current - previous_current)
            < self.cp_current_deadband
        ):
            return previous_current

        return round(new_current, 3)
    
    def calculate_cp_initial_setpoints(
        self,
        power_ref,
        voltage_limit,
        current_limit,
        initial_voltage=None,
        initial_current=None
    ):

        values = (
            power_ref,
            voltage_limit,
            current_limit
        )

        if not all(
            isinstance(x, (int, float))
            and math.isfinite(x)
            and x > 0
            for x in values
        ):
            raise ValueError("Invalid CP configuration")

        # Require exactly one initial reference
        if (
            (initial_voltage is None)
            == (initial_current is None)
        ):
            raise ValueError(
                "Specify either voltage or current"
            )

        # Voltage-based startup
        if initial_voltage is not None:

            if (
                not isinstance(initial_voltage, (int, float))
                or not math.isfinite(initial_voltage)
                or initial_voltage <= 0
            ):
                raise ValueError("Invalid initial voltage")

            voltage_cmd = initial_voltage
            current_cmd = power_ref / voltage_cmd

        # Current-based startup
        else:

            if (
                not isinstance(initial_current, (int, float))
                or not math.isfinite(initial_current)
                or initial_current <= 0
            ):
                raise ValueError("Invalid initial current")

            current_cmd = initial_current
            voltage_cmd = power_ref / current_cmd

        # Apply operating limits
        voltage_cmd = min(voltage_cmd, voltage_limit)
        current_cmd = min(current_cmd, current_limit)

        return (
            round(voltage_cmd, 3),
            round(current_cmd, 3)
        )


    def calculate_cp_dual_setpoints(
        self,
        power_ref,
        voltage,
        current,
        voltage_limit,
        current_limit,
        previous_voltage,
        previous_current,
        dt=0.1,
        feedback_valid=False
    ):

        if not feedback_valid:
            return None

        values = (
            power_ref,
            voltage,
            current,
            voltage_limit,
            current_limit,
            previous_voltage,
            previous_current,
            dt
        )

        if not all(
            isinstance(x, (int, float))
            and math.isfinite(x)
            for x in values
        ):
            return None

        if (
            power_ref <= 0
            or voltage_limit <= 0
            or current_limit <= 0
            or previous_voltage < 0
            or previous_current < 0
            or dt <= 0
        ):
            return None

        # Prevent invalid resistance estimation
        if (
            voltage < self.cp_min_voltage
            or current < self.cp_min_feedback_current
        ):
            return None

        # Estimate load resistance
        resistance = voltage / current

        if resistance <= 0 or not math.isfinite(resistance):
            return None

        # Calculate achievable power at this resistance
        power_voltage_limit = voltage_limit**2 / resistance

        power_current_limit = current_limit**2 * resistance

        achievable_power = min(
            power_ref,
            power_voltage_limit,
            power_current_limit
        )

        # Calculate ideal operating point
        target_voltage = math.sqrt(
            achievable_power * resistance
        )

        target_current = math.sqrt(
            achievable_power / resistance
        )

        # Smooth voltage command
        voltage_cmd = previous_voltage + (
            self.cp_dual_alpha
            * (target_voltage - previous_voltage)
        )

        # Smooth current command
        current_cmd = previous_current + (
            self.cp_dual_alpha
            * (target_current - previous_current)
        )

        # Voltage slew rate limit
        max_dv = self.cp_voltage_slew_rate * dt

        dv = voltage_cmd - previous_voltage
        dv = max(-max_dv, min(dv, max_dv))

        voltage_cmd = previous_voltage + dv

        # Current slew rate limit
        max_di = self.cp_current_slew_rate * dt

        di = current_cmd - previous_current
        di = max(-max_di, min(di, max_di))

        current_cmd = previous_current + di

        # Apply final saturation
        voltage_cmd = max(
            0.0,
            min(voltage_cmd, voltage_limit)
        )

        current_cmd = max(
            0.0,
            min(current_cmd, current_limit)
        )

        # Voltage deadband
        if (
            previous_voltage <= voltage_limit
            and abs(voltage_cmd - previous_voltage)
            < self.cp_voltage_deadband
        ):
            voltage_cmd = previous_voltage

        # Current deadband
        if (
            previous_current <= current_limit
            and abs(current_cmd - previous_current)
            < self.cp_current_deadband
        ):
            current_cmd = previous_current

        return (
            round(voltage_cmd, 3),
            round(current_cmd, 3)
        )
