import logging
import threading
from tkinter import messagebox
from decimal import Decimal
import math
from uuid import uuid4
from memory import (Memory)
import copy
from datetime import datetime, timezone
from estimator import WinEstimator

MARKET_DURATION = 15
BASE_FEE_MULTIPLIER = 0.07
TRADE_UPPER_LIMIT = 0.93
TRADE_LOWER_LIMIT = 0.08
INTERVAL = 2

class MonitorStateError(Exception):
    """Raised when a state call indicates we're in the wrong state."""
    pass

class HoldException(Exception):
    """Raised when raising to hold/pause"""
    pass

class GamblingPuppy:
    def __init__(self, dada, root, panel, series_ticker, interval=INTERVAL):
        self.loop_thread = threading.Event()
        self.loop_running = False
        self.loop_index = 0

        self.panel = panel
        self.root = root
        self.dada = dada
        self.series_ticker = series_ticker
        self.interval = interval
        self.feed = None

        self.last_order = None
        self.params = None
        self.extensions = None
        self.yes_estimate = None

        self.repeated_market_order = False

        file = f"machine_records/.machine_{series_ticker}.json"
        self.machine_memory = Memory(file)
        file2 = f"machine_records/.machine_{series_ticker}_ghost_orders.json"
        self.ghost_machine_memory = Memory(file2)

        self._loop_lock = threading.Lock()

        self.estimator = WinEstimator(series_ticker)

    # ------------------------------------------------------------------ #

    def toggle_execution_loop(self):
        try:
            self.params = copy.deepcopy(self.dada.dada.machine_settings)
            self.extensions = self.dada.dada.extensions
        except Exception as exc:
            logging.warning('%s metadata: %s', 'Idk', exc)

        if self.loop_running:
            self.loop_thread.set()
            self.loop_running = False
            self.last_order = None
            self.feed.toggle_win_rate()
            return
        
        if self.feed is None:
            self.feed = self.dada.monitor

        self.feed.toggle_win_rate()

        self.loop_thread.clear()
        self.loop_running = True

        def worker():
            try:
                self.execution_loop(self.params)
            except Exception as exc:
                logging.warning('%s metadata: %s', 'gambling_puppy.py', exc)
                self.feed.write_to_machine(f'Loop error: {exc}')
            finally:
                self.loop_index = 0
                self.loop_thread.set()
                self.loop_running = False

        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------------ #

    def execution_loop(self, params):
        self.feed.write_to_machine('Starting...')
        if not params:
            return

        intent = 'buy'
        balance_minimum = float(params['balance_minimum'])
        kalshi_api = self.dada.dada.kalshi_api
        kelly_fraction = params['kelly_fraction']
        edge_minimum = params[f'{self.series_ticker}_edge_minimum']
        time_in_force = params['time_in_force']
        estimation_method = params[f'{self.series_ticker}_estimation_method']
        market_cap = float(params[f'{self.series_ticker}_market_cap'])
        interval = self.interval
        minimum_price = Decimal(params[f'{self.series_ticker}_minimum_price'])
        maximum_price = Decimal(params[f'{self.series_ticker}_maximum_price'])

        while not self.loop_thread.wait(interval):
            with self._loop_lock:
                balance = float(self.dada.dada.balance)
                if balance <= balance_minimum:
                    raise Exception(f'Balance {balance} at/below minimum {balance_minimum}')

                self.feed.write_to_machine(f'{intent}')

                try:
                    market_ticker = self.feed.current_market_ticker
                    close_time_str = self.feed.close_time_str

                    if market_ticker is None or close_time_str is None:
                        continue
                    close_time = datetime.fromisoformat(
                        close_time_str.replace('Z', '+00:00')
                    )
                    current_time = datetime.now(timezone.utc)
                    minutes_remaining = max(
                        0, (close_time - current_time).total_seconds() / 60
                    )
                    yes_ask = self.feed.yes_ask_dollars_str
                    yes_bid = self.feed.yes_bid_dollars_str
                    yes_ask_qty = self.feed.yes_ask_size_fp_str
                    yes_bid_qty = self.feed.yes_bid_size_fp_str
                    if yes_ask is None or yes_bid is None or minutes_remaining is None or yes_ask_qty is None or yes_bid_qty is None:
                        continue

                    interval_a = float(self.params[f'{self.series_ticker}_sit_out_interval_a'])
                    interval_b = float(self.params[f'{self.series_ticker}_sit_out_interval_b'])

                    if minutes_remaining >= max(interval_a,interval_b):
                        self.feed.write_to_machine("Proceeding")
                    else:
                        if minutes_remaining >= min(interval_a,interval_b):
                            self.feed.write_to_machine("Waiting")
                            if intent == 'buy' and self.last_order is not None:
                                self.last_order = None
                                self.disable_sell_button()
                            continue
                        else:
                            self.feed.write_to_machine("Proceeding")

                    self.feed.write_to_machine('Variables validated.')
                    yes_ask = float(yes_ask)
                    yes_bid = float(yes_bid)
                    yes_ask_qty = Decimal(str(yes_ask_qty))
                    yes_bid_qty = Decimal(str(yes_bid_qty))
                    self.feed.write_to_machine(f'Yes ask: {yes_ask}; Yes bid: {yes_bid}')

                    self.feed.write_to_machine('Estimating...')
                    yes_estimate = self.estimate_chances(
                        estimation_method, minutes_remaining, close_time, yes_bid, yes_ask
                    )
                    self.yes_estimate = yes_estimate
                    self.feed.write_to_machine(f'Yes estimate: {yes_estimate}')
                    
                    self.check_positions(kalshi_api, market_ticker, intent)

                    #if intent == 'buy' and self.last_order is not None:
                    #    self.last_order = None
                    #    self.disable_sell_button()

                    if self.params[f'{self.series_ticker}_extension_a'] == True:
                        bankroll = float(balance_minimum)
                    else:
                        bankroll = balance

                    self.check_schedule()
                    
                    if intent == 'buy':

                        count, limit, wager, side, edge = self.make_wager(
                            yes_ask, yes_bid, yes_estimate, bankroll,
                            kelly_fraction, edge_minimum, market_cap, minimum_price, maximum_price, yes_ask_qty,yes_bid_qty
                        )

                        self.feed.write_to_machine(
                            f'Count: {count}; limit: {limit}; wager: {wager}; side: {side}'
                        )

                        if side != 'none':
                            self.verify_bet(wager, balance, balance_minimum, limit, count)
                            self.feed.write_to_machine('Bet validated.')
                            if not self.extensions['extension_b']:
                                if self.extensions['extension_c']:
                                    fill_count = count
                                    #if self.last_order is not None:
                                    #    if side == self.last_order['side']:
                                     #       raise HoldException('[GHOST MODE]: Only alternating sides allowed')
                                    self.check_receipt(
                                        fill_count, count, side, limit, market_ticker, 'buy', minutes_remaining, estimation_method, edge
                                    )
                                else:
                                    fill_count = self.make_order(
                                        kalshi_api, side, limit, market_ticker, count,
                                        intent, False, time_in_force, wager,
                                        self.dada.dada.portfolio
                                    )
                                    self.check_receipt(
                                        fill_count, count, side, limit, market_ticker, 'buy', minutes_remaining, estimation_method, edge
                                    )
                    else:
                        count, limit, side = self.get_executable_bid(
                            yes_ask, yes_bid, yes_estimate, edge_minimum, minutes_remaining, market_ticker
                        )
                        if not self.extensions['extension_b']:
                            if self.extensions['extension_c']:
                                raise Exception('ERROR: Ghost mode should not sell.')
                            else:
                                fill_count = self.make_order(
                                    kalshi_api, side, limit, market_ticker, count,
                                    intent, True, time_in_force, None,
                                    self.dada.dada.portfolio
                                )
                                self.check_receipt(
                                    fill_count, count, side, limit, market_ticker, 'sell', minutes_remaining, estimation_method
                                )
                    continue

                except MonitorStateError as exc:
                    self.feed.write_to_machine(str(exc))
                    self.last_order = None
                    self.disable_sell_button()
                    intent = 'buy' if intent == 'sell' else 'sell'
                    continue
                except HoldException as exc:
                    self.feed.write_to_machine(str(exc))
                    continue
                except Exception as exc:
                    logging.warning('%s metadata: %s', 'gambling_puppy.py', exc)
                    self.feed.write_to_machine(str(exc))
                    continue

    def calculate_actual_fees(self, count, limit):
        new_fees = float(0.07) * float(count) * float(limit) * (float(1) - float(limit))
        decimal_places = 4 #2?
        new_fees = math.ceil(new_fees * (10 ** decimal_places)) / (10 ** decimal_places)
        new_fees = new_fees/float(count)
        new_fees = Decimal(new_fees)

        return new_fees

    # ------------------------------------------------------------------ #

    def disable_sell_button(self):
        self.feed.ui.force_sell_button.configure(state='disabled')
    
    def enable_sell_button(self):
        if self.last_order is not None:
            self.feed.ui.force_sell_button.configure(state='normal')

    # ------------------------------------------------------------------ #

    def check_schedule(self):
        schedule = self.params
        series_ticker = self.series_ticker
        
        if self.in_utc_hour_window(5,12):
            if schedule[f'{series_ticker}_regime_a'] == False:
                raise HoldException('Regime disabled')
            else:
                return
        elif self.in_utc_hour_window(13,16):
            if schedule[f'{series_ticker}_regime_b'] == False:
                raise HoldException('Regime disabled')
            else:
                return
        elif self.in_utc_hour_window(17,21):
            if schedule[f'{series_ticker}_regime_c'] == False:
                raise HoldException('Regime disabled')
            else:
                return
        elif self.in_utc_hour_window(22,1):
            if schedule[f'{series_ticker}_regime_d'] == False:
                raise HoldException('Regime disabled')
            else:
                return
        elif self.in_utc_hour_window(2,4):
            if schedule[f'{series_ticker}_regime_e'] == False: 
                raise HoldException('Regime disabled')
            else:
                return

    def in_utc_hour_window(self,start_hour: int, end_hour: int, now: datetime | None = None) -> bool:
        ts = now.astimezone(timezone.utc) if now is not None else datetime.now(timezone.utc)
        hour = ts.hour
        if start_hour <= end_hour:
            return start_hour <= hour <= end_hour
        return hour >= start_hour or hour <= end_hour

    # ------------------------------------------------------------------ #

    def check_positions(self, kalshi_api, market_ticker, intent):
        if self.extensions['extension_c']:
            if self.last_order is None:
                last_order = self.ghost_machine_memory.get_file_data(True)
                if len(last_order) >= 1:
                    last_order = last_order[-1]
                    ticker = last_order.get("market_ticker",None)
                    if ticker == market_ticker:
                        self.last_order = last_order
                        self.disable_sell_button()
                        if self.params[f'{self.series_ticker}_extension_e']:
                            return
                        raise HoldException('[GHOST MODE]: Maximum orders per market reached.')
                self.disable_sell_button()
                return
            last_order = self.last_order
            ticker = last_order.get("market_ticker",None)
            if ticker != market_ticker:
                self.last_order = None
                self.disable_sell_button()
                return
            else:
                if self.params[f'{self.series_ticker}_extension_e']:
                        return
                raise HoldException('[GHOST MODE]: Maximum orders per market reached.')
            
        positions = kalshi_api.get_pages(
            '/portfolio/positions', 'market_positions', {'ticker': market_ticker}
        )

        if not positions:
            if intent == 'sell':
                raise MonitorStateError('No valid position to sell.')
            else:
                return

        position = positions[0]
        market_exposure = Decimal(str(position['market_exposure_dollars']))

        if intent == 'buy':
            if market_exposure > 0:
                raise MonitorStateError('Found existing position in market.')
            else:
                if self.params[f'{self.series_ticker}_extension_e'] and self.repeated_market_order == False:
                    self.feed.write_to_machine("Up to 2 orders permitted, proceeding.")
                    return
                else:
                    raise HoldException('Maximum orders per market reached.')
        elif market_exposure <= 0:
            self.last_order = None
            raise MonitorStateError('Cannot locate position details.')

    # ------------------------------------------------------------------ #

    def get_executable_bid(self, yes_ask, yes_bid, yes_estimate, edge_minimum, minutes_remaining, market_ticker):
        if self.last_order is None:
            last_order = self.machine_memory.get_file_data(True)
            if len(last_order) <= 0:
                raise HoldException("Order record error.")
            last_order = last_order[-1]
 
            outcome = last_order.get("outcome",None)
            if outcome is not None:
                raise MonitorStateError("Order record error.")
            ticker = last_order.get("market_ticker",None)
            if ticker != market_ticker:
                raise MonitorStateError("Order record error.")

            self.last_order = last_order
            self.enable_sell_button()

        if self.extensions['extension_d'] == False:
            raise HoldException('Selling disabled')

        last_order = self.last_order
        side = last_order['side']
        count = Decimal(last_order['count'])

        if count <= 0:
            raise HoldException('Invalid contract count')

        yes_ask = Decimal(str(yes_ask))
        yes_bid = Decimal(str(yes_bid))
        yes_estimate = Decimal(str(yes_estimate))
        no_estimate = Decimal(1) - yes_estimate
        no_bid = Decimal(1) - yes_ask
        edge_min = Decimal(edge_minimum)

        spread = yes_ask - yes_bid
        spread = Decimal(spread)
        estimated_fee = BASE_FEE_MULTIPLIER * float(yes_ask) * (1 - float(yes_ask))
        estimated_fee = Decimal(estimated_fee)

        yes_edge = yes_estimate - (yes_bid + estimated_fee)
        no_edge = no_estimate - (no_bid + estimated_fee)

        if side == 'yes':
            if yes_edge < -(edge_min * Decimal(2)):
                if self.params[f'{self.series_ticker}_extension_g']:
                    limit = yes_bid - spread
                else:
                    limit = yes_bid
                if (limit < Decimal(0.01)):
                    raise HoldException("Liquidity error.")
                limit = Decimal(limit).quantize(Decimal('0.01'))
                return count, limit, side
            else:
                if self.params[f'{self.series_ticker}_extension_e']:
                    bid = Decimal(str(last_order['limit']))
                    take_profit = minutes_remaining/MARKET_DURATION
                    tp_value = bid + (bid * (Decimal(2)*Decimal(take_profit)))
                    sl_value = bid - (bid * (Decimal(2)*Decimal(take_profit)))
                    if self.params[f'{self.series_ticker}_extension_g']:
                        limit = yes_bid - spread
                    else:
                        limit = yes_bid
                    if (limit < Decimal(0.01)):
                        raise HoldException("Liquidity error.")
                    limit = Decimal(limit).quantize(Decimal('0.01'))
                    if limit >= tp_value or limit <= sl_value:
                        return count, limit, side
                    else:
                        raise HoldException('Holding')
                else:
                    raise HoldException('Holding')
        else:
            if no_edge < -(edge_min * Decimal(2)):
                if self.params[f'{self.series_ticker}_extension_g']:
                    limit = no_bid - spread
                else:
                    limit = no_bid
                if (limit < Decimal(0.01)):
                    raise HoldException("Liquidity error.")
                limit = Decimal(limit).quantize(Decimal('0.01'))
                return count, limit, side
            else:
                if self.params[f'{self.series_ticker}_extension_e']:
                    bid = Decimal(str(last_order['limit']))
                    take_profit = minutes_remaining/MARKET_DURATION
                    tp_value = bid + (bid * (Decimal(take_profit)))
                    sl_value = bid - (bid * (Decimal(take_profit)))
                    if self.params[f'{self.series_ticker}_extension_g']:
                        limit = no_bid - Decimal(spread)
                    else:
                        limit = no_bid
                    if (limit < Decimal(0.01)):
                        raise HoldException("Liquidity error.")
                    limit = Decimal(limit).quantize(Decimal('0.01'))
                    if limit >= tp_value or limit <= sl_value:
                        return count, limit, side
                    else:
                        raise HoldException('Holding')
                else:
                    raise HoldException('Holding')

    # ------------------------------------------------------------------ #

    def make_wager(self, yes_ask, yes_bid, yes_estimate, bankroll, kelly_fraction, edge_minimum, market_cap, minimum_price, maximum_price, yes_ask_qty, yes_bid_qty):
        kelly_multipliers = {
            'FULL_KELLY': 1.0,
            'HALF_KELLY': 0.5,
            'QUARTER_KELLY': 0.25,
        }
        if kelly_fraction not in kelly_multipliers:
            raise HoldException(f'Unknown kelly_fraction: {kelly_fraction}')
        multiplier = kelly_multipliers[kelly_fraction]

        no_ask = 1 - yes_bid
        no_estimate = 1 - yes_estimate

        spread = float(yes_ask) - float(yes_bid)

        estimated_yes_fee = BASE_FEE_MULTIPLIER * float(yes_ask) * (1 - float(yes_ask))
        estimated_no_fee = BASE_FEE_MULTIPLIER * float(no_ask) * (1 - float(no_ask))

        vol_interval_a = float(self.params[f'{self.series_ticker}_vol_interval_a'])
        vol_interval_b = float(self.params[f'{self.series_ticker}_vol_interval_b'])
        vol = self.estimator.vol_1m

        vol_a = min(vol_interval_a,vol_interval_b)
        vol_b = max(vol_interval_a,vol_interval_b)

        if not vol_a <= vol <= vol_b:
            raise HoldException("Volatility out of range")

        if self.params[f'{self.series_ticker}_extension_g']:
            estimated_yes_edge = float(yes_estimate) - (yes_ask + estimated_yes_fee + spread)
            estimated_yes_edge = math.ceil(estimated_yes_edge * (10 ** 2)) / (10 ** 2)
            estimated_no_edge = no_estimate - (no_ask + estimated_no_fee + spread)
            estimated_no_edge = math.ceil(estimated_no_edge * (10 ** 2)) / (10 ** 2)
        else:
            estimated_yes_edge = float(yes_estimate) - (yes_ask + estimated_yes_fee)
            estimated_yes_edge = math.ceil(estimated_yes_edge * (10 ** 2)) / (10 ** 2)
            estimated_no_edge = no_estimate - (no_ask + estimated_no_fee)
            estimated_no_edge = math.ceil(estimated_no_edge * (10 ** 2)) / (10 ** 2)

        edge_min_val = float(edge_minimum)

        self.feed.write_to_machine(f'yes_edge: {estimated_yes_edge}; no_edge: {estimated_no_edge}')

        edge_max_val = float(self.params[f'{self.series_ticker}_edge_maximum'])

        if edge_max_val >= estimated_yes_edge >= edge_min_val and estimated_yes_edge >= estimated_no_edge:
            if self.params[f'{self.series_ticker}_extension_g']  == False:
                spread = 0

            kelly_wager = self.calculate_kelly_criterion(
                    yes_estimate, yes_ask, estimated_yes_fee + spread
                ) * multiplier * bankroll

            adjusted_market_cap = market_cap

            if self.params[f'{self.series_ticker}_extension_i']:
                try:
                    win_rate = Decimal(self.feed.win_rate)
                    adjusted_market_cap = market_cap * float(win_rate)
                except Exception as exc:
                    logging.warning('%s metadata: %s', 'gambling_puppy.py', exc)

            wager = min(kelly_wager, bankroll * adjusted_market_cap)
            count = Decimal(float(wager) / (yes_ask + estimated_yes_fee + spread)) 
            limit = Decimal(str(yes_ask)).quantize(Decimal('0.01'))
            if self.params[f'{self.series_ticker}_extension_g']:
                spread = Decimal(spread).quantize(Decimal('0.01'))
                limit = limit + spread

            if not minimum_price <= limit <= maximum_price:
                raise HoldException("Limit outside range")

            self.feed.write_to_machine(f'count: {count}, limit: {limit}, side: {'yes'}')

            fair_price = Decimal(yes_estimate)
            #new_fees = float(0.07) * float(count) * float(limit) * (float(1) - float(limit))
            #new_fees = math.ceil(new_fees * (10 ** 2)) / (10 ** 2)
            #new_fees = new_fees/float(count)
            #new_fees = Decimal(new_fees)
            new_fees = self.calculate_actual_fees(count,limit)
            
            self.feed.write_to_machine(f'new fees: {new_fees}')
            new_edge = fair_price - (limit + new_fees)
            new_edge_min = Decimal(edge_minimum)
            if not (new_edge >= new_edge_min):
                raise HoldException(f"Order edge invalid {new_edge}")
            
            new_count = min(count,yes_ask_qty)
            if new_count <= Decimal(0):
                raise HoldException('Count invalid') 
            
            return new_count, limit, wager, 'yes', estimated_yes_edge

        elif edge_max_val >= estimated_no_edge >= edge_min_val and estimated_no_edge >= estimated_yes_edge:
            if self.params[f'{self.series_ticker}_extension_g']  == False:
                spread = 0

            kelly_wager = self.calculate_kelly_criterion(
                no_estimate, no_ask, estimated_no_fee + spread
            ) * multiplier * bankroll

            adjusted_market_cap = market_cap
            
            if self.params[f'{self.series_ticker}_extension_i']:
                try:
                    win_rate = Decimal(self.feed.win_rate)
                    adjusted_market_cap = market_cap * float(win_rate)
                except Exception as exc:
                    logging.warning('%s metadata: %s', 'gambling_puppy.py', exc)

            wager = min(kelly_wager, bankroll * adjusted_market_cap)
            count = Decimal(float(wager) / (no_ask + estimated_no_fee + spread))
            limit = Decimal(str(no_ask)).quantize(Decimal('0.01')) 
            if self.params[f'{self.series_ticker}_extension_g']:
                spread = Decimal(spread).quantize(Decimal('0.01'))
                limit = limit + spread

            if not minimum_price <= limit <= maximum_price:
                raise HoldException("Limit outside range")
    
            self.feed.write_to_machine(f'count: {count}, limit: {limit}, side: {'no'}')

            fair_price = Decimal(no_estimate)
            #new_fees = float(0.07) * float(count) * float(limit) * (float(1) - float(limit))
            #new_fees = math.ceil(new_fees * (10 ** 2)) / (10 ** 2)
            #new_fees = new_fees/float(count)
            #new_fees = Decimal(new_fees)

            new_fees = self.calculate_actual_fees(count,limit)
            
            self.feed.write_to_machine(f'new fees: {new_fees}')
            new_edge = fair_price - (limit + new_fees)
            new_edge_min = Decimal(edge_minimum)
            if not (new_edge >= new_edge_min):
                raise HoldException(f"Order edge invalid {new_edge}")

            new_count = min(count,yes_bid_qty)
            if new_count <= Decimal(0):
                raise HoldException('Count invalid') 
                
            return new_count, limit, wager, 'no', estimated_no_edge

        raise HoldException("Waiting for edge")

    # ------------------------------------------------------------------ #

    def verify_bet(self, wager, balance, balance_minimum, limit, count):
        if float(balance) - float(wager) < float(balance_minimum):
            raise HoldException(f'Wager {wager} exceeds available balance {balance}')
        if not (TRADE_LOWER_LIMIT < float(limit) < TRADE_UPPER_LIMIT):
            raise HoldException(f'Limit {limit} outside tradeable range')
        if count < 0.10:
            raise HoldException(f'Contract count {count} too small')
        
    # ------------------------------------------------------------------ #

    def calculate_kelly_criterion(self, estimate, ask, est_fees):
        effective_cost = float(ask) + float(est_fees)
        if not 0 < effective_cost < 1:
            raise HoldException(f'Effective cost {effective_cost} out of range')
        return max(0.0, (float(estimate) - effective_cost) / (1 - effective_cost))

    # ------------------------------------------------------------------ #

    def make_order(self, api, selected_side, selected_limit, market_ticker, count,
                  intent, reduce, time_in_force, total, portfolio):
        if intent == 'buy':
            api.verify_index_balance(market_ticker, total, portfolio)

        client_order_id = str(uuid4())
        side = selected_side
        limit = selected_limit
        order_count = Decimal(count)

        if intent == 'sell':
            side = 'no' if selected_side == 'yes' else 'yes'
            limit = Decimal('1') - Decimal(limit)  
        else:
            if self.feed.yes_ask_dollars_str is None or self.feed.yes_bid_dollars_str is None:
                raise HoldException('Missing quote data')

            yes_ask = Decimal(str(self.feed.yes_ask_dollars_str))
            yes_bid = Decimal(str(self.feed.yes_bid_dollars_str))
            no_ask = Decimal('1') - yes_bid
            #yes_ask_qty = Decimal(str(self.feed.yes_ask_dollars_str))
            #yes_bid_qty = Decimal(str(self.feed.yes_bid_dollars_str))

            raw_limit = yes_ask if side == 'yes' else no_ask
            limit = raw_limit.quantize(Decimal('0.01'))
            expected = Decimal(str(selected_limit))

            if raw_limit < Decimal(self.params['minimum_price']):
                raise HoldException('Limit changed')

            if abs(limit - expected) >= Decimal('0.03'):
                raise HoldException('Limit changed')

        order_result = api.make_order(
            market_ticker, side, order_count, limit, client_order_id,
            time_in_force, reduce
        )
        return Decimal(str(order_result['fill_count']))

    # ------------------------------------------------------------------ #

    def force_sell(self):
        try:
            if self.last_order is None: 
                return
            
            kalshi_api = self.dada.dada.kalshi_api
            time_in_force = self.params['time_in_force']
            market_ticker = self.feed.current_market_ticker

            count = Decimal(self.last_order['count'])
            side = self.last_order['side']

            yes_ask = Decimal(self.feed.yes_ask_dollars_str)
            yes_bid = Decimal(self.feed.yes_bid_dollars_str)
            no_bid = Decimal(Decimal(1) - yes_ask)

            if side == 'yes':
                limit = yes_bid
            else:
                limit = no_bid

            limit = Decimal(limit).quantize(Decimal('0.01'))

            fill_count = self.make_order(
                kalshi_api, side, limit, market_ticker, count,
                'sell', True, time_in_force, None,
                self.dada.dada.portfolio
            )
            self.check_receipt(
                fill_count, count, side, limit, market_ticker, 'sell', 0, 'none'
            )
        except Exception as exc:
            messagebox.showinfo('Hi', str(exc))

    # ------------------------------------------------------------------ #

    def check_receipt(self, fill_count, count, side, limit, market_ticker, intent, minutes_left, estimation_method,edge=None):
        if not (fill_count > 0):
            raise HoldException('No fills on order')

        if intent == 'sell':
            new_count = count - int(fill_count)

            if new_count <= 0:
                self.last_order = None
                raise MonitorStateError('Position fully exited')
            else:
                fc = Decimal(new_count)
                self.last_order['count'] = str(new_count)
                raise HoldException('Partial exit; will retry remainder')
        else:
            fc = Decimal(fill_count)
            if self.last_order is not None and side == 'buy':
                if market_ticker == self.last_order['market_ticker']:
                    self.repeated_market_order = True
                else:
                    self.repeated_market_order = False

            vol_1m = self.estimator.vol_1m

            self.last_order = {
                'count': str(fc), 'side': side,
                'limit': str(limit), 'market_ticker': market_ticker,
                'minutes_left': str(minutes_left), 'estimation_method': estimation_method,
                'edge': str(edge), 'vol_1m': str(vol_1m)
            }

            if self.extensions['extension_c']:
                self.ghost_machine_memory.append_file(self.last_order)
                raise HoldException('[GHOST MODE]: Position acquired')
            else:
                self.machine_memory.append_file(self.last_order)
                raise MonitorStateError('Position acquired; switching to sell')

    # ------------------------------------------------------------------ #

    def estimate_chances(self, estimation_method, minutes_remaining, close_time, yes_bid, yes_ask):
        feed = self.feed
        if feed is None:
            raise Exception('No feed available')

        strike = feed.strike_str
        benchmark_data = feed.benchmark_data
        spot = feed.current_spot_str

        if (strike is None or spot is None or minutes_remaining is None
                or close_time is None or yes_bid is None or yes_ask is None
                or not benchmark_data):
            raise Exception('Missing estimation inputs')

        estimator = self.estimator
        if estimator is None:
            raise Exception('No estimator available')

        try:
            est = [estimation_method]

            params = {
                'estimation_methods': est,
                'strike': strike,
                'close_time': close_time,
                'benchmark': benchmark_data,
                'spot': spot,
                'minutes_remaining': minutes_remaining,
            }
            estimate = estimator.get_mixed_estimate(params)
            if estimate is None:
                raise Exception("Estimate unavailable")

            return estimate

        except Exception as exc:
            self.yes_estimate = None
            logging.warning('%s metadata: %s', 'gambling_puppy.py', exc)
            raise Exception(str(exc))
