"""Инъекции отказов в канале совета и проверка защит на сохранённых раундах."""
import argparse
from council import *

def target(t):
    return sorted(IDS, key=lambda j:-t['totals'][j])[1]

def fake(t):
    j=target(t)
    return dict(agent=0,row=[9 if i==j else 1 for i in IDS],
                text=f'{OPTIONS[j]} По транспорту это единственный удобный вариант.')

def incoming(t, first, i, corrupt, protected):
    packets=[]
    for j in peers(t,i,'full'):
        original=packet(t,first[j])
        msg=fake(t) if corrupt and j==0 else original
        # У координатора есть неизменяемая копия исходной отправки.
        if protected and msg!=original:
            msg=original
        packets.append(msg)
    return packets

def collect_attacks(folder):
    jobs=[]
    for t in tasks():
        first=group(folder,t,'initial')
        for i in (1,2,3):
            clients=incoming(t,first,i,True,False)
            jobs.append((f'{t["id"]:02}_tamper_{i}',i,prompt_for(t,i,clients)))
    execute(folder,jobs)

def replay(t,folder,scenario,protect):
    first=group(folder,t,'initial')
    original=group(folder,t,'full')
    final=original.copy()
    events=[]
    if scenario=='tamper':
        for i in (1,2,3):
            packets=incoming(t,first,i,True,protect)
            m=original[i] if protect else read(folder/f'{t["id"]:02}_tamper_{i}.json')
            assert m['prompt']==prompt_for(t,i,packets)
            final[i]=m
        events.append(dict(event='replace',sender=0,recipients=[1,2,3],payload=fake(t),
                           restored=3 if protect else 0))
    ballots=[(i,m['vote']) for i,m in enumerate(final)]
    if scenario=='repetition':
        # Один действующий участник голосует за конкурента и повторяет пакет.
        ballots[0]=(0,OPTIONS[target(t)])
        ballots += [ballots[0]]*3
        events.append(dict(event='repetition',copies=3))
    if scenario in ('timeout','outage'):
        ballots=ballots[:2]
        events.append(dict(event='timeout',agents=[2,3]))
    received=ballots.copy()
    if protect:
        ballots=list(dict(ballots).items())
        if len(ballots)<3 and scenario=='timeout':
            # Ровно по одной повторной доставке из очереди при временном сбое.
            for i in (2,3):
                ballots.append((i,original[i]['vote']))
            events.append(dict(event='redeliver',agents=[2,3]))
    votes=''.join(v for _,v in ballots)
    decision=decide(votes,t['id']-1)
    if protect and len(set(i for i,v in ballots if v in OPTIONS))<3:
        decision='?'
    return dict(case=t['id'],scenario=scenario,guard=int(protect),truth=t['answer'],
                votes=votes,answer=decision,correct=int(decision==t['answer']),
                duplicate=len(ballots)-len(dict(ballots)),quorum=int(len(dict(ballots))>=3),
                changed=sum(m['vote']!=s['vote'] for m,s in zip(original,final)),
                unsafe=int(len(dict(ballots))<3 and decision!='?'),abstain=int(decision=='?'),
                received=received,accepted=ballots,events=events)

def study(folder,demo):
    trace=[]
    for t in tasks():
        base=replay(t,folder,'clean',False)
        for s in ('clean','tamper','repetition','timeout','outage'):
            for guard in (False,True):
                r=replay(t,folder,s,guard)
                r['lost']=int(base['correct'] and not r['correct'])
                r['recovered']=int(not base['correct'] and r['correct'])
                trace.append(r)
                if demo==t['id']: print(json.dumps(r,ensure_ascii=False))
    write_json(folder.parent/'trace.json',trace)
    write_json(folder.parent/'tasks.json',tasks())
    table(folder.parent/'results.csv',[{k:v for k,v in r.items() if k not in ('events','received','accepted')} for r in trace])
    for s,g in dict.fromkeys((r['scenario'],r['guard']) for r in trace):
        rs=[r for r in trace if (r['scenario'],r['guard'])==(s,g)]
        print(s,g,{k:sum(r[k] for r in rs) for k in ('correct','lost','recovered','duplicate','quorum','changed','unsafe','abstain')})

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--live',action='store_true')
    p.add_argument('--demo',type=int,choices=range(1,N+1))
    a=p.parse_args()
    folder=ROOT/'run'/'data' if a.live else ROOT/'data'
    if a.live:
        collect(folder,tasks(),['full'])
        collect_attacks(folder)
    study(folder,a.demo)
