import tkinter as tk
from tkinter import filedialog, messagebox
import os
import io
import tempfile
import shutil
import threading
from pillow_heif import register_heif_opener
register_heif_opener()


try:
    from PIL import Image
except Exception:
    raise RuntimeError("Pillow is required. Install with: pip install pillow")

import img2pdf

# Global variable to store full image paths
image_paths = []

def select_folder():
    folder_path = filedialog.askdirectory()
    if folder_path:
        folder_entry.delete(0, tk.END)
        folder_entry.insert(0, folder_path)
        list_images(folder_path, include_subfolders.get())

def list_images(folder_path, include_subfolders_flag):
    global image_paths
    image_extensions = ['.jpg', '.jpeg', '.png', '.bmp', '.gif', '.tiff', '.webp', '.heic']
    image_paths = []
    if include_subfolders_flag:
        for root, _, files in os.walk(folder_path):
            for file in files:
                if os.path.splitext(file)[1].lower() in image_extensions:
                    image_paths.append(os.path.join(root, file))
    else:
        for file in os.listdir(folder_path):
            if os.path.splitext(file)[1].lower() in image_extensions:
                image_paths.append(os.path.join(folder_path, file))

    image_paths.sort()
    image_listbox.delete(0, tk.END)
    for p in image_paths:
        if include_subfolders_flag:
            image_listbox.insert(tk.END, os.path.relpath(p, folder_path))
        else:
            image_listbox.insert(tk.END, os.path.basename(p))

    status_label.config(text=f"Found {len(image_paths)} images")

def on_subfolder_change():
    folder_path = folder_entry.get()
    if folder_path:
        list_images(folder_path, include_subfolders.get())

def select_pdf_path():
    pdf_path = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF files", "*.pdf")])
    if pdf_path:
        pdf_entry.delete(0, tk.END)
        pdf_entry.insert(0, pdf_path)

def convert_images_to_pdf():
    selected_indices = image_listbox.curselection()
    folder_path = folder_entry.get()
    pdf_path = pdf_entry.get()

    if not folder_path or not pdf_path:
        messagebox.showerror("Error", "Please select both the image folder and the output PDF path.")
        return

    if not selected_indices:
        messagebox.showerror("Error", "Please select at least one image from the list.")
        return

    selected_images = [image_paths[i] for i in selected_indices]

    # disable UI controls while converting
    convert_button.config(state=tk.DISABLED)
    status_label.config(text="Converting...")

    # run heavy work in background
    threading.Thread(target=_convert_worker, args=(selected_images, pdf_path), daemon=True).start()

def _convert_worker(selected_images, pdf_path):
    tmp_pdf = None
    try:
        # Convert images to RGB JPEG bytes in memory (handle unsupported modes/alpha)
        jpeg_bytes_list = []
        for p in selected_images:
            try:
                with Image.open(p) as im:
                    im_converted = im.convert("RGB")
                    buf = io.BytesIO()
                    # Save as JPEG into memory
                    im_converted.save(buf, format="JPEG", quality=95)
                    buf.seek(0)
                    jpeg_bytes_list.append(buf.getvalue())
            except Exception as ex_img:
                # skip or abort — here we abort with a meaningful error
                raise RuntimeError(f"Failed to read/convert image: {p}\nReason: {ex_img}")

        # Build PDF bytes (img2pdf accepts a list of JPEG byte strings)
        pdf_bytes = img2pdf.convert(jpeg_bytes_list)

        # Write to a temporary file first, then move to target (atomic-ish)
        fd, tmp_pdf = tempfile.mkstemp(suffix=".pdf")
        os.close(fd)
        with open(tmp_pdf, "wb") as f:
            f.write(pdf_bytes)
        shutil.move(tmp_pdf, pdf_path)

        # notify success on main thread
        root.after(0, lambda: messagebox.showinfo("Success", f"Conversion completed successfully!\n{len(selected_images)} images -> {pdf_path}"))
        root.after(0, lambda: status_label.config(text=f"Saved PDF: {os.path.basename(pdf_path)}"))
    except Exception as e:
        # remove temp file if exists
        if tmp_pdf and os.path.exists(tmp_pdf):
            try:
                os.remove(tmp_pdf)
            except Exception:
                pass
        root.after(0, lambda: messagebox.showerror("Error", f"Conversion failed:\n{e}"))
        root.after(0, lambda: status_label.config(text="Conversion failed"))
    finally:
        root.after(0, lambda: convert_button.config(state=tk.NORMAL))


# --- GUI setup (kept similar to yours, tweaked small bits) ---
root = tk.Tk()
root.title("Image to PDF Converter")
root.geometry("700x450")

tk.Label(root, text="Image Folder:").grid(row=0, column=0, padx=5, pady=5, sticky='w')
folder_entry = tk.Entry(root, width=60)
folder_entry.grid(row=0, column=1, padx=5, pady=5)
tk.Button(root, text="Browse", command=select_folder).grid(row=0, column=2, padx=5, pady=5)

include_subfolders = tk.BooleanVar(value=False)
tk.Checkbutton(root, text="Include subfolders", variable=include_subfolders, command=on_subfolder_change).grid(row=1, column=1, padx=5, pady=5, sticky='w')

tk.Label(root, text="Images:").grid(row=2, column=0, padx=5, pady=5, sticky='nw')
image_listbox = tk.Listbox(root, width=60, height=12, selectmode=tk.EXTENDED)
image_listbox.grid(row=2, column=1, columnspan=2, padx=5, pady=5)

scrollbar = tk.Scrollbar(root, orient="vertical")
scrollbar.grid(row=2, column=3, sticky='ns', pady=5)
image_listbox.config(yscrollcommand=scrollbar.set)
scrollbar.config(command=image_listbox.yview)

selection_frame = tk.Frame(root)
selection_frame.grid(row=3, column=1, pady=5)
tk.Button(selection_frame, text="Select All", command=lambda: image_listbox.select_set(0, tk.END)).pack(side=tk.LEFT, padx=5)
tk.Button(selection_frame, text="Clear Selection", command=lambda: image_listbox.selection_clear(0, tk.END)).pack(side=tk.LEFT, padx=5)

tk.Label(root, text="Hold Ctrl to select multiple images, or Shift to select a range", fg='blue', font=('Arial', 8)).grid(row=4, column=1, pady=2)

tk.Label(root, text="Output PDF:").grid(row=5, column=0, padx=5, pady=5, sticky='w')
pdf_entry = tk.Entry(root, width=60)
pdf_entry.grid(row=5, column=1, padx=5, pady=5)
tk.Button(root, text="Browse", command=select_pdf_path).grid(row=5, column=2, padx=5, pady=5)

convert_button = tk.Button(root, text="Convert", command=convert_images_to_pdf, bg='lightblue')
convert_button.grid(row=6, column=1, padx=5, pady=10)

status_label = tk.Label(root, text="Select a folder to begin", fg='gray')
status_label.grid(row=7, column=1, padx=5, pady=5)

tk.Label(root, text="Note: HEIC files are not supported in this version", fg='red', font=('Arial', 8)).grid(row=8, column=1, pady=2)

root.mainloop()
