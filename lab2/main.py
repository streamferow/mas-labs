"""Координация экспертного совета."""
from council import *
import argparse

def study(folder, demo=None):
    results,trace=[],[]
    for t in tasks():
        first=group(folder,t,'initial')
        for mode in ['independent','sparse','full']:
            second=[] if mode=='independent' else group(folder,t,mode)
            links={i:peers(t,i,mode) for i in IDS} if second else {}
            row=metrics(t,mode,first,second,second or first,sum(map(len,links.values())))
            row['changed']=sum(a['vote']!=b['vote'] for a,b in zip(first,second))
            row['unanimous']=int(len(set(row['votes']))==1)
            results.append(row)
            trace.append(dict(**row,senders=links,initial=[m['vote'] for m in first]))
            if demo==t['id']:
                print(mode, 'Источники по получателям:', links)
                for m in second or first:
                    print(ROLES[m['agent']],m['text'])
                print('Вердикт',row['answer'],'Суммы',t['totals'])
    table(folder.parent/'results.csv',results)
    write_json(folder.parent/'trace.json',trace)
    write_json(folder.parent/'tasks.json',tasks())
    for mode in ['independent','sparse','full']:
        rs=[r for r in results if r['mode']==mode]
        print(mode,{k:round(sum(r[k] for r in rs),6) for k in
                    ['correct','messages','calls','tokens','usd','seconds','parallel','changed','unanimous']})

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live',action='store_true',help='Запросить новую серию в run/')
    parser.add_argument('--demo',type=int,choices=range(1,N+1))
    args=parser.parse_args()
    folder=ROOT/'run'/'data' if args.live else ROOT/'data'
    if args.live:
        collect(folder,tasks(),['full','sparse'])
    study(folder,args.demo)
