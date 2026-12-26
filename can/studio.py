"""Minimal cross-platform CAN Studio IDE using Tkinter."""
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog
from pathlib import Path

from .security import SecurityPolicy
from .studio_core import helper_reply, insert_text_for, run_source


class Studio:
    def __init__(self, root):
        self.root = root
        root.title("CAN Studio 2.18.0")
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
        helper = tk.Frame(root)
        helper.pack(fill="x")
        tk.Label(helper, text="Yardımcı:").pack(side="left", padx=4)
        self.helper_entry = tk.Entry(helper)
        self.helper_entry.pack(side="left", fill="x", expand=True, padx=4, pady=3)
        self.helper_entry.bind("<Return>", lambda e: self.ask_helper())
        tk.Button(helper, text="Öner", command=self.ask_helper).pack(side="left", padx=2)
        tk.Button(helper, text="Koda ekle", command=self.insert_suggestion).pack(side="left", padx=2)
        tk.Button(helper, text="Kontrol", command=self.check_program).pack(side="left", padx=2)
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
        run_source(self.editor.get("1.0", "end-1c"), self.granted_capabilities,
                   root=self.path.parent if self.path else None,
                   output=lambda value: self.output.insert("end", str(value) + "\n"))

    def ask_helper(self):
        """Yardım kutusuna yazılanı anlar ve çıktı alanında öneri gösterir ("ai ..." Claude'a sorar)."""
        self.output.delete("1.0", "end")
        self.output.insert("end", helper_reply(self.helper_entry.get(), self.editor.get("1.0", "end-1c")) + "\n")

    def insert_suggestion(self):
        text = insert_text_for(self.helper_entry.get())
        if text:
            self.editor.insert("insert", text)

    def check_program(self):
        self.output.delete("1.0", "end")
        self.output.insert("end", helper_reply("", self.editor.get("1.0", "end-1c")) + "\n")


def main():
    root = tk.Tk()
    Studio(root)
    root.mainloop()


if __name__ == "__main__":
    main()
