"""Provider errors. These never substitute invented figures."""


class DataUnavailable(Exception):
    def __init__(self, provider: str, ticker: str, message: str):
        self.provider = provider
        self.ticker = ticker
        self.message = message
        super().__init__(f"{provider} could not return {ticker}: {message}")
