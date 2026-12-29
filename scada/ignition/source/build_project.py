"""Generates the Perspective project of the height sorting station as an Ignition 8.3 project folder and zip.

usage: build_project.py OUTPUT_FOLDER OUTPUT.zip
"""
import json, os, shutil, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT, ZIP = sys.argv[1], sys.argv[2]
P = 'com.inductiveautomation.perspective'

BG, PANEL, EDGE, TXT, DIM = '#141a22', '#1d2631', '#33404f', '#e8edf2', '#9fb0c0'
GREEN, AMBER, RED, OFF = '#2fbf71', '#e8b33a', '#e5484d', '#465463'
HIGH, LOW, SENSOR = '#3987e5', '#d55181', '#5ad1e6'

shutil.rmtree(OUT, ignore_errors=True)
def write(path, text):
    path = os.path.join(OUT, path); os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w', newline='\n').write(text)
def resource(folder, files, scope='G', **attributes):
    for name, content in files.items():
        write(f'{folder}/{name}', content if isinstance(content, str) else json.dumps(content, indent=2, ensure_ascii=False))
    write(f'{folder}/resource.json', json.dumps({'scope': scope, 'version': 1, 'restricted': False, 'overridable': True,
                                                 'files': list(files), 'attributes': attributes}, indent=2))

# ------------------------------------------------------------------ building blocks
def comp(kind, name, props=None, pos=None, bind=None, children=None, events=None, tooltip=None, cls=None, custom=None):
    c = {'type': 'ia.' + kind, 'version': 0, 'meta': {'name': name}, 'props': props or {}}
    if cls: c['props'].setdefault('style', {})['classes'] = cls
    if pos: c['position'] = pos
    if tooltip: c['meta']['tooltip'] = {'enabled': True, 'text': tooltip}
    if bind: c['propConfig'] = {k: {'binding': v} for k, v in bind.items()}
    if children is not None: c['children'] = children
    if events: c['events'] = events
    if custom: c['custom'] = custom
    return c
def flex(name, children, direction='column', pos=None, cls=None, style=None, bind=None, **props):
    p = {'direction': direction, **props}
    style = {**({'gap': '12px'} if cls == 'Page' else {'gap': '8px'} if cls == 'Panel' else {}), **(style or {})}
    if style: p['style'] = style
    return comp('container.flex', name, p, pos, bind, children, cls=cls)
def label(name, text='', cls='Text', pos=None, bind=None, style=None, **kw):
    p = {'text': text}
    if style: p['style'] = dict(style)
    return comp('display.label', name, p, pos, bind, cls=cls, **kw)
def embed(name, path, params=None, pos=None, bind=None, style=None):
    return comp('display.view', name, {'path': path, 'params': params or {}, **({'style': style} if style else {})}, pos, bind)
def repeat(name, path, instances, pos=None, style=None, **props):
    return comp('display.flex-repeater', name, {'path': path, 'instances': [{'instanceStyle': {'classes': ''}, 'instancePosition': {}, **i} for i in instances],
                'useDefaultViewWidth': False, 'useDefaultViewHeight': False, **props, **({'style': style} if style else {})}, pos)
def panel(name, title, children, pos=None, direction='column', bind=None):
    return flex(name, [label('Title', title, 'PanelTitle', {'shrink': 0})] + children, pos=pos, cls='Panel', bind=bind) if direction == 'column' else \
           flex(name, [label('Title', title, 'PanelTitle', {'shrink': 0}), flex('Content', children, 'row', {'grow': 1, 'basis': '0px'}, style={'gap': '12px'})], pos=pos, cls='Panel')

def tag(path, *transforms, **refs):
    """Indirect tag binding below the station that is selected in the session."""
    b = {'type': 'tag', 'config': {'fallbackDelay': 2.5, 'mode': 'indirect', 'tagPath': '{station}/' + path,
                                   'references': {'station': '{session.custom.station}', **refs}}}
    if transforms: b['transforms'] = list(transforms)
    return b
def value(path): return "tag({session.custom.station} + '/%s')" % path
def expr(text, *transforms):
    b = {'type': 'expr', 'config': {'expression': text}}
    if transforms: b['transforms'] = list(transforms)
    return b
def script(code): return {'type': 'script', 'code': '\n'.join('\t' + l for l in code.strip('\n').split('\n'))}
def text(expression): return {'type': 'expression', 'expression': expression}
def mapping(pairs, fallback, output='color'):
    return {'type': 'map', 'inputType': 'scalar', 'outputType': output, 'fallback': fallback,
            'mappings': [{'input': k, 'output': v} for k, v in pairs.items()]}
def on_click(code, scope='G'):
    return {'component': {'onActionPerformed': {'config': {'script': '\n'.join('\t' + l for l in code.strip('\n').split('\n'))}, 'scope': scope, 'type': 'script'}}}
STATE_COLOR = mapping({0: OFF, 1: HIGH, 2: GREEN, 3: RED}, OFF)

def view(path, root, params=None, size=None, custom=None, custom_bind=None):
    cfg = {f'params.{k}': {'paramDirection': 'input', 'persistent': True} for k in (params or {})}
    for k, v in (custom_bind or {}).items(): cfg[f'custom.{k}'] = {'binding': v, 'persistent': True}
    root['meta']['name'] = 'root'; root.pop('position', None)
    resource(f'{P}/views/{path}', {'view.json': {'custom': custom or {}, 'params': params or {}, 'propConfig': cfg,
             'props': {'defaultSize': dict(zip(('width', 'height'), size))} if size else {}, 'root': root}})

# ------------------------------------------------------------------ project, scripts, session, styles
write('project.json', json.dumps({'title': 'Height Sorting Station', 'description': 'SCADA for the TwinCAT 3 and Factory I/O height sorting station',
                                  'parent': '', 'enabled': True, 'inheritable': False}, indent=2))
resource('ignition/script-python/station', {'code.py': open(f'{HERE}/station.py').read()}, 'A', hintScope=2)
resource('ignition/timer/UpdateKpis', {'handleTimerEvent.py': 'def handleTimerEvent():\n\tstation.updateKpis()\n'},
         enabled=True, delay=5000, fixedDelay=True, sharedThread=True)
resource(f'{P}/session-props', {'props.json': {'custom': {'station': '[default]Station1', 'lastCommand': ''}, 'props': {'theme': 'dark'}}})

def style(name, **css): resource(f'{P}/style-classes/{name}', {'style.json': {'base': {'style': css}}})
style('Page', backgroundColor=BG, padding='14px')
style('Panel', backgroundColor=PANEL, borderColor=EDGE, borderStyle='solid', borderWidth='1px', borderRadius='8px', padding='12px 14px')
style('PanelTitle', color=DIM, fontSize='13px', fontWeight='600')
style('Text', color=TXT, fontSize='14px')
style('Small', color=DIM, fontSize='12px')
style('Value', color=TXT, fontSize='28px', fontWeight='600')
style('Centered', color=TXT, fontSize='13px', textAlign='center', justifyContent='center')
style('Badge', color='#ffffff', fontSize='15px', fontWeight='600', textAlign='center', borderRadius='6px', padding='6px 16px')
style('Machine', borderColor='#0c1116', borderStyle='solid', borderWidth='1px', borderRadius='6px', color='#ffffff', fontSize='13px')
style('NavItem', color=TXT, fontSize='15px', borderRadius='6px', padding='10px 12px', cursor='pointer')
style('Command', fontSize='15px', fontWeight='600', borderRadius='6px')

# The dark theme of Perspective draws tables and inputs in grey. These variables give them the colours of the screens.
resource(f'{P}/stylesheet', {'stylesheet.css': f""":root {{
  --neutral-10: {BG};
  --neutral-20: {PANEL};
  --neutral-30: #26313d;
  --containerRoot: {BG};
  --container: {PANEL};
  --containerNested: #26313d;
  --input: {BG};
  --border: {EDGE};
  --containerBorder: 1px solid {EDGE};
}}
"""})

NAV = [('/', 'Overview', 'home', 'Pages/Overview'), ('/tracking', 'Tracking', 'track_changes', 'Pages/Tracking'), ('/trends', 'Trends', 'show_chart', 'Pages/Trends'),
       ('/production', 'Production', 'assessment', 'Pages/Production'), ('/alarms', 'Alarms', 'notifications', 'Pages/Alarms'),
       ('/diagnostics', 'Diagnostics', 'build', 'Pages/Diagnostics')]
def dock(view_path, size, ident): return [{'anchor': 'fixed', 'autoBreakpoint': 600, 'content': 'push', 'handle': 'hide', 'iconUrl': '', 'id': ident,
                                           'modal': False, 'resizable': False, 'show': 'visible', 'size': size, 'viewParams': {}, 'viewPath': view_path}]
resource(f'{P}/page-config', {'config.json': {
    'pages': {u: {'title': f'{t} - Height sorting', 'viewPath': v} for u, t, _, v in NAV},
    'sharedDocks': {'cornerPriority': 'top-bottom', 'top': dock('Docks/Header', 60, 'header'), 'left': dock('Docks/Navigation', 176, 'nav')}}})

# ------------------------------------------------------------------ docks
view('Docks/Header', flex('root', [
    label('Name', 'Height sorting station', 'Text', {'basis': '220px', 'shrink': 0}, style={'fontSize': '18px', 'fontWeight': '600'}),
    label('State', '', 'Badge', {'basis': '150px', 'shrink': 0}, {'props.text': tag('Status/StateText'),
          'props.style.backgroundColor': expr('if({view.custom.online}, {view.custom.state}, -1)', STATE_COLOR)}),
    label('Alarm', '', 'Text', {'grow': 1, 'basis': '200px'}, {'props.text': tag('Status/AlarmText'),
          'props.style.color': expr("if({view.custom.online} && {view.custom.state} != 3, '%s', '#ff8f92')" % DIM)}),
    label('Clock', '', 'Small', {'basis': '150px', 'shrink': 0}, {'props.text': expr("dateFormat(now(1000), 'dd.MM.yyyy HH:mm:ss')")}, {'textAlign': 'right'}),
    ], 'row', style={'backgroundColor': PANEL, 'padding': '0px 16px', 'gap': '18px'}, alignItems='center'), size=(1200, 60),
    custom={'state': 0, 'online': False}, custom_bind={'state': tag('PLC/State'), 'online': tag('Status/Online')})

view('Components/NavItem', comp('container.flex', 'root', {'alignItems': 'center', 'style': {'classes': 'NavItem', 'gap': '10px'}},
    bind={'props.style.backgroundColor': expr("if({page.props.path} = {view.params.target}, '%s', 'transparent')" % EDGE)}, children=[
    comp('display.icon', 'Icon', {'color': DIM}, {'basis': '20px', 'shrink': 0}, {'props.path': expr("'material/' + {view.params.icon}")}),
    label('Text', '', 'Text', {'grow': 1}, {'props.text': expr('{view.params.title}')})],
    events={'dom': {'onClick': {'config': {'script': "\tsystem.perspective.navigate(page=self.view.params.target)"}, 'scope': 'G', 'type': 'script'}}}),
    {'target': '/', 'title': 'Overview', 'icon': 'home'}, (160, 42))
view('Docks/Navigation', flex('root', [repeat('Items', 'Components/NavItem', [{'target': u, 'title': t, 'icon': i, 'instancePosition': {'basis': '42px', 'grow': 0, 'shrink': 0}} for u, t, i, _ in NAV],
     {'grow': 1}, {'gap': '4px'}, direction='column')], style={'backgroundColor': PANEL, 'padding': '10px 8px'}), size=(176, 700))

# ------------------------------------------------------------------ reusable components
view('Components/KpiCard', flex('root', [
    label('Title', '', 'PanelTitle', {'shrink': 0}, {'props.text': expr('{view.params.title}')}),
    flex('Row', [label('Value', '-', 'Value', {'shrink': 0}, {'props.text': expr("if(isGood({view.custom.value}), numberFormat({view.custom.value}, {view.params.format}), '-')")}),
                 label('Unit', '', 'Small', {'shrink': 0}, {'props.text': expr('{view.params.unit}')}, {'paddingBottom': '5px'})],
         'row', {'grow': 1}, style={'gap': '6px'}, alignItems='flex-end')], cls='Panel'),
    {'title': 'Title', 'tag': 'Status/Delivered', 'format': '#,##0', 'unit': ''}, (220, 92), {'value': 0}, {'value': tag('{tag}', tag='{view.params.tag}')})

view('Components/Conveyor', flex('root', [
    label('Name', '', 'Centered', None, {'props.text': expr('{view.params.title}')}, {'color': '#ffffff', 'fontWeight': '600'}),
    label('Run', '', 'Centered', None, {'props.text': expr("if({view.custom.run}, 'running', 'stopped')")}, {'color': '#ffffff', 'fontSize': '11px'})],
    justify='center', cls='Machine', bind={'props.style.backgroundColor': expr("if({view.custom.run}, '#1f8a50', '%s')" % OFF)}),
    {'title': 'Conveyor', 'tag': 'Actuators/EntryConveyor'}, (150, 60), {'run': False}, {'run': tag('{tag}', tag='{view.params.tag}')})

view('Components/Sensor', flex('root', [
    label('Dot', '', 'Text', {'basis': '14px', 'shrink': 0}, {'props.style.backgroundColor': expr("if({view.custom.on}, '%s', '%s')" % (SENSOR, BG))},
          {'height': '14px', 'borderRadius': '7px', 'borderStyle': 'solid', 'borderWidth': '2px', 'borderColor': SENSOR}),
    label('Name', '', 'Small', {'grow': 1}, {'props.text': expr('{view.params.title}')})], 'row', style={'gap': '6px'}, alignItems='center'),
    {'title': 'Sensor', 'tag': 'Sensors/AtEntry'}, (130, 22), {'on': False}, {'on': tag('{tag}', tag='{view.params.tag}')})

view('Components/Lamp', flex('root', [
    label('Dot', '', 'Text', {'basis': '16px', 'shrink': 0}, {'props.style.backgroundColor': expr("if({view.custom.on} != {view.params.invert}, {view.params.color}, '%s')" % BG),
          'props.style.borderColor': expr('{view.params.color}')}, {'height': '16px', 'borderRadius': '8px', 'borderStyle': 'solid', 'borderWidth': '2px'}),
    label('Name', '', 'Text', {'grow': 1}, {'props.text': expr('if({view.custom.on} != {view.params.invert}, {view.params.onText}, {view.params.offText})')}, {'fontSize': '13px'})],
    'row', style={'gap': '8px'}, alignItems='center'),
    {'tag': 'Sensors/Auto', 'color': GREEN, 'onText': 'On', 'offText': 'Off', 'invert': False}, (190, 24), {'on': False}, {'on': tag('{tag}', tag='{view.params.tag}')})

view('Components/BufferSlot', flex('root', [
    label('Index', '', 'Small', {'shrink': 0}, {'props.text': expr("toStr({view.params.index} + 1)")}, {'textAlign': 'center', 'justifyContent': 'center', 'fontSize': '10px'}),
    label('Package', '', 'Centered', {'grow': 1}, {'props.text': expr('{view.custom.slot.text}')}, {'color': '#ffffff', 'fontWeight': '600'}),
    label('Height', '', 'Centered', {'shrink': 0}, {'props.text': expr("case({view.custom.slot.height}, 1, 'low', 2, 'high', ' ')")}, {'color': '#ffffff', 'fontSize': '11px'})],
    style={'borderRadius': '6px', 'borderColor': EDGE, 'borderStyle': 'solid', 'borderWidth': '1px', 'padding': '3px', 'overflow': 'hidden'},
    bind={'props.style.backgroundColor': expr("case({view.custom.slot.height}, 1, '%s', 2, '%s', '%s')" % ('#b03a68', '#2a6cc0', BG))}),
    {'index': 0}, (62, 62), {'raw': {'id': 0, 'height': 0, 'inTransit': 0, 'measured': 0}, 'slot': {'text': '', 'height': 0}, 'folder': '00'},
    {'folder': expr("numberFormat({view.params.index}, '00')"),
     'raw.id': tag('PLC/Buffer/{slot}/Id', slot='{view.custom.folder}'), 'raw.height': tag('PLC/Buffer/{slot}/Height', slot='{view.custom.folder}'),
     'raw.inTransit': tag('PLC/InTransit'), 'raw.measured': tag('PLC/Measured'),
     'slot': {'type': 'property', 'config': {'path': 'view.custom.raw'}, 'transforms': [
         script('return station.bufferSlot(self.params.index, value.id, value.height, value.inTransit, value.measured)')]}})

view('Components/Signal', flex('root', [
    label('Dot', '', 'Text', {'basis': '12px', 'shrink': 0}, {'props.style.backgroundColor': expr("if({view.custom.on}, '%s', '%s')" % (SENSOR, BG))},
          {'height': '12px', 'borderRadius': '6px', 'borderStyle': 'solid', 'borderWidth': '2px', 'borderColor': SENSOR}),
    label('Name', '', 'Text', {'grow': 1}, {'props.text': expr('{view.params.title}')}, {'fontSize': '13px'}),
    label('State', '', 'Small', {'basis': '30px', 'shrink': 0}, {'props.text': expr("if({view.custom.on}, 'on', 'off')")})], 'row', style={'gap': '8px'}, alignItems='center'),
    {'title': 'Signal', 'tag': 'Sensors/AtEntry'}, (240, 24), {'on': False}, {'on': tag('{tag}', tag='{view.params.tag}')})

view('Components/ValueRow', flex('root', [
    label('Name', '', 'Text', {'grow': 1}, {'props.text': expr('{view.params.title}')}, {'fontSize': '13px', 'color': DIM}),
    label('Value', '', 'Text', {'shrink': 0}, {'props.text': expr("if(isGood({view.custom.value}), toStr({view.custom.value}), 'no value')")}, {'fontWeight': '600'})],
    'row', alignItems='center'), {'title': 'Value', 'tag': 'PLC/Heartbeat'}, (240, 24), {'value': 0}, {'value': tag('{tag}', tag='{view.params.tag}')})
def rows(name, view_path, items, pos=None): return repeat(name, view_path, [{'title': t, 'tag': p, 'instancePosition': {'basis': '24px', 'grow': 0, 'shrink': 0}} for t, p in items],
                                                          pos or {'grow': 1, 'basis': '0px'}, {'gap': '4px', 'overflow': 'auto'}, direction='column')

# ------------------------------------------------------------------ commands
def button(name, title, color, enabled, code):
    return comp('input.button', name, {'text': title, 'style': {'classes': 'Command', 'borderColor': 'transparent', 'color': '#ffffff'}}, {'grow': 1, 'basis': '44px', 'shrink': 0},
                {'props.enabled': expr('{view.custom.online} && ' + enabled), 'props.style.backgroundColor': expr("if({view.custom.online} && %s, '%s', '%s')" % (enabled, color, '#2a3440')),
                 'props.style.color': expr("if({view.custom.online} && %s, '#ffffff', '#7d8c9b')" % enabled)}, events=on_click(code))
send = lambda n: f"self.session.custom.lastCommand = station.command(self.session.custom.station, '{n}')"
view('Overview/Commands', flex('root', [
    label('Title', 'Commands', 'PanelTitle', {'shrink': 0}),
    flex('Row1', [button('Start', 'Start', '#1f8a50', '{view.custom.state} = 1', send('Start')), button('Stop', 'Stop', '#b93338', '{view.custom.state} = 2', send('Stop'))], 'row', {'basis': '44px', 'shrink': 0}, style={'gap': '8px'}),
    flex('Row2', [button('Reset', 'Reset', '#2a6cc0', '{view.custom.state} = 3', send('Reset')),
                  button('Clear', 'Clear tracking', '#5b6b7c', '{view.custom.state} != 2', "system.perspective.openPopup('clear', 'Popups/ConfirmClear', title='Clear tracking', modal=True, showCloseIcon=False)")],
         'row', {'basis': '44px', 'shrink': 0}, style={'gap': '8px'}),
    label('Last', '', 'Small', {'shrink': 0}, {'props.text': expr("if({session.custom.lastCommand} = '', 'No command sent yet', {session.custom.lastCommand})")})], cls='Panel'),
    size=(300, 160), custom={'state': 0, 'online': False}, custom_bind={'state': tag('PLC/State'), 'online': tag('Status/Online')})
view('Popups/ConfirmClear', flex('root', [
    label('Text', 'This removes all packages from the ring buffer and counts them as discarded. Take the packages off the conveyors first.', 'Text', {'grow': 1}, style={'whiteSpace': 'normal'}),
    flex('Row', [comp('input.button', 'Cancel', {'text': 'Cancel', 'primary': False}, {'grow': 1, 'basis': '0px'}, events=on_click("system.perspective.closePopup('clear')")),
                 comp('input.button', 'Clear', {'text': 'Clear tracking'}, {'grow': 1, 'basis': '0px'}, events=on_click(send('ClearTracking') + "\nsystem.perspective.closePopup('clear')"))],
         'row', {'basis': '40px', 'shrink': 0}, style={'gap': '10px'})], style={'backgroundColor': PANEL, 'padding': '16px', 'gap': '12px'}), size=(420, 170))

# ------------------------------------------------------------------ overview
W, H = 900, 400
def at(x, y, w, h, **kw): return {'x': round(x / W, 4), 'y': round(y / H, 4), 'width': round(w / W, 4), 'height': round(h / H, 4), **kw}
def sensor(name, title, x, y, w=130): return embed(name, 'Components/Sensor', {'title': title, 'tag': 'Sensors/' + name}, at(x, y, w, 22))
view('Overview/Mimic', comp('container.coord', 'root', {'mode': 'percent', 'aspectRatio': f'{W}:{H}'}, children=[
    embed('Feeder', 'Components/Conveyor', {'title': 'Feeder', 'tag': 'Actuators/FeederConveyor'}, at(8, 168, 118, 62)),
    embed('Entry', 'Components/Conveyor', {'title': 'Entry conveyor', 'tag': 'Actuators/EntryConveyor'}, at(134, 168, 330, 62)),
    embed('LeftLane', 'Components/Conveyor', {'title': 'Left lane', 'tag': 'Actuators/LeftConveyor'}, at(520, 6, 90, 108)),
    embed('RightLane', 'Components/Conveyor', {'title': 'Right lane', 'tag': 'Actuators/RightConveyor'}, at(520, 284, 90, 108)),
    label('Table', '', 'Text', at(485, 119, 160, 160), style={'backgroundColor': '#26313d', 'borderRadius': '50%', 'borderColor': EDGE, 'borderStyle': 'solid', 'borderWidth': '2px'}),
    flex('Platform', [], pos=at(503, 164, 124, 70, rotate={'angle': '0deg', 'anchor': '50% 50%'}), cls='Machine', style={'transition': 'transform 0.6s'},
         bind={'position.rotate.angle': expr("if(isGood(%s) && !%s, '90deg', '0deg')" % ((value('Sensors/AtLoadPosition'),) * 2)),
               'props.style.backgroundColor': expr("if(isGood(%s), case(%s, 1, '#b03a68', 2, '#2a6cc0', '%s'), '%s')" % (value('PLC/ActiveHeight'), value('PLC/ActiveHeight'), OFF, OFF))}),
    label('OnTable', '', 'Centered', at(495, 180, 140, 20), {'props.text': tag('Status/OnTable')}, {'color': '#ffffff', 'fontWeight': '600'}),
    label('Step', '', 'Centered', at(495, 200, 140, 18), {'props.text': tag('Status/StepText')}, {'color': '#ffffff', 'fontSize': '12px'}),
    sensor('AtEntry', 'At entry', 134, 140, 90), sensor('LowBox', 'Low beam', 236, 140, 100), sensor('HighBox', 'High beam', 236, 114, 100), sensor('AtTurntableEntry', 'Before table', 356, 140, 110),
    sensor('AtFront', 'On table', 402, 240, 90), sensor('AtLeftEntry', 'Lane entry', 620, 92, 110), sensor('AtLeftExit', 'Lane exit', 620, 8, 110),
    sensor('AtRightEntry', 'Lane entry', 620, 286, 110), sensor('AtRightExit', 'Lane exit', 620, 370, 110),
    label('LeftText', '', 'Text', at(620, 34, 270, 24), {'props.text': tag('PLC/DeliveredLow', text("'Low packages: ' + {value} + ' delivered'"))}, {'fontWeight': '600'}),
    label('LeftNow', '', 'Small', at(620, 58, 270, 20), {'props.text': tag('PLC/LeftCount', text("{value} + ' on the lane now'"))}),
    label('RightText', '', 'Text', at(620, 314, 270, 24), {'props.text': tag('PLC/DeliveredHigh', text("'High packages: ' + {value} + ' delivered'"))}, {'fontWeight': '600'}),
    label('RightNow', '', 'Small', at(620, 338, 270, 20), {'props.text': tag('PLC/RightCount', text("{value} + ' on the lane now'"))}),
    label('LeftMark', '', 'Text', at(504, 6, 8, 108), style={'backgroundColor': LOW, 'borderRadius': '4px'}),
    label('RightMark', '', 'Text', at(504, 284, 8, 108), style={'backgroundColor': HIGH, 'borderRadius': '4px'}),
    embed('Scene', 'Components/Lamp', {'tag': 'Status/SceneRunning', 'color': GREEN, 'onText': 'Scene running', 'offText': 'Scene stopped', 'invert': False}, at(8, 8, 190, 24)),
    embed('Auto', 'Components/Lamp', {'tag': 'Sensors/Auto', 'color': GREEN, 'onText': 'Selector in Auto', 'offText': 'Selector not in Auto', 'invert': False}, at(8, 36, 190, 24)),
    embed('EStop', 'Components/Lamp', {'tag': 'Sensors/EStopNotPressed', 'color': RED, 'onText': 'Emergency stop pressed', 'offText': 'Emergency stop released', 'invert': True}, at(8, 64, 210, 24)),
    label('BufferText', '', 'Text', at(8, 280, 460, 22), {'props.text': tag('PLC/InTransit', text("'Between light curtain and turntable: ' + {value} + ' packages'"))}, {'fontSize': '13px'}),
    repeat('Buffer', 'Components/BufferSlot', [{'index': i, 'instancePosition': {'basis': '0px', 'grow': 1}} for i in range(8)], at(8, 306, 460, 62), {'gap': '4px'}, direction='row'),
    label('BufferHint', 'First 8 of 16 ring buffer slots, oldest first', 'Small', at(8, 372, 460, 20)),
    ]), size=(W, H))

balance = [('Measured', 'PLC/Measured'), ('High delivered', 'PLC/DeliveredHigh'), ('Low delivered', 'PLC/DeliveredLow'), ('Discarded', 'PLC/Discarded'), ('In process now', 'Status/InProcess')]
def balance_panel(pos): return panel('Balance', 'Package balance', [
    label('Result', '', 'Badge', {'basis': '34px', 'shrink': 0}, {
        'props.text': expr("if(!isGood(%s), 'No live data', if(%s = 0, 'OK, no package lost', 'Difference: ' + %s))" % ((value('Status/BalanceDiff'),) * 3)),
        'props.style.backgroundColor': expr("if(!isGood(%s), '%s', if(%s = 0, '#1f8a50', '#b93338'))" % (value('Status/BalanceDiff'), OFF, value('Status/BalanceDiff')))}, {'fontSize': '14px'}),
    rows('Rows', 'Components/ValueRow', balance)], pos)
view('Pages/Overview', flex('root', [
    repeat('Kpis', 'Components/KpiCard', [{**dict(zip(('title', 'tag', 'format', 'unit'), k)), 'instancePosition': {'basis': '0px', 'grow': 1}} for k in (
        ('Delivered packages', 'Status/Delivered', '#,##0', ''), ('Throughput, last 5 minutes', 'KPI/Throughput', '0.0', 'per minute'),
        ('Average cycle, last 8', 'KPI/AverageCycle', '0.0', 's'), ('Running, last hour', 'KPI/RunningShare', '0', '%'),
        ('Highest buffer level', 'PLC/HighWater', '0', 'of 16'))], {'basis': '92px', 'shrink': 0}, {'gap': '12px'}, direction='row'),
    flex('Main', [
        panel('Station', 'Station, seen from above', [embed('Mimic', 'Overview/Mimic', pos={'grow': 1, 'basis': '400px'})], {'grow': 1, 'basis': '0px'}),
        flex('Side', [embed('Commands', 'Overview/Commands', pos={'basis': '170px', 'shrink': 0}), balance_panel({'grow': 1, 'basis': '210px'})], pos={'basis': '300px', 'shrink': 0}, style={'gap': '12px'}),
        ], 'row', {'grow': 1, 'basis': '400px'}, style={'gap': '12px'}),
    ], cls='Page'), size=(1360, 770))

# ------------------------------------------------------------------ tracking
column = lambda field, title, width=0, **kw: {'field': field, 'header': {'title': title}, **({'width': width} if width else {}), **kw}
def table(name, columns, bind, empty, pos=None): return comp('display.table', name, {'columns': columns, 'pager': {'top': False, 'bottom': False}, 'selection': {'enableRowSelection': False, 'enableColumnSelection': False},
    'emptyMessage': {'noData': {'text': empty}}, 'cells': {'allowEditOn': 'double-click'}}, pos or {'grow': 1, 'basis': '0px'}, {'props.data': bind})
view('Pages/Tracking', flex('root', [
    panel('Transit', 'Ring buffer: packages between the light curtain and the turntable, oldest first', [
        repeat('Slots', 'Components/BufferSlot', [{'index': i, 'instancePosition': {'basis': '0px', 'grow': 1}} for i in range(16)], {'basis': '72px', 'shrink': 0}, {'gap': '6px'}, direction='row'),
        label('Level', '', 'Small', {'shrink': 0}, {'props.text': {'type': 'expr-struct', 'config': {'struct': {
            'now': "tag({session.custom.station} + '/PLC/InTransit')", 'max': "tag({session.custom.station} + '/PLC/HighWater')", 'size': "tag({session.custom.station} + '/PLC/BufferSize')"}, 'waitOnAll': True},
            'transforms': [script("return '%s of %s slots used, highest level since PLC start: %s' % (value.now, value.size, value.max)")]}})], {'basis': '150px', 'shrink': 0}),
    flex('Lower', [
        panel('Log', 'Last 8 deliveries', [table('Table', [column('delivery', 'Delivery'), column('package', 'Package'), column('height', 'Height'), column('lane', 'Lane'), column('cycle', 'Cycle time in s', render='number', numberFormat='0.0')],
              expr('now(2000)', script('return station.deliveryLog(self.session.custom.station)')), 'No delivery since the PLC start')], {'grow': 1, 'basis': '0px'}),
        flex('Side', [panel('Table', 'Turntable and lanes', [rows('Rows', 'Components/ValueRow', [('On the turntable', 'Status/OnTable'), ('Turntable step', 'Status/StepText'), ('On the left lane', 'PLC/LeftCount'), ('On the right lane', 'PLC/RightCount')])], {'basis': '170px', 'shrink': 0}),
                      balance_panel({'grow': 1, 'basis': '210px'})], pos={'basis': '340px', 'shrink': 0}, style={'gap': '12px'})], 'row', {'grow': 1, 'basis': '400px'}, style={'gap': '12px'}),
    ], cls='Page'), size=(1360, 770))

# ------------------------------------------------------------------ trends
def pen(name, path, axis, plot, color, kind='line', interp='curveLinear'):
    return {'name': name, 'visible': True, 'enabled': True, 'selectable': True, 'axis': axis, 'plot': plot,
            'display': {'type': kind, 'interpolation': interp, 'breakLine': True, 'radius': 3, 'styles': {'normal': {'stroke': {'color': color, 'width': 2, 'opacity': 1, 'dashArray': 0}, 'fill': {'color': color, 'opacity': 0.25}}}},
            'data': {'source': '[default]Station1/' + path, 'aggregateMode': 'default'}}
def axis(name, title, lo, hi, ticks): return {'name': name, 'position': 'left', 'width': 70, 'color': DIM, 'dataFormat': '0,0.##', 'range': {'auto': False, 'min': lo, 'max': hi},
                                       'label': {'text': title, 'offset': 0, 'font': {'color': DIM, 'size': 11}}, 'tick': {'color': DIM, 'count': ticks, 'label': {'format': '0', 'font': {'color': DIM, 'size': 10}}},
                                       'grid': {'visible': True, 'color': EDGE, 'opacity': 0.6, 'dashArray': 0}}
view('Pages/Trends', flex('root', [comp('chart.powerchart', 'Chart', {
    'config': {'mode': 'realtime', 'refreshRate': 5000, 'pointCount': 300, 'unitOfTime': 30, 'measureOfTime': 'minutes', 'dateFormat': 'DD.MM.YYYY', 'timeFormat': 'HH:mm:ss', 'penNamePathDepth': 1, 'tagBrowserStartPath': '',
               'visibility': {'showTagBrowser': False, 'showDateRangeSelector': True, 'showPenControlDisplay': True}},
    'axes': [axis('rate', 'Packages per minute', 0, 15, 4), axis('level', 'Packages in buffer', 0, 16, 5), axis('state', 'State', 0, 3, 4)],
    'plots': [{'relativeWeight': 2, 'color': PANEL, 'markers': []}, {'relativeWeight': 2, 'color': PANEL, 'markers': [
        {'type': 'line', 'axis': 'level', 'value': 10, 'display': {'color': AMBER, 'width': 1, 'opacity': 0.8, 'dashArray': 4}}]}, {'relativeWeight': 1, 'color': PANEL, 'markers': []}],
    'pens': [pen('Throughput', 'KPI/Throughput', 'rate', 0, '#3987e5'), pen('Ring buffer', 'PLC/InTransit', 'level', 1, SENSOR, 'area', 'curveStepAfter'), pen('State (0 stopped, 1 ready, 2 running, 3 alarm)', 'PLC/State', 'state', 2, GREEN, 'line', 'curveStepAfter')],
    'timeAxis': {'visible': True, 'height': 35, 'color': DIM, 'tick': {'color': DIM, 'label': {'format': 'HH:mm', 'font': {'color': DIM, 'size': 10}}}},
    }, {'grow': 1, 'basis': '0px'})], cls='Page'), size=(1360, 770))

# ------------------------------------------------------------------ production
def bar(name, key, color): return {'name': name, 'label': {'text': name}, 'visible': True, 'data': {'source': 'bars', 'x': 'time', 'y': key}, 'xAxis': 'time', 'yAxis': 'count', 'zIndex': 0, 'render': 'column',
    'tooltip': {'enabled': True, 'text': '{name}: [bold]{valueY}[/]', 'cornerRadius': 3, 'pointerLength': 4, 'background': {'color': '', 'opacity': 1}},
    'column': {'open': {'x': '', 'y': ''}, 'appearance': {'fill': {'color': color, 'opacity': 1}, 'stroke': {'color': PANEL, 'opacity': 1, 'width': 2}, 'width': None, 'height': None, 'stacked': True}}}
font = {'color': DIM, 'size': 12, 'weight': 400}
ax = lambda name, title, render, position, **kw: {'name': name, 'label': {'enabled': True, 'text': title, 'color': DIM}, 'visible': True, 'render': render, 'position': position, 'appearance': {
    'opposite': False, 'inside': False, 'labels': {'color': DIM, 'opacity': 1}, 'grid': {'color': EDGE, 'opacity': 1, 'dashArray': '', 'position': 0.5}, 'font': {'size': 12, 'weight': 400}}, **kw}
RANGES = [{'label': 'Last 15 minutes', 'value': 15}, {'label': 'Last hour', 'value': 60}, {'label': 'Last 8 hours', 'value': 480}, {'label': 'Last 24 hours', 'value': 1440}, {'label': 'Last 7 days', 'value': 10080}]
sums = lambda expression: {'props.text': {'type': 'property', 'config': {'path': 'view.custom.rows'}, 'transforms': [script(expression)]}}
total = lambda name, title, code: flex(name, [label('Title', title, 'PanelTitle'), label('Value', '0', 'Value', None, sums(code))], pos={'grow': 1, 'basis': '0px'}, cls='Panel')
view('Pages/Production', flex('root', [
    flex('Filter', [comp('input.dropdown', 'Range', {'options': RANGES, 'value': 60, 'search': {'enabled': False}}, {'basis': '200px', 'shrink': 0}, {'props.value': {'type': 'property', 'config': {'path': 'view.custom.minutes', 'bidirectional': True}}}),
                    comp('input.button', 'Csv', {'text': 'Download CSV', 'primary': False}, {'basis': '150px', 'shrink': 0}, events=on_click(
                        "name = 'production-%s.csv' % system.date.format(system.date.now(), 'yyyyMMdd-HHmm')\nsystem.perspective.download(name, station.productionCsv(self.view.custom.rows), 'text/csv')"))],
         'row', {'basis': '36px', 'shrink': 0}, style={'gap': '12px'}),
    flex('Totals', [total('All', 'Delivered', "return str(sum(r['high'] + r['low'] for r in value))"), total('High', 'High', "return str(sum(r['high'] for r in value))"), total('Low', 'Low', "return str(sum(r['low'] for r in value))")],
         'row', {'basis': '92px', 'shrink': 0}, style={'gap': '12px'}),
    flex('Main', [
        panel('Bars', 'Delivered packages by time', [comp('chart.xy', 'Chart', {
            'xAxes': [ax('time', '', 'category', 'bottom', category={'startLocation': 0, 'endLocation': 1})], 'yAxes': [ax('count', 'Packages', 'value', 'left', value={'range': {'min': 0, 'max': '', 'useStrict': False}, 'logarithmic': False})],
            'series': [bar('High', 'high', HIGH), bar('Low', 'low', LOW)], 'legend': {'enabled': True, 'position': 'top', 'labels': {'text': '{name}', 'font': font}, 'markers': {'enabled': True, 'width': 14, 'height': 14}},
            'dataSources': {'bars': []}, 'cursor': {'enabled': False}, 'scrollBars': {'horizontal': {'enabled': False}, 'vertical': {'enabled': False}}, 'background': {'render': 'color', 'color': PANEL}},
            {'grow': 1, 'basis': '0px'}, {'props.dataSources.bars': {'type': 'property', 'config': {'path': 'view.custom.rows'}}})], {'grow': 1, 'basis': '0px'}),
        panel('AlarmCount', 'Alarms in this time, most frequent first', [table('Table', [column('alarm', 'Alarm'), column('count', 'Count', 70, strictWidth=True)],
              expr('{view.custom.minutes} + 0 * toInt(getSecond(now(10000)))', script('return station.alarmCounts(self.session.custom.station, value)')), 'No alarm in this time')], {'basis': '360px', 'shrink': 0})],
        'row', {'grow': 1, 'basis': '300px'}, style={'gap': '12px'})], cls='Page'), size=(1360, 770), custom={'minutes': 60, 'rows': []},
    custom_bind={'rows': expr('{view.custom.minutes} + 0 * toInt(getSecond(now(10000)))', script('return station.production(self.session.custom.station, value)'))})

# ------------------------------------------------------------------ alarms
view('Pages/Alarms', flex('root', [
    panel('Active', 'Active and unacknowledged alarms', [comp('display.alarmstatustable', 'Table', {'refreshRate': 2000, 'dateFormat': 'DD.MM.YYYY HH:mm:ss', 'toolbar': {'enablePreFilters': False},
          'columns': {'active': {'activeTime': {'enabled': True, 'width': 170}, 'displayPath': {'enabled': True, 'width': 340}, 'priority': {'enabled': True, 'width': 90}, 'state': {'enabled': True, 'width': 210}, 'source': {'enabled': False}, 'notes': {'enabled': True, 'width': 330}, 'name': {'enabled': False}}}}, {'grow': 1, 'basis': '0px'})], {'grow': 1, 'basis': '0px'}),
    panel('History', 'Alarm journal', [comp('display.alarmjournaltable', 'Table', {'name': 'Journal', 'refreshRate': 5000, 'dateFormat': 'DD.MM.YYYY HH:mm:ss', 'toolbar': {'enablePreFilters': False}, 'sortOrder': ['eventTime'], 'dateRange': {'mode': 'realtime', 'realtime': {'interval': 8, 'unit': 'hours'}},
          'columns': {'eventId': {'enabled': False}, 'eventTime': {'enabled': True, 'sort': 'descending'}, 'displayPath': {'enabled': True}, 'eventState': {'enabled': True, 'sort': 'none'}, 'priority': {'enabled': True}, 'source': {'enabled': False}}}, {'grow': 1, 'basis': '0px'})], {'grow': 1, 'basis': '0px'})],
    cls='Page'), size=(1360, 770))

# ------------------------------------------------------------------ diagnostics
SENSORS = [('At entry', 'AtEntry'), ('Low beam', 'LowBox'), ('High beam', 'HighBox'), ('Before turntable', 'AtTurntableEntry'), ('Turntable at load position', 'AtLoadPosition'),
           ('Turntable at unload position', 'AtUnloadPosition'), ('On the turntable', 'AtFront'), ('Right lane entry', 'AtRightEntry'), ('Left lane entry', 'AtLeftEntry'), ('Right lane exit', 'AtRightExit'),
           ('Left lane exit', 'AtLeftExit'), ('Start button pressed', 'StartButton'), ('Reset button pressed', 'ResetButton'), ('Stop button released', 'StopNotPressed'), ('Emergency stop released', 'EStopNotPressed'), ('Selector in Auto', 'Auto')]
ACTUATORS = [('Feeder conveyor', 'FeederConveyor'), ('Entry conveyor', 'EntryConveyor'), ('Turntable load', 'Load'), ('Turntable unload', 'Unload'), ('Turntable turn', 'Turn'), ('Left conveyor', 'LeftConveyor'), ('Right conveyor', 'RightConveyor'),
             ('Green indicator', 'GreenIndicator'), ('Yellow indicator', 'YellowIndicator'), ('Red indicator', 'RedIndicator'), ('Start light', 'StartLight'), ('Reset light', 'ResetLight'), ('Stop light', 'StopLight')]
view('Pages/Diagnostics', flex('root', [
    panel('Sensors', 'Scene sensors', [rows('Rows', 'Components/Signal', [(t, 'Sensors/' + n) for t, n in SENSORS])], {'grow': 1, 'basis': '0px'}),
    panel('Actuators', 'Scene actuators', [rows('Rows', 'Components/Signal', [(t, 'Actuators/' + n) for t, n in ACTUATORS])], {'grow': 1, 'basis': '0px'}),
    panel('Connection', 'Connection and raw PLC values', [
        label('Online', '', 'Badge', {'basis': '34px', 'shrink': 0}, {'props.text': tag('Status/Online', text("if({value}, 'PLC connected', 'No live data from the PLC')")), 'props.style.backgroundColor': tag('Status/Online', text("if({value}, '#1f8a50', '#b93338')"))}, {'fontSize': '14px'}),
        rows('Rows', 'Components/ValueRow', [('Heartbeat', 'PLC/Heartbeat'), ('State number', 'PLC/State'), ('Alarm word', 'PLC/AlarmWord'), ('First alarm', 'PLC/FirstAlarm'), ('Turntable step number', 'PLC/SorterStep'),
             ('Sensor word', 'PLC/SensorWord'), ('Actuator word', 'PLC/ActuatorWord'), ('Buffer size', 'PLC/BufferSize')])], {'grow': 1, 'basis': '0px'})],
    'row', cls='Page'), size=(1360, 770))

with zipfile.ZipFile(ZIP, 'w', zipfile.ZIP_DEFLATED) as z:
    for folder, _, files in sorted(os.walk(OUT)):
        for f in sorted(files): z.write(os.path.join(folder, f), os.path.relpath(os.path.join(folder, f), OUT))
