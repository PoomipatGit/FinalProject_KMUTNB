from PowerController import PowerController

controller = PowerController()

test_cases = [
    (400, 2.67),
    (400, 4.00),
    (400, 5.00),
    (350, 5.00),
    (250, 5.00),
    (350, 5.00),
    (400, 5.00),
    (400, 4.00),
    (400, 2.67),
]

for voltage, current in test_cases:

    mode = controller.detect_regulation(
        voltage=voltage,
        current=current,
        voltage_ref=400,
        current_ref=5,
        running=True
    )

    print(
        f"V = {voltage:6.2f} V | "
        f"I = {current:5.2f} A | "
        f"Mode = {mode}"
    )