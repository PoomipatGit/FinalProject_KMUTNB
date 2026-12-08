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

    print("\n===== POWER OFF TEST =====")

    result = driver.power_off()
    print(result)

    assert result["success"], result["error"]

    print("\n===== POWER OFF TEST PASSED =====")

finally:
    driver.shutdown()
    simulator.stop()