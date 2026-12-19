import json
import threading
import time
from decimal import Decimal
import numpy as np
from datetime import datetime
from scipy import stats
from coinbase_api import (CoinbaseAPI)
from brier_recorder import (BrierRecorder)
from kraken_api import (KrakenAPI)

SECONDS_IN_DAY = 86400
SECONDS_IN_HOUR = 3600
HOURS_IN_YEAR = 8760
DEFAULT_MC_SIMS = 25_000
VOL_REFRESH_SECONDS = 60

class WinEstimator:
    def __init__(self, series, dada):
        self.series = series
        self.closes = None
        self.log_returns = None
        self.vol_1m = None
        self.df = None
        self.coinbase_api = CoinbaseAPI(series)
        self._volatility_lock = threading.Lock()
        self.kraken_api = None
        self._refreshed_at = float("-inf")
        self._rng = np.random.default_rng()
        self.dada = dada

        self.brier_recorder = BrierRecorder(
            self.series,
            ['Lognormal', 'Empirical', 'AbliterationT', 'WateverThisIs', 'Historical', 'AblT2', 'Jump', 'Mix', 'Kalshi'],
            self
        )

    def to_unix_timestamp(self, value):
        if isinstance(value, datetime):
            if value.tzinfo is None:
                raise ValueError("Naive datetime is not supported")

            return value.timestamp()

        return float(value)

    def refresh_volatility(self):
        with self._volatility_lock:
            try:
                if time.monotonic() - self._refreshed_at < VOL_REFRESH_SECONDS and self.vol_1m is not None:
                    return

                lookback_hours = 5

                end = int(time.time()) // 60 * 60
                start = end - lookback_hours * 3600
                start_key = str(start)

                result = self.coinbase_api.minute_volatility_candles.get(start_key, None)

                index = start
                granularity = 60

                array = []
                while result is not None and index < end:
                    value = result
                    array.append(value)
                    index += granularity
                    start_key = str(index)
                    result = self.coinbase_api.minute_volatility_candles.get(start_key, None)

                index -= granularity

                if index < end:
                    try:
                        #raise Exception()
                        dict_update = self.coinbase_api.get_candles_lookbetween(index, end, granularity)
                        if dict_update:
                            sorted_updates = sorted(dict_update, key=lambda item: int(item["time"]))
                            meow = {int(item["time"]): item["close"] for item in sorted_updates}
                            merged = {
                                int(k): v
                                for k, v in (self.coinbase_api.minute_volatility_candles | meow).items()
                            }
                            self.coinbase_api.minute_volatility_candles = dict(
                                sorted(merged.items(), key=lambda pair: pair[0])
                            )

                            # Build contiguous series from `start` to `end` in ascending time order
                            array = [
                                self.coinbase_api.minute_volatility_candles[ts]
                                for ts in range(start, end, granularity)
                                if ts in self.coinbase_api.minute_volatility_candles
                            ]
                    except Exception as exc:
                        print(str(exc))
                        try:
                            if (self.kraken_api is None):
                                self.kraken_api = KrakenAPI(self.series)
                            dict_update = self.kraken_api.get_candles(3)
                            if dict_update:
                                sorted_updates = sorted(dict_update, key=lambda item: int(item["time"]))
                                meow = {int(item["time"]): item["close"] for item in sorted_updates}
                                merged = {
                                    int(k): v
                                    for k, v in (self.coinbase_api.minute_volatility_candles | meow).items()
                                }
                                self.coinbase_api.minute_volatility_candles = dict(
                                    sorted(merged.items(), key=lambda pair: pair[0])
                                )

                                # Build contiguous series from `start` to `end` in ascending time order
                                array = [
                                    self.coinbase_api.minute_volatility_candles[ts]
                                    for ts in range(start, end, granularity)
                                    if ts in self.coinbase_api.minute_volatility_candles
                                ]
                        except Exception as exc:
                            raise Exception(str(exc))

                closes = np.asarray(
                    array,
                    dtype=float,
                )

                if closes.ndim != 1 or closes.size < 2:
                    raise RuntimeError("Not enough historical candles")
                if not np.all(np.isfinite(closes) & (closes > 0)):
                    raise RuntimeError("Invalid candle prices")
                
                returns = np.diff(np.log(closes))
                weights = 0.94 ** np.arange(returns.size - 1, -1, -1)
                volatility = np.sqrt(np.average(returns**2, weights=weights))
                if not np.isfinite(volatility) or volatility <= 0:
                    raise RuntimeError("Invalid volatility")

                self.closes = closes
                if len(returns) < 60:
                    raise RuntimeError("Insufficient returns")
                self.log_returns = returns
                df_sample = returns[-1500:] if returns.size > 1500 else returns
                self.df, _, _ = stats.t.fit(df_sample, floc=0)
                self.vol_1m = volatility
                self._refreshed_at = time.monotonic()
            except Exception as exc:
                print(str(exc))
                self._refreshed_at = time.monotonic()

    def prob_above_settlement(self, strike, close_time, benchmark, *, now=None):
        strike = float(strike)
        if isinstance(close_time, datetime):
            if close_time.tzinfo is None:
                raise ValueError("close_time must be timezone-aware")

            close_ms = int(round(close_time.timestamp() * 1000))
        else:
            close_ms = int(round(
                self.to_unix_timestamp(close_time) * 1000
            ))
        now_ms = 1000 * (time.time() if now is None else float(now))
        if not np.isfinite(strike) or strike <= 0:
            raise ValueError("Invalid strike")
        if not np.isfinite(now_ms) or close_ms % 900_000:
            raise ValueError("Expected a quarter-hour close and valid clock time")

        try:
            frame = json.loads(benchmark["data"])
            tick_ms = int(frame["time"])
            price = float(frame["value"])
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise ValueError("CF Benchmarks tick unavailable") from exc

        expected_index = {
            "KXBTC15M": "BRTI",
            "KXETH15M": "ETHUSD_RTI",
            "KXSOL15M": "SOLUSD_RTI",
            "KXXRP15M": "XRPUSD_RTI",
        }.get(self.series)

        if expected_index is None or frame.get("id") != expected_index:
            raise ValueError("CF Benchmarks index does not match the market")
        if not np.isfinite(price) or price <= 0:
            raise ValueError("Invalid CF Benchmarks price")
        if not 0 <= now_ms - tick_ms <= 5000:
            raise ValueError("CF Benchmarks tick is stale or ahead of the clock")
        if now_ms >= close_ms:
            raise ValueError("Market has closed")

        start_ms = close_ms - 60_000
        observed = 0
        observed_sum = 0.0
        if tick_ms > start_ms:
            try:
                partial = benchmark["last_60s_windowed_average_15min"]
                window_start = int(partial["window_start_ts_ms"])
                window_end = int(partial["window_end_ts_exclusive"])
                observed = int(partial["window_size"])
                average = float(partial["value"])
            except (KeyError, TypeError, ValueError, OverflowError) as exc:
                raise ValueError("Final-minute benchmark average unavailable") from exc

            expected_count = (tick_ms - start_ms) // 1000
            if (
                window_start != start_ms
                or window_end != tick_ms
                or not 1 <= observed < 60
                or observed != expected_count
                or not np.isfinite(average)
                or average <= 0
            ):
                raise ValueError("Final-minute benchmark average is incomplete or mismatched")
            observed_sum = observed * average

        self.refresh_volatility()
        if now is None:
            check_ms = time.time() * 1000
            if check_ms >= close_ms or check_ms - tick_ms > 5000:
                raise ValueError("Benchmark snapshot expired while loading volatility")

        remaining = 60 - observed
        first_unknown_ms = start_ms + (observed + 1) * 1000
        first_delay = (first_unknown_ms - tick_ms) / 1000
        subsequent_weights = np.arange(1, remaining, dtype=float) / 60
        variance_time = first_delay * (remaining / 60)**2 + np.sum(
            subsequent_weights**2
        )
        mean = (observed_sum + remaining * price) / 60
        sigma = price * self.vol_1m * np.sqrt(variance_time / 60)
        return float(stats.norm.sf((strike - mean) / sigma))


    def prob_above_t_mc(self, minutes_to_close, strike, spot, n_sims=DEFAULT_MC_SIMS):
        self.refresh_volatility()
        minutes = float(minutes_to_close)
        strike_val = float(strike)
        spot_val = float(spot)

        if minutes <= 0:
            raise RuntimeError("Market has closed")

        steps = int(np.ceil(minutes))

        threshold = np.log(strike_val / spot_val)

        df, _, _ = stats.t.fit(self.log_returns)

        if df <= 2:
            df = 2.5

        rng = np.random.default_rng()
        z = rng.standard_t(df, size=(n_sims, steps)) / np.sqrt(df / (df - 2))

        total_log_ret = (self.vol_1m * z).sum(axis=1)

        return float(np.mean(total_log_ret >= threshold))

    def prob_above_empirical(self, minutes_to_close, strike, spot):
        self.refresh_volatility()
        minutes = float(minutes_to_close)
        strike_val = float(strike)
        spot_val = float(spot)

        if minutes <= 0:
            return None

        horizon = max(1, round(minutes))

        move_needed = np.log(
            strike_val / spot_val
        )

        rolling_returns = np.convolve(
            self.log_returns,
            np.ones(horizon),
            mode="valid"
        )

        return float(
            np.mean(rolling_returns >= move_needed)
        )

    def prob_above_lognormal(self, minutes_to_close, strike, spot):
        self.refresh_volatility()
        minutes = float(minutes_to_close)
        stwike = float(strike)
        cuwwent_pwice = float(spot)

        if minutes <= 0:
            raise RuntimeError("Market has closed")

        threshold = np.log(
            stwike / cuwwent_pwice
        )

        sigma = self.vol_1m * np.sqrt(minutes)

        self.mu_1m = np.mean(self.log_returns)
        mu = self.mu_1m * minutes
        
        sigma = self.vol_1m * np.sqrt(minutes)

        drift = float(
            stats.norm.sf(
                (threshold - mu) / sigma
            )
        )

        return drift

    def prob_historical(self, minutes_to_close, strike, spot):
        price = Decimal(str(spot))

        end = int(time.time()) // 60 * 60
        start = end - HOURS_IN_YEAR/12 * 3600
        start = (start // 86400) * 86400

        start_key = str(start)
        coinbase_api = self.coinbase_api
        result = coinbase_api.daily_candles.get(start_key)

        if result is None:
            entries = coinbase_api.get_candles_lookahead(start,SECONDS_IN_DAY,HOURS_IN_YEAR/12)
            dict_update = {item["time"]: item for item in entries}
            coinbase_api.daily_candles = coinbase_api.daily_candles | dict_update
            coinbase_api.save_candles(coinbase_api.daily_candles, coinbase_api.daily_candle_memory)

        daily_candles_month_to_now = {k: v for k, v in coinbase_api.daily_candles.items() if Decimal(v['low']) <= price <= Decimal(v['high'])}
        minutes_with_price = {}

        for day in daily_candles_month_to_now.values(): 
            start = int(day['time'])
            start_key = str(start)
            result = coinbase_api.hourly_candles.get(start_key)
            
            if result is None:
                entries = coinbase_api.get_candles_lookahead(start,SECONDS_IN_HOUR,24)
                dict_update = {item["time"]: item for item in entries}
                coinbase_api.hourly_candles = coinbase_api.hourly_candles | dict_update
                coinbase_api.save_candles(coinbase_api.hourly_candles, coinbase_api.hourly_candles_memory)

            hourly_candles_in_day = {k: v for k, v in coinbase_api.hourly_candles.items() if Decimal(v['low']) <= price <= Decimal(v['high'])}

            for hour in hourly_candles_in_day.values():
                start = int(hour['time'])
                start_key = str(start)

                result = coinbase_api.minute_candles.get(start_key)

                if result is None:
                    entries = coinbase_api.get_candles_lookahead(start,60,1)
                    dict_update = {item["time"]: item for item in entries}
                    coinbase_api.minute_candles = coinbase_api.minute_candles | dict_update
                    coinbase_api.save_candles(coinbase_api.minute_candles, coinbase_api.minute_candle_memory)

                minute_candles_in_hour = {k: v for k, v in coinbase_api.minute_candles.items() if Decimal(v['low']) <= price <= Decimal(v['high'])}
                minutes_with_price = minutes_with_price | minute_candles_in_hour

        count = 0
        win_count = 0

        lookahead = int(minutes_to_close) * 60

        for minute in minutes_with_price.values():
            count+=1
            try:
                key = str(int(int(minute['time']) + lookahead))
                result = coinbase_api.minute_candles.get(key)
                if result is None:
                    result = coinbase_api.get_candle_lookahead(int(minute['time']),60,lookahead)
                    coinbase_api.minute_candles[result['time']] = result
            except Exception:
                count-= 1
                continue
            low = Decimal(str(result['low']))
            high = Decimal(str(result['high']))
            start = Decimal(str(result['start']))
            close = Decimal(str(result['close']))
            est_avg = (low + high + start + close)/4
            if est_avg >= strike:
                win_count+= 1

        coinbase_api.save_candles(coinbase_api.minute_candles, coinbase_api.minute_candle_memory)
    
        try:
            probability = Decimal(win_count)/Decimal(count)
            return float(probability)
        except Exception:
            return 0

    def prob_above_t_mc_v2(
        self, minutes_to_close, strike, spot,
        n_sims=DEFAULT_MC_SIMS,
        seed=None
    ):
        self.refresh_volatility()

        minutes = float(minutes_to_close)
        strike = float(strike)
        spot = float(spot)

        if minutes <= 0:
            raise RuntimeError("Market has closed")

        if strike <= 0 or spot <= 0:
            raise ValueError("Invalid price")

        returns = self.log_returns
        returns = returns[np.isfinite(returns)]

        if len(returns) < 60:
            raise RuntimeError("Insufficient returns")

        def ewma_variance(lam):
            weights = lam ** np.arange(len(returns))[::-1]
            return np.average(returns ** 2, weights=weights)

        # Blended volatility
        short_var = ewma_variance(0.94)
        long_var = ewma_variance(0.99)

        volatility = np.sqrt(
            0.65 * short_var +
            0.35 * long_var
        )

        # Fit Student's t
        raw_df, _, _ = stats.t.fit(returns, floc=0)

        if not np.isfinite(raw_df):
            raise RuntimeError("Invalid fitted df")

        df = np.clip(raw_df, 4.0, 30.0)

        # Required logarithmic return
        threshold = np.log(strike / spot)

        # Fractional minute support
        steps = int(np.ceil(minutes))

        durations = np.ones(steps)
        durations[-1] = minutes - (steps - 1)

        # Monte Carlo
        rng = np.random.default_rng(seed)

        z = rng.standard_t(
            df,
            size=(n_sims, steps)
        )

        # Normalize variance
        z *= np.sqrt((df - 2) / df)

        # Scale each time step
        z *= volatility * np.sqrt(durations)

        total_log_ret = z.sum(axis=1)

        probability = float(
            np.mean(total_log_ret >= threshold)
        )
        return probability

    def prob_above_jump_diffusion(
        self,
        minutes_to_close, strike, spot,
        jump_threshold=3.5
    ):
        self.refresh_volatility()

        minutes = float(minutes_to_close)
        strike = float(strike)
        spot = float(spot)

        if minutes <= 0:
            return None

        if strike <= 0 or spot <= 0:
            raise ValueError("Invalid price")

        returns = np.asarray(self.log_returns, dtype=float)
        returns = returns[np.isfinite(returns)]

        if len(returns) < 120:
            raise RuntimeError("Insufficient historical returns")

        # Required log return
        threshold = np.log(strike / spot)

        # Robust volatility estimate
        median = np.median(returns)

        mad = np.median(
            np.abs(returns - median)
        )

        robust_sigma = mad * 1.4826

        #if robust_sigma <= 0:
        #    raise RuntimeError("Invalid robust volatility")

        # Identify potential jumps
        jump_mask = (
            np.abs(returns - median)
            > jump_threshold * robust_sigma
        )

        jump_returns = returns[jump_mask]

        # Estimate ordinary volatility using non-jump returns
        lam = 0.94

        weights = lam ** np.arange(len(returns))[::-1]

        normal_returns = returns[~jump_mask]
        normal_weights = weights[~jump_mask]

        if len(normal_returns) < 60:
            raise RuntimeError("Insufficient normal returns")

        sigma = np.sqrt(
            np.average(
                normal_returns ** 2,
                weights=normal_weights
            )
        )

       # if not np.isfinite(sigma) or sigma <= 0:
        #    raise RuntimeError("Invalid diffusion volatility")

        # Zero continuous log drift
        mu = 0.0

        # Estimate jump parameters
        jump_lambda = len(jump_returns) / len(returns)

        if len(jump_returns) >= 5:
            jump_mu = np.mean(jump_returns)
            jump_sigma = np.std(jump_returns, ddof=1)
        else:
            # Too few observations to estimate jumps reliably
            jump_lambda = 0.0
            jump_mu = 0.0
            jump_sigma = 0.0

            # Restore total volatility when jumps are disabled
            sigma = self.vol_1m

        # Expected number of jumps
        expected_jumps = jump_lambda * minutes

        # Include enough terms to capture virtually all
        # of the Poisson probability mass
        max_jumps = int(
            stats.poisson.ppf(
                1 - 1e-12,
                expected_jumps
            )
        )

        k = np.arange(max_jumps + 1)

        # Probability of exactly k jumps
        jump_probs = stats.poisson.pmf(
            k,
            expected_jumps
        )

        # Conditional return distribution
        means = mu * minutes + k * jump_mu

        variances = (
            sigma ** 2 * minutes
            + k * jump_sigma ** 2
        )

        # Probability of exceeding strike given k jumps
        conditional_probs = stats.norm.sf(
            (threshold - means) / np.sqrt(variances)
        )

        probability = np.sum(
            jump_probs * conditional_probs
        )

        return float(np.clip(probability, 0.0, 1.0))

    def brier_weighted_mix(self, strike, close_time, benchmark, spot, minutes_to_close):
        try:
            up_log = self.prob_above_lognormal(minutes_to_close, strike, spot)
            up_emp = self.prob_above_empirical(minutes_to_close, strike, spot)
            up_t = self.prob_above_t_mc(minutes_to_close, strike, spot)
            up_wha = self.prob_above_settlement(strike, close_time, benchmark)
            up_vag = self.prob_historical(minutes_to_close, strike, spot)
            up_meow = self.prob_above_t_mc_v2(minutes_to_close, strike, spot)
            jump = self.prob_above_jump_diffusion(minutes_to_close, strike, spot)

            try: 
                up_log_average = 1 - self.brier_recorder.get_brier_average('Lognormal')
                up_emp_average = 1 - self.brier_recorder.get_brier_average('Empirical')
                up_t_average = 1 - self.brier_recorder.get_brier_average('AbliterationT')
                up_wha_average = 1 - self.brier_recorder.get_brier_average('WateverThisIs')
                up_vag_average = 1 - self.brier_recorder.get_brier_average('Historical')
                up_meow_average = 1 - self.brier_recorder.get_brier_average('AblT2')
                up_jump_average = 1 - self.brier_recorder.get_brier_average('Jump')
                total = up_log_average+up_emp_average+up_t_average+up_wha_average+up_vag_average+up_meow_average+up_jump_average
                log_factor = up_log_average/total
                emp_factor = up_emp_average/total
                t_factor = up_t_average/total
                wha_factor = up_wha_average/total
                vag_factor = up_vag_average/total
                meow_factor = up_meow_average/total
                jump_factor = up_jump_average/total

                up_mix = log_factor * up_log + emp_factor * up_emp  + t_factor * (up_t) + wha_factor * (up_wha) + meow_factor * (up_meow) + vag_factor * (up_vag) + jump_factor * (jump)
                up_mix = float(up_mix)
            except Exception as exc:
                print(str(exc))
                up_mix = 0.1428 * (up_log) + 0.1428 * (up_emp) + 0.1428 * (up_t) + 0.1428 * (up_wha) + 0.1428 * (up_meow) + 0.1428 * (up_vag) + 0.1428 * (jump)
                up_mix = float(up_mix)

            kalshi = self.dada.feed.yes_ask_dollars_str
            if kalshi is not None:
                kalshi_val = float(kalshi)
                data = {
                    'Lognormal': up_log,
                    'Empirical': up_emp,
                    'AbliterationT': up_t,
                    'WateverThisIs': up_wha,
                    'Historical': up_vag,
                    'AblT2': up_meow,
                    'Jump': jump,
                    'Mix': up_mix,
                    'Kalshi': kalshi_val,
                }
                methods = ['Lognormal','Empirical','AbliterationT','WateverThisIs','Historical','AblT2','Jump','Mix', 'Kalshi']
                self.brier_recorder.append_to_list(data, self.dada.feed.current_market_ticker, methods)
        except Exception as exc:
            print(str(exc))
            return None

        return up_mix

    def mix_prob(self, strike, close_time, benchmark, spot, minutes_to_close):
        try:
            #up_log = self.prob_above_lognormal(minutes_to_close, strike, spot)
            #up_emp = self.prob_above_empirical(minutes_to_close, strike, spot)
            up_t = self.prob_above_t_mc(minutes_to_close, strike, spot)
            up_wha = self.prob_above_settlement(strike, close_time, benchmark)
            up_meow = self.prob_above_t_mc_v2(minutes_to_close, strike, spot)
            jump = self.prob_above_jump_diffusion(minutes_to_close, strike, spot)

            factor = 1/4
            up_mix = factor * (up_t) + factor * (up_wha) + factor * (up_meow) + factor * (jump)
            up_mix = float(up_mix)

            kalshi = self.dada.feed.yes_ask_dollars_str
            if kalshi is not None:
                kalshi_val = float(kalshi)
                data = {
                    'AbliterationT': up_t,
                    'WateverThisIs': up_wha,
                    'AblT2': up_meow,
                    'Jump': jump,
                    'Mix': up_mix,
                    'Kalshi': kalshi_val,
                }
                methods = ['AbliterationT','WateverThisIs','AblT2','Jump','Mix', 'Kalshi']
                self.brier_recorder.append_to_list(data, self.dada.feed.current_market_ticker, methods)
        except Exception as exc:
            print(str(exc))
            return None

        return up_mix

    def get_mixed_estimate(self, params):
        estimation_methods = params['estimation_methods']
        strike = params['strike']
        close_time = params['close_time']
        benchmark = params['benchmark']
        spot = params['spot']
        minutes_remaining = params['minutes_remaining']

        total = float(0)
        count = 0

        for e in estimation_methods:
            try:
                match e:
                    case 'Lognormal':
                        estimate = self.prob_above_lognormal(minutes_remaining, strike, spot)
                    case 'Empirical':
                        estimate = self.prob_above_empirical(minutes_remaining, strike, spot)
                    case 'AbliterationT':
                        estimate = self.prob_above_t_mc(minutes_remaining, strike, spot)
                    case 'WateverThisIs':
                        estimate = self.prob_above_settlement(
                            strike, close_time, benchmark
                        )
                    case 'Historical':
                        estimate = self.prob_historical(minutes_remaining, strike, spot)
                    case 'AblT2':
                        estimate = self.prob_above_t_mc_v2(minutes_remaining, strike, spot)
                    case 'Jump':
                        estimate = self.prob_above_jump_diffusion(minutes_remaining, strike, spot)
                    case 'Mix':
                        estimate = self.mix_prob(strike, close_time, benchmark, spot, minutes_remaining)
                    case 'Brier Weighted Mix':
                        estimate = self.brier_weighted_mix(strike, close_time, benchmark, spot, minutes_remaining)
                    case _:
                        raise ValueError(f"Unknown estimation method: {e}")

                if estimate is None:
                    return None

                total += estimate
            except Exception as exc:
                print(str(exc))
                return None

            count += 1

        if count == 0:
            return None

        average = total / float(count)
        return average