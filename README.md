# SizeWise

An AI agent that turns five basic sizing answers into **three validated LOM options**
(Economy / Balanced / Premium) for an HPE or Dell server.

> **Status:** sample/PoC. `data/catalog.json` contains fictional part numbers and prices.
> Replace it with data from official QuickSpecs and your own price list before any real use.

## Design principle

**The LLM talks, the rule engine decides.** Claude asks the questions, handles ambiguity and
explains trade-offs. Part selection, compatibility checks and pricing come only from the
catalog and a deterministic engine, so results are auditable and repeatable.

```
User -> Claude (questions, language) -> tool: build_lom_options
                                          |-> sizing.py   (CPU, DIMM, drive, NIC, HBA, PSU)
                                          |-> validator   (sockets, DIMM slots, bays, PCIe, power)
                                          '-> catalog.json (parts + prices)
     <- Claude formats 3 LOM tables + trade-off notes
```

## The five base questions

1. Total cores and CPU frequency
2. Memory capacity
3. Raw drive capacity
4. Ethernet bandwidth
5. Storage-connectivity bandwidth

Follow-ups (vendor, form factor, drive type, RAID, FC vs iSCSI, licensing, warranty, power)
are asked by the agent only when they change the configuration.

## Tiers

| Tier | Logic |
|---|---|
| Economy | Cheapest valid config, no headroom, SAS SSD |
| Balanced | 20% headroom on cores and memory, SAS SSD |
| Premium | 50% headroom, highest CPU frequency, NVMe, extra network headroom |

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env && export ANTHROPIC_API_KEY=...

pytest                      # run tests
python -m sizewise.cli quote --cores 64 --ghz 2.4 --memory-gb 512 \
    --raw-tb 20 --eth-gbps 50 --san-gbps 64 --vendor HPE   # rule engine only
python -m sizewise.cli chat # interactive Claude agent
```

## Layout

```
sizewise/
  catalog.py   catalog loader/search
  sizing.py    selection + validation rules
  models.py    Requirements / Lom dataclasses
  agent.py     Claude tool-use loop + system prompt
  cli.py       `chat` and `quote` commands
data/catalog.json   sample parts (fictional)
tests/              pytest suite
```

## Roadmap

- [ ] Real catalog from QuickSpecs (PostgreSQL instead of JSON)
- [ ] More validation rules: riser/PCIe lanes, 2DPC speed derating, OS/hypervisor HCL, firmware
- [ ] RAID usable-capacity calculator and explicit RAID level input
- [ ] Price-list integration
- [ ] Excel/PDF export of the LOM
- [ ] Persian/English RTL web UI
