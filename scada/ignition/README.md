# SCADA in Ignition Perspective

Made for Ignition 8.3.11 or newer. It also fits the free Maker Edition: Perspective only, about 150 tags.

| File | Import it in |
|---|---|
| `HeightSorting.zip` | Gateway, **Platform > System > Projects > Import Project**, project name `HeightSorting` |
| `HeightSorting-tags.json` | Designer, Tag Browser, provider `default`, **Import Tags > Direct** |

Create these in the gateway first. The names must match.

| Name | Type | Settings |
|---|---|---|
| `PLC` | Device connection, Modbus TCP | Host 127.0.0.1, port 502, advanced: **Reverse Word Order on**, Zero-based Addressing off |
| `History` | Core Historian | Defaults |
| `Journal` | Alarm journal, Internal | Defaults |

Then open `http://localhost:8088/data/perspective/client/HeightSorting`.

If the Modbus offset is 0 instead of 32768, set the parameter `Offset` of the tag `Station1` to 0.

## Structure

- **Tags:** the UDT `HeightSortingStation` holds the raw PLC values, single signals, calculated
  values, key figures, commands and alarms. `Station1` is its only instance.
- **Views:** `Pages` are the screens, `Components` are reused on several of them.
- **Script library `station`:** commands, delivery log, production report and key figures.
- **Gateway timer `UpdateKpis`:** calculates the key figures from the history every 5 seconds.

## Source

`source/` holds the scripts that generated the two files. After you change something in the
Designer, export the project and the tags and replace the two files here. Do not run the
scripts again then, because they would undo your changes.

```
python source/build_tags.py HeightSorting-tags.json
python source/build_project.py build/HeightSorting HeightSorting.zip
```
