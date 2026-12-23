# XTS License Generator

A self-contained, MAC-locked, time-limited software licensing module for Python/Windows apps.
Drop this folder into any project to add offline license generation and validation.

## What it does

- **MAC-locked licenses**: a license is bound to a machine's MAC address.
- **Time-limited**: 30 or 60 day validity with exact date+time expiry.
- **Broker/customer ID binding**: license tied to a customer identifier.
- **Tamper-proof file**: `license.dat` is encrypted (SHA-256 keystream XOR) and authenticated (HMAC-SHA256). Editing it invalidates it.
- **System clock rollback detection**: moving the clock back is detected.
- **Instance limit**: restrict how many copies run at once on one machine (Windows mutex).

## Files

| File | Purpose |
|------|---------|
| `license_manager.py` | Core engine. Generation + validation. Import this in your app. |
| `admin_ui.py` | Optional GUI (customtkinter) to generate `license.dat`. |
| `__init__.py` | Makes the folder an importable package. |

## Install / Dependencies

- **Core (`license_manager.py`)**: Python standard library only. **No pip install needed.**
- **Admin GUI (`admin_ui.py`)** (optional):
  ```
  pip install customtkinter
  ```
  (`tkinter` usually ships with Python.)

Python 3.8+ recommended.

## Usage

### 1. Generate a license (admin / vendor side)

```python
from license_manager import create_customer_license

result = create_customer_license(
    broker_id="CUSTOMER123",          # customer identifier
    mac_address="18-60-24-AD-58-43",  # target machine MAC
    duration_days=30,                 # 30 or 60 only
    max_instances=1,                  # 1..50 simultaneous runs
    output_file="license.dat",        # where to save
)
print(result)  # path, purchase_date, expiry_date, etc.
```

Or run the GUI:
```
python admin_ui.py
```

To read the target machine's MAC (run on the customer's machine):
```python
from license_manager import get_current_mac, get_available_macs
print(get_current_mac())      # primary MAC
print(get_available_macs())   # all detected MACs
```

### 2. Validate a license (user / app side)

```python
from license_manager import (
    check_license,
    acquire_instance_slot,
    release_instance_slot,
)

info = check_license(expected_broker_id="CUSTOMER123")

if not info["valid"]:
    print("License error:", info["status"], "-", info["message"])
    # exit / block app
else:
    slot = acquire_instance_slot(info)      # enforce max_instances
    if not slot["acquired"]:
        print(slot["message"])               # e.g. limit reached
        # exit / block app
    else:
        try:
            ...  # run your application
        finally:
            release_instance_slot(slot["slot"])
```

`check_license()` searches for `license.dat` beside the EXE first, then in
`%LOCALAPPDATA%\XTS_License_Generator\license.dat`.

## IMPORTANT: shared secret

`_LICENSE_SECRET` in `license_manager.py` (near the top) **must be identical**
in the admin build (that generates licenses) and the user build (that validates them).
Change it to your own value and keep it private. If they differ, every license fails validation.

## WARNING: do not commit `license.dat`

A generated `license.dat` is customer- and machine-specific. **Never push it to GitHub.**
Share only this module's code; distribute `license.dat` privately to each customer.
Add `license.dat` to your `.gitignore`.

## Windows vs non-Windows

- **MAC detection**: uses Windows `getmac` first, then a cross-platform `uuid.getnode()` fallback. Works on non-Windows via the fallback.
- **Instance limit**: uses Windows named mutex. On non-Windows, the instance check is skipped (always "acquired").
- The rest (encryption, expiry, clock-tamper, broker/MAC binding) is cross-platform.
