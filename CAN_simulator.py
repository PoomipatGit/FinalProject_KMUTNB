
import can
import math
import threading
import time


class CANSimulator:

    def __init__(self, channel="test", interface="virtual"):

        self.bus = can.interface.Bus(
            interface=interface,
            channel=channel,
            receive_own_messages=False
        )
        self.channel = channel
        self.interface = interface

        self.is_running = False
        self.thread = None

        # Simulated module parameters
        self.target_voltage = 0.0
        self.current_limit = 0.0
        self.output_enabled = False
        self.working_mode = 0
        self.alarm_status = 0
        # Simulated load
        self.load_resistance = 100.0
        self.variable_load = True

        # Dynamic load parameters
        self.load_variation = 0.5
        self.load_freq_hz = 0.1

        # Output dynamics
        self.actual_voltage = 0.0
        self.actual_current = 0.0
        self.ramp_rate_v_per_s = 25.0

        # Regulation status
        self.active_regulation_mode = "Standby"

        # Simulation timing
        self._sim_start_time = time.monotonic()
        self._last_sim_time = self._sim_start_time

        # Simulated resistive load & dynamic waveform parameters
        self.load_resistance = 100.0
        self.actual_voltage = 0.0
        self.ramp_rate_v_per_s = 200.0   # อัตราการไต่ระดับแรงดัน (V/วินาที)
        self.sine_freq_hz = 0.5         # ความถี่คลื่น sine ของกระแส (Hz)
        self._sim_start_time = time.monotonic()
        self._last_sim_time = self._sim_start_time

    def start(self):

        if self.is_running:
            return

        self.is_running = True

        self.thread = threading.Thread(
            target=self._run_loop,
            daemon=True
        )

        self.thread.start()

        print(
            f"[SIMULATOR]: NIUERA module started "
            f"on {self.channel} ({self.interface})"
        )

    def _run_loop(self):

        while self.is_running:

            msg = self.bus.recv(timeout=0.1)

            if msg is None:
                continue

            if not msg.is_extended_id:
                continue

            if msg.arbitration_id != 0x06180780:
                continue

            if len(msg.data) != 8:
                continue

            self.process_message(msg)

    def process_message(self, msg):

        data = msg.data

        function_code = data[0]

        register = int.from_bytes(
            data[2:4], byteorder="big"
        )

        value = int.from_bytes(
            data[4:8], byteorder="big"
        )

        response_data = bytes(data[4:8])

        print(
            f"[SIMULATOR RX] ID: {msg.arbitration_id:08X}"
            f" | Data: {data.hex(' ').upper()}"
        )

        # SET commands
        if function_code == 0x03:

            if register == 0x002F:

                self.working_mode = value

            elif register == 0x0030:

                self.output_enabled = (value == 0)

                print(
                    "[SIMULATOR]: Output",
                    "ON" if self.output_enabled else "OFF"
                )

            elif register == 0x0077:

                self.target_voltage = value / 1000

                print(
                    f"[SIMULATOR]: Target voltage = "
                    f"{self.target_voltage} V"
                )

            elif register == 0x0079:

                self.current_limit = int.from_bytes(
                    data[4:8],
                    byteorder="big",
                    signed=True
                ) / 1000

                print(
                    f"[SIMULATOR]: Current limit = "
                    f"{self.current_limit} A"
                )

        # READ commands
        elif function_code == 0x10:

            if register == 0x000F:

                voltage, current = self.get_dc_output()

                voltage_bytes = round(
                    voltage * 10
                ).to_bytes(2, "big")

                current_bytes = round(
                    current * 100
                ).to_bytes(2, "big", signed=True)

                response_data = voltage_bytes + current_bytes

            elif register == 0x0040:

                response_data = self.alarm_status.to_bytes(
                    4, "big"
                )

            elif register in (0x0001, 0x0002, 0x0003):

                # AC phase voltage: 230 V
                # AC phase current: simulated 2 A

                response_data = (
                    (2300).to_bytes(2, "big")
                    + (200).to_bytes(2, "big", signed=True)
                )

            elif register == 0x000A:

                # AC frequency: 50 Hz
                response_data = (50000).to_bytes(4, "big")

            elif register == 0x000B:

                # Ambient temperature: 30 degrees C
                response_data = (30000).to_bytes(4, "big")

            else:

                self.send_response(register, bytes(4), status=0xF1)
                return

        else:
            return

        self.send_response(register, response_data)

    def get_dc_output(self):

        now = time.monotonic()

        dt = min(
            0.5,
            max(0.0, now - self._last_sim_time)
        )

        self._last_sim_time = now

        # 1. Output disabled
        if not self.output_enabled:

            self.actual_voltage = 0.0
            self.actual_current = 0.0
            self.active_regulation_mode = "Standby"

            return 0.0, 0.0

        # 2. Calculate effective load resistance
        resistance = self.load_resistance

        if self.variable_load:

            elapsed = now - self._sim_start_time

            resistance *= (
                1.0 + self.load_variation *
                math.sin(
                    2.0 * math.pi *
                    self.load_freq_hz * elapsed
                )
            )

        resistance = max(0.1, resistance)

        # 3. Get commanded voltage and current limit
        v_ref = max(0.0, self.target_voltage)
        i_lim = max(0.0, self.current_limit)

        # 4. Calculate CV and CC operating points
        v_cv = v_ref
        v_cc = i_lim * resistance

        # 5. Select active regulation mode
        if v_cv <= v_cc:

            v_target = v_cv
            self.active_regulation_mode = "CV"

        else:

            v_target = v_cc
            self.active_regulation_mode = "CC"

        # 6. Simulate voltage ramp
        error = v_target - self.actual_voltage

        max_step = self.ramp_rate_v_per_s * dt

        voltage_step = max(
            -max_step,
            min(error, max_step)
        )

        self.actual_voltage += voltage_step

        # Ideal instantaneous current-limit override
        self.actual_voltage = max(
            0.0,
            min(
                self.actual_voltage,
                v_ref,
                v_cc
            )
        )

        # 7. Calculate actual current using Ohm's law
        self.actual_current = (
            self.actual_voltage / resistance
        )

        return self.actual_voltage, self.actual_current

    def send_response(self, register, response_data, status=0xF0):

        payload = (
            bytes([0x42, status])
            + register.to_bytes(2, "big")
            + response_data
        )

        msg = can.Message(
            arbitration_id=0x061F8000,
            data=payload,
            is_extended_id=True
        )

        self.bus.send(msg)

        print(
            f"[SIMULATOR TX] ID: {msg.arbitration_id:08X}"
            f" | Data: {payload.hex(' ').upper()}"
        )

    def stop(self):

        self.is_running = False

        if self.thread is not None:
            self.thread.join(timeout=1.0)

        self.bus.shutdown()

        print("[SIMULATOR]: Stopped")
