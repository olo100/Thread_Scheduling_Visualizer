import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import json
import os
import random
from process import Process
from schedulers import fcfs, sjf_nonpreemptive, round_robin, srtf_preemptive, priority_nonpreemptive, priority_preemptive
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import tkinter.font as tkfont
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')

# using Process from process.py

# ---------- Metrics ----------
def compute_metrics(events, procs):
    # procs is list of Process objects with finish_time set (if available)
    finish = {}
    total_busy = 0
    for pid, start, dur in events:
        total_busy += dur
        finish[pid] = start + dur
    makespan = max((s+d) for (_,s,d) in events) if events else 0
    metrics = {}
    waiting_times = []
    turnaround_times = []
    for p in procs:
        ft = finish.get(p.pid, None)
        if ft is None: continue
        tat = ft - p.arrival
        wt = tat - p.burst
        turnaround_times.append(tat)
        waiting_times.append(wt)
    avg_wt = sum(waiting_times)/len(waiting_times) if waiting_times else 0
    avg_tat = sum(turnaround_times)/len(turnaround_times) if turnaround_times else 0
    cpu_util = (total_busy / makespan * 100) if makespan > 0 else 0
    throughput = len(turnaround_times) / makespan if makespan>0 else 0
    metrics = {"avg_wait": round(avg_wt,2), "avg_turnaround": round(avg_tat,2),
               "cpu_util": round(cpu_util,2), "throughput": round(throughput,3), "makespan": makespan}
    return metrics

# ---------- UI App ----------
class SchedulerApp:
    def __init__(self, root):
        self.root = root
        root.title("Thread Scheduler Visualizer")
        root.geometry("1000x650")
        # font size control: default
        self.font_size_var = tk.IntVar(value=28)
        # apply early so widget creation uses default fonts
        self.apply_font_size(self.font_size_var.get())
        self.processes = []  # list of Process objects
        self.events = []     # last computed events
        self.current_event_index = 0
        self.playing = False
        self.after_id = None
        # Accent colors removed - using default system ttk styles
        self.accent_color = None
        self.accent_light = None
        self.pid_colors = {}
        # preferences file in same directory as script
        self.prefs_file = os.path.join(os.path.dirname(__file__), 'scheduler_prefs.json')
        self.create_ui()
        # Load persisted preferences (font size, auto-fit state)
        try:
            self.load_preferences()
        except Exception:
            logging.info("No preferences found or load failed")
        # Ensure we save preferences on exit
        try:
            self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        except Exception as e:
            logging.warning("Failed to set WM_DELETE_WINDOW protocol: %s", e, exc_info=True)

    def apply_font_size(self, size):
        # Configure default fonts and ttk styles to use a bigger font
        try:
            default_font = tkfont.nametofont("TkDefaultFont")
            default_font.configure(size=size)
        except Exception as e:
            logging.warning("Failed to configure TkDefaultFont: %s", e, exc_info=True)
        try:
            heading_font = tkfont.nametofont("TkHeadingFont")
            heading_font.configure(size=size+2, weight='bold')
        except Exception as e:
            logging.warning("Failed to configure TkHeadingFont: %s", e, exc_info=True)
        # Set fonts for major ttk components
        style = ttk.Style(self.root)
        ftuple = (None, size)
        ftuple_h = (None, size+2, 'bold')
        style.configure("TButton", font=ftuple)
        # Use default button style by not creating a custom Accent.TButton
        style.configure("TLabel", font=ftuple)
        style.configure("TEntry", font=ftuple)
        style.configure("TCombobox", font=ftuple)
        style.configure("Treeview", font=ftuple)
        style.configure("Treeview", rowheight=max(18, int(size*1.8)))
        style.configure("Treeview.Heading", font=ftuple_h)
        # Keep default selection highlight
        # Update Matplotlib default font sizes (more thorough)
        try:
            plt.rcParams.update({
                'font.size': size,
                'axes.titlesize': max(10, size+2),
                'axes.labelsize': max(10, size),
                'xtick.labelsize': max(8, size-2),
                'ytick.labelsize': max(8, size-2),
                'legend.fontsize': max(8, size),
                'figure.titlesize': max(10, size+2),
            })
        except Exception as e:
            logging.warning("Failed to update Matplotlib rcParams: %s", e, exc_info=True)
        # After changing fonts, adjust table column widths to avoid truncation
        if hasattr(self, 'table'):
            try:
                # If auto_fit is on, do auto-fit; otherwise, adjust to content
                if getattr(self, 'auto_fit_var', None) and self.auto_fit_var.get():
                    self.auto_fit_table_columns()
                else:
                    self.adjust_table_column_widths()
            except Exception as e:
                logging.warning("Failed to adjust table column widths: %s", e, exc_info=True)

    def create_ui(self):
        # Left panel - controls
        left = tk.Frame(self.root, padx=10, pady=10)
        left.pack(side="left", fill="y")

        ttk.Label(left, text="Process Table").pack()
        cols = ("PID","Arrival","Burst","Priority")
        self.table = ttk.Treeview(left, columns=cols, show="headings", height=10)
        for c in cols:
            self.table.heading(c, text=c)
            self.table.column(c, width=70, anchor="center")
        self.table.pack()
        # Horizontal scrollbar for the Treeview (in case font sizes increase)
        self.table_xscroll = ttk.Scrollbar(left, orient="horizontal", command=self.table.xview)
        self.table.configure(xscrollcommand=self.table_xscroll.set)
        self.table_xscroll.pack(fill='x')

        form = tk.Frame(left)
        form.pack(pady=6)
        # Create larger font for input labels and entries
        input_font = tkfont.Font(family="Segoe UI", size=16)
        tk.Label(form, text="PID", font=input_font).grid(row=0,column=0)
        tk.Label(form, text="Arrival", font=input_font).grid(row=0,column=1)
        tk.Label(form, text="Burst", font=input_font).grid(row=0,column=2)
        tk.Label(form, text="Priority", font=input_font).grid(row=0,column=3)
        self.e_pid = tk.Entry(form, width=8, font=input_font); self.e_pid.grid(row=1,column=0)
        self.e_arr = tk.Entry(form, width=8, font=input_font); self.e_arr.grid(row=1,column=1)
        self.e_burst = tk.Entry(form, width=8, font=input_font); self.e_burst.grid(row=1,column=2)
        self.e_pri = tk.Entry(form, width=8, font=input_font); self.e_pri.grid(row=1,column=3)
        ttk.Button(left, text="Add Process", command=self.add_process).pack(pady=4)
        ttk.Button(left, text="Remove Selected", command=self.remove_selected).pack(pady=4)

        ttk.Button(left, text="Random Generator", command=lambda: self.random_generate(10)).pack(pady=4)

        ttk.Separator(left, orient='horizontal').pack(fill='x', pady=8)
        ttk.Label(left, text="Scheduling Algorithms").pack(pady=(2,0))
        self.algo_var = tk.StringVar(value="FCFS")
        # Create larger font for algorithm dropdown (using OptionMenu for bigger dropdown list)
        algo_font = tkfont.Font(family="Segoe UI", size=20)
        algo_menu = tk.OptionMenu(left, self.algo_var, "FCFS", "SJF (non-preemptive)", "SRTF", 
                                   "Round Robin", "Priority (non-preemptive)", "Priority (preemptive)")
        algo_menu.config(font=algo_font, bg='white', fg='black', width=15)
        algo_menu['menu'].config(font=algo_font, bg='white', fg='black')
        algo_menu.pack(pady=4, fill='x')
        rr_frame = tk.Frame(left)
        rr_frame.pack()
        ttk.Label(rr_frame, text="Quantum:").pack(side="left")
        self.q_var = tk.StringVar(value="4")
        # Create larger font for quantum entry
        quantum_font = tkfont.Font(family="Segoe UI", size=18)
        self.q_entry = ttk.Entry(rr_frame, textvariable=self.q_var, width=4, font=quantum_font)
        self.q_entry.pack(side="left")

        # Font size control
        font_frame = tk.Frame(left)
        font_frame.pack(pady=(6,2))
        ttk.Label(font_frame, text="Font size:").pack(side="left")
        # Create larger font for spinbox
        spinbox_font = tkfont.Font(family="Segoe UI", size=18)
        self.font_spinbox = tk.Spinbox(font_frame, from_=8, to=40, width=5, font=spinbox_font, textvariable=self.font_size_var, command=lambda: self.apply_font_size(self.font_size_var.get()))
        self.font_spinbox.pack(side="left", padx=(4,0))
        # Zoom buttons
        ttk.Button(font_frame, text="+", width=3, command=self.zoom_in).pack(side="left", padx=(6,0))
        ttk.Button(font_frame, text="-", width=3, command=self.zoom_out).pack(side="left", padx=(2,0))
        # Auto-fit toggle and Reset columns
        self.auto_fit_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(font_frame, text='Auto-fit table', variable=self.auto_fit_var, command=self._on_auto_fit_toggle).pack(side='left', padx=(8,0))
        ttk.Button(font_frame, text="Reset columns", width=12, command=self.reset_table_columns).pack(side='left', padx=(8,0))

        # Buttons for running and reset
        btn_frame = tk.Frame(left)
        btn_frame.pack(pady=6)
        ttk.Button(btn_frame, text="RUN", width=10, command=self.run_algorithm).pack(side="left", padx=4)
        ttk.Button(btn_frame, text="RESET", width=10, command=self.reset_all).pack(side="left", padx=4)
        ttk.Button(btn_frame, text="<< Back", width=8, command=self.step_back).pack(side="left", padx=4)
        ttk.Button(btn_frame, text="Step >", width=8, command=self.step_forward).pack(side="left", padx=4)
        self.play_btn = ttk.Button(btn_frame, text="Play", width=8, command=self.play_pause)
        self.play_btn.pack(side="left", padx=4)
        ttk.Label(btn_frame, text="Speed(ms):").pack(side="left", padx=(8,0))
        self.speed_var = tk.StringVar(value="100")
        # Create larger font for speed entry
        speed_font = tkfont.Font(family="Segoe UI", size=18)
        speed_entry = ttk.Entry(btn_frame, textvariable=self.speed_var, width=6, font=speed_font)
        speed_entry.pack(side="left", padx=(2,0))

        ttk.Separator(left, orient='horizontal').pack(fill='x', pady=8)
        ttk.Button(left, text="Save Process List", command=self.save_processes).pack(pady=4)
        ttk.Button(left, text="Load Process List", command=self.load_processes).pack(pady=4)
        # Export current Gantt chart
        ttk.Button(left, text="Save Gantt", command=self.save_gantt).pack(pady=4)
        ttk.Button(left, text="Demo / Sample", command=self.run_demo).pack(pady=4)

        # Right side - canvas and metrics
        right = tk.Frame(self.root, bg="white")
        right.pack(side="right", fill="both", expand=True)
        self.fig, self.ax = plt.subplots(figsize=(10,3))
        self.canvas = FigureCanvasTkAgg(self.fig, master=right)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        # draw a welcome overlay on initial load so UI isn't blank
        try:
            self.draw_welcome_overlay()
        except Exception:
            pass

        self.metrics_label = ttk.Label(right, text="Metrics:")
        self.metrics_label.pack(pady=6)
        # Ensure table columns are sized for current font
        try:
            self.adjust_table_column_widths()
        except Exception:
            pass
        logging.info("SchedulerApp UI created successfully")

    # ----- UI Actions -----
    def add_process(self):
        pid = self.e_pid.get().strip() or f"P{len(self.processes)+1}"
        try:
            arrival = int(self.e_arr.get())
            burst = int(self.e_burst.get())
            priority = int(self.e_pri.get() or 0)
        except ValueError:
            messagebox.showerror("Invalid Input", "Arrival/Burst/Priority must be integers")
            return
        p = Process(pid, arrival, burst, priority)
        self.processes.append(p)
        self.table.insert("", "end", values=(p.pid, p.arrival, p.burst, p.priority))
        self.adjust_table_column_widths()

    def remove_selected(self):
        sel = self.table.selection()
        if not sel:
            return
        for s in sel:
            vals = self.table.item(s, "values")
            pid = vals[0]
            self.table.delete(s)
            self.processes = [p for p in self.processes if p.pid != pid]
        self.adjust_table_column_widths()

    def random_generate(self, n=4):
        self.processes.clear()
        for i in range(n):
            pid = f"P{i+1}"
            arrival = random.randint(0, 10)
            burst = random.randint(1, 20)
            priority = random.randint(0, 9)
            p = Process(pid, arrival, burst, priority)
            self.processes.append(p)
        # refresh table
        for r in self.table.get_children():
            self.table.delete(r)
        for p in self.processes:
            self.table.insert("", "end", values=(p.pid, p.arrival, p.burst, p.priority))
        self.adjust_table_column_widths()

    def run_algorithm(self):
        algo = self.algo_var.get()
        if not self.processes:
            messagebox.showerror("No Processes", "Please add processes first")
            return
        if algo == "FCFS":
            events, procs = fcfs(self.processes)
        elif algo == "SJF (non-preemptive)":
            events, procs = sjf_nonpreemptive(self.processes)
        elif algo == "Round Robin":
            try:
                q = int(self.q_var.get())
            except ValueError:
                messagebox.showerror("Invalid Quantum", "Quantum must be an integer")
                return
            events, procs = round_robin(self.processes, quantum=q)
        elif algo == "Priority (non-preemptive)":
            events, procs = priority_nonpreemptive(self.processes)
        elif algo == "SRTF":
            events, procs = srtf_preemptive(self.processes)
        elif algo == "Priority (preemptive)":
            events, procs = priority_preemptive(self.processes)
        else:
            messagebox.showerror("Unknown Algorithm", f"Unknown algorithm {algo}")
            return
        self.events = events
        self.procs_for_metrics = procs
        # reset step index for playback and stop any running play
        self.current_event_index = 0
        self.playing = False
        self.after_id = None
        if hasattr(self, 'play_btn'):
            self.play_btn.config(text='Play')
        # generate pid color map for Gantt display using a default tab colormap
        try:
            pids = sorted(list({pid for pid, _, _ in events}))
            # use matplotlib tab10 colormap
            import numpy as np
            import matplotlib as mpl
            cmap = plt.cm.tab10
            colors = [mpl.colors.to_hex(cmap(x)) for x in np.linspace(0.4, 0.9, max(1, len(pids)))]
            self.pid_colors = {pid: colors[i % len(colors)] for i, pid in enumerate(pids)}
        except Exception:
            self.pid_colors = {}
        self.draw_gantt_embed(events)
        metrics = compute_metrics(events, procs)
        self.metrics_label.config(text=f"Metrics: avg_wait={metrics['avg_wait']} avg_turn={metrics['avg_turnaround']} cpu_util={metrics['cpu_util']}% throughput={metrics['throughput']} makespan={metrics['makespan']}")

    def draw_gantt_embed(self, events, highlight_index=None):
        self.ax.clear()
        y = 10
        height = 6
        draw_events = events
        if highlight_index is not None:
            draw_events = events[:highlight_index + 1]
        try:
            fs = int(self.font_size_var.get())
        except Exception as e:
            logging.warning("Could not parse font_size_var; using default. Error: %s", e, exc_info=True)
            fs = 12
        for idx, (pid, start, dur) in enumerate(draw_events):
            color = 'tab:blue'
            if hasattr(self, 'pid_colors') and pid in self.pid_colors:
                color = self.pid_colors[pid]
            edgecolor = 'black'
            lw = 1
            if highlight_index is not None and idx == highlight_index:
                color = self.accent_light if self.accent_light else 'tab:orange'
                edgecolor = 'black'
                lw = 2
            self.ax.broken_barh([(start, dur)], (y-3, height), facecolor=color, edgecolor=edgecolor, linewidth=lw)
            self.ax.text(start + dur / 2, y, pid, va="center", ha="center", fontsize=max(8, fs))
            y += 10
        self.ax.set_ylim(0, y)
        self.ax.set_yticks([])
        self.ax.set_xlabel("Time (units)", fontsize=max(8, fs))
        self.ax.set_title("Gantt Chart", fontsize=max(8, fs+2))
        # set tick label size explicitly
        self.ax.tick_params(axis='x', labelsize=max(8, fs-2))
        if events:
            last = max(s + d for (_, s, d) in events)
            self.ax.set_xlim(0, last + 1)
        self.ax.grid(axis="x", linestyle="--", linewidth=0.5)
        self.canvas.draw()

    def draw_welcome_overlay(self):
        try:
            self.ax.clear()
            fs = int(self.font_size_var.get()) if hasattr(self, 'font_size_var') else 12
            self.ax.text(0.5, 0.5, "Welcome to Thread Scheduler\n\nAdd processes and click RUN (or click Demo)",
                         ha='center', va='center', fontsize=max(8, fs), transform=self.ax.transAxes)
            self.ax.set_xticks([])
            self.ax.set_yticks([])
            self.ax.set_frame_on(False)
            self.canvas.draw()
        except Exception as e:
            logging.exception("Failed to draw welcome overlay: %s", e)

    def run_demo(self):
        try:
            self.random_generate(4)
            try:
                self.algo_var.set('FCFS')
            except Exception:
                pass
            self.run_algorithm()
        except Exception as e:
            logging.exception("Failed to run demo: %s", e)

    def adjust_table_column_widths(self):
        if not hasattr(self, 'table'):
            return []
        # Adjust column widths based on font size and content, avoid chopped text
        try:
            font = tkfont.nametofont("TkDefaultFont")
        except Exception:
            font = None
        cols = self.table["columns"]
        # Some padding so the text isn't too tight to the edge
        pad = max(12, int(self.font_size_var.get() * 1.5))
        # Measure header + content width
        for idx, col in enumerate(cols):
            max_w = font.measure(col) if font else 60
            for item in self.table.get_children():
                vals = self.table.item(item, "values")
                if idx < len(vals):
                    w = font.measure(str(vals[idx])) if font else 60
                    if w > max_w:
                        max_w = w
            # Set column width to measured width + padding
            self.table.column(col, width=max(max_w + pad, 70))
        # Force an update of geometry
        try:
            self.table.update_idletasks()
        except Exception:
            pass
        # return measured widths in case parent wants scales
        return [self.table.column(c, option='width') for c in cols]

    def _on_auto_fit_toggle(self):
        if self.auto_fit_var.get():
            self.auto_fit_table_columns()
        else:
            self.adjust_table_column_widths()

    def auto_fit_table_columns(self):
        if not hasattr(self, 'table'):
            return []
        # Measure needed widths (content-based) and if larger than available width, scale down
        try:
            font = tkfont.nametofont("TkDefaultFont")
        except Exception:
            font = None
        cols = self.table["columns"]
        pad = max(12, int(self.font_size_var.get() * 1.5))
        measured = []
        total = 0
        for idx, col in enumerate(cols):
            max_w = font.measure(col) if font else 60
            for item in self.table.get_children():
                vals = self.table.item(item, "values")
                if idx < len(vals):
                    w = font.measure(str(vals[idx])) if font else 60
                    if w > max_w:
                        max_w = w
            wth = max(max_w + pad, 70)
            measured.append(wth)
            total += wth
        # get available width
        try:
            self.root.update_idletasks()
            available = self.table.winfo_width() or self.table.winfo_reqwidth() or 300
        except Exception:
            available = 300
        if total <= available:
            # good, set measured widths directly
            for col, w in zip(cols, measured):
                self.table.column(col, width=int(w))
        else:
            # scale down proportionally so sum == available
            factor = (available - (len(cols) * 8)) / total if total > 0 else 1.0
            factor = max(0.2, factor)
            for col, w in zip(cols, measured):
                self.table.column(col, width=max(40, int(w * factor)))
        try:
            self.table.update_idletasks()
        except Exception:
            pass
        return [self.table.column(c, option='width') for c in cols]

    def reset_table_columns(self):
        # Reset columns based on current mode (auto-fit or content)
        if self.auto_fit_var.get():
            self.auto_fit_table_columns()
        else:
            self.adjust_table_column_widths()

    # ---------- Playback Controls ----------
    def step_back(self):
        if not getattr(self, 'events', None):
            return
        if not hasattr(self, 'current_event_index'):
            self.current_event_index = 0
        self.current_event_index = max(0, self.current_event_index - 1)
        if self.current_event_index > 0:
            self.draw_gantt_embed(self.events, highlight_index=self.current_event_index - 1)
        else:
            self.draw_gantt_embed([])

    def step_forward(self):
        if not getattr(self, 'events', None):
            return
        if not hasattr(self, 'current_event_index'):
            self.current_event_index = 0
        self.current_event_index = min(len(self.events), self.current_event_index + 1)
        if self.current_event_index > 0:
            self.draw_gantt_embed(self.events, highlight_index=self.current_event_index - 1)
        else:
            self.draw_gantt_embed([])

    def play_pause(self):
        # Toggle play/pause
        if not getattr(self, 'events', None):
            return
        if getattr(self, 'playing', False):
            # pause
            self.playing = False
            self.play_btn.config(text="Play")
            if getattr(self, 'after_id', None):
                self.root.after_cancel(self.after_id)
                self.after_id = None
        else:
            # start playing
            self.playing = True
            self.play_btn.config(text="Pause")
            if not hasattr(self, 'current_event_index'):
                self.current_event_index = 0
            self.auto_play_step()

    def zoom_in(self):
        try:
            v = int(self.font_size_var.get())
            if v < 36:
                v += 2
                self.font_size_var.set(v)
                self.apply_font_size(v)
        except Exception as e:
            logging.warning("zoom_in failed: %s", e, exc_info=True)

    def zoom_out(self):
        try:
            v = int(self.font_size_var.get())
            if v > 6:
                v -= 2
                self.font_size_var.set(v)
                self.apply_font_size(v)
        except Exception as e:
            logging.warning("zoom_out failed: %s", e, exc_info=True)

    def auto_play_step(self):
        if not getattr(self, 'playing', False):
            return
        # advance one event
        if not hasattr(self, 'current_event_index'):
            self.current_event_index = 0
        if self.current_event_index >= len(self.events):
            # reached the end
            self.playing = False
            self.play_btn.config(text="Play")
            return
        self.draw_gantt_embed(self.events, highlight_index=self.current_event_index)
        self.current_event_index += 1
        try:
            speed = int(self.speed_var.get())
            if speed < 10:
                speed = 10
        except Exception as e:
            logging.warning("Invalid speed value for playback; using default 500ms: %s", e, exc_info=True)
            speed = 500
        self.after_id = self.root.after(speed, self.auto_play_step)

    def save_processes(self):
        f = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON files","*.json")])
        if not f:
            return
        data = [p.to_dict() for p in self.processes]
        with open(f, "w") as fh:
            json.dump(data, fh)

    def save_gantt(self):
        if not getattr(self, 'events', None):
            messagebox.showerror("No Gantt", "There is no Gantt chart to save. Run an algorithm first.")
            return
        f = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("PNG files","*.png"), ("JPEG files","*.jpg")])
        if not f:
            return
        try:
            self.fig.savefig(f, bbox_inches='tight')
            messagebox.showinfo("Saved", f"Gantt saved to {f}")
        except Exception as e:
            logging.exception("Failed to save Gantt: %s", e)
            messagebox.showerror("Error", f"Failed to save Gantt: {e}")

    def load_processes(self):
        f = filedialog.askopenfilename(filetypes=[("JSON files","*.json")])
        if not f:
            return
        with open(f) as fh:
            data = json.load(f)
        self.processes = [Process.from_dict(d) for d in data]
        for r in self.table.get_children():
            self.table.delete(r)
        for p in self.processes:
            self.table.insert("", "end", values=(p.pid, p.arrival, p.burst, p.priority))
        self.adjust_table_column_widths()

    def load_preferences(self):
        # Load persisted preferences (font_size, auto_fit)
        if not os.path.exists(self.prefs_file):
            return
        try:
            with open(self.prefs_file, 'r') as fh:
                data = json.load(fh)
            if 'font_size' in data:
                try:
                    v = int(data['font_size'])
                    self.font_size_var.set(v)
                    self.apply_font_size(v)
                except Exception:
                    pass
            if 'auto_fit' in data and hasattr(self, 'auto_fit_var'):
                try:
                    self.auto_fit_var.set(bool(data['auto_fit']))
                    if self.auto_fit_var.get():
                        self.auto_fit_table_columns()
                    else:
                        self.adjust_table_column_widths()
                except Exception:
                    pass
        except Exception as e:
            logging.exception("Failed to read preferences file: %s", e)

    def save_preferences(self):
        data = {'font_size': int(self.font_size_var.get()), 'auto_fit': bool(self.auto_fit_var.get() if hasattr(self, 'auto_fit_var') else False)}
        try:
            with open(self.prefs_file, 'w') as fh:
                json.dump(data, fh)
        except Exception as e:
            logging.exception("Failed to save preferences: %s", e)

    def on_close(self):
        try:
            self.save_preferences()
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass

    def reset_all(self):
        self.processes.clear()
        for r in self.table.get_children():
            self.table.delete(r)
        self.events = []
        self.procs_for_metrics = []
        self.ax.clear()
        self.ax.set_yticks([])
        self.canvas.draw()
        self.metrics_label.config(text="Metrics:")
        # reset playback state
        self.playing = False
        if getattr(self, 'after_id', None):
            try:
                self.root.after_cancel(self.after_id)
            except Exception as e:
                logging.exception("Error cancelling after_id: %s", e)
            self.after_id = None
        self.current_event_index = 0
        if hasattr(self, 'play_btn'):
            self.play_btn.config(text='Play')


if __name__ == "__main__":
    print("Starting thread_scheduler_app.py...")
    try:
        root = tk.Tk()
        app = SchedulerApp(root)
        # Attempt to bring the window to the front in case it opens behind other windows
        try:
            root.update()
            root.lift()
            root.attributes('-topmost', True)
            root.after(100, lambda: root.attributes('-topmost', False))
            root.focus_force()
        except Exception as e:
            logging.warning("Could not bring window to front: %s", e, exc_info=True)
        root.mainloop()
    except Exception as e:
        logging.exception("Unhandled exception in main: %s", e)
        import traceback
        traceback.print_exc()
        try:
            input('An error occurred. Press Enter to close...')
        except Exception as e2:
            logging.warning("Unable to wait for input; error: %s", e2, exc_info=True)

