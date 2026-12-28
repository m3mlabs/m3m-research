# Quayside

This is the shared Python package for our warehouse consoles, handhelds and overnight depot worker. Run `python3 -m unittest` at the repository root. It needs Python 3.10 or later and no third-party libraries.

| Work | Entry point |
| --- | --- |
| Scan a delivery | `dock/receiving.py` |
| Recover a late manifest | `dock/reconcile.py` |
| Send to carriers | `dock/bundles.py` |
| Print pallet cards | `dock/labels.py` |
| Print shipping addresses | `dock/printfeed.py` |
| Check the wallboard | `dock/console.py` |

Field support puts incident notes and partner emails in `records/`. The sales team keeps trial results there too. A successful lab trial can precede a production release by several months. Check the site and the effective date.
