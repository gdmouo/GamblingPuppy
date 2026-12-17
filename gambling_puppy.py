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
        self.estimator = WinEstimator(series_ticker, True, self)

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
        edge_minimum = params['edge_minimum']
        time_in_force = params['time_in_force']
        stop_loss = params['stop_loss']
        take_profit = params['take_profit']
        estimation_method = params['estimation_method']
        market_cap = float(params['market_cap'])
        interval = self.interval

        while not self.loop_thread.wait(interval):
            balance = float(self.dada.dada.balance)
            if balance <= balance_minimum:
                raise Exception(f'Balance {balance} at/below minimum {balance_minimum}')

            self.ui.write_to_machine(f'{intent}')

            try:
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

                self.ui.write_to_machine('Variables validated.')
                yes_ask = float(yes_ask)
                yes_bid = float(yes_bid)
                self.ui.write_to_machine(f'Yes ask: {yes_ask}; Yes bid: {yes_bid}')

                self.check_positions(kalshi_api, market_ticker, intent)

                if MARKET_DURATION - wait_time < minutes_remaining:
                    continue

                if self.extensions['extension_a'] == True:
                    bankroll = float(constant_bankroll)
                else:
                    bankroll = balance

                if intent == 'buy':
                    self.ui.write_to_machine('Estimating...')
                    yes_estimate = self.estimate_chances(
                        estimation_method, minutes_remaining, close_time, yes_bid, yes_ask
                    )
                    self.yes_estimate = yes_estimate
                    self.ui.write_to_machine(f'Yes estimate: {yes_estimate}')
                    

                    count, limit, wager, side = self.make_wager(
                        yes_ask, yes_bid, yes_estimate, bankroll,
                        kelly_fraction, edge_minimum, market_cap
                    )
                    self.ui.write_to_machine(
                        f'Count: {count}; limit: {limit}; wager: {wager}; side: {side}'
                    )

                    # FIX: only validate/order when there's actually a bet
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
                                fill_count, count, side, limit, market_ticker, 'buy'
                            )
                else:
                   # continue
                    self.ui.write_to_machine('Estimating...')
                    yes_estimate = self.estimate_chances(
                        estimation_method, minutes_remaining, close_time, yes_bid, yes_ask
                    )
                    self.yes_estimate = yes_estimate
                    self.ui.write_to_machine(f'Yes estimate: {yes_estimate}')
                    # FIX: removed stray `continue` that made this dead code
                    count, limit, side = self.get_executable_bid(
                        yes_ask, yes_bid, stop_loss, take_profit, yes_estimate
                    )
                    if not self.extensions['extension_b']:
                        fill_count = self.make_order(
                            kalshi_api, side, limit, market_ticker, count,
                            intent, True, time_in_force, None,
                            self.dada.dada.portfolio
                        )
                        self.check_receipt(
                            fill_count, count, side, limit, market_ticker, 'sell'
                        )
                continue

            except MonitorStateError as exc:
                self.ui.write_to_machine(str(exc))
                self.highest_bid = None
                self.ui.clear_program_order_display()
                intent = 'buy' if intent == 'sell' else 'sell'
                continue
            except Exception as exc:
                self.ui.write_to_machine(str(exc))
                continue

    # ------------------------------------------------------------------ #

    def check_positions(self, kalshi_api, market_ticker, intent):
        positions = kalshi_api.get_pages(
            '/portfolio/positions', 'market_positions', {'ticker': market_ticker}
        )

        # FIX: no positions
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

    def get_executable_bid(self, yes_ask, yes_bid, stop_loss, take_profit, yes_estimate):
        if self.extensions['extension_d'] == False:
            raise Exception('Selling disabled')

        if self.last_order is None:
            last_order = self.machine_memory.get_file_data(False)
            self.last_order = last_order

        last_order = self.last_order
        side = last_order['side']
        bid = Decimal(str(last_order['limit']))
        count = Decimal(last_order['count'])

        # FIX: count stored as int now
        if count <= 0:
            raise Exception('Invalid contract count')

        stop_loss = Decimal(str(stop_loss))
        take_profit = Decimal(str(take_profit))
        yes_ask = Decimal(str(yes_ask))
        yes_bid = Decimal(str(yes_bid))
        estimate = Decimal(yes_estimate)
        no_estimate = Decimal(1) - estimate

        spread = float(yes_ask) - float(yes_bid)
        spread = Decimal(spread)
        estimated_fee = BASE_FEE_MULTIPLIER * float(yes_ask) * (1 - float(yes_ask))

        if side == 'yes':
            bid_profit = Decimal(1) - bid
            tp = (take_profit * bid_profit) + bid
            sl = bid - (bid * stop_loss)
            limit_w_fee = yes_bid - spread - Decimal(estimated_fee)
            if (limit_w_fee < Decimal(0.01)):
                raise Exception("Liquidity error.")
            limit_w_fee = Decimal(limit_w_fee).quantize(Decimal('0.01'))
            if sl < limit_w_fee < tp:
                raise Exception(f'Price remains within exit range ({sl})<{yes_bid}<({tp})')
            limit = yes_bid - spread
            if (limit < Decimal(0.01)):
                raise Exception("Liquidity error.")
            limit = Decimal(limit).quantize(Decimal('0.01'))
            return count, limit, side
        else:
            no_bid = Decimal('1') - yes_ask 
            bid_profit = Decimal(1) - bid
            tp = (take_profit * bid_profit) + bid
            sl = bid - (bid * stop_loss)
            limit_w_fee = no_bid - spread - Decimal(estimated_fee)
            if (limit_w_fee < Decimal(0.01)):
                raise Exception("Liquidity error.")
            limit_w_fee = Decimal(limit_w_fee).quantize(Decimal('0.01'))
            if sl < no_bid < tp:
                raise Exception(f'Price remains within exit range ({sl})<{no_bid}<({tp})')   
            limit = no_bid - spread
            if (limit < Decimal(0.01)):
                raise Exception("Liquidity error.")
            limit = Decimal(limit).quantize(Decimal('0.01'))
            return count, limit, side

    # ------------------------------------------------------------------ #

    def make_wager(self, yes_ask, yes_bid, yes_estimate, bankroll, kelly_fraction, edge_minimum, market_cap):
        # FIX: default for unrecognized kelly fraction (was a NameError risk)
        kelly_multipliers = {
            'FULL_KELLY': 1.0,
            'HALF_KELLY': 0.5,
            'QUARTER_KELLY': 0.25,
        }
        if kelly_fraction not in kelly_multipliers:
            raise Exception(f'Unknown kelly_fraction: {kelly_fraction}')
        multiplier = kelly_multipliers[kelly_fraction]

        no_bid = 1 - yes_ask
        no_ask = 1 - yes_bid
        no_estimate = 1 - yes_estimate

        # FIX: spread was only computed inside `if yes_bid:` (NameError when bid == 0)
        spread = float(yes_ask) - float(yes_bid)

        estimated_fee = BASE_FEE_MULTIPLIER * float(yes_ask) * (1 - float(yes_ask))
        self.ui.write_to_machine(f'spread: {spread}')   # FIX: was labeled 'spred'
        self.ui.write_to_machine(f'fee: {estimated_fee}')  # FIX: was printing spread

        estimated_yes_edge = float(yes_estimate) - (yes_ask + estimated_fee + spread)
        estimated_no_edge = no_estimate - (no_ask + estimated_fee + spread)

        if estimated_yes_edge >= float(edge_minimum) and estimated_yes_edge >= estimated_no_edge:
            kelly_wager = self.calculate_kelly_criterion(
                yes_estimate, yes_ask, estimated_fee + spread
            ) * multiplier * bankroll
            wager = min(kelly_wager, bankroll * market_cap)
            if self.extensions['extension_c']:
                count = Decimal(float(wager) / (yes_ask + estimated_fee + spread))  # FIX: integer contracts
            else:
                count = int(float(wager) / (yes_ask + estimated_fee + spread))  # FIX: integer contracts
            limit = Decimal(str(yes_ask)).quantize(Decimal('0.01'))
            spread = Decimal(spread).quantize(Decimal('0.01'))
            limit = limit + spread
            return count, limit, wager, 'yes'

        elif estimated_no_edge >= float(edge_minimum) and estimated_no_edge >= estimated_yes_edge:
            kelly_wager = self.calculate_kelly_criterion(
                no_estimate, no_ask, estimated_fee + spread
            ) * multiplier * bankroll
            wager = min(kelly_wager, bankroll * market_cap)
            if self.extensions['extension_c']:
                count = Decimal(float(wager) / (no_ask + estimated_fee + spread))
            else:
                count = int(float(wager) / (no_ask + estimated_fee + spread))
            limit = Decimal(str(no_ask)).quantize(Decimal('0.01'))  # FIX: was 0.0001
            spread = Decimal(spread).quantize(Decimal('0.01'))
            limit = limit + spread
            return count, limit, wager, 'no'

        return 0, 0, 0, 'none'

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
        # Note: fans of the formula use odds; for binary contracts at price c,
        # f* = (p - c) / (1 - c), which matches below -- but only if c
        # includes fees, which the caller passes separately. Double-check this.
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
        # FIX: self.kalshi_api didn't exist; typo in 'time-in_force';
        #      check_receipt was missing the count arg; self.feed.portfolio didn't exist
        kalshi_api = self.dada.dada.kalshi_api
        stop_loss = self.params['stop_loss']
        take_profit = self.params['take_profit']
        time_in_force = self.params['time_in_force']
        market_ticker = self.feed.current_market_ticker
        yes_ask = float(self.feed.yes_ask_dollars_str)
        yes_bid = float(self.feed.yes_bid_dollars_str)

        if not market_ticker or yes_ask is None or yes_bid is None:
            return

        self.check_positions(kalshi_api, market_ticker, 'sell')
        count, limit, side = self.get_executable_bid(yes_ask, yes_bid, stop_loss, take_profit, yes_ask)

        fill_count = self.make_order(
            kalshi_api, side, limit, market_ticker, count, 'sell',
            True, time_in_force, None, self.dada.dada.portfolio  # FIX: reduce=True
        )
        self.check_receipt(fill_count, count, side, limit, market_ticker, 'sell')

    # ------------------------------------------------------------------ #

    def check_receipt(self, fill_count, count, side, limit, market_ticker, intent):
        if not (fill_count > 0):
            raise Exception('No fills on order')

        if intent == 'sell':
            new_count = count - int(fill_count)
            if new_count <= 0:
                self.last_order = None  # FIX: was left with count <= 0
                self.machine_memory.save_to_file({})
            else:
                if self.extensions['extension_c']:
                    fc = Decimal(new_count)
                else:
                    fc = int(new_count)
        
                self.last_order = {
                    'count': str(fc), 'side': side,
                    'limit': str(limit), 'market_ticker': market_ticker,
                }
                self.machine_memory.save_to_file(self.last_order)
            # If still holding remaining contracts, retry next loop iteration
            raise MonitorStateError('Partial exit; will retry remainder') if new_count > 0 \
                else MonitorStateError('Position fully exited')

        if self.extensions['extension_c']:
            fc = Decimal(fill_count)
        else:
            fc = int(fill_count)

        if self.last_order is not None:
            if market_ticker == self.last_order['market_ticker']:
                self.repeated_market_order = 2
            else:
                self.repeated_market_order = 1

        self.last_order = {
            'count': str(fc), 'side': side,
            'limit': str(limit), 'market_ticker': market_ticker,
        }

        self.machine_memory.save_to_file(self.last_order)

        raise MonitorStateError('Position acquired; switching to sell')

    # ------------------------------------------------------------------ #

    def estimate_chances(self, estimation_method, minutes_remaining, close_time, yes_bid, yes_ask):
        feed = self.feed
        if feed is None:
            raise Exception('No feed available')

        strike = feed.strike_str
        benchmark_data = feed.benchmark_data
        spot = feed.current_spot_str

        # FIX: `not x` treats valid 0 values as missing; use `is None`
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

            if (estimation_method == 'Ensemble'):
                est = ['Mix']
                #if self.series_ticker == 'KXBTC15M' or self.series_ticker == 'KXETH15M':
                #    if vol_1m <= Decimal('0.0004'):
                #        est = ['AbliterationT', 'Empirical']
                #else:
                #    if vol_1m <= Decimal('0.0006'):
                #        est = ['AbliterationT', 'Empirical']

                if vol_1m <= Decimal('0.0006'):
                    est = ['AbliterationT', 'WateverThisIs','AblT2']
                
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

            # FIX: tkinter calls from a worker thread are unsafe; schedule on the UI thread
            self.root.after(
                0, lambda: self.ui.last_updated_label.config(
                    text=f'Last updated (UTC): {dt.datetime.now(dt.timezone.utc)}'
                )
            )
            return estimate

        except Exception as exc:
            logging.warning('estimate_chances failed: %s', exc)
            raise Exception(str(exc))
