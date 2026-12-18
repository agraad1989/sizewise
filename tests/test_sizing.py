from sizewise.catalog import Catalog
from sizewise.models import Requirements
from sizewise.sizing import build_all


def req(**kw):
    base = dict(cores=64, ghz=2.4, memory_gb=512, raw_tb=20,
                eth_gbps=50, san_gbps=64, vendor="HPE")
    base.update(kw)
    return Requirements(**base)


def test_three_tiers_returned():
    loms = build_all(Catalog(), req())
    assert [l.tier for l in loms] == ["economy", "balanced", "premium"]


def test_requirements_met_and_no_warnings():
    cat = Catalog()
    for lom in build_all(cat, req()):
        hard = [w for w in lom.warnings if "headroom" not in w]
        assert hard == [], hard
        cores = next(l for l in lom.lines if l.category == "CPU")
        assert cores.qty * cat.get("cpu", cores.pn)["cores"] >= 64


def test_prices_increase_with_tier():
    e, b, p = build_all(Catalog(), req())
    assert e.total <= b.total <= p.total


def test_memory_is_balanced_across_channels():
    for lom in build_all(Catalog(), req()):
        mem = next(l for l in lom.lines if l.category == "Memory")
        assert mem.qty % (lom.sockets * 8) == 0


def test_vendor_filter():
    for lom in build_all(Catalog(), req(vendor="Dell")):
        chassis = next(l for l in lom.lines if l.category == "Chassis")
        assert "DELL" in chassis.pn
