from decimal import Decimal
from gambling_puppy import (GamblingPuppy)
from feed import (Feed)

class Machine:
    def __init__(self, root, panel, series_ticker, login_details, dada):
        self.dada = dada
        self.kalshi_api = self.dada.kalshi_api
        self.monitor = Feed(root,panel,series_ticker,login_details,self)
        self.gambling_puppy = GamblingPuppy(root, panel, self, series_ticker,self.monitor)