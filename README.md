# Height sorting station

A station that sorts packages by height, from the PLC program to the SCADA. It is
programmed in TwinCAT 3 and runs in the Factory I/O scene *Sorting by Height (Advanced)*.

High packages leave to the right, low packages to the left. The height is measured at a
light curtain, but it is needed later, at the turntable, with several packages waiting
in between. A ring buffer therefore carries one record per package, so that none is lost
or mixed up, even when the station is stopped in the middle of a move.

![SCADA overview](docs/images/ignition-overview.png)

*Ignition SCADA, connected to a simulated station.*

| Part | Technology |
|---|---|
| Plant | Factory I/O, Modbus TCP/IP Client driver |
| PLC | TwinCAT 3.1 (4024), Structured Text, TF6250 Modbus TCP server |
| HMI | TwinCAT PLC visualization |
| Tests | TcUnit 1.3.1, 33 test cases |
| SCADA | Ignition 8.3 Perspective: UDT, alarms, historian, production report |
| Electrical design | EPLAN Electric P8: schematics and bill of materials for a proposed hardware design |

```mermaid
flowchart LR
    F["Factory I/O<br/>simulated plant"] <-->|Modbus TCP| M["TF6250<br/>Modbus server"]
    M <--> P["PLC program<br/>TwinCAT 3"]
    P <--> H["Operator HMI<br/>TwinCAT visualization"]
    M <-->|Modbus TCP| I["Ignition gateway"]
    I <--> B["SCADA screens<br/>in the browser"]
```

## How packages are tracked

```mermaid
flowchart LR
    A["Light curtain<br/>measures height"] --> T["Transit buffer<br/>ring, 16 records"]
    T --> S["Turntable"]
    S -->|high| R["Right lane buffer"]
    S -->|low| L["Left lane buffer"]
    R --> D["Delivery log"]
    L --> D
```

- **A full buffer never overwrites.** It rejects the new record and raises an alarm.
  The feeder already stops at 12 records, so this should not happen.
- **A record is removed only after the package has moved on.** The turntable reads the
  oldest record with `Peek()`. `Dequeue()` follows when the package is on its lane.
- **Measuring never pauses.** A package that coasts through the light curtain during a
  stop is still recorded.
- **Records and packages are compared.** A package without a record, or a record
  without a package, stops the station with an alarm.
- **The balance is visible.** Measured = delivered + in the station + discarded.

## PLC structure

| Block | Task |
|---|---|
| `FB_SortingStation` | Connects the blocks below, knows no Modbus addresses |
| `FB_PackageRingBuffer` | First-in first-out buffer for package records |
| `FB_HeightGate` | High or low, decided when the package leaves the light curtain |
| `FB_TurntableSorter` | Load, turn, discharge, return, with a time limit per step |
| `FB_ExitLane` | One exit conveyor with its own ring buffer |
| `FB_AlarmHandler` | Latches 12 alarms and remembers the first one |
| `FB_DeliveryLog` | Last deliveries for the SCADA |
| `PRG_MapInputs`, `PRG_MapOutputs`, `PRG_MapScada` | The only places with Modbus addresses |
| `PRG_MapHmi` | Texts and lamps for the HMI |

The logic only sees named signals. That is why the tests can run it against a simulated
plant, and why real I/O terminals would change the mapping but not the logic.

## Tests

The 33 TcUnit test cases cover each block and the whole station. Two of them send 24
mixed packages through `FB_PlantSim`, a model of the scene. One of these presses Stop or
the emergency stop again and again, and checks that every package still reaches the
correct lane.

To run them, set `cRunUnitTests` in `GVL_Param` to `TRUE`, activate the configuration and
start the PLC. The results appear in the Error List. Set it back to `FALSE` for normal
operation.

## HMI and SCADA

The operator screen `VISUs/HMI` is part of the PLC project. It shows the state, the first
alarm, the package counters, the conveyors and the next packages in the ring buffer.

The Ignition project has six screens: Overview, Tracking, Trends, Production, Alarms and
Diagnostics. See [scada/ignition](scada/ignition/README.md) for the import.

| | |
|---|---|
| ![Tracking](docs/images/ignition-tracking.png) | ![Production](docs/images/ignition-production.png) |
| ![Alarms](docs/images/ignition-alarms.png) | ![Trends](docs/images/ignition-trends.png) |

The folder `scada` also holds a small web SCADA that needs only Python.

## Electrical design

A training project in EPLAN Electric P8 (Education 2027) shows how a real version of this
station could be wired. The hardware is a proposed design. No machine has been built from it.

- [Schematics as PDF](electrical/Height_Sorting_Station.pdf): 13 pages, 10 of them schematics
- [Bill of materials](electrical/Height_Sorting_Station_BOM.xlsx): 21 different parts

| Safety relay with emergency stop | Turntable motor, both directions |
|---|---|
| ![Safety relay](electrical/images/page06-safety-relay.png) | ![Turntable rollers](electrical/images/page09-turntable-rollers.png) |

The schematics cover the 400 V supply, 24 V distribution, safety relay and contactors,
five conveyor and turntable motors, the turntable valve, and 8 PLC inputs and 8 outputs.
Still missing are the other inputs and outputs, a PLC overview, cables and the cabinet
layout. The symbols follow NFPA, and the watermark comes from the Education version.

## Getting started

- [Set up and run the station](docs/setup.md)
- [I/O and register map](docs/io-map.md)

## Status and limits

| Part | Status |
|---|---|
| PLC program | Runs with the Factory I/O scene |
| Unit tests | All 33 pass in a Structured Text interpreter outside TwinCAT. The TcUnit run in TwinCAT is not recorded here yet. |
| Ignition SCADA | Tested on Ignition 8.3.11 with a simulated station, not yet with the TwinCAT PLC |
| Electrical design | Schematics and bill of materials for a proposed design, not complete and not built |

- The emergency stop is a normal signal in a simulation. A real machine needs a
  safety-rated circuit.
- The records are kept in RAM. After a PLC restart, empty the line before starting.
- Modbus keeps the last values if Factory I/O loses its connection while running. The
  station then stops through its time limits.
- The SCADA has no login yet. Anyone who can open the page can send commands.

## Tools

Claude Code was used as an AI assistant for code, tests, schematics and documentation.
