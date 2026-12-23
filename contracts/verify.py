"""Contrôles documentaires seulement. Python 3.12 et jsonschema avec prise en charge des formats."""
from pathlib import Path
from datetime import datetime,timedelta
import json
from jsonschema import Draft202012Validator, FormatChecker
p=Path(__file__).parent
def read(x):
    return json.loads((p/(x+'.json')).read_text(encoding='utf-8'))
def require(valid,msg):
    if not valid:
        raise ValueError(msg)
def spec(name):
    schema=read(name+'.schema')
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema,format_checker=FormatChecker())
V,D=spec('observation'),spec('decision')
def dt(v):
    return datetime.fromisoformat(v.replace('Z','+00:00'))
o=read('observations.exemples')
for ev in o:
    V.validate(ev)
    require(dt(ev['observed_at'])<dt(ev['expires_at']),'Validité de la mesure')
dec=read('decisions.exemples')
d=read('../fixtures/aero-demo-v1')
edges={e['id']:e for e in d['edges']}
flights={f['id']:f for f in d['flights']}
for item in dec:
    D.validate(item)
    require(dt(item['valid_until'])>dt(item['as_of']),'Validité de la réponse')
    require(item['graph_version']==d['graph_version'] and item['dataset']==d['dataset'],'Version du plan')
    if item['decision']!='GUIDE':
        continue
    r=item['payload']
    f=flights[r['flight_id']]
    require(f['gate_id']==r['gate_id']==r['node_ids'][-1],'Porte')
    require(f['boarding_at']==r['boarding_at'],'Horaire')
    require(r['node_ids'][0]==d['origin'] and len(r['node_ids'])==len(r['edge_ids'])+1,'Origine et taille')
    duration=0
    for a,b,eid in zip(r['node_ids'],r['node_ids'][1:],r['edge_ids']):
        e=edges[eid]
        require(e['origin']==a and e['destination']==b,'Continuité des arcs')
        duration+=e['minutes']
    if r['advice']=='PAUSE_SELECTED':
        require('poi.cafe' in r['node_ids'],'Lieu de pause')
        duration+=d['pause_min']
    require(r['duration_min']==duration,'Durée')
    require(dt(r['arrival_at'])==dt(item['as_of'])+timedelta(minutes=duration),'Arrivée')
    require((dt(f['boarding_at'])-dt(r['arrival_at'])).total_seconds()==60*(r['margin_min']+d['reserve_min']),'Marge')
bad=[(V,dict(o[1],image='x')),(V,dict(o[1],session_id=None)),(V,dict(o[1],data=dict(code='RX102',frame_ids=[35,35]))),(V,dict(o[3],session_id='s.01')),(V,dict(o[3],type='ticket.read')),(D,dict(dec[-1],payload=dec[2]['payload'])),(D,dict(dec[0],gate='A01')),(D,dict(dec[2],mode='production'))]
for validator,case in bad:
    require(not validator.is_valid(case),'Exemple négatif accepté')
print(f'{len(o)} observations et {len(dec)} décisions conformes dont 4 parcours contrôlés. {len(bad)} exemples invalides rejetés.')
