#!/usr/bin/env python3
"""
ID Photo Background Remover — Final Production Version (v4)
A lightweight Tkinter GUI application for removing backgrounds from ID photos
and saving them to a network directory.

Features:
  - Bundled model support: ships with u2net.onnx, no internet required
  - Background thread processing (non-blocking UI)
  - Determinate progress bar with percentage tracking
  - Alpha matting for superior edge accuracy on hair and shoulders
  - Single-image workflow optimized for ID photo use
  - Prominent action button with high-contrast styling

Deployment (Option A):
  1. Place this script in a folder.
  2. Create a "models" subfolder and place u2net.onnx inside it.
  3. Distribute the entire folder. Works offline.

Author: Senior Software Engineer
"""

import os
import sys
import threading
import shutil
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from PIL import Image

# ---------------------------------------------------------------------------
# Default Configuration (edit these values for your environment)
# ---------------------------------------------------------------------------
DEFAULT_NETWORK_PATH = r"C:\Users\MIS\Desktop\storage\bg removed"  # <-- Set your default UNC path here

# ---------------------------------------------------------------------------
# Model Bundling — works for both .py script and PyInstaller .exe
# ---------------------------------------------------------------------------
# CRITICAL: When using PyInstaller --onefile, bundled data is extracted to
# a TEMP folder (sys._MEIPASS). We must copy the model to a persistent
# location because rembg's ONNX runtime may not handle temp paths well.
# ---------------------------------------------------------------------------

def _get_bundle_dir() -> Path:
    """Get the directory where bundled resources are extracted."""
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        return Path(sys._MEIPASS)
    return Path(__file__).parent.resolve()

def _get_model_dir() -> Path:
    """
    Get the model directory.
    For .exe: copies model from bundle to a persistent local cache
    to avoid temp folder issues with rembg/onnxruntime.
    """
    bundle_dir = _get_bundle_dir()
    bundled_model = bundle_dir / "models" / "u2net.onnx"

    # If running as .exe and model is in temp bundle, copy to persistent cache
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        # Use a persistent cache in the same folder as the .exe
        exe_dir = Path(sys.executable).parent.resolve()
        cache_dir = exe_dir / "models"
        cache_model = cache_dir / "u2net.onnx"

        # Copy from bundle to cache if not already there or if bundle is newer
        if bundled_model.exists():
            if not cache_model.exists() or bundled_model.stat().st_mtime > cache_model.stat().st_mtime:
                cache_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(str(bundled_model), str(cache_model))

        return cache_dir

    # Running as .py script — use models folder next to script
    return bundle_dir / "models"

_MODEL_DIR = _get_model_dir()
_MODEL_FILE = _MODEL_DIR / "u2net.onnx"

# Point rembg to our model directory BEFORE importing rembg
os.environ["U2NET_HOME"] = str(_MODEL_DIR)

# ---------------------------------------------------------------------------
# Application Logic
# ---------------------------------------------------------------------------

class IDPhotoProcessor:
    """Handles background removal and image saving with alpha matting."""

    def __init__(self):
        self.input_path = None
        self.output_path = None
        self.bg_mode = "transparent"
        self.alpha_matting = True
        self.alpha_foreground_threshold = 240
        self.alpha_background_threshold = 10
        self.alpha_erode_size = 10

    def set_input(self, path: str):
        self.input_path = path

    def set_output_dir(self, path: str):
        self.output_path = path

    def set_bg_mode(self, mode: str):
        self.bg_mode = mode

    def set_alpha_matting(self, enabled: bool):
        self.alpha_matting = enabled

    @staticmethod
    def check_model_exists() -> bool:
        return _MODEL_FILE.exists() and _MODEL_FILE.stat().st_size > 0

    def process(self, progress_callback=None) -> str:
        if not self.input_path or not os.path.isfile(self.input_path):
            raise FileNotFoundError("Please select a valid input image.")

        if not self.output_path:
            raise ValueError("Please set a destination directory.")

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

        if progress_callback:
            progress_callback(20, "Preparing output...")

        input_name = Path(self.input_path).stem
        suffix = "_transparent.png" if self.bg_mode == "transparent" else "white.jpg"
        output_name = f"{input_name}_{suffix}"
        output_file = dest_dir / output_name

        counter = 1
        while output_file.exists():
            output_name = f"{input_name}_{counter}_{suffix}"
            output_file = dest_dir / output_name
            counter += 1

        if progress_callback:
            progress_callback(35, "Loading image...")

        try:
            input_image = Image.open(self.input_path)
        except Exception as e:
            raise ValueError(f"Failed to open image:\n{e}") from e

        if input_image.mode != "RGBA":
            input_image = input_image.convert("RGBA")

        if progress_callback:
            progress_callback(60, "Removing background (AI inference)...")

        # ------------------------------------------------------------------
        # Background removal with robust error handling
        # ------------------------------------------------------------------
        try:
            from rembg import remove

            # Verify model is accessible before calling remove()
            if not self.check_model_exists():
                raise FileNotFoundError(
                    f"AI model not found at:\n{_MODEL_FILE}\n\n"
                    f"Expected model location: {_MODEL_DIR}\n\n"
                    f"Please ensure 'u2net.onnx' is in the 'models' folder.\n"
                    f"File size should be ~176 MB.\n\n"
                    f"To download the model:\n"
                    f"1. Run: python -c \"from rembg import remove; from PIL import Image; remove(Image.new('RGB', (1,1)))\"\n"
                    f"2. Copy from: C:\\Users\\<username>\\.u2net\\u2net.onnx\n"
                    f"3. Paste into: {_MODEL_DIR}"
                )

            removed = remove(
                input_image,
                alpha_matting=self.alpha_matting,
                alpha_matting_foreground_threshold=self.alpha_foreground_threshold,
                alpha_matting_background_threshold=self.alpha_background_threshold,
                alpha_matting_erode_size=self.alpha_erode_size,
            )
        except ImportError:
            raise ImportError(
                "The 'rembg' library is not installed.\n"
                "Run: pip install rembg"
            )
        except FileNotFoundError:
            raise  # Re-raise our custom model-not-found error
        except Exception as e:
            # Check if the error is actually about the model, not the library
            err_msg = str(e).lower()
            if "model" in err_msg or "u2net" in err_msg or "download" in err_msg or "checkpoint" in err_msg:
                raise FileNotFoundError(
                    f"AI model not found or failed to load.\n\n"
                    f"Expected at: {_MODEL_FILE}\n\n"
                    f"Details: {e}\n\n"
                    f"Please ensure 'u2net.onnx' is in the 'models' folder.\n"
                    f"File size should be ~176 MB."
                ) from e
            raise RuntimeError(f"Background removal failed:\n{e}") from e

        if progress_callback:
            progress_callback(90, "Saving result...")

        if self.bg_mode == "white":
            white_bg = Image.new("RGBA", removed.size, (255, 255, 255, 255))
            white_bg.paste(removed, mask=removed.split()[3])
            final_image = white_bg.convert("RGB")
            final_image.save(str(output_file), "JPEG", quality=95)
        else:
            removed.save(str(output_file), "PNG")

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
        self.geometry("560x540")
        self.resizable(False, False)
        self.processor = IDPhotoProcessor()
        self._processing_thread = None

        self._build_ui()
        self._center_window()
        self.after(200, self._check_model_on_startup)

    def _build_ui(self):
        container = ttk.Frame(self, padding="5 5 5 5")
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

        # ---- Accuracy / Alpha Matting Section ----
        accuracy_frame = ttk.LabelFrame(
            container, text=" Edge Accuracy (Alpha Matting) ", padding="10 10 10 10"
        )
        accuracy_frame.pack(fill=tk.X, pady=(0, 15))

        self.alpha_var = tk.BooleanVar(value=True)
        alpha_cb = ttk.Checkbutton(
            accuracy_frame,
            text="Enable alpha matting (better hair & shoulder edges)",
            variable=self.alpha_var,
        )
        alpha_cb.pack(anchor=tk.W, pady=(0, 8))

        thresholds_frame = ttk.Frame(accuracy_frame)
        thresholds_frame.pack(fill=tk.X)

        ttk.Label(thresholds_frame, text="FG Threshold:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.fg_thresh_var = tk.IntVar(value=240)
        fg_scale = ttk.Scale(
            thresholds_frame, from_=0, to=255, variable=self.fg_thresh_var,
            orient=tk.HORIZONTAL, length=180,
        )
        fg_scale.grid(row=0, column=1, sticky=tk.W, padx=(0, 10))
        self.fg_label = ttk.Label(thresholds_frame, text="240", width=4)
        self.fg_label.grid(row=0, column=2, sticky=tk.W)
        self.fg_thresh_var.trace_add("write", lambda *_: self.fg_label.config(text=str(self.fg_thresh_var.get())))

        ttk.Label(thresholds_frame, text="BG Threshold:").grid(row=1, column=0, sticky=tk.W, padx=(0, 5), pady=(5, 0))
        self.bg_thresh_var = tk.IntVar(value=10)
        bg_scale = ttk.Scale(
            thresholds_frame, from_=0, to=255, variable=self.bg_thresh_var,
            orient=tk.HORIZONTAL, length=180,
        )
        bg_scale.grid(row=1, column=1, sticky=tk.W, padx=(0, 10), pady=(5, 0))
        self.bg_label = ttk.Label(thresholds_frame, text="10", width=4)
        self.bg_label.grid(row=1, column=2, sticky=tk.W, pady=(5, 0))
        self.bg_thresh_var.trace_add("write", lambda *_: self.bg_label.config(text=str(self.bg_thresh_var.get())))

        ttk.Label(thresholds_frame, text="Erode Size:").grid(row=2, column=0, sticky=tk.W, padx=(0, 5), pady=(5, 0))
        self.erode_var = tk.IntVar(value=10)
        erode_scale = ttk.Scale(
            thresholds_frame, from_=0, to=50, variable=self.erode_var,
            orient=tk.HORIZONTAL, length=180,
        )
        erode_scale.grid(row=2, column=1, sticky=tk.W, padx=(0, 10), pady=(5, 0))
        self.erode_label = ttk.Label(thresholds_frame, text="10", width=4)
        self.erode_label.grid(row=2, column=2, sticky=tk.W, pady=(5, 0))
        self.erode_var.trace_add("write", lambda *_: self.erode_label.config(text=str(self.erode_var.get())))

        # ---- Destination Section ----
        dest_frame = ttk.LabelFrame(container, text=" Destination Directory ", padding="10 10 10 10")
        dest_frame.pack(fill=tk.X, pady=(0, 15))

        self.dest_var = tk.StringVar(value=DEFAULT_NETWORK_PATH)
        dest_entry = ttk.Entry(dest_frame, textvariable=self.dest_var)
        dest_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))

        dest_browse_btn = ttk.Button(dest_frame, text="Browse…", command=self._browse_dest)
        dest_browse_btn.pack(side=tk.RIGHT)

        # ---- Action Button (Prominent) ----
        self.process_btn = tk.Button(
            container,
            text="🚀  PROCESS & SAVE",
            font=("Segoe UI", 12, "bold"),
            bg="#2563eb",
            fg="#ffffff",
            activebackground="#1d4ed8",
            activeforeground="#ffffff",
            relief=tk.RAISED,
            bd=2,
            cursor="hand2",
            padx=20,
            pady=8,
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

    def _center_window(self):
        self.update_idletasks()
        width = self.winfo_width()
        height = self.winfo_height()
        x = (self.winfo_screenwidth() // 2) - (width // 2)
        y = (self.winfo_screenheight() // 2) - (height // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _check_model_on_startup(self):
        if not self.processor.check_model_exists():
            messagebox.showwarning(
                "Model Not Found",
                f"The bundled AI model was not found at:\n\n{_MODEL_FILE}\n\n"
                f"Expected model location: {_MODEL_DIR}\n\n"
                f"Please ensure 'u2net.onnx' is in the 'models' folder.\n"
                f"File size should be ~176 MB.\n\n"
                f"To download the model:\n"
                f"1. Run: python -c \"from rembg import remove; from PIL import Image; remove(Image.new('RGB', (1,1)))\"\n"
                f"2. Copy from: C:\\Users\\<username>\\.u2net\\u2net.onnx\n"
                f"3. Paste into: {_MODEL_DIR}"
            )

    def _browse_input(self):
        filetypes = [
            ("Image files", "*.jpg *.jpeg *.png *.JPG *.JPEG *.PNG"),
            ("JPEG", "*.jpg *.jpeg *.JPG *.JPEG"),
            ("PNG", "*.png *.PNG"),
            ("All files", "*.*"),
        ]
        path = filedialog.askopenfilename(title="Select ID Photo", filetypes=filetypes)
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
            self.process_btn.config(state=tk.NORMAL, text="🚀  PROCESS & SAVE")
            self.config(cursor="")
            self.progress_var.set(0)
        self.update_idletasks()

    def _update_progress(self, pct: int, msg: str):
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
        self.processor.set_alpha_matting(self.alpha_var.get())
        self.processor.alpha_foreground_threshold = self.fg_thresh_var.get()
        self.processor.alpha_background_threshold = self.bg_thresh_var.get()
        self.processor.alpha_erode_size = self.erode_var.get()

        self._set_busy(True)
        self.progress_var.set(0)
        self.status_var.set("0% — Starting...")

        self._processing_thread = threading.Thread(target=self._run_processing, daemon=True)
        self._processing_thread.start()

    def _run_processing(self):
        try:
            saved_path = self.processor.process(progress_callback=self._update_progress)
            self.after(0, lambda sp=saved_path: self._on_success(sp))
        except FileNotFoundError as e:
            self.after(0, lambda msg=str(e): self._on_error("File Not Found", msg))
        except PermissionError as e:
            self.after(0, lambda msg=str(e): self._on_error("Permission Denied", msg))
        except OSError as e:
            self.after(0, lambda msg=str(e): self._on_error("Network / OS Error", msg))
        except ImportError as e:
            self.after(0, lambda msg=str(e): self._on_error("Missing Dependency", msg))
        except Exception as e:
            self.after(0, lambda msg=str(e): self._on_error("Unexpected Error", msg))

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


def main():
    app = IDPhotoApp()
    app.mainloop()


if __name__ == "__main__":
    main()
