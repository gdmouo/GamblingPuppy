from gambling_puppy import (GamblingPuppy)
from feed import (Feed)
from machine_ui import (MachineUI)

class Machine:
    def __init__(self, root, panel, series_ticker, login_details, dada):
        self.dada = dada
        self.kalshi_api = self.dada.kalshi_api

        self.ui = MachineUI(self, root,panel,series_ticker)
        self.gambling_puppy = GamblingPuppy(self, root, panel, series_ticker)
        self.monitor = Feed(self, root,series_ticker,login_details,self.gambling_puppy)