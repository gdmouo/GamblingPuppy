import threading
from tkinter import messagebox
import tkinter as tk
import datetime as dt
import logging
from logging.handlers import RotatingFileHandler
from app_ui import (AppUI)
from machine import (Machine)
from memory import (Memory)
from kalshi_api import (KalshiAPI)
from config import (MARKETS, ESTIMATION_METHODS, KELLY_FRACTIONS, TIME_IN_FORCE_OPTIONS, ENVIRONMENTS)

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
        self.memory = Memory(FILE)
        self.kalshi_api = None
        self.balance = 0
        self.refresh_balance_thread = threading.Event()
        self.refresh_balance_running = False
        self.portfolio = None
        self.machines_running = False
        self.extensions = None

        try:
            self.memory.file.parent.mkdir(parents=True, exist_ok=True)
            logging.basicConfig(handlers=[RotatingFileHandler(
                self.memory.file.with_name('monitor.log'), maxBytes=500000, backupCount=2)],
                format='%(asctime)s %(levelname)s %(message)s', level=logging.WARNING)
        except OSError:
            logging.basicConfig(level=logging.WARNING)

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

            min_balance=machine_settings.get("balance_minimum", "")
            ui.minimum_balance.delete(0, tk.END)
            ui.minimum_balance.insert(
                0, min_balance
            )

            for m in MARKETS:
                e = machine_settings.get(f"{m}_edge_minimum", "")
                market_widgets = ui.market_widgets[m]

                market_widgets["machine_edge_min"].delete(0, tk.END)
                market_widgets["machine_edge_min"].insert(
                    0, e
                )
                e = machine_settings.get(f"{m}_edge_maximum", "")
                market_widgets["machine_edge_max"].delete(0, tk.END)
                market_widgets["machine_edge_max"].insert(
                    0, e
                )
                e = machine_settings.get(f"{m}_market_cap", "")
                market_widgets["machine_market_cap"].delete(0, tk.END)
                market_widgets["machine_market_cap"].insert(
                    0, e
                )
                minimum_price=machine_settings.get(f"{m}_minimum_price", "")
                market_widgets["machine_minimum_price"].delete(0, tk.END)
                market_widgets["machine_minimum_price"].insert(
                    0, minimum_price
                )
                maximum_price=machine_settings.get(f"{m}_maximum_price", "")
                market_widgets["machine_maximum_price"].delete(0, tk.END)
                market_widgets["machine_maximum_price"].insert(
                    0, maximum_price
                )

                sit_out_interval_a=machine_settings.get(f"{m}_sit_out_interval_a", "")
                market_widgets["machine_sit_out_interval_a"].delete(0, tk.END)
                market_widgets["machine_sit_out_interval_a"].insert(
                    0, sit_out_interval_a
                )

                sit_out_interval_b=machine_settings.get(f"{m}_sit_out_interval_b", "")
                market_widgets["machine_sit_out_interval_b"].delete(0, tk.END)
                market_widgets["machine_sit_out_interval_b"].insert(
                    0, sit_out_interval_b
                )

                vol_interval_a=machine_settings.get(f"{m}_vol_interval_a", "")
                market_widgets["machine_volatility_interval_a"].delete(0, tk.END)
                market_widgets["machine_volatility_interval_a"].insert(
                    0, vol_interval_a
                )

                vol_interval_b=machine_settings.get(f"{m}_vol_interval_b", "")
                market_widgets["machine_volatility_interval_b"].delete(0, tk.END)
                market_widgets["machine_volatility_interval_b"].insert(
                    0, vol_interval_b
                )
                
                e = machine_settings.get(f"{m}_estimation_method","")
                if e in ESTIMATION_METHODS:
                    market_widgets["machine_estimation_method"].set(e)

                market_widgets["machine_enabled"].set(machine_settings.get(f"{m}_market_enabled", False))

                market_widgets["machine_extensions"]['extension_a']['value'].set(machine_settings.get(f"{m}_extension_a", False))
                market_widgets["machine_extensions"]['extension_e']['value'].set(machine_settings.get(f"{m}_extension_e", False))
                market_widgets["machine_extensions"]['extension_g']['value'].set(machine_settings.get(f"{m}_extension_g", False))
                market_widgets["machine_extensions"]['extension_i']['value'].set(machine_settings.get(f"{m}_extension_i", False))

                market_widgets["machine_regimes"]['regime_a']['value'].set(machine_settings.get(f"{m}_regime_a", False))
                market_widgets["machine_regimes"]['regime_b']['value'].set(machine_settings.get(f"{m}_regime_b", False))
                market_widgets["machine_regimes"]['regime_c']['value'].set(machine_settings.get(f"{m}_regime_c", False))
                market_widgets["machine_regimes"]['regime_d']['value'].set(machine_settings.get(f"{m}_regime_d", False))
                market_widgets["machine_regimes"]['regime_e']['value'].set(machine_settings.get(f"{m}_regime_e", False))

            kelly_fraction = machine_settings.get("kelly_fraction","")
            if kelly_fraction in KELLY_FRACTIONS:
                ui.kelly_fraction.set(kelly_fraction)

            time_in_force = machine_settings.get("time_in_force","")
            if time_in_force in TIME_IN_FORCE_OPTIONS:
                ui.time_in_force.set(time_in_force)
                
            if env in ENVIRONMENTS:
                ui.environment.set(env)

            extensions = data["extensions"]
            self.extensions = extensions

            extension_b=extensions.get("extension_b", False)
            ui.extension_b_bool.set(extension_b)

            extension_d=extensions.get("extension_d", False)
            ui.extension_d_bool.set(extension_d)

            extension_c=extensions.get("extension_c", False)
            ui.extension_c_bool.set(extension_c)

        except Exception as exc:
            logging.warning('%s metadata: %s', 'app.py', exc)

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
                "kelly_fraction": ui.kelly_fraction.get(),
                "time_in_force": ui.time_in_force.get(),
            }

            for m in MARKETS:
                market_widgets = ui.market_widgets[m]
                machine_settings.update({
                    f"{m}_edge_minimum": str(market_widgets["machine_edge_min"].get()),
                    f"{m}_edge_maximum": str(market_widgets["machine_edge_max"].get()),
                    f"{m}_market_cap": str(market_widgets["machine_market_cap"].get().strip()),
                    f"{m}_estimation_method": market_widgets["machine_estimation_method"].get(),
                    f"{m}_minimum_price": str(market_widgets["machine_minimum_price"].get().strip()),
                    f"{m}_maximum_price": str(market_widgets["machine_maximum_price"].get().strip()),
                    f"{m}_sit_out_interval_a": str(market_widgets["machine_sit_out_interval_a"].get().strip()),
                    f"{m}_sit_out_interval_b": str(market_widgets["machine_sit_out_interval_b"].get().strip()),
                    f"{m}_vol_interval_a": str(market_widgets["machine_volatility_interval_a"].get().strip()),
                    f"{m}_vol_interval_b": str(market_widgets["machine_volatility_interval_b"].get().strip()),
                    f"{m}_market_enabled": market_widgets['machine_enabled'].get(),
                    f"{m}_extension_a": market_widgets['machine_extensions']['extension_a']['value'].get(),
                    f"{m}_extension_e": market_widgets['machine_extensions']['extension_e']['value'].get(),
                    f"{m}_extension_g": market_widgets['machine_extensions']['extension_g']['value'].get(),
                    f"{m}_extension_i": market_widgets['machine_extensions']['extension_i']['value'].get(),
                    f"{m}_regime_a": market_widgets['machine_regimes']['regime_a']['value'].get(),
                    f"{m}_regime_b":market_widgets['machine_regimes']['regime_b']['value'].get(),
                    f"{m}_regime_c": market_widgets['machine_regimes']['regime_c']['value'].get(),
                    f"{m}_regime_d": market_widgets['machine_regimes']['regime_d']['value'].get(),
                    f"{m}_regime_e": market_widgets['machine_regimes']['regime_e']['value'].get()
                })

            self.machine_settings = machine_settings
            data["machine_settings"] = self.machine_settings

            extensions = {
                "extension_b": ui.extension_b_bool.get(),
                "extension_d": ui.extension_d_bool.get(),
                "extension_c": ui.extension_c_bool.get(),
            }

            self.extensions = extensions
            data["extensions"] = self.extensions

            self.memory.save_to_file(data)
        except Exception as exc:
            logging.warning('%s metadata: %s', 'app.py', exc)

    def run_worker(self, job, success, error=None):
        def worker():
            try:
                result = job()
            except Exception as exc:
                logging.warning('%s metadata: %s', 'app.py', exc)
                self.root.after(0, lambda e=str(exc):
                                (error(e) if error else messagebox.showinfo('Error:', e)))
            else:
                self.root.after(0, lambda result=result: success(result))
        threading.Thread(target=worker, daemon=True).start()

    def init_machines(self):
        ui = self.ui
        panel_index = 1
        for market in MARKETS:
            self.machines.update({market: Machine(self.root, ui.machine_panels[panel_index], market, self.login_details, self)})
            panel_index+=2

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
            if result == False:
                print("error")
            if self.refresh_balance_running == False:
                self.start_refresh_balance(5)
            ui.api_connection_label.config(text='Connected')
            ui.connect_button.configure(state='disabled')
            ui.browse_button.configure(state='disabled')
            ui.environment_combo_box.state(["disabled"])
            ui.api_key_entry.configure(state='disabled')
            ui.private_key_path_entry.configure(state='disabled')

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

        enabled_machines = []

        for m in MARKETS:
            if self.machine_settings.get(f"{m}_market_enabled", False):
                enabled_machines.append(self.machines[m])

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
                logging.warning('%s metadata: %s', 'app.py', exc)
                messagebox.showinfo('Error:', str(exc))        
            finally:
                self.refresh_balance_thread.set()
                self.refresh_balance_running = False

        threading.Thread(target=worker, daemon=True).start()

    def refresh_balance_loop(self, api, interval):
        try:
            self.refresh_balance(api)
        except Exception as exc:
            logging.warning('%s metadata: %s', 'app.py', exc)

        while not self.refresh_balance_thread.wait(interval):
            try:
                self.refresh_balance(api)
            except Exception as exc:
                logging.warning('%s metadata: %s', 'app.py', exc)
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


