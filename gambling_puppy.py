import logging
import threading
import datetime as dt
from decimal import Decimal
from uuid import uuid4
from memory import (Memory)
import copy
from datetime import datetime, timezone
from estimator import WinEstimator
from gambling_puppy_ui import GamblingPuppyUI

MARKET_DURATION = 15
BASE_FEE_MULTIPLIER = 0.07

class MonitorStateError(Exception):
    """Raised when a state call indicates we're in the wrong state."""
    pass

class GamblingPuppy:
    def __init__(self, root, panel, dada, series_ticker, feed, interval=2.5):
        self.loop_thread = threading.Event()
        self.loop_running = False
        self.loop_index = 0

        self.panel = panel
        self.root = root
        self.dada = dada
        self.series_ticker = series_ticker
        self.interval = interval
        self.feed = feed

        self.last_order = None
        self.params = None
        self.extensions = None
        self.yes_estimate = None
        self.vol_1m = None

        self.repeated_market_order = 1

        file = f"machine_records/.machine_{series_ticker}.json"
        self.machine_memory = Memory(file)

        self.ui = GamblingPuppyUI(root, panel, series_ticker, self)
        self.estimator = WinEstimator(series_ticker, self)

    # ------------------------------------------------------------------ #

    def toggle_execution_loop(self):
        try:
            self.params = copy.deepcopy(self.dada.dada.machine_settings)
            self.extensions = self.dada.dada.extensions
        except Exception as exc:
            logging.warning('machine_settings fetch failed: %s', exc)

        if self.loop_running:
            self.loop_thread.set()
            self.loop_running = False
            self.ui.app_text.configure(state='normal')
            return

        self.ui.app_text.configure(state='disabled')

        self.loop_thread.clear()
        self.loop_running = True

        def worker():
            try:
                self.execution_loop(self.params)
            except Exception as exc:
                logging.warning('execution loop crashed: %s', exc)
                self.ui.write_to_machine(f'Loop error: {exc}')
            finally:
                self.loop_index = 0
                self.loop_thread.set()
                self.loop_running = False

        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------------ #

    def execution_loop(self, params):
        self.ui.write_to_machine('Starting...')
        if not params:
            return

        intent = 'buy'
        balance_minimum = float(params['balance_minimum'])
        kalshi_api = self.dada.dada.kalshi_api
        constant_bankroll = params['constant_bankroll']
        wait_time = Decimal(params['wait_time'])
        kelly_fraction = params['kelly_fraction']
        edge_minimum = params[f'{self.series_ticker}_edge_minimum']
        time_in_force = params['time_in_force']
        estimation_method = params[f'{self.series_ticker}_estimation_method']
        market_cap = float(params[f'{self.series_ticker}_market_cap'])
        interval = self.interval

        while not self.loop_thread.wait(interval):
            balance = float(self.dada.dada.balance)
            if balance <= balance_minimum:
                raise Exception(f'Balance {balance} at/below minimum {balance_minimum}')

            self.ui.write_to_machine(f'{intent}')

            try:
                #self.update_last_order_ui()
                market_ticker = self.feed.current_market_ticker
                close_time_str = self.feed.close_time_str

                # FIX: check for None BEFORE parsing (was fixed after)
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
                if yes_ask is None or yes_bid is None or minutes_remaining is None:
                    continue

                if MARKET_DURATION - wait_time < minutes_remaining:
                    self.ui.write_to_machine("Waiting")
                    continue

                if self.extensions['extension_h']:
                    extension_minutes = params['disable_when']
                    if extension_minutes is not None:
                        extension_minutes = Decimal(extension_minutes)
                        if minutes_remaining <= extension_minutes:
                            self.ui.write_to_machine("Waiting")
                            continue

                self.ui.write_to_machine('Variables validated.')
                yes_ask = float(yes_ask)
                yes_bid = float(yes_bid)
                self.ui.write_to_machine(f'Yes ask: {yes_ask}; Yes bid: {yes_bid}')

                self.ui.write_to_machine('Estimating...')
                yes_estimate = self.estimate_chances(
                    estimation_method, minutes_remaining, close_time, yes_bid, yes_ask
                )
                self.yes_estimate = yes_estimate
                self.ui.write_to_machine(f'Yes estimate: {yes_estimate}')
                
                self.check_positions(kalshi_api, market_ticker, intent)

                if self.extensions['extension_a'] == True:
                    bankroll = float(constant_bankroll)
                else:
                    bankroll = balance

                if intent == 'buy':
                    count, limit, wager, side, edge = self.make_wager(
                        yes_ask, yes_bid, yes_estimate, bankroll,
                        kelly_fraction, edge_minimum, market_cap
                    )
                    self.ui.write_to_machine(
                        f'Count: {count}; limit: {limit}; wager: {wager}; side: {side}'
                    )

                    if side != 'none':
                        self.verify_bet(wager, balance, balance_minimum, limit, count)
                        self.ui.write_to_machine('Bet validated.')
                        if not self.extensions['extension_b']:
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
                        yes_ask, yes_bid, yes_estimate, edge_minimum, minutes_remaining
                    )
                    if not self.extensions['extension_b']:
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
                self.ui.write_to_machine(str(exc))
                self.highest_bid = None
                self.clear_program_order_display()
                self.last_order = None
                intent = 'buy' if intent == 'sell' else 'sell'
                continue
            except Exception as exc:
                self.ui.write_to_machine(str(exc))
                continue

    def clear_program_order_display(self):
        self.ui.side.config(text="")
        self.ui._side = None
        self.ui.count.config(text="")
        self.ui._count = None
        self.ui.limit.config(text="")
        self.ui._limit = None
        self.ui.force_sell_button.configure(state='disabled')

    def update_last_order_ui(self):
        if self.last_order is not None:
            last_order = self.last_order
            
            side = last_order["side"]
            if self.ui._side != f"{side}":
                self.ui._side = side
                self.root.after(
                    0,
                    lambda s=side: (
                        self.ui.side.config(text=f'{s}')
                    ),
                )

            limit = last_order["limit"]
            if self.ui._limit != f"{limit}":
                self.ui._limit = limit
                self.root.after(
                    0,
                    lambda s=limit: (
                        self.ui.limit.config(text=f'{s}')
                    ),
                )

            count = last_order["count"]
            if self.ui._count != f"{count}":
                self.ui._count = count
                self.root.after(
                    0,
                    lambda s=count: (
                        self.ui.count.config(text=f'{s}')
                    ),
                )

            self.ui.force_sell_button.configure(state='normal')
            #current_state = self.ui.force_sell_button['state'] 
            #if current_state == 'disabled':
            #    self.ui.force_sell_button.configure(state='normal')
            #else:
            #    current_state = self.ui.force_sell_button['state'] 
            #    if current_state == 'normal':
            #        self.ui.force_sell_button.configure(state='disabled')

    # ------------------------------------------------------------------ #

    def check_positions(self, kalshi_api, market_ticker, intent):
        positions = kalshi_api.get_pages(
            '/portfolio/positions', 'market_positions', {'ticker': market_ticker}
        )

        if not positions:
            if intent == 'sell':
                raise MonitorStateError('No valid position to sell.')
            return

        position = positions[0]
        market_exposure = Decimal(str(position['market_exposure_dollars']))

        if intent == 'buy':
            if market_exposure > 0:
                raise MonitorStateError('Found existing position in market.')
            else:
                if self.extensions['extension_e'] and self.repeated_market_order == 1:
                    self.ui.write_to_machine("Up to 2 orders permitted, proceeding.")
                    return
                else:
                    raise Exception('Maximum orders per market reached.')
        elif market_exposure <= 0:
            raise MonitorStateError('Cannot locate position details.')

    # ------------------------------------------------------------------ #

    def get_executable_bid(self, yes_ask, yes_bid, yes_estimate, edge_minimum, minutes_remaining):
        if self.last_order is None:
            last_order = self.machine_memory.get_file_data(True)
            self.last_order = last_order[-1]
            self.update_last_order_ui()

        if self.extensions['extension_d'] == False:
            raise Exception('Selling disabled')

        last_order = self.last_order
        side = last_order['side']
        count = Decimal(last_order['count'])

        if count <= 0:
            raise Exception('Invalid contract count')

        yes_ask = Decimal(str(yes_ask))
        yes_bid = Decimal(str(yes_bid))
        yes_estimate = Decimal(yes_estimate)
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
                if self.extensions['extension_g']:
                    limit = yes_bid - spread
                else:
                    limit = yes_bid
                if (limit < Decimal(0.01)):
                    raise Exception("Liquidity error.")
                limit = Decimal(limit).quantize(Decimal('0.01'))
                return count, limit, side
            else:
                if self.extensions['extension_e']:
                    bid = Decimal(str(last_order['limit']))
                    take_profit = minutes_remaining/MARKET_DURATION
                    tp_value = bid + (bid * (Decimal(take_profit)))
                    sl_value = bid - (bid * (Decimal(take_profit)))
                    if self.extensions['extension_g']:
                        limit = yes_bid - spread
                    else:
                        limit = yes_bid
                    if (limit < Decimal(0.01)):
                        raise Exception("Liquidity error.")
                    limit = Decimal(limit).quantize(Decimal('0.01'))
                    if limit >= tp_value or limit <= sl_value:
                        return count, limit, side
                    else:
                        raise Exception('Holding')
                else:
                    raise Exception('Holding')
        else:
            if no_edge < -(edge_min * Decimal(2)):
                if self.extensions['extension_g']:
                    limit = no_bid - spread
                else:
                    limit = no_bid
                if (limit < Decimal(0.01)):
                    raise Exception("Liquidity error.")
                limit = Decimal(limit).quantize(Decimal('0.01'))
                return count, limit, side
            else:
                if self.extensions['extension_e']:
                    bid = Decimal(str(last_order['limit']))
                    take_profit = minutes_remaining/MARKET_DURATION
                    tp_value = bid + (bid * (Decimal(take_profit)))
                    sl_value = bid - (bid * (Decimal(take_profit)))
                    if self.extensions['extension_g']:
                        limit = no_bid - Decimal(spread)
                    else:
                        limit = no_bid
                    if (limit < Decimal(0.01)):
                        raise Exception("Liquidity error.")
                    limit = Decimal(limit).quantize(Decimal('0.01'))
                    if limit >= tp_value or limit <= sl_value:
                        return count, limit, side
                    else:
                        raise Exception('Holding')
                else:
                    raise Exception('Holding')

    # ------------------------------------------------------------------ #

    def make_wager(self, yes_ask, yes_bid, yes_estimate, bankroll, kelly_fraction, edge_minimum, market_cap):
        kelly_multipliers = {
            'FULL_KELLY': 1.0,
            'HALF_KELLY': 0.5,
            'QUARTER_KELLY': 0.25,
        }
        if kelly_fraction not in kelly_multipliers:
            raise Exception(f'Unknown kelly_fraction: {kelly_fraction}')
        multiplier = kelly_multipliers[kelly_fraction]

        no_ask = 1 - yes_bid
        no_estimate = 1 - yes_estimate

        spread = float(yes_ask) - float(yes_bid)

        estimated_yes_fee = BASE_FEE_MULTIPLIER * float(yes_ask) * (1 - float(yes_ask))
        estimated_no_fee = BASE_FEE_MULTIPLIER * float(no_ask) * (1 - float(no_ask))

        if self.extensions['extension_g']:
            estimated_yes_edge = float(yes_estimate) - (yes_ask + estimated_yes_fee + spread)
            estimated_no_edge = no_estimate - (no_ask + estimated_no_fee + spread)
        else:
            estimated_yes_edge = float(yes_estimate) - (yes_ask + estimated_yes_fee)
            estimated_no_edge = no_estimate - (no_ask + estimated_no_fee)

        edge_min_val = float(edge_minimum)

        if self.estimator.brier_recorder.last_pair is not None and self.extensions['extension_f']:
            last_pair = self.estimator.brier_recorder.last_pair
            mix = last_pair[0]
            kalshi = last_pair[1]
            mix_brier = Decimal(str(mix['brier_value']))
            if mix['estimation_method'] != 'Mix' or kalshi['estimation_method'] != 'Kalshi':
                raise Exception('Brier read error')
            kalshi_brier = Decimal(str(kalshi['brier_value']))
            if mix_brier <= kalshi_brier:
                edge_min_val += 0.04
            else:
                edge_min_val -= 0.04
            self.ui.write_to_machine(f'Updated edge_min:{edge_min_val}')

        if estimated_yes_edge >= edge_min_val and estimated_yes_edge >= estimated_no_edge:
            if self.extensions['extension_g']:
                kelly_wager = self.calculate_kelly_criterion(
                    yes_estimate, yes_ask, estimated_yes_fee + spread
                ) * multiplier * bankroll
            else:
                kelly_wager = self.calculate_kelly_criterion(
                    yes_estimate, yes_ask, estimated_yes_fee
                ) * multiplier * bankroll
            wager = min(kelly_wager, bankroll * market_cap)
            if self.extensions['extension_c']:
                if self.extensions['extension_g']:
                    count = Decimal(float(wager) / (yes_ask + estimated_yes_fee + spread))  # FIX: integer contracts
                else:
                    count = Decimal(float(wager) / (yes_ask + estimated_yes_fee))  # FIX: integer contracts
            else:
                if self.extensions['extension_g']:
                    count = int(float(wager) / (yes_ask + estimated_yes_fee + spread))  # FIX: integer contracts
                else:
                    count = int(float(wager) / (yes_ask + estimated_yes_fee)) 
            limit = Decimal(str(yes_ask)).quantize(Decimal('0.01'))
            spread = Decimal(spread).quantize(Decimal('0.01'))
            if self.extensions['extension_g']:
                limit = limit + spread
            return count, limit, wager, 'yes', estimated_yes_edge

        elif estimated_no_edge >= edge_min_val and estimated_no_edge >= estimated_yes_edge:
            if self.extensions['extension_g']:
                kelly_wager = self.calculate_kelly_criterion(
                    no_estimate, no_ask, estimated_no_fee + spread
                ) * multiplier * bankroll
            else:
                kelly_wager = self.calculate_kelly_criterion(
                    no_estimate, no_ask, estimated_no_fee
                ) * multiplier * bankroll
            wager = min(kelly_wager, bankroll * market_cap)
            if self.extensions['extension_c']:
                if self.extensions['extension_g']:
                    count = Decimal(float(wager) / (no_ask + estimated_no_fee + spread))
                else:
                    count = Decimal(float(wager) / (no_ask + estimated_no_fee))
            else:
                if self.extensions['extension_g']:
                    count = int(float(wager) / (no_ask + estimated_no_fee + spread))
                else:
                    count = int(float(wager) / (no_ask + estimated_no_fee))
            limit = Decimal(str(no_ask)).quantize(Decimal('0.01'))  # FIX: was 0.0001
            spread = Decimal(spread).quantize(Decimal('0.01'))
            if self.extensions['extension_g']:
                limit = limit + spread
            return count, limit, wager, 'no', estimated_no_edge

        raise Exception("Waiting for edge")

    # ------------------------------------------------------------------ #

    def verify_bet(self, wager, balance, balance_minimum, limit, count):
        if float(balance) - float(wager) < float(balance_minimum):
            raise Exception(f'Wager {wager} exceeds available balance {balance}')
        if not (0.05 < float(limit) < 0.98):
            raise Exception(f'Limit {limit} outside tradeable range')
        if self.extensions['extension_c']:
            if count < 0.01:
                raise Exception(f'Contract count {count} too small')
        else:
            if count < 1:
                raise Exception(f'Contract count {count} too small')

    # ------------------------------------------------------------------ #

    def calculate_kelly_criterion(self, estimate, ask, est_fees):
        effective_cost = float(ask) + float(est_fees)
        if not 0 < effective_cost < 1:
            raise Exception(f'Effective cost {effective_cost} out of range')
        return max(0.0, (float(estimate) - effective_cost) / (1 - effective_cost))

    # ------------------------------------------------------------------ #

    def make_order(self, api, selected_side, selected_limit, market_ticker, count,
                  intent, reduce, time_in_force, total, portfolio):
        if intent == 'buy':
            api.verify_index_balance(market_ticker, total, portfolio)

        client_order_id = str(uuid4())
        side = selected_side
        limit = selected_limit

        if intent == 'sell':
            side = 'no' if selected_side == 'yes' else 'yes'
            limit = Decimal('1') - Decimal(limit)  

        order_result = api.make_order(
            market_ticker, side, Decimal(count), limit, client_order_id,
            time_in_force, reduce
        )
        return Decimal(str(order_result['fill_count']))

    # ------------------------------------------------------------------ #

    def force_sell(self):
        if self.last_order is None: 
            return
        
        kalshi_api = self.dada.dada.kalshi_api
        time_in_force = self.params['time_in_force']
        market_ticker = self.feed.current_market_ticker

        count = Decimal(self.last_order['count'])
        limit = Decimal(self.last_order['limit'])
        side = self.last_order['side']

        fill_count = self.make_order(
            kalshi_api, side, limit, market_ticker, count,
            'sell', True, time_in_force, None,
            self.dada.dada.portfolio
        )
        self.check_receipt(
            fill_count, count, side, limit, market_ticker, 'sell', 0, 'none'
        )

    # ------------------------------------------------------------------ #

    def check_receipt(self, fill_count, count, side, limit, market_ticker, intent, minutes_left, estimation_method,edge=None):
        if not (fill_count > 0):
            raise Exception('No fills on order')

        if intent == 'sell':
            new_count = count - int(fill_count)
            if new_count <= 0:
                self.last_order = None
            else:
                if self.extensions['extension_c']:
                    fc = Decimal(new_count)
                else:
                    fc = int(new_count)

                if self.vol_1m is not None:
                    vol = str(self.vol_1m)
                else:
                    vol = ""
        
                self.last_order = {
                    'count': str(fc), 'side': side,
                    'limit': str(limit), 'market_ticker': market_ticker,
                    'minutes_left': str(minutes_left), 'estimation_method': estimation_method,
                    'edge': str(edge), 'volatility': vol,
                }
                self.machine_memory.append_file(self.last_order)

            if new_count > 0:
                raise MonitorStateError('Partial exit; will retry remainder')
            else:
                MonitorStateError('Position fully exited')

        if self.extensions['extension_c']:
            fc = Decimal(fill_count)
        else:
            fc = int(fill_count)

        if self.last_order is not None and side == 'buy':
            if market_ticker == self.last_order['market_ticker']:
                self.repeated_market_order = 2
            else:
                self.repeated_market_order = 1

        if self.vol_1m is not None:
            vol = str(self.vol_1m)
        else:
            vol = ""

        self.last_order = {
            'count': str(fc), 'side': side,
            'limit': str(limit), 'market_ticker': market_ticker,
            'minutes_left': str(minutes_left), 'estimation_method': estimation_method,
            'edge': str(edge), 'volatility': vol,
        }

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
            estimator.refresh_volatility()
            vol_1m = estimator.vol_1m
            if vol_1m is None:
                raise Exception("Volatility unavailable.")
            self.vol_1m = vol_1m
            vol_1m = Decimal(vol_1m)

            if self.ui._vol_1m != f"{vol_1m:.4f}":
                self.ui._vol_1m = f"{vol_1m:.4f}"
                self.root.after(
                    0,
                    lambda s=vol_1m: (
                        self.ui.vol_1m.config(text=f'{s:.4f}')
                    ),
                )

            if (estimation_method == 'Ensemble'):
                est = ['Mix']
                #if vol_1m <= Decimal('0.0006'):
                #    est = ['AbliterationT', 'WateverThisIs','AblT2','Empirical']
                
                if abs(Decimal(str(yes_bid)) - Decimal('0.5')) <= Decimal('0.10'):
                    est = ['Historical']
            elif (estimation_method == 'Ensemble_2'):
                est = ['WateverThisIs','AbliterationT','AblT2']
            else:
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
            self.vol_1m = estimator.vol_1m

            if self.ui._yes_chance != f"{estimate}":
                self.ui._yes_chance = f"{estimate}"
                self.root.after(
                    0,
                    lambda s=estimate: (
                        self.ui.yes_chance.config(text=f'{s}')
                    ),
                )

            self.root.after(
                0, lambda: self.ui.last_updated_label.config(
                    text=f'Last updated (UTC): {dt.datetime.now(dt.timezone.utc)}'
                )
            )
            return estimate

        except Exception as exc:
            estimate = None
            if self.ui._yes_chance != f"{estimate}":
                self.ui._yes_chance = f"{estimate}"
                self.root.after(
                    0,
                    lambda s=estimate: (
                        self.ui.yes_chance.config(text=f'{s}')
                    ),
                )
            logging.warning('estimate_chances failed: %s', exc)
            raise Exception(str(exc))
