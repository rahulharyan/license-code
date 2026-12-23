# XTS License Generator

A small Windows tool that creates a `license.dat` file for a customer.
The license works only on **one machine** (locked to its MAC address) and only for **30 or 60 days**.

---

## 1. For the admin: generate a license (no setup needed)

1. Open `XTS_License_Generator.exe`.
2. Fill in:
   - **Customer Broker ID**: the customer's ID, e.g. `CUSTOMER123`
   - **Customer MAC Address**: the customer machine's MAC, e.g. `18-60-24-AD-58-43`
   - **License Validity**: 30 or 60 days
   - **Maximum Simultaneous Instances**: how many copies of the app may run at once
   - **License Output Folder**: where to save `license.dat`
3. Click **Generate license.dat**.
4. Send `license.dat` to the customer **privately**.

**How to find the customer's MAC address:** on the customer's PC, open CMD and run:
```
getmac
```
Use the **Physical Address** of the active network adapter.

---

## 2. For developers: set up the project

Needs **[uv](https://docs.astral.sh/uv/)** installed. Python is installed by uv if missing.

Open CMD in the project folder and run:

```
uv sync
```
This creates the `.venv` folder and installs everything.

Run the app from source:
```
uv run python admin_ui.py
```

---

## 3. How to create the exe

From the project folder, run:
```
uv run python build_exe.py
```

The exe is created at:
```
dist\XTS_License_Generator.exe
```

- It is a **single file**: copy it to any Windows PC and run it. No Python needed.
- The app icon comes from `assets\XTS_License_Generator.ico`. To change the icon, replace that file and build again.
- `build\` and `dist\` are build output. They are not committed to git.

---

## 4. Use the license check in your own app

Copy `license_manager.py` into your app, then:

```python
from license_manager import check_license, acquire_instance_slot, release_instance_slot

info = check_license(expected_broker_id="CUSTOMER123")
if not info["valid"]:
    print("License error:", info["message"])
    raise SystemExit(1)

slot = acquire_instance_slot(info)          # enforces max instances
if not slot["acquired"]:
    print(slot["message"])
    raise SystemExit(1)

try:
    ...  # run your app
finally:
    release_instance_slot(slot["slot"])
```

The app looks for `license.dat` in this order:
1. Next to the app's exe
2. `%LOCALAPPDATA%\XTS_License_Generator\license.dat`

---

## Project files

| File | What it does |
|---|---|
| `admin_ui.py` | The app window (GUI) |
| `license_manager.py` | Creates and checks licenses. Uses only the Python standard library |
| `build_exe.py` | Builds the exe |
| `assets\XTS_License_Generator.ico` | App icon |
| `pyproject.toml` | Project and dependency list for uv |

---

## Important

- **Secret key:** `_LICENSE_SECRET` in `license_manager.py` must be the **same** in this generator and in every app that checks the license. If it differs, every license fails. Do not change it unless you rebuild everything.
- **Never commit `license.dat`** to git. Each file belongs to one customer and one machine.
- **Security:** the license file is encrypted and signed. If anyone edits it, it stops working. Moving the system clock back is also detected.
- **Windows only** for the instance limit. Other features also work on other systems.
