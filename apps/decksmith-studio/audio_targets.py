"""PipeWire's PulseAudio interface: stable application and device audio targets."""
import json,os,selectors,subprocess,sys,time

PROPERTIES=('application.id','application.process.binary','application.name')

def _bounded_command(args,limit=2*1024*1024,timeout=.4):
    """Read both pipes within the deadline and reap the child on every exit."""
    child=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    stdout=bytearray();stderr=bytearray();deadline=time.monotonic()+timeout
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(child.stdout,selectors.EVENT_READ,stdout)
            selector.register(child.stderr,selectors.EVENT_READ,stderr)
            while selector.get_map():
                remaining=deadline-time.monotonic()
                if remaining<=0:raise subprocess.TimeoutExpired(args,timeout)
                for key,_ in selector.select(remaining):
                    data=os.read(key.fileobj.fileno(),65536)
                    if not data:
                        selector.unregister(key.fileobj);continue
                    if key.data is stdout:
                        if len(stdout)+len(data)>limit:raise ValueError('Audio inventory too large')
                        stdout.extend(data)
                    else:
                        # Drain stderr even after the diagnostic prefix is full.
                        stderr.extend(data[:max(0,65536-len(stderr))])
        remaining=deadline-time.monotonic()
        if remaining<=0:raise subprocess.TimeoutExpired(args,timeout)
        code=child.wait(timeout=remaining)
        text=stdout.decode();error=stderr.decode(errors='replace')
        if code:raise subprocess.CalledProcessError(code,args,output=text,stderr=error)
        return text
    finally:
        if child.poll() is None:child.kill()
        child.wait()
        child.stdout.close();child.stderr.close()

def command(*args):
    return _bounded_command(['/usr/bin/pactl',*args])

def listing(kind):return json.loads(command('--format=json','list',kind))

def list_all():return json.loads(command('--format=json','list'))

def app_target(node):
    props=node.get('properties',{})
    for key in PROPERTIES:
        if props.get(key):return 'app:'+key+'='+props[key]
    return None

def validate(target):
    if not isinstance(target,str) or not target or len(target)>512 or any(ord(c)<32 for c in target):raise ValueError('Invalid audio target')
    if target in ('system','default_output','microphone'):return
    if target.startswith(('output:','input:')) and target.split(':',1)[1] and not target.split(':',1)[1].startswith('-'):return
    if target.startswith('app:') and '=' in target:
        key,value=target[4:].split('=',1)
        if key in PROPERTIES and value:return
    raise ValueError('Invalid audio target')

def inventory():
    targets=[{'id':'system','label':'System sounds'},{'id':'microphone','label':'Default microphone'}]
    for kind,prefix in [('sinks','output'),('sources','input')]:
        try:nodes=listing(kind)
        except (ValueError,subprocess.SubprocessError):nodes=[]
        for node in nodes:
            if prefix=='input' and (node['name'].endswith('.monitor') or node.get('properties',{}).get('device.class')=='monitor'):continue
            targets.append({'id':prefix+':'+node['name'],'label':('Output · ' if prefix=='output' else 'Input · ')+(node.get('description') if node.get('description') not in (None,'','(null)') else node['name'])})
    from audio_apps import refresh
    installed=refresh()
    try:streams=listing('sink-inputs')
    except (ValueError,subprocess.SubprocessError):streams=[]
    covered=set()
    for app in installed:
        binary=app['id'].split('=',1)[1]
        matching=[node for node in streams if node.get('properties',{}).get('application.process.binary')==binary]
        covered.update(app_target(node) for node in matching)
        targets.append({'id':app['id'],'name':app['name'],'label':'App · '+app['name']+(' · Audio detected' if matching else ' · Installed')})
    seen=set()
    for node in streams:
        identity=app_target(node)
        if identity and identity not in covered and identity not in seen:
            seen.add(identity)
            props=node.get('properties',{})
            name=props.get('application.name') or props.get('application.process.binary') or identity
            targets.append({'id':identity,'name':name,'label':'App · '+name+' · Audio detected'})
    return targets

class Snapshot:
    def __init__(self,inventory=None):self.cache={};self.inventory=inventory
    def load(self,key,loader):return self.inventory.get(key,loader) if self.inventory is not None else loader()
    def all_nodes(self):
        if 'all' not in self.cache:self.cache['all']=self.load('all',list_all)
        return self.cache['all']
    def info(self):
        if 'info' not in self.cache:self.cache['info']=self.load('info',lambda:json.loads(command('--format=json','info')))
        return self.cache['info']
    def nodes(self,target):
        validate(target)
        kind='sink-inputs' if target=='system' or target.startswith('app:') else 'sources' if target=='microphone' or target.startswith('input:') else 'sinks'
        key={'sink-inputs':'sink_inputs','sources':'sources','sinks':'sinks'}[kind]
        nodes=self.all_nodes().get(key,[])
        if target=='system':
            return kind,[node for node in nodes if node.get('properties',{}).get('media.role')=='event']
        if target in ('default_output','microphone'):
            name=self.info()['default_sink_name' if target=='default_output' else 'default_source_name']
            return kind,[node for node in nodes if node['name']==name]
        if target.startswith('app:'):
            key,value=target[4:].split('=',1)
            return kind,[node for node in nodes if node.get('properties',{}).get(key)==value]
        return kind,[node for node in nodes if node['name']==target.split(':',1)[1]]

def state(nodes):
    if not nodes:return None
    levels=[channel['value']/65536*100 for node in nodes for channel in node.get('volume',{}).values()]
    if not levels:return None
    return {'percent':min(1000,round(max(levels))),'muted':all(node.get('mute',False) for node in nodes)}

MAX_APP_STREAMS = 16


def app_playback():
    """List active playback by stable app identity, with its current stream IDs."""
    groups = {}
    for node in listing('sink-inputs'):
        props = node.get('properties', {})
        if props.get('media.role') == 'event':
            continue
        target = app_target(node)
        if not target or type(node.get('index')) is not int:
            continue
        try:
            validate(target)
        except ValueError:
            continue
        groups.setdefault(target, []).append(node)

    result = {}
    for target, nodes in groups.items():
        levels = state(nodes)
        if levels is None:
            continue
        props = nodes[0]['properties']
        name = props.get('application.name') or props.get('application.process.binary') or target.split('=', 1)[1]
        streams = tuple(sorted((node['index'], str(node['properties'].get('object.serial', '')),
                                str(node.get('client', ''))) for node in nodes))
        result[target] = dict(levels, streams=streams, name=' '.join(name.split())[:100] or 'Audio')
    return result


def set_app_playback(target, streams, *, percent=None, muted=None):
    """Apply one edit to the stream set shown to the user. Never retry stale input."""
    validate(target)
    if not target.startswith('app:'):
        raise ValueError('Choose an application playback target')
    if (percent is None) == (muted is None):
        raise ValueError('Choose a volume or mute change')
    if percent is not None and (type(percent) is not int or not 0 <= percent <= 100):
        raise ValueError('Invalid app volume')
    if muted is not None and type(muted) is not bool:
        raise ValueError('Invalid app mute state')
    current = app_playback().get(target)
    if not current or current['streams'] != streams:
        raise ValueError('Application playback changed')
    if len(streams) > MAX_APP_STREAMS:
        raise ValueError('Too many application streams')
    operation = 'set-sink-input-volume' if muted is None else 'set-sink-input-mute'
    value = f'{percent}%' if muted is None else str(int(muted))
    for index, _, _ in streams:
        command(operation, str(index), value)


def device_icon(target,nodes):
    """Use explicit port/device metadata; never guess from user-editable labels."""
    if target.startswith('app:'):return 'application'
    if not nodes:return 'unknown'
    props=nodes[0].get('properties',{})
    if props.get('device.class')=='monitor' or nodes[0].get('name','').endswith('.monitor'):return 'unknown'
    if target=='microphone' or target.startswith('input:'):return 'microphone'
    active=nodes[0].get('active_port')
    port=active if isinstance(active,dict) else next((p for p in nodes[0].get('ports',[]) if p.get('name')==active),{})
    values=[port.get('type',''),props.get('device.form_factor',''),props.get('device.icon_name','')]
    for value in values:
        value=str(value).lower().replace('_','-')
        if value in ('headphones','headphone','headset','audio-headphones','audio-headset','audio-headphones-bluetooth','audio-headset-bluetooth'):return 'headphones'
        if value in ('speaker','speakers','audio-speakers','audio-speakers-bluetooth'):return 'speaker'
    return 'unknown'

def read(targets,inventory=None):
    if len(targets)>13:raise ValueError('Too many targets')
    snapshot=Snapshot(inventory);result=[]
    for target in targets:
        try:
            if target=='system':
                import system_sounds
                if target not in snapshot.cache:snapshot.cache[target]=system_sounds.read()
                result.append(snapshot.cache[target]);continue
            nodes=snapshot.nodes(target)[1]
            value=state(nodes)
            if value is not None:value['icon']=device_icon(target,nodes)
            if value is not None and target.startswith(('output:','input:')):
                try:value['active']=nodes[0]['name']==snapshot.info()['default_sink_name' if target.startswith('output:') else 'default_source_name']
                except (ValueError,KeyError,subprocess.SubprocessError):pass
            result.append(value)
        except (ValueError,KeyError,subprocess.SubprocessError):result.append(None)
    return result

def execute(action):
    target=action['target'];validate(target)
    if action['type']=='audio_select':
        if not target.startswith(('output:','input:')):raise ValueError('Choose an output or input device')
        kind,nodes=Snapshot().nodes(target)
        if not nodes:raise ValueError('Device unavailable')
        command('set-default-sink' if kind=='sinks' else 'set-default-source',nodes[0]['name'])
        return
    if target=='system':
        import system_sounds
        system_sounds.execute(action);return
    kind,nodes=Snapshot().nodes(target)
    if not nodes:raise ValueError('Audio target unavailable')
    if len(nodes)>MAX_APP_STREAMS:raise ValueError('Too many application streams')
    suffix={'sinks':'sink','sources':'source','sink-inputs':'sink-input'}[kind]
    if action['type']=='audio_adjust':
        percent=action['percent']
        if type(percent) is not int or not 0<abs(percent)<=20:raise ValueError('Invalid volume step')
        for node in nodes:
            value=state([node])
            if value is None:raise ValueError('Volume unavailable')
            amount=max(0,min(100,value['percent']+percent))
            command('set-'+suffix+'-volume',str(node['index']),str(amount)+'%')
    elif action['type']=='audio_mute':
        # Mixed states become muted together; never invert each stream independently.
        value='0' if all(node.get('mute',False) for node in nodes) else '1'
        for node in nodes:command('set-'+suffix+'-mute',str(node['index']),value)
    else:raise ValueError('Unsupported audio action')

def serve_read(source, output):
    from audio_inventory import Inventory
    inventory=Inventory()
    try:serve_cached_read(source,output,inventory)
    finally:inventory.close()

def serve_cached_read(source, output, inventory):
    """Bounded requests; subscriptions invalidate the read-only inventory."""
    while True:
        line=source.readline(8193)
        if not line:return
        if len(line)>8192 or not line.endswith('\n'):return
        try:
            targets=json.loads(line)
            if not isinstance(targets,list) or len(targets)>13:raise ValueError('Invalid targets')
            for target in targets:validate(target)
            result=read(targets,inventory)
        except Exception:
            result=None
        output.write(json.dumps(result)+'\n');output.flush()

def action_error(error):
    if isinstance(error,subprocess.TimeoutExpired):return 'timeout'
    if str(error) in ('Device unavailable','Audio target unavailable'):return 'unavailable'
    if str(error) in ('Volume unavailable','Too many application streams','Unsupported audio action'):return 'unsupported'
    return 'failed'

def serve_execute(source, output):
    """Sequential bounded actions, resolving fresh nodes for every request.

    No inventory cache, listener, retries or unsolicited output. A lost reply
    does not tell the caller whether a mutation happened, so it must not replay.
    """
    while True:
        line=source.readline(8193)
        if not line:return
        if len(line)>8192 or not line.endswith('\n'):return
        try:
            action=json.loads(line)
            if not isinstance(action,dict):raise ValueError('Invalid audio action')
            kind=action.get('type')
            fields={'type','target','percent'} if kind=='audio_adjust' else {'type','target'}
            if kind not in ('audio_adjust','audio_mute','audio_select') or set(action)!=fields:raise ValueError('Invalid audio action')
            execute(action)
            result={'status':'ok'}
        except Exception as error:
            result={'status':'error','code':action_error(error)}
        output.write(json.dumps(result)+'\n');output.flush()

if __name__=='__main__':
    try:
        if sys.argv[1]=='serve-read':serve_read(sys.stdin,sys.stdout)
        elif sys.argv[1]=='serve-execute':serve_execute(sys.stdin,sys.stdout)
        elif sys.argv[1]=='serve-shared':
            from shared_audio_native import serve
            serve(sys.stdin,sys.stdout)
        elif sys.argv[1]=='read':print(json.dumps(read(json.loads(sys.argv[2]))))
        elif sys.argv[1]=='execute':execute(json.loads(sys.argv[2]))
        else:raise ValueError('Unsupported operation')
    except subprocess.TimeoutExpired:sys.exit(4)
    except Exception as error:sys.exit(2 if str(error) in ('Device unavailable','Audio target unavailable') else 3 if str(error) in ('Volume unavailable','Too many application streams','Unsupported audio action') else 1)
