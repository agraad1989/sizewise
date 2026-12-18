from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Requirements:
    cores: int                    # total cores required
    ghz: float                    # minimum base frequency
    memory_gb: int
    raw_tb: float                 # raw drive capacity, before RAID
    eth_gbps: float               # total Ethernet bandwidth
    san_gbps: float               # total storage-network bandwidth
    vendor: str = "HPE"           # HPE | Dell
    max_sockets: int = 2


@dataclass
class Line:
    category: str
    pn: str
    qty: int
    description: str
    unit_price: float

    @property
    def total(self):
        return self.qty * self.unit_price


@dataclass
class Lom:
    tier: str
    lines: List[Line] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    sockets: int = 0

    @property
    def total(self):
        return sum(l.total for l in self.lines)

    def to_dict(self):
        return {
            "tier": self.tier,
            "total_price": self.total,
            "warnings": self.warnings,
            "lines": [
                {"category": l.category, "pn": l.pn, "qty": l.qty,
                 "description": l.description, "unit_price": l.unit_price}
                for l in self.lines
            ],
        }
