
import time
from canbusprotocal_niuera import CanbusProtocol
from CAN_simulator import CANSimulator

simulator = CANSimulator(
    channel="test",
    interface="virtual"
)

driver = CanbusProtocol(
    channel="test",
    interface="virtual"
)

try:
    simulator.start()
    time.sleep(0.5)

    driver.load_command_database(
        "Required/NIUERA_CAN_V1_3.csv"
    )

    print("\n===== CSV METHOD =====")

    csv_result = driver.execute_command(
        "Read_DC_Volt_Curr",
        timeout=1.0
    )

    print(csv_result)

    print("\n===== HARDCODED METHOD =====")

    raw_result = driver.execute_raw_command(
        "06 18 07 80",
        "10 00 00 0F 00 00 00 00",
        timeout=1.0
    )

    print(raw_result)

    print("\n===== COMPARISON =====")

    print("CSV success:", csv_result["success"])
    print("RAW success:", raw_result["success"])

    print(
        "Same decoded data:",
        csv_result["decoded"] == raw_result["decoded"]
    )

finally:
    driver.shutdown()
    simulator.stop()
