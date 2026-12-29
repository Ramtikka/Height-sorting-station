# I/O and register map

The addresses are indexes into the `GVL.mb_...` arrays. The Modbus address is the index
plus the offset 32768.

## Factory I/O sensors: `mb_Output_Coils`

| Index | Tag in the scene | Meaning when TRUE |
|---|---|---|
| 0 | At entry | Package at the start of the entry conveyor |
| 1 | Low box | Lower beam of the light curtain covered |
| 2 | High box | Upper beam of the light curtain covered |
| 3 | At turntable entry | Package waits in front of the turntable |
| 4 | At load position | Turntable at 0 degrees |
| 5 | At unload position | Turntable at 90 degrees |
| 6 | At front | Package completely on the turntable |
| 7 | At right entry | Package at the start of the right lane |
| 8 | At left entry | Package at the start of the left lane |
| 9 | At right exit | Package at the end of the right lane |
| 10 | At left exit | Package at the end of the left lane |
| 11 | Start | Pressed |
| 12 | Reset | Pressed |
| 13 | Stop | **Not** pressed (normally closed) |
| 14 | Emergency stop | **Not** pressed (normally closed) |
| 15 | Auto | Selector in Auto |
| 16 | FACTORY I/O (Running) | Scene is running |

## Factory I/O actuators: `mb_Input_Coils`

| Index | Tag in the scene |
|---|---|
| 0 | Feeder conveyor |
| 1 | Entry conveyor |
| 2 | Load |
| 3 | Unload |
| 4 | Turn |
| 5 | Left conveyor |
| 6 | Right conveyor |
| 7 | Green indicator |
| 8 | Yellow indicator |
| 9 | Red indicator |
| 10 | Start light |
| 11 | Reset light |
| 12 | Stop light |

`mb_Input_Registers[0]` drives the scene's **Counter** display.

## SCADA commands: `mb_Output_Coils`

The SCADA writes TRUE, the PLC sets the coil back to FALSE.

| Index | Command |
|---|---|
| 100 | Start |
| 101 | Stop |
| 102 | Reset alarms |
| 103 | Clear tracking (only while stopped) |

## SCADA values: `mb_Input_Registers`

32-bit values use two registers, low word first.

| Index | Value |
|---|---|
| 10 | Heartbeat, +1 per PLC cycle |
| 11 | Station state: 0 Stopped, 1 Ready, 2 Running, 3 Alarm |
| 12 | Alarm word, alarm n = bit n-1 (see `E_Alarm`) |
| 13 | Number of the first alarm |
| 14 | Turntable step (see `E_SorterState`) |
| 15 | Height of the package on the turntable: 0 none, 1 low, 2 high |
| 16, 17 | Packages measured |
| 18, 19 | High packages delivered |
| 20, 21 | Low packages delivered |
| 22, 23 | Packages discarded |
| 24 | Records in the transit buffer |
| 25, 26 | Records on the right lane, on the left lane |
| 27 | Highest fill level of the transit buffer |
| 28 | Sensor coils 0 to 15 as bits |
| 29 | Bit 0: scene is running |
| 30 | Actuators 0 to 12 as bits |
| 31, 32 | Number of the package on the turntable |
| 33 | Size of the transit buffer |
| 40 to 71 | Transit buffer, oldest first, 2 registers each: package number, height |
| 80 to 111 | Delivery log, 4 registers each: sequence, package, height, cycle time in 0.1 s |
| 112, 113 | Deliveries in total |
