import tkinter as tk
from tkinter import ttk, filedialog

from config import (MARKETS, ESTIMATION_METHODS)

class AppUI:
    def __init__(self, root, app):
        self.root = root
        self.app = app
        self.root.title('Gamblin\'Kitty')
        self.root.state('zoomed')
        self.root.minsize(680, 450) 
        self.machine_panels = []
        self.frame = None
        self.machine_enabled = {market: None for market in MARKETS}
        self.machine_enabled_checkbox = {market: None for market in MARKETS}
        self.machine_estimation_method = {market: None for market in MARKETS}
        self.machine_estimation_method_combo = {market: None for market in MARKETS}
        self.machine_market_cap = {market: None for market in MARKETS}
        self.machine_edge_min = {market: None for market in MARKETS}
        self.machine_edge_max = {market: None for market in MARKETS}
        self.build_ui()

    def build_ui(self):
        self.build_panels()
        self.build_auth()
        self.build_settings_ui()
        col_idx = 0
        for m in MARKETS:
            self.build_machine_ui(m, col_idx)
            col_idx+=1
  
    def build_panels(self):
        self.main_frame = ttk.Frame(self.root)
        self.main_frame.pack(fill="both", expand=True, padx=5, pady=5)
        self.main_frame.columnconfigure(0, weight=1)
        self.main_frame.rowconfigure(1, weight=1)

        self.settings_panel = ttk.Frame(self.main_frame)
        self.settings_panel.grid(row=0, column=0, sticky="ew", pady=(0, 5))

        self.markets_frame = ttk.Frame(self.main_frame)
        self.markets_frame.grid(row=1, column=0, sticky="nsew")
        self.markets_frame.rowconfigure(0, weight=1)

        machine_panels = [ttk.Frame(self.markets_frame) for _ in range(4)]

        for column, panel in enumerate(machine_panels):
            self.markets_frame.columnconfigure(column, weight=1, uniform="markets")
            panel.grid(row=0, column=column, sticky="nsew", padx=2)

        self.machine_panels = machine_panels
        self.settings_panel.columnconfigure(1, weight=1)

    def build_auth(self):
        frame = ttk.LabelFrame(self.settings_panel, text="Kalshi API connection", padding=10)
        frame.grid(row=0, column=0, sticky="nsew", padx=(0, 5), pady=6)

        self.balance_label = ttk.Label(frame, text='Available balance: —', font=('Segoe UI', 14, 'bold'))
        self.balance_label.pack(anchor='w')

        row = ttk.Frame(frame); row.pack(fill='x', pady=5)
        self.last_updated_label = ttk.Label(row, text='Last updated: -')
        self.last_updated_label.pack(side='left')
        
        row = ttk.Frame(frame); row.pack(fill='x', pady=5)
        
        ttk.Label(row, text='Environment:', width=14).pack(side='left')
        self.environment = tk.StringVar(value="Production")
        self.environment_combo_box = ttk.Combobox(row, textvariable=self.environment, values=["Production","Demo"],state='readonly', width=15)
        self.environment_combo_box.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=3)
        ttk.Label(row, text='API Key ID:', width=14).pack(side='left')
        self.api_key_entry = ttk.Entry(row,width=30,show='*')
        self.api_key_entry.pack(side='left', fill='x', expand=False)

        row = ttk.Frame(frame); row.pack(fill='x', pady=3)
        ttk.Label(row, text='PEM Path:', width=14).pack(side='left')
        self.private_key_path_entry = ttk.Entry(row, width=30)
        self.private_key_path_entry.pack(side='left', fill='x', expand=False)
        self.browse_button = ttk.Button(row, text="Browse…", command=self.browse_pem)
        self.browse_button.pack(side="left", padx=(6, 0))

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        self.connect_button = ttk.Button(row, text='Connect', command=self.app.connect_to_api)
        self.connect_button.pack(side='left')
        self.api_connection_label = ttk.Label(row, text='Not connected', foreground='chocolate1')
        self.api_connection_label.pack(side='left', padx=12)

        ttk.Label(row, text='Balance minimum').pack(side='left')
        self.minimum_balance = ttk.Entry(row, width=7)
        self.minimum_balance.pack(side='left', padx=5)

    def build_settings_ui(self):
        frame = ttk.Frame(self.settings_panel)
        frame.grid(row=0, column=1, sticky="nsew", padx=(5, 0), pady=6)

        frame.columnconfigure(0, weight=1, uniform="overview")
        frame.columnconfigure(1, weight=1, uniform="overview")
        frame.columnconfigure(2, weight=1, uniform="overview")
        frame.columnconfigure(3, weight=2, uniform="overview")
        frame.columnconfigure(4, weight=2, uniform="overview")
        frame.columnconfigure(5, weight=2, uniform="overview")
        frame.rowconfigure(0, weight=1)
        self.frame = frame

        leftleft = ttk.LabelFrame(frame, text="Schedule", padding=8)
        leftleft.grid(row=0, column=3, sticky="nsew", padx=(0, 4))

        left = ttk.LabelFrame(frame, text="Machine settings", padding=8)
        left.grid(row=0, column=5, sticky="nsew", padx=(0, 4))

        right = ttk.LabelFrame(frame, text="Extensions", padding=8)
        right.grid(row=0, column=4, sticky="nsew", padx=(4, 0))

        row = ttk.Frame(left); row.pack(fill='x', pady=(6, 2))
        self.execute_loop_button = ttk.Button(row, text='Execute', command=self.app.execute_machines)
        self.execute_loop_button.pack(side='left')

        row = ttk.Frame(left); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Market wait time').pack(side='left')
        self.market_wait_time = ttk.Entry(row, width=7)
        self.market_wait_time.pack(side='left', padx=5)

        row = ttk.Frame(left); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Buy time in force: ', width = 15).pack(side='left')
                
        self.time_in_force = tk.StringVar(value="immediate_or_cancel")

        self.time_in_force_combo = ttk.Combobox(
        row,
        textvariable=self.time_in_force,
        values=[
            "immediate_or_cancel","fill_or_kill"
        ],
        state="readonly",
        width=18
        )
        self.time_in_force_combo.pack(side="left", padx=5)

        row = ttk.Frame(left); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text="Kelly Fraction:", width=13).pack(side="left")
        self.kelly_fraction = tk.StringVar(value="QUARTER_KELLY")
        self.kelly_fraction_combo = ttk.Combobox(
        row,
        textvariable=self.kelly_fraction,
        values=[
            "FULL_KELLY",
            "HALF_KELLY",
            "QUARTER_KELLY",
        ],
        state="readonly",
        width=18
        )
        self.kelly_fraction_combo.pack(side="left", padx=5)

        row = ttk.Frame(right); row.pack(fill='x')
        self.extension_a_bool = tk.BooleanVar(value=False)
        self.extension_a_checkbox = ttk.Checkbutton(
            row,
            text="Use manual bankroll",
            variable=self.extension_a_bool,
            command=None
        )
        self.extension_a_checkbox.pack(side='left')

        row = ttk.Frame(right); row.pack(fill='x')
        ttk.Label(row, text='   Manual bankroll').pack(side='left')
        self.constant_bankroll = ttk.Entry(row, width=7)
        self.constant_bankroll.pack(side='left', padx=5)

        row = ttk.Frame(left); row.pack(fill='x')
        self.extension_b_bool = tk.BooleanVar(value=False)
        self.extension_b_checkbox = ttk.Checkbutton(
            row,
            text="Disable ordering",
            variable=self.extension_b_bool,
            command=None
        )
        self.extension_b_checkbox.pack(side='left')

        row = ttk.Frame(right); row.pack(fill='x')
        self.extension_c_bool = tk.BooleanVar(value=False)
        self.extension_c_checkbox = ttk.Checkbutton(
            row,
            text="Block purchase window 11-14.5 min",
            variable=self.extension_c_bool,
            command=None
        )
        self.extension_c_checkbox.pack(side='left')

        row = ttk.Frame(left); row.pack(fill='x')
        self.extension_d_bool = tk.BooleanVar(value=False)
        self.extension_d_checkbox = ttk.Checkbutton(
            row,
            text="Enable auto sell",
            variable=self.extension_d_bool,
            command=None
        )
        self.extension_d_checkbox.pack(side='left')

        row = ttk.Frame(right); row.pack(fill='x')
        self.extension_e_bool = tk.BooleanVar(value=False)
        self.extension_e_checkbox = ttk.Checkbutton(
            row,
            text="Allow up to 2 orders per market",
            variable=self.extension_e_bool,
            command=None
        )
        self.extension_e_checkbox.pack(side='left')

        row = ttk.Frame(right); row.pack(fill='x')
        self.extension_f_bool = tk.BooleanVar(value=False)
        self.extension_f_checkbox = ttk.Checkbutton(
            row,
            text="Close ordering at _ minutes",
            variable=self.extension_f_bool,
            command=None
        )
        self.extension_f_checkbox.pack(side='left')

        row = ttk.Frame(right); row.pack(fill='x')
        ttk.Label(row, text='Minutes').pack(side='left')
        self.disable_when = ttk.Entry(row, width=7)
        self.disable_when.pack(side='left', padx=5)

        row = ttk.Frame(right); row.pack(fill='x')
        self.extension_g_bool = tk.BooleanVar(value=False)
        self.extension_g_checkbox = ttk.Checkbutton(
            row,
            text="Add spread to limit",
            variable=self.extension_g_bool,
            command=None
        )
        self.extension_g_checkbox.pack(side='left')

        row = ttk.Frame(right); row.pack(fill='x')
        self.extension_h_bool = tk.BooleanVar(value=False)
        self.extension_h_checkbox = ttk.Checkbutton(
            row,
            text="Set minimum contract price",
            variable=self.extension_h_bool,
            command=None
        )
        self.extension_h_checkbox.pack(side='left')

        row = ttk.Frame(right); row.pack(fill='x')
        ttk.Label(row, text='Price').pack(side='left')
        self.minimum_price = ttk.Entry(row, width=7)
        self.minimum_price.pack(side='left', padx=5)

        row = ttk.Frame(right); row.pack(fill='x')
        self.extension_i_bool = tk.BooleanVar(value=False)
        self.extension_i_checkbox = ttk.Checkbutton(
            row,
            text="Multiply market cap by win rate",
            variable=self.extension_i_bool,
            command=None
        )
        self.extension_i_checkbox.pack(side='left')

        row = ttk.Frame(leftleft); row.pack(fill='x')
        self.regime_a_bool = tk.BooleanVar(value=False)
        self.regime_a_checkbox = ttk.Checkbutton(
            row,
            text="Asia (0-7 EST)",
            variable=self.regime_a_bool,
            command=None
        )
        self.regime_a_checkbox.pack(side='left')

        row = ttk.Frame(leftleft); row.pack(fill='x')
        self.regime_b_bool = tk.BooleanVar(value=False)
        self.regime_b_checkbox = ttk.Checkbutton(
            row,
            text="EU / Pre-US (8-11 EST)",
            variable=self.regime_b_bool,
            command=None
        )
        self.regime_b_checkbox.pack(side='left')

        row = ttk.Frame(leftleft); row.pack(fill='x')
        self.regime_c_bool = tk.BooleanVar(value=False)
        self.regime_c_checkbox = ttk.Checkbutton(
            row,
            text="US Open (12-16 EST)",
            variable=self.regime_c_bool,
            command=None
        )
        self.regime_c_checkbox.pack(side='left')

        row = ttk.Frame(leftleft); row.pack(fill='x')
        self.regime_d_bool = tk.BooleanVar(value=False)
        self.regime_d_checkbox = ttk.Checkbutton(
            row,
            text="US Afternoon (17-20 EST)",
            variable=self.regime_d_bool,
            command=None
        )
        self.regime_d_checkbox.pack(side='left')

        row = ttk.Frame(leftleft); row.pack(fill='x')
        self.regime_e_bool = tk.BooleanVar(value=False)
        self.regime_e_checkbox = ttk.Checkbutton(
            row,
            text="Late US (21-23 EST)",
            variable=self.regime_e_bool,
            command=None
        )
        self.regime_e_checkbox.pack(side='left')

    def build_machine_ui(self, market, col_idx):
        column = ttk.LabelFrame(self.frame, text=f"{market}", padding=8)
        column.grid(row=0, column=col_idx, sticky="nsew", padx=(4, 0))

        row = ttk.Frame(column); row.pack(fill='x', pady=(6, 2))
        self.machine_enabled[market] = tk.BooleanVar(value=True)
        self.machine_enabled_checkbox[market] = ttk.Checkbutton(
            row,
            text="Enabled",
            variable=self.machine_enabled[market],
            command=None
        )
        self.machine_enabled_checkbox[market].pack(side='left')

        row = ttk.Frame(column); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Estimation method: ', width = 17).pack(side='left')
        row = ttk.Frame(column); row.pack(fill='x', pady=(6, 2))
        self.machine_estimation_method[market] = tk.StringVar(value='Historical')
        self.machine_estimation_method_combo[market] = ttk.Combobox(
        row,
        textvariable=self.machine_estimation_method[market],
        values=ESTIMATION_METHODS,
        state="readonly",
        width=18
        )
        self.machine_estimation_method_combo[market].pack(side="left", padx=5)

        row = ttk.Frame(column); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Market cap').pack(side='left')
        row = ttk.Frame(column); row.pack(fill='x', pady=(6, 2))
        self.machine_market_cap[market] = ttk.Spinbox(row, from_=0, to=1, increment=0.01,width=7)
        self.machine_market_cap[market].insert(0, '0.04')
        self.machine_market_cap[market].pack(side='left', padx=5)

        row = ttk.Frame(column); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Edge min:').pack(side='left')
        self.machine_edge_min[market] = ttk.Spinbox(row, from_=0, to=1, increment=0.01,width=7)
        self.machine_edge_min[market].pack(side='left', padx=5)

        row = ttk.Frame(column); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Edge max:').pack(side='left')
        self.machine_edge_max[market] = ttk.Spinbox(row, from_=0, to=1, increment=0.01,width=7)
        self.machine_edge_max[market].pack(side='left', padx=5)

    def browse_pem(self):
        path = filedialog.askopenfilename(
            title="Select Kalshi private key PEM",
            filetypes=[("PEM files", "*.pem"), ("All files", "*.*")]
        )
        if path:
            self.private_key_path_entry.delete(0, "end")
            self.private_key_path_entry.insert(0, path)

    def reenable_all_ui_buttons(self):
        self.kelly_fraction_combo.configure(state='normal')
        self.constant_bankroll.configure(state='normal')
        self.disable_when.configure(state='normal')
        self.minimum_price.configure(state='normal')
        self.minimum_balance.configure(state='normal')
        self.market_wait_time.configure(state='normal')
        self.extension_a_checkbox.state(["!disabled"])
        self.extension_b_checkbox.state(["!disabled"])
        self.extension_c_checkbox.state(["!disabled"])
        self.extension_d_checkbox.state(["!disabled"])
        self.extension_e_checkbox.state(["!disabled"])
        self.extension_f_checkbox.state(["!disabled"])
        self.extension_g_checkbox.state(["!disabled"])
        self.extension_h_checkbox.state(["!disabled"])
        self.extension_i_checkbox.state(["!disabled"])
        self.regime_a_checkbox.state(["!disabled"])
        self.regime_b_checkbox.state(["!disabled"])
        self.regime_c_checkbox.state(["!disabled"])
        self.regime_d_checkbox.state(["!disabled"])
        self.regime_e_checkbox.state(["!disabled"])
        self.time_in_force_combo.configure(state='normal')

        for m in self.machine_enabled_checkbox.values():
            m.state(["!disabled"])

        for m in self.machine_estimation_method_combo.values():
            m.state(["!disabled"])

        for m in self.machine_market_cap.values():
            m.configure(state='normal')

        for m in self.machine_edge_min.values():
            m.configure(state='normal')

        for m in self.machine_edge_max.values():
            m.configure(state='normal')

    def disable_all_ui_buttons(self):
        self.kelly_fraction_combo.configure(state='disabled')
        self.constant_bankroll.configure(state='disabled')
        self.disable_when.configure(state='disabled')
        self.minimum_price.configure(state='disabled')
        self.minimum_balance.configure(state='disabled')
        self.minimum_balance.configure(state='disabled')
        self.market_wait_time.configure(state='disabled')
        self.extension_a_checkbox.state(["disabled"])
        self.extension_b_checkbox.state(["disabled"])
        self.extension_c_checkbox.state(["disabled"])
        self.extension_d_checkbox.state(["disabled"])
        self.extension_e_checkbox.state(["disabled"])
        self.extension_f_checkbox.state(["disabled"])
        self.extension_g_checkbox.state(["disabled"])
        self.extension_h_checkbox.state(["disabled"])
        self.extension_i_checkbox.state(["disabled"])
        self.regime_a_checkbox.state(["disabled"])
        self.regime_b_checkbox.state(["disabled"])
        self.regime_c_checkbox.state(["disabled"])
        self.regime_d_checkbox.state(["disabled"])
        self.regime_e_checkbox.state(["disabled"])
        self.time_in_force_combo.configure(state='disabled')

        for m in self.machine_enabled_checkbox.values():
            m.state(["disabled"])

        for m in self.machine_estimation_method_combo.values():
            m.state(["disabled"])

        for m in self.machine_market_cap.values():
            m.configure(state='disabled')

        for m in self.machine_edge_min.values():
            m.configure(state='disabled')

        for m in self.machine_edge_max.values():
            m.configure(state='disabled')

