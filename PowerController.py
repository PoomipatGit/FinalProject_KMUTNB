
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
