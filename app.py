import threading
from tkinter import messagebox
import tkinter as tk
import datetime as dt
import tkinter as tk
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
        self.market_settings = {market: {} for market in MARKETS}
        self.memory = Memory(FILE)
        self.kalshi_api = None
        self.balance = 0
        self.refresh_balance_thread = threading.Event()
        self.refresh_balance_running = False
        self.portfolio = None
        self.machines_running = False
        self.extensions = None
        self.schedule = None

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

            for market in MARKETS:
                self.market_settings[market] = data[f"{market}_settings"]

            for m in MARKETS:
                e = machine_settings.get(f"{m}_edge_minimum", "")
                ui.machine_edge_min[m].delete(0, tk.END)
                ui.machine_edge_min[m].insert(
                    0, e
                )
                e = machine_settings.get(f"{m}_edge_maximum", "")
                ui.machine_edge_max[m].delete(0, tk.END)
                ui.machine_edge_max[m].insert(
                    0, e
                )
                e = machine_settings.get(f"{m}_market_cap", "")
                ui.machine_market_cap[m].delete(0, tk.END)
                ui.machine_market_cap[m].insert(
                    0, e
                )
                e = machine_settings.get(f"{m}_estimation_method","")
                if e in ESTIMATION_METHODS:
                    ui.machine_estimation_method[m].set(e)

                ui.machine_enabled[m].set(self.market_settings[m].get("market_enabled", False))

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

            schedule = data["schedule"]
            self.schedule = schedule

            regime_a=schedule.get("regime_a", False)
            ui.regime_a_bool.set(regime_a)

            regime_b=schedule.get("regime_b", False)
            ui.regime_b_bool.set(regime_b)

            regime_c=schedule.get("regime_c", False)
            ui.regime_c_bool.set(regime_c)

            regime_d=schedule.get("regime_d", False)
            ui.regime_d_bool.set(regime_d)

            regime_e=schedule.get("regime_e", False)
            ui.regime_e_bool.set(regime_e)
            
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
                "time_in_force": ui.time_in_force.get(),
            }
            for m in MARKETS:
                machine_settings.update({
                    f"{m}_edge_minimum": str(ui.machine_edge_min[m].get()),
                    f"{m}_edge_maximum": str(ui.machine_edge_max[m].get()),
                    f"{m}_market_cap": str(ui.machine_market_cap[m].get().strip()),
                    f"{m}_estimation_method": ui.machine_estimation_method[m].get(),
                })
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

            schedule = {
                "regime_a": ui.regime_a_bool.get(),
                "regime_b": ui.regime_b_bool.get(),
                "regime_c": ui.regime_c_bool.get(),
                "regime_d": ui.regime_d_bool.get(),
                "regime_e": ui.regime_e_bool.get(),
            }
            self.schedule = schedule
            data["schedule"] = self.schedule

            for m in MARKETS:
                s = {
                    "market_enabled": ui.machine_enabled[m].get()
                }
                self.market_settings[m] = s

            for market in MARKETS:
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
        panel_index = 0
        for market in MARKETS:
            self.machines.update({market: Machine(self.root, ui.machine_panels[panel_index], market, self.login_details, self)})
            panel_index+=1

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
            if self.market_settings[m].get("market_enabled", False):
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
                messagebox.showinfo('Error:', str(exc))        
            finally:
                self.refresh_balance_thread.set()
                self.refresh_balance_running = False

        threading.Thread(target=worker, daemon=True).start()

    def refresh_balance_loop(self, api, interval):
        try:
            self.refresh_balance(api)
        except Exception as exc:
            logging.warning('%s metadata: %s', exc)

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


