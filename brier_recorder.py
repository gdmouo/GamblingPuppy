import json
from decimal import Decimal
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    project_dir = Path(sys.executable).resolve().parent.parent
else:
    project_dir = Path(__file__).resolve().parent

class BrierRecorder:
    def __init__(self, series, estimation_methods,dada):
        self.prediction_entries = {e: [] for e in estimation_methods}
        self.brier_scores = {e: [] for e in estimation_methods}
        self.last_ticker_updated = {e: None for e in estimation_methods}
        self.last_score_updated = {e: 0 for e in estimation_methods}
        self.current_market = ""
        
        self.dada = dada
        self.file = project_dir / f"files/brier_records/.{series}_briar_file.json"
        self.get_saved_brier_scores()

    def get_saved_brier_scores(self):
        if self.file.exists() and self.file.stat().st_size > 0:
            with open(self.file, "r", encoding="utf-8") as file:
                data = json.load(file)
        else:
            data = []  # Start with an empty list if missing or empty

        for d in data:
            estimation_method = d['estimation_method']
            brier_value = float(d['brier_value'])
            self.brier_scores[estimation_method].append(brier_value)

    def get_brier_average(self, estimation_method):
        if self.last_ticker_updated[estimation_method] is not None:
            if self.last_ticker_updated[estimation_method] == self.current_market:
                return self.last_score_updated[estimation_method]
        else:
            self.last_ticker_updated[estimation_method] = self.current_market

        list = self.brier_scores[estimation_method]
        total = sum(list)
        count = len(list)
        average = total/count
        self.last_score_updated[estimation_method] = average
        return average

    def append_to_list(self, predictions, market_ticker, estimation_methods):
        if self.current_market != "" and market_ticker != self.current_market:
            if self.calculate_results(estimation_methods):
                self.current_market = market_ticker
        else:
            self.current_market = market_ticker

            for estimation_method in estimation_methods:
                self.prediction_entries[estimation_method].append(predictions[estimation_method])

    def calculate_results(self, estimation_methods):
        kalshi_api = self.dada.dada.dada.kalshi_api
        if not kalshi_api:
            return False
        
        result = kalshi_api.market(self.current_market).get("result")
        if result == 'yes' or result == 'no':
            print(result)
            value = 1 if result == 'yes' else 0
        else:
            return False

        results = []
        try:
            for estimation_method in estimation_methods:
                value = Decimal(value)
                total = sum((Decimal(prediction) - value)**2 for prediction in self.prediction_entries[estimation_method])
                entry = Decimal(total)/Decimal(len(self.prediction_entries[estimation_method]))
                self.prediction_entries[estimation_method].clear()
                result = self.save_result(entry, self.current_market, estimation_method)
                results.append(result)
        except Exception as exc:
            print(str(exc))
            return False

        return True

    def save_result(self, value, market_ticker, estimation_method):
        result = {
            "estimation_method": str(estimation_method),
            "brier_value": str(value),
            "market": str(market_ticker)
        }

        if self.file.exists() and self.file.stat().st_size > 0:
            with open(self.file, "r", encoding="utf-8") as file:
                data = json.load(file)
        else:
            data = []  # Start with an empty list if missing or empty

        data.append(result)

        with open(self.file, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=4)

        return result