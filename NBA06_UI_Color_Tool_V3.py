import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser
from pathlib import Path
from datetime import datetime
import hashlib, json

APP = "NBA Live 06 UI 색상 변환기 V4"
EXT = {".ebo", ".apt"}

def default_output_dir():
    """Use the user's Documents folder, never the process working directory."""
    documents = Path.home() / "Documents"
    if documents.is_dir():
        return documents / "NBA06_UI_Color_Output"
    return Path.home() / "NBA06_UI_Color_Output"

def rgb_from_hex(s):
    s = s.strip().lstrip("#").replace(" ", "")
    if len(s) != 6:
        raise ValueError("HEX 색상은 #RRGGBB 형식이어야 합니다.")
    try:
        return tuple(int(s[i:i+2], 16) for i in (0, 2, 4))
    except ValueError:
        raise ValueError("HEX 색상은 0-9, A-F만 사용할 수 있습니다.")

def recolor_pixel(pixel, source, target, tolerance=0.22):
    peak = max(pixel)
    source_peak = max(source)
    if peak == 0 or source_peak == 0:
        return None
    expected = tuple(c / source_peak for c in source)
    actual = tuple(c / peak for c in pixel)
    distance = sum((a-b)**2 for a,b in zip(actual, expected)) ** 0.5
    if distance > tolerance:
        return None
    intensity = min(1.0, peak / source_peak)
    return tuple(max(0, min(255, round(c * intensity))) for c in target)

def scan(data, source, target, mode, start=0):
    out = bytearray(data)
    hits = []
    for i in range(start, len(data)-3, 4):
        p = data[i:i+4]
        if mode == "BGRA":
            b,g,r,a = p
            old_rgb = (r,g,b)
        else:
            r,g,b,a = p
            old_rgb = (r,g,b)
        if a == 0:
            continue
        new_rgb = recolor_pixel(old_rgb, source, target)
        if new_rgb is None:
            continue
        nr,ng,nb = new_rgb
        new = bytes((nb,ng,nr,a)) if mode == "BGRA" else bytes((nr,ng,nb,a))
        if new != p:
            out[i:i+4] = new
            hits.append({"offset": i, "old": list(p), "new": list(new)})
    return out, hits

def convert(path, data, source, target):
    if path.suffix.lower() == ".ebo":
        marker = data.find(b"Colour")
        if marker < 0:
            return bytearray(data), [], "Colour 마커 없음"
        start = (marker + 6 + 3) & ~3
        prefix = data[:start]
        body, hits = scan(data[start:], source, target, "BGRA")
        for h in hits:
            h["offset"] += start
        return bytearray(prefix) + body, hits, "Colour 이후 BGRA 후보"
    result, hits = scan(data, source, target, "RGBA")
    return result, hits, "전체 파일 RGBA 후보"

class App:
    def __init__(self, root):
        self.root = root
        root.title(APP)
        root.geometry("850x690")
        root.minsize(720, 580)
        self.files = []
        self.logbox = None

        head = ttk.Frame(root, padding=12); head.pack(fill="x")
        ttk.Label(head, text=APP, font=("맑은 고딕",16,"bold")).pack(anchor="w")
        ttk.Label(head, text="찾을 색상과 변경할 색상을 각각 지정해.").pack(anchor="w")

        bar = ttk.Frame(root, padding=8); bar.pack(fill="x")
        ttk.Button(bar, text="파일 불러오기", command=self.add).pack(side="left")
        ttk.Button(bar, text="선택 제거", command=self.remove).pack(side="left", padx=5)
        ttk.Button(bar, text="목록 비우기", command=self.clear).pack(side="left")

        lf = ttk.LabelFrame(root, text="선택한 EBO / APT 파일", padding=8)
        lf.pack(fill="both", expand=True, padx=12, pady=6)
        self.lb = tk.Listbox(lf, selectmode=tk.EXTENDED)
        self.lb.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(lf, command=self.lb.yview); sb.pack(side="right", fill="y")
        self.lb.configure(yscrollcommand=sb.set)

        cf = ttk.LabelFrame(root, text="색상 설정", padding=10); cf.pack(fill="x", padx=12, pady=5)
        self.src = tk.StringVar(value="#FF0000")
        self.dst = tk.StringVar(value="#222222")
        self.src_swatch = tk.Label(cf, text="       ", bg="#FF0000", relief="sunken")
        self.dst_swatch = tk.Label(cf, text="       ", bg="#222222", relief="sunken")
        ttk.Label(cf, text="찾을 색상").grid(row=0,column=0,sticky="w",padx=4,pady=5)
        ttk.Entry(cf,textvariable=self.src,width=12).grid(row=0,column=1,padx=4)
        self.src_swatch.grid(row=0,column=2,padx=4)
        ttk.Button(cf,text="색상 선택",command=lambda:self.pick("src")).grid(row=0,column=3,padx=5)
        ttk.Label(cf, text="변경할 색상").grid(row=1,column=0,sticky="w",padx=4,pady=5)
        ttk.Entry(cf,textvariable=self.dst,width=12).grid(row=1,column=1,padx=4)
        self.dst_swatch.grid(row=1,column=2,padx=4)
        ttk.Button(cf,text="색상 선택",command=lambda:self.pick("dst")).grid(row=1,column=3,padx=5)
        ttk.Label(cf,text="예: 빨강 #FF0000 → 검정 #222222 (밝기/그라데이션은 최대한 유지)").grid(row=2,column=0,columnspan=4,sticky="w",padx=4,pady=5)

        of = ttk.LabelFrame(root,text="저장 위치",padding=8); of.pack(fill="x",padx=12,pady=5)
        self.out = tk.StringVar(value=str(default_output_dir()))
        ttk.Entry(of,textvariable=self.out).pack(side="left",fill="x",expand=True)
        ttk.Button(of,text="폴더 선택",command=self.folder).pack(side="left",padx=6)

        ttk.Label(root,text="주의: EBO/APT 내부 구조를 완전히 해석한 것은 아니며 BGRA/RGBA 후보 검색 방식이야. 원본은 건드리지 않고 결과와 백업을 별도 저장해.",wraplength=810).pack(fill="x",padx=14,pady=5)
        actions=ttk.Frame(root,padding=10); actions.pack(fill="x")
        ttk.Button(actions,text="변환 실행",command=self.run).pack(side="left")
        ttk.Button(actions,text="로그 저장",command=self.save_log).pack(side="left",padx=6)
        self.status=tk.StringVar(value="파일을 불러와 주세요.")
        ttk.Label(actions,textvariable=self.status).pack(side="right")
        logf=ttk.LabelFrame(root,text="작업 로그",padding=8); logf.pack(fill="both",expand=True,padx=12,pady=(0,12))
        self.logbox=tk.Text(logf,height=8,wrap="word",state="disabled"); self.logbox.pack(fill="both",expand=True)

    def log(self,s):
        self.logbox.configure(state="normal"); self.logbox.insert("end",s+"\n")
        self.logbox.see("end"); self.logbox.configure(state="disabled"); self.root.update_idletasks()

    def add(self):
        names=filedialog.askopenfilenames(title="EBO / APT 파일 선택",filetypes=[("EBO/APT","*.ebo *.apt"),("모든 파일","*.*")])
        for n in names:
            p=Path(n)
            if p.suffix.lower() in EXT and p not in self.files:
                self.files.append(p); self.lb.insert("end",str(p))
        self.status.set(f"{len(self.files)}개 파일 선택됨")

    def remove(self):
        for i in reversed(self.lb.curselection()):
            self.lb.delete(i); del self.files[i]
        self.status.set(f"{len(self.files)}개 파일 선택됨")

    def clear(self):
        self.files.clear(); self.lb.delete(0,"end"); self.status.set("목록 비움")

    def pick(self,which):
        var=self.src if which=="src" else self.dst
        swatch=self.src_swatch if which=="src" else self.dst_swatch
        chosen=colorchooser.askcolor(color=var.get(),title="색상 선택")
        if chosen and chosen[1]:
            var.set(chosen[1].upper()); swatch.configure(bg=chosen[1])

    def folder(self):
        p=filedialog.askdirectory(title="결과 폴더 선택")
        if p: self.out.set(p)

    def run(self):
        if not self.files:
            messagebox.showwarning("파일 없음","먼저 EBO 또는 APT 파일을 불러와 주세요."); return
        try:
            source=rgb_from_hex(self.src.get()); target=rgb_from_hex(self.dst.get())
        except ValueError as e:
            messagebox.showerror("색상 입력 오류",str(e)); return
        base=Path(self.out.get()).expanduser()
        if not base.is_absolute():
            base=Path.home()/base
        outdir=base/"converted"; bakdir=base/"backup"
        try:
            base.mkdir(parents=True,exist_ok=True)
            outdir.mkdir(parents=True,exist_ok=True)
            bakdir.mkdir(parents=True,exist_ok=True)
        except OSError as e:
            messagebox.showerror("저장 폴더 접근 오류",f"출력 폴더를 만들거나 쓸 수 없어.\\n\\n경로: {base}\\n오류: {e}\\n\\n문서 폴더 또는 직접 지정한 사용자 폴더를 선택해 줘.")
            return
        report=[]
        self.log("="*55)
        self.log(f"찾을 색상: {self.src.get()}  →  변경할 색상: {self.dst.get()}")
        for srcpath in self.files:
            try:
                original=srcpath.read_bytes()
                result,hits,method=convert(srcpath,original,source,target)
                stamp=datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                backup=bakdir/f"{srcpath.name}.{stamp}.bak"
                output=outdir/srcpath.name
                if output.exists(): output=outdir/f"{srcpath.stem}_{stamp}{srcpath.suffix}"
                backup.write_bytes(original); output.write_bytes(result)
                entry={"source":str(srcpath),"output":str(output),"backup":str(backup),
                       "source_color":self.src.get(),"target_color":self.dst.get(),
                       "method":method,"changed_count":len(hits),
                       "size":len(original),"sha256_before":hashlib.sha256(original).hexdigest(),
                       "sha256_after":hashlib.sha256(result).hexdigest(),"changes":hits}
                report.append(entry)
                self.log(f"[완료] {srcpath.name}: {len(hits)}개 후보 변경 / {method}")
                self.log(f"결과: {output}")
            except Exception as e:
                report.append({"source":str(srcpath),"error":str(e)})
                self.log(f"[오류] {srcpath}: {e}")
        reportfile=base/"conversion_report.json"
        try:
            reportfile.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
            self.log(f"보고서: {reportfile}")
        except OSError as e:
            self.log(f"[보고서 저장 오류] {e}")
            messagebox.showwarning("일부 저장 오류",f"변환 파일은 처리했지만 보고서를 저장하지 못했어.\\n\\n{e}")
        self.status.set("작업 완료")
        messagebox.showinfo("완료",f"{len(self.files)}개 파일 처리 완료. 원본은 수정하지 않았어.\n결과 폴더: {outdir}")

    def save_log(self):
        p=filedialog.asksaveasfilename(defaultextension=".txt",filetypes=[("텍스트","*.txt")])
        if p:
            Path(p).write_text(self.logbox.get("1.0","end-1c"),encoding="utf-8")
            messagebox.showinfo("저장","로그 저장 완료")

if __name__=="__main__":
    root=tk.Tk(); App(root); root.mainloop()
