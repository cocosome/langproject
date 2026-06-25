import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading
import requests
import xml.etree.ElementTree as ET
import pandas as pd
from datetime import datetime
from dotenv import load_dotenv
import os

load_dotenv()
SERVICE_KEY = os.getenv("KIPRIS_SERVICE_KEY")

API_URL = "http://plus.kipris.or.kr/kipo-api/kipi/patUtiModInfoSearchSevice/getWordSearch"


def fetch_patents(keyword, page, rows=10):
    params = {
        "word": keyword,
        "docsStart": (page - 1) * rows + 1,
        "docsCount": rows,
        "ServiceKey": SERVICE_KEY,
    }
    resp = requests.get(API_URL, params=params, timeout=15)
    resp.raise_for_status()
    return resp.content


def parse_patents(xml_bytes):
    root = ET.fromstring(xml_bytes)
    body = root.find(".//body")
    if body is None:
        return [], 0

    total_el = root.find(".//totalCount")
    total = int(total_el.text) if total_el is not None else 0

    items = []
    for item in body.iter("item"):
        def get(tag):
            el = item.find(tag)
            return el.text.strip() if el is not None and el.text else ""

        items.append({
            "출원번호": get("applicationNumber"),
            "발명의명칭": get("inventionTitle"),
            "출원인": get("applicantName"),
            "출원일": get("applicationDate"),
            "등록번호": get("registerNumber"),
            "등록일": get("registerDate"),
            "공개번호": get("openNumber"),
            "공개일": get("openDate"),
            "IPC분류": get("ipcNumber"),
            "대리인": get("agentName"),
            "법적상태": get("registerStatus"),
        })
    return items, total


class KiprisApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("KIPRIS 특허 검색")
        self.geometry("1100x700")
        self.resizable(True, True)

        self.all_results = []
        self.current_page = 1
        self.total_count = 0
        self.rows_per_page = 20
        self._build_ui()

    def _build_ui(self):
        # 검색 영역
        search_frame = ttk.Frame(self, padding=10)
        search_frame.pack(fill="x")

        ttk.Label(search_frame, text="키워드:").pack(side="left")
        self.keyword_var = tk.StringVar()
        entry = ttk.Entry(search_frame, textvariable=self.keyword_var, width=30)
        entry.pack(side="left", padx=(5, 10))
        entry.bind("<Return>", lambda e: self._start_search())

        ttk.Label(search_frame, text="수집 건수:").pack(side="left")
        self.count_var = tk.StringVar(value="100")
        ttk.Entry(search_frame, textvariable=self.count_var, width=6).pack(side="left", padx=(5, 10))

        self.search_btn = ttk.Button(search_frame, text="검색", command=self._start_search)
        self.search_btn.pack(side="left", padx=5)

        ttk.Button(search_frame, text="엑셀 저장", command=self._save_excel).pack(side="left", padx=5)

        # 상태 표시줄
        self.status_var = tk.StringVar(value="키워드를 입력하고 검색 버튼을 누르세요.")
        ttk.Label(self, textvariable=self.status_var, anchor="w", foreground="gray").pack(fill="x", padx=10)

        # 진행 바
        self.progress = ttk.Progressbar(self, mode="determinate")
        self.progress.pack(fill="x", padx=10, pady=(0, 5))

        # 결과 테이블
        cols = ["출원번호", "발명의명칭", "출원인", "출원일", "등록번호", "등록일", "IPC분류", "법적상태"]
        frame = ttk.Frame(self)
        frame.pack(fill="both", expand=True, padx=10, pady=5)

        self.tree = ttk.Treeview(frame, columns=cols, show="headings", selectmode="browse")
        widths = [110, 320, 120, 90, 110, 90, 100, 80]
        for col, w in zip(cols, widths):
            self.tree.heading(col, text=col)
            self.tree.column(col, width=w, anchor="w")

        vsb = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        vsb.pack(side="right", fill="y")
        hsb.pack(side="bottom", fill="x")
        self.tree.pack(fill="both", expand=True)

        # 하단 정보
        bottom = ttk.Frame(self, padding=(10, 2))
        bottom.pack(fill="x")
        self.result_label = ttk.Label(bottom, text="")
        self.result_label.pack(side="left")

    def _start_search(self):
        keyword = self.keyword_var.get().strip()
        if not keyword:
            messagebox.showwarning("입력 오류", "키워드를 입력하세요.")
            return
        try:
            max_count = int(self.count_var.get())
            if max_count < 1:
                raise ValueError
        except ValueError:
            messagebox.showwarning("입력 오류", "수집 건수는 1 이상의 정수로 입력하세요.")
            return

        self.search_btn.config(state="disabled")
        self.all_results.clear()
        for row in self.tree.get_children():
            self.tree.delete(row)
        self.status_var.set("검색 중...")
        self.progress["value"] = 0

        threading.Thread(target=self._collect, args=(keyword, max_count), daemon=True).start()

    def _collect(self, keyword, max_count):
        rows_per_req = 10
        page = 1
        collected = 0

        try:
            # 첫 요청으로 전체 건수 파악
            xml = fetch_patents(keyword, page, rows_per_req)
            items, total = parse_patents(xml)
            if total == 0:
                self.after(0, lambda: self._finish(collected, keyword, no_result=True))
                return

            limit = min(max_count, total)
            self.after(0, lambda: self.progress.configure(maximum=limit))

            self.all_results.extend(items)
            collected += len(items)
            self.after(0, lambda c=collected: self._update_ui(items, c, limit))

            page += 1
            while collected < limit:
                remaining = limit - collected
                fetch = min(rows_per_req, remaining)
                xml = fetch_patents(keyword, page, fetch)
                items, _ = parse_patents(xml)
                if not items:
                    break
                self.all_results.extend(items)
                collected += len(items)
                self.after(0, lambda it=items, c=collected: self._update_ui(it, c, limit))
                page += 1

            self.after(0, lambda: self._finish(collected, keyword))

        except Exception as e:
            self.after(0, lambda: self._on_error(str(e)))

    def _update_ui(self, items, collected, limit):
        for item in items:
            self.tree.insert("", "end", values=[item.get(c, "") for c in
                ["출원번호", "발명의명칭", "출원인", "출원일", "등록번호", "등록일", "IPC분류", "법적상태"]])
        self.progress["value"] = collected
        self.status_var.set(f"수집 중... {collected}/{limit}건")

    def _finish(self, collected, keyword, no_result=False):
        self.search_btn.config(state="normal")
        if no_result:
            self.status_var.set("검색 결과가 없습니다.")
            self.result_label.config(text="")
        else:
            self.status_var.set(f"완료: '{keyword}' 검색 결과 {collected}건 수집")
            self.result_label.config(text=f"총 {collected}건")

    def _on_error(self, msg):
        self.search_btn.config(state="normal")
        self.status_var.set(f"오류 발생: {msg}")
        messagebox.showerror("API 오류", f"특허 데이터 수집 중 오류가 발생했습니다.\n\n{msg}")

    def _save_excel(self):
        if not self.all_results:
            messagebox.showwarning("저장 오류", "저장할 데이터가 없습니다. 먼저 검색하세요.")
            return

        keyword = self.keyword_var.get().strip() or "특허검색"
        default_name = f"{keyword}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        path = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel 파일", "*.xlsx")],
            initialfile=default_name,
        )
        if not path:
            return

        df = pd.DataFrame(self.all_results)
        df.to_excel(path, index=False)
        messagebox.showinfo("저장 완료", f"{len(self.all_results)}건이 저장되었습니다.\n{path}")


if __name__ == "__main__":
    app = KiprisApp()
    app.mainloop()
