from canbusprotocal_niuera import CanbusProtocol

driver = CanbusProtocol(
    channel="test",
    interface="virtual"
)

tests = [
    (
        "Valid command",
        "06 18 07 80",
        "10 00 00 0F 00 00 00 00",
        True
    ),
    (
        "Invalid identifier range",
        "20 00 00 00",
        "10 00 00 0F 00 00 00 00",
        False
    ),
    (
        "Invalid identifier format",
        "ZZ 18 07 80",
        "10 00 00 0F 00 00 00 00",
        False
    ),
    (
        "Incomplete payload",
        "06 18 07 80",
        "10 00 00 0F",
        False
    ),
    (
        "Unfilled payload",
        "06 18 07 80",
        "03 00 00 77 xx xx xx xx",
        False
    )
]

try:
    for name, can_id, payload, expected in tests:
        try:
            driver.validate_raw_command(can_id, payload)
            accepted = True
        except ValueError:
            accepted = False

        status = "PASS" if accepted == expected else "FAIL"
        print(f"{name}: {status}")

finally:
    driver.shutdown()