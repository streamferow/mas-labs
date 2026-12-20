"""Конкурс заявок на две реплики и арбитраж совета."""
import argparse
from council import *

def allocate(first, used, fair, k):
    # При конфликте каждый эксперт предлагает отстаивать свой вариант.
    if len({m['vote'] for m in first})==1:
        return []
    if not fair:
        return [0,1]
    order=sorted(IDS,key=lambda i:(used[i],(i-k)%4))
    a=order[0]
    # При одинаковой нагрузке приоритет у противоположной позиции.
    b=min(order[1:],key=lambda i:(used[i],first[i]['vote']==first[a]['vote'],(i-k)%4))
    return [a,b]

def resolve(first, reviews, k, arbitration):
    votes=[m['vote'] for m in first]
    for m in reviews:
        votes[m['agent']]=m['vote']
    if arbitration and len(reviews)==2:
        a,b=reviews
        if a['vote']==b['vote'] and a['vote'] in OPTIONS:
            return a['vote'],'agreement'
    return decide(votes,k),'plurality'

def study(folder,demo):
    trace=[]
    for mode in ['fixed','balanced','balanced_agreement']:
        used=[0]*4
        for t in tasks():
            k=t['id']-1
            first=group(folder,t,'initial')
            seats=allocate(first,used,mode!='fixed',k)
            assert len(set(seats))==len(seats)<=2
            # Потенциальные ответы доступны для парного сравнения.
            # В решение попадают только реплики победителей конкурса.
            reviews=[read(folder/f'{k+1:02}_full_{i}.json') for i in seats]
            for i in seats: used[i]+=1
            winner,rule=resolve(first,reviews,k,mode=='balanced_agreement')
            final=first.copy()
            for m in reviews: final[m['agent']]=m
            r=metrics(t,mode,first,reviews,final,3*len(seats))
            r.update(answer=winner,correct=int(winner==t['answer']),rule=rule,
                     bids=''.join(m['vote'] for m in first),seats=' '.join(map(str,seats)),
                     responses=''.join(m['vote'] for m in reviews),
                     distinct=int(len({first[i]['vote'] for i in seats})>1),
                     violation=int(len(seats)>2 or len(set(seats))!=len(seats)),
                     regret=max(t['totals'])-t['totals'][OPTIONS.index(winner)] if winner in OPTIONS else None)
            trace.append(dict(**r,assigned=used.copy()))
            if demo==k+1:
                print(mode,r)
                for m in reviews: print(ROLES[m['agent']],m['text'])
        rs=[r for r in trace if r['mode']==mode]
        index=sum(used)**2/(4*sum(x*x for x in used)) if any(used) else None
        print(mode,used,index,{key:round(sum(r[key] for r in rs),7) for key in
                                  ('correct','distinct','regret','violation','usd','calls')},
              'согласие',sum(len(set(r['responses']))==1 for r in rs))
    write_json(folder.parent/'trace.json',trace)
    write_json(folder.parent/'tasks.json',tasks())
    table(folder.parent/'results.csv',[{k:v for k,v in r.items() if k!='assigned'} for r in trace])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--live',action='store_true',help='Собрать банк альтернативных реплик для сравнения')
    p.add_argument('--demo',type=int,choices=range(1,N+1))
    a=p.parse_args()
    folder=ROOT/'run'/'data' if a.live else ROOT/'data'
    if a.live: collect(folder,tasks(),['full'])
    study(folder,a.demo)
