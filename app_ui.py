import tkinter as tk
from tkinter import ttk, filedialog

class AppUI:
    def __init__(self, root, app):
        self.root = root
        self.app = app
        self.root.title('Crypto 15M Market Kalshi Bot')
        self.root.state('zoomed')
        self.root.minsize(680, 450) 
        self.machine_panels = []
        
        self.build_ui()

    def build_ui(self):
        self.build_panels()
        self.build_auth()
        self.build_machine_settings_ui()
  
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

    def build_machine_settings_ui(self):
        frame = ttk.Frame(self.settings_panel)
        frame.grid(row=0, column=1, sticky="nsew", padx=(5, 0), pady=6)

        frame.columnconfigure(0, weight=1, uniform="overview")
        frame.columnconfigure(1, weight=1, uniform="overview")
        frame.columnconfigure(2, weight=1, uniform="overview")
        frame.columnconfigure(3, weight=1, uniform="overview")
        frame.columnconfigure(4, weight=2, uniform="overview")
        frame.columnconfigure(5, weight=2, uniform="overview")

        frame.rowconfigure(0, weight=1)

        left = ttk.LabelFrame(frame, text="Machine settings", padding=8)
        left.grid(row=0, column=5, sticky="nsew", padx=(0, 4))

        right = ttk.LabelFrame(frame, text="Extensions", padding=8)
        right.grid(row=0, column=4, sticky="nsew", padx=(4, 0))

        btc = ttk.LabelFrame(frame, text="btc", padding=8)
        btc.grid(row=0, column=0, sticky="nsew", padx=(4, 0))

        eth = ttk.LabelFrame(frame, text="eth", padding=8)
        eth.grid(row=0, column=1, sticky="nsew", padx=(4, 0))

        sol = ttk.LabelFrame(frame, text="sol", padding=8)
        sol.grid(row=0, column=2, sticky="nsew", padx=(4, 0))

        xrp = ttk.LabelFrame(frame, text="xrp", padding=8)
        xrp.grid(row=0, column=3, sticky="nsew", padx=(4, 0))

        row = ttk.Frame(left); row.pack(fill='x', pady=(6, 2))
        self.execute_loop_button = ttk.Button(row, text='Execute', command=self.app.execute_machines)
        self.execute_loop_button.pack(side='left')

        row = ttk.Frame(btc); row.pack(fill='x', pady=(6, 2))
        self.enable_m_a = tk.BooleanVar(value=True)
        self.enable_m_a_checkbox = ttk.Checkbutton(
            row,
            text="BTC",
            variable=self.enable_m_a,
            command=None
        )
        self.enable_m_a_checkbox.pack(side='left')

        row = ttk.Frame(btc); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Estimation method: ', width = 17).pack(side='left')
        row = ttk.Frame(btc); row.pack(fill='x', pady=(6, 2))
        self.btc_estimation_method = tk.StringVar(value='Mix')
        self.btc_estimation_method_combo = ttk.Combobox(
        row,
        textvariable=self.btc_estimation_method,
        values=['Ensemble','Lognormal','Empirical','AbliterationT', 'WateverThisIs','Historical','AblT2','Jump','Mix','Ensemble_2'],
        state="readonly",
        width=18
        )
        self.btc_estimation_method_combo.pack(side="left", padx=5)

        row = ttk.Frame(btc); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Market cap').pack(side='left')
        row = ttk.Frame(btc); row.pack(fill='x', pady=(6, 2))
        self.btc_market_cap = ttk.Spinbox(row, from_=0, to=1, increment=0.01,width=7)
        self.btc_market_cap.insert(0, '0.04')
        self.btc_market_cap.pack(side='left', padx=5)

        row = ttk.Frame(btc); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Edge min:').pack(side='left')
        self.btc_edge_min_entry = ttk.Spinbox(row, from_=0, to=1, increment=0.01,width=7)
        self.btc_edge_min_entry.pack(side='left', padx=5)

        row = ttk.Frame(eth); row.pack(fill='x', pady=(6, 2))
        self.enable_m_b = tk.BooleanVar(value=True)
        self.enable_m_b_checkbox = ttk.Checkbutton(
            row,
            text="ETH",
            variable=self.enable_m_b,
            command=None
        )
        self.enable_m_b_checkbox.pack(side='left')

        row = ttk.Frame(eth); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Estimation method: ', width = 17).pack(side='left')
        row = ttk.Frame(eth); row.pack(fill='x', pady=(6, 2))
        self.eth_estimation_method = tk.StringVar(value='Mix')
        self.eth_estimation_method_combo = ttk.Combobox(
        row,
        textvariable=self.eth_estimation_method,
        values=['Ensemble','Lognormal','Empirical','AbliterationT', 'WateverThisIs','Historical','AblT2','Jump','Mix','Ensemble_2'],
        state="readonly",
        width=18
        )
        self.eth_estimation_method_combo.pack(side="left", padx=5)

        row = ttk.Frame(eth); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Market cap').pack(side='left')
        row = ttk.Frame(eth); row.pack(fill='x', pady=(6, 2))
        self.eth_market_cap = ttk.Spinbox(row, from_=0, to=1, increment=0.01,width=7)
        self.eth_market_cap.insert(0, '0.04')
        self.eth_market_cap.pack(side='left', padx=5)

        row = ttk.Frame(eth); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Edge min:').pack(side='left')
        self.eth_edge_min_entry = ttk.Spinbox(row, from_=0, to=1, increment=0.01,width=7)
        self.eth_edge_min_entry.pack(side='left', padx=5)

        row = ttk.Frame(sol); row.pack(fill='x', pady=(6, 2))
        self.enable_m_c = tk.BooleanVar(value=True)
        self.enable_m_c_checkbox = ttk.Checkbutton(
            row,
            text="SOL",
            variable=self.enable_m_c,
            command=None
        )
        self.enable_m_c_checkbox.pack(side='left')

        row = ttk.Frame(sol); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Estimation method: ', width = 17).pack(side='left')
        row = ttk.Frame(sol); row.pack(fill='x', pady=(6, 2))
        self.sol_estimation_method = tk.StringVar(value='Mix')
        self.sol_estimation_method_combo = ttk.Combobox(
        row,
        textvariable=self.sol_estimation_method,
        values=['Ensemble','Lognormal','Empirical','AbliterationT', 'WateverThisIs','Historical','AblT2','Jump','Mix','Ensemble_2'],
        state="readonly",
        width=18
        )
        self.sol_estimation_method_combo.pack(side="left", padx=5)

        row = ttk.Frame(sol); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Market cap').pack(side='left')
        row = ttk.Frame(sol); row.pack(fill='x', pady=(6, 2))
        self.sol_market_cap = ttk.Spinbox(row, from_=0, to=1, increment=0.01,width=7)
        self.sol_market_cap.insert(0, '0.04')
        self.sol_market_cap.pack(side='left', padx=5)

        row = ttk.Frame(sol); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Edge min:').pack(side='left')
        self.sol_edge_min_entry = ttk.Spinbox(row, from_=0, to=1, increment=0.01,width=7)
        self.sol_edge_min_entry.pack(side='left', padx=5)

        row = ttk.Frame(xrp); row.pack(fill='x', pady=(6, 2))
        self.enable_m_d = tk.BooleanVar(value=True)
        self.enable_m_d_checkbox = ttk.Checkbutton(
            row,
            text="XRP",
            variable=self.enable_m_d,
            command=None
        )
        self.enable_m_d_checkbox.pack(side='left')

        row = ttk.Frame(xrp); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Estimation method: ', width = 17).pack(side='left')
        row = ttk.Frame(xrp); row.pack(fill='x', pady=(6, 2))
        self.xrp_estimation_method = tk.StringVar(value='Mix')
        self.xrp_estimation_method_combo = ttk.Combobox(
        row,
        textvariable=self.xrp_estimation_method,
        values=['Ensemble','Lognormal','Empirical','AbliterationT', 'WateverThisIs','Historical','AblT2','Jump','Mix','Ensemble_2'],
        state="readonly",
        width=18
        )
        self.xrp_estimation_method_combo.pack(side="left", padx=5)

        row = ttk.Frame(xrp); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Market cap').pack(side='left')
        row = ttk.Frame(xrp); row.pack(fill='x', pady=(6, 2))
        self.xrp_market_cap = ttk.Spinbox(row, from_=0, to=1, increment=0.01,width=7)
        self.xrp_market_cap.insert(0, '0.04')
        self.xrp_market_cap.pack(side='left', padx=5)

        row = ttk.Frame(xrp); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Edge min:').pack(side='left')
        self.xrp_edge_min_entry = ttk.Spinbox(row, from_=0, to=1, increment=0.01,width=7)
        self.xrp_edge_min_entry.pack(side='left', padx=5)

        row = ttk.Frame(left); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Market wait time').pack(side='left')
        self.market_wait_time = ttk.Entry(row, width=7)
        self.market_wait_time.pack(side='left', padx=5)

        #row = ttk.Frame(left); row.pack(fill='x', pady=(6, 2))
        #ttk.Label(row, text='Estimation method: ', width = 17).pack(side='left')
        #self.estimation_method = tk.StringVar(value='Mix')
        #self.estimation_method_combo = ttk.Combobox(
        #row,
        #textvariable=self.estimation_method,
        #values=['Ensemble','Lognormal','Empirical','AbliterationT', 'WateverThisIs','Historical','AblT2','Jump','Mix','Ensemble_2'],
        #state="readonly",
        #width=18
        #)
        #self.estimation_method_combo.pack(side="left", padx=5)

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

        #row = ttk.Frame(left); row.pack(fill='x', pady=(6, 2))
        #ttk.Label(row, text='Per market cap').pack(side='left')
        #self.market_cap = ttk.Spinbox(row, from_=0, to=1, increment=0.01,width=7)
       # self.market_cap.insert(0, '0.04')
        #self.market_cap.pack(side='left', padx=5)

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

        row = ttk.Frame(right); row.pack(fill='x')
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
            text="Use Decimal contracts",
            variable=self.extension_c_bool,
            command=None
        )
        self.extension_c_checkbox.pack(side='left')

        row = ttk.Frame(right); row.pack(fill='x')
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
            text="Consider brier scores",
            variable=self.extension_f_bool,
            command=None
        )
        self.extension_f_checkbox.pack(side='left')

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
            text="Disable purchasing when _ minutes left",
            variable=self.extension_h_bool,
            command=None
        )
        self.extension_h_checkbox.pack(side='left')

        row = ttk.Frame(right); row.pack(fill='x')
        ttk.Label(row, text='   Minutes').pack(side='left')
        self.disable_when = ttk.Entry(row, width=7)
        self.disable_when.pack(side='left', padx=5)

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
        self.minimum_balance.configure(state='normal')
        #self.estimation_method_combo.configure(state='normal')
        self.btc_estimation_method_combo.configure(state='normal')
        self.eth_estimation_method_combo.configure(state='normal')
        self.sol_estimation_method_combo.configure(state='normal')
        self.xrp_estimation_method_combo.configure(state='normal')
        self.market_wait_time.configure(state='normal')
        self.btc_edge_min_entry.configure(state='normal')
        self.eth_edge_min_entry.configure(state='normal')
        self.sol_edge_min_entry.configure(state='normal')
        self.xrp_edge_min_entry.configure(state='normal')
        self.extension_a_checkbox.state(["!disabled"])
        self.extension_b_checkbox.state(["!disabled"])
        self.extension_c_checkbox.state(["!disabled"])
        self.extension_d_checkbox.state(["!disabled"])
        self.extension_e_checkbox.state(["!disabled"])
        self.extension_f_checkbox.state(["!disabled"])
        self.extension_g_checkbox.state(["!disabled"])
        self.extension_h_checkbox.state(["!disabled"])
        self.enable_m_a_checkbox.state(["!disabled"])
        self.enable_m_b_checkbox.state(["!disabled"])
        self.enable_m_c_checkbox.state(["!disabled"])
        self.enable_m_d_checkbox.state(["!disabled"])
        self.time_in_force_combo.configure(state='normal')
        self.btc_market_cap.configure(state='normal')
        self.eth_market_cap.configure(state='normal')
        self.sol_market_cap.configure(state='normal')
        self.xrp_market_cap.configure(state='normal')
        
        #self.market_cap.configure(state='normal')

    def disable_all_ui_buttons(self):
        self.kelly_fraction_combo.configure(state='disabled')
        self.constant_bankroll.configure(state='disabled')
        self.disable_when.configure(state='disabled')
        self.minimum_balance.configure(state='disabled')
        self.minimum_balance.configure(state='disabled')
        #self.estimation_method_combo.configure(state='disabled')
        self.btc_estimation_method_combo.configure(state='disabled')
        self.eth_estimation_method_combo.configure(state='disabled')
        self.sol_estimation_method_combo.configure(state='disabled')
        self.xrp_estimation_method_combo.configure(state='disabled')
        self.market_wait_time.configure(state='disabled')
        self.btc_edge_min_entry.configure(state='disabled')
        self.eth_edge_min_entry.configure(state='disabled')
        self.sol_edge_min_entry.configure(state='disabled')
        self.xrp_edge_min_entry.configure(state='disabled')
        self.extension_a_checkbox.state(["disabled"])
        self.extension_b_checkbox.state(["disabled"])
        self.extension_c_checkbox.state(["disabled"])
        self.extension_d_checkbox.state(["disabled"])
        self.extension_e_checkbox.state(["disabled"])
        self.extension_f_checkbox.state(["disabled"])
        self.extension_g_checkbox.state(["disabled"])
        self.extension_h_checkbox.state(["disabled"])
        self.enable_m_a_checkbox.state(["disabled"])
        self.enable_m_b_checkbox.state(["disabled"])
        self.enable_m_c_checkbox.state(["disabled"])
        self.enable_m_d_checkbox.state(["disabled"])
        self.time_in_force_combo.configure(state='disabled')
        self.btc_market_cap.configure(state='disabled')
        self.eth_market_cap.configure(state='disabled')
        self.sol_market_cap.configure(state='disabled')
        self.xrp_market_cap.configure(state='disabled')
       # self.market_cap.configure(state='disabled')

