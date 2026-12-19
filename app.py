import threading
from tkinter import messagebox
import tkinter as tk
import datetime as dt
import tkinter as tk
import logging
from app_ui import (AppUI)
from machine import (Machine)
from memory import (Memory)
from kalshi_api import (KalshiAPI)

FILE = ".settings.json"
REFRESH_BALANCE_INTERVAL = 5

class App:
    def __init__(self, root):
        root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.root = root
        self.ui = AppUI(root, self)
        self.machines = {}
        self.login_details = None
        self.machine_settings = None
        self.market_settings = {market: {} for market in ['KXBTC15M', 'KXETH15M', 'KXSOL15M', 'KXXRP15M']}
        self.memory = Memory(FILE)
        self.kalshi_api = None
        self.balance = 0
        self.refresh_balance_thread = threading.Event()
        self.refresh_balance_running = False
        self.portfolio = None
        self.machines_running = False
        self.extensions = None

        self.load_memory()

    def on_closing(self):
        self.save_memory()
        self.root.destroy()

    def load_memory(self):
        try:
            ui = self.ui
            data = self.memory.get_file_data(False)
            self.login_details = data["login_details"]
            ui.api_key_entry.delete(0, tk.END)
            ui.api_key_entry.insert(0,self.login_details['api_key'])
            ui.private_key_path_entry.delete(0, tk.END)
            ui.private_key_path_entry.insert(0,self.login_details['private_path'])
            env = self.login_details.get("env","")

            machine_settings = data["machine_settings"]
            self.machine_settings = machine_settings
            market_wait_time=machine_settings.get("wait_time","")
            ui.market_wait_time.delete(0, tk.END)
            ui.market_wait_time.insert(
                0, market_wait_time
            )

            min_balance=machine_settings.get("balance_minimum", "")
            ui.minimum_balance.delete(0, tk.END)
            ui.minimum_balance.insert(
                0, min_balance
            )

            constant_bankroll=machine_settings.get("constant_bankroll", "")
            ui.constant_bankroll.delete(0, tk.END)
            ui.constant_bankroll.insert(
                0, constant_bankroll
            )

            disable_when=machine_settings.get("disable_when", "")
            ui.disable_when.delete(0, tk.END)
            ui.disable_when.insert(
                0, disable_when
            )

            minimum_price=machine_settings.get("minimum_price", "")
            ui.minimum_price.delete(0, tk.END)
            ui.minimum_price.insert(
                0, minimum_price
            )

            btc_edge_minimum=machine_settings.get("KXBTC15M_edge_minimum", "")
            ui.btc_edge_min_entry.delete(0, tk.END)
            ui.btc_edge_min_entry.insert(
                0, btc_edge_minimum
            )

            eth_edge_minimum=machine_settings.get("KXETH15M_edge_minimum", "")
            ui.eth_edge_min_entry.delete(0, tk.END)
            ui.eth_edge_min_entry.insert(
                0, eth_edge_minimum
            )

            sol_edge_minimum=machine_settings.get("KXSOL15M_edge_minimum", "")
            ui.sol_edge_min_entry.delete(0, tk.END)
            ui.sol_edge_min_entry.insert(
                0, sol_edge_minimum
            )

            xrp_edge_minimum=machine_settings.get("KXXRP15M_edge_minimum", "")
            ui.xrp_edge_min_entry.delete(0, tk.END)
            ui.xrp_edge_min_entry.insert(
                0, xrp_edge_minimum
            )

            btc_market_cap=machine_settings.get("KXBTC15M_market_cap", "")
            ui.btc_market_cap.delete(0, tk.END)
            ui.btc_market_cap.insert(
                0, btc_market_cap
            )

            eth_market_cap=machine_settings.get("KXETH15M_market_cap", "")
            ui.eth_market_cap.delete(0, tk.END)
            ui.eth_market_cap.insert(
                0, eth_market_cap
            )

            sol_market_cap=machine_settings.get("KXSOL15M_market_cap", "")
            ui.sol_market_cap.delete(0, tk.END)
            ui.sol_market_cap.insert(
                0, sol_market_cap
            )

            xrp_market_cap=machine_settings.get("KXXRP15M_market_cap", "")
            ui.xrp_market_cap.delete(0, tk.END)
            ui.xrp_market_cap.insert(
                0, xrp_market_cap
            )

            kelly_fraction = machine_settings.get("kelly_fraction","")
            if kelly_fraction in ("QUARTER_KELLY","HALF_KELLY","FULL_KELLY"):
                ui.kelly_fraction.set(kelly_fraction)

            btc_estimation_method = machine_settings.get("KXBTC15M_estimation_method","")
            if btc_estimation_method in ('Ensemble','Ensemble_2','Brier Weighted Mix','Lognormal','Empirical','AbliterationT', 'WateverThisIs','Historical','AblT2','Jump','Mix'):
                ui.btc_estimation_method.set(btc_estimation_method)

            eth_estimation_method = machine_settings.get("KXETH15M_estimation_method","")
            if eth_estimation_method in ('Ensemble','Ensemble_2','Brier Weighted Mix','Lognormal','Empirical','AbliterationT', 'WateverThisIs','Historical','AblT2','Jump','Mix'):
                ui.eth_estimation_method.set(eth_estimation_method)

            sol_estimation_method = machine_settings.get("KXSOL15M_estimation_method","")
            if sol_estimation_method in ('Ensemble','Ensemble_2','Brier Weighted Mix','Lognormal','Empirical','AbliterationT', 'WateverThisIs','Historical','AblT2','Jump','Mix'):
                ui.sol_estimation_method.set(sol_estimation_method)

            xrp_estimation_method = machine_settings.get("KXXRP15M_estimation_method","")
            if xrp_estimation_method in ('Ensemble','Ensemble_2','Brier Weighted Mix','Lognormal','Empirical','AbliterationT', 'WateverThisIs','Historical','AblT2','Jump','Mix'):
                ui.xrp_estimation_method.set(xrp_estimation_method)
                
            if env in ("Demo","Production"):
                ui.environment.set(env)

            extensions = data["extensions"]
            self.extensions = extensions
            extension_a=extensions.get("extension_a", False)
            ui.extension_a_bool.set(extension_a)
            
            extension_b=extensions.get("extension_b", False)
            ui.extension_b_bool.set(extension_b)

            extension_c=extensions.get("extension_c", False)
            ui.extension_c_bool.set(extension_c)

            extension_d=extensions.get("extension_d", False)
            ui.extension_d_bool.set(extension_d)

            extension_e=extensions.get("extension_e", False)
            ui.extension_e_bool.set(extension_e)

            extension_f=extensions.get("extension_f", False)
            ui.extension_f_bool.set(extension_f)

            extension_g=extensions.get("extension_g", False)
            ui.extension_g_bool.set(extension_g)

            extension_h=extensions.get("extension_h", False)
            ui.extension_h_bool.set(extension_h)

            extension_i=extensions.get("extension_i", False)
            ui.extension_i_bool.set(extension_i)

            for market in ['KXBTC15M', 'KXETH15M', 'KXSOL15M', 'KXXRP15M']:
                self.market_settings[market] = data[f"{market}_settings"]

            ui.enable_m_a.set(self.market_settings["KXBTC15M"].get("market_enabled", False))
            ui.enable_m_b.set(self.market_settings["KXETH15M"].get("market_enabled", False))
            ui.enable_m_c.set(self.market_settings["KXSOL15M"].get("market_enabled", False))
            ui.enable_m_d.set(self.market_settings["KXXRP15M"].get("market_enabled", False))

        except Exception as exc:
            print(str(exc))

    def save_memory(self):
        try:
            data = self.memory.get_file_data(False)
            ui = self.ui
            api_key = ui.api_key_entry.get().strip()
            private_path = ui.private_key_path_entry.get().strip()
            env = ui.environment.get()
            login_details = {"api_key": api_key, "private_path": private_path, "env": env}
            self.login_details = login_details
            data["login_details"] = self.login_details
            machine_settings = {
                "balance_minimum": str(ui.minimum_balance.get().strip()),
                "constant_bankroll": str(ui.constant_bankroll.get().strip()),
                "disable_when": str(ui.disable_when.get().strip()),
                "minimum_price": str(ui.minimum_price.get().strip()),
                "wait_time": str(ui.market_wait_time.get()),
                "kelly_fraction": ui.kelly_fraction.get(),
                "KXBTC15M_edge_minimum": str(ui.btc_edge_min_entry.get()),
                "KXETH15M_edge_minimum": str(ui.eth_edge_min_entry.get()),
                "KXSOL15M_edge_minimum": str(ui.sol_edge_min_entry.get()),
                "KXXRP15M_edge_minimum": str(ui.xrp_edge_min_entry.get()),
                "time_in_force": ui.time_in_force.get(),
               # "estimation_method": ui.estimation_method.get(),
                #"market_cap": str(ui.market_cap.get().strip()),
                "KXBTC15M_market_cap": str(ui.btc_market_cap.get().strip()),
                "KXETH15M_market_cap": str(ui.eth_market_cap.get().strip()),
                "KXSOL15M_market_cap": str(ui.sol_market_cap.get().strip()),
                "KXXRP15M_market_cap": str(ui.xrp_market_cap.get().strip()),
                "KXBTC15M_estimation_method": ui.btc_estimation_method.get(),
                "KXETH15M_estimation_method": ui.eth_estimation_method.get(),
                "KXSOL15M_estimation_method": ui.sol_estimation_method.get(),
                "KXXRP15M_estimation_method": ui.xrp_estimation_method.get(),
            }
            self.machine_settings = machine_settings
            data["machine_settings"] = self.machine_settings
            extensions = {
                "extension_a": ui.extension_a_bool.get(),
                "extension_b": ui.extension_b_bool.get(),
                "extension_c": ui.extension_c_bool.get(),
                "extension_d": ui.extension_d_bool.get(),
                "extension_e": ui.extension_e_bool.get(),
                "extension_f": ui.extension_f_bool.get(),
                "extension_g": ui.extension_g_bool.get(),
                "extension_h": ui.extension_h_bool.get(),
                "extension_i": ui.extension_i_bool.get()
            }
            self.extensions = extensions
            data["extensions"] = self.extensions
            btc_settings = {
                "market_enabled": ui.enable_m_a.get()
            }
            eth_settings = {
                "market_enabled": ui.enable_m_b.get()
            }
            sol_settings = {
                "market_enabled": ui.enable_m_c.get()
            }
            xrp_settings = {
               "market_enabled": ui.enable_m_d.get()
            }
            self.market_settings["KXBTC15M"] = btc_settings
            self.market_settings["KXETH15M"] = eth_settings
            self.market_settings["KXSOL15M"] = sol_settings
            self.market_settings["KXXRP15M"] = xrp_settings

            for market in ['KXBTC15M', 'KXETH15M', 'KXSOL15M', 'KXXRP15M']:
                data[f"{market}_settings"] = self.market_settings[market]

            self.memory.save_to_file(data)
        except Exception as exc:
            print(str(exc))

    def run_worker(self, job, success, error=None):
        def worker():
            try:
                result = job()
            except Exception as exc:
                self.root.after(0, lambda e=str(exc):
                                (error(e) if error else messagebox.showinfo('Error:', e)))
            else:
                self.root.after(0, lambda result=result: success(result))
        threading.Thread(target=worker, daemon=True).start()

    def init_machines(self):
        ui = self.ui
        self.machines.update({"KXBTC15M": Machine(self.root, ui.machine_panels[0], "KXBTC15M", self.login_details, self)})
        self.machines.update({"KXETH15M": Machine(self.root, ui.machine_panels[1], "KXETH15M", self.login_details, self)})
        self.machines.update({"KXSOL15M": Machine(self.root, ui.machine_panels[2], "KXSOL15M", self.login_details, self)})
        self.machines.update({"KXXRP15M": Machine(self.root, ui.machine_panels[3],  "KXXRP15M", self.login_details, self)})

    def connect_to_api(self):
        ui = self.ui
        self.save_memory()

        ui.api_connection_label.config(text='Connecting…')

        def job():
            self.kalshi_api = KalshiAPI(
                self.login_details['api_key'],
                self.login_details['private_path'],
                self.login_details['env']
                )
            self.init_machines()
            return True

        def success(result):
            if result == True:
                print("a")
            else:
                print("aw")
            if self.refresh_balance_running == False:
                self.start_refresh_balance(5)
            ui.api_connection_label.config(text='Connected')
            ui.connect_button.configure(state='disabled')

        self.run_worker(job, success,
            lambda error: (self.ui.api_connection_label.config(text='Not connected'),
                            messagebox.showinfo('Error:', str(error))))

    def execute_machines(self):
        self.save_memory()
        self.load_memory()
        
        if self.machines_running:
            if self._next_machine_start is not None:
                self.root.after_cancel(self._next_machine_start)
                self._next_machine_start = None

            for machine in self._started_machines:
                machine.gambling_puppy.toggle_execution_loop()
            self._started_machines.clear()

            self.machines_running = False
            self.ui.execute_loop_button.config(text="Execute")
            self.ui.reenable_all_ui_buttons()
            return

        enabled_machines = [
            machine
            for enabled, machine in (
                (self.ui.enable_m_a, self.machines["KXBTC15M"]),
                (self.ui.enable_m_b, self.machines["KXETH15M"]),
                (self.ui.enable_m_c, self.machines["KXSOL15M"]),
                (self.ui.enable_m_d, self.machines["KXXRP15M"]),
            )
            if enabled.get()
        ]
        if not enabled_machines:
            return

        stagger_ms = 1000
        self._next_machine_start = None
        self._started_machines = []
        self.machines_running = True
        self.ui.execute_loop_button.config(text="Halt")
        self.ui.disable_all_ui_buttons()

        def start_next(index):
            self._next_machine_start = None
            machine = enabled_machines[index]
            machine.gambling_puppy.toggle_execution_loop()
            self._started_machines.append(machine)

            if index + 1 < len(enabled_machines):
                self._next_machine_start = self.root.after(
                    stagger_ms, start_next, index + 1
                )

        start_next(0)

    def start_refresh_balance(self, interval):
        kalshi_api = self.kalshi_api
        self.refresh_balance_running = True

        def worker():
            try:
                self.refresh_balance_loop(kalshi_api, interval)
            except Exception as exc:
                messagebox.showinfo('Error:', str(exc))        
            finally:
                self.refresh_balance_thread.set()
                self.refresh_balance_running = False

        threading.Thread(target=worker, daemon=True).start()

    def refresh_balance_loop(self, api, interval):
        try:
            self.refresh_balance(api)
        except Exception as exc:
            logging.warning('%s metadata: %s', 'Idk', exc)

        while not self.refresh_balance_thread.wait(interval):
            try:
                self.refresh_balance(api)
            except Exception:
                continue
            continue

    def refresh_balance(self, api):
        self.portfolio = api.get('/portfolio/balance')
        balance = self.portfolio['balance'] / 100
        if not balance:
            raise Exception('Balance cannot be retrieved')
        
        line =f'Available balance: ${balance:.2f}'
        time = f'Last updated (UTC): {dt.datetime.now(dt.timezone.utc)}'

        if self.ui.balance_label.cget("text") != line:
            self.root.after(
                0,
                lambda t=line,a=time: (
                    self.ui.balance_label.config(text=f"{t}"),
                    self.ui.last_updated_label.config(text=f"{a}")
                ),
            )
        self.balance = balance


