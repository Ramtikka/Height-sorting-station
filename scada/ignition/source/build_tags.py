"""Generates the Ignition 8.3 tag import file of the height sorting station.

usage: build_tags.py OUTPUT.json

The file holds one UDT (HeightSortingStation) and one instance of it (Station1).
Everything that differs between two machines is a UDT parameter.
"""
import json, sys

HISTORY = 'History'                 # name of the Core Historian in the gateway

def tag(name, dtype, doc='', **kw):
    t = {'name': name, 'tagType': 'AtomicTag', 'dataType': dtype}
    if doc: t['documentation'] = doc
    t.update(kw)
    return t

def folder(name, tags): return {'name': name, 'tagType': 'Folder', 'tags': tags}

def bound(text): return {'bindType': 'parameter', 'binding': text}

def opc(name, area, index, dtype, doc='', **kw):
    """A tag that is read from the PLC. Modbus register = Offset + index + 1."""
    return tag(name, dtype, doc, valueSource='opc', opcServer='Ignition OPC UA Server',
               opcItemPath=bound(f'ns=1;s=[{{Device}}]{area}{{Offset+{index + 1}}}'), **kw)

def expr(name, dtype, expression, doc='', **kw):
    return tag(name, dtype, doc, valueSource='expr', expression=expression, **kw)

def memory(name, dtype, value, doc='', **kw):
    return tag(name, dtype, doc, valueSource='memory', value=value, **kw)

def history(style='Discrete'):
    """Store on change, and at least one sample per minute."""
    return {'historyEnabled': True, 'historyProvider': HISTORY, 'historicalDeadbandStyle': style,
            'sampleMode': 'OnChange', 'historyMaxAge': 1, 'historyMaxAgeUnits': 'MIN'}

# ------------------------------------------------------------------ raw values from the PLC
u16, u32, bit = 'Int4', 'Int8', 'Boolean'
plc = [
    opc('Heartbeat', 'IRUS', 10, u16, 'Counts up in every PLC cycle'),
    opc('State', 'IRUS', 11, u16, '0 stopped, 1 ready, 2 running, 3 alarm', **history()),
    opc('AlarmWord', 'IRUS', 12, u16, 'Alarm n is bit n-1'),
    opc('FirstAlarm', 'IRUS', 13, u16, 'Number of the alarm that came first'),
    opc('SorterStep', 'IRUS', 14, u16, '0 idle, 10 loading, 20 turning, 25 waiting for lane, 30 discharging, 40 returning'),
    opc('ActiveHeight', 'IRUS', 15, u16, 'Package on the turntable: 0 none, 1 low, 2 high'),
    opc('Measured', 'IRUI', 16, u32, 'Packages measured', **history()),
    opc('DeliveredHigh', 'IRUI', 18, u32, 'High packages delivered', **history()),
    opc('DeliveredLow', 'IRUI', 20, u32, 'Low packages delivered', **history()),
    opc('Discarded', 'IRUI', 22, u32, 'Packages removed by Clear tracking', **history()),
    opc('InTransit', 'IRUS', 24, u16, 'Records in the ring buffer', **history()),
    opc('RightCount', 'IRUS', 25, u16, 'Records on the right lane'),
    opc('LeftCount', 'IRUS', 26, u16, 'Records on the left lane'),
    opc('HighWater', 'IRUS', 27, u16, 'Highest fill level of the ring buffer'),
    opc('SensorWord', 'IRUS', 28, u16, 'Scene sensors 0 to 15 as bits'),
    opc('SceneWord', 'IRUS', 29, u16, 'Bit 0: the scene is running'),
    opc('ActuatorWord', 'IRUS', 30, u16, 'Scene actuators 0 to 12 as bits'),
    opc('ActiveId', 'IRUI', 31, u32, 'Number of the package on the turntable'),
    opc('BufferSize', 'IRUS', 33, u16, 'Size of the ring buffer'),
]
buffer = [folder(f'{i:02}', [opc('Id', 'IRUS', 40 + 2 * i, u16, 'Low 16 bits of the package number'),
                             opc('Height', 'IRUS', 41 + 2 * i, u16, '1 low, 2 high')]) for i in range(16)]
log = [folder(str(i), [opc(n, 'IRUS', 80 + 4 * i + k, u16, d) for k, (n, d) in enumerate(
    (('Seq', 'Delivery number'), ('Id', 'Package number'), ('Height', '1 low, 2 high'), ('Cycle', 'Cycle time in 0.1 s')))])
    for i in range(8)]

commands = [opc(n, 'C', i, bit, d + ' Write true, the PLC sets it back to false.') for n, i, d in (
    ('Start', 100, 'Starts the station.'), ('Stop', 101, 'Stops the station.'),
    ('Reset', 102, 'Resets the alarms.'), ('ClearTracking', 103, 'Clears the ring buffer, only while stopped.'))]

# ------------------------------------------------------------------ single signals
SENSORS = ['AtEntry', 'LowBox', 'HighBox', 'AtTurntableEntry', 'AtLoadPosition', 'AtUnloadPosition', 'AtFront', 'AtRightEntry',
           'AtLeftEntry', 'AtRightExit', 'AtLeftExit', 'StartButton', 'ResetButton', 'StopNotPressed', 'EStopNotPressed', 'Auto']
ACTUATORS = ['FeederConveyor', 'EntryConveyor', 'Load', 'Unload', 'Turn', 'LeftConveyor', 'RightConveyor', 'GreenIndicator',
             'YellowIndicator', 'RedIndicator', 'StartLight', 'ResetLight', 'StopLight']
def bits(names, word): return [expr(n, bit, f'getBit({{[.]../PLC/{word}}}, {i})') for i, n in enumerate(names)]

ALARMS = [
    ('EmergencyStop', 'Emergency stop pressed', 'Release it, then Reset', 'Critical'),
    ('LoadTimeout', 'Package did not reach the front of the turntable', 'Check the turntable, then Reset', 'High'),
    ('TurnTimeout', 'Turntable did not reach the unload position', 'Check for a blocked package, then Reset', 'High'),
    ('UnloadTimeout', 'Package did not leave the turntable', 'Check the lane entry, then Reset', 'High'),
    ('ReturnTimeout', 'Turntable did not return to the load position', 'Check for a blocked package, then Reset', 'High'),
    ('BufferFull', 'Ring buffer full, package not tracked', 'Empty the line, Clear tracking, Reset', 'High'),
    ('NotMeasured', 'Package at the turntable was never measured', 'Empty the line, Clear tracking, Reset', 'High'),
    ('PackageLost', 'Measured package did not arrive at the turntable', 'Empty the line, Clear tracking, Reset', 'High'),
    ('RightLaneJam', 'Right lane jammed', 'Clear the lane, then Reset', 'High'),
    ('LeftLaneJam', 'Left lane jammed', 'Clear the lane, then Reset', 'High'),
    ('UnexpectedPackage', 'Package left a lane that should be empty', 'Empty the line, Clear tracking, Reset', 'High'),
    ('SceneStopped', 'Factory I/O scene is not running', 'Put the scene in Run, then Reset', 'Medium')]

# ------------------------------------------------------------------ calculated values
ALARM_CASE = ', '.join(f"{i}, '{a[1]}'" for i, a in enumerate(ALARMS, 1))
status = [
    expr('Online', bit, 'if(isGood({[.]../PLC/Heartbeat}) && isGood({[.]../PLC/State}),\n'
         '   secondsBetween({[.]../PLC/Heartbeat.Timestamp}, now(1000)) < 5,\n   false)',
         'False when the PLC heartbeat has not changed for 5 seconds', **history()),
    expr('StateText', 'String', "if({[.]Online},\n   case({[.]../PLC/State}, 0, 'Stopped', 1, 'Ready', 2, 'Running', 3, 'Alarm', '?'),\n   'No connection')"),
    expr('AlarmText', 'String', f"if(!{{[.]Online}}, 'No live data from the PLC',\n   if({{[.]../PLC/State}} = 3, case({{[.]../PLC/FirstAlarm}}, {ALARM_CASE}, 'Alarm'), 'No active alarm'))", 'The alarm that came first'),
    expr('StepText', 'String', "case({[.]../PLC/SorterStep}, 0, 'Idle', 10, 'Loading', 20, 'Turning', 25, 'Waiting for lane', 30, 'Discharging', 40, 'Returning', '?')"),
    expr('OnTable', 'String', "case({[.]../PLC/ActiveHeight}, 1, '#' + {[.]../PLC/ActiveId} + ' low', 2, '#' + {[.]../PLC/ActiveId} + ' high', 'Empty')"),
    expr('SceneRunning', bit, 'getBit({[.]../PLC/SceneWord}, 0)'),
    expr('Delivered', u32, '{[.]../PLC/DeliveredHigh} + {[.]../PLC/DeliveredLow}', 'All delivered packages'),
    expr('InProcess', u16, '{[.]../PLC/InTransit} + {[.]../PLC/RightCount} + {[.]../PLC/LeftCount}', 'Packages between the light curtain and the lane exits'),
    expr('BalanceDiff', u32, '{[.]../PLC/Measured} - {[.]Delivered} - {[.]../PLC/Discarded} - {[.]InProcess}', 'Must be 0: every measured package is somewhere'),
]
kpi = [
    memory('Throughput', 'Float8', 0.0, 'Packages per minute over the last 5 minutes. Written by the gateway timer script.', **history('Analog')),
    memory('RunningShare', 'Float8', 0.0, 'Running time in percent of the last hour. Written by the gateway timer script.', **history('Analog')),
    memory('AverageCycle', 'Float8', 0.0, 'Average cycle time of the last 8 deliveries in s. Written by the gateway timer script.', **history('Analog')),
]

# ------------------------------------------------------------------ alarms
def alarm(name, text, action, priority, **kw):
    return {'name': name, 'mode': 'Equality', 'setpointA': 1.0, 'priority': priority, 'displayPath': text, 'label': text, 'notes': action,
            'ackMode': 'Manual', **kw}
alarms = [expr(n, bit, f'getBit({{[.]../PLC/AlarmWord}}, {i})', f'{t}. {a}.', alarms=[alarm(n, t, a, p)]) for i, (n, t, a, p) in enumerate(ALARMS)]
alarms.append(expr('ConnectionLost', bit, '!{[.]../Status/Online}', 'No live data from the PLC',
                   alarms=[alarm('ConnectionLost', 'PLC connection lost', 'Check that TwinCAT is in Run mode', 'Critical', timeOnDelaySeconds=5.0)]))
alarms.append(expr('BufferHigh', bit, '{[.]../PLC/InTransit} >= {BufferWarning}', 'Ring buffer filling up',
                   alarms=[alarm('BufferHigh', 'Ring buffer filling up', 'Check why the turntable is slow', 'Low', timeOnDelaySeconds=5.0)]))

udt = {'name': 'HeightSortingStation', 'tagType': 'UdtType',
       'documentation': 'Sorting by Height (Advanced): TwinCAT PLC, read over Modbus TCP',
       'parameters': {'Device': {'dataType': 'String', 'value': 'PLC'}, 'Offset': {'dataType': 'Integer', 'value': 32768},
                      'BufferWarning': {'dataType': 'Integer', 'value': 10}},
       'tags': [folder('PLC', plc + [folder('Buffer', buffer), folder('Log', log)]), folder('Commands', commands),
                folder('Sensors', bits(SENSORS, 'SensorWord')), folder('Actuators', bits(ACTUATORS, 'ActuatorWord')),
                folder('Status', status), folder('KPI', kpi), folder('Alarms', alarms)]}
instance = {'name': 'Station1', 'tagType': 'UdtInstance', 'typeId': 'HeightSortingStation'}

json.dump({'tags': [folder('_types_', [udt]), instance]}, open(sys.argv[1], 'w'), indent=1)
