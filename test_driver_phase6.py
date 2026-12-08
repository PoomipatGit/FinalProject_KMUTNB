from canbusprotocal_niuera import CanbusProtocol

driver = CanbusProtocol(
    channel="test",
    interface="virtual"
)

CAN_ID = "06 18 07 80"

tests = [
    (
        "Voltage update",
        "DCV",
        "03 00 00 77 00 06 1A 80",
        True
    ),
    (
        "Current limit update",
        "DCA_lim",
        "03 00 00 79 00 00 13 88",
        True
    ),
    (
        "Current update",
        "DCA",
        "03 00 00 79 00 00 0B B8",
        True
    ),
    (
        "Power OFF as voltage update",
        "DCV",
        "03 00 00 30 00 01 00 00",
        False
    ),
    (
        "READ instead of SET",
        "DCV",
        "10 00 00 77 00 00 00 00",
        False
    ),
    (
        "Wrong register",
        "DCV",
        "03 00 00 79 00 00 13 88",
        False
    ),
    (
        "Mode change",
        "DCV",
        "03 00 00 2F 00 00 00 00",
        False
    ),
    (
        "Unsupported parameter",
        "UNKNOWN",
        "03 00 00 77 00 06 1A 80",
        False
    ),
]

try:
    for name, value_type, payload, expected in tests:

        try:
            driver.validate_live_update(
                can_id=CAN_ID,
                payload=payload,
                value_type=value_type
            )

            accepted = True

        except ValueError:
            accepted = False

        status = "PASS" if accepted == expected else "FAIL"

        print(f"{name}: {status}")

finally:
    driver.shutdown()