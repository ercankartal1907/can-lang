"""Minimal cross-platform CAN Studio IDE using Tkinter."""
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog
from pathlib import Path

from .runtime import Interpreter, CANError
from .security import SecurityPolicy


class Studio:
    def __init__(self, root):
        self.root = root
        root.title("CAN Studio 0.75.0")
        root.geometry("1000x700")
        self.path = None
        self.granted_capabilities = frozenset()
        bar = tk.Frame(root)
        bar.pack(fill="x")
        for label, command in [
            ("Yeni", self.new), ("Aç", self.open), ("Kaydet", self.save),
            ("İzinler", self.configure_permissions), ("Çalıştır ▶", self.run),
        ]:
            tk.Button(bar, text=label, command=command).pack(side="left", padx=4, pady=4)
        self.permission_label = tk.Label(bar, text="İzinler: yok (varsayılan güvenli ayar)")
        self.permission_label.pack(side="left", padx=10)
        self.editor = tk.Text(root, wrap="none", undo=True, font=("Consolas", 12))
        self.editor.pack(fill="both", expand=True)
        self.output = tk.Text(root, height=10, bg="#171923", fg="#e6e6e6", font=("Consolas", 11))
        self.output.pack(fill="x")
        self.editor.insert("1.0", '# CAN 0.23.0 örneği\n değişken isim = "Merhaba CAN"\n yazdır(isim)\n')
        root.bind("<Control-s>", lambda e: self.save())
        root.bind("<F5>", lambda e: self.run())

    def new(self):
        self.path = None
        self.editor.delete("1.0", "end")

    def open(self):
        path = filedialog.askopenfilename(filetypes=[("CAN", "*.can"), ("Tüm dosyalar", "*.*")])
        if path:
            self.path = Path(path)
            self.editor.delete("1.0", "end")
            self.editor.insert("1.0", self.path.read_text(encoding="utf-8"))

    def save(self):
        if not self.path:
            path = filedialog.asksaveasfilename(defaultextension=".can", filetypes=[("CAN", "*.can")])
            if not path:
                return
            self.path = Path(path)
        self.path.write_text(self.editor.get("1.0", "end-1c"), encoding="utf-8")

    def configure_permissions(self):
        current = ",".join(sorted(self.granted_capabilities))
        value = simpledialog.askstring(
            "CAN izinleri",
            "Bu çalıştırma oturumu için izin verilecek yetenekleri virgülle ayırın.\n"
            "Örnek: filesystem.read,filesystem.write,filesystem.list\n"
            "Boş bırakmak tüm izinleri kapalı tutar.",
            initialvalue=current,
            parent=self.root,
        )
        if value is None:
            return
        grants = frozenset(item.strip() for item in value.split(",") if item.strip())
        try:
            SecurityPolicy(granted_capabilities=grants)
        except ValueError as exc:
            messagebox.showerror("Geçersiz izin", str(exc))
            return
        self.granted_capabilities = grants
        shown = ", ".join(sorted(grants)) if grants else "yok (varsayılan güvenli ayar)"
        self.permission_label.config(text="İzinler: " + shown)

    def run(self):
        self.output.delete("1.0", "end")
        try:
            policy = SecurityPolicy(granted_capabilities=self.granted_capabilities)
            vm = Interpreter(
                policy=policy,
                filesystem_root=Path.cwd() / ".can_sandbox",
                output=lambda value: self.output.insert("end", value + "\n"),
            )
            vm.run(self.editor.get("1.0", "end-1c"))
        except (CANError, ValueError) as exc:
            self.output.insert("end", "HATA: " + str(exc) + "\n")


def main():
    root = tk.Tk()
    Studio(root)
    root.mainloop()


if __name__ == "__main__":
    main()
