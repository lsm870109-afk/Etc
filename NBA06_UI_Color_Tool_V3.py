import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser
from pathlib import Path
import json
import hashlib
from datetime import datetime

APP_TITLE = "NBA Live 06 UI 색상 변환기"
SUPPORTED = {".ebo", ".apt"}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def convert_ebo(data: bytes, target_rgb):
    """휴리스틱 BGRA 변환. 'Colour' 태그 이후 4바이트 정렬 후보만 검사."""
    out = bytearray(data)
    start = data.find(b"Colour")
    if start < 0:
        return out, [], "Colour 문자열을 찾지 못해 변환하지 않음"

    start = (start + 3) & ~3
    r, g, b = target_rgb
    changes = []

    for i in range(start, len(data) - 3, 4):
        b0, g0, r0, a0 = data[i:i + 4]
        if r0 > 100 and g0 < 60 and b0 < 60 and a0 > 0:
            ratio = r0 / 255.0
            new = bytes((round(b * ratio), round(g * ratio),
                         round(r * ratio), a0))
            old = bytes(data[i:i + 4])
            if old != new:
                out[i:i + 4] = new
                changes.append({"offset": i, "old": list(old), "new": list(new)})
    return out, changes, "BGRA 후보 변환"


def convert_apt(data: bytes, target_rgb):
    """휴리스틱 RGBA 변환. 4바이트 정렬 후보만 검사."""
    out = bytearray(data)
    r, g, b = target_rgb
    changes = []

    for i in range(0, len(data) - 3, 4):
        r0, g0, b0, a0 = data[i:i + 4]
        if r0 > 120 and g0 < 50 and b0 < 50 and a0 > 50:
            ratio = r0 / 255.0
            new = bytes((round(r * ratio), round(g * ratio),
                         round(b * ratio), a0))
            old = bytes(data[i:i + 4])
            if old != new:
                out[i:i + 4] = new
                changes.append({"offset": i, "old": list(old), "new": list(new)})
    return out, changes, "RGBA 후보 변환"


class App:
    def __init__(self, root):
        self.root = root
        self.root.title(f"{APP_TITLE} V3")
        self.root.geometry("820x650")
        self.root.minsize(700, 540)
        self.files = []
        self.report = []
        self.output_dir = None

        header = ttk.Frame(root, padding=12)
        header.pack(fill="x")
        ttk.Label(header, text=f"{APP_TITLE} V3",
                  font=("맑은 고딕", 16, "bold")).pack(anchor="w")
        ttk.Label(header, text="EBO/APT 파일을 직접 선택하고 변환 결과를 별도 폴더에 저장합니다.").pack(anchor="w", pady=(4, 0))

        bar = ttk.Frame(root, padding=(12, 4))
        bar.pack(fill="x")
        ttk.Button(bar, text="파일 불러오기", command=self.add_files).pack(side="left")
        ttk.Button(bar, text="선택 제거", command=self.remove_selected).pack(side="left", padx=5)
        ttk.Button(bar, text="목록 비우기", command=self.clear).pack(side="left")

        lf = ttk.LabelFrame(root, text="선택한 파일", padding=8)
        lf.pack(fill="both", expand=True, padx=12, pady=7)
        self.listbox = tk.Listbox(lf, selectmode=tk.EXTENDED)
        self.listbox.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(lf, orient="vertical", command=self.listbox.yview)
        sb.pack(side="right", fill="y")
        self.listbox.configure(yscrollcommand=sb.set)

        cf = ttk.LabelFrame(root, text="변경할 색상", padding=10)
        cf.pack(fill="x", padx=12, pady=5)
        self.hex_var = tk.StringVar(value="#222222")
        ttk.Label(cf, text="HEX").pack(side="left")
        ttk.Entry(cf, textvariable=self.hex_var, width=12).pack(side="left", padx=8)
        self.swatch = tk.Label(cf, text="       ", bg="#222222", relief="sunken")
        self.swatch.pack(side="left")
        ttk.Button(cf, text="색상 선택", command=self.pick_color).pack(side="left", padx=8)

        of = ttk.LabelFrame(root, text="저장 위치", padding=10)
        of.pack(fill="x", padx=12, pady=5)
        self.out_var = tk.StringVar(value=str(Path.cwd() / "NBA06_UI_Color_Output"))
        ttk.Entry(of, textvariable=self.out_var).pack(side="left", fill="x", expand=True)
        ttk.Button(of, text="폴더 선택", command=self.pick_folder).pack(side="left", padx=8)

        note = ttk.Label(root, text="주의: 변환은 색상처럼 보이는 4바이트 패턴을 찾는 휴리스틱 방식입니다. 파일별 실제 포맷이 다를 수 있으니 게임 적용 전 백업본으로 테스트하세요.", wraplength=780)
        note.pack(fill="x", padx=14, pady=5)

        actions = ttk.Frame(root, padding=12)
        actions.pack(fill="x")
        ttk.Button(actions, text="변환 실행", command=self.run).pack(side="left")
        ttk.Button(actions, text="로그 저장", command=self.save_log).pack(side="left", padx=6)
        self.status = tk.StringVar(value="파일을 불러와 주세요.")
        ttk.Label(actions, textvariable=self.status).pack(side="right")

        logf = ttk.LabelFrame(root, text="작업 로그", padding=8)
        logf.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.logbox = tk.Text(logf, height=8, wrap="word", state="disabled")
        self.logbox.pack(fill="both", expand=True)

    def log(self, text):
        self.logbox.configure(state="normal")
        self.logbox.insert("end", text + "\n")
        self.logbox.see("end")
        self.logbox.configure(state="disabled")
        self.root.update_idletasks()

    def add_files(self):
        names = filedialog.askopenfilenames(
            title="EBO / APT 파일 선택",
            filetypes=[("NBA Live 06 UI 파일", "*.ebo *.apt"),
                       ("EBO 파일", "*.ebo"), ("APT 파일", "*.apt"),
                       ("모든 파일", "*.*")]
        )
        for name in names:
            p = Path(name)
            if p.suffix.lower() not in SUPPORTED:
                continue
            if p not in self.files:
                self.files.append(p)
                self.listbox.insert("end", str(p))
        self.status.set(f"{len(self.files)}개 파일 선택됨")

    def remove_selected(self):
        indices = list(self.listbox.curselection())
        for idx in reversed(indices):
            self.listbox.delete(idx)
            del self.files[idx]
        self.status.set(f"{len(self.files)}개 파일 선택됨")

    def clear(self):
        self.files.clear()
        self.listbox.delete(0, "end")
        self.status.set("목록이 비었습니다.")

    def pick_color(self):
        chosen = colorchooser.askcolor(color=self.hex_var.get(), title="변경할 색상")
        if chosen and chosen[1]:
            self.hex_var.set(chosen[1].upper())
            self.swatch.configure(bg=chosen[1])

    def pick_folder(self):
        folder = filedialog.askdirectory(title="결과 저장 폴더")
        if folder:
            self.out_var.set(folder)

    def get_rgb(self):
        value = self.hex_var.get().strip().replace("#", "")
        if len(value) != 6:
            raise ValueError("색상은 #RRGGBB 형식으로 입력해 주세요.")
        try:
            return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))
        except ValueError:
            raise ValueError("HEX 색상은 0-9, A-F만 사용할 수 있습니다.")

    def run(self):
        if not self.files:
            messagebox.showwarning("파일 없음", "먼저 파일을 불러와 주세요.")
            return
        try:
            target = self.get_rgb()
        except ValueError as exc:
            messagebox.showerror("색상 오류", str(exc))
            return

        base = Path(self.out_var.get()).expanduser()
        converted_dir = base / "converted"
        backup_dir = base / "backup"
        converted_dir.mkdir(parents=True, exist_ok=True)
        backup_dir.mkdir(parents=True, exist_ok=True)
        self.report = []
        self.log("=" * 60)
        self.log(f"변환 시작: #{self.hex_var.get().strip().lstrip('#').upper()}")

        for source in self.files:
            try:
                original = source.read_bytes()
                if source.suffix.lower() == ".ebo":
                    converted, changes, method = convert_ebo(original, target)
                else:
                    converted, changes, method = convert_apt(original, target)

                backup_path = backup_dir / (source.name + ".bak")
                output_path = converted_dir / source.name

                # 원본이 결과 폴더 안에 있더라도 원본 경로는 쓰지 않는다.
                if backup_path.exists():
                    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                    backup_path = backup_dir / f"{source.name}.{stamp}.bak"
                if output_path.exists():
                    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                    output_path = converted_dir / f"{source.stem}_{stamp}{source.suffix}"

                backup_path.write_bytes(original)
                output_path.write_bytes(converted)

                entry = {
                    "source": str(source),
                    "output": str(output_path),
                    "backup": str(backup_path),
                    "format_assumption": "BGRA" if source.suffix.lower() == ".ebo" else "RGBA",
                    "method": method,
                    "size_before": len(original),
                    "size_after": len(converted),
                    "sha256_before": sha256(original),
                    "sha256_after": sha256(converted),
                    "changed_pixels": len(changes),
                    "changed_offsets": changes
                }
                self.report.append(entry)
                self.log(f"[완료] {source.name}: {len(changes):,}개 후보 변경")
                self.log(f"       결과: {output_path}")
                self.log(f"       백업: {backup_path}")
                if not changes:
                    self.log("       변경된 후보가 없습니다.")
            except Exception as exc:
                self.log(f"[오류] {source}: {exc}")
                self.report.append({"source": str(source), "error": str(exc)})

        report_path = base / "conversion_report.json"
        report_path.write_text(json.dumps(self.report, ensure_ascii=False, indent=2), encoding="utf-8")
        self.log(f"보고서 저장: {report_path}")
        self.status.set("작업 완료")
        messagebox.showinfo("완료", f"{len(self.files)}개 파일 처리 완료.\n원본은 수정하지 않았습니다.\n결과: {converted_dir}")

    def save_log(self):
        target = filedialog.asksaveasfilename(
            title="로그 저장", defaultextension=".txt",
            filetypes=[("텍스트 파일", "*.txt")]
        )
        if target:
            Path(target).write_text(self.logbox.get("1.0", "end-1c"), encoding="utf-8")
            messagebox.showinfo("저장 완료", "로그를 저장했습니다.")


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
