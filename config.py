ESTIMATION_METHODS = ['Historical']
MARKETS = ['KXBTC15M','KXXRP15M']
MARKET_DATA = {
    'KXBTC15M': {
        "coinbase_tag": 'BTC',
        "cf_tag": 'BRTI'
    },
    'KXXRP15M': {
        "coinbase_tag": 'XRP',
        "cf_tag": 'XRPUSD_RTI'
    }
}
KELLY_FRACTIONS = ["FULL_KELLY", "HALF_KELLY", "QUARTER_KELLY"]
TIME_IN_FORCE_OPTIONS = ["immediate_or_cancel","fill_or_kill"]
ENVIRONMENTS = ["Demo","Production"]