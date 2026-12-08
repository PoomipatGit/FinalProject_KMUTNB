
#!/bin/bash

set -e

echo "========================================"
echo " DC Power Supply - Dependency Installer"
echo "========================================"

echo "[1/4] Updating package lists..."
sudo apt update

echo "[2/4] Installing Python and libraries..."
sudo apt install -y \
    python3 \
    python3-pip \
    python3-venv \
    python3-tk \
    python3-pandas \
    python3-numpy \
    python3-matplotlib \
    python3-can

echo "[3/4] Installing CAN utilities..."
sudo apt install -y \
    can-utils \
    iproute2

echo "[4/4] Verifying Python libraries..."

python3 <<'PYTHON'
import sys
import importlib

libraries = [
    "tkinter",
    "pandas",
    "numpy",
    "matplotlib",
    "can"
]

failed = []

print("\nPython version:", sys.version)
print("\nChecking installed libraries:")
print("-" * 40)

for name in libraries:
    try:
        module = importlib.import_module(name)
        version = getattr(module, "__version__", "")
        print(f"[OK] {name} {version}")

    except Exception as e:
        print(f"[FAILED] {name}: {e}")
        failed.append(name)

print("-" * 40)

if failed:
    print("Missing or broken libraries:", failed)
    sys.exit(1)
else:
    print("All required libraries are installed!")

PYTHON

echo "========================================"
echo " Installation completed successfully!"
echo "========================================"
#chmod +x install_dependencies.sh
#./install_dependencies.sh