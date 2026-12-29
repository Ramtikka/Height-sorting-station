"""Shared functions of the height sorting SCADA.

A station is addressed by the path of its UDT instance, for example [default]Station1.
"""
HEIGHTS = {1: 'Low', 2: 'High'}
UDT_TYPE = 'HeightSortingStation'
log = system.util.getLogger('station')


def read(base, names):
	"""Reads several tags of one station and returns {name: value}. Bad values become None."""
	values = system.tag.readBlocking(['%s/%s' % (base, n) for n in names])
	return dict((n, v.value if v.quality.isGood() else None) for n, v in zip(names, values))


# ---------------------------------------------------------------- commands
def command(base, name):
	"""Sends one command to the PLC. Returns a text for the operator."""
	result = system.tag.writeBlocking(['%s/Commands/%s' % (base, name)], [True])[0]
	log.info('Command %s to %s: %s' % (name, base, result))
	time = system.date.format(system.date.now(), 'HH:mm:ss')
	if result.isGood():
		return '%s  %s sent' % (time, name)
	return '%s  %s NOT sent: %s' % (time, name, result)


# ---------------------------------------------------------------- package numbers
def fullNumber(word, newest):
	"""The PLC sends only the low 16 bits of a number. newest is the highest number so far."""
	return newest - ((newest - word) & 0xFFFF)


def bufferSlot(index, idWord, height, inTransit, measured):
	"""Content of one ring buffer slot for the screen. Slot 0 is the oldest package."""
	if None in (idWord, height, inTransit, measured) or index >= inTransit:
		return {'text': '', 'height': 0}
	return {'text': '#%d' % fullNumber(idWord, measured), 'height': height}


def deliveryLog(base):
	"""The last 8 deliveries, newest first."""
	names = ['PLC/Log/%d/%s' % (i, f) for i in range(8) for f in ('Seq', 'Id', 'Height', 'Cycle')]
	t = read(base, names + ['PLC/Measured', 'Status/Delivered'])
	if None in t.values():
		return []
	rows = []
	for i in range(8):
		seq, number, height, cycle = [t['PLC/Log/%d/%s' % (i, f)] for f in ('Seq', 'Id', 'Height', 'Cycle')]
		if height in HEIGHTS:
			rows.append({'delivery': fullNumber(seq, t['Status/Delivered']), 'package': '#%d' % fullNumber(number, t['PLC/Measured']),
			             'height': HEIGHTS[height], 'lane': {1: 'Left', 2: 'Right'}[height], 'cycle': cycle / 10.0})
	return sorted(rows, key=lambda r: -r['delivery'])


# ---------------------------------------------------------------- history
def samples(path, start, end):
	"""Stored values as [(time in ms, value)], beginning with the value that was valid at start."""
	data = system.tag.queryTagHistory(paths=[path], startDate=start, endDate=end, returnSize=-1,
	                                  includeBoundingValues=True, ignoreBadQuality=True)
	return [(data.getValueAt(r, 0).getTime(), data.getValueAt(r, 1)) for r in range(data.getRowCount())
	        if data.getValueAt(r, 1) is not None]


def increments(path, start, end):
	"""Every increase of a counter as [(time in ms, amount)]. A PLC restart sets the counter to 0."""
	result, last = [], None
	for time, value in samples(path, start, end):
		if last is not None and value != last:
			result.append((time, value - last if value > last else value))
		last = value
	return [r for r in result if r[1] > 0]


def updateKpis():
	"""Called by the gateway timer script UpdateKpis, for every station."""
	for station in system.tag.browse('[default]', {'typeId': UDT_TYPE, 'tagType': 'UdtInstance'}).getResults():
		base = str(station['fullPath'])
		if not read(base, ['Status/Online'])['Status/Online']:
			continue  # keep the last values while the PLC is away
		now = system.date.now()

		start = system.date.addMinutes(now, -5)
		count = sum(n for p in ('High', 'Low') for t, n in increments('%s/PLC/Delivered%s' % (base, p), start, now))

		start = system.date.addHours(now, -1)
		states = samples(base + '/PLC/State', start, now) + [(now.getTime(), None)]
		first = max(states[0][0], start.getTime())
		running = sum(b[0] - max(a[0], first) for a, b in zip(states, states[1:]) if a[1] == 2)
		total = now.getTime() - first

		cycles = [r['cycle'] for r in deliveryLog(base)]
		system.tag.writeBlocking(
			[base + '/KPI/Throughput', base + '/KPI/RunningShare', base + '/KPI/AverageCycle'],
			[count / 5.0, 100.0 * running / total if total > 0 else 0.0, sum(cycles) / len(cycles) if cycles else 0.0])


# ---------------------------------------------------------------- production report
def production(base, minutes, bars=12):
	"""Delivered packages of the last minutes, split into equal bars."""
	end = system.date.now()
	start = system.date.addMinutes(end, -minutes)
	step = minutes * 60000.0 / bars
	pattern = 'HH:mm' if minutes <= 1440 else 'dd.MM. HH:mm'
	rows = [{'time': system.date.format(system.date.addMillis(start, int(i * step)), pattern), 'high': 0, 'low': 0} for i in range(bars)]
	for key, tag in (('high', 'DeliveredHigh'), ('low', 'DeliveredLow')):
		for time, n in increments('%s/PLC/%s' % (base, tag), start, end):
			rows[min(bars - 1, max(0, int((time - start.getTime()) / step)))][key] += n
	return rows


def productionCsv(rows):
	lines = ['from;high;low;total'] + ['%s;%d;%d;%d' % (r['time'], r['high'], r['low'], r['high'] + r['low']) for r in rows]
	return '\r\n'.join(lines)


def alarmCounts(base, minutes):
	"""How often each alarm came in the last minutes, most frequent first."""
	end = system.date.now()
	station = base.split(']')[-1]
	events = system.alarm.queryJournal(startDate=system.date.addMinutes(end, -minutes), endDate=end, source=['*%s/Alarms/*' % station], includeSystem=False)
	counts = {}
	for e in events:
		if str(e.getLastEventState()) == 'Active':
			name = e.getDisplayPathOrSource()
			counts[name] = counts.get(name, 0) + 1
	return [{'alarm': n, 'count': c} for n, c in sorted(counts.items(), key=lambda x: -x[1])]
