"""Desktop GUI for video copy extraction."""

from __future__ import annotations

import threading
import traceback
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from . import APP_NAME, __version__
from .checks import (
    DEFAULT_WHISPER_MODEL,
    WHISPER_MODEL_CHOICES,
    WHISPER_MODEL_SIZE_HINT,
    check_ffmpeg,
    first_run_model_notice,
    format_blocking_summary,
    run_startup_checks,
    whisper_model_tip,
)
from .media import default_output_dir
from .pipeline import VideoResult, process_batch

# Visual system: cool stone + ink + forest teal (avoid purple / cream AI defaults)
C_BG = "#E9EEF2"
C_SURFACE = "#F7FAFC"
C_SURFACE_2 = "#FFFFFF"
C_INK = "#14213D"
C_MUTED = "#5C6B7A"
C_LINE = "#D0D8E0"
C_ACCENT = "#0B6E4F"
C_ACCENT_HOVER = "#095C42"
C_ACCENT_SOFT = "#D8EDE4"
C_DANGER = "#9B2C2C"
C_DANGER_SOFT = "#F5E0E0"
C_GHOST = "#E2E8EE"
C_GHOST_HOVER = "#D3DBE4"
C_LIST_IDLE = "#F0F4F7"
C_LIST_SEL = "#0B6E4F"


def _font(size: int, weight: str = "normal") -> ctk.CTkFont:
    # Prefer Chinese UI fonts on macOS / Windows
    for family in ("PingFang SC", "Hiragino Sans GB", "Microsoft YaHei UI", "Noto Sans CJK SC"):
        try:
            return ctk.CTkFont(family=family, size=size, weight=weight)
        except Exception:
            continue
    return ctk.CTkFont(size=size, weight=weight)


class App(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title(f"{APP_NAME}")
        self.geometry("1040x720")
        self.minsize(900, 620)
        self.configure(fg_color=C_BG)

        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("green")

        self.input_path = ctk.StringVar(value="")
        self.output_path = ctk.StringVar(value=str(default_output_dir()))
        self.fmt_xlsx = ctk.BooleanVar(value=True)
        self.fmt_txt = ctk.BooleanVar(value=False)
        self.fmt_json = ctk.BooleanVar(value=False)
        self.fmt_csv = ctk.BooleanVar(value=False)
        self.model_size = ctk.StringVar(value=DEFAULT_WHISPER_MODEL)
        self.model_tip = ctk.StringVar(value=whisper_model_tip(DEFAULT_WHISPER_MODEL))
        self.status_text = ctk.StringVar(value="就绪")
        self.progress_value = ctk.DoubleVar(value=0.0)

        self._results: list[VideoResult] = []
        self._batch_dir: Path | None = None
        self._worker: threading.Thread | None = None
        self._stop = False
        self._ffmpeg_ok = True
        self._downloading = False
        self._selected_index: int | None = None
        self._list_buttons: list[ctk.CTkButton] = []

        self._build()
        self.after(200, self._startup_checks)

    def _startup_checks(self) -> None:
        items = run_startup_checks(model_size=self.model_size.get())
        blocked = format_blocking_summary(items)
        if blocked:
            self._ffmpeg_ok = False
            self.start_btn.configure(state="disabled")
            self.status_text.set("环境检查未通过：缺少 ffmpeg")
            messagebox.showerror(
                f"{APP_NAME} — 无法启动提取",
                "应用一般已内置运行环境，无需另行安装 Python。\n"
                "但当前检测到关键组件缺失：\n\n" + blocked,
            )
            return

        self._ffmpeg_ok = True
        self.start_btn.configure(state="normal")
        notice = first_run_model_notice(items)
        if notice:
            hint = WHISPER_MODEL_SIZE_HINT.get(self.model_size.get(), "")
            self.status_text.set(
                f"首次使用需联网下载模型（当前 {self.model_size.get()} {hint}）"
            )
            messagebox.showinfo(
                f"{APP_NAME} — 首次使用提示",
                "说明：\n"
                "· 本软件已自带运行环境，一般不必再安装 Python / 依赖。\n"
                "· 口播模型按你选择的大小首次联网下载，之后可离线。\n"
                "· 换用更大模型时会再下载对应体积。\n\n"
                + notice,
            )
        else:
            self.status_text.set(
                f"环境就绪 · Whisper {self.model_size.get()} · 选择视频后开始提取"
            )

    def _build(self) -> None:
        # —— Header ——
        header = ctk.CTkFrame(self, fg_color=C_SURFACE, corner_radius=0, border_width=0)
        header.pack(fill="x")
        header_inner = ctk.CTkFrame(header, fg_color="transparent")
        header_inner.pack(fill="x", padx=28, pady=(22, 18))

        ctk.CTkLabel(
            header_inner,
            text=APP_NAME,
            font=_font(28, "bold"),
            text_color=C_INK,
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            header_inner,
            text="本地提取口播与画面花字 · 批量汇总导出",
            font=_font(13),
            text_color=C_MUTED,
            anchor="w",
        ).pack(anchor="w", pady=(4, 0))
        ctk.CTkLabel(
            header_inner,
            text=f"v{__version__}",
            font=_font(11),
            text_color=C_MUTED,
            anchor="e",
        ).place(relx=1.0, rely=0.0, anchor="ne")

        accent_bar = ctk.CTkFrame(self, fg_color=C_ACCENT, height=3, corner_radius=0)
        accent_bar.pack(fill="x")

        # —— Controls ——
        shell = ctk.CTkFrame(self, fg_color="transparent")
        shell.pack(fill="both", expand=True, padx=24, pady=18)

        controls = ctk.CTkFrame(
            shell,
            fg_color=C_SURFACE,
            corner_radius=14,
            border_width=1,
            border_color=C_LINE,
        )
        controls.pack(fill="x", pady=(0, 14))
        cpad = ctk.CTkFrame(controls, fg_color="transparent")
        cpad.pack(fill="x", padx=20, pady=16)

        # Input row
        ctk.CTkLabel(
            cpad, text="输入", font=_font(12), text_color=C_MUTED, anchor="w"
        ).grid(row=0, column=0, sticky="w")
        self.input_entry = ctk.CTkEntry(
            cpad,
            textvariable=self.input_path,
            height=36,
            corner_radius=8,
            border_color=C_LINE,
            fg_color=C_SURFACE_2,
            text_color=C_INK,
            font=_font(13),
            placeholder_text="视频文件或文件夹路径",
        )
        self.input_entry.grid(row=1, column=0, sticky="ew", padx=(0, 8), pady=(2, 10))
        self._ghost_btn(cpad, "选文件", self._pick_file).grid(
            row=1, column=1, padx=3, pady=(2, 10)
        )
        self._ghost_btn(cpad, "选文件夹", self._pick_dir).grid(
            row=1, column=2, padx=3, pady=(2, 10)
        )

        # Output row
        ctk.CTkLabel(
            cpad, text="输出目录", font=_font(12), text_color=C_MUTED, anchor="w"
        ).grid(row=2, column=0, sticky="w")
        self.output_entry = ctk.CTkEntry(
            cpad,
            textvariable=self.output_path,
            height=36,
            corner_radius=8,
            border_color=C_LINE,
            fg_color=C_SURFACE_2,
            text_color=C_INK,
            font=_font(13),
        )
        self.output_entry.grid(row=3, column=0, sticky="ew", padx=(0, 8), pady=(2, 10))
        self._ghost_btn(cpad, "浏览", self._pick_out).grid(
            row=3, column=1, columnspan=2, sticky="ew", padx=3, pady=(2, 10)
        )

        cpad.grid_columnconfigure(0, weight=1)

        # Formats
        ctk.CTkLabel(
            cpad, text="导出格式", font=_font(12), text_color=C_MUTED, anchor="w"
        ).grid(row=4, column=0, sticky="w", pady=(4, 0))
        fmt_row = ctk.CTkFrame(cpad, fg_color="transparent")
        fmt_row.grid(row=5, column=0, columnspan=3, sticky="w", pady=(4, 10))
        for text, var in (
            ("Excel", self.fmt_xlsx),
            ("文本 TXT", self.fmt_txt),
            ("JSON", self.fmt_json),
            ("CSV", self.fmt_csv),
        ):
            ctk.CTkCheckBox(
                fmt_row,
                text=text,
                variable=var,
                font=_font(13),
                text_color=C_INK,
                fg_color=C_ACCENT,
                hover_color=C_ACCENT_HOVER,
                border_color=C_LINE,
                checkmark_color="#FFFFFF",
            ).pack(side="left", padx=(0, 18))

        # Whisper model
        ctk.CTkLabel(
            cpad, text="口播模型", font=_font(12), text_color=C_MUTED, anchor="w"
        ).grid(row=6, column=0, sticky="w", pady=(2, 0))
        model_row = ctk.CTkFrame(cpad, fg_color="transparent")
        model_row.grid(row=7, column=0, columnspan=3, sticky="ew", pady=(4, 12))
        self.model_menu = ctk.CTkOptionMenu(
            model_row,
            variable=self.model_size,
            values=list(WHISPER_MODEL_CHOICES),
            command=self._on_model_changed,
            width=140,
            height=34,
            corner_radius=8,
            font=_font(13),
            fg_color=C_SURFACE_2,
            button_color=C_GHOST,
            button_hover_color=C_GHOST_HOVER,
            text_color=C_INK,
            dropdown_fg_color=C_SURFACE_2,
            dropdown_hover_color=C_ACCENT_SOFT,
            dropdown_text_color=C_INK,
        )
        self.model_menu.pack(side="left")
        tip_col = ctk.CTkFrame(model_row, fg_color="transparent")
        tip_col.pack(side="left", fill="x", expand=True, padx=(12, 0))
        ctk.CTkLabel(
            tip_col,
            textvariable=self.model_tip,
            font=_font(12),
            text_color=C_ACCENT,
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            tip_col,
            text="首次选用会联网下载并缓存 · 越大越准越慢",
            font=_font(11),
            text_color=C_MUTED,
            anchor="w",
        ).pack(anchor="w", pady=(2, 0))

        # Actions
        act = ctk.CTkFrame(cpad, fg_color="transparent")
        act.grid(row=8, column=0, columnspan=3, sticky="ew")
        self.start_btn = ctk.CTkButton(
            act,
            text="开始提取",
            command=self._start,
            height=40,
            width=140,
            corner_radius=8,
            font=_font(15, "bold"),
            fg_color=C_ACCENT,
            hover_color=C_ACCENT_HOVER,
            text_color="#FFFFFF",
        )
        self.start_btn.pack(side="left")
        self.open_btn = ctk.CTkButton(
            act,
            text="打开结果",
            command=self._open_results,
            state="disabled",
            height=40,
            width=110,
            corner_radius=8,
            font=_font(13),
            fg_color=C_GHOST,
            hover_color=C_GHOST_HOVER,
            text_color=C_INK,
        )
        self.open_btn.pack(side="left", padx=(10, 0))
        ctk.CTkButton(
            act,
            text="环境自检",
            command=self._startup_checks,
            height=40,
            width=100,
            corner_radius=8,
            font=_font(13),
            fg_color="transparent",
            hover_color=C_GHOST,
            text_color=C_MUTED,
            border_width=1,
            border_color=C_LINE,
        ).pack(side="right")

        # Progress
        prog_wrap = ctk.CTkFrame(cpad, fg_color="transparent")
        prog_wrap.grid(row=9, column=0, columnspan=3, sticky="ew", pady=(14, 0))
        self.progress = ctk.CTkProgressBar(
            prog_wrap,
            height=6,
            corner_radius=3,
            progress_color=C_ACCENT,
            fg_color=C_GHOST,
        )
        self.progress.pack(fill="x")
        self.progress.set(0)
        ctk.CTkLabel(
            prog_wrap,
            textvariable=self.status_text,
            font=_font(12),
            text_color=C_MUTED,
            anchor="w",
        ).pack(fill="x", pady=(8, 0))

        # —— Results ——
        body = ctk.CTkFrame(shell, fg_color="transparent")
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        left = ctk.CTkFrame(
            body,
            fg_color=C_SURFACE,
            corner_radius=14,
            border_width=1,
            border_color=C_LINE,
            width=280,
        )
        left.grid(row=0, column=0, sticky="nsw", padx=(0, 12))
        left.grid_propagate(False)
        ctk.CTkLabel(
            left,
            text="视频列表",
            font=_font(14, "bold"),
            text_color=C_INK,
            anchor="w",
        ).pack(anchor="w", padx=16, pady=(14, 6))
        self.list_frame = ctk.CTkScrollableFrame(
            left,
            width=248,
            fg_color="transparent",
            scrollbar_button_color=C_LINE,
            scrollbar_button_hover_color=C_MUTED,
        )
        self.list_frame.pack(fill="both", expand=True, padx=10, pady=(0, 12))

        right = ctk.CTkFrame(
            body,
            fg_color=C_SURFACE,
            corner_radius=14,
            border_width=1,
            border_color=C_LINE,
        )
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=1)
        right.grid_rowconfigure(3, weight=1)

        head = ctk.CTkFrame(right, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 4))
        ctk.CTkLabel(
            head, text="口播文案", font=_font(14, "bold"), text_color=C_INK
        ).pack(side="left")
        self._ghost_btn(head, "复制全部", self._copy_all, width=84).pack(
            side="right", padx=(6, 0)
        )
        self._ghost_btn(head, "复制口播", self._copy_speech, width=84).pack(side="right")

        self.speech_box = ctk.CTkTextbox(
            right,
            corner_radius=10,
            border_width=1,
            border_color=C_LINE,
            fg_color=C_SURFACE_2,
            text_color=C_INK,
            font=_font(13),
            scrollbar_button_color=C_LINE,
        )
        self.speech_box.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 10))

        head2 = ctk.CTkFrame(right, fg_color="transparent")
        head2.grid(row=2, column=0, sticky="ew", padx=16, pady=(4, 4))
        ctk.CTkLabel(
            head2, text="画面花字", font=_font(14, "bold"), text_color=C_INK
        ).pack(side="left")
        self._ghost_btn(head2, "复制花字", self._copy_overlays, width=84).pack(
            side="right"
        )

        self.overlay_box = ctk.CTkTextbox(
            right,
            corner_radius=10,
            border_width=1,
            border_color=C_LINE,
            fg_color=C_SURFACE_2,
            text_color=C_INK,
            font=_font(13),
            scrollbar_button_color=C_LINE,
        )
        self.overlay_box.grid(row=3, column=0, sticky="nsew", padx=16, pady=(0, 16))

    def _ghost_btn(
        self, parent, text: str, command, width: int = 88
    ) -> ctk.CTkButton:
        return ctk.CTkButton(
            parent,
            text=text,
            command=command,
            width=width,
            height=36,
            corner_radius=8,
            font=_font(13),
            fg_color=C_GHOST,
            hover_color=C_GHOST_HOVER,
            text_color=C_INK,
        )

    def _selected_formats(self) -> list[str]:
        formats = []
        if self.fmt_xlsx.get():
            formats.append("xlsx")
        if self.fmt_txt.get():
            formats.append("txt")
        if self.fmt_json.get():
            formats.append("json")
        if self.fmt_csv.get():
            formats.append("csv")
        return formats

    def _on_model_changed(self, _value: str | None = None) -> None:
        # Quiet re-check: update status only, avoid popup spam on every switch.
        model = self.model_size.get()
        self.model_tip.set(whisper_model_tip(model))
        items = run_startup_checks(model_size=model)
        blocked = format_blocking_summary(items)
        if blocked:
            self._ffmpeg_ok = False
            self.start_btn.configure(state="disabled")
            self.status_text.set("环境检查未通过：缺少 ffmpeg")
            return
        self._ffmpeg_ok = True
        self.start_btn.configure(state="normal")
        notice = first_run_model_notice(items)
        hint = WHISPER_MODEL_SIZE_HINT.get(model, "")
        if notice:
            self.status_text.set(f"已选 {model}（{hint}）· 首次使用需联网下载")
        else:
            self.status_text.set(f"环境就绪 · Whisper {model} · 选择视频后开始提取")

    def _pick_file(self) -> None:
        path = filedialog.askopenfilename(
            title="选择视频",
            filetypes=[
                ("视频", "*.mp4 *.mov *.mkv *.webm *.avi *.m4v"),
                ("全部", "*.*"),
            ],
        )
        if path:
            self.input_path.set(path)

    def _pick_dir(self) -> None:
        path = filedialog.askdirectory(title="选择视频文件夹")
        if path:
            self.input_path.set(path)

    def _pick_out(self) -> None:
        path = filedialog.askdirectory(title="选择输出目录")
        if path:
            self.output_path.set(path)

    def _start(self) -> None:
        if self._worker and self._worker.is_alive():
            messagebox.showinfo(APP_NAME, "正在处理中，请稍候。")
            return

        ff = check_ffmpeg()
        if not ff.ok:
            messagebox.showerror(f"{APP_NAME} — 缺少组件", ff.detail)
            self.start_btn.configure(state="disabled")
            return

        items = run_startup_checks(model_size=self.model_size.get())
        notice = first_run_model_notice(items)
        if notice:
            model = self.model_size.get()
            hint = WHISPER_MODEL_SIZE_HINT.get(model, "")
            ok = messagebox.askokcancel(
                f"{APP_NAME} — 需要下载模型",
                f"当前口播模型：{model}（{hint}）\n\n"
                "首次使用该模型需要联网下载；下载由软件自动完成，"
                "无需安装 Python。换其他模型时会再下载对应体积。\n\n"
                "确认网络正常后点「确定」继续；点「取消」则暂不开始。",
            )
            if not ok:
                return

        inp = self.input_path.get().strip()
        if not inp:
            messagebox.showwarning(APP_NAME, "请先选择视频或文件夹。")
            return
        formats = self._selected_formats()
        if not formats:
            messagebox.showwarning(APP_NAME, "请至少勾选一种导出格式。")
            return
        out = Path(self.output_path.get().strip() or str(default_output_dir()))
        model_size = self.model_size.get()
        self.start_btn.configure(state="disabled")
        self.open_btn.configure(state="disabled")
        self.model_menu.configure(state="disabled")
        self._results.clear()
        self._clear_list()
        self.speech_box.delete("1.0", "end")
        self.overlay_box.delete("1.0", "end")
        self.progress.set(0)
        self._downloading = True
        self.status_text.set(f"准备中…（Whisper {model_size}）")

        def work() -> None:
            try:
                results, batch_dir, written = process_batch(
                    Path(inp),
                    output_dir=out,
                    formats=formats,
                    model_size=model_size,
                    on_item_start=lambda i, t, p: self.after(
                        0, lambda i=i, t=t, p=p: self._on_start_item(i, t, p)
                    ),
                    on_item_done=lambda i, t, r: self.after(
                        0, lambda i=i, t=t, r=r: self._on_done_item(i, t, r)
                    ),
                    on_progress=lambda msg: self.after(
                        0, lambda msg=msg: self._on_status(msg)
                    ),
                    on_download_progress=lambda frac, msg: self.after(
                        0,
                        lambda frac=frac, msg=msg: self._on_download_progress(
                            frac, msg
                        ),
                    ),
                )
                self.after(0, lambda: self._on_finished(results, batch_dir, written))
            except FileNotFoundError as e:
                msg = str(e)
                self.after(0, lambda: self._on_failed_friendly(msg))
            except Exception as e:
                err = f"{e}\n{traceback.format_exc()}"
                self.after(0, lambda: self._on_failed(err))

        self._worker = threading.Thread(target=work, daemon=True)
        self._worker.start()

    def _on_status(self, msg: str) -> None:
        self.status_text.set(msg)

    def _on_download_progress(self, frac: float, msg: str) -> None:
        self._downloading = True
        self.progress.set(max(0.0, min(1.0, float(frac))))
        self.status_text.set(msg)

    def _on_start_item(self, i: int, total: int, path: Path) -> None:
        if self._downloading:
            self._downloading = False
        self.progress.set((i - 1) / max(total, 1))
        self.status_text.set(f"[{i}/{total}] {path.name}")

    def _on_done_item(self, i: int, total: int, result: VideoResult) -> None:
        self._downloading = False
        self._results.append(result)
        self._add_list_item(len(self._results) - 1, result)
        self.progress.set(i / max(total, 1))
        if self._selected_index is None and result.status == "ok":
            self._show_result(0)

    def _on_finished(
        self, results: list[VideoResult], batch_dir: Path, written: list[Path]
    ) -> None:
        self._results = results
        self._batch_dir = batch_dir
        self._downloading = False
        self.start_btn.configure(state="normal")
        self.open_btn.configure(state="normal")
        self.model_menu.configure(state="normal")
        self.progress.set(1)
        names = ", ".join(p.name for p in written) if written else "（无文件）"
        ok = sum(1 for r in results if r.status == "ok")
        self.status_text.set(f"完成 {ok}/{len(results)} · 已导出 {names}")
        if not self._list_buttons and results:
            self._clear_list()
            for i, r in enumerate(results):
                self._add_list_item(i, r)
        if results:
            self._show_result(0)

    def _on_failed_friendly(self, err: str) -> None:
        self._downloading = False
        self.start_btn.configure(state="normal")
        self.model_menu.configure(state="normal")
        self.status_text.set("失败：缺少组件")
        if "ffmpeg" in err.lower() or "ffprobe" in err.lower():
            messagebox.showerror(
                f"{APP_NAME} — 缺少 ffmpeg",
                check_ffmpeg().detail,
            )
        else:
            messagebox.showerror(APP_NAME, err[:800])

    def _on_failed(self, err: str) -> None:
        self._downloading = False
        self.start_btn.configure(state="normal")
        self.model_menu.configure(state="normal")
        self.status_text.set("失败")
        low = err.lower()
        if any(
            k in low
            for k in ("huggingface", "connection", "timed out", "urlopen", "offline")
        ):
            model = self.model_size.get()
            hint = WHISPER_MODEL_SIZE_HINT.get(model, "")
            messagebox.showerror(
                f"{APP_NAME} — 模型下载失败",
                f"首次使用口播模型 {model}（{hint}）需要联网下载。\n\n"
                "请检查网络后重试。若公司网络有拦截，可换手机热点再试一次。\n\n"
                f"技术信息：\n{err[:500]}",
            )
            return
        messagebox.showerror(APP_NAME, err[:800])

    def _clear_list(self) -> None:
        for b in self._list_buttons:
            b.destroy()
        self._list_buttons.clear()
        self._selected_index = None

    def _add_list_item(self, index: int, result: VideoResult) -> None:
        ok = result.status == "ok"
        mark = "●" if ok else "!"
        # Truncate long filenames for list
        name = result.filename
        if len(name) > 28:
            name = name[:12] + "…" + name[-12:]
        label = f"{mark}  {name}"

        def select(_i=index) -> None:
            self._show_result(_i)

        btn = ctk.CTkButton(
            self.list_frame,
            text=label,
            anchor="w",
            height=36,
            corner_radius=8,
            font=_font(12),
            fg_color=C_LIST_IDLE if ok else C_DANGER_SOFT,
            hover_color=C_ACCENT_SOFT if ok else "#EBD0D0",
            text_color=C_INK if ok else C_DANGER,
            command=select,
        )
        btn.pack(fill="x", pady=3)
        self._list_buttons.append(btn)

    def _refresh_list_selection(self) -> None:
        for i, btn in enumerate(self._list_buttons):
            r = self._results[i]
            ok = r.status == "ok"
            selected = i == self._selected_index
            if selected:
                btn.configure(
                    fg_color=C_LIST_SEL,
                    hover_color=C_ACCENT_HOVER,
                    text_color="#FFFFFF",
                )
            elif ok:
                btn.configure(
                    fg_color=C_LIST_IDLE,
                    hover_color=C_ACCENT_SOFT,
                    text_color=C_INK,
                )
            else:
                btn.configure(
                    fg_color=C_DANGER_SOFT,
                    hover_color="#EBD0D0",
                    text_color=C_DANGER,
                )

    def _show_result(self, index: int) -> None:
        if index < 0 or index >= len(self._results):
            return
        self._selected_index = index
        self._refresh_list_selection()
        r = self._results[index]
        self.speech_box.delete("1.0", "end")
        self.speech_box.insert("1.0", r.speech or "（无口播）")
        self.overlay_box.delete("1.0", "end")
        if r.overlays:
            lines = [f"{i}. {o.text}" for i, o in enumerate(r.overlays, start=1)]
            self.overlay_box.insert("1.0", "\n".join(lines))
        else:
            self.overlay_box.insert("1.0", "（无花字）")
        if r.status != "ok":
            self.status_text.set(f"{r.filename} 失败：{r.error}")

    def _copy_speech(self) -> None:
        text = self.speech_box.get("1.0", "end").strip()
        self.clipboard_clear()
        self.clipboard_append(text)
        self.status_text.set("已复制口播")

    def _copy_overlays(self) -> None:
        text = self.overlay_box.get("1.0", "end").strip()
        self.clipboard_clear()
        self.clipboard_append(text)
        self.status_text.set("已复制花字")

    def _copy_all(self) -> None:
        speech = self.speech_box.get("1.0", "end").strip()
        overlays = self.overlay_box.get("1.0", "end").strip()
        text = f"【口播】\n{speech}\n\n【花字】\n{overlays}"
        self.clipboard_clear()
        self.clipboard_append(text)
        self.status_text.set("已复制全部")

    def _open_results(self) -> None:
        if not self._batch_dir or not self._batch_dir.exists():
            messagebox.showinfo(APP_NAME, "还没有结果目录。")
            return
        import os
        import subprocess
        import sys

        path = str(self._batch_dir)
        if sys.platform == "darwin":
            subprocess.Popen(["open", path])
        elif sys.platform.startswith("win"):
            os.startfile(path)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", path])


def run() -> None:
    app = App()
    app.mainloop()
