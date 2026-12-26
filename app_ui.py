import tkinter as tk
from tkinter import ttk, filedialog

from config import (
    MARKETS,
    ESTIMATION_METHODS,
    KELLY_FRACTIONS,
    TIME_IN_FORCE_OPTIONS,
    ENVIRONMENTS,
)


class AppUI:
    def __init__(self, root, app):
        self.root = root
        self.app = app
        self.root.title("Gamblin'Puppy")
        self.root.state("zoomed")
        self.root.minsize(680, 450)
        self.machine_panels = []
        self.frame = None
        self._wheel_bound = False
        self.market_widgets = {market: None for market in MARKETS}

        self.build_ui()

    def build_ui(self):
        self.build_panels()
        self.build_auth()
        self.build_settings_ui()
        col_idx = 0
        for m in MARKETS:
            self.build_machine_ui(m, col_idx)
            col_idx += 2

    def build_panels(self):
        self.scroll_container = ttk.Frame(self.root)
        self.scroll_container.pack(fill="both", expand=True)
        self.scroll_container.columnconfigure(0, weight=1)
        self.scroll_container.rowconfigure(0, weight=1)

        self.scroll_canvas = tk.Canvas(self.scroll_container, highlightthickness=0)
        self.v_scrollbar = ttk.Scrollbar(
            self.scroll_container, orient="vertical", command=self.scroll_canvas.yview
        )
        self.h_scrollbar = ttk.Scrollbar(
            self.scroll_container, orient="horizontal", command=self.scroll_canvas.xview
        )
        self.scroll_canvas.configure(
            yscrollcommand=self.v_scrollbar.set,
            xscrollcommand=self.h_scrollbar.set,
        )

        self.scroll_canvas.grid(row=0, column=0, sticky="nsew")
        self.v_scrollbar.grid(row=0, column=1, sticky="ns")
        self.h_scrollbar.grid(row=1, column=0, sticky="ew")

        self.main_frame = ttk.Frame(self.scroll_canvas, padding=5)
        self.canvas_window_id = self.scroll_canvas.create_window(
            (0, 0), window=self.main_frame, anchor="nw"
        )
        self.main_frame.columnconfigure(0, weight=1)
        self.main_frame.rowconfigure(1, weight=1)

        self.main_frame.bind("<Configure>", self._on_main_frame_configure)
        self.scroll_canvas.bind("<Configure>", self._on_canvas_configure)
        self._bind_window_scrolling()

        self.settings_panel = ttk.Frame(self.main_frame)
        self.settings_panel.grid(row=0, column=0, sticky="ew", pady=(0, 5))
        self.settings_panel.columnconfigure(1, weight=1)

        self.markets_frame = ttk.Frame(self.main_frame)
        self.markets_frame.grid(row=1, column=0, sticky="nsew")
        self.markets_frame.rowconfigure(0, weight=1)

        machine_panels = [ttk.Frame(self.markets_frame) for _ in range(8)]

        for column, panel in enumerate(machine_panels):
            self.markets_frame.columnconfigure(column, weight=1, uniform="markets")
            panel.grid(row=0, column=column, sticky="nsew", padx=2)

        self.machine_panels = machine_panels

    def _on_main_frame_configure(self, _event=None):
        self.scroll_canvas.configure(
            scrollregion=self.scroll_canvas.bbox(self.canvas_window_id)
        )

    def _on_canvas_configure(self, event):
        req_w = self.main_frame.winfo_reqwidth()
        self.scroll_canvas.itemconfigure(
            self.canvas_window_id,
            width=max(event.width, req_w),
        )

    def _is_descendant_of_root(self, widget):
        while widget is not None:
            if widget == self.root:
                return True
            widget = getattr(widget, "master", None)
        return False

    def _scroll_steps_from_delta(self, delta):
        if not delta:
            return 0
        raw = -delta / 120.0
        if abs(raw) >= 1.0:
            return int(raw)
        return 1 if raw > 0 else -1

    def _on_mousewheel(self, event):
        if not self._is_descendant_of_root(event.widget):
            return
        if isinstance(event.widget, (tk.Listbox, ttk.Combobox)):
            return
        steps = self._scroll_steps_from_delta(event.delta)
        if steps == 0:
            return
        if event.state & 0x1: 
            self.scroll_canvas.xview_scroll(steps, "units")
        else:
            self.scroll_canvas.yview_scroll(steps, "units")

    def _on_linux_scroll_up(self, event):
        if not self._is_descendant_of_root(event.widget):
            return
        if event.state & 0x1:
            self.scroll_canvas.xview_scroll(-1, "units")
        else:
            self.scroll_canvas.yview_scroll(-1, "units")

    def _on_linux_scroll_down(self, event):
        if not self._is_descendant_of_root(event.widget):
            return
        if event.state & 0x1:
            self.scroll_canvas.xview_scroll(1, "units")
        else:
            self.scroll_canvas.yview_scroll(1, "units")

    def _bind_window_scrolling(self):
        if self._wheel_bound:
            return
        self.root.bind_all("<MouseWheel>", self._on_mousewheel, add="+")
        self.root.bind_all("<Button-4>", self._on_linux_scroll_up, add="+")
        self.root.bind_all("<Button-5>", self._on_linux_scroll_down, add="+")
        self.root.bind("<Destroy>", self._unbind_window_scrolling, add="+")
        self._wheel_bound = True

    def _unbind_window_scrolling(self, event=None):
        if event is not None and event.widget is not self.root:
            return
        if not self._wheel_bound:
            return
        self.root.unbind_all("<MouseWheel>")
        self.root.unbind_all("<Button-4>")
        self.root.unbind_all("<Button-5>")
        self._wheel_bound = False

    def build_auth(self):
        frame = ttk.LabelFrame(self.settings_panel, text="Kalshi API connection", padding=10)
        frame.grid(row=0, column=0, sticky="nsew", padx=(0, 5), pady=6)

        self.balance_label = ttk.Label(frame, text="Available balance: —", font=("Segoe UI", 14, "bold"))
        self.balance_label.pack(anchor="w")

        row = ttk.Frame(frame); row.pack(fill="x", pady=5)
        self.last_updated_label = ttk.Label(row, text="Last updated: -")
        self.last_updated_label.pack(side="left")

        row = ttk.Frame(frame); row.pack(fill="x", pady=5)
        ttk.Label(row, text="Environment:", width=14).pack(side="left")
        self.environment = tk.StringVar(value=ENVIRONMENTS[0])
        self.environment_combo_box = ttk.Combobox(
            row, textvariable=self.environment, values=ENVIRONMENTS, state="readonly", width=15
        )
        self.environment_combo_box.pack(side="left")

        row = ttk.Frame(frame); row.pack(fill="x", pady=3)
        ttk.Label(row, text="API Key ID:", width=14).pack(side="left")
        self.api_key_entry = ttk.Entry(row, width=30, show="*")
        self.api_key_entry.pack(side="left", fill="x", expand=False)

        row = ttk.Frame(frame); row.pack(fill="x", pady=3)
        ttk.Label(row, text="PEM Path:", width=14).pack(side="left")
        self.private_key_path_entry = ttk.Entry(row, width=30)
        self.private_key_path_entry.pack(side="left", fill="x", expand=False)
        self.browse_button = ttk.Button(row, text="Browse…", command=self.browse_pem)
        self.browse_button.pack(side="left", padx=(6, 0))

        row = ttk.Frame(frame); row.pack(fill="x", pady=(6, 2))
        self.connect_button = ttk.Button(row, text="Connect", command=self.app.connect_to_api)
        self.connect_button.pack(side="left")
        self.api_connection_label = ttk.Label(row, text="Not connected", foreground="chocolate1")
        self.api_connection_label.pack(side="left", padx=12)

        ttk.Label(row, text="Balance minimum").pack(side="left")
        self.minimum_balance = ttk.Entry(row, width=7)
        self.minimum_balance.pack(side="left", padx=5)

    def build_settings_ui(self):
        frame = ttk.Frame(self.settings_panel)
        frame.grid(row=0, column=1, sticky="nsew", padx=(5, 0), pady=6)

        frame.columnconfigure(0, weight=1, uniform="overview")
        frame.columnconfigure(1, weight=1, uniform="overview")
        frame.columnconfigure(2, weight=1, uniform="overview")
        frame.rowconfigure(0, weight=1)
        self.frame = frame

        left = ttk.LabelFrame(frame, text="Machine settings", padding=8)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 4))

        row = ttk.Frame(left); row.pack(fill="x", pady=(6, 2))
        self.execute_loop_button = ttk.Button(row, text="Execute", command=self.app.execute_machines)
        self.execute_loop_button.pack(side="left")

        row = ttk.Frame(left); row.pack(fill="x", pady=(6, 2))
        ttk.Label(row, text="Buy time in force: ", width=15).pack(side="left")
        self.time_in_force = tk.StringVar(value=TIME_IN_FORCE_OPTIONS[0])
        self.time_in_force_combo = ttk.Combobox(
            row,
            textvariable=self.time_in_force,
            values=TIME_IN_FORCE_OPTIONS,
            state="readonly",
            width=18,
        )
        self.time_in_force_combo.pack(side="left", padx=5)

        row = ttk.Frame(left); row.pack(fill="x", pady=(6, 2))
        ttk.Label(row, text="Kelly Fraction:", width=13).pack(side="left")
        self.kelly_fraction = tk.StringVar(value=KELLY_FRACTIONS[0])
        self.kelly_fraction_combo = ttk.Combobox(
            row,
            textvariable=self.kelly_fraction,
            values=KELLY_FRACTIONS,
            state="readonly",
            width=18,
        )
        self.kelly_fraction_combo.pack(side="left", padx=5)

        row = ttk.Frame(left); row.pack(fill="x")
        self.extension_b_bool = tk.BooleanVar(value=False)
        self.extension_b_checkbox = ttk.Checkbutton(
            row, text="Disable ordering", variable=self.extension_b_bool
        )
        self.extension_b_checkbox.pack(side="left")

        row = ttk.Frame(left); row.pack(fill="x")
        self.extension_d_bool = tk.BooleanVar(value=False)
        self.extension_d_checkbox = ttk.Checkbutton(
            row, text="Enable auto sell", variable=self.extension_d_bool
        )
        self.extension_d_checkbox.pack(side="left")

        row = ttk.Frame(left); row.pack(fill="x")
        self.extension_c_bool = tk.BooleanVar(value=False)
        self.extension_c_checkbox = ttk.Checkbutton(
            row, text="Ghost mode", variable=self.extension_c_bool
        )
        self.extension_c_checkbox.pack(side="left")

    def build_machine_ui(self, market, col_idx):
        panel = self.machine_panels[col_idx]
        column = ttk.LabelFrame(panel, text=f"{market}", padding=8)
        column.pack(fill='x', pady=5)

        row = ttk.Frame(column); row.pack(fill="x", pady=(6, 2))
        machine_enabled = tk.BooleanVar(value=True)
        machine_enabled_checkbox = ttk.Checkbutton(
            row, text="Enabled", variable=machine_enabled
        )
        machine_enabled_checkbox.pack(side="left")

        row = ttk.Frame(column); row.pack(fill="x", pady=(6, 2))
        ttk.Label(row, text="Estimation method: ", width=17).pack(side="left")
        row = ttk.Frame(column); row.pack(fill="x", pady=(6, 2))
        machine_estimation_method = tk.StringVar(value=ESTIMATION_METHODS[0])
        machine_estimation_method_combo  = ttk.Combobox(
            row,
            textvariable=machine_estimation_method,
            values=ESTIMATION_METHODS,
            state="readonly",
            width=18,
        )
        machine_estimation_method_combo.pack(side="left", padx=5)

        row = ttk.Frame(column); row.pack(fill="x", pady=(6, 2))
        ttk.Label(row, text="Market cap:").pack(side="left")
        machine_market_cap = ttk.Spinbox(row, from_=0, to=1, increment=0.01, width=7)
        machine_market_cap.insert(0, "0.04")
        machine_market_cap.pack(side="left", padx=5)

        row = ttk.Frame(column); row.pack(fill="x", pady=(6, 2))
        ttk.Label(row, text="Edge min:").pack(side="left")
        machine_edge_min = ttk.Spinbox(row, from_=0, to=1, increment=0.01, width=7)
        machine_edge_min.pack(side="left", padx=5)

        row = ttk.Frame(column); row.pack(fill="x", pady=(6, 2))
        ttk.Label(row, text="Edge max:").pack(side="left")
        machine_edge_max = ttk.Spinbox(row, from_=0, to=1, increment=0.01, width=7)
        machine_edge_max.pack(side="left", padx=5)

        row = ttk.Frame(column); row.pack(fill="x")
        ttk.Label(row, text="Minimum price:").pack(side="left")
        machine_minimum_price = ttk.Entry(row, width=7)
        machine_minimum_price.pack(side="left", padx=5)

        row = ttk.Frame(column); row.pack(fill="x")
        ttk.Label(row, text="Maximum price:").pack(side="left")
        machine_maximum_price = ttk.Entry(row, width=7)
        machine_maximum_price.pack(side="left", padx=5)

        row = ttk.Frame(column); row.pack(fill="x")
        ttk.Label(row, text="Sit out interval:").pack(side="left")
        row = ttk.Frame(column); row.pack(fill="x")
        machine_sit_out_interval_a = ttk.Entry(row, width=7)
        machine_sit_out_interval_a.pack(side="left", padx=5)
        machine_sit_out_interval_b = ttk.Entry(row, width=7)
        machine_sit_out_interval_b.pack(side="left", padx=5)

        row = ttk.Frame(column); row.pack(fill="x")
        ttk.Label(row, text="Enable volatility within:").pack(side="left")
        row = ttk.Frame(column); row.pack(fill="x")
        machine_volatility_interval_a = ttk.Entry(row, width=7)
        machine_volatility_interval_a.pack(side="left", padx=5)
        machine_volatility_interval_b = ttk.Entry(row, width=7)
        machine_volatility_interval_b.pack(side="left", padx=5)

        extensions = {}

        row = ttk.Frame(column); row.pack(fill="x", pady=(6, 2))
        ttk.Label(row, text="Extensions:").pack(side="left")

        row = ttk.Frame(column); row.pack(fill="x")
        extension_a_bool = tk.BooleanVar(value=False)
        extension_a_checkbox = ttk.Checkbutton(
            row, text="Use minimum as bankroll", variable=extension_a_bool
        )
        extension_a_checkbox.pack(side="left")

        extensions['extension_a'] = {'value': extension_a_bool, 'widget': extension_a_checkbox, 'params': []}

        row = ttk.Frame(column); row.pack(fill="x")
        extension_e_bool = tk.BooleanVar(value=False)
        extension_e_checkbox = ttk.Checkbutton(
            row, text="Allow up to 2 orders per market", variable=extension_e_bool
        )
        extension_e_checkbox.pack(side="left")

        extensions['extension_e'] = {'value': extension_e_bool, 'widget': extension_e_checkbox, 'params': []}
        
        row = ttk.Frame(column); row.pack(fill="x")
        extension_g_bool = tk.BooleanVar(value=False)
        extension_g_checkbox = ttk.Checkbutton(
            row, text="Add spread to limit", variable=extension_g_bool
        )
        extension_g_checkbox.pack(side="left")

        extensions['extension_g'] = {'value': extension_g_bool, 'widget': extension_g_checkbox, 'params': []}

        row = ttk.Frame(column); row.pack(fill="x")
        extension_i_bool = tk.BooleanVar(value=False)
        extension_i_checkbox = ttk.Checkbutton(
            row, text="Multiply market cap by win rate", variable=extension_i_bool
        )
        extension_i_checkbox.pack(side="left")

        extensions['extension_i'] = {'value': extension_i_bool, 'widget': extension_i_checkbox, 'params': []}

        regimes = {}

        row = ttk.Frame(column); row.pack(fill="x", pady=(6, 2))
        ttk.Label(row, text="Regimes:").pack(side="left")

        for attr, label in [
            ("regime_a", "Asia (0-7 EST)"),
            ("regime_b", "EU / Pre-US (8-11 EST)"),
            ("regime_c", "US Open (12-16 EST)"),
            ("regime_d", "US Afternoon (17-20 EST)"),
            ("regime_e", "Late US (21-23 EST)"),
        ]:
            row = ttk.Frame(column); row.pack(fill="x")
            var = tk.BooleanVar(value=False)
            cb = ttk.Checkbutton(row, text=label, variable=var)
            cb.pack(side="left")
            regimes[attr] = {'value': var, 'widget': cb}
            regime_vars = regimes[attr]
            regime_vars["value"] = var

        market_widgets = {
            "machine_enabled": machine_enabled,
            "machine_enabled_checkbox": machine_enabled_checkbox,
            "machine_edge_min": machine_edge_min,
            "machine_edge_max": machine_edge_max,
            "machine_estimation_method": machine_estimation_method,
            "machine_estimation_method_combo": machine_estimation_method_combo,
            "machine_market_cap": machine_market_cap,
            "machine_minimum_price": machine_minimum_price,
            "machine_maximum_price": machine_maximum_price,
            "machine_sit_out_interval_a": machine_sit_out_interval_a,
            "machine_sit_out_interval_b": machine_sit_out_interval_b,
            "machine_volatility_interval_a": machine_volatility_interval_a,
            "machine_volatility_interval_b": machine_volatility_interval_b,
            "machine_extensions": extensions,
            "machine_regimes": regimes
        }

        self.market_widgets[market] = market_widgets

    def browse_pem(self):
        path = filedialog.askopenfilename(
            title="Select Kalshi private key PEM",
            filetypes=[("PEM files", "*.pem"), ("All files", "*.*")],
        )
        if path:
            self.private_key_path_entry.delete(0, "end")
            self.private_key_path_entry.insert(0, path)

    def _set_widget_state(self, widget, enabled: bool):
        if widget is None or isinstance(widget, tk.Variable):
            return
        if hasattr(widget, "state"):
            widget.state(["!disabled"] if enabled else ["disabled"])
        elif hasattr(widget, "configure"):
            widget.configure(state="normal" if enabled else "disabled")

    def _set_market_widgets_enabled(self, enabled: bool):
        for widgets in self.market_widgets.values():
            for key, item in widgets.items():
                if key in ("machine_enabled", "machine_estimation_method") or isinstance(item, tk.Variable):
                    continue

                if key == "machine_extensions" and isinstance(item, dict):
                    for ext in item.values():
                        if not isinstance(ext, dict):
                            continue
                        self._set_widget_state(ext.get("widget"), enabled)
                        for param in ext.get("params", ()):
                            self._set_widget_state(param, enabled)

                elif key == "machine_regimes" and isinstance(item, dict):
                    for reg in item.values():
                        if isinstance(reg, dict):
                            self._set_widget_state(reg.get("widget"), enabled)
                        else:
                            self._set_widget_state(reg, enabled)

                else:
                    self._set_widget_state(item, enabled)


    def reenable_all_ui_buttons(self):
        self.environment_combo_box.state(["!disabled"])
        self.time_in_force_combo.state(["!disabled"])
        self.kelly_fraction_combo.state(["!disabled"])
        self.minimum_balance.configure(state="normal")

        for cb in (
            self.extension_b_checkbox,
            self.extension_d_checkbox,
            self.extension_c_checkbox,
        ):
            cb.state(["!disabled"])
        self._set_market_widgets_enabled(True)

    def disable_all_ui_buttons(self):
        self.environment_combo_box.state(["disabled"])
        self.time_in_force_combo.state(["disabled"])
        self.kelly_fraction_combo.state(["disabled"])
        self.minimum_balance.configure(state="disabled")
        for cb in (
            self.extension_b_checkbox,
            self.extension_d_checkbox,
            self.extension_c_checkbox,
        ):
            cb.state(["disabled"])
        self._set_market_widgets_enabled(False)
