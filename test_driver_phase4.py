from canbusprotocal_niuera import CanbusProtocol

driver = CanbusProtocol(
    channel="test",
    interface="virtual"
)

tests = [
    ("DCV", 400, "00 06 1A 80"),
    ("DCV", 500, "00 07 A1 20"),
    ("DCV", 200, "00 03 0D 40"),
    ("DCA", 5, "00 00 13 88"),
    ("DCA", 2.5, "00 00 09 C4"),
    ("DCA", -5, "FF FF EC 78"),
    ("DCA_lim", 3, "00 00 0B B8"),
    ("DCA", 0, "00 00 00 00"),
]

try:
    print("===== ENCODING TEST =====")

    for value_type, value, expected in tests:

        actual = driver.encode_parameter(
            value_type, value
        )

        status = "PASS" if actual == expected else "FAIL"

        print(
            f"{value_type} {value}: "
            f"{actual} | {status}"
        )

    print("\n===== PAYLOAD TEST =====")

    payload = driver.fill_command_payload(
        can_data="03 00 00 77 xx xx xx xx",
        value_type="DCV",
        value=400
    )

    expected = "03 00 00 77 00 06 1A 80"

    print(payload)
    print("PASS" if payload == expected else "FAIL")

finally:
    driver.shutdown()