# Set up and run the station

You need TwinCAT 3.1 XAE and XAR, TF6250 Modbus TCP, the TcUnit library, Factory I/O
with the Modbus TCP/IP Client driver, and Python 3.9 or newer.

## 1. PLC

1. Open `plc/HeightSortingStation.sln`.
2. Build the solution. The first build creates the `.tmc` file.
3. Under **SYSTEM > License**, check that TF6250 is listed, and activate the 7-day trial
   licences if you have no others.
4. Activate the configuration, log in and start the PLC.

If the solution does not open, create a new TwinCAT project with a Standard PLC project.
Delete its `MAIN`, add the folders `DUTs`, `GVLs`, `POUs` and `Tests` with
**Add > Existing Item**, add the TcUnit library, and set the PlcTask to call `MAIN`
every 10 ms.

## 2. Unit tests

1. Set `cRunUnitTests` in `GVL_Param` to `TRUE`, build and activate.
2. Wait about 20 seconds. The Error List shows one line per failed check, then a summary.
3. Set it back to `FALSE`, build and activate.

## 3. Factory I/O

1. Open the scene *Sorting by Height (Advanced)*.
2. Open **File > Drivers**, choose **Modbus TCP/IP Client** and open the configuration:

   | Setting | Value |
   |---|---|
   | Host / Port | 127.0.0.1 / 502 |
   | Slave ID | 1 |
   | Read Digital | Inputs |
   | Read Register | Input Registers |
   | Digital Inputs | Offset 32768, Count 17 |
   | Digital Outputs | Offset 32768, Count 13 |
   | Register Outputs | Offset 32768, Count 1 |

   32768 (hex 8000) is where TF6250 places the `GVL.mb_...` variables by default.
3. Compare the tags in the driver window with [the I/O map](io-map.md). The scene
   already has them in this order.
4. Connect. Switch the scene to Run, turn the selector to **Auto** and release the
   emergency stop.
5. Press **Reset**, then **Start**.

**If the driver connects but no signal changes**, the offset is the usual cause. If your
Factory I/O version does not accept 32768, open the TF6250 configurator
(`TcModbusSrvCfg`), export the configuration, and change the start and end addresses of
the four entries with `GVL.mb_...` from 32768 and 33023 to 0 and 255. Remove other
entries that use the same addresses. Import it again, use offset 0 in Factory I/O, and set
`address_offset` in `scada/config.json` to 0.

## 4. HMI

1. Log in to the PLC and start it.
2. In the Solution Explorer, open **VISUs > HMI** with a double-click. The screen is live
   while you are logged in.
3. Click **Reset alarm**, then **Start**.

The screen runs inside TwinCAT and needs no extra licence. To show it full screen on the
controller, add a TargetVisualization object (licence TF1800).

If the build reports a missing `Visu...` library, right-click **References**, choose
**Set to Effective Version**, and build again.

## 5. SCADA

### Ignition

Follow [scada/ignition/README.md](../scada/ignition/README.md).

### Small web SCADA

It runs without Ignition and needs only Python.

```
cd scada
python server.py
```

Open <http://127.0.0.1:8080>. The history is stored in `scada/history.db`.

## 6. Tuning

The time limits in `ST_Timeouts` are calculated from the Factory I/O data sheet, not
measured. If an alarm comes although everything moves normally, increase its time.

## After an alarm

| Situation | What to do |
|---|---|
| Cause removed, packages untouched | Reset, Start. The station continues where it was. |
| Packages were removed by hand, or the scene was reset | Empty the whole line, then Clear tracking, Reset, Start. |

## Working with Git

```
git switch -c feature/my-change
git add -p
git commit
git switch main
git merge feature/my-change
```

Close the solution in TcXaeShell before switching branches. TwinCAT files are XML, so
avoid changing the same block on two branches.
