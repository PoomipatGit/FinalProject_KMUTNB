
import math
import matplotlib.pyplot as plt

from PowerController import PowerController

controller = PowerController()

# ==================================================
# Configuration
# ==================================================

P_REF = 1000.0
V_LIMIT = 400.0
I_LIMIT = 10.0

R_BASE = 100.0
R_AMPLITUDE = 50.0
R_FREQUENCY = 0.1

DT = 0.1
DURATION = 60.0

# ==================================================
# Initial operating point
# ==================================================

voltage_cmd, current_cmd = (
    controller.calculate_cp_initial_setpoints(
        power_ref=P_REF,
        voltage_limit=V_LIMIT,
        current_limit=I_LIMIT,
        initial_voltage=400.0
    )
)

# For current-based startup, use:
#
# initial_current=5.0
#
# instead of initial_voltage

print("Initial voltage:", voltage_cmd)
print("Initial current:", current_cmd)

# ==================================================
# Data logging
# ==================================================

time_log = []
resistance_log = []

voltage_log = []
current_log = []

voltage_cmd_log = []
current_cmd_log = []

power_log = []
error_log = []

# ==================================================
# Simulation loop
# ==================================================

for k in range(int(DURATION / DT)):

    t = k * DT

    # Variable resistive load
    R = R_BASE + R_AMPLITUDE * math.sin(
        2 * math.pi * R_FREQUENCY * t
    )

    # Module internal CV/CC regulation
    voltage = min(
        voltage_cmd,
        current_cmd * R
    )

    current = voltage / R

    # Actual power
    power = voltage * current

    # Record data
    time_log.append(t)
    resistance_log.append(R)

    voltage_log.append(voltage)
    current_log.append(current)

    voltage_cmd_log.append(voltage_cmd)
    current_cmd_log.append(current_cmd)

    power_log.append(power)
    error_log.append(P_REF - power)

    # Calculate next operating point
    result = controller.calculate_cp_dual_setpoints(
        power_ref=P_REF,
        voltage=voltage,
        current=current,
        voltage_limit=V_LIMIT,
        current_limit=I_LIMIT,
        previous_voltage=voltage_cmd,
        previous_current=current_cmd,
        dt=DT,
        feedback_valid=True
    )

    if result is not None:

        voltage_cmd, current_cmd = result

    print(
        f"Time: {t:5.1f} s | "
        f"R: {R:6.2f} Ohm | "
        f"V: {voltage:7.2f} V | "
        f"I: {current:6.3f} A | "
        f"P: {power:8.2f} W"
    )

# ==================================================
# Performance evaluation
# ==================================================

steady_power = [
    p for t, p in zip(time_log, power_log)
    if t >= 10.0
]

average_power = sum(steady_power) / len(steady_power)

mae = sum(
    abs(P_REF - p) for p in steady_power
) / len(steady_power)

rmse = math.sqrt(
    sum(
        (P_REF - p)**2 for p in steady_power
    ) / len(steady_power)
)

print("\n========== CP METHOD B ==========")

print(f"Target power : {P_REF:.2f} W")
print(f"Average power: {average_power:.2f} W")
print(f"Maximum power: {max(steady_power):.2f} W")
print(f"Minimum power: {min(steady_power):.2f} W")

print(
    f"Power ripple : "
    f"{max(steady_power)-min(steady_power):.2f} W"
)

print(f"MAE          : {mae:.2f} W")
print(f"RMSE         : {rmse:.2f} W")
print(f"Mean abs err : {mae/P_REF*100:.3f} %")

# ==================================================
# Plot results
# ==================================================

fig, ax = plt.subplots(
    5, 1,
    figsize=(12, 10),
    sharex=True
)

ax[0].plot(time_log, resistance_log)
ax[0].set_ylabel("R (Ohm)")
ax[0].set_title("CP Method B - Dual Setpoint")

ax[1].plot(
    time_log, voltage_log,
    color="orange", label="Actual voltage"
)

ax[1].plot(
    time_log, voltage_cmd_log,
    "--", label="Voltage command"
)

ax[1].axhline(
    V_LIMIT, color="red",
    linestyle="--", label="Voltage limit"
)

ax[1].set_ylabel("V (V)")
ax[1].legend()

ax[2].plot(
    time_log, current_log,
    color="cyan", label="Actual current"
)

ax[2].plot(
    time_log, current_cmd_log,
    "--", label="Current command"
)

ax[2].set_ylabel("I (A)")
ax[2].legend()

ax[3].plot(
    time_log, power_log,
    color="green"
)

ax[3].axhline(
    P_REF, color="red",
    linestyle="--", label="Target power"
)

ax[3].set_ylabel("P (W)")
ax[3].legend()

ax[4].plot(
    time_log, error_log,
    color="purple"
)

ax[4].axhline(
    0, color="black",
    linestyle="--"
)

ax[4].set_ylabel("Error (W)")
ax[4].set_xlabel("Time (s)")

for axis in ax:
    axis.grid(True)

plt.tight_layout()
plt.show()
