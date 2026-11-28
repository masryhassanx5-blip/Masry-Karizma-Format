"""
Masry Karizma Format - محوّل صور وفيديو وصوت خفيف فوق FFmpeg.
المتطلبات: Python فقط (Tkinter مدمجة) + ffmpeg.exe بجوار الملف.
"""
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

APP = "Masry Karizma Format"
BG, PANEL, ACC, DARK, LIGHT = "#3B1470", "#5B2AA8", "#8B5CF6", "#2A0E52", "#F4EEFF"
FONT, FONT_B = ("Segoe UI", 10), ("Segoe UI", 10, "bold")
NOWIN = 0x08000000 if os.name == "nt" else 0

CATS = {
    "فيديو": ["mp4", "mkv", "avi", "mov", "webm", "flv", "wmv", "mpg", "3gp", "m4v", "ts", "gif"],
    "صوت": ["mp3", "m4a", "wav", "flac", "ogg", "opus", "wma", "aiff", "ac3"],
    "صورة": ["jpg", "png", "webp", "bmp", "tiff", "gif"],
}
QUAL = ["عالية", "متوسطة", "صغيرة"]
MEDIA = {e for v in CATS.values() for e in v} | {"mpeg", "wmv", "heic", "jpeg", "tif", "aac", "mka", "ico"}
WAIT, RUN, DONE, FAIL, CANC = "انتظار", "جارٍ", "تم", "فشل", "أُلغي"


def find_ffmpeg():
    exe = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    for d in (Path(getattr(sys, "_MEIPASS", Path(__file__).parent)), Path(sys.executable).parent):
        if (d / exe).exists():
            return str(d / exe)
    return shutil.which("ffmpeg")


def build_args(cat, ext, i):
    """وسائط ffmpeg حسب النوع والصيغة والجودة (i = 0 عالية، 1 متوسطة، 2 صغيرة)."""
    if cat == "فيديو":
        if ext == "gif":
            return ["-vf", "fps=12,scale=480:-2:flags=lanczos", "-an"]
        vf = "scale=-2:720" if i == 2 else "scale=trunc(iw/2)*2:trunc(ih/2)*2"
        m = ["-map", "0:v:0?", "-map", "0:a:0?"]
        q = ["3", "6", "10"][i]
        if ext == "webm":
            return m + ["-c:v", "libvpx-vp9", "-crf", str([28, 32, 36][i]), "-b:v", "0", "-cpu-used", "4",
                        "-row-mt", "1", "-vf", vf, "-c:a", "libopus", "-b:a", "128k"]
        if ext == "avi":
            return m + ["-c:v", "mpeg4", "-q:v", q, "-vf", vf, "-c:a", "libmp3lame", "-q:a", "4"]
        if ext == "wmv":
            return m + ["-c:v", "wmv2", "-b:v", ["4M", "2M", "1M"][i], "-vf", vf, "-c:a", "wmav2", "-b:a", "128k"]
        if ext == "mpg":
            return m + ["-c:v", "mpeg2video", "-q:v", q, "-vf", vf, "-c:a", "mp2", "-b:a", "192k"]
        extra = ["-movflags", "+faststart"] if ext in ("mp4", "m4v", "mov") else []
        return m + ["-c:v", "libx264", "-crf", str([20, 24, 28][i]), "-preset", "veryfast",
                    "-pix_fmt", "yuv420p", "-vf", vf, "-c:a", "aac", "-b:a", ["192k", "160k", "128k"][i]] + extra
    if cat == "صوت":
        br = ["-b:a", ["320k", "192k", "128k"][i]]
        codecs = {"mp3": ["-c:a", "libmp3lame"] + br, "m4a": ["-c:a", "aac"] + br,
                  "ogg": ["-c:a", "libvorbis"] + br, "opus": ["-c:a", "libopus"] + br,
                  "wma": ["-c:a", "wmav2"] + br, "ac3": ["-c:a", "ac3"] + br,
                  "wav": ["-c:a", "pcm_s16le"], "flac": ["-c:a", "flac"], "aiff": ["-c:a", "pcm_s16be"]}
        return ["-vn"] + codecs[ext]
    q = {"jpg": ["-q:v", ["2", "6", "12"][i]], "webp": ["-q:v", ["90", "75", "50"][i]]}
    return ["-frames:v", "1"] + q.get(ext, [])


def duration(ffmpeg, path):
    try:
        r = subprocess.run([ffmpeg, "-i", path], capture_output=True, text=True, errors="replace",
                           creationflags=NOWIN, timeout=30)
        m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", r.stderr)
        return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0.0
    except Exception:
        return 0.0


def unique(p: Path) -> Path:
    n = 1
    while p.exists():
        p = p.with_name(f"{p.stem.rsplit('_k', 1)[0]}_k{n}{p.suffix}")
        n += 1
    return p


class WButton(tk.Button):
    """زر أبيض بتفاعل خفيف عند مرور الماوس."""

    def __init__(self, master, **kw):
        super().__init__(master, bg="white", fg=DARK, activebackground="#E9DDFF", activeforeground=DARK,
                         relief="flat", bd=0, padx=16, pady=6, cursor="hand2", font=FONT_B,
                         disabledforeground="#B8A6DB", **kw)
        self.bind("<Enter>", lambda e: self["state"] == "normal" and self.config(bg="#EFE6FF"))
        self.bind("<Leave>", lambda e: self.config(bg="white"))


class App:
    def __init__(self, root):
        self.root = root
        root.title(APP)
        root.geometry("880x600")
        root.minsize(740, 500)
        root.configure(bg=BG)
        self.ffmpeg = find_ffmpeg()
        self.items = {}          # iid -> path
        self.counter = 0
        self.q = queue.Queue()
        self.proc = None
        self.stop_flag = False
        self.running = False
        self.done = self.total = 0
        self.out_dir = Path.home() / "MasryKarizma"
        self.build_style()
        self.build_ui()
        root.after(100, self.poll)
        if not self.ffmpeg:
            messagebox.showwarning(APP, "لم يتم العثور على ffmpeg.\nضع ffmpeg.exe بجوار البرنامج.")

    def build_style(self):
        s = ttk.Style()
        s.theme_use("clam")
        s.configure("Treeview", background=LIGHT, fieldbackground=LIGHT, foreground=DARK,
                    rowheight=28, borderwidth=0, font=FONT)
        s.configure("Treeview.Heading", background=ACC, foreground="white", relief="flat", font=FONT_B)
        s.map("Treeview.Heading", background=[("active", ACC)])
        s.map("Treeview", background=[("selected", "#C4B5FD")], foreground=[("selected", DARK)])
        s.configure("K.Horizontal.TProgressbar", troughcolor=PANEL, background="white", borderwidth=0,
                    lightcolor="white", darkcolor="white", bordercolor=PANEL)
        s.configure("TCombobox", fieldbackground="white", background="white", foreground=DARK, arrowcolor=ACC)
        s.configure("Vertical.TScrollbar", background=ACC, troughcolor=BG, bordercolor=BG, arrowcolor="white")

    def label(self, parent, text, **kw):
        return tk.Label(parent, text=text, bg=kw.pop("bg", BG), fg="white", font=kw.pop("font", FONT), **kw)

    def combo(self, parent, values, width):
        c = ttk.Combobox(parent, values=values, state="readonly", width=width, font=FONT, justify="right")
        c.current(0)
        return c

    def build_ui(self):
        r = self.root
        self.label(r, APP, font=("Segoe UI", 22, "bold")).pack(pady=(14, 0))
        self.label(r, "حوّل الصور والفيديو والصوت بسرعة وخفة").pack(pady=(0, 10))

        bar = tk.Frame(r, bg=BG)
        bar.pack(fill="x", padx=16)
        for text, fn in [("إضافة ملفات", self.add_files), ("إضافة مجلد", self.add_folder),
                         ("حذف المحدد", self.remove_sel), ("مسح الكل", self.clear)]:
            WButton(bar, text=text, command=fn).pack(side="right", padx=4)

        opt = tk.Frame(r, bg=PANEL)
        opt.pack(fill="x", padx=16, pady=10, ipady=8)
        self.cat = self.combo(opt, list(CATS), 8)
        self.fmt = self.combo(opt, CATS["فيديو"], 8)
        self.qual = self.combo(opt, QUAL, 8)
        for text, w in [("النوع", self.cat), ("الصيغة", self.fmt), ("الجودة", self.qual)]:
            self.label(opt, text, bg=PANEL).pack(side="right", padx=(14, 4))
            w.pack(side="right")
        self.cat.bind("<<ComboboxSelected>>", self.on_cat)

        mid = tk.Frame(r, bg=BG)
        mid.pack(fill="both", expand=True, padx=16)
        self.tree = ttk.Treeview(mid, columns=("pct", "st", "name"), show="headings", selectmode="extended")
        for c, t, w, a in [("pct", "%", 60, "center"), ("st", "الحالة", 90, "center"), ("name", "الملف", 500, "e")]:
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor=a, stretch=(c == "name"))
        sb = ttk.Scrollbar(mid, command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="left", fill="y")
        self.tree.pack(side="right", fill="both", expand=True)

        self.pbar = ttk.Progressbar(r, style="K.Horizontal.TProgressbar", maximum=100)
        self.pbar.pack(fill="x", padx=16, pady=(10, 4))
        self.msg = self.label(r, "أضف ملفات ثم اضغط ابدأ")
        self.msg.pack()

        bot = tk.Frame(r, bg=BG)
        bot.pack(fill="x", padx=16, pady=12)
        self.start_btn = WButton(bot, text="ابدأ التحويل", command=self.start)
        self.stop_btn = WButton(bot, text="إيقاف", command=self.stop, state="disabled")
        self.start_btn.pack(side="right", padx=4)
        self.stop_btn.pack(side="right", padx=4)
        self.out_btn = WButton(bot, text="", command=self.pick_out)
        self.out_btn.pack(side="left", padx=4)
        WButton(bot, text="فتح المجلد", command=self.open_out).pack(side="left", padx=4)
        self.refresh_out()

    # ---------- القائمة ----------
    def on_cat(self, _=None):
        vals = CATS[self.cat.get()]
        self.fmt.config(values=vals)
        self.fmt.current(0)

    def refresh_out(self):
        self.out_btn.config(text=f"المخرجات: {str(self.out_dir)[-28:]}")

    def pick_out(self):
        d = filedialog.askdirectory(initialdir=self.out_dir)
        if d:
            self.out_dir = Path(d)
            self.refresh_out()

    def open_out(self):
        self.out_dir.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(self.out_dir)

    def add(self, path):
        if path in self.items.values():
            return
        self.counter += 1
        iid = str(self.counter)
        self.items[iid] = path
        self.tree.insert("", "end", iid=iid, values=("", WAIT, Path(path).name))

    def add_files(self):
        for f in filedialog.askopenfilenames(title="اختر الملفات"):
            self.add(f)

    def add_folder(self):
        d = filedialog.askdirectory(title="اختر مجلداً")
        for f in sorted(Path(d).rglob("*")) if d else []:
            if f.is_file() and f.suffix.lower().lstrip(".") in MEDIA:
                self.add(str(f))

    def remove_sel(self):
        if self.running:
            return
        for iid in self.tree.selection():
            self.tree.delete(iid)
            self.items.pop(iid, None)

    def clear(self):
        if self.running:
            return
        self.tree.delete(*self.tree.get_children())
        self.items.clear()

    # ---------- التحويل ----------
    def start(self):
        if self.running or not self.ffmpeg:
            return
        jobs = [(i, p) for i, p in self.items.items() if self.tree.set(i, "st") != DONE]
        if not jobs:
            return
        for i, _ in jobs:
            self.tree.set(i, "st", WAIT)
            self.tree.set(i, "pct", "")
        cat, ext, qi = self.cat.get(), self.fmt.get(), self.qual.current()
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.running, self.stop_flag = True, False
        self.done, self.total = 0, len(jobs)
        self.pbar["value"] = 0
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        threading.Thread(target=self.worker, args=(jobs, cat, ext, qi), daemon=True).start()

    def worker(self, jobs, cat, ext, qi):
        args = build_args(cat, ext, qi)
        for iid, path in jobs:
            if self.stop_flag:
                break
            out = unique(self.out_dir / f"{Path(path).stem}.{ext}")
            dur = duration(self.ffmpeg, path)
            self.q.put(("prog", iid, 0))
            cmd = [self.ffmpeg, "-y", "-loglevel", "error", "-i", path, *args,
                   "-progress", "pipe:1", "-nostats", str(out)]
            tail = []
            try:
                self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                             encoding="utf-8", errors="replace", creationflags=NOWIN)
                for line in self.proc.stdout:
                    line = line.strip()
                    if line.startswith("out_time_us=") and dur > 0:
                        try:
                            self.q.put(("prog", iid, min(99, int(int(line.split("=")[1]) / 1e6 / dur * 100))))
                        except ValueError:
                            pass
                    elif line and not re.match(r"^\w+=", line):
                        tail.append(line)
                rc = self.proc.wait()
            except OSError as e:
                rc, tail = 1, [str(e)]
            if self.stop_flag:
                state = CANC
            else:
                state = DONE if rc == 0 else FAIL
            if state != DONE and out.exists():
                out.unlink(missing_ok=True)
            self.q.put(("done", iid, state, " ".join(tail[-2:])))
        self.q.put(("end",))

    def stop(self):
        self.stop_flag = True
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()

    def poll(self):
        try:
            while True:
                m = self.q.get_nowait()
                if m[0] == "prog":
                    self.tree.set(m[1], "st", RUN)
                    self.tree.set(m[1], "pct", f"{m[2]}%")
                elif m[0] == "done":
                    self.tree.set(m[1], "st", m[2])
                    self.tree.set(m[1], "pct", "100%" if m[2] == DONE else "")
                    self.done += 1
                    self.pbar["value"] = self.done / self.total * 100
                    if m[2] == FAIL:
                        self.msg.config(text=f"فشل: {m[3][:110]}")
                else:
                    self.running = False
                    self.start_btn.config(state="normal")
                    self.stop_btn.config(state="disabled")
                    ok = sum(self.tree.set(i, "st") == DONE for i in self.items)
                    self.msg.config(text=f"انتهى: {ok} من {len(self.items)} تم بنجاح")
        except queue.Empty:
            pass
        self.root.after(100, self.poll)


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
