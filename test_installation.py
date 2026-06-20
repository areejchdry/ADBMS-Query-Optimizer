#!/usr/bin/env python3
"""
Test script to verify all dependencies are installed correctly
Run: python test_installation.py
"""

import sys

print("\n" + "="*60)
print("🔍 ADBMS OEL - Installation Verification")
print("="*60 + "\n")

# Check Python version
python_version = sys.version_info
print(f"🐍 Python Version: {python_version.major}.{python_version.minor}.{python_version.micro}")

if python_version.major >= 3 and python_version.minor >= 8:
    print("   ✅ Python 3.8+ detected")
else:
    print("   ❌ Python 3.8+ required")
    print("   Please upgrade Python from python.org")

print("\n📦 Checking Required Packages:\n")

packages = [
    ("pymongo", "MongoDB driver"),
    ("matplotlib", "Graphs and charts"),
    ("pandas", "Data manipulation"),
    ("numpy", "Numerical operations"),
    ("sklearn", "Machine learning (scikit-learn)"),
    ("mlxtend", "Association rule mining"),
    ("tabulate", "Formatted tables")
]

all_installed = True

for package, description in packages:
    try:
        if package == "sklearn":
            import sklearn
            version = sklearn.__version__
        elif package == "mlxtend":
            import mlxtend
            version = mlxtend.__version__
        else:
            module = __import__(package)
            version = module.__version__
        print(f"   ✅ {package:12} - {description:30} (v{version})")
    except ImportError:
        print(f"   ❌ {package:12} - {description:30} NOT INSTALLED")
        all_installed = False

print("\n" + "="*60)

if all_installed:
    print("✅ All packages installed successfully!")
    print("\n🚀 You can now run any task:")
    print("   python tasks/task1_cap.py")
    print("   python gui/main_gui.py")
else:
    print("⚠️ Missing packages detected. Install with:")
    print("   pip install -r requirements.txt")
    print("\nOr install individually:")
    print("   pip install pymongo matplotlib pandas numpy scikit-learn mlxtend tabulate")

print("="*60 + "\n")