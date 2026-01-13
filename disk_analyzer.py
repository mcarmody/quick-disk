import os
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import threading
from collections import defaultdict
import hashlib
from datetime import datetime
import shutil

class DiskAnalyzer:
    def __init__(self, root):
        self.root = root
        self.root.title("Disk Space Analyzer")
        self.root.geometry("1200x800")

        self.scanning = False
        self.scan_results = {}
        self.large_files = []
        self.duplicates = defaultdict(list)
        self.current_scanned_size = 0
        self.total_disk_size = 0
        self.last_clicked_file = None
        self.last_clicked_dup = None
        self.last_clicked_folder = None

        self.setup_ui()

    def setup_ui(self):
        # Top frame for controls
        control_frame = ttk.Frame(self.root, padding="10")
        control_frame.pack(fill=tk.X)

        ttk.Label(control_frame, text="Scan Path:").pack(side=tk.LEFT, padx=5)
        self.path_var = tk.StringVar(value="C:\\")
        path_entry = ttk.Entry(control_frame, textvariable=self.path_var, width=50)
        path_entry.pack(side=tk.LEFT, padx=5)

        ttk.Button(control_frame, text="Browse", command=self.browse_path).pack(side=tk.LEFT, padx=5)
        self.scan_btn = ttk.Button(control_frame, text="Scan", command=self.start_scan)
        self.scan_btn.pack(side=tk.LEFT, padx=5)
        self.stop_btn = ttk.Button(control_frame, text="Stop", command=self.stop_scan, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=5)

        # Progress bar
        self.progress = ttk.Progressbar(self.root, mode='determinate', maximum=100)
        self.progress.pack(fill=tk.X, padx=10, pady=5)

        # Status label
        self.status_var = tk.StringVar(value="Ready to scan")
        ttk.Label(self.root, textvariable=self.status_var).pack(pady=5)

        # Notebook for tabs
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # Tab 1: Directory Tree
        self.setup_directory_tab(notebook)

        # Tab 2: Large Folders
        self.setup_large_folders_tab(notebook)

        # Tab 3: Large Files
        self.setup_large_files_tab(notebook)

        # Tab 4: Duplicates
        self.setup_duplicates_tab(notebook)

        # Tab 5: Summary
        self.setup_summary_tab(notebook)

    def setup_directory_tab(self, notebook):
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="Directory Tree")

        # Controls
        control_frame = ttk.Frame(frame)
        control_frame.pack(fill=tk.X, padx=5, pady=5)

        ttk.Label(control_frame, text="Show top:").pack(side=tk.LEFT, padx=5)
        self.top_dirs_var = tk.StringVar(value="20")
        ttk.Entry(control_frame, textvariable=self.top_dirs_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Refresh", command=self.refresh_directory_tree).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Export", command=self.export_directories).pack(side=tk.LEFT, padx=5)

        # Treeview
        tree_frame = ttk.Frame(frame)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.dir_tree = ttk.Treeview(tree_frame, columns=("Size", "Files", "Percent"), show="tree headings")
        self.dir_tree.heading("#0", text="Directory")
        self.dir_tree.heading("Size", text="Size")
        self.dir_tree.heading("Files", text="Files")
        self.dir_tree.heading("Percent", text="% of Total")

        self.dir_tree.column("Size", width=120)
        self.dir_tree.column("Files", width=80)
        self.dir_tree.column("Percent", width=100)

        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.dir_tree.yview)
        self.dir_tree.configure(yscrollcommand=scrollbar.set)

        self.dir_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    def setup_large_folders_tab(self, notebook):
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="Large Folders")

        # Controls
        control_frame = ttk.Frame(frame)
        control_frame.pack(fill=tk.X, padx=5, pady=5)

        ttk.Label(control_frame, text="Min size (GB):").pack(side=tk.LEFT, padx=5)
        self.min_folder_size_var = tk.StringVar(value="1")
        ttk.Entry(control_frame, textvariable=self.min_folder_size_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Refresh", command=self.refresh_large_folders).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Select All", command=self.select_all_folders).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Deselect All", command=self.deselect_all_folders).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Export", command=self.export_large_folders).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Open Location", command=self.open_folder_location).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Delete Selected", command=self.delete_selected_folders).pack(side=tk.LEFT, padx=5)

        # Search bar
        search_frame = ttk.Frame(frame)
        search_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Label(search_frame, text="Search:").pack(side=tk.LEFT, padx=5)
        self.folders_search_var = tk.StringVar()
        self.folders_search_var.trace('w', lambda *args: self.filter_large_folders())
        ttk.Entry(search_frame, textvariable=self.folders_search_var, width=50).pack(side=tk.LEFT, padx=5)
        ttk.Label(search_frame, text="(filters by path)").pack(side=tk.LEFT, padx=5)

        # Treeview
        tree_frame = ttk.Frame(frame)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.folders_tree = ttk.Treeview(tree_frame, columns=("Check", "Path", "Size", "Files"), show="headings", selectmode='none')
        self.folders_tree.heading("Check", text="☐", command=self.toggle_all_folders)
        self.folders_tree.heading("Path", text="Folder Path")
        self.folders_tree.heading("Size", text="Size")
        self.folders_tree.heading("Files", text="Files")

        self.folders_tree.column("Check", width=30, stretch=False)
        self.folders_tree.column("Path", width=650)
        self.folders_tree.column("Size", width=120)
        self.folders_tree.column("Files", width=80)

        self.folders_tree.bind('<Button-1>', self.on_folder_tree_click)
        self.folders_tree.bind('<Button-3>', self.on_folder_tree_right_click)

        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.folders_tree.yview)
        self.folders_tree.configure(yscrollcommand=scrollbar.set)

        self.folders_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    def setup_large_files_tab(self, notebook):
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="Large Files")

        # Controls
        control_frame = ttk.Frame(frame)
        control_frame.pack(fill=tk.X, padx=5, pady=5)

        ttk.Label(control_frame, text="Min size (MB):").pack(side=tk.LEFT, padx=5)
        self.min_size_var = tk.StringVar(value="100")
        ttk.Entry(control_frame, textvariable=self.min_size_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Refresh", command=self.refresh_large_files).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Select All", command=self.select_all_files).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Deselect All", command=self.deselect_all_files).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Export", command=self.export_large_files).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Open Location", command=self.open_file_location).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Delete Selected", command=self.delete_selected_files).pack(side=tk.LEFT, padx=5)

        # Search bar
        search_frame = ttk.Frame(frame)
        search_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Label(search_frame, text="Search:").pack(side=tk.LEFT, padx=5)
        self.files_search_var = tk.StringVar()
        self.files_search_var.trace('w', lambda *args: self.filter_large_files())
        ttk.Entry(search_frame, textvariable=self.files_search_var, width=50).pack(side=tk.LEFT, padx=5)
        ttk.Label(search_frame, text="(filters by path)").pack(side=tk.LEFT, padx=5)

        # Treeview
        tree_frame = ttk.Frame(frame)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.files_tree = ttk.Treeview(tree_frame, columns=("Check", "Path", "Size", "Modified"), show="headings", selectmode='none')
        self.files_tree.heading("Check", text="☐", command=self.toggle_all_files)
        self.files_tree.heading("Path", text="File Path")
        self.files_tree.heading("Size", text="Size")
        self.files_tree.heading("Modified", text="Last Modified")

        self.files_tree.column("Check", width=30, stretch=False)
        self.files_tree.column("Path", width=600)
        self.files_tree.column("Size", width=120)
        self.files_tree.column("Modified", width=150)

        self.files_tree.bind('<Button-1>', self.on_file_tree_click)
        self.files_tree.bind('<Button-3>', self.on_file_tree_right_click)

        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.files_tree.yview)
        self.files_tree.configure(yscrollcommand=scrollbar.set)

        self.files_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    def setup_duplicates_tab(self, notebook):
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="Duplicate Files")

        # Controls
        control_frame = ttk.Frame(frame)
        control_frame.pack(fill=tk.X, padx=5, pady=5)

        ttk.Label(control_frame, text="Min size (MB):").pack(side=tk.LEFT, padx=5)
        self.dup_min_size_var = tk.StringVar(value="1")
        ttk.Entry(control_frame, textvariable=self.dup_min_size_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Find Duplicates", command=self.find_duplicates).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Select All", command=self.select_all_duplicates).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Deselect All", command=self.deselect_all_duplicates).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Export", command=self.export_duplicates).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Delete Selected", command=self.delete_selected_duplicates).pack(side=tk.LEFT, padx=5)

        # Info label
        self.dup_info_var = tk.StringVar(value="Click 'Find Duplicates' to scan for duplicate files")
        ttk.Label(frame, textvariable=self.dup_info_var).pack(pady=5)

        # Search bar
        search_frame = ttk.Frame(frame)
        search_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Label(search_frame, text="Search:").pack(side=tk.LEFT, padx=5)
        self.dup_search_var = tk.StringVar()
        self.dup_search_var.trace('w', lambda *args: self.filter_duplicates())
        ttk.Entry(search_frame, textvariable=self.dup_search_var, width=50).pack(side=tk.LEFT, padx=5)
        ttk.Label(search_frame, text="(filters by path)").pack(side=tk.LEFT, padx=5)

        # Treeview
        tree_frame = ttk.Frame(frame)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.dup_tree = ttk.Treeview(tree_frame, columns=("Check", "Size", "Count"), show="tree headings", selectmode='none')
        self.dup_tree.heading("#0", text="File / Location")
        self.dup_tree.heading("Check", text="☐")
        self.dup_tree.heading("Size", text="Size")
        self.dup_tree.heading("Count", text="Copies")

        self.dup_tree.column("Check", width=30, stretch=False)
        self.dup_tree.column("Size", width=120)
        self.dup_tree.column("Count", width=80)

        self.dup_tree.bind('<Button-1>', self.on_dup_tree_click)
        self.dup_tree.bind('<Button-3>', self.on_dup_tree_right_click)

        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.dup_tree.yview)
        self.dup_tree.configure(yscrollcommand=scrollbar.set)

        self.dup_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    def setup_summary_tab(self, notebook):
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="Summary")

        self.summary_text = tk.Text(frame, wrap=tk.WORD, font=("Consolas", 10))
        self.summary_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        scrollbar = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=self.summary_text.yview)
        self.summary_text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    def browse_path(self):
        path = filedialog.askdirectory(initialdir=self.path_var.get())
        if path:
            self.path_var.set(path)

    def start_scan(self):
        if self.scanning:
            return

        path = self.path_var.get()
        if not os.path.exists(path):
            messagebox.showerror("Error", "Path does not exist")
            return

        # Get disk size only if scanning from drive root
        try:
            # Check if this is a drive root (e.g., C:\, D:\)
            if os.path.splitdrive(path)[1] in ['\\', '/', '']:
                usage = shutil.disk_usage(path)
                self.total_disk_size = usage.used  # Use currently used space as reference
            else:
                # Scanning a subfolder - we don't know total size yet
                self.total_disk_size = 0
        except Exception:
            self.total_disk_size = 0

        self.scanning = True
        self.scan_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)

        # Use determinate mode for drive root, indeterminate for subfolders
        if self.total_disk_size > 0:
            self.progress.config(mode='determinate', maximum=100)
            self.progress['value'] = 0
        else:
            self.progress.config(mode='indeterminate')
            self.progress.start()

        # Clear previous results
        self.scan_results = {}
        self.large_files = []
        self.current_scanned_size = 0

        # Start scan in background thread
        thread = threading.Thread(target=self.scan_directory, args=(path,))
        thread.daemon = True
        thread.start()

    def stop_scan(self):
        self.scanning = False

    def update_progress(self, current_size, file_count):
        """Update progress bar and status label"""
        if self.total_disk_size > 0:
            percentage = min(100, (current_size / self.total_disk_size) * 100)
            self.root.after(0, lambda: self.progress.configure(value=percentage))

        scanned_gb = current_size / (1024**3)
        total_gb = self.total_disk_size / (1024**3)

        if self.total_disk_size > 0:
            status = f"Scanned: {scanned_gb:.2f} GB / {total_gb:.2f} GB ({(current_size / self.total_disk_size * 100):.1f}%) - {file_count:,} files"
        else:
            status = f"Scanned: {scanned_gb:.2f} GB - {file_count:,} files"

        self.root.after(0, lambda: self.status_var.set(status))

    def scan_directory(self, path):
        try:
            self.status_var.set(f"Scanning: {path}")

            dir_sizes = {}
            file_list = []
            total_size = 0
            total_files = 0

            for root, dirs, files in os.walk(path):
                if not self.scanning:
                    break

                try:
                    dir_size = 0
                    file_count = 0

                    for file in files:
                        if not self.scanning:
                            break

                        try:
                            file_path = os.path.join(root, file)
                            size = os.path.getsize(file_path)
                            modified = os.path.getmtime(file_path)

                            dir_size += size
                            file_count += 1
                            total_size += size
                            total_files += 1
                            self.current_scanned_size = total_size

                            file_list.append({
                                'path': file_path,
                                'size': size,
                                'modified': modified
                            })

                            # Update status and progress periodically
                            if total_files % 100 == 0:
                                self.update_progress(total_size, total_files)

                        except (PermissionError, FileNotFoundError, OSError):
                            continue

                    if dir_size > 0:
                        dir_sizes[root] = {
                            'size': dir_size,
                            'files': file_count
                        }

                except (PermissionError, OSError):
                    continue

            self.scan_results = {
                'dir_sizes': dir_sizes,
                'total_size': total_size,
                'total_files': total_files,
                'scan_path': path
            }
            self.large_files = sorted(file_list, key=lambda x: x['size'], reverse=True)

            self.root.after(0, self.scan_complete)

        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("Error", f"Scan failed: {str(e)}"))
            self.root.after(0, self.scan_complete)

    def scan_complete(self):
        self.scanning = False
        self.scan_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)

        # Stop progress bar appropriately
        if self.total_disk_size > 0:
            self.progress['value'] = 100
        else:
            self.progress.stop()
            self.progress['value'] = 0

        if self.scan_results:
            total_size = self.scan_results['total_size']
            total_files = self.scan_results['total_files']
            total_gb = total_size / (1024**3)
            self.status_var.set(f"Scan complete: {total_files:,} files, {total_gb:.2f} GB")

            self.refresh_directory_tree()
            self.refresh_large_folders()
            self.refresh_large_files()
            self.refresh_summary()
        else:
            self.status_var.set("Scan cancelled or no results")

    def refresh_directory_tree(self):
        self.dir_tree.delete(*self.dir_tree.get_children())

        if not self.scan_results:
            return

        try:
            top_n = int(self.top_dirs_var.get())
        except ValueError:
            top_n = 20

        dir_sizes = self.scan_results['dir_sizes']
        total_size = self.scan_results['total_size']

        # Sort by size
        sorted_dirs = sorted(dir_sizes.items(), key=lambda x: x[1]['size'], reverse=True)[:top_n]

        for dir_path, info in sorted_dirs:
            size = info['size']
            files = info['files']
            percent = (size / total_size * 100) if total_size > 0 else 0

            self.dir_tree.insert("", tk.END, text=dir_path, values=(
                self.format_size(size),
                f"{files:,}",
                f"{percent:.2f}%"
            ))

    def refresh_large_folders(self):
        self.filter_large_folders()

    def filter_large_folders(self):
        self.folders_tree.delete(*self.folders_tree.get_children())

        if not self.scan_results:
            return

        try:
            min_size_gb = float(self.min_folder_size_var.get())
            min_size_bytes = min_size_gb * 1024 * 1024 * 1024
        except ValueError:
            min_size_bytes = 1024 * 1024 * 1024

        search_term = self.folders_search_var.get().lower() if hasattr(self, 'folders_search_var') else ""

        dir_sizes = self.scan_results['dir_sizes']
        sorted_dirs = sorted(dir_sizes.items(), key=lambda x: x[1]['size'], reverse=True)

        for dir_path, info in sorted_dirs:
            if info['size'] >= min_size_bytes:
                # Apply search filter
                if search_term and search_term not in dir_path.lower():
                    continue

                self.folders_tree.insert("", tk.END, values=(
                    "☐",
                    dir_path,
                    self.format_size(info['size']),
                    f"{info['files']:,}"
                ), tags=('unchecked',))

    def on_folder_tree_click(self, event):
        """Handle clicks on the folders tree with Shift/Ctrl support"""
        region = self.folders_tree.identify_region(event.x, event.y)
        if region == "heading":
            return

        item = self.folders_tree.identify_row(event.y)
        if not item:
            return

        # Check if Shift or Ctrl/Cmd is pressed
        shift = event.state & 0x0001
        ctrl = event.state & 0x0004

        if shift and self.last_clicked_folder:
            self.select_folder_range(self.last_clicked_folder, item)
        elif ctrl:
            self.toggle_folder_checkbox(item)
        else:
            self.toggle_folder_checkbox(item)

        self.last_clicked_folder = item
        return "break"

    def toggle_folder_checkbox(self, item):
        """Toggle a single folder checkbox"""
        values = list(self.folders_tree.item(item, 'values'))
        if values[0] == "☐":
            values[0] = "☑"
            self.folders_tree.item(item, values=values, tags=('checked',))
        else:
            values[0] = "☐"
            self.folders_tree.item(item, values=values, tags=('unchecked',))

    def select_all_folders(self):
        """Check all visible folders"""
        for item in self.folders_tree.get_children():
            values = list(self.folders_tree.item(item, 'values'))
            values[0] = "☑"
            self.folders_tree.item(item, values=values, tags=('checked',))

    def deselect_all_folders(self):
        """Uncheck all folders"""
        for item in self.folders_tree.get_children():
            values = list(self.folders_tree.item(item, 'values'))
            values[0] = "☐"
            self.folders_tree.item(item, values=values, tags=('unchecked',))

    def toggle_all_folders(self):
        """Toggle all folders - called when clicking header checkbox"""
        children = self.folders_tree.get_children()
        if not children:
            return

        any_unchecked = any(self.folders_tree.item(item, 'values')[0] == "☐" for item in children)

        if any_unchecked:
            self.select_all_folders()
        else:
            self.deselect_all_folders()

    def select_folder_range(self, start_item, end_item):
        """Select all folders between start and end items"""
        children = self.folders_tree.get_children()
        try:
            start_idx = children.index(start_item)
            end_idx = children.index(end_item)
        except ValueError:
            return

        if start_idx > end_idx:
            start_idx, end_idx = end_idx, start_idx

        for i in range(start_idx, end_idx + 1):
            item = children[i]
            values = list(self.folders_tree.item(item, 'values'))
            values[0] = "☑"
            self.folders_tree.item(item, values=values, tags=('checked',))

    def on_folder_tree_right_click(self, event):
        """Handle right-click on folders tree"""
        item = self.folders_tree.identify_row(event.y)
        if not item:
            return

        values = self.folders_tree.item(item, 'values')
        folder_path = values[1]

        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="Open in Explorer", command=lambda: self.open_single_folder_location(folder_path))
        menu.add_command(label="Delete Folder", command=lambda: self.delete_single_folder(folder_path))
        menu.add_separator()
        menu.add_command(label="Cancel")

        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def open_folder_location(self):
        """Open first checked folder"""
        for item in self.folders_tree.get_children():
            values = self.folders_tree.item(item, 'values')
            if values[0] == "☑":
                folder_path = values[1]
                try:
                    os.startfile(folder_path)
                    return
                except Exception as e:
                    messagebox.showerror("Error", f"Could not open location: {str(e)}")
                    return

        messagebox.showwarning("Warning", "Please check a folder first")

    def open_single_folder_location(self, folder_path):
        """Open a specific folder"""
        try:
            os.startfile(folder_path)
        except Exception as e:
            messagebox.showerror("Error", f"Could not open location: {str(e)}")

    def delete_selected_folders(self):
        """Delete all checked folders"""
        folders_to_delete = []
        for item in self.folders_tree.get_children():
            values = self.folders_tree.item(item, 'values')
            if values[0] == "☑":
                folder_path = values[1]
                folders_to_delete.append(folder_path)

        if not folders_to_delete:
            messagebox.showwarning("Warning", "Please check one or more folders to delete")
            return

        if len(folders_to_delete) == 1:
            confirm_msg = f"Are you sure you want to PERMANENTLY DELETE this folder and ALL its contents?\n\n{folders_to_delete[0]}\n\nThis will delete ALL files and subfolders recursively!\n\nThis cannot be undone!"
        else:
            confirm_msg = f"Are you sure you want to PERMANENTLY DELETE {len(folders_to_delete)} folders and ALL their contents?\n\nThis will delete ALL files and subfolders recursively!\n\nThis cannot be undone!"

        if not messagebox.askyesno("Confirm Delete Folders", confirm_msg, icon='warning'):
            return

        deleted = 0
        failed = []
        for folder_path in folders_to_delete:
            try:
                shutil.rmtree(folder_path)
                deleted += 1
            except Exception as e:
                failed.append((folder_path, str(e)))

        if deleted > 0:
            msg = f"Successfully deleted {deleted} folder(s)"
            if failed:
                msg += f"\n\nFailed to delete {len(failed)} folder(s):\n"
                msg += "\n".join([f"{os.path.basename(f)}: {e}" for f, e in failed[:5]])
                if len(failed) > 5:
                    msg += f"\n...and {len(failed) - 5} more"
                messagebox.showwarning("Partial Success", msg)
            else:
                messagebox.showinfo("Success", msg)

            # Trigger a rescan since we can't easily update the dir_sizes
            messagebox.showinfo("Rescan Required", "Please rescan to update the folder list")
        else:
            messagebox.showerror("Error", "Failed to delete any folders")

    def delete_single_folder(self, folder_path):
        """Delete a single folder"""
        confirm_msg = f"Are you sure you want to PERMANENTLY DELETE this folder and ALL its contents?\n\n{folder_path}\n\nThis will delete ALL files and subfolders recursively!\n\nThis cannot be undone!"
        if not messagebox.askyesno("Confirm Delete Folder", confirm_msg, icon='warning'):
            return

        try:
            shutil.rmtree(folder_path)
            messagebox.showinfo("Success", "Folder deleted successfully. Please rescan to update the list.")
            self.refresh_large_folders()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to delete folder: {str(e)}")

    def export_large_folders(self):
        """Export large folders to CSV"""
        if not self.scan_results:
            messagebox.showwarning("Warning", "No scan results to export")
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )

        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write("Folder Path,Size (Bytes),Size,Files\n")

                    dir_sizes = self.scan_results['dir_sizes']
                    sorted_dirs = sorted(dir_sizes.items(), key=lambda x: x[1]['size'], reverse=True)

                    for dir_path, info in sorted_dirs:
                        f.write(f'"{dir_path}",{info["size"]},{self.format_size(info["size"])},{info["files"]}\n')

                messagebox.showinfo("Success", f"Exported to {file_path}")
            except Exception as e:
                messagebox.showerror("Error", f"Export failed: {str(e)}")

    def refresh_large_files(self):
        self.filter_large_files()

    def filter_large_files(self):
        self.files_tree.delete(*self.files_tree.get_children())

        if not self.large_files:
            return

        try:
            min_size_mb = float(self.min_size_var.get())
            min_size_bytes = min_size_mb * 1024 * 1024
        except ValueError:
            min_size_bytes = 100 * 1024 * 1024

        search_term = self.files_search_var.get().lower() if hasattr(self, 'files_search_var') else ""

        for file_info in self.large_files:
            if file_info['size'] >= min_size_bytes:
                # Apply search filter
                if search_term and search_term not in file_info['path'].lower():
                    continue

                modified = datetime.fromtimestamp(file_info['modified']).strftime('%Y-%m-%d %H:%M:%S')

                self.files_tree.insert("", tk.END, values=(
                    "☐",
                    file_info['path'],
                    self.format_size(file_info['size']),
                    modified
                ), tags=('unchecked',))

    def refresh_summary(self):
        self.summary_text.delete(1.0, tk.END)

        if not self.scan_results:
            self.summary_text.insert(tk.END, "No scan results available")
            return

        total_size = self.scan_results['total_size']
        total_files = self.scan_results['total_files']
        scan_path = self.scan_results['scan_path']
        dir_sizes = self.scan_results['dir_sizes']

        summary = f"""Disk Analysis Summary
{'='*60}

Scan Path: {scan_path}
Total Size: {self.format_size(total_size)}
Total Files: {total_files:,}
Total Directories: {len(dir_sizes):,}

Top 10 Largest Directories:
{'-'*60}
"""

        sorted_dirs = sorted(dir_sizes.items(), key=lambda x: x[1]['size'], reverse=True)[:10]
        for i, (dir_path, info) in enumerate(sorted_dirs, 1):
            size = info['size']
            files = info['files']
            percent = (size / total_size * 100) if total_size > 0 else 0
            summary += f"{i}. {dir_path}\n"
            summary += f"   Size: {self.format_size(size)} ({percent:.2f}%) | Files: {files:,}\n\n"

        if self.large_files:
            summary += f"\nTop 10 Largest Files:\n{'-'*60}\n"
            for i, file_info in enumerate(self.large_files[:10], 1):
                summary += f"{i}. {file_info['path']}\n"
                summary += f"   Size: {self.format_size(file_info['size'])}\n\n"

        # File type analysis
        extensions = defaultdict(lambda: {'count': 0, 'size': 0})
        for file_info in self.large_files:
            ext = Path(file_info['path']).suffix.lower() or '(no extension)'
            extensions[ext]['count'] += 1
            extensions[ext]['size'] += file_info['size']

        summary += f"\nTop File Types by Size:\n{'-'*60}\n"
        sorted_exts = sorted(extensions.items(), key=lambda x: x[1]['size'], reverse=True)[:15]
        for ext, info in sorted_exts:
            summary += f"{ext}: {self.format_size(info['size'])} ({info['count']:,} files)\n"

        self.summary_text.insert(tk.END, summary)

    def find_duplicates(self):
        if not self.large_files:
            messagebox.showwarning("Warning", "Please scan a directory first")
            return

        self.dup_tree.delete(*self.dup_tree.get_children())
        self.duplicates.clear()

        try:
            min_size_mb = float(self.dup_min_size_var.get())
            min_size_bytes = min_size_mb * 1024 * 1024
        except ValueError:
            min_size_bytes = 1024 * 1024

        self.dup_info_var.set("Analyzing files for duplicates...")
        # Progress bar stays at current value during duplicate scan

        def scan():
            try:
                # Group by size first (fast)
                size_groups = defaultdict(list)
                for file_info in self.large_files:
                    if file_info['size'] >= min_size_bytes:
                        size_groups[file_info['size']].append(file_info['path'])

                # Only hash files with matching sizes
                hash_dict = defaultdict(list)
                total = sum(len(files) for files in size_groups.values() if len(files) > 1)
                processed = 0

                for size, files in size_groups.items():
                    if len(files) > 1:
                        for file_path in files:
                            try:
                                file_hash = self.hash_file(file_path)
                                hash_dict[file_hash].append({
                                    'path': file_path,
                                    'size': size
                                })
                                processed += 1
                                if processed % 10 == 0:
                                    self.dup_info_var.set(f"Hashing files: {processed}/{total}")
                            except (PermissionError, FileNotFoundError, OSError):
                                continue

                # Filter to only duplicates
                self.duplicates = {h: files for h, files in hash_dict.items() if len(files) > 1}

                self.root.after(0, self.display_duplicates)

            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("Error", f"Duplicate scan failed: {str(e)}"))

        thread = threading.Thread(target=scan)
        thread.daemon = True
        thread.start()

    def display_duplicates(self):
        self.filter_duplicates()

    def filter_duplicates(self):
        self.dup_tree.delete(*self.dup_tree.get_children())

        if not self.duplicates:
            self.dup_info_var.set("No duplicates found")
            return

        search_term = self.dup_search_var.get().lower() if hasattr(self, 'dup_search_var') else ""

        total_wasted = sum((len(files) - 1) * files[0]['size'] for files in self.duplicates.values())
        self.dup_info_var.set(f"Found {len(self.duplicates)} sets of duplicates, wasting {self.format_size(total_wasted)}")

        for file_hash, files in sorted(self.duplicates.items(), key=lambda x: x[1][0]['size'], reverse=True):
            size = files[0]['size']
            wasted = (len(files) - 1) * size

            # Filter files by search term
            if search_term:
                matching_files = [f for f in files if search_term in f['path'].lower()]
                if not matching_files:
                    continue
                files = matching_files

            parent = self.dup_tree.insert("", tk.END, text=f"Duplicate set ({len(files)} copies)",
                                         values=("", self.format_size(size), f"{len(files)} (waste: {self.format_size(wasted)})"))

            for file_info in files:
                self.dup_tree.insert(parent, tk.END, text=file_info['path'],
                                   values=("☐", "", ""), tags=('unchecked',))

    def hash_file(self, file_path, block_size=65536):
        hasher = hashlib.md5()
        with open(file_path, 'rb') as f:
            for block in iter(lambda: f.read(block_size), b''):
                hasher.update(block)
        return hasher.hexdigest()

    def on_file_tree_click(self, event):
        """Handle clicks on the files tree with Shift/Ctrl support"""
        region = self.files_tree.identify_region(event.x, event.y)
        if region == "heading":
            return  # Let header clicks work normally

        item = self.files_tree.identify_row(event.y)
        if not item:
            return

        # Check if Shift or Ctrl/Cmd is pressed
        shift = event.state & 0x0001
        ctrl = event.state & 0x0004

        if shift and self.last_clicked_file:
            # Range select from last clicked to current
            self.select_file_range(self.last_clicked_file, item)
        elif ctrl:
            # Toggle single item
            self.toggle_file_checkbox(item)
        else:
            # Normal click - toggle single item
            self.toggle_file_checkbox(item)

        self.last_clicked_file = item
        return "break"

    def toggle_file_checkbox(self, item):
        """Toggle a single file checkbox"""
        values = list(self.files_tree.item(item, 'values'))
        if values[0] == "☐":
            values[0] = "☑"
            self.files_tree.item(item, values=values, tags=('checked',))
        else:
            values[0] = "☐"
            self.files_tree.item(item, values=values, tags=('unchecked',))

    def select_all_files(self):
        """Check all visible files"""
        for item in self.files_tree.get_children():
            values = list(self.files_tree.item(item, 'values'))
            values[0] = "☑"
            self.files_tree.item(item, values=values, tags=('checked',))

    def deselect_all_files(self):
        """Uncheck all files"""
        for item in self.files_tree.get_children():
            values = list(self.files_tree.item(item, 'values'))
            values[0] = "☐"
            self.files_tree.item(item, values=values, tags=('unchecked',))

    def toggle_all_files(self):
        """Toggle all files - called when clicking header checkbox"""
        children = self.files_tree.get_children()
        if not children:
            return

        # Check if any are unchecked
        any_unchecked = any(self.files_tree.item(item, 'values')[0] == "☐" for item in children)

        if any_unchecked:
            self.select_all_files()
        else:
            self.deselect_all_files()

    def select_file_range(self, start_item, end_item):
        """Select all files between start and end items"""
        children = self.files_tree.get_children()
        try:
            start_idx = children.index(start_item)
            end_idx = children.index(end_item)
        except ValueError:
            return

        # Ensure start is before end
        if start_idx > end_idx:
            start_idx, end_idx = end_idx, start_idx

        # Check all items in range
        for i in range(start_idx, end_idx + 1):
            item = children[i]
            values = list(self.files_tree.item(item, 'values'))
            values[0] = "☑"
            self.files_tree.item(item, values=values, tags=('checked',))

    def on_file_tree_right_click(self, event):
        """Handle right-click on files tree"""
        item = self.files_tree.identify_row(event.y)
        if not item:
            return

        # Get the file path
        values = self.files_tree.item(item, 'values')
        file_path = values[1]

        # Create context menu
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="Open in Explorer", command=lambda: self.open_single_file_location(file_path))
        menu.add_command(label="Delete", command=lambda: self.delete_single_file(file_path))
        menu.add_separator()
        menu.add_command(label="Cancel")

        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def open_single_file_location(self, file_path):
        """Open the folder containing a specific file"""
        try:
            os.startfile(os.path.dirname(file_path))
        except Exception as e:
            messagebox.showerror("Error", f"Could not open location: {str(e)}")

    def delete_single_file(self, file_path):
        """Delete a single file"""
        confirm_msg = f"Are you sure you want to delete this file?\n\n{file_path}\n\nThis cannot be undone!"
        if not messagebox.askyesno("Confirm Delete", confirm_msg, icon='warning'):
            return

        try:
            os.remove(file_path)
            # Remove from large_files list
            self.large_files = [f for f in self.large_files if f['path'] != file_path]
            messagebox.showinfo("Success", "File deleted successfully")
            self.refresh_large_files()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to delete file: {str(e)}")

    def on_dup_tree_click(self, event):
        """Handle clicks on the duplicates tree with Shift/Ctrl support"""
        region = self.dup_tree.identify_region(event.x, event.y)
        if region == "heading":
            return  # Let header clicks work normally

        item = self.dup_tree.identify_row(event.y)
        if not item:
            return

        # Only process clicks on file items (not parent groups)
        if not self.dup_tree.parent(item):
            return  # This is a parent group, ignore

        # Check if Shift or Ctrl/Cmd is pressed
        shift = event.state & 0x0001
        ctrl = event.state & 0x0004

        if shift and self.last_clicked_dup:
            # Range select from last clicked to current
            self.select_dup_range(self.last_clicked_dup, item)
        elif ctrl:
            # Toggle single item
            self.toggle_dup_checkbox(item)
        else:
            # Normal click - toggle single item
            self.toggle_dup_checkbox(item)

        self.last_clicked_dup = item
        return "break"

    def toggle_dup_checkbox(self, item):
        """Toggle a single duplicate file checkbox"""
        values = list(self.dup_tree.item(item, 'values'))
        if values[0] == "☐":
            values[0] = "☑"
            self.dup_tree.item(item, values=values, tags=('checked',))
        else:
            values[0] = "☐"
            self.dup_tree.item(item, values=values, tags=('unchecked',))

    def select_all_duplicates(self):
        """Check all visible duplicate files"""
        for parent in self.dup_tree.get_children():
            for item in self.dup_tree.get_children(parent):
                values = list(self.dup_tree.item(item, 'values'))
                values[0] = "☑"
                self.dup_tree.item(item, values=values, tags=('checked',))

    def deselect_all_duplicates(self):
        """Uncheck all duplicate files"""
        for parent in self.dup_tree.get_children():
            for item in self.dup_tree.get_children(parent):
                values = list(self.dup_tree.item(item, 'values'))
                values[0] = "☐"
                self.dup_tree.item(item, values=values, tags=('unchecked',))

    def select_dup_range(self, start_item, end_item):
        """Select all duplicate files between start and end items"""
        # Get all file items (not parents) in a flat list
        all_items = []
        for parent in self.dup_tree.get_children():
            for item in self.dup_tree.get_children(parent):
                all_items.append(item)

        try:
            start_idx = all_items.index(start_item)
            end_idx = all_items.index(end_item)
        except ValueError:
            return

        # Ensure start is before end
        if start_idx > end_idx:
            start_idx, end_idx = end_idx, start_idx

        # Check all items in range
        for i in range(start_idx, end_idx + 1):
            item = all_items[i]
            values = list(self.dup_tree.item(item, 'values'))
            values[0] = "☑"
            self.dup_tree.item(item, values=values, tags=('checked',))

    def on_dup_tree_right_click(self, event):
        """Handle right-click on duplicates tree"""
        item = self.dup_tree.identify_row(event.y)
        if not item:
            return

        # Only show menu for file items (not parent groups)
        if not self.dup_tree.parent(item):
            return

        # Get the file path
        file_path = self.dup_tree.item(item, 'text')

        # Create context menu
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="Open in Explorer", command=lambda: self.open_single_file_location(file_path))
        menu.add_command(label="Delete", command=lambda: self.delete_single_duplicate(file_path))
        menu.add_separator()
        menu.add_command(label="Cancel")

        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def delete_single_duplicate(self, file_path):
        """Delete a single duplicate file"""
        confirm_msg = f"Are you sure you want to delete this duplicate file?\n\n{file_path}\n\nThis cannot be undone!"
        if not messagebox.askyesno("Confirm Delete", confirm_msg, icon='warning'):
            return

        try:
            os.remove(file_path)
            # Remove from large_files list
            self.large_files = [f for f in self.large_files if f['path'] != file_path]
            messagebox.showinfo("Success", "File deleted successfully")
            self.find_duplicates()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to delete file: {str(e)}")

    def open_file_location(self):
        # Find first checked file
        for item in self.files_tree.get_children():
            values = self.files_tree.item(item, 'values')
            if values[0] == "☑":
                file_path = values[1]
                try:
                    os.startfile(os.path.dirname(file_path))
                    return
                except Exception as e:
                    messagebox.showerror("Error", f"Could not open location: {str(e)}")
                    return

        messagebox.showwarning("Warning", "Please check a file first")

    def export_directories(self):
        if not self.scan_results:
            messagebox.showwarning("Warning", "No scan results to export")
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )

        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write("Directory,Size (Bytes),Size,Files,Percent\n")

                    dir_sizes = self.scan_results['dir_sizes']
                    total_size = self.scan_results['total_size']

                    for dir_path, info in sorted(dir_sizes.items(), key=lambda x: x[1]['size'], reverse=True):
                        size = info['size']
                        files = info['files']
                        percent = (size / total_size * 100) if total_size > 0 else 0

                        f.write(f'"{dir_path}",{size},{self.format_size(size)},{files},{percent:.2f}\n')

                messagebox.showinfo("Success", f"Exported to {file_path}")
            except Exception as e:
                messagebox.showerror("Error", f"Export failed: {str(e)}")

    def export_large_files(self):
        if not self.large_files:
            messagebox.showwarning("Warning", "No files to export")
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )

        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write("File Path,Size (Bytes),Size,Last Modified\n")

                    for file_info in self.large_files:
                        modified = datetime.fromtimestamp(file_info['modified']).strftime('%Y-%m-%d %H:%M:%S')
                        f.write(f'"{file_info["path"]}",{file_info["size"]},{self.format_size(file_info["size"])},{modified}\n')

                messagebox.showinfo("Success", f"Exported to {file_path}")
            except Exception as e:
                messagebox.showerror("Error", f"Export failed: {str(e)}")

    def export_duplicates(self):
        if not self.duplicates:
            messagebox.showwarning("Warning", "No duplicates to export")
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )

        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write("Hash,File Path,Size (Bytes),Size\n")

                    for file_hash, files in sorted(self.duplicates.items(), key=lambda x: x[1][0]['size'], reverse=True):
                        for file_info in files:
                            f.write(f'{file_hash},"{file_info["path"]}",{file_info["size"]},{self.format_size(file_info["size"])}\n')

                messagebox.showinfo("Success", f"Exported to {file_path}")
            except Exception as e:
                messagebox.showerror("Error", f"Export failed: {str(e)}")

    def delete_selected_files(self):
        # Get all checked file paths
        files_to_delete = []
        for item in self.files_tree.get_children():
            values = self.files_tree.item(item, 'values')
            if values[0] == "☑":
                file_path = values[1]
                files_to_delete.append(file_path)

        if not files_to_delete:
            messagebox.showwarning("Warning", "Please check one or more files to delete")
            return

        # Confirm deletion
        if len(files_to_delete) == 1:
            confirm_msg = f"Are you sure you want to delete this file?\n\n{files_to_delete[0]}\n\nThis cannot be undone!"
        else:
            confirm_msg = f"Are you sure you want to delete {len(files_to_delete)} files?\n\nThis cannot be undone!"

        if not messagebox.askyesno("Confirm Delete", confirm_msg, icon='warning'):
            return

        # Delete files
        deleted = 0
        failed = []
        for file_path in files_to_delete:
            try:
                os.remove(file_path)
                deleted += 1
                # Remove from large_files list
                self.large_files = [f for f in self.large_files if f['path'] != file_path]
            except Exception as e:
                failed.append((file_path, str(e)))

        # Show results
        if deleted > 0:
            msg = f"Successfully deleted {deleted} file(s)"
            if failed:
                msg += f"\n\nFailed to delete {len(failed)} file(s):\n"
                msg += "\n".join([f"{os.path.basename(f)}: {e}" for f, e in failed[:5]])
                if len(failed) > 5:
                    msg += f"\n...and {len(failed) - 5} more"
                messagebox.showwarning("Partial Success", msg)
            else:
                messagebox.showinfo("Success", msg)

            # Refresh the view
            self.refresh_large_files()
        else:
            messagebox.showerror("Error", "Failed to delete any files")

    def delete_selected_duplicates(self):
        # Get all checked file paths
        files_to_delete = []
        for parent in self.dup_tree.get_children():
            for item in self.dup_tree.get_children(parent):
                values = self.dup_tree.item(item, 'values')
                if values[0] == "☑":
                    file_path = self.dup_tree.item(item, 'text')
                    files_to_delete.append(file_path)

        if not files_to_delete:
            messagebox.showwarning("Warning", "Please check one or more duplicate files to delete")
            return

        # Confirm deletion
        if len(files_to_delete) == 1:
            confirm_msg = f"Are you sure you want to delete this duplicate file?\n\n{files_to_delete[0]}\n\nThis cannot be undone!"
        else:
            confirm_msg = f"Are you sure you want to delete {len(files_to_delete)} duplicate files?\n\nThis cannot be undone!"

        if not messagebox.askyesno("Confirm Delete", confirm_msg, icon='warning'):
            return

        # Delete files
        deleted = 0
        failed = []
        for file_path in files_to_delete:
            try:
                os.remove(file_path)
                deleted += 1
                # Remove from large_files list
                self.large_files = [f for f in self.large_files if f['path'] != file_path]
            except Exception as e:
                failed.append((file_path, str(e)))

        # Show results
        if deleted > 0:
            msg = f"Successfully deleted {deleted} file(s)"
            if failed:
                msg += f"\n\nFailed to delete {len(failed)} file(s):\n"
                msg += "\n".join([f"{os.path.basename(f)}: {e}" for f, e in failed[:5]])
                if len(failed) > 5:
                    msg += f"\n...and {len(failed) - 5} more"
                messagebox.showwarning("Partial Success", msg)
            else:
                messagebox.showinfo("Success", msg)

            # Refresh duplicate list
            self.find_duplicates()
        else:
            messagebox.showerror("Error", "Failed to delete any files")

    @staticmethod
    def format_size(bytes):
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if bytes < 1024.0:
                return f"{bytes:.2f} {unit}"
            bytes /= 1024.0
        return f"{bytes:.2f} PB"

def main():
    root = tk.Tk()
    app = DiskAnalyzer(root)
    root.mainloop()

if __name__ == "__main__":
    main()
