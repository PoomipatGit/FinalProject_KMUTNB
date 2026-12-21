
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt


# ==========================================
# CONFIGURATION
# ==========================================

FOLDER = (
    Path(__file__).resolve().parent
    / "PerformanceLogs"
)

STARTUP_EXCLUSION = 10.0
TOLERANCE_PERCENT = 2.0


# ==========================================
# LOAD LATEST TEST
# ==========================================

files = sorted(
    FOLDER.glob("CP_*.csv"),
    key=lambda p: p.stat().st_mtime
)

if not files:
    raise FileNotFoundError(
        "No CP performance logs found"
    )

file_path = files[-1]

print(f"\nAnalyzing: {file_path.name}")

df = pd.read_csv(file_path)

if df.empty:
    raise ValueError("Performance log is empty")

# Exclude startup transient from steady-state metrics
data = df[
    df["Time_s"] >= STARTUP_EXCLUSION
].copy()

if data.empty:
    raise ValueError(
        "Test duration is too short"
    )


# ==========================================
# PERFORMANCE CALCULATIONS
# ==========================================

p_ref = data["Power_ref_W"].to_numpy()
p_meas = data["Power_meas_W"].to_numpy()

error = p_ref - p_meas

mae = np.mean(np.abs(error))

rmse = np.sqrt(np.mean(error ** 2))

max_error = np.max(np.abs(error))

mean_error = np.mean(error)

mean_power = np.mean(p_meas)

max_power = np.max(p_meas)
min_power = np.min(p_meas)

power_ripple = max_power - min_power

percent_error = (
    np.abs(error) / np.abs(p_ref) * 100
)

mape = np.mean(percent_error)

within_tolerance = np.mean(
    percent_error <= TOLERANCE_PERCENT
) * 100

dt = data.loc[
    data["dt_s"] > 0, "dt_s"
]


# ==========================================
# DISPLAY RESULTS
# ==========================================

print("\n========== CP PERFORMANCE ==========")

print(f"Samples           : {len(data)}")
print(f"Mean target power : {np.mean(p_ref):.3f} W")
print(f"Mean actual power : {mean_power:.3f} W")

print(f"Mean signed error : {mean_error:.3f} W")
print(f"MAE               : {mae:.3f} W")
print(f"RMSE              : {rmse:.3f} W")
print(f"Maximum abs error : {max_error:.3f} W")

print(f"Maximum power     : {max_power:.3f} W")
print(f"Minimum power     : {min_power:.3f} W")
print(f"Power ripple      : {power_ripple:.3f} W")

print(f"MAPE              : {mape:.3f} %")

print(
    f"Within +/-{TOLERANCE_PERCENT}%     : "
    f"{within_tolerance:.2f} %"
)

print(f"Mean interval     : {dt.mean():.4f} s")
print(f"Maximum interval  : {dt.max():.4f} s")
print(f"Feedback rate     : {1 / dt.mean():.2f} Hz")

print("====================================")


# ==========================================
# PLOT RESULTS
# ==========================================

t = df["Time_s"]

fig, ax = plt.subplots(
    5, 1,
    figsize=(12, 12),
    sharex=True
)

# Voltage
ax[0].plot(
    t, df["Voltage_meas_V"],
    label="Measured voltage"
)

ax[0].plot(
    t, df["Voltage_ref_V"],
    "--", label="Commanded voltage"
)

ax[0].set_ylabel("Voltage (V)")


# Current
ax[1].plot(
    t, df["Current_meas_A"],
    label="Measured current"
)

ax[1].plot(
    t, df["Current_ref_A"],
    "--", label="Commanded current"
)

ax[1].set_ylabel("Current (A)")


# Power
ax[2].plot(
    t, df["Power_meas_W"],
    label="Measured power"
)

ax[2].plot(
    t, df["Power_ref_W"],
    "--", label="Target power"
)

ax[2].fill_between(
    t,
    df["Power_ref_W"] * (
        1 - TOLERANCE_PERCENT / 100
    ),
    df["Power_ref_W"] * (
        1 + TOLERANCE_PERCENT / 100
    ),
    alpha=0.15,
    label="Tolerance band"
)

ax[2].set_ylabel("Power (W)")


# Power error
ax[3].plot(
    t, df["Power_error_W"],
    label="Power error"
)

ax[3].axhline(0, linestyle="--")
ax[3].set_ylabel("Error (W)")


# Estimated resistance
ax[4].plot(
    t, df["Resistance_est_Ohm"],
    label="Estimated resistance"
)

ax[4].set_ylabel("Resistance (Ohm)")
ax[4].set_xlabel("Time (s)")


for a in ax:

    a.axvspan(
        0,
        STARTUP_EXCLUSION,
        color="gray",
        alpha=0.1
    )

    a.grid(True)
    a.legend(loc="upper right")


fig.suptitle("Constant Power Performance Analysis")

plt.tight_layout()

output_path = file_path.with_suffix(".png")

plt.savefig(output_path, dpi=200)

print(f"\nGraph saved: {output_path}")

plt.show()
