from dataclasses import dataclass


@dataclass
class Position:
    symbol: str
    entry_date: str
    entry_price: float
    shares: int
    entry_reason: str
    entry_commission: float
    entry_slippage_cost: float

