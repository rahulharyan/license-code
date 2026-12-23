import base64
import hashlib
import hmac
import json
import os
import re
import subprocess
import sys
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

APP_DATA_DIR = Path(os.getenv("LOCALAPPDATA", Path.home())) / "XTS_License_Generator"
LOCAL_LICENSE_FILE = APP_DATA_DIR / "license.dat"
CLOCK_STATE_FILE = APP_DATA_DIR / "clock_state.dat"

# IMPORTANT:
# This secret must be identical in Admin EXE and User EXE.
_LICENSE_SECRET = b"RMS-Automation-License-Secret-v1-2026"


def normalize_mac(mac):
    """Convert a MAC to AA-BB-CC-DD-EE-FF format."""
    if not mac:
        raise ValueError("MAC address is required.")

    hexchars = re.sub(r"[^0-9A-Fa-f]", "", str(mac))

    if len(hexchars) != 12:
        raise ValueError("Invalid MAC address. Expected 12 hexadecimal characters.")

    return "-".join(hexchars[i : i + 2] for i in range(0, 12, 2)).upper()


def hash_mac(mac):
    """SHA-256 hash of the normalized MAC."""
    return hashlib.sha256(normalize_mac(mac).encode("utf-8")).hexdigest()


def hash_broker_id(broker_id):
    """SHA-256 hash of the Broker ID."""
    return hashlib.sha256(str(broker_id).strip().upper().encode("utf-8")).hexdigest()


# ============================================================
# LICENSE ENCRYPTION
# ============================================================


def _keystream(secret, nonce, length):
    output = bytearray()
    counter = 0

    while len(output) < length:
        block = hashlib.sha256(secret + nonce + counter.to_bytes(8, "big")).digest()
        output.extend(block)
        counter += 1

    return bytes(output[:length])


def _encrypt(data):
    """
    Encrypt license data and authenticate it using HMAC.
    Uses Python standard library only.
    """
    nonce = os.urandom(16)

    stream = _keystream(
        _LICENSE_SECRET,
        nonce,
        len(data),
    )

    ciphertext = bytes(a ^ b for a, b in zip(data, stream))

    signature = hmac.new(
        _LICENSE_SECRET,
        nonce + ciphertext,
        hashlib.sha256,
    ).digest()

    return base64.urlsafe_b64encode(nonce + signature + ciphertext)


def _decrypt(token):
    try:
        packed = base64.urlsafe_b64decode(token)

        if len(packed) < 48:
            raise ValueError("License data is too short.")

        nonce = packed[:16]
        signature = packed[16:48]
        ciphertext = packed[48:]

        expected_signature = hmac.new(
            _LICENSE_SECRET,
            nonce + ciphertext,
            hashlib.sha256,
        ).digest()

        if not hmac.compare_digest(
            signature,
            expected_signature,
        ):
            raise ValueError("License file was modified or is invalid.")

        stream = _keystream(
            _LICENSE_SECRET,
            nonce,
            len(ciphertext),
        )

        return bytes(a ^ b for a, b in zip(ciphertext, stream))

    except Exception as exc:
        raise ValueError(f"Invalid or corrupted license.dat: {exc}")


# ============================================================
# MAC DETECTION
# ============================================================


def _format_mac(value):
    value = re.sub(
        r"[^0-9A-Fa-f]",
        "",
        str(value),
    )

    if len(value) != 12:
        return None

    return "-".join(value[i : i + 2] for i in range(0, 12, 2)).upper()


def _is_valid_mac(mac):
    if not mac:
        return False

    if mac == "00-00-00-00-00-00":
        return False

    # Reject multicast MAC addresses.
    first_byte = int(mac[:2], 16)

    if first_byte & 1:
        return False

    return True


def get_available_macs():
    """
    Return all usable MAC addresses detected by Windows.

    This is useful when a computer has Wi-Fi, Ethernet,
    Bluetooth, VPN or virtual network adapters.
    """
    candidates = []

    # --------------------------------------------------------
    # Method 1: Windows getmac
    # --------------------------------------------------------
    try:
        result = subprocess.run(
            ["getmac", "/fo", "csv", "/nh"],
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=getattr(
                subprocess,
                "CREATE_NO_WINDOW",
                0,
            ),
        )

        for line in result.stdout.splitlines():
            matches = re.findall(
                r"[0-9A-Fa-f]{2}(?:[-:][0-9A-Fa-f]{2}){5}",
                line,
            )

            for match in matches:
                mac = _format_mac(match)

                if mac and _is_valid_mac(mac) and mac not in candidates:
                    candidates.append(mac)

    except Exception:
        pass

    # --------------------------------------------------------
    # Method 2: uuid fallback
    # --------------------------------------------------------
    try:
        node = uuid.getnode()

        mac = _format_mac(f"{node:012X}")

        if mac and _is_valid_mac(mac) and mac not in candidates:
            candidates.append(mac)

    except Exception:
        pass

    return candidates


def get_current_mac():
    """
    Return the MAC used for license validation.

    IMPORTANT:
    We check ALL detected MACs instead of blindly choosing
    the first network adapter. This prevents failures when
    Windows has multiple adapters.
    """
    macs = get_available_macs()

    if not macs:
        raise RuntimeError("Could not detect a usable machine MAC address.")

    return macs[0]


def get_current_machine_id():
    """Return the SHA-256 hash of the first detected MAC."""
    return hash_mac(get_current_mac())


# ============================================================
# LICENSE FILE LOCATION
# ============================================================


def _license_locations():
    """
    Check license.dat beside the EXE first.
    Then check LocalAppData.
    """
    locations = []

    try:
        if getattr(sys, "frozen", False):
            # Running as a packaged EXE:
            # license.dat is beside the EXE.
            base_dir = Path(sys.executable).resolve().parent
        else:
            # Running from source:
            # license_manager.py is inside licensing/,
            # so move one level up to the project root.
            base_dir = Path(__file__).resolve().parent.parent

        # Project/EXE folder
        locations.append(base_dir / "license.dat")

    except Exception:
        pass

    # LocalAppData fallback
    locations.append(LOCAL_LICENSE_FILE)

    unique = []

    for path in locations:
        if path not in unique:
            unique.append(path)

    return unique


def get_license_file():
    for path in _license_locations():
        if path.exists():
            return path

    return _license_locations()[0]


# ============================================================
# CREATE LICENSE
# ============================================================


def create_customer_license(
    broker_id,
    mac_address,
    duration_days,
    max_instances=1,
    output_file=None,
):
    """
    Create encrypted license.dat.

    Broker ID:
        SHA-256 hash

    MAC:
        SHA-256 hash

    Purchase date:
        encrypted

    Expiry date:
        encrypted

    Duration:
        encrypted
    """
    if not broker_id or not str(broker_id).strip():
        raise ValueError("Broker ID is required.")

    broker_id = str(broker_id).strip()

    try:
        duration_days = int(duration_days)
    except Exception:
        raise ValueError("Duration must be 30 or 60 days.")

    if duration_days not in (30, 60):
        raise ValueError("Duration must be 30 or 60 days.")

    try:
        max_instances = int(max_instances)
    except Exception:
        raise ValueError("Maximum instances must be a positive number.")

    if max_instances < 1 or max_instances > 50:
        raise ValueError("Maximum instances must be between 1 and 50.")

    normalized_mac = normalize_mac(mac_address)

    # Use the exact local date/time at the moment the license is generated.
    # A 30-day license expires exactly 30 x 24 hours later, and a 60-day
    # license expires exactly 60 x 24 hours later.
    purchase_datetime = datetime.now().replace(microsecond=0)
    expiry_datetime = purchase_datetime + timedelta(days=duration_days)

    payload = {
        "version": 2,
        "broker_id": hash_broker_id(broker_id),
        "machine_id": hash_mac(normalized_mac),
        # Keep the date fields for backward compatibility/display.
        "purchase_date": purchase_datetime.date().isoformat(),
        "expiry_date": expiry_datetime.date().isoformat(),
        # Exact time fields used for the actual expiry check.
        "purchase_datetime": purchase_datetime.isoformat(),
        "expiry_datetime": expiry_datetime.isoformat(),
        "duration_days": duration_days,
        "max_instances": max_instances,
    }

    raw = json.dumps(
        payload,
        separators=(",", ":"),
    ).encode("utf-8")

    encrypted = _encrypt(raw)

    if output_file:
        output_path = Path(output_file)
    else:
        APP_DATA_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )
        output_path = LOCAL_LICENSE_FILE

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path.write_bytes(encrypted)

    return {
        "path": str(output_path),
        "purchase_date": payload["purchase_date"],
        "expiry_date": payload["expiry_date"],
        "duration_days": duration_days,
        "max_instances": max_instances,
        "machine_mac": normalized_mac,
    }


# ============================================================
# LOAD LICENSE
# ============================================================


def _load_license(path):
    encrypted = Path(path).read_bytes()

    if not encrypted:
        raise ValueError("license.dat is empty.")

    decrypted = _decrypt(encrypted)

    try:
        return json.loads(decrypted.decode("utf-8"))
    except Exception:
        raise ValueError("License data is invalid.")


# ============================================================
# SYSTEM CLOCK TAMPER DETECTION
# ============================================================


def _read_last_seen_datetime():
    """Read the last trusted local time recorded for this installation."""
    try:
        if not CLOCK_STATE_FILE.exists():
            return None

        value = CLOCK_STATE_FILE.read_text(encoding="utf-8").strip()
        if not value:
            return None

        return datetime.fromisoformat(value)
    except Exception:
        return None


def _write_last_seen_datetime(value):
    """Persist the latest observed local time."""
    try:
        APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
        CLOCK_STATE_FILE.write_text(
            value.replace(microsecond=0).isoformat(),
            encoding="utf-8",
        )
    except Exception:
        # Failure to write the local state must not crash the application.
        pass


def _clock_tampered_message():
    return (
        "System date/time appears to have been changed.\n\n"
        "Please contact the administrator and check your license."
    )


# ============================================================
# CHECK LICENSE
# ============================================================


def check_license(expected_broker_id=None):
    """
    Validate:
      1. license.dat exists
      2. license can be decrypted
      3. Broker ID matches
      4. ANY detected machine MAC matches
      5. License has not expired
    """
    license_path = None

    for path in _license_locations():
        if path.exists():
            license_path = path
            break

    if license_path is None:
        return {
            "valid": False,
            "status": "missing",
            "expiry_date": None,
            "message": (
                "License file not found. " "Please contact your administrator."
            ),
        }

    try:
        payload = _load_license(license_path)

        required = (
            "broker_id",
            "machine_id",
            "purchase_date",
            "expiry_date",
            "duration_days",
        )

        if not all(key in payload for key in required):
            return {
                "valid": False,
                "status": "invalid",
                "expiry_date": None,
                "message": ("License file is invalid."),
            }

        # Licenses created before the instance-limit feature are treated
        # as one-instance licenses.
        try:
            max_instances = int(payload.get("max_instances", 1))
        except Exception:
            return {
                "valid": False,
                "status": "invalid",
                "expiry_date": payload.get("expiry_date"),
                "message": "License maximum instance setting is invalid.",
            }

        if max_instances < 1 or max_instances > 50:
            return {
                "valid": False,
                "status": "invalid",
                "expiry_date": payload.get("expiry_date"),
                "message": "License maximum instance setting is invalid.",
            }

        # ----------------------------------------------------
        # Broker check
        # ----------------------------------------------------
        if expected_broker_id:
            expected_hash = hash_broker_id(expected_broker_id)

            if not hmac.compare_digest(
                str(payload["broker_id"]),
                expected_hash,
            ):
                return {
                    "valid": False,
                    "status": "broker_mismatch",
                    "expiry_date": payload.get("expiry_date"),
                    "message": ("Invalid Broker ID."),
                }

        # ----------------------------------------------------
        # MAC check
        # ----------------------------------------------------
        available_macs = get_available_macs()

        if not available_macs:
            return {
                "valid": False,
                "status": "mac_not_found",
                "expiry_date": payload.get("expiry_date"),
                "message": ("Could not detect the machine MAC address."),
            }

        stored_machine_id = str(payload["machine_id"])

        matching_mac = None

        for mac in available_macs:
            if hmac.compare_digest(
                stored_machine_id,
                hash_mac(mac),
            ):
                matching_mac = mac
                break

        if matching_mac is None:
            # TEMPORARY DIAGNOSTIC MESSAGE:
            # Shows detected MACs so we can identify the
            # correct adapter during testing.
            detected = ", ".join(available_macs)

            return {
                "valid": False,
                "status": "machine_mismatch",
                "expiry_date": payload.get("expiry_date"),
                "detected_macs": available_macs,
                "message": (
                    "Machine MAC does not match the license.\n\n"
                    f"Detected MAC(s): {detected}"
                ),
            }

        # ----------------------------------------------------
        # Exact date + time check
        # ----------------------------------------------------
        # New licenses contain purchase_datetime/expiry_datetime.
        # Older licenses only contain dates, so those remain supported
        # and are treated as expiring at the end of the expiry date.
        try:
            if payload.get("purchase_datetime") and payload.get("expiry_datetime"):
                purchase_datetime = datetime.fromisoformat(
                    str(payload["purchase_datetime"])
                )
                expiry_datetime = datetime.fromisoformat(
                    str(payload["expiry_datetime"])
                )
            else:
                purchase_datetime = datetime.strptime(
                    payload["purchase_date"],
                    "%Y-%m-%d",
                )

                # Backward compatibility for old date-only licenses:
                expiry_datetime = datetime.strptime(
                    payload["expiry_date"],
                    "%Y-%m-%d",
                ).replace(
                    hour=23,
                    minute=59,
                    second=59,
                    microsecond=0,
                )
        except Exception:
            return {
                "valid": False,
                "status": "invalid",
                "expiry_date": payload.get("expiry_date"),
                "message": "License date/time information is invalid.",
            }

        now = datetime.now()

        # ----------------------------------------------------
        # System clock rollback check
        # ----------------------------------------------------
        # 1) A license cannot be used before its purchase timestamp.
        # 2) Once this application has seen a later time, moving the
        #    system clock backwards is detected on the next run.
        if now < purchase_datetime:
            return {
                "valid": False,
                "status": "clock_tampered",
                "expiry_date": payload.get("expiry_date"),
                "expiry_datetime": payload.get("expiry_datetime"),
                "message": _clock_tampered_message(),
            }

        last_seen = _read_last_seen_datetime()

        if last_seen is not None and now < last_seen:
            return {
                "valid": False,
                "status": "clock_tampered",
                "expiry_date": payload.get("expiry_date"),
                "expiry_datetime": payload.get("expiry_datetime"),
                "message": _clock_tampered_message(),
            }

        # Remove timezone information if a malformed/older license contains
        # an aware timestamp, so comparison remains local and deterministic.
        if purchase_datetime.tzinfo is not None:
            purchase_datetime = purchase_datetime.replace(tzinfo=None)
        if expiry_datetime.tzinfo is not None:
            expiry_datetime = expiry_datetime.replace(tzinfo=None)

        if expiry_datetime < purchase_datetime:
            return {
                "valid": False,
                "status": "invalid",
                "expiry_date": payload.get("expiry_date"),
                "expiry_datetime": payload.get("expiry_datetime"),
                "message": "License expiry time is invalid.",
            }

        # Record the current time before the expiry decision so that even
        # an expired run establishes the latest observed system time.
        _write_last_seen_datetime(now)

        if now >= expiry_datetime:
            return {
                "valid": False,
                "status": "expired",
                "expiry_date": payload.get("expiry_date"),
                "expiry_datetime": payload.get("expiry_datetime"),
                "message": (
                    "License Expired.\n\n"
                    f"Expiry: {expiry_datetime.strftime('%Y-%m-%d %H:%M:%S')}"
                ),
            }

        return {
            "valid": True,
            "status": "valid",
            "expiry_date": payload.get("expiry_date"),
            "expiry_datetime": payload.get("expiry_datetime"),
            "purchase_date": payload.get("purchase_date"),
            "purchase_datetime": payload.get("purchase_datetime"),
            "duration_days": payload["duration_days"],
            "max_instances": max_instances,
            "detected_mac": matching_mac,
            "instance_key": f"{payload['broker_id']}:{payload['machine_id']}",
            "message": "License valid.",
            "clock_verified": True,
        }

    except Exception as exc:
        return {
            "valid": False,
            "status": "error",
            "expiry_date": None,
            "message": (f"License validation failed: {exc}"),
        }


# ============================================================
# SINGLE INSTANCE
# ============================================================


# ============================================================
# LICENSE INSTANCE LIMIT
# ============================================================

_INSTANCE_HANDLES = {}


def _instance_mutex_base(instance_key):
    """Create a stable, safe Windows mutex-name component."""
    return hashlib.sha256(str(instance_key).encode("utf-8")).hexdigest()[:32]


def acquire_instance_slot(license_info):
    """
    Reserve one simultaneous-run slot for this license on this machine.

    max_instances=1 -> only one process can hold a slot.
    max_instances=3 -> up to three processes can hold slots at once.
    """
    if not license_info or not license_info.get("valid"):
        return {
            "acquired": False,
            "status": "invalid_license",
            "message": "A valid license is required before starting an instance.",
        }

    if os.name != "nt":
        return {"acquired": True, "status": "acquired", "slot": 1}

    try:
        import ctypes
        from ctypes import wintypes

        max_instances = int(license_info.get("max_instances", 1))
        instance_key = license_info.get("instance_key")

        if not instance_key:
            return {
                "acquired": False,
                "status": "invalid_license",
                "message": "License instance information is missing.",
            }

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        CreateMutexW = kernel32.CreateMutexW
        CreateMutexW.argtypes = [
            wintypes.LPVOID,
            wintypes.BOOL,
            wintypes.LPCWSTR,
        ]
        CreateMutexW.restype = wintypes.HANDLE

        GetLastError = kernel32.GetLastError
        GetLastError.restype = wintypes.DWORD

        ERROR_ALREADY_EXISTS = 183
        base = _instance_mutex_base(instance_key)

        for slot in range(1, max_instances + 1):
            mutex_name = f"Local\\XTS_License_Generator_{base}_{slot}"
            handle = CreateMutexW(None, False, mutex_name)

            if not handle:
                continue

            if GetLastError() == ERROR_ALREADY_EXISTS:
                kernel32.CloseHandle(handle)
                continue

            _INSTANCE_HANDLES[slot] = handle
            return {
                "acquired": True,
                "status": "acquired",
                "slot": slot,
                "max_instances": max_instances,
            }

        return {
            "acquired": False,
            "status": "limit_reached",
            "max_instances": max_instances,
            "message": (
                f"Maximum simultaneous instances reached ({max_instances}).\n\n"
                "Close another XTS License Generator window and try again."
            ),
        }

    except Exception as exc:
        return {
            "acquired": False,
            "status": "instance_check_error",
            "message": f"Could not check the instance limit: {exc}",
        }


def release_instance_slot(slot=None):
    """Release a previously reserved instance slot."""
    if slot is None:
        return

    handle = _INSTANCE_HANDLES.pop(slot, None)

    if handle and os.name == "nt":
        try:
            import ctypes

            ctypes.WinDLL("kernel32", use_last_error=True).CloseHandle(handle)
        except Exception:
            pass


def acquire_single_instance(name="XTS_License_Generator_User"):
    """Backward-compatible helper; old callers no longer block startup."""
    return True
