#!/usr/bin/env python3
"""
ID Photo Background Remover v2
A lightweight Tkinter GUI application for removing backgrounds from ID photos
and saving them to a network directory.

Features:
  - Background thread processing (non-blocking UI)
  - Progress bar with percentage tracking
  - Single-image workflow optimized for ID photo use

Author: Senior Software Engineer
"""

import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from PIL import Image

# ---------------------------------------------------------------------------
# Default Configuration (edit these values for your environment)
# ---------------------------------------------------------------------------
DEFAULT_NETWORK_PATH = r"\\server\share\folder"  # <-- Set your default UNC path here

# ---------------------------------------------------------------------------
# Application Logic
# ---------------------------------------------------------------------------

class IDPhotoProcessor:
    """Handles background removal and image saving."""

    def __init__(self):
        self.input_path = None
        self.output_path = None
        self.bg_mode = "transparent"  # "transparent" or "white"

    def set_input(self, path: str):
        self.input_path = path

    def set_output_dir(self, path: str):
        self.output_path = path

    def set_bg_mode(self, mode: str):
        self.bg_mode = mode

    def process(self, progress_callback=None) -> str:
        """
        Remove background and save the processed image.

        Args:
            progress_callback: Optional callable(int_pct, str_status) for progress updates.

        Returns:
            Full path of the saved file.
        """
        if not self.input_path or not os.path.isfile(self.input_path):
            raise FileNotFoundError("Please select a valid input image.")

        if not self.output_path:
            raise ValueError("Please set a destination directory.")

        # Step 1: Validate paths (10%)
        if progress_callback:
            progress_callback(10, "Validating paths...")

        dest_dir = Path(self.output_path)
        try:
            dest_dir.mkdir(parents=True, exist_ok=True)
        except PermissionError as e:
            raise PermissionError(
                f"Cannot create or access directory:\n{dest_dir}\n\nDetails: {e}"
            ) from e
        except OSError as e:
            raise OSError(
                f"Network or OS error accessing:\n{dest_dir}\n\nDetails: {e}"
            ) from e

        if not dest_dir.exists():
            raise FileNotFoundError(
                f"Destination directory does not exist and could not be created:\n{dest_dir}"
            )

        # Step 2: Generate output filename (20%)
        if progress_callback:
            progress_callback(20, "Preparing output...")

        input_name = Path(self.input_path).stem
        suffix = "_transparent.png" if self.bg_mode == "transparent" else "_white.jpg"
        output_name = f"{input_name}{suffix}"
        output_file = dest_dir / output_name

        counter = 1
        while output_file.exists():
            output_name = f"{input_name}_{counter}{suffix}"
            output_file = dest_dir / output_name
            counter += 1

        # Step 3: Load image (35%)
        if progress_callback:
            progress_callback(35, "Loading image...")

        try:
            input_image = Image.open(self.input_path)
        except Exception as e:
            raise ValueError(f"Failed to open image:\n{e}") from e

        if input_image.mode != "RGBA":
            input_image = input_image.convert("RGBA")

        # Step 4: Remove background (60%)
        if progress_callback:
            progress_callback(60, "Removing background (AI inference)...")

        try:
            from rembg import remove
            removed = remove(input_image)
        except ImportError:
            raise ImportError(
                "The 'rembg' library is not installed.\nRun: pip install rembg"
            )
        except Exception as e:
            raise RuntimeError(f"Background removal failed:\n{e}") from e

        # Step 5: Apply background & save (90%)
        if progress_callback:
            progress_callback(90, "Saving result...")

        if self.bg_mode == "white":
            white_bg = Image.new("RGBA", removed.size, (255, 255, 255, 255))
            white_bg.paste(removed, mask=removed.split()[3])
            final_image = white_bg.convert("RGB")
            final_image.save(str(output_file), "JPEG", quality=95)
        else:
            removed.save(str(output_file), "PNG")

        # Step 6: Done (100%)
        if progress_callback:
            progress_callback(100, "Complete!")

        return str(output_file)


# ---------------------------------------------------------------------------
# GUI Application
# ---------------------------------------------------------------------------

class IDPhotoApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("ID Photo Background Remover")
        self.geometry("560x460")
        self.resizable(False, False)
        self.processor = IDPhotoProcessor()
        self._processing_thread = None

        self._build_ui()
        self._center_window()

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------
    def _build_ui(self):
        container = ttk.Frame(self, padding="20 20 20 20")
        container.pack(fill=tk.BOTH, expand=True)

        # ---- Header ----
        header = ttk.Label(
            container,
            text="ID Photo Background Remover",
            font=("Segoe UI", 16, "bold"),
            foreground="#2c3e50",
        )
        header.pack(pady=(0, 20))

        # ---- Input File Section ----
        input_frame = ttk.LabelFrame(container, text=" Source Image ", padding="10 10 10 10")
        input_frame.pack(fill=tk.X, pady=(0, 15))

        self.input_var = tk.StringVar()
        input_entry = ttk.Entry(input_frame, textvariable=self.input_var, state="readonly")
        input_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))

        browse_btn = ttk.Button(input_frame, text="Browse…", command=self._browse_input)
        browse_btn.pack(side=tk.RIGHT)

        # ---- Background Mode Section ----
        mode_frame = ttk.LabelFrame(container, text=" Output Format ", padding="10 10 10 10")
        mode_frame.pack(fill=tk.X, pady=(0, 15))

        self.bg_mode_var = tk.StringVar(value="transparent")

        rb_transparent = ttk.Radiobutton(
            mode_frame,
            text="Transparent (PNG)",
            variable=self.bg_mode_var,
            value="transparent",
        )
        rb_transparent.pack(anchor=tk.W, pady=2)

        rb_white = ttk.Radiobutton(
            mode_frame,
            text="Solid White Background (JPEG)",
            variable=self.bg_mode_var,
            value="white",
        )
        rb_white.pack(anchor=tk.W, pady=2)

        # ---- Destination Section ----
        dest_frame = ttk.LabelFrame(container, text=" Destination Directory ", padding="10 10 10 10")
        dest_frame.pack(fill=tk.X, pady=(0, 15))

        self.dest_var = tk.StringVar(value=DEFAULT_NETWORK_PATH)
        dest_entry = ttk.Entry(dest_frame, textvariable=self.dest_var)
        dest_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))

        dest_browse_btn = ttk.Button(dest_frame, text="Browse…", command=self._browse_dest)
        dest_browse_btn.pack(side=tk.RIGHT)

        # ---- Action Button ----
        self.process_btn = ttk.Button(
            container,
            text="🚀  Process & Save",
            command=self._on_process,
        )
        self.process_btn.pack(pady=(10, 5))

        # ---- Progress Bar ----
        progress_frame = ttk.Frame(container)
        progress_frame.pack(fill=tk.X, pady=(5, 0))

        self.progress_var = tk.DoubleVar(value=0)
        self.progress_bar = ttk.Progressbar(
            progress_frame,
            variable=self.progress_var,
            maximum=100,
            mode="determinate",
            length=520,
        )
        self.progress_bar.pack(fill=tk.X)

        # ---- Status Bar ----
        status_frame = ttk.Frame(container, relief=tk.SUNKEN, padding="5 5 5 5")
        status_frame.pack(fill=tk.X, side=tk.BOTTOM, pady=(15, 0))

        self.status_var = tk.StringVar(value="Ready. Select an image to begin.")
        self.status_label = ttk.Label(
            status_frame,
            textvariable=self.status_var,
            font=("Segoe UI", 9),
            foreground="#555555",
        )
        self.status_label.pack(anchor=tk.W)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _center_window(self):
        self.update_idletasks()
        width = self.winfo_width()
        height = self.winfo_height()
        x = (self.winfo_screenwidth() // 2) - (width // 2)
        y = (self.winfo_screenheight() // 2) - (height // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _browse_input(self):
        filetypes = [
            ("Image files", "*.jpg *.jpeg *.png *.JPG *.JPEG *.PNG"),
            ("JPEG", "*.jpg *.jpeg *.JPG *.JPEG"),
            ("PNG", "*.png *.PNG"),
            ("All files", "*.*"),
        ]
        path = filedialog.askopenfilename(
            title="Select ID Photo",
            filetypes=filetypes,
        )
        if path:
            self.input_var.set(path)
            self.status_var.set(f"Selected: {Path(path).name}")
            self.progress_var.set(0)

    def _browse_dest(self):
        path = filedialog.askdirectory(title="Select Destination Directory")
        if path:
            self.dest_var.set(path)
            self.status_var.set(f"Destination set to: {path}")

    def _set_busy(self, busy: bool):
        if busy:
            self.process_btn.config(state=tk.DISABLED, text="Processing…")
            self.config(cursor="wait")
        else:
            self.process_btn.config(state=tk.NORMAL, text="🚀  Process & Save")
            self.config(cursor="")
            self.progress_var.set(0)
        self.update_idletasks()

    def _update_progress(self, pct: int, msg: str):
        """Thread-safe progress update via Tkinter's after() mechanism."""
        def _do_update():
            self.progress_var.set(pct)
            self.status_var.set(f"{pct}% — {msg}")
        self.after(0, _do_update)

    def _on_process(self):
        input_path = self.input_var.get().strip()
        dest_path = self.dest_var.get().strip()
        bg_mode = self.bg_mode_var.get()

        if not input_path:
            messagebox.showerror("Missing Input", "Please select an input image.")
            return
        if not dest_path:
            messagebox.showerror("Missing Destination", "Please set a destination directory.")
            return

        self.processor.set_input(input_path)
        self.processor.set_output_dir(dest_path)
        self.processor.set_bg_mode(bg_mode)

        self._set_busy(True)
        self.progress_var.set(0)
        self.status_var.set("0% — Starting...")

        # Launch background thread
        self._processing_thread = threading.Thread(
            target=self._run_processing,
            daemon=True,
        )
        self._processing_thread.start()

    def _run_processing(self):
        """Runs in background thread; uses after() for UI updates."""
        try:
            saved_path = self.processor.process(progress_callback=self._update_progress)
            self.after(0, lambda: self._on_success(saved_path))
        except FileNotFoundError as e:
            self.after(0, lambda: self._on_error("File Not Found", str(e)))
        except PermissionError as e:
            self.after(0, lambda: self._on_error("Permission Denied", str(e)))
        except OSError as e:
            self.after(0, lambda: self._on_error("Network / OS Error", str(e)))
        except ImportError as e:
            self.after(0, lambda: self._on_error("Missing Dependency", str(e)))
        except Exception as e:
            self.after(0, lambda: self._on_error("Unexpected Error", str(e)))

    def _on_success(self, saved_path: str):
        self.status_var.set(f"100% — Saved: {Path(saved_path).name}")
        self.progress_var.set(100)
        self._set_busy(False)
        messagebox.showinfo(
            "Success",
            f"Image processed successfully!\n\nSaved to:\n{saved_path}"
        )

    def _on_error(self, title: str, message: str):
        self.status_var.set(f"Error: {title}")
        self.progress_var.set(0)
        self._set_busy(False)
        messagebox.showerror(title, message)


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

def main():
    app = IDPhotoApp()
    app.mainloop()


if __name__ == "__main__":
    main()