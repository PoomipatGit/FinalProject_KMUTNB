import json
import os
import time
from collections import deque
import tkinter as tk
from tkinter import ttk, filedialog

from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator, MultipleLocator
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from basePage import BasePage
import Filemanager


class OperationPage(BasePage):
    label_color = "#145374"      # Dark teal/blue
    button_color = "#00334e"
    accent_color = "#5588a3"
    font_size = 16
    display_font_size = 72
    # Supported mode hierarchy
# Supported mode hierarchy per Power Mode
    MODE_HIERARCHY = {
        "Fixed": ["CV", "CC", "CP"],
        "Step": ["CV", "CC", "CP"],
        "List": ["CV", "CC", "CP"],
    }

    OFF_GRID_HIERARCHY = {
        "Fixed": ["AC Grid-Form"],
        "List": ["AC Grid-Form"],
    }

    DIRECTION_LIMIT_FILES = {
        "Source": "limit_source.json",
        "Sink (On-Grid)": "limit_sink_DC.json",
        "Sink (Off-Grid)": "limit_sink_AC.json",
        "Seamless": "limit_auto.json",
    }

    AUTO_SEQUENCE_FILES = {
        ("Source", "Fixed", "CV"): "Fixed_src_CV.csv",
        ("Source", "Fixed", "CC"): "Fixed_src_CC.csv",
        ("Source", "Step"): "Step_src.csv",
        ("Sink (On-Grid)", "Fixed"): "Fixed_snk.csv",
        ("Sink (On-Grid)", "Step"): "Step_snk.csv",
        ("Sink (Off-Grid)", "Fixed"): "Fixed_snk_offgrid.csv",
        ("Seamless", "Fixed"): "Fixed_auto.csv",
        ("Seamless", "Step"): "Step_auto.csv",
    }

    def __init__(self, parent, controller=None):
        super().__init__(parent, controller)
        
        self.polling_interval_ms = 500 # เวลาอัปเดตตัวเลข DC/AC Side (ms)
        self.plot_interval_ms = 100 # เวลาอัปเดตกราฟ Time Series (ms)
        self.active_sequence_path = ""
        self.list_active_sequence_path = ""
        self.battery_model_file_path = ""
        self.battery_sim_sequence_path = ""

        # Top-left Stage & Direction state variables
        self.operation_dir_var = tk.StringVar(value="Source")
        self.system_stage_var = tk.StringVar(value="Standby")

        # Control Category & Sub-Mode state variables
        self.category_var = tk.StringVar(value="Fixed")
        self.sub_mode_var = tk.StringVar(value="CV")

        # Fixed & List mode setpoints
        self.set_volt_var = tk.StringVar(value="0.0")
        self.set_curr_var = tk.StringVar(value="-")
        self.set_pwr_var = tk.StringVar(value="-")

        # Step mode setpoints
        self.step_min_var = tk.StringVar(value="0.0")
        self.step_max_var = tk.StringVar(value="10.0")
        self.step_size_var = tk.StringVar(value="1.0")
        self.step_time_var = tk.StringVar(value="1.0")

        # Step CP extra limit & Off-Grid / Reactive setpoints
        self.step_pwr_min_var = tk.StringVar(value="0.0")
        self.step_pwr_max_var = tk.StringVar(value="500.0")
        self.step_vi_lim_var = tk.StringVar(value="400.0")   # Max V or I cap during Step CP

        self.set_ac_volt_var = tk.StringVar(value="380.0")   # Off-Grid AC Voltage (340-420V)
        self.set_ac_freq_var = tk.StringVar(value="50.0")    # Off-Grid AC Frequency (50/60Hz)
        self.set_q_var = tk.StringVar(value="0.0")           # On-Grid Reactive Power (Var)
        self.set_s_var = tk.StringVar(value="0.0")           # Apparent Power readout/cap (VA)

        # DC & AC Side telemetry display variables
        self.dc_volt_var = tk.StringVar(value="0.00 V")
        self.dc_curr_var = tk.StringVar(value="0.00 A")
        self.dc_pwr_var = tk.StringVar(value="0.00 W")
        self.dc_eff_var = tk.StringVar(value="0.0 %")
        self.ac_volt_var = tk.StringVar(value="0.00 V")
        self.ac_curr_var = tk.StringVar(value="0.00 A")
        self.ac_pwr_var = tk.StringVar(value="0.00 W")
        self.ac_freq_var = tk.StringVar(value="0.00 Hz")

        # Limit Variables
        self.lim_max_volt_var = tk.StringVar(value="60.0")
        self.lim_min_volt_var = tk.StringVar(value="0.0")
        self.lim_src_curr_var = tk.StringVar(value="10.0")
        self.lim_snk_curr_var = tk.StringVar(value="-10.0")
        self.lim_src_pwr_var = tk.StringVar(value="600.0")
        self.lim_snk_pwr_var = tk.StringVar(value="-600.0")
        self.lim_max_temp_var = tk.StringVar(value="85.0")
        self.lim_max_energy_var = tk.StringVar(value="1000.0")

        # Plot Control Variables
        self.time_div_var = tk.StringVar(value="1.0 s")
        self.volt_div_var = tk.StringVar(value="10.0 V")
        self.x_pos_var = tk.StringVar(value="0.0")
        self.y_pos_var = tk.StringVar(value="0.0")
        self.is_plot_frozen = tk.BooleanVar(value=False)

        self.ch1_active = tk.BooleanVar(value=True)
        self.ch2_active = tk.BooleanVar(value=True)
        self.ch3_active = tk.BooleanVar(value=False)
        self.ch4_active = tk.BooleanVar(value=False)

        # Build Main UI Structure (Modified GUI Layout)
        self.setup_main_containers()
        self.setup_stage_selector()         # Row 0, Col 0-1 (Direction + Stage)
        self.setup_control_parameters()     # Row 1, Col 0-1 (Expanded Voltage Control)
        self.setup_dc_side_monitor()        # Row 0-1, Col 2
        self.setup_ac_side_monitor()        # Row 0-1, Col 3
        self.setup_time_series_plot()       # Row 2-4, Col 0-2
        self.setup_limit_parameters()       # Row 2-3, Col 3 (Moved from Row 0-1)
        self.setup_plot_controls()          # Row 4, Col 3

        # Load initial limits, resolve default sequence, and start single polling loop
        self.load_limits()
        self.update_mode_sequence("Fixed")
        self.apply_parameters()
        self.poll_value()
        self.update_time_series_plot()

    def tkraise(self, *args, **kwargs):
        """Reloads latest limit parameters whenever this page is brought to front."""
        super().tkraise(*args, **kwargs)
        self.load_limits()
        if self.category_var.get() == "List":
            self.update_mode_sequence("List")
            self.render_parameter_inputs()
        self.sync_mode_state()
        self.apply_parameters()

    # =========================================================================
    # Grid Layout & Top-Left Combined Selector (Row 0, Col 0-1)
    # =========================================================================

    def setup_main_containers(self):
        """Initializes the responsive 5x4 grid container."""
        self.grid_container = tk.Frame(self, bg="#FFFFFF")
        self.grid_container.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 5))

        self.grid_container.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="cols")
        self.grid_container.grid_rowconfigure(0, weight=1, uniform="rows")
        self.grid_container.grid_rowconfigure(1, weight=3, uniform="rows")
        self.grid_container.grid_rowconfigure((2, 3, 4), weight=2, uniform="rows")

    def setup_stage_selector(self):
        """Combined Power Mode (Source/Sink/Seamless) & System Stage selector in Row 0, Col 0-1."""
        self.stage_container = tk.Frame(self.grid_container, bg=self.label_color, bd=1, relief="solid")
        self.stage_container.grid(row=0, column=0, columnspan=2, sticky="nsew", padx=2, pady=2)

        self.stage_container.grid_rowconfigure((0, 1), weight=1)
        self.stage_container.grid_columnconfigure(0, weight=0)  # Labels
        self.stage_container.grid_columnconfigure(1, weight=0)  # Dropdowns
        self.stage_container.grid_columnconfigure(2, weight=1)  # Right spacer

        # Row 0: Power Direction / Operating Quadrant (Source, Sink, Seamless)
        tk.Label(
            self.stage_container, text="Power Mode :",
            font=("Helvetica", self.font_size, "bold"), bg=self.label_color, fg="#FFFFFF"
        ).grid(row=0, column=0, sticky="e", padx=(14, 5), pady=(2, 1))

        self.dir_dropdown = ttk.Combobox(
            self.stage_container, textvariable=self.operation_dir_var,
            values=["Source", "Sink (On-Grid)", "Sink (Off-Grid)", "Seamless"],
            state="readonly", width=13, font=("Helvetica", self.font_size, "bold")
        )
        self.dir_dropdown.grid(row=0, column=1, sticky="w", pady=(2, 1))
        self.dir_dropdown.bind("<<ComboboxSelected>>", self.on_direction_change)

        # Row 1: System Stage (Output, Ping, Standby)
        tk.Label(
            self.stage_container, text="System Stage :",
            font=("Helvetica", self.font_size, "bold"), bg=self.label_color, fg="#FFFFFF"
        ).grid(row=1, column=0, sticky="e", padx=(14, 5), pady=(1, 2))

        self.stage_dropdown = ttk.Combobox(
            self.stage_container, textvariable=self.system_stage_var,
            values=["Run", "Ping", "Standby"], state="readonly",
            width=9, font=("Helvetica", self.font_size, "bold")
        )
        self.stage_dropdown.grid(row=1, column=1, sticky="w", pady=(1, 2))
        self.stage_dropdown.bind("<<ComboboxSelected>>", self.on_stage_change)

    # =========================================================================
    # Control Parameter Box (Row 1, Col 0-1 — Horizontal Expanded Layout)
    # =========================================================================

    def setup_control_parameters(self):
        """Expanded Horizontal Control Parameter Box placed in Row 1, Col 0-1."""
        self.ctrl_frame = tk.Frame(self.grid_container, bg=self.label_color, bd=1, relief="solid")
        self.ctrl_frame.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=2, pady=2)

        lbl_title = tk.Label(
            self.ctrl_frame,
            text="Control parameter",
            font=("Helvetica", self.font_size, "bold"),
            bg=self.label_color,
            fg="#FFFFFF"
        )
        lbl_title.pack(side="top", pady=(2, 0))

        # Horizontal 3-column body: [Left: Selectors] | [Center: Dynamic Form/Voltage] | [Right: Buttons]
        body_frame = tk.Frame(self.ctrl_frame, bg=self.label_color)
        body_frame.pack(side="top", fill="both", expand=True, padx=6, pady=(2, 6))
        body_frame.grid_rowconfigure(0, weight=1)
        body_frame.grid_columnconfigure(0, weight=0)
        body_frame.grid_columnconfigure(1, weight=1)
        body_frame.grid_columnconfigure(2, weight=0)

        # --- Left Column: Category & Control Dropdowns ---
        top_sel_frame = tk.Frame(body_frame, bg=self.label_color)
        top_sel_frame.grid(row=0, column=0, sticky="ns", padx=(2, 8))
        top_sel_frame.grid_rowconfigure((0, 5), weight=1)

        tk.Label(
            top_sel_frame, text="Category :", font=("Helvetica", self.font_size, "bold"),
            bg=self.label_color, fg="#FFFFFF"
        ).grid(row=1, column=0, sticky="w", pady=(0, 2))

        self.category_dropdown = ttk.Combobox(
            top_sel_frame,
            textvariable=self.category_var,
            values=list(self.MODE_HIERARCHY.keys()),
            state="readonly",
            width=9,
            font=("Helvetica", self.font_size, "bold")
        )
        self.category_dropdown.grid(row=2, column=0, sticky="w", pady=(0, 10))
        self.category_dropdown.bind("<<ComboboxSelected>>", self.on_category_change)

        tk.Label(
            top_sel_frame, text="Control :", font=("Helvetica", self.font_size, "bold"),
            bg=self.label_color, fg="#FFFFFF"
        ).grid(row=3, column=0, sticky="w", pady=(0, 2))

        self.sub_mode_dropdown = ttk.Combobox(
            top_sel_frame,
            textvariable=self.sub_mode_var,
            values=self.MODE_HIERARCHY["Fixed"],
            state="readonly",
            width=9,
            font=("Helvetica", self.font_size, "bold")
        )
        self.sub_mode_dropdown.grid(row=4, column=0, sticky="w")
        self.sub_mode_dropdown.bind("<<ComboboxSelected>>", self.on_sub_mode_change)

        # --- Center Column: Dynamic Form Container (Hero Voltage Display) ---
        self.form_container = tk.Frame(body_frame, bg=self.label_color)
        self.form_container.grid(row=0, column=1, sticky="nsew", padx=4)

        # --- Right Column: UPDATE (Top) and Config (Bottom) Buttons ---
        self.seq_btn_frame = tk.Frame(body_frame, bg=self.label_color)
        self.seq_btn_frame.grid(row=0, column=2, sticky="ns", padx=(8, 2), pady=(4, 2))
        self.seq_btn_frame.grid_columnconfigure(0, weight=1)
        self.seq_btn_frame.grid_rowconfigure(0, weight=3)
        self.seq_btn_frame.grid_rowconfigure(1, weight=2)

        # Update Button (Top, prominent)
        self.btn_update = tk.Button(
            self.seq_btn_frame,
            text="UPDATE",
            font=("Helvetica", self.font_size, "bold"),
            bg=self.button_color,
            fg="#FFFFFF",
            activebackground=self.accent_color,
            activeforeground="#FFFFFF",
            relief="groove",
            bd=2,
            width=10,
            cursor="hand2",
            command=self.apply_parameters
        )
        self.btn_update.grid(row=0, column=0, sticky="nsew", pady=(0, 6))

        # Config Button (Bottom)
        self.btn_seq = tk.Button(
            self.seq_btn_frame,
            text="Config",
            font=("Helvetica", self.font_size, "bold"),
            bg=self.button_color,
            fg="#FFFFFF",
            activebackground=self.accent_color,
            activeforeground="#FFFFFF",
            relief="groove",
            bd=2,
            width=10,
            cursor="hand2",
            command=self.open_sequence_config
        )
        self.btn_seq.grid(row=1, column=0, sticky="nsew")

        self.render_parameter_inputs()

    # =========================================================================
    # Merged Display Panels (DC Side & AC Side — Shifted Right to Col 2 & Col 3)
    # =========================================================================

    def setup_dc_side_monitor(self):
        """Merged Box (Row 0-1, Col 2) to display DC Side telemetry."""
        self.dc_frame = tk.Frame(self.grid_container, bg=self.label_color, bd=1, relief="solid")
        self.dc_frame.grid(row=0, column=2, rowspan=2, sticky="nsew", padx=2, pady=2)

        tk.Label(
            self.dc_frame, text="DC Side", font=("Helvetica", self.font_size, "bold"),
            bg=self.label_color, fg="#FFFFFF"
        ).pack(side="top", pady=(4, 6))

        readouts_container = tk.Frame(self.dc_frame, bg=self.label_color)
        readouts_container.pack(fill="both", expand=True, padx=8, pady=2)
        readouts_container.grid_columnconfigure((0, 1), weight=1)

        self._build_monitor_row(readouts_container, 0, "Voltage:", self.dc_volt_var)
        self._build_monitor_row(readouts_container, 1, "Current:", self.dc_curr_var)
        self._build_monitor_row(readouts_container, 2, "Power:", self.dc_pwr_var)
        self._build_monitor_row(readouts_container, 3, "Efficiency:", self.dc_eff_var)
        # Operation status indicators
        status_frame = tk.Frame(
            self.dc_frame,
            bg=self.label_color
        )
        status_frame.pack(fill="x", padx=8, pady=(2, 5))

        self._run_blink = False

        # Running LED
        self.run_led = tk.Label(
            status_frame,
            text="●",
            font=("Helvetica", self.font_size, "bold"),
            bg=self.label_color,
            fg="#888888"
        )
        self.run_led.pack(side="left")

        # Running status text
        self.run_status_lbl = tk.Label(
            status_frame,
            text="STANDBY",
            font=("Helvetica", self.font_size, "bold"),
            bg=self.label_color,
            fg="#AAAAAA"
        )
        self.run_status_lbl.pack(side="left", padx=3)

        # Active regulation mode
        self.regulation_lbl = tk.Label(
            status_frame,
            text="--",
            font=("Helvetica", self.font_size, "bold"),
            bg=self.label_color,
            fg="#AAAAAA"
        )
        self.regulation_lbl.pack(side="right")

    def setup_ac_side_monitor(self):
        """Merged Box (Row 0-1, Col 3) to display AC Side telemetry."""
        self.ac_frame = tk.Frame(self.grid_container, bg=self.label_color, bd=1, relief="solid")
        self.ac_frame.grid(row=0, column=3, rowspan=2, sticky="nsew", padx=2, pady=2)

        tk.Label(
            self.ac_frame, text="AC Side", font=("Helvetica", self.font_size, "bold"),
            bg=self.label_color, fg="#FFFFFF"
        ).pack(side="top", pady=(4, 6))

        readouts_container = tk.Frame(self.ac_frame, bg=self.label_color)
        readouts_container.pack(fill="both", expand=True, padx=8, pady=2)
        readouts_container.grid_columnconfigure((0, 1), weight=1)

        self._build_monitor_row(readouts_container, 0, "Voltage:", self.ac_volt_var)
        self._build_monitor_row(readouts_container, 1, "Current:", self.ac_curr_var)
        self._build_monitor_row(readouts_container, 2, "Power:", self.ac_pwr_var)
        self._build_monitor_row(readouts_container, 3, "Frequency:", self.ac_freq_var)

    def _build_monitor_row(self, parent, row_idx, title, var):
        parent.grid_rowconfigure(row_idx, weight=1)
        tk.Label(
            parent, text=title, font=("Helvetica", self.font_size, "bold"),
            bg=self.label_color, fg="#DCE2E8", anchor="w"
        ).grid(row=row_idx, column=0, sticky="w", padx=2, pady=1)

        tk.Label(
            parent, textvariable=var, font=("Helvetica", self.font_size, "bold"),
            bg=self.label_color, fg="#FFFFFF", anchor="e"
        ).grid(row=row_idx, column=1, sticky="e", padx=2, pady=1)

    # =========================================================================
    # Limit Parameter Box (Moved to Row 2-3, Col 3)
    # =========================================================================

    def setup_limit_parameters(self):
        """Merged Box (Row 2-3, Col 3) for Pos/Neg limits with manual UPDATE button."""
        self.limit_frame = tk.Frame(self.grid_container, bg=self.label_color, bd=1, relief="solid")
        self.limit_frame.grid(row=2, column=3, rowspan=2, sticky="nsew", padx=2, pady=2)

        tk.Label(
            self.limit_frame, text="Limit parameter", font=("Helvetica", self.font_size, "bold"),
            bg=self.label_color, fg="#FFFFFF"
        ).pack(side="top", pady=(2, 1))

        limits_form = tk.Frame(self.limit_frame, bg=self.label_color)
        limits_form.pack(side="top", fill="both", expand=True, padx=4, pady=1)

        limits_form.grid_columnconfigure((0, 3), weight=1)
        limits_form.grid_columnconfigure((1, 4), weight=0)
        limits_form.grid_columnconfigure((2, 5), weight=0)

        def make_cell(row, col_start, label, var, unit):
            tk.Label(
                limits_form, text=label, font=("Helvetica", self.font_size, "bold"),
                bg=self.label_color, fg="#FFFFFF"
            ).grid(row=row, column=col_start, sticky="w", padx=(1, 1), pady=1)

            ent = tk.Entry(
                limits_form, textvariable=var, width=6, font=("Helvetica", self.font_size, "bold"),
                justify="center", bd=1
            )
            ent.grid(row=row, column=col_start + 1, padx=1, pady=1)

            tk.Label(
                limits_form, text=unit, font=("Helvetica", self.font_size, "bold"),
                bg=self.label_color, fg="#FFFFFF"
            ).grid(row=row, column=col_start + 2, sticky="w", padx=(1, 3), pady=1)

        for r in range(5):
            limits_form.grid_rowconfigure(r, weight=1)

        make_cell(0, 0, "+V Lim:", self.lim_max_volt_var, " V")
        make_cell(0, 3, "-V Lim:", self.lim_min_volt_var, " V")
        make_cell(1, 0, "+I Lim:", self.lim_src_curr_var, " A")
        make_cell(1, 3, "-I Lim:", self.lim_snk_curr_var, " A")
        make_cell(2, 0, "+P Lim:", self.lim_src_pwr_var, " W")
        make_cell(2, 3, "-P Lim:", self.lim_snk_pwr_var, " W")
        make_cell(3, 0, "Max Temp:", self.lim_max_temp_var, " °C")
        make_cell(4, 0, "Max Engy:", self.lim_max_energy_var, " Wh")

        self.btn_update_limits = tk.Button(
            limits_form,
            text="UPDATE",
            font=("Helvetica", self.font_size, "bold"),
            bg=self.button_color,
            fg="#FFFFFF",
            activebackground=self.accent_color,
            activeforeground="#FFFFFF",
            relief="groove",
            bd=2,
            cursor="hand2",
            command=self.update_limits
        )
        self.btn_update_limits.grid(
            row=3, column=3, rowspan=2, columnspan=3,
            sticky="nsew", padx=(4, 2), pady=(2, 2)
        )

    # =========================================================================
    # Plot & Plot Controls (Rows 2-4)
    # =========================================================================

    def setup_time_series_plot(self):
        # สร้างกรอบหลักสำหรับวางกราฟ Time-Series (Row 2-4, Col 0-2)
        self.plot_container = tk.Frame(self.grid_container, bg="#000000", bd=1, relief="solid")
        self.plot_container.grid(row=2, column=0, rowspan=3, columnspan=3, sticky="nsew", padx=2, pady=2)

        # แถบด้านบนสำหรับวาง Dropdown เลือกแสดงผล (ซ้าย) และ CH1-CH4 + Freeze (ขวา)
        plot_header = tk.Frame(self.plot_container, bg="#0B1A24")
        plot_header.pack(side="top", fill="x", padx=2, pady=(2, 0))

        tk.Label(
            plot_header, text="Display:", font=("Helvetica", self.font_size, "bold"),
            bg="#0B1A24", fg="#A0C4DF"
        ).pack(side="left", padx=(6, 4), pady=2)

        self.plot_signal_var = tk.StringVar(value="Both (V & A)")
        self.plot_signal_combo = ttk.Combobox(
            plot_header,
            textvariable=self.plot_signal_var,
            values=["Both (V & A)", "Voltage (V)", "Current (A)"],
            state="readonly",
            width=14,
            font=("Helvetica", self.font_size, "bold")
        )
        self.plot_signal_combo.pack(side="left", pady=2)
        # ผูกอีเวนต์เมื่อเปลี่ยนค่าใน Dropdown ให้สลับเส้นกราฟทันที
        self.plot_signal_combo.bind("<<ComboboxSelected>>", self.on_plot_signal_change)

        # ย้าย CH1-CH4 และปุ่ม Freeze มาชิดขวาบนแถบเดียวกับ Display
        right_ctrl_bar = tk.Frame(plot_header, bg="#0B1A24")
        right_ctrl_bar.pack(side="right", padx=(4, 6), pady=2)

        ch_configs = [
            ("CH1", self.ch1_active, "#FFCC00"),
            ("CH2", self.ch2_active, "#00FFCC"),
            ("CH3", self.ch3_active, "#FF66CC"),
            ("CH4", self.ch4_active, "#66FF66"),
        ]

        for label, var, color in ch_configs:
            chk = tk.Checkbutton(
                right_ctrl_bar, text=label, variable=var, font=("Helvetica", self.font_size, "bold"),
                bg="#0B1A24", fg=color, selectcolor="#002233",
                activebackground="#0B1A24", activeforeground=color,
                padx=2, pady=0, bd=0, highlightthickness=0,
                command=self.on_channel_toggle
            )
            chk.pack(side="left", padx=2)

        self.btn_freeze = tk.Button(
            right_ctrl_bar, text="❄ Freeze", font=("Helvetica", self.font_size, "bold"),
            bg=self.button_color, fg="#FFFFFF", activebackground="#D9534F",
            activeforeground="#FFFFFF", relief="groove", bd=1, padx=6, pady=0,
            cursor="hand2",
            command=self.toggle_freeze
        )
        self.btn_freeze.pack(side="left", padx=(6, 0))

        # ใช้ deque(maxlen=1000) เก็บเวลา แรงดัน และกระแสย้อนหลังสูงสุด 1000 จุด (~100 วินาที ที่ 100ms)
        # โดยตัดค่าเก่าสุดทิ้งอัตโนมัติเมื่อข้อมูลเกิน 1000 จุด (Sliding Window)
        self.plot_has_started = False
        self.plot_start_time = None
        self.plot_time_buf = deque(maxlen=1000)
        self.plot_volt_buf = deque(maxlen=1000)
        self.plot_curr_buf = deque(maxlen=1000)

        # สร้าง Figure และกราฟแบบ 2 แกนตั้ง (twinx) แยกสเกลซ้าย=Voltage (V), ขวา=Current (A)
        self.ts_fig = Figure(figsize=(6.2, 2.8), dpi=100, facecolor="#000000")
        self.ts_ax_v = self.ts_fig.add_subplot(111)
        self.ts_ax_v.set_facecolor("#0A0F14")
        self.ts_ax_i = self.ts_ax_v.twinx()

        # ตั้งค่าเส้นกริด สีแกน และขนาดตัวอักษร
        self.ts_ax_v.grid(True, color="#1E3A4C", linestyle="--", linewidth=0.5, alpha=0.7)
        self.ts_ax_v.set_xlabel("Time (s)", color="#A0C4DF", fontsize=self.font_size)
        self.ts_ax_v.set_ylabel("Voltage (V)", color="#FFCC00", fontsize=self.font_size)
        self.ts_ax_i.set_ylabel("Current (A)", color="#00FFCC", fontsize=self.font_size)

        self.ts_ax_v.tick_params(axis="x", colors="#A0C4DF", labelsize=self.font_size)
        self.ts_ax_v.tick_params(axis="y", colors="#FFCC00", labelsize=self.font_size)
        self.ts_ax_i.tick_params(axis="y", colors="#00FFCC", labelsize=self.font_size)
        for spine in self.ts_ax_v.spines.values():
            spine.set_color("#2B4C5E")
        for spine in self.ts_ax_i.spines.values():
            spine.set_color("#2B4C5E")

        # สร้างเส้นกราฟเปล่าไว้รออัปเดตข้อมูล (สีเหลือง=Volt, สีฟ้า=Amp)
        (self.line_volt,) = self.ts_ax_v.plot([], [], color="#FFCC00", linewidth=1.6, label="Voltage (V)")
        (self.line_curr,) = self.ts_ax_i.plot([], [], color="#00FFCC", linewidth=1.6, label="Current (A)")

        # ฝังกราฟ Matplotlib ลงใน Tkinter Frame
        self.ts_fig.subplots_adjust(left=0.07, right=0.93, top=0.95, bottom=0.14)
        self.ts_canvas = FigureCanvasTkAgg(self.ts_fig, master=self.plot_container)
        self.ts_canvas.get_tk_widget().pack(side="top", fill="both", expand=True)
        self.on_plot_signal_change()
    def on_plot_signal_change(self, event=None):
        # ซ่อน/แสดง เส้นกราฟและแกน Y ตามค่าที่เลือกจาก Dropdown
        mode = self.plot_signal_var.get() 
        if hasattr(self, "y_div_lbl"): # กัน Error กรณีถูกเรียกก่อน setup_plot_controls() สร้าง y_div_lbl
            if mode == "Current (A)":
                self.y_div_lbl.config(text="A/DIV:")
                self.volt_div_var.set(f"{self.v_div_steps[self.v_idx]} A")
            else:
                self.y_div_lbl.config(text="V/DIV:")
                self.volt_div_var.set(f"{self.v_div_steps[self.v_idx]} V")
        show_v = mode in ("Both (V & A)", "Voltage (V)")
        show_i = mode in ("Both (V & A)", "Current (A)")

        self.line_volt.set_visible(show_v)
        self.line_curr.set_visible(show_i)
        self.ts_ax_v.yaxis.set_visible(show_v)
        self.ts_ax_i.yaxis.set_visible(show_i)

        # คงเส้นกริดประแนวนอนไว้เสมอ แม้ตอนซ่อนแกน Voltage (โหมด Current (A))
        if show_v:
            self.ts_ax_v.grid(True, axis="both", color="#1E3A4C", linestyle="--", linewidth=0.5, alpha=0.7)
            self.ts_ax_i.grid(False)
        else:
            self.ts_ax_v.grid(True, axis="x", color="#1E3A4C", linestyle="--", linewidth=0.5, alpha=0.7)
            self.ts_ax_i.grid(True, axis="y", color="#1E3A4C", linestyle="--", linewidth=0.5, alpha=0.7)

        self.apply_plot_settings()

    def update_time_series_plot(self):
        data = {}
        if hasattr(self, "controller") and self.controller and hasattr(self.controller, "shared_data"):
            data = self.controller.shared_data

        # เริ่มจับเวลาและพล็อตกราฟเมื่อเข้าสู่สถานะ Run ครั้งแรก (ก่อนกด Run เวลายังไม่เลื่อน)
        if not self.plot_has_started:
            if data.get("system_stage") == "Run":
                self.plot_has_started = True
                self.plot_start_time = time.monotonic()
            else:
                self.after(self.plot_interval_ms , self.update_time_series_plot)
                return

        # เช็ก self.is_plot_frozen.get() ถ้าไม่ได้กด Freeze จะดึง dc_voltage และ dc_current ล่าสุด
        # จาก shared_data มาต่อท้ายใน deque แล้ววาดกราฟใหม่ (ทำงานทั้งตอน Run และหลัง Run ที่กลับมา Standby)
        if not self.is_plot_frozen.get():
            # อ่านเวลาปัจจุบัน (วินาที) และค่า V, A ล่าสุด
            t_now = round(time.monotonic() - self.plot_start_time, 2)
            v_val = float(data.get("dc_voltage", 0.0) or 0.0)
            i_val = float(data.get("dc_current", 0.0) or 0.0)

            # เพิ่มค่าลงบัฟเฟอร์ (เมื่อครบ 1000 ค่า จะตัดค่าเก่าสุดออกอัตโนมัติ)
            self.plot_time_buf.append(t_now)
            self.plot_volt_buf.append(v_val)
            self.plot_curr_buf.append(i_val)

            # อัปเดตข้อมูลให้เส้นกราฟทั้ง 2 เส้น
            t_list = list(self.plot_time_buf)
            self.line_volt.set_data(t_list, list(self.plot_volt_buf))
            self.line_curr.set_data(t_list, list(self.plot_curr_buf))

            # ปรับสเกลแกน X/Y ตามค่า T/DIV, V/DIV, X POS, Y POS
            self.apply_plot_settings()

        # ตั้งเวลาเรียกตัวเองซ้ำทุกๆ 100 ms
        self.after(self.plot_interval_ms , self.update_time_series_plot)

    def setup_plot_controls(self):
        self.plot_ctrl_frame = tk.Frame(self.grid_container, bg=self.label_color, bd=1, relief="solid")
        self.plot_ctrl_frame.grid(row=4, column=3, sticky="nsew", padx=2, pady=2)

        knobs_frame = tk.Frame(self.plot_ctrl_frame, bg=self.label_color)
        knobs_frame.pack(side="top", fill="both", expand=True, padx=2, pady=2)
        knobs_frame.grid_columnconfigure((0, 1), weight=1)
        knobs_frame.grid_rowconfigure((0, 1), weight=1)

        def build_knob(parent, row, col, title, var, on_scroll):
            k_box = tk.Frame(parent, bg="#002233", bd=1, relief="groove")
            k_box.grid(row=row, column=col, sticky="nsew", padx=1, pady=1)

            inner = tk.Frame(k_box, bg="#002233")
            inner.pack(expand=True)

            lbl_t = tk.Label(inner, text=f"{title}:", font=("Helvetica", self.font_size, "bold"), bg="#002233", fg="#A0C4DF")
            lbl_t.pack(side="left", padx=(2, 1))

            lbl_v = tk.Label(inner, textvariable=var, font=("Helvetica", self.font_size, "bold"), bg="#002233", fg="#FFFFFF")
            lbl_v.pack(side="left", padx=(1, 2))

            for w in (k_box, inner, lbl_t, lbl_v):
                w.bind("<MouseWheel>", lambda e: on_scroll(1 if e.delta > 0 else -1))
                w.bind("<Button-4>", lambda e: on_scroll(1))
                w.bind("<Button-5>", lambda e: on_scroll(-1))
            return lbl_t

        self.t_div_steps = [0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0]
        self.v_div_steps = [0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0]
        self.t_idx = 3
        self.v_idx = 4

        def scroll_t_div(direction):
            self.t_idx = max(0, min(len(self.t_div_steps) - 1, self.t_idx + direction))
            self.time_div_var.set(f"{self.t_div_steps[self.t_idx]}s")
            self.apply_plot_settings()

        def scroll_v_div(direction):
            self.v_idx = max(0, min(len(self.v_div_steps) - 1, self.v_idx + direction))
            unit = "V" if self.plot_signal_var.get() != "Current (A)" else "A"
            self.volt_div_var.set(f"{self.v_div_steps[self.v_idx]} {unit}")
            self.apply_plot_settings()

        def scroll_x_pos(direction):
            val = round(float(self.x_pos_var.get()) + (direction * 0.5), 1)
            self.x_pos_var.set(str(val))
            self.apply_plot_settings()

        def scroll_y_pos(direction):
            val = round(float(self.y_pos_var.get()) + (direction * 1.0), 1)
            self.y_pos_var.set(str(val))
            self.apply_plot_settings()

        build_knob(knobs_frame, 0, 0, "T/DIV", self.time_div_var, scroll_t_div)
        self.y_div_lbl = build_knob(knobs_frame, 0, 1, "V/DIV", self.volt_div_var, scroll_v_div)
        build_knob(knobs_frame, 1, 0, "X POS", self.x_pos_var, scroll_x_pos)
        build_knob(knobs_frame, 1, 1, "Y POS", self.y_pos_var, scroll_y_pos)
        self.apply_plot_settings()
        
    def toggle_freeze(self):
        frozen = not self.is_plot_frozen.get()
        self.is_plot_frozen.set(frozen)
        if frozen:
            self.btn_freeze.config(text="RESUME", bg="#D9534F")
            print("[PLOT]: Stream Frozen")
        else:
            self.btn_freeze.config(text="❄ FREEZE", bg=self.button_color)
            print("[PLOT]: Stream Resumed")

    def on_channel_toggle(self):
        channels = {
            "CH1": self.ch1_active.get(),
            "CH2": self.ch2_active.get(),
            "CH3": self.ch3_active.get(),
            "CH4": self.ch4_active.get()
        }
        print(f"[PLOT CHANNELS]: {channels}")

    def apply_plot_settings(self):
        # เชื่อมค่าลูกบิด T/DIV, V/DIV, X POS, Y POS เข้ากับกราฟ (สโคป 10 ช่องแนวนอน x 8 ช่องแนวตั้ง)
        if "ts_ax_v" not in self.__dict__ or "t_div_steps" not in self.__dict__:
            return

        t_div = self.t_div_steps[self.t_idx]
        v_div = self.v_div_steps[self.v_idx]
        try:
            x_pos = float(self.x_pos_var.get())
        except ValueError:
            x_pos = 0.0
        try:
            y_pos = float(self.y_pos_var.get())
        except ValueError:
            y_pos = 0.0

        # แกน X (เวลา): กว้าง 10 ช่อง (t_div * 10 วินาที) และเลื่อนซ้าย-ขวาด้วย x_pos
        t_span = t_div * 10.0
        t_latest = self.plot_time_buf[-1] if self.plot_time_buf else 0.0
        x_max = max(t_span, t_latest) + x_pos
        x_min = x_max - t_span
        self.ts_ax_v.set_xlim(x_min, x_max)
        self.ts_ax_v.xaxis.set_major_locator(MultipleLocator(t_div))

        # แกน Y (Voltage): สูง 8 ช่อง (v_div * 8) และเลื่อนขึ้น-ลงด้วย y_pos
        v_span = v_div * 8.0
        y_min = -y_pos
        y_max = v_span - y_pos
        self.ts_ax_v.set_ylim(y_min, y_max)
        self.ts_ax_v.yaxis.set_major_locator(MultipleLocator(v_div))
        

        # แกน Y (Current): ถ้าดูเฉพาะ Current ใช้สเกลจาก V/DIV & Y POS, ถ้าดูคู่ให้ auto-scale แกนขวา
        mode = self.plot_signal_var.get() if hasattr(self, "plot_signal_var") else "Both (V & A)"
        if mode == "Current (A)":
            self.ts_ax_i.set_ylim(y_min, y_max)
            self.ts_ax_i.yaxis.set_major_locator(MultipleLocator(v_div))
        else:
            if self.plot_curr_buf:
                self.ts_ax_i.yaxis.set_major_locator(MaxNLocator(nbins=8))
                self.ts_ax_i.relim()
                self.ts_ax_i.autoscale_view(scalex=False, scaley=True)
            else:
                self.ts_ax_i.set_ylim(0, 10)
                self.ts_ax_i.yaxis.set_major_locator(MaxNLocator(nbins=5))

        self.ts_canvas.draw_idle()

    # =========================================================================
    # Dynamic Input Rendering Logic
    # =========================================================================

    def _bind_scrollable(self, widget, var: tk.StringVar, step: float, min_val: float, max_val: float):
        """Scroll up to increase, scroll down to decrease, and auto-sync to shared_data."""
        def _on_scroll(event):
            try:
                curr = float(var.get())
            except ValueError:
                curr = 0.0

            if getattr(event, "num", None) == 4 or getattr(event, "delta", 0) > 0:
                new_val = min(max_val, round(curr + step, 3))
            elif getattr(event, "num", None) == 5 or getattr(event, "delta", 0) < 0:
                new_val = max(min_val, round(curr - step, 3))
            else:
                return

            var.set(str(new_val))
            self.apply_parameters()

        widget.bind("<MouseWheel>", _on_scroll)
        widget.bind("<Button-4>", _on_scroll)
        widget.bind("<Button-5>", _on_scroll)

    def _build_hero_input(self, parent, title_text, var, unit_text, step=1.0, min_v=0.0, max_v=1000.0):
        """Large prominent dark readout/input box for primary setpoint (Voltage / Current)."""
        tk.Label(
            parent,
            text=title_text,
            font=("Helvetica", self.font_size, "bold"),
            bg=self.label_color,
            fg="#FFFFFF"
        ).pack(side="top", pady=(0, 3))

        display_box = tk.Frame(
            parent,
            bg="#262A2E",
            bd=1,
            relief="solid",
            highlightthickness=1,
            highlightbackground="#0B2E42"
        )
        display_box.pack(side="top", fill="both", expand=True, padx=2, pady=(0, 2))

        inner_val = tk.Frame(display_box, bg="#262A2E")
        inner_val.pack(expand=True)

        entry = tk.Entry(
            inner_val,
            textvariable=var,
            width=5,
            font=("Helvetica", self.display_font_size, "bold"),
            justify="right",
            bd=0,
            highlightthickness=0,
            bg="#262A2E",
            fg="#FFE600",
            insertbackground="#FFE600"
        )
        entry.pack(side="left", padx=(4, 4))
        entry.bind("<Return>", lambda e: self.apply_parameters())

        unit_lbl = tk.Label(
            inner_val,
            text=unit_text,
            font=("Helvetica", self.display_font_size, "bold"),
            bg="#262A2E",
            fg="#FFE600"
        )
        unit_lbl.pack(side="left", padx=(0, 6))

        for w in (display_box, inner_val, entry, unit_lbl):
            self._bind_scrollable(w, var, step=step, min_val=min_v, max_val=max_v)
        for w in (display_box, inner_val, unit_lbl):
            w.bind("<Button-1>", lambda e: entry.focus_set())

        return entry

    def _build_scroll_row(self, parent, row_idx, label_text, var, unit_text, step=1.0, min_v=-1000.0, max_v=1000.0):
        """Creates a single active, mouse-wheel scrollable parameter row."""
        parent.grid_rowconfigure(row_idx, weight=1)
        tk.Label(
            parent, text=label_text, font=("Helvetica", self.font_size, "bold"),
            bg=self.label_color, fg="#FFFFFF"
        ).grid(row=row_idx, column=0, sticky="w", pady=1)

        entry = tk.Entry(
            parent, textvariable=var, width=7, font=("Helvetica", self.font_size, "bold"),
            justify="center", bd=1, bg="#FFFFFF", fg="#000000"
        )
        entry.grid(row=row_idx, column=1, padx=3, pady=1)
        entry.bind("<Return>", lambda e: self.apply_parameters())
        self._bind_scrollable(entry, var, step=step, min_val=min_v, max_val=max_v)

        tk.Label(
            parent, text=unit_text, font=("Helvetica", self.font_size, "bold"),
            bg=self.label_color, fg="#DCE2E8"
        ).grid(row=row_idx, column=2, sticky="w", pady=1)
        return entry

    def _build_step_cell(self, parent, row, col_start, label, var, unit, step=1.0, min_v=0.0, max_v=1000.0):
        lbl = tk.Label(parent, text=label, font=("Helvetica", self.font_size, "bold"), bg=self.label_color, fg="#FFFFFF")
        lbl.grid(row=row, column=col_start, sticky="w", padx=(2, 1), pady=1)

        entry = tk.Entry(parent, textvariable=var, width=5, font=("Helvetica", self.font_size, "bold"), justify="center", bd=1)
        entry.grid(row=row, column=col_start + 1, padx=1, pady=1)
        entry.bind("<Return>", lambda e: self.apply_parameters())
        self._bind_scrollable(entry, var, step=step, min_val=min_v, max_val=max_v)

        unit_lbl = tk.Label(parent, text=unit, font=("Helvetica", self.font_size, "bold"), bg=self.label_color, fg="#DCE2E8")
        unit_lbl.grid(row=row, column=col_start + 2, sticky="w", padx=(1, 3), pady=1)

    def render_parameter_inputs(self):
        """Shows ONLY the relevant scrollable blocks for the active Power Mode, Category, and Control."""
        for widget in self.form_container.winfo_children():
            widget.destroy()

        inner = tk.Frame(self.form_container, bg=self.label_color)
        inner.pack(fill="both", expand=True)

        direction = self.operation_dir_var.get()
        category = self.category_var.get()
        sub_mode = self.sub_mode_var.get()

        # ---------------------------------------------------------------------
        # CASE 1: LIST MODE (Controlled by CSV Sequence)
        # ---------------------------------------------------------------------
        if category == "List":
            file_display = (
                os.path.basename(self.active_sequence_path)
                if self.active_sequence_path
                else "No file selected"
            )
            tk.Label(
                inner,
                text="Active Sequence File:",
                font=("Helvetica", self.font_size, "bold"),
                bg=self.label_color,
                fg="#DCE2E8",
            ).pack(pady=(16, 4))

            tk.Label(
                inner,
                text=file_display,
                font=("Helvetica", self.font_size, "bold"),
                bg="#002233",
                fg="#00FFCC",
                padx=8,
                pady=6,
                relief="groove",
                bd=1,
            ).pack(fill="x", padx=6, pady=2)
            return

        # ---------------------------------------------------------------------
        # CASE 2: SINK (OFF-GRID) -> AC Grid-Forming Voltage & Frequency
        # ---------------------------------------------------------------------
        if direction == "Sink (Off-Grid)":
            inner.grid_columnconfigure(0, weight=1)
            inner.grid_columnconfigure((1, 2), weight=0)
            self._build_scroll_row(inner, 0, "AC Volt :", self.set_ac_volt_var, "V", step=1.0, min_v=340.0, max_v=420.0)
            self._build_scroll_row(inner, 1, "AC Freq :", self.set_ac_freq_var, "Hz", step=0.5, min_v=50.0, max_v=60.0)
            tk.Label(
                inner, text="⚠ Disconnect utility grid in Off-Grid!",
                font=("Helvetica", self.font_size, "bold"), bg=self.label_color, fg="#FFCC00"
            ).grid(row=2, column=0, columnspan=3, pady=(2, 0))
            return

        # ---------------------------------------------------------------------
        # CASE 3: FIXED MODE (Source, Sink On-Grid, Seamless)
        # ---------------------------------------------------------------------
        if category == "Fixed":
            i_min = -78.0 if direction in ("Sink (On-Grid)", "Seamless") else 0.0
            i_max = 0.0 if direction == "Sink (On-Grid)" else 73.5

            if sub_mode == "CV":
                if self.set_volt_var.get() == "-":
                    self.set_volt_var.set("0.0")
                self._build_hero_input(inner, "VOLTAGE:", self.set_volt_var, "V", step=1.0, min_v=0.0, max_v=1000.0)

            elif sub_mode == "CC":
                if self.set_curr_var.get() == "-":
                    self.set_curr_var.set("0.0")
                self._build_hero_input(inner, "CURRENT:", self.set_curr_var, "A", step=0.5, min_v=i_min, max_v=i_max)

            elif sub_mode == "CP":
                inner.grid_columnconfigure(0, weight=1)
                inner.grid_columnconfigure((1, 2), weight=0)
                if self.set_pwr_var.get() == "-":
                    self.set_pwr_var.set("0.0")
                if self.set_volt_var.get() == "-":
                    self.set_volt_var.set("400.0")
                self._build_scroll_row(inner, 0, "Power (P) :", self.set_pwr_var, "W", step=50.0, min_v=-22000.0, max_v=22000.0)
                self._build_scroll_row(inner, 1, "Voltage :", self.set_volt_var, "V", step=5.0, min_v=150.0, max_v=1000.0)
                if direction in ("Sink (On-Grid)", "Seamless"):
                    self._build_scroll_row(inner, 2, "Reactive (Q):", self.set_q_var, "Var", step=50.0, min_v=-10500.0, max_v=10500.0)

        # ---------------------------------------------------------------------
        # CASE 4: STEP MODE (CV, CC, and CP)
        # ---------------------------------------------------------------------
        elif category == "Step":
            inner.grid_columnconfigure((0, 3), weight=1)
            inner.grid_columnconfigure((1, 2, 4, 5), weight=0)

            if sub_mode in ("CV", "CC"):
                unit = "A" if sub_mode == "CC" else "V"
                self._build_step_cell(inner, 0, 0, "Min :", self.step_min_var, unit, step=1.0, min_v=-1000.0, max_v=1000.0)
                self._build_step_cell(inner, 1, 0, "Max :", self.step_max_var, unit, step=1.0, min_v=-1000.0, max_v=1000.0)
                self._build_step_cell(inner, 0, 3, "Step :", self.step_size_var, unit, step=0.5, min_v=0.1, max_v=500.0)
                self._build_step_cell(inner, 1, 3, "Total T:", self.step_time_var, "s", step=1.0, min_v=0.5, max_v=3600.0)

            elif sub_mode == "CP":
                self._build_step_cell(inner, 0, 0, "Min P:", self.step_pwr_min_var, "W", step=50.0, min_v=-22000.0, max_v=22000.0)
                self._build_step_cell(inner, 1, 0, "Max P:", self.step_pwr_max_var, "W", step=50.0, min_v=-22000.0, max_v=22000.0)
                self._build_step_cell(inner, 2, 0, "V Cap:", self.step_vi_lim_var, "V", step=5.0, min_v=150.0, max_v=1000.0)
                self._build_step_cell(inner, 0, 3, "Step :", self.step_size_var, "W", step=10.0, min_v=1.0, max_v=5000.0)
                self._build_step_cell(inner, 1, 3, "Total T:", self.step_time_var, "s", step=1.0, min_v=0.5, max_v=3600.0)

    # =========================================================================
    # Event Callbacks & Routing
    # =========================================================================

    def on_direction_change(self, event=None):
        """Handles switching between Source, Sink (On-Grid), Sink (Off-Grid), and Seamless."""
        self.force_standby()
        direction = self.operation_dir_var.get()
        print(f"[POWER MODE EVENT]: Switched to -> {direction}")

        hierarchy = self.OFF_GRID_HIERARCHY if direction == "Sink (Off-Grid)" else self.MODE_HIERARCHY
        self.category_dropdown["values"] = list(hierarchy.keys())
        if self.category_var.get() not in hierarchy:
            self.category_var.set("Fixed")

        avail_sub = hierarchy[self.category_var.get()]
        self.sub_mode_dropdown["values"] = avail_sub
        if self.sub_mode_var.get() not in avail_sub:
            self.sub_mode_var.set(avail_sub[0])
        self.update_mode_sequence(self.category_var.get())
        self.render_parameter_inputs()
        self.sync_mode_state()
        self.load_limits()
        self.apply_parameters()
        

    def send_fixed_mode(self):
        base = self.get_stage_and_sequence()
        direction = base["operation_direction"]
        sub = self.sub_mode_var.get()

        if direction == "Sink (Off-Grid)":
            payload = {
                **base,
                "mode": "Fixed",
                "control_sub_mode": "AC_OFF_GRID",
                "ac_target_voltage": float(self.set_ac_volt_var.get()),
                "ac_target_frequency": float(self.set_ac_freq_var.get()),
                "target_voltage": 0.0,
                "target_current": 0.0,
                "target_power": 0.0,
            }
        else:
            v_val = float(self.set_volt_var.get()) if sub in ("CV", "CP") else 0.0
            i_val = float(self.set_curr_var.get()) if sub == "CC" else 0.0
            p_val = float(self.set_pwr_var.get()) if sub == "CP" else 0.0
            q_val = float(self.set_q_var.get()) if (sub == "CP" and direction in ("Sink (On-Grid)", "Seamless")) else 0.0

            payload = {
                **base,
                "mode": "Fixed",
                "control_sub_mode": sub,
                "target_voltage": v_val,
                "target_current": i_val,
                "target_power": p_val,
                "target_reactive_power": q_val,
            }
        self._dispatch_to_worker(payload)

    def send_step_mode(self):
        base = self.get_stage_and_sequence()
        sub = self.sub_mode_var.get()

        if sub == "CP":
            s_min = float(self.step_pwr_min_var.get())
            s_max = float(self.step_pwr_max_var.get())
            v_cap = float(self.step_vi_lim_var.get())
            unit = "W"
        else:
            s_min = float(self.step_min_var.get())
            s_max = float(self.step_max_var.get())
            v_cap = 0.0
            unit = "A" if sub == "CC" else "V"

        s_size = max(0.01, abs(float(self.step_size_var.get())))
        total_time = max(0.1, float(self.step_time_var.get()))
        num_steps = max(1.0, (abs(s_max - s_min) / s_size))
        per_step_sec = round(total_time / num_steps, 4)

        payload = {
            **base,
            "mode": "Step",
            "control_sub_mode": sub,
            "step_min": s_min,
            "step_max": s_max,
            "step_size": s_size,
            "step_total_time_sec": total_time,
            "step_time_sec": per_step_sec,
            "step_v_cap": v_cap,
            "step_unit": unit,
        }
        self._dispatch_to_worker(payload)

    def on_stage_change(self, event=None):
        stage = self.system_stage_var.get()
        if hasattr(self, "controller") and self.controller and hasattr(self.controller, "shared_data"):
            self.controller.shared_data["system_stage"] = stage
        self.apply_parameters()

    def on_category_change(self, event=None):
        self.force_standby()
        category = self.category_var.get()
        available_sub_modes = self.MODE_HIERARCHY.get(category, ["CV"])

        self.sub_mode_dropdown["values"] = available_sub_modes
        self.sub_mode_var.set(available_sub_modes[0])

        self.update_mode_sequence(category)

        button_labels = {
            "Fixed": "Config",
            "List": "Config",
            "Step": "Config",
        }
        self.btn_seq.config(text=button_labels.get(category, "Config"))

        self.render_parameter_inputs()
        self.sync_mode_state()
        self.apply_parameters()

        if category == "List":
            self.open_sequence_config()

    def on_sub_mode_change(self, event=None):
        self.force_standby()
        self.update_mode_sequence(
            self.category_var.get()
        )

        self.render_parameter_inputs()
        self.sync_mode_state()
        self.apply_parameters()

    def sync_mode_state(self):
        cat = self.category_var.get()
        sub = self.sub_mode_var.get()
        direction = self.operation_dir_var.get()
        if hasattr(self, "controller") and self.controller and hasattr(self.controller, "shared_data"):
            self.controller.shared_data["operation_direction"] = direction
            self.controller.shared_data["active_category"] = cat
            self.controller.shared_data["mode"] = cat
            self.controller.shared_data["control_sub_mode"] = sub

    def open_sequence_config(self):
        category = self.category_var.get()
        print(f"[CONFIG EVENT]: Opening configuration for {category}")

        if not hasattr(self, "controller") or not self.controller:
            return

        if category == "List":
            if not self.active_sequence_path or not os.path.exists(self.active_sequence_path):
                chosen_file = filedialog.askopenfilename(
                    parent=self,
                    title="Select Active Sequence for List Mode",
                    filetypes=[
                        ("CSV Files (*.csv)", "*.csv"),
                        ("All Files (*.*)", "*.*"),
                    ],
                )
                if chosen_file:
                    self.set_active_sequence_file(chosen_file)
                return

            self.controller.show_frame("canSequencePage")

        elif category == "Battery Sim":
            self.choose_battery_model_file()

        else:
            self.controller.show_frame("canSequencePage")

    def choose_battery_model_file(self):
        """Opens file dialog to select a battery model file (.json) and pushes it to controller."""
        chosen_file = filedialog.askopenfilename(
            parent=self,
            title="Select Battery Model File",
            filetypes=[
                ("JSON Files (*.json)", "*.json"),
                ("All Files (*.*)", "*.*")
            ],
        )
        if chosen_file:
            self.battery_model_file_path = chosen_file
            model_data = {}
            try:
                with open(chosen_file, "r", encoding="utf-8") as f:
                    model_data = json.load(f)
            except Exception as e:
                print(f"[ERROR]: Failed to parse battery model file: {e}")

            if hasattr(self, "controller") and self.controller and hasattr(self.controller, "shared_data"):
                self.controller.shared_data["battery_model_file_path"] = chosen_file
                self.controller.shared_data["battery_model"] = model_data
                self.controller.shared_data["model_file_exists"] = True

            print(f"[BATTERY MODEL SELECTED]: {chosen_file}")
            self.send_battery_sim_mode()
    def force_standby(self):

        self.system_stage_var.set("Standby")

        if (
            hasattr(self, "controller")
            and self.controller
            and hasattr(self.controller, "shared_data")
        ):
            self.controller.shared_data.update({
                "system_stage": "Standby",
                "is_running": False
            })
        # =========================================================================
    # Limit Management (Manual UPDATE & Direction-Aware Loading)
    # =========================================================================

    def _get_active_limit_file(self):
        direction = self.operation_dir_var.get()
        filename = self.DIRECTION_LIMIT_FILES.get(direction, "limit_source.json")
        return Filemanager.get_required_path(filename)

    def load_limits(self):
        """Loads limit thresholds matching the selected Power Mode (Source/Sink/Seamless)."""
        limit_file = self._get_active_limit_file()
        data = Filemanager.load_json(limit_file)
        if data:
            self.lim_max_volt_var.set(str(data.get("pos_voltage_limit", "60.0")))
            self.lim_min_volt_var.set(str(data.get("neg_voltage_limit", "0.0")))
            self.lim_src_curr_var.set(str(data.get("pos_current_limit", "10.0")))
            self.lim_snk_curr_var.set(str(data.get("neg_current_limit", "-10.0")))
            self.lim_src_pwr_var.set(str(data.get("pos_power_limit", "600.0")))
            self.lim_snk_pwr_var.set(str(data.get("neg_power_limit", "-600.0")))
            self.lim_max_temp_var.set(str(data.get("max_temperature", "85.0")))
            self.lim_max_energy_var.set(str(data.get("max_energy_supplied", "1000.0")))

            if hasattr(self, "controller") and self.controller and hasattr(self.controller, "shared_data"):
                self.controller.shared_data["limits"] = data
                self.controller.shared_data.update(data)

    def update_limits(self):
        """Triggered exclusively by the UPDATE button to save limits to disk & RAM."""
        try:
            limits_data = {
                "pos_voltage_limit": float(self.lim_max_volt_var.get()),
                "neg_voltage_limit": float(self.lim_min_volt_var.get()),
                "pos_current_limit": float(self.lim_src_curr_var.get()),
                "neg_current_limit": float(self.lim_snk_curr_var.get()),
                "pos_power_limit": float(self.lim_src_pwr_var.get()),
                "neg_power_limit": float(self.lim_snk_pwr_var.get()),
                "max_temperature": float(self.lim_max_temp_var.get()),
                "max_energy_supplied": float(self.lim_max_energy_var.get())
            }

            if hasattr(self, "controller") and self.controller and hasattr(self.controller, "shared_data"):
                self.controller.shared_data["limits"] = limits_data
                self.controller.shared_data.update(limits_data)

            limit_file = self._get_active_limit_file()
            Filemanager.save_json(limit_file, limits_data)

            print(f"[MANUAL LIMIT UPDATE]: Saved to {limit_file.name} -> {limits_data}")

        except ValueError:
            print("[INPUT ERROR]: Please enter valid numeric values for all limit fields.")
        except Exception as e:
            print(f"[ERROR]: Failed to write limit file: {e}")

    # =========================================================================
    # Telemetry Polling & Worker Dispatch
    # =========================================================================

    def poll_value(self):
        """Periodically updates the displayed telemetry values from shared_data."""
        if hasattr(self, "controller") and self.controller and hasattr(self.controller, "shared_data"):
            data = self.controller.shared_data

            self.dc_volt_var.set(f"{data.get('dc_voltage', 0.0):.2f} V")
            self.dc_curr_var.set(f"{data.get('dc_current', 0.0):.2f} A")
            self.dc_pwr_var.set(f"{data.get('dc_power', 0.0):.2f} W")
            self.dc_eff_var.set(f"{data.get('dc_efficiency', 0.0):.1f} %")

            self.ac_volt_var.set(f"{data.get('ac_voltage', 0.0):.2f} V")
            self.ac_curr_var.set(f"{data.get('ac_current', 0.0):.2f} A")
            self.ac_pwr_var.set(f"{data.get('ac_power', 0.0):.2f} W")
            self.ac_freq_var.set(f"{data.get('ac_frequency', 0.0):.2f} Hz")
            self.update_operation_indicators(data)

        self.after(self.polling_interval_ms, self.poll_value)

    def update_mode_sequence(self, category: str):
        direction = self.operation_dir_var.get()

        if category == "List":
            active_path = ""
            if hasattr(self, "controller") and self.controller:
                active_path = self.controller.shared_data.get("active_sequence_path", "")

            if not active_path:
                active_path = getattr(self, "list_active_sequence_path", "")

            if not active_path or not os.path.exists(active_path):
                default_list = str(Filemanager.get_required_path("List_sequence.csv"))
                if os.path.exists(default_list):
                    active_path = default_list

            self.active_sequence_path = active_path
            print(f"[MODE LIST]: Using active sequence -> '{self.active_sequence_path}'")
        else:
            sub = self.sub_mode_var.get()

            if direction == "Source" and category == "Fixed":

                filename = self.AUTO_SEQUENCE_FILES.get(
                    (direction, category, sub), ""
                )

            else:

                filename = self.AUTO_SEQUENCE_FILES.get(
                    (direction, category), ""
                )

            if filename:
                self.active_sequence_path = str(
                    Filemanager.get_required_path(filename)
                )
            else:
                self.active_sequence_path = ""

            print(
                f"[MODE {direction.upper()} / "
                f"{category.upper()} / {sub}]: "
                f"Assigned sequence -> "
                f"'{self.active_sequence_path}'"
            )


    def set_active_sequence_file(self, csv_file_path: str):
        self.list_active_sequence_path = csv_file_path
        self.active_sequence_path = csv_file_path

        if hasattr(self, "controller") and self.controller:
            self.controller.shared_data["active_sequence_path"] = csv_file_path
            self.controller.shared_data["active_sequence_csv"] = csv_file_path

        self.render_parameter_inputs()
        self.send_list_mode()

    def get_stage_and_sequence(self):
        stage = self.system_stage_var.get()
        direction = self.operation_dir_var.get()
        return {
            "operation_direction": direction,
            "system_stage": stage,
            "is_running": (stage == "Run"),
            "active_sequence_csv": self.active_sequence_path,
            "sequence_file_exists": bool(
                self.active_sequence_path and os.path.exists(self.active_sequence_path)
            ),
        }


    def send_list_mode(self):
        base = self.get_stage_and_sequence()
        self.update_mode_sequence("List")
        sub = self.sub_mode_var.get()
        payload = {
            **base,
            "mode": "List",
            "control_sub_mode": sub,
            "active_sequence_csv": self.active_sequence_path,
            "sequence_file_exists": bool(self.active_sequence_path and os.path.exists(self.active_sequence_path)),
        }
        self._dispatch_to_worker(payload)

    def send_battery_sim_mode(self):
        self.update_mode_sequence("Battery Sim")
        base = self.get_stage_and_sequence()
        sub = self.sub_mode_var.get()

        model_path = self.battery_model_file_path
        if not model_path and hasattr(self, "controller") and self.controller and hasattr(self.controller, "shared_data"):
            model_path = self.controller.shared_data.get("battery_model_file_path", "")
        self.battery_model_file_path = model_path

        v_str = self.set_volt_var.get()
        i_str = self.set_curr_var.get()
        p_str = self.set_pwr_var.get()

        v_val = float(v_str) if sub in ("CV", "Ri") and v_str != "-" else 0.0
        i_val = float(i_str) if sub == "CC" and i_str != "-" else 0.0
        p_val = float(p_str) if sub == "CP" and p_str != "-" else 0.0

        payload = {
            **base,
            "mode": "Battery Sim",
            "active_category": "Battery Sim",
            "control_sub_mode": sub,
            "active_sequence_csv": self.active_sequence_path,
            "battery_model_file_path": model_path,
            "battery_model_exists": bool(model_path and os.path.exists(model_path)),
            "target_voltage": v_val,
            "target_current": i_val,
            "target_power": p_val,
            "sim_voltage": v_val,
            "sim_current": i_val,
        }
        self._dispatch_to_worker(payload)

    def _dispatch_to_worker(self, payload: dict):
        if hasattr(self, "controller") and self.controller:
            self.controller.shared_data.update(payload)
            print(f"FROM GUI : [WORKER DISPATCH]: {payload}")

    def apply_parameters(self):
        category = self.category_var.get()
        dispatch_table = {
            "Fixed": self.send_fixed_mode,
            "Step": self.send_step_mode,
            "List": self.send_list_mode,
            "Battery Sim": self.send_battery_sim_mode,
        }
        func = dispatch_table.get(category)
        if func:
            try:
                func()
            except ValueError as e:
                print(f"[INPUT ERROR]: Invalid numerical input: {e}")

    def update_operation_indicators(self, data):
        stage = data.get("system_stage", "Standby")
        if (stage == "Standby"and self.system_stage_var.get() != "Standby"):
            self.system_stage_var.set("Standby")
        regulation = data.get(
            "active_regulation_mode", "Unknown"
        )

        # Running indicator
        if stage == "Run":

            self._run_blink = not self._run_blink

            led_color = (
                "#00FF66" if self._run_blink
                else "#005522"
            )

            self.run_led.config(fg=led_color)

            self.run_status_lbl.config(
                text="RUNNING",
                fg="#00FF66"
            )

        elif stage == "Ping":

            self.run_led.config(fg="#00CCFF")

            self.run_status_lbl.config(
                text="PING",
                fg="#00CCFF"
            )

        else:

            self._run_blink = False

            self.run_led.config(fg="#888888")

            self.run_status_lbl.config(
                text="STANDBY",
                fg="#AAAAAA"
            )

        # Regulation mode indicator
        if stage != "Run":

            self.regulation_lbl.config(
                text="--",
                fg="#AAAAAA"
            )

        elif regulation == "CV":

            self.regulation_lbl.config(
                text="CV MODE",
                fg="#00FF66"
            )

        elif regulation == "CC":

            self.regulation_lbl.config(
                text="CC MODE",
                fg="#FFAA00"
            )

        elif regulation == "CP":

            self.regulation_lbl.config(
                text="CP MODE",
                fg="#00CCFF"
            )

        else:

            self.regulation_lbl.config(
                text="UNKNOWN",
                fg="#AAAAAA"
            )
