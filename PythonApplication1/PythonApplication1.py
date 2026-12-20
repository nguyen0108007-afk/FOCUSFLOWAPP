import json
import os
import random
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from datetime import datetime, timedelta

DATA_FILE = "focusflow_data.json"

DEFAULT_DATA = {
    "tasks": [
        {"title": "Ôn tập chương Laplace & mạch quá độ", "minutes": 45, "done": False, "priority": 1, "date": datetime.now().strftime("%Y-%m-%d")},
        {"title": "Hoàn thiện báo cáo giữa kỳ FocusFlow", "minutes": 30, "done": False, "priority": 2, "date": datetime.now().strftime("%Y-%m-%d")},
        {"title": "Đọc tài liệu tiếng Anh chuyên ngành", "minutes": 25, "done": False, "priority": 3, "date": datetime.now().strftime("%Y-%m-%d")},
    ],
    "blocked_apps": ["Facebook", "TikTok", "Zalo"],
    "pomodoro_sessions": 0,
}


def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return json.loads(json.dumps(DEFAULT_DATA))


def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def ai_split_task(text):
    """Tách đề bài/lịch thi thành 3-4 bước nhỏ (bản demo offline, có thể gắn Gemini API sau)."""
    text_clean = text.strip()
    if not text_clean:
        return []
    short_name = text_clean if len(text_clean) <= 36 else text_clean[:33] + "..."
    lower = text_clean.lower()

    if any(k in lower for k in ["thi", "ôn", "kiểm tra", "giữa kỳ", "cuối kỳ"]):
        return [
            (f"Tổng hợp đề cương & công thức: {short_name}", 20),
            (f"Xem lại bài tập mẫu trọng tâm: {short_name}", 30),
            (f"Làm thử 1 đề bấm giờ: {short_name}", 45),
            (f"Chữa lỗi sai & ghi chú mẹo nhớ: {short_name}", 20),
        ]
    if any(k in lower for k in ["báo cáo", "slide", "thuyết trình", "tiểu luận"]):
        return [
            (f"Lập dàn ý chính cho: {short_name}", 15),
            (f"Thu thập số liệu & tài liệu: {short_name}", 30),
            (f"Viết nội dung / thiết kế slide: {short_name}", 45),
            (f"Rà soát lỗi & tập trình bày: {short_name}", 20),
        ]
    return [
        (f"Đọc hiểu yêu cầu & gạch ý chính: {short_name}", 10),
        (f"Tìm ví dụ / tài liệu tham khảo: {short_name}", 20),
        (f"Thực hiện phần cốt lõi: {short_name}", 35),
        (f"Kiểm tra lại & hoàn thiện: {short_name}", 15),
    ]


class FocusFlowApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("FocusFlow — Nhóm 2 (MVP Python)")
        self.geometry("820x580")
        self.minsize(740, 520)
        self.configure(bg="#F8FAFC")

        self.data = load_data()

        # Pomodoro state
        self.timer_running = False
        self.is_break = False
        self.demo_mode = tk.BooleanVar(value=False)
        self.remaining_seconds = 25 * 60
        self.timer_job = None

        # Study room state
        self.in_room = False
        self.room_seconds = 0
        self.room_job = None
        self.peers = [
            {"name": "Minh (bạn)", "status": "Chưa vào phòng", "mins": 0, "you": True},
            {"name": "Hải An", "status": "Đang tập trung", "mins": 38, "you": False},
            {"name": "Đức Bình", "status": "Đang tập trung", "mins": 22, "you": False},
            {"name": "Thanh Tâm", "status": "Nghỉ giải lao 5p", "mins": 50, "you": False},
        ]

        self._setup_styles()
        self._build_header()
        self._build_tabs()
        self.refresh_widget_and_review()

    def _setup_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TNotebook", background="#F8FAFC", borderwidth=0)
        style.configure("TNotebook.Tab", font=("Arial", 10, "bold"), padding=[14, 8], background="#E2E8F0", foreground="#1E3A5F")
        style.map("TNotebook.Tab", background=[("selected", "#1E3A5F")], foreground=[("selected", "#FFFFFF")])
        style.configure("TFrame", background="#F8FAFC")

    def _build_header(self):
        hdr = tk.Frame(self, bg="#1E3A5F", height=58)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Label(hdr, text="FOCUSFLOW", font=("Arial", 16, "bold"), fg="#FFFFFF", bg="#1E3A5F").pack(side="left", padx=18)
        tk.Label(hdr, text="Lập lịch < 1 phút bằng AI & Chống xao nhãng cho sinh viên", font=("Arial", 10), fg="#CBD5E1", bg="#1E3A5F").pack(side="left")
        self.session_lbl = tk.Label(hdr, text=f"Phiên Pomodoro: {self.data.get('pomodoro_sessions', 0)}", font=("Arial", 9, "bold"), fg="#FEF3C7", bg="#1E3A5F")
        self.session_lbl.pack(side="right", padx=18)

    def _build_tabs(self):
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=12, pady=10)

        self.tab_ai = ttk.Frame(self.nb)
        self.tab_pomo = ttk.Frame(self.nb)
        self.tab_widget = ttk.Frame(self.nb)
        self.tab_room = ttk.Frame(self.nb)

        self.nb.add(self.tab_ai, text="1. AI Task Split")
        self.nb.add(self.tab_pomo, text="2. Pomodoro & Blocker")
        self.nb.add(self.tab_widget, text="3. Widget 7h & Review 22h")
        self.nb.add(self.tab_room, text="4. Virtual Study Room")

        self._build_ai_tab()
        self._build_pomo_tab()
        self._build_widget_tab()
        self._build_room_tab()

    # ---------- TAB 1: AI TASK SPLIT ----------
    def _build_ai_tab(self):
        f = self.tab_ai
        tk.Label(f, text="Nhập đề bài / lịch thi (mô phỏng quét ảnh AI < 60s):", font=("Arial", 10, "bold"), bg="#F8FAFC", fg="#1E3A5F").pack(anchor="w", padx=14, pady=(12, 4))

        self.input_text = tk.Text(f, height=3, font=("Arial", 10), relief="solid", bd=1)
        self.input_text.pack(fill="x", padx=14)
        self.input_text.insert("1.0", "Ôn thi giữa kỳ môn Mạch điện (chương Laplace & mạch quá độ)")

        btn_row = tk.Frame(f, bg="#F8FAFC")
        btn_row.pack(fill="x", padx=14, pady=8)
        tk.Button(btn_row, text="Tách việc bằng AI", command=self.on_ai_split, bg="#2563EB", fg="white", font=("Arial", 10, "bold"), relief="flat", padx=14, pady=6).pack(side="left")
        tk.Button(btn_row, text="Thêm các bước vào lịch", command=self.on_add_split_tasks, bg="#0D9488", fg="white", font=("Arial", 10, "bold"), relief="flat", padx=14, pady=6).pack(side="left", padx=8)

        tk.Label(f, text="Kết quả chia nhỏ (3–4 bước):", font=("Arial", 10, "bold"), bg="#F8FAFC", fg="#334E68").pack(anchor="w", padx=14, pady=(6, 4))

        self.split_listbox = tk.Listbox(f, font=("Arial", 10), height=9, relief="solid", bd=1, selectbackground="#DBEAFE")
        self.split_listbox.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self.last_split = []

    def on_ai_split(self):
        raw = self.input_text.get("1.0", "end").strip()
        steps = ai_split_task(raw)
        if not steps:
            messagebox.showwarning("Thiếu nội dung", "Vui lòng nhập đề bài hoặc lịch thi trước khi tách.")
            return
        self.last_split = steps
        self.split_listbox.delete(0, "end")
        for idx, (title, mins) in enumerate(steps, 1):
            self.split_listbox.insert("end", f"  Bước {idx}: {title}  ({mins} phút)")

    def on_add_split_tasks(self):
        if not self.last_split:
            self.on_ai_split()
        if not self.last_split:
            return
        today = datetime.now().strftime("%Y-%m-%d")
        for title, mins in self.last_split:
            self.data["tasks"].append({
                "title": title, "minutes": mins, "done": False,
                "priority": len(self.data["tasks"]) + 1, "date": today
            })
        save_data(self.data)
        self.refresh_widget_and_review()
        messagebox.showinfo("Thành công", f"Đã thêm {len(self.last_split)} bước nhỏ vào lịch hôm nay!")

    # ---------- TAB 2: POMODORO & SMART APP BLOCKER ----------
    def _build_pomo_tab(self):
        f = self.tab_pomo
        top = tk.Frame(f, bg="#FFFFFF", bd=1, relief="solid")
        top.pack(fill="x", padx=14, pady=12)

        self.pomo_mode_lbl = tk.Label(top, text="PHIÊN TẬP TRUNG (POMODORO)", font=("Arial", 10, "bold"), fg="#2563EB", bg="#FFFFFF")
        self.pomo_mode_lbl.pack(pady=(14, 2))

        self.timer_lbl = tk.Label(top, text="25:00", font=("Arial", 44, "bold"), fg="#1E3A5F", bg="#FFFFFF")
        self.timer_lbl.pack(pady=4)

        self.blocker_status_lbl = tk.Label(top, text="Smart App Blocker: Đang tắt", font=("Arial", 10, "bold"), fg="#64748B", bg="#FFFFFF")
        self.blocker_status_lbl.pack(pady=(0, 10))

        ctrl = tk.Frame(top, bg="#FFFFFF")
        ctrl.pack(pady=(0, 12))
        self.start_btn = tk.Button(ctrl, text="Bắt đầu tập trung", command=self.toggle_timer, bg="#1E3A5F", fg="white", font=("Arial", 10, "bold"), relief="flat", padx=16, pady=6)
        self.start_btn.pack(side="left", padx=6)
        tk.Button(ctrl, text="Đặt lại", command=self.reset_timer, bg="#E2E8F0", fg="#1E293B", font=("Arial", 10), relief="flat", padx=14, pady=6).pack(side="left", padx=6)
        tk.Checkbutton(ctrl, text="Chế độ Demo nhanh (10s học / 5s nghỉ)", variable=self.demo_mode, command=self.reset_timer, bg="#FFFFFF", font=("Arial", 9)).pack(side="left", padx=12)

        # Blocked apps list
        bot = tk.Frame(f, bg="#F8FAFC")
        bot.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        tk.Label(bot, text="Danh sách ứng dụng bị khóa thông báo & truy cập khi chạy Pomodoro:", font=("Arial", 10, "bold"), bg="#F8FAFC", fg="#334E68").pack(anchor="w", pady=(2, 4))
        self.blocked_listbox = tk.Listbox(bot, font=("Arial", 10), height=5, relief="solid", bd=1)
        self.blocked_listbox.pack(fill="x")
        self._refresh_blocked_list()

        app_btn_row = tk.Frame(bot, bg="#F8FAFC")
        app_btn_row.pack(fill="x", pady=8)
        tk.Button(app_btn_row, text="+ Thêm app chặn", command=self.add_blocked_app, bg="#334E68", fg="white", font=("Arial", 9, "bold"), relief="flat", padx=10, pady=4).pack(side="left")
        tk.Button(app_btn_row, text="Mô phỏng bấm mở app bị chặn", command=self.simulate_open_blocked, bg="#DC2626", fg="white", font=("Arial", 9, "bold"), relief="flat", padx=10, pady=4).pack(side="left", padx=8)

    def _refresh_blocked_list(self):
        self.blocked_listbox.delete(0, "end")
        state = "ĐANG KHÓA" if (self.timer_running and not self.is_break) else "Sẵn sàng"
        for app in self.data["blocked_apps"]:
            self.blocked_listbox.insert("end", f"  • {app}  [{state}]")

    def toggle_timer(self):
        if self.timer_running:
            ans = messagebox.askyesno("Mở khóa khẩn cấp", "Phiên học chưa kết thúc. Bạn chắc chắn muốn dừng và mở khóa app?")
            if not ans:
                return
            self.timer_running = False
            if self.timer_job:
                self.after_cancel(self.timer_job)
            self.start_btn.config(text="Tiếp tục")
            self.blocker_status_lbl.config(text="Smart App Blocker: Đã tạm dừng", fg="#D97706")
            self._refresh_blocked_list()
        else:
            self.timer_running = True
            self.start_btn.config(text="Tạm dừng")
            if not self.is_break:
                self.blocker_status_lbl.config(text="Smart App Blocker: ĐANG KHÓA FB, TikTok, Zalo", fg="#DC2626")
            self._refresh_blocked_list()
            self._tick_timer()

    def _tick_timer(self):
        if not self.timer_running:
            return
        mins, secs = divmod(self.remaining_seconds, 60)
        self.timer_lbl.config(text=f"{mins:02d}:{secs:02d}")
        if self.remaining_seconds <= 0:
            if not self.is_break:
                self.data["pomodoro_sessions"] = self.data.get("pomodoro_sessions", 0) + 1
                save_data(self.data)
                self.session_lbl.config(text=f"Phiên Pomodoro: {self.data['pomodoro_sessions']}")
                self.is_break = True
                self.remaining_seconds = 5 if self.demo_mode.get() else 5 * 60
                self.pomo_mode_lbl.config(text="GIỜ NGHỈ GIẢI LAO", fg="#0D9488")
                self.blocker_status_lbl.config(text="Smart App Blocker: Đã mở khóa tạm thời", fg="#0D9488")
                self._refresh_blocked_list()
                messagebox.showinfo("Hoàn thành phiên học!", "Bạn đã hoàn thành 1 phiên tập trung. Nghỉ ngắn rồi tiếp tục nhé!")
            else:
                self.is_break = False
                self.remaining_seconds = 10 if self.demo_mode.get() else 25 * 60
                self.pomo_mode_lbl.config(text="PHIÊN TẬP TRUNG (POMODORO)", fg="#2563EB")
                self.blocker_status_lbl.config(text="Smart App Blocker: ĐANG KHÓA FB, TikTok, Zalo", fg="#DC2626")
                self._refresh_blocked_list()
        else:
            self.remaining_seconds -= 1
        self.timer_job = self.after(1000, self._tick_timer)

    def reset_timer(self):
        self.timer_running = False
        if self.timer_job:
            self.after_cancel(self.timer_job)
        self.is_break = False
        self.remaining_seconds = 10 if self.demo_mode.get() else 25 * 60
        mins, secs = divmod(self.remaining_seconds, 60)
        self.timer_lbl.config(text=f"{mins:02d}:{secs:02d}")
        self.pomo_mode_lbl.config(text="PHIÊN TẬP TRUNG (POMODORO)", fg="#2563EB")
        self.blocker_status_lbl.config(text="Smart App Blocker: Đang tắt", fg="#64748B")
        self.start_btn.config(text="Bắt đầu tập trung")
        self._refresh_blocked_list()

    def add_blocked_app(self):
        name = simpledialog.askstring("Thêm ứng dụng", "Nhập tên ứng dụng muốn chặn:")
        if name and name.strip() and name.strip() not in self.data["blocked_apps"]:
            self.data["blocked_apps"].append(name.strip())
            save_data(self.data)
            self._refresh_blocked_list()

    def simulate_open_blocked(self):
        if self.timer_running and not self.is_break:
            app = random.choice(self.data["blocked_apps"]) if self.data["blocked_apps"] else "Mạng xã hội"
            messagebox.showwarning("FocusFlow đang chặn!", f"Bạn đang trong phiên Pomodoro.\nỨng dụng '{app}' tạm thời bị khóa để giúp bạn tập trung!")
        else:
            messagebox.showinfo("Thông báo", "Chưa bật phiên Pomodoro nên ứng dụng không bị chặn.")

    # ---------- TAB 3: WIDGET 7H & REVIEW 5S (22H) ----------
    def _build_widget_tab(self):
        f = self.tab_widget

        wbox = tk.Frame(f, bg="#1E3A5F", bd=0)
        wbox.pack(fill="x", padx=14, pady=12)
        tk.Label(wbox, text="WIDGET MÀN HÌNH CHÍNH — TOP 3 VIỆC QUAN TRỌNG (7h00)", font=("Arial", 10, "bold"), fg="#FEF3C7", bg="#1E3A5F").pack(anchor="w", padx=14, pady=(10, 4))
        self.top3_lbl = tk.Label(wbox, text="", font=("Arial", 10), fg="#FFFFFF", bg="#1E3A5F", justify="left")
        self.top3_lbl.pack(anchor="w", padx=14, pady=(0, 10))

        sim_row = tk.Frame(f, bg="#F8FAFC")
        sim_row.pack(fill="x", padx=14, pady=(0, 8))
        tk.Button(sim_row, text="Mô phỏng thông báo 7h00 sáng", command=self.sim_7am_push, bg="#2563EB", fg="white", font=("Arial", 9, "bold"), relief="flat", padx=10, pady=5).pack(side="left")
        tk.Button(sim_row, text="Review 5s lúc 22h00 (Dời việc dở)", command=self.review_22h_reschedule, bg="#D97706", fg="white", font=("Arial", 9, "bold"), relief="flat", padx=10, pady=5).pack(side="left", padx=8)
        tk.Button(sim_row, text="Đánh dấu xong mục đã chọn", command=self.mark_task_done, bg="#0D9488", fg="white", font=("Arial", 9, "bold"), relief="flat", padx=10, pady=5).pack(side="left")

        tk.Label(f, text="Danh sách công việc hiện tại:", font=("Arial", 10, "bold"), bg="#F8FAFC", fg="#334E68").pack(anchor="w", padx=14, pady=(4, 4))
        self.tasks_listbox = tk.Listbox(f, font=("Arial", 10), height=10, relief="solid", bd=1)
        self.tasks_listbox.pack(fill="both", expand=True, padx=14, pady=(0, 14))

    def refresh_widget_and_review(self):
        pending = [t for t in self.data["tasks"] if not t["done"]]
        top3 = pending[:3]
        if top3:
            txt = "\n".join([f"  {i+1}. {t['title']} ({t['minutes']}p) — [{t['date']}]" for i, t in enumerate(top3)])
        else:
            txt = "  Tuyệt vời! Bạn đã hoàn thành hết các việc trong danh sách."
        self.top3_lbl.config(text=txt)

        self.tasks_listbox.delete(0, "end")
        for t in self.data["tasks"]:
            mark = "✔" if t["done"] else "○"
            self.tasks_listbox.insert("end", f"  {mark} {t['title']} ({t['minutes']}p)  —  {t['date']}")

    def mark_task_done(self):
        sel = self.tasks_listbox.curselection()
        if not sel:
            messagebox.showinfo("Chọn công việc", "Hãy bấm chọn 1 công việc trong danh sách trước.")
            return
        idx = sel[0]
        self.data["tasks"][idx]["done"] = not self.data["tasks"][idx]["done"]
        save_data(self.data)
        self.refresh_widget_and_review()

    def sim_7am_push(self):
        pending = [t for t in self.data["tasks"] if not t["done"]][:3]
        if not pending:
            msg = "Chào buổi sáng! Hôm nay bạn chưa có việc tồn đọng nào."
        else:
            lines = "\n".join([f"• {t['title']} ({t['minutes']}p)" for t in pending])
            msg = f"Chào buổi sáng! Top 3 việc quan trọng hôm nay:\n\n{lines}"
        messagebox.showinfo("Push Notification — 07:00", msg)

    def review_22h_reschedule(self):
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        undone = [t for t in self.data["tasks"] if not t["done"]]
        if not undone:
            messagebox.showinfo("Review 22h00", "Bạn đã xong hết việc hôm nay. Ngủ ngon nhé!")
            return
        ans = messagebox.askyesno(
            "Review 5 giây — 22:00",
            f"Bạn còn {len(undone)} việc chưa xong.\nTự động dời tất cả sang ngày mai ({tomorrow})?"
        )
        if ans:
            for t in undone:
                t["date"] = tomorrow
            save_data(self.data)
            self.refresh_widget_and_review()
            messagebox.showinfo("Đã dời lịch", f"Đã tự động dời {len(undone)} việc sang ngày {tomorrow}.")

    # ---------- TAB 4: VIRTUAL STUDY ROOM ----------
    def _build_room_tab(self):
        f = self.tab_room
        top = tk.Frame(f, bg="#F8FAFC")
        top.pack(fill="x", padx=14, pady=12)
        tk.Label(top, text="Phòng học chung: #FocusFlow-SEEE", font=("Arial", 12, "bold"), fg="#1E3A5F", bg="#F8FAFC").pack(side="left")
        self.room_btn = tk.Button(top, text="Vào phòng học", command=self.toggle_room, bg="#0D9488", fg="white", font=("Arial", 10, "bold"), relief="flat", padx=14, pady=5)
        self.room_btn.pack(side="right")
        tk.Button(top, text="Gửi cổ vũ", command=self.send_cheer, bg="#2563EB", fg="white", font=("Arial", 10, "bold"), relief="flat", padx=12, pady=5).pack(side="right", padx=8)

        self.room_listbox = tk.Listbox(f, font=("Arial", 11), height=9, relief="solid", bd=1)
        self.room_listbox.pack(fill="both", expand=True, padx=14, pady=(0, 8))
        self.cheer_lbl = tk.Label(f, text="Trạng thái: Bạn chưa tham gia phòng học.", font=("Arial", 10, "italic"), fg="#475569", bg="#F8FAFC")
        self.cheer_lbl.pack(anchor="w", padx=14, pady=(0, 12))
        self._refresh_room()

    def _refresh_room(self):
        self.room_listbox.delete(0, "end")
        for p in self.peers:
            self.room_listbox.insert("end", f"  • {p['name']:<16} |  {p['status']:<18} |  Tích lũy: {p['mins']} phút")

    def toggle_room(self):
        self.in_room = not self.in_room
        if self.in_room:
            self.peers[0]["status"] = "Đang tập trung"
            self.room_btn.config(text="Rời phòng", bg="#DC2626")
            self.cheer_lbl.config(text="Bạn đã vào phòng #FocusFlow-SEEE. Cùng tập trung nhé!")
            self._tick_room()
        else:
            self.peers[0]["status"] = "Chưa vào phòng"
            self.room_btn.config(text="Vào phòng học", bg="#0D9488")
            self.cheer_lbl.config(text="Bạn đã rời phòng học.")
            if self.room_job:
                self.after_cancel(self.room_job)
        self._refresh_room()

    def _tick_room(self):
        if not self.in_room:
            return
        self.room_seconds += 1
        if self.room_seconds % 60 == 0:
            self.peers[0]["mins"] += 1
            self._refresh_room()
        self.room_job = self.after(1000, self._tick_room)

    def send_cheer(self):
        if not self.in_room:
            messagebox.showinfo("Thông báo", "Hãy vào phòng học trước khi gửi cổ vũ.")
            return
        self.cheer_lbl.config(text="Bạn đã gửi một lượt cổ vũ im lặng cho cả phòng!")


if __name__ == "__main__":
    app = FocusFlowApp()
    app.mainloop()

