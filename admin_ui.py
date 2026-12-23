import sys
import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path
import customtkinter as ctk

from license_manager import create_customer_license

BG = "#111827"
CARD = "#1F2937"
INPUT = "#111827"
TEXT = "#F9FAFB"
MUTED = "#9CA3AF"
BORDER = "#374151"
ACCENT = "#2563EB"
ACCENT_HOVER = "#1D4ED8"

# Works from source and from the PyInstaller onefile exe.
BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
ICON_PATH = BASE_DIR / "assets" / "XTS_License_Generator.ico"


def select_output_folder():
    folder = filedialog.askdirectory(title="Select License Output Folder")

    if folder:
        output_folder_var.set(folder)


def set_duration(days):
    duration_var.set(str(days))

    if days == 30:
        btn_30.configure(
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color="white",
            border_width=0,
        )
        btn_60.configure(
            fg_color="transparent",
            hover_color="#263244",
            text_color=MUTED,
            border_width=1,
            border_color=BORDER,
        )
        validity_info.configure(text="30-day license selected")
    else:
        btn_30.configure(
            fg_color="transparent",
            hover_color="#263244",
            text_color=MUTED,
            border_width=1,
            border_color=BORDER,
        )
        btn_60.configure(
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color="white",
            border_width=0,
        )
        validity_info.configure(text="60-day license selected")


def generate_license():
    broker_id = broker_entry.get().strip()
    mac_address = mac_entry.get().strip()
    duration = int(duration_var.get())
    max_instances = int(max_instances_var.get())
    output_folder = output_folder_var.get().strip()

    if not broker_id:
        messagebox.showerror(
            "Missing Broker ID",
            "Please enter the customer Broker ID.",
        )
        broker_entry.focus()
        return

    if not mac_address:
        messagebox.showerror(
            "Missing MAC Address",
            "Please enter the customer machine MAC address.",
        )
        mac_entry.focus()
        return

    if not output_folder:
        messagebox.showerror(
            "Missing Output Folder",
            "Please select where license.dat should be saved.",
        )
        return

    try:
        output_path = Path(output_folder) / "license.dat"

        result = create_customer_license(
            broker_id=broker_id,
            mac_address=mac_address,
            duration_days=duration,
            max_instances=max_instances,
            output_file=output_path,
        )

        messagebox.showinfo(
            "License Created Successfully",
            "license.dat has been generated successfully.\n\n"
            f"Validity: {result['duration_days']} days\n"
            f"Maximum Instances: {result['max_instances']}\n"
            f"Purchase Date: {result['purchase_date']}\n"
            f"Expiry Date: {result['expiry_date']}\n\n"
            f"Saved to:\n{result['path']}",
        )

    except Exception as exc:
        messagebox.showerror(
            "License Generation Error",
            str(exc),
        )


ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

root = ctk.CTk()
root.title("XTS License Generator")
# customtkinter sets its own icon after ~200 ms, so set ours after that.
if ICON_PATH.exists():
    root.after(250, lambda: root.iconbitmap(str(ICON_PATH)))
root.geometry("620x700")
root.minsize(520, 500)
root.resizable(True, True)

main = ctk.CTkFrame(root, fg_color=BG, corner_radius=0)
main.pack(fill="both", expand=True)

# Scrollable content area.
# This keeps the Admin UI usable on smaller laptop screens.
card = ctk.CTkScrollableFrame(
    main,
    fg_color=CARD,
    corner_radius=18,
    border_width=1,
    border_color=BORDER,
    scrollbar_button_color=BORDER,
    scrollbar_button_hover_color="#4B5563",
)
card.pack(fill="both", expand=True, padx=35, pady=35)

ctk.CTkLabel(
    card,
    text="XTS License Generator",
    font=("Segoe UI", 28, "bold"),
    text_color=TEXT,
).pack(pady=(35, 5))

ctk.CTkLabel(
    card,
    text="Create a customer license",
    font=("Segoe UI", 13),
    text_color=MUTED,
).pack(pady=(0, 28))

ctk.CTkLabel(
    card,
    text="Customer Broker ID",
    font=("Segoe UI", 14, "bold"),
    text_color=TEXT,
).pack(anchor="w", padx=45)

broker_entry = ctk.CTkEntry(
    card,
    width=450,
    height=44,
    placeholder_text="Enter Broker ID",
    fg_color=INPUT,
    border_color=BORDER,
    text_color=TEXT,
)
broker_entry.pack(pady=(7, 18))

ctk.CTkLabel(
    card,
    text="Customer MAC Address",
    font=("Segoe UI", 14, "bold"),
    text_color=TEXT,
).pack(anchor="w", padx=45)

mac_entry = ctk.CTkEntry(
    card,
    width=450,
    height=44,
    placeholder_text="Example: 18-60-24-AD-58-43",
    fg_color=INPUT,
    border_color=BORDER,
    text_color=TEXT,
)
mac_entry.pack(pady=(7, 18))

ctk.CTkLabel(
    card,
    text="License Validity",
    font=("Segoe UI", 14, "bold"),
    text_color=TEXT,
).pack(anchor="w", padx=45)

validity_frame = ctk.CTkFrame(card, fg_color="transparent")
validity_frame.pack(fill="x", padx=45, pady=(8, 5))

duration_var = tk.StringVar(value="30")

btn_30 = ctk.CTkButton(
    validity_frame,
    text="30 Days",
    width=200,
    height=45,
    corner_radius=9,
    command=lambda: set_duration(30),
)

btn_30.pack(side="left", padx=(0, 8))

btn_60 = ctk.CTkButton(
    validity_frame,
    text="60 Days",
    width=200,
    height=45,
    corner_radius=9,
    command=lambda: set_duration(60),
)

btn_60.pack(side="left", padx=(8, 0))

validity_info = ctk.CTkLabel(
    card,
    text="30-day license selected",
    font=("Segoe UI", 12),
    text_color=MUTED,
)
validity_info.pack(pady=(2, 18))

set_duration(30)

# ------------------------------------------------------------
# Maximum simultaneous instances
# ------------------------------------------------------------
ctk.CTkLabel(
    card,
    text="Maximum Simultaneous Instances",
    font=("Segoe UI", 14, "bold"),
    text_color=TEXT,
).pack(anchor="w", padx=45)

max_instances_var = tk.StringVar(value="1")

max_instances_combo = ctk.CTkComboBox(
    card,
    width=450,
    height=44,
    variable=max_instances_var,
    values=["1", "2", "3", "4", "5", "10"],
    state="readonly",
)
max_instances_combo.pack(pady=(7, 8))

ctk.CTkLabel(
    card,
    text=(
        "1 = only one User EXE at a time on this machine. "
        "Higher values allow that many simultaneous instances."
    ),
    font=("Segoe UI", 11),
    text_color=MUTED,
    wraplength=450,
    justify="left",
).pack(anchor="w", padx=45, pady=(0, 18))

ctk.CTkLabel(
    card,
    text="License Output Folder",
    font=("Segoe UI", 14, "bold"),
    text_color=TEXT,
).pack(anchor="w", padx=45)

folder_frame = ctk.CTkFrame(card, fg_color="transparent")
folder_frame.pack(fill="x", padx=45, pady=(7, 20))

output_folder_var = tk.StringVar(value=str(Path.home() / "XTS_Licenses"))

folder_entry = ctk.CTkEntry(
    folder_frame,
    textvariable=output_folder_var,
    height=42,
    fg_color=INPUT,
    border_color=BORDER,
    text_color=TEXT,
)
folder_entry.pack(side="left", fill="x", expand=True)

ctk.CTkButton(
    folder_frame,
    text="Browse",
    width=90,
    height=42,
    corner_radius=8,
    command=select_output_folder,
).pack(side="left", padx=(8, 0))

ctk.CTkButton(
    card,
    text="Generate license.dat",
    width=300,
    height=48,
    corner_radius=10,
    font=("Segoe UI", 14, "bold"),
    fg_color=ACCENT,
    hover_color=ACCENT_HOVER,
    command=generate_license,
).pack(pady=(5, 15))

ctk.CTkLabel(
    card,
    text="Broker ID and MAC are stored as SHA-256 hashes.\n"
    "The complete license data is encrypted and authenticated.",
    font=("Segoe UI", 11),
    text_color=MUTED,
    justify="center",
).pack(pady=(0, 20))

root.mainloop()
