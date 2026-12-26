ESTIMATION_METHODS = ['BenchmarkCloseAnchoredHistorical','BenchmarkAvgValueHistorical','BenchmarkCloseHistorical']
MARKETS = ['KXXRP15M','KXETH15M']
MARKET_DATA = {
    'KXXRP15M': {
        "coinbase_tag": 'XRP',
        "cf_tag": 'XRPUSD_RTI'
    },
    'KXETH15M': {
        "coinbase_tag": 'ETH',
        "cf_tag": 'ETHUSD_RTI'
    }
}
KELLY_FRACTIONS = ["FULL_KELLY", "HALF_KELLY", "QUARTER_KELLY"]
TIME_IN_FORCE_OPTIONS = ["immediate_or_cancel","fill_or_kill"]
ENVIRONMENTS = ["Demo","Production"]