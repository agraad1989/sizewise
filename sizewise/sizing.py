"""Deterministic sizing engine. The LLM never picks parts; this module does."""
import math
from .catalog import Catalog
from .models import Requirements, Lom, Line

HEADROOM = {"economy": 1.0, "balanced": 1.2, "premium": 1.5}
DRIVE_TYPE = {"economy": "sas_ssd", "balanced": "sas_ssd", "premium": "nvme"}
MIN_DRIVES = 4


def _cpu_options(cat, req, need):
    options = []
    for sockets in range(1, req.max_sockets + 1):
        for cpu in cat.items("cpu"):
            if cpu["base_ghz"] >= req.ghz and cpu["cores"] * sockets >= need:
                options.append((sockets, cpu))
    return options


def _pick_cpu(cat, req, tier):
    """Returns (sockets, cpu, note). Falls back to zero headroom if the tier's
    headroom cannot be met within the socket/frequency limits."""
    note = None
    options = _cpu_options(cat, req, req.cores * HEADROOM[tier])
    if not options and tier != "economy":
        options = _cpu_options(cat, req, req.cores)
        note = "Core headroom for this tier is not achievable with the catalog; sized to requirement only"
    if not options:
        raise ValueError("No CPU combination satisfies cores/frequency")
    if tier == "premium":
        # highest frequency first, then cheapest
        options.sort(key=lambda o: (-o[1]["base_ghz"], o[0] * o[1]["price"]))
    else:
        options.sort(key=lambda o: o[0] * o[1]["price"])
    return options[0][0], options[0][1], note


def _pick_dimms(cat, chassis, sockets, need_gb, tier):
    need = need_gb * HEADROOM[tier]
    populated = sockets * chassis["dimm_channels"]          # 1DPC balanced
    for dimm in sorted(cat.items("dimm"), key=lambda d: d["gb"]):
        if populated * dimm["gb"] >= need:
            return dimm, populated
    # fallback: 2DPC with the largest DIMM (note: speed may drop)
    return max(cat.items("dimm"), key=lambda d: d["gb"]), populated * 2


def _pick_drives(cat, req, tier):
    dtype = DRIVE_TYPE[tier]
    best = None
    for d in cat.search("drive", type=dtype):
        count = max(MIN_DRIVES, math.ceil(req.raw_tb / d["tb"]))
        cost = count * d["price"]
        if best is None or cost < best[2]:
            best = (d, count, cost)
    return best[0], best[1]


def _pick_chassis(cat, req, drive_count, sockets):
    fits = [c for c in cat.search("chassis", vendor=req.vendor)
            if c["bays"] >= drive_count and c["max_sockets"] >= sockets]
    if not fits:
        raise ValueError("No chassis has enough drive bays")
    return min(fits, key=lambda c: c["price"])


def _pick_cards(cat, category, bw, tier):
    """Cheapest card family meeting bw with >= 2 ports (redundancy).
    Prefers <= 2 cards to conserve PCIe slots."""
    bw = bw * (1.5 if tier == "premium" else 1.0)
    options = []
    for card in cat.items(category):
        n = max(1, math.ceil(max(bw / card["speed_gbps"], 2) / card["ports"]))
        options.append((card, n))
    compact = [o for o in options if o[1] <= 2] or [min(options, key=lambda o: o[1])]
    return min(compact, key=lambda o: o[0]["price"] * o[1])


def _pick_psu(cat, watts):
    for psu in sorted(cat.items("psu"), key=lambda p: p["watts"]):
        if psu["watts"] * 0.8 >= watts:      # keep 20% headroom, 1+1 redundant
            return psu
    return max(cat.items("psu"), key=lambda p: p["watts"])


def build_lom(cat: Catalog, req: Requirements, tier: str) -> Lom:
    lom = Lom(tier=tier)
    sockets, cpu, cpu_note = _pick_cpu(cat, req, tier)
    lom.sockets = sockets

    drive, drive_count = _pick_drives(cat, req, tier)
    chassis = _pick_chassis(cat, req, drive_count, sockets)
    dimm, dimm_count = _pick_dimms(cat, chassis, sockets, req.memory_gb, tier)
    ctrl = cat.search("raid_controller", **{"for": drive["type"]})[0]
    nic, nic_n = _pick_cards(cat, "nic", req.eth_gbps, tier)
    hba, hba_n = _pick_cards(cat, "hba", req.san_gbps, tier)

    watts = (sockets * cpu["tdp"] + dimm_count * 15 + drive_count * 15
             + nic_n * 25 + hba_n * 15 + 150)
    psu = _pick_psu(cat, watts)
    lic = cat.items("mgmt_license")[0]

    def add(cat_name, item, qty, desc):
        lom.lines.append(Line(cat_name, item["pn"], qty, desc, item["price"]))

    add("Chassis", chassis, 1, chassis["name"])
    add("CPU", cpu, sockets, f'{cpu["model"]} ({cpu["cores"]}C @ {cpu["base_ghz"]} GHz)')
    add("Memory", dimm, dimm_count, f'{dimm["gb"]} GB DIMM')
    add("Drive", drive, drive_count, f'{drive["tb"]} TB {drive["type"]}')
    add("Controller", ctrl, 1, ctrl["for"] + " controller")
    add("NIC", nic, nic_n, f'{nic["ports"]}x {nic["speed_gbps"]}G NIC')
    add("HBA", hba, hba_n, f'{hba["ports"]}x FC{hba["speed_gbps"]} HBA')
    add("PSU", psu, 2, f'{psu["watts"]} W PSU (1+1)')
    add("License", lic, 1, lic["name"])

    lom.warnings = validate(lom, chassis, sockets, dimm_count, drive_count,
                            nic_n + hba_n + 1, psu, watts, req, cpu, dimm)
    if cpu_note:
        lom.warnings.append(cpu_note)
    return lom


def validate(lom, chassis, sockets, dimm_count, drive_count, pcie_used,
             psu, watts, req, cpu, dimm):
    w = []
    if sockets > chassis["max_sockets"]:
        w.append("Socket count exceeds chassis limit")
    if dimm_count > sockets * chassis["dimm_slots_per_socket"]:
        w.append("DIMM count exceeds available slots")
    if dimm_count > sockets * chassis["dimm_channels"]:
        w.append("2DPC population: memory speed may be reduced")
    if drive_count > chassis["bays"]:
        w.append("Drive count exceeds bays")
    if pcie_used > chassis["pcie_slots"]:
        w.append("PCIe slots exhausted")
    if psu["watts"] * 0.8 < watts:
        w.append("PSU capacity is tight for the estimated power draw")
    if sockets * cpu["cores"] < req.cores:
        w.append("Total cores below requirement")
    if dimm_count * dimm["gb"] < req.memory_gb:
        w.append("Total memory below requirement")
    return w


def build_all(cat: Catalog, req: Requirements):
    return [build_lom(cat, req, t) for t in ("economy", "balanced", "premium")]
