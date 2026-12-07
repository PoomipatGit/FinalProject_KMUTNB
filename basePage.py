import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import csv
import json
import os
import pandas as pd




class BasePage(tk.Frame):
	button_color = "#573172"
	label_color = "#8056a5"

	def __init__(self, parent, controller=None):
		super().__init__(parent, bg="#ffffff")
		self.controller = controller

		# Grid configuration for the entire page frame
		self.grid_rowconfigure(0, weight=0)  # Row 0: Top bar (Fixed height)
		self.grid_rowconfigure(1, weight=1)  # Row 1: Main content area (Expands)
		self.grid_columnconfigure(0, weight=1)

		# 1. Top Status Bar Container placed at Row 0
		self.top_container = tk.Frame(self, bg="#FFFFFF")
		self.top_container.grid(row=0, column=0, sticky="ew", padx=0, pady=(0, 2))
		
		self.setup_status_bar()

	@property
	def PAGES_MAP(self):
		"""Lazy-loads page classes when accessed to prevent circular import loops."""
		from batterytest import BatteryTestpage
		from canMessageSetup import canMessageSetup
		from homePage import homePage
		from warningmessagePage import WarningmessagePage
		from canlogPage import CanlogPage
		from Canconfig import Canconfigpage
		from batterysimulationPage import Batterysimulationpage
		from canMessageCommand import canMessageCommand
		from canSequencePage import canSequencePage
		from OperationPage import OperationPage


		return {
			"Home": homePage,
			"Operation": OperationPage,
			"Battery Test": BatteryTestpage,
			"Battery Simulation": Batterysimulationpage,
			"Warning Messages": WarningmessagePage,
			"CAN Log": CanlogPage,
			"CAN Config": Canconfigpage,
			"saved Command": canMessageCommand,
			"Sequence Config": canSequencePage,
		}

	def _get_page_display_name(self):
		cls_name = self.__class__.__name__
		name_lookup = {
			"homePage": "HOME",
			"OperationPage": "OPERATION",
			"BatteryTestpage": "BATTERY TEST",
			"Batterysimulationpage": "BATTERY SIMULATION",
			"canMessageCommand": "SAVED COMMAND",
			"canSequencePage": "SEQUENCE CONFIG"
		}
		return name_lookup.get(cls_name, cls_name.upper())

	def setup_status_bar(self):
		btn_style = {
			"font": ("Helvetica", 9, "bold"),
			"relief": "groove",
			"bd": 2,
			"padx": 8,
			"pady": 1,
			"activebackground": self.button_color,
		}

		# Divide top_container using 3 balanced sections (Left, Center, Right)
		self.top_container.grid_columnconfigure(0, weight=0)  # Left Nav
		self.top_container.grid_columnconfigure(1, weight=1)  # Center Title
		self.top_container.grid_columnconfigure(2, weight=0)  # Right Controls

		# --- Section 1: Left Navigation ---
		left_box = tk.Frame(self.top_container, bg="#FFFFFF")
		left_box.grid(row=0, column=0, sticky="w", padx=4, pady=2)

		# Back & Home Buttons
		tk.Button(
			left_box, text="Back", bg=self.button_color, fg="#FFFFFF",
			command=self.handle_back, **btn_style
		).pack(side="left", padx=2)

		tk.Button(
			left_box, text="Home", bg=self.button_color, fg="#FFFFFF",
			command=self.go_home, **btn_style
		).pack(side="left", padx=2)

		# Dynamic File Menubutton
		self.file_btn = tk.Menubutton(
			left_box,
			text="File ▾",
			bg=self.button_color,
			fg="#FFFFFF",
			font=("Helvetica", 9, "bold"),
			relief="groove",
			bd=2,
			padx=8,
			pady=1,
			activebackground=self.button_color,
			activeforeground="#FFFFFF"
		)
		self.file_btn.pack(side="left", padx=2)

		self.file_menu = tk.Menu(self.file_btn, tearoff=0, font=("Helvetica", 9))
		self.file_btn["menu"] = self.file_menu

		# Re-populate dropdown items based on active page right before opening
		self.file_btn.bind("<Button-1>", lambda e: self.rebuild_file_menu())

		# Navigation Combobox
		tk.Label(
			left_box, text="Navigate:", font=("Helvetica", 9, "bold"),
			bg="#FFFFFF", fg=self.button_color
		).pack(side="left", padx=(6, 2))

		self.nav_dropdown = ttk.Combobox(
			left_box, values=list(self.PAGES_MAP.keys()),
			state="readonly", width=12, font=("Helvetica", 9)
		)
		self.nav_dropdown.set("Select Page...")
		self.nav_dropdown.pack(side="left", padx=2)
		self.nav_dropdown.bind("<<ComboboxSelected>>", self.on_nav_select)

		# --- Section 2: Center Active Page Title ---
		page_name = self._get_page_display_name()
		self.current_page_lbl = tk.Label(
			self.top_container,
			text=f"• {page_name} •",
			font=("Helvetica", 11, "bold"),
			bg="#FFFFFF",
			fg=self.button_color
		)
		self.current_page_lbl.grid(row=0, column=1, sticky="nsew", padx=6)

		# --- Section 3: Right Control Buttons ---
		right_box = tk.Frame(self.top_container, bg="#FFFFFF")
		right_box.grid(row=0, column=2, sticky="e", padx=4, pady=2)

		for text, cmd in [
			("Protection", self.open_protection_popup),
			("Restart", self.handle_restart),
			("Stop", self.handle_stop),
			("Clear", self.handle_clear),
		]:
			tk.Button(
				right_box, text=text, bg=self.button_color, fg="#FFFFFF",
				command=cmd, **btn_style
			).pack(side="left", padx=2)

	# -------------------------------------------------------------------------
	# Context-Aware File Menu Generation
	# -------------------------------------------------------------------------

	def rebuild_file_menu(self):
		"""Builds page-specific options inside the File dropdown."""
		self.file_menu.delete(0, tk.END)
		cls_name = self.__class__.__name__

		if cls_name == "canMessageCommand":
			# Saved Command Page
			self.file_menu.add_command(label="Open Command List...", command=self.open_command_list)
			self.file_menu.add_command(label="Save Command List...", command=self.save_command_list)

		elif cls_name == "canSequencePage":
			# Sequence Config Page
			self.file_menu.add_command(label="Open Sequence...", command=self.open_sequence_file)
			self.file_menu.add_command(label="Save Sequence...", command=self.save_sequence_file)

		else:
			# General Pages (Home, Source, Load, Battery Test, etc.)
			self.file_menu.add_command(label="Open Config...", command=self.open_config_file)
			self.file_menu.add_command(label="Save Config...", command=self.save_config_file)
	# -------------------------------------------------------------------------
	# Start/Stop/Clear Handlers 
	# -------------------------------------------------------------------------
	def handle_stop(self):
		print("[EMERGENCY STOP]: Forcing Standby & Output OFF")
		if hasattr(self, "controller") and self.controller:
			if hasattr(self.controller, "shared_data"):
				self.controller.shared_data["system_stage"] = "Standby"
				self.controller.shared_data["is_running"] = False
			if hasattr(self.controller, "command_queue"):
				self.controller.command_queue.put({"action": "EMERGENCY_STOP"})

	def handle_restart(self):
		print("[SYSTEM RESTART]: Sending reset command")
		if hasattr(self, "controller") and self.controller:
			if hasattr(self.controller, "shared_data"):
				self.controller.shared_data["error_log"] = []
				self.controller.shared_data["system_stage"] = "Standby"
			if hasattr(self.controller, "command_queue"):
				self.controller.command_queue.put({"action": "RESTART"})

	def handle_clear(self):
		print("[UI CLEAR]: Clearing active warnings/logs")
		if hasattr(self, "controller") and self.controller and hasattr(self.controller, "shared_data"):
			self.controller.shared_data["error_log"] = []

	# -------------------------------------------------------------------------
	# Config Actions (General Pages)
	# -------------------------------------------------------------------------

	def open_config_file(self):
		"""Loads configuration JSON."""
		file_path = filedialog.askopenfilename(
			parent=self,
			title="Open Configuration",
			filetypes=[("JSON Files (*.json)", "*.json"), ("All Files (*.*)", "*.*")]
		)
		if not file_path:
			return

		print(f"[CONFIG]: Opening -> {file_path}")
		if hasattr(self, "load_config_data"):
			try:
				with open(file_path, "r", encoding="utf-8") as f:
					config = json.load(f)
				self.load_config_data(config)
			except Exception as e:
				messagebox.showerror("Error", f"Failed to load config: {e}")
		else:
			messagebox.showinfo("Open Config", f"Opened: {file_path}\n(Placeholder handler)")

	def save_config_file(self):
		"""Saves configuration to JSON."""
		file_path = filedialog.asksaveasfilename(
			parent=self,
			title="Save Configuration",
			defaultextension=".json",
			filetypes=[("JSON Files (*.json)", "*.json"), ("All Files (*.*)", "*.*")]
		)
		if not file_path:
			return

		print(f"[CONFIG]: Saving to -> {file_path}")
		if hasattr(self, "get_config_data"):
			try:
				data = self.get_config_data()
				with open(file_path, "w", encoding="utf-8") as f:
					json.dump(data, f, indent=4)
				messagebox.showinfo("Saved", f"Configuration saved to:\n{file_path}")
			except Exception as e:
				messagebox.showerror("Error", f"Failed to write config: {e}")
		else:
			messagebox.showinfo("Save Config", f"Saved: {file_path}\n(Placeholder handler)")

	# -------------------------------------------------------------------------
	# 2. Command List Actions (canMessageCommand)
	# -------------------------------------------------------------------------

	def open_command_list(self):
		"""Loads a CSV file into the active page DataFrame."""
		file_path = filedialog.askopenfilename(
			parent=self,
			title="Open Command List (.csv)",
			filetypes=[("CSV Files (*.csv)", "*.csv"), ("All Files (*.*)", "*.*")]
		)
		if not file_path:
			return

		try:
			df = pd.read_csv(file_path)
			if hasattr(self, "load_dataframe"):
				self.load_dataframe(df)
			elif hasattr(self, "load_command_csv"):
				self.load_command_csv(file_path)
			messagebox.showinfo("Loaded", f"Command list loaded successfully from:\n{file_path}")
		except Exception as e:
			messagebox.showerror("Error", f"Failed to load command list: {e}")

	def save_command_list(self):
		"""Saves registered commands from DataFrame/Tree to a CSV file."""
		file_path = filedialog.asksaveasfilename(
			parent=self,
			title="Save Command List (.csv)",
			defaultextension=".csv",
			filetypes=[("CSV Files (*.csv)", "*.csv"), ("All Files (*.*)", "*.*")]
		)
		if not file_path:
			return

		try:
			df = None
			# Option A: Get DataFrame via page hook
			if hasattr(self, "get_dataframe"):
				df = self.get_dataframe()

			# Option B: Fallback to reading active Treeview rows
			elif hasattr(self, "tree"):
				rows = [self.tree.item(item)["values"] for item in self.tree.get_children()]
				headers = [self.tree.heading(col)["text"] for col in self.tree["columns"]]
				if rows:
					df = pd.DataFrame(rows, columns=headers)

			if df is None or df.empty:
				messagebox.showwarning("Warning", "No commands in table to save.")
				return

			# Save DataFrame to CSV
			df.to_csv(file_path, index=False)
			messagebox.showinfo("Saved", f"Command list saved successfully to:\n{file_path}")

		except Exception as e:
			messagebox.showerror("Save Error", f"Failed to save CSV: {e}")

	# -------------------------------------------------------------------------
	# 3. Sequence Actions (canSequencePage)
	# -------------------------------------------------------------------------

	def save_sequence_file(self):
		"""Exports active Treeview sequence table to CSV."""
		file_path = filedialog.asksaveasfilename(
			parent=self,
			title="Save Active Sequence Table",
			defaultextension=".csv",
			filetypes=[("CSV Files (*.csv)", "*.csv"), ("All Files (*.*)", "*.*")]
		)
		if not file_path:
			return

		if hasattr(self, "tree"):
			try:
				headers = [self.tree.heading(col)["text"] for col in self.tree["columns"]]
				rows = [self.tree.item(item)["values"] for item in self.tree.get_children()]

				with open(file_path, mode="w", newline="", encoding="utf-8") as f:
					writer = csv.writer(f)
					writer.writerow(headers)
					writer.writerows(rows)
				messagebox.showinfo("Saved", f"Sequence saved to:\n{file_path}")
			except Exception as e:
				messagebox.showerror("Error", f"Failed to save sequence: {e}")

	# -------------------------------------------------------------------------
	# Navigation Handlers
	# -------------------------------------------------------------------------

	def handle_back(self):
		if hasattr(self, "controller") and self.controller and hasattr(self.controller, "go_back"):
			self.controller.go_back()

	def on_nav_select(self, event):
		selected_name = self.nav_dropdown.get()
		target_page = self.PAGES_MAP.get(selected_name)
		if target_page:
			self.navigate_to(target_page)
		self.nav_dropdown.set("Select Page...")

	def navigate_to(self, page_input):
		if self.controller:
			try:
				self.controller.show_frame(page_input)
			except Exception as e:
				print(f"[NAV ERROR]: Failed to route to '{page_input}': {e}")

	def go_home(self):
		home_class = self.PAGES_MAP.get("Home")
		if home_class:
			self.navigate_to(home_class)

	def open_sequence_file(self):
		"""Loads CSV sequence into Treeview table and syncs active path."""
		file_path = filedialog.askopenfilename(
			parent=self,
			title="Open Sequence Table",
			filetypes=[("CSV Files (*.csv)", "*.csv"), ("All Files (*.*)", "*.*")]
		)
		if not file_path:
			return

		try:
			# 1. Load into active page's DataFrame if supported (canSequencePage)
			if hasattr(self, "load_dataframe"):
				df = pd.read_csv(file_path)
				self.load_dataframe(df)
				messagebox.showinfo("Loaded", f"Sequence loaded from:\n{file_path}")
			elif hasattr(self, "load_sequence_csv"):
				self.load_sequence_csv(file_path)

			# 2. Sync path globally so worker and other pages see the same file
			if hasattr(self, "controller") and self.controller:
				self.controller.shared_data["active_sequence_path"] = file_path
				self.controller.shared_data["active_sequence_csv"] = file_path

				if hasattr(self.controller, "frames"):
					for frame in self.controller.frames.values():
						if hasattr(frame, "set_active_sequence_file"):
							frame.set_active_sequence_file(file_path)

		except Exception as e:
			messagebox.showerror("Error", f"Failed to load sequence: {e}")

	def open_protection_popup(self):
		"""เปิด Pop-up ตั้งค่า Protection สไตล์เดียวกับ Battery Sim Edit Popup"""
		popup = tk.Toplevel(self)
		popup.title("Protection Settings")
		popup.geometry("760x530")
		popup.config(bg="#FFFFFF")
		popup.transient(self.winfo_toplevel())
		popup.resizable(False, False)
		popup.wait_visibility()
		popup.grab_set()

		# โหลดค่าที่เคยบันทึกไว้ (จาก shared_data หรือ Required/protection_settings.json)
		req_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Required")
		prot_file = os.path.join(req_dir, "protection_settings.json")
		saved = {}
		if self.controller and hasattr(self.controller, "shared_data"):
			saved = dict(self.controller.shared_data.get("protection_settings", {}))
		if not saved and os.path.exists(prot_file):
			try:
				with open(prot_file, "r", encoding="utf-8") as fp:
					saved = json.load(fp)
			except Exception:
				saved = {}

		# Canvas + Scrollbar เหมือน edit_popup ของ Battery Simulation
		canvas = tk.Canvas(popup, bg="#FFFFFF", highlightthickness=0, scrollregion=(0, 0, 740, 760))
		scrollbar = tk.Scrollbar(popup, orient="vertical", command=canvas.yview)
		canvas.configure(yscrollcommand=scrollbar.set)
		scrollbar.pack(side="right", fill="y")
		canvas.pack(side="left", fill="both", expand=True)

		content_frame = tk.Frame(canvas, bg="#FFFFFF", width=740, height=760)
		canvas.create_window((0, 0), window=content_frame, anchor="nw")

		def on_mousewheel(event):
			if event.delta:
				canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
			elif event.num == 4:
				canvas.yview_scroll(-1, "units")
			elif event.num == 5:
				canvas.yview_scroll(1, "units")

		canvas.bind_all("<MouseWheel>", on_mousewheel)
		canvas.bind_all("<Button-4>", on_mousewheel)
		canvas.bind_all("<Button-5>", on_mousewheel)

		def on_close():
			canvas.unbind_all("<MouseWheel>")
			canvas.unbind_all("<Button-4>")
			canvas.unbind_all("<Button-5>")
			popup.destroy()

		popup.protocol("WM_DELETE_WINDOW", on_close)

		def make_section(y_pos, height, title_text):
			border = tk.Frame(
				content_frame,
				bg="#FFFFFF",
				highlightthickness=1,
				highlightbackground=self.button_color,
			)
			border.place(x=45, y=y_pos + 12, width=650, height=height)
			lbl = tk.Label(
				content_frame,
				text=f" {title_text} ",
				font=("Helvetica", 12, "bold"),
				bg="#FFFFFF",
				fg=self.button_color,
			)
			lbl.place(x=65, y=y_pos)
			border.lower()
			return border

		def make_field(parent, x, y, label_text, default_val, unit_text, title_w=155, entry_w=85):
			tk.Label(
				parent,
				text=label_text,
				font=("Helvetica", 10, "bold"),
				bg="#FFFFFF",
				highlightthickness=1,
				highlightbackground=self.label_color,
				fg=self.button_color,
			).place(x=x, y=y, width=title_w, height=34)

			entry = tk.Entry(
				parent,
				font=("Helvetica", 11),
				bg="#dce2e8",
				fg="black",
				insertbackground=self.button_color,
				relief="flat",
				justify="center",
			)
			entry.insert(0, str(default_val))
			entry.place(x=x + title_w + 4, y=y, width=entry_w, height=34)

			tk.Label(
				parent,
				text=unit_text,
				font=("Helvetica", 10, "bold"),
				bg="#FFFFFF",
				fg=self.button_color,
			).place(x=x + title_w + entry_w + 8, y=y, width=36, height=34)
			return entry

		# --- Section 1: 0x0086 Anti-Islanding ---
		sec_island = make_section(15, 75, "Anti-Islanding")
		tk.Label(
			sec_island,
			text="Island Detection",
			font=("Helvetica", 10, "bold"),
			bg="#FFFFFF",
			highlightthickness=1,
			highlightbackground=self.label_color,
			fg=self.button_color,
		).place(x=20, y=24, width=155, height=34)

		anti_island_var = tk.StringVar(value="Enable" if saved.get("anti_islanding", True) else "Disable")
		anti_island_combo = ttk.Combobox(
			sec_island,
			textvariable=anti_island_var,
			values=["Enable", "Disable"],
			state="readonly",
			font=("Helvetica", 10, "bold"),
		)
		anti_island_combo.place(x=180, y=24, width=110, height=34)

		# --- Section 2: 0x0087 & 0x0088 DC Protection ---
		sec_dc = make_section(110, 80, "DC Protection")
		dc_uvp_entry = make_field(sec_dc, 20, 26, "DC UVP", saved.get("dc_uvp_v", 145.0), "V")
		dc_ovp_entry = make_field(sec_dc, 335, 26, "DC OVP", saved.get("dc_ovp_v", 1030.0), "V")

		# --- Section 3: 0x0089 & 0x008A AC Voltage Protection ---
		sec_ac_v = make_section(210, 125, "AC Voltage Protection")
		ac_uvp_v_entry = make_field(sec_ac_v, 20, 26, "AC UVP Volt", saved.get("ac_uvp_v", 260.0), "V")
		ac_uvp_t_entry = make_field(sec_ac_v, 335, 26, "AC UVP Time", saved.get("ac_uvp_t", 1.00), "s")
		ac_ovp_v_entry = make_field(sec_ac_v, 20, 72, "AC OVP Volt", saved.get("ac_ovp_v", 530.0), "V")
		ac_ovp_t_entry = make_field(sec_ac_v, 335, 72, "AC OVP Time", saved.get("ac_ovp_t", 1.00), "s")

		# --- Section 4: 0x008B - 0x008E AC Frequency Protection ---
		sec_ac_f = make_section(355, 215, "AC UFP / OFP Level 1 & Level 2")
		ac_uf1_hz_entry = make_field(sec_ac_f, 20, 26, "UFP Lv1 Freq", saved.get("ac_uf1_hz", 45.00), "Hz")
		ac_uf1_t_entry = make_field(sec_ac_f, 335, 26, "UFP Lv1 Time", saved.get("ac_uf1_t", 1.00), "s")
		ac_of1_hz_entry = make_field(sec_ac_f, 20, 72, "OFP Lv1 Freq", saved.get("ac_of1_hz", 65.00), "Hz")
		ac_of1_t_entry = make_field(sec_ac_f, 335, 72, "OFP Lv1 Time", saved.get("ac_of1_t", 1.00), "s")
		ac_uf2_hz_entry = make_field(sec_ac_f, 20, 118, "UFP Lv2 Freq", saved.get("ac_uf2_hz", 45.00), "Hz")
		ac_uf2_t_entry = make_field(sec_ac_f, 335, 118, "UFP Lv2 Time", saved.get("ac_uf2_t", 0.20), "s")
		ac_of2_hz_entry = make_field(sec_ac_f, 20, 164, "OFP Lv2 Freq", saved.get("ac_of2_hz", 65.00), "Hz")
		ac_of2_t_entry = make_field(sec_ac_f, 335, 164, "OFP Lv2 Time", saved.get("ac_of2_t", 0.20), "s")

		# --- Save / Cancel Buttons ---
		def save_protection():
			try:
				cfg = {
					"anti_islanding": (anti_island_var.get() == "Enable"),
					"dc_uvp_v": float(dc_uvp_entry.get()),
					"dc_ovp_v": float(dc_ovp_entry.get()),
					"ac_uvp_v": float(ac_uvp_v_entry.get()),
					"ac_uvp_t": float(ac_uvp_t_entry.get()),
					"ac_ovp_v": float(ac_ovp_v_entry.get()),
					"ac_ovp_t": float(ac_ovp_t_entry.get()),
					"ac_uf1_hz": float(ac_uf1_hz_entry.get()),
					"ac_uf1_t": float(ac_uf1_t_entry.get()),
					"ac_of1_hz": float(ac_of1_hz_entry.get()),
					"ac_of1_t": float(ac_of1_t_entry.get()),
					"ac_uf2_hz": float(ac_uf2_hz_entry.get()),
					"ac_uf2_t": float(ac_uf2_t_entry.get()),
					"ac_of2_hz": float(ac_of2_hz_entry.get()),
					"ac_of2_t": float(ac_of2_t_entry.get()),
				}
			except ValueError:
				messagebox.showerror("Invalid Input", "กรุณากรอกค่า Protection เป็นตัวเลขให้ถูกต้อง", parent=popup)
				return

			if self.controller and hasattr(self.controller, "shared_data"):
				self.controller.shared_data["protection_settings"] = cfg

			os.makedirs(req_dir, exist_ok=True)
			with open(prot_file, "w", encoding="utf-8") as fp:
				json.dump(cfg, fp, indent=4)

			print(f"[PROTECTION SAVED]: {cfg}")

			# ส่งคำสั่งเข้า command_queue ให้ Worker ส่ง CAN ตั้งค่า Protection (เฉพาะตอน Standby)
			if self.controller and hasattr(self.controller, "shared_data"):
				stage = self.controller.shared_data.get("system_stage", "Standby")
				if stage == "Run":
					messagebox.showinfo(
						"Saved (Standby Required)",
						"บันทึกค่า Protection ลงไฟล์แล้ว แต่ระบบกำลัง Run อยู่\nกรุณาปรับเป็น Standby แล้วกด Save อีกครั้งเพื่อส่ง CAN",
						parent=popup,
					)
				elif hasattr(self.controller, "command_queue"):
					self.controller.command_queue.put({"action": "APPLY_PROTECTION", "config": cfg})
					print("[PROTECTION]: Dispatched APPLY_PROTECTION to command_queue")

			on_close()

		tk.Button(
			content_frame,
			text="Save",
			font=("Helvetica", 11, "bold"),
			bg=self.button_color,
			fg="#FFFFFF",
			activebackground=self.label_color,
			activeforeground="#FFFFFF",
			relief="groove",
			bd=2,
			command=save_protection,
		).place(x=545, y=600, width=150, height=40)

		tk.Button(
			content_frame,
			text="Cancel",
			font=("Helvetica", 11, "bold"),
			bg="#888888",
			fg="#FFFFFF",
			relief="groove",
			bd=2,
			command=on_close,
		).place(x=380, y=600, width=150, height=40)

