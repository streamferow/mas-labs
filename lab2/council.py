"""Общий протокол совета. Только стандартная библиотека Python 3.10+."""
import csv
import json
import os
import random
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parent
MODELS = ['deepseek/deepseek-v4-flash', 'qwen/qwen3-30b-a3b-instruct-2507',
          'google/gemma-3-12b-it', 'mistralai/mistral-small-3.2-24b-instruct']
ROLES = ['транспорт', 'экономичность', 'безопасность', 'вместимость']
OPTIONS = 'ABCD'
IDS = range(4)
N = 24

def tasks():
    """Четыре площадки, чем выше оценка, тем лучше."""
    rng = random.Random(1926)
    cases = []
    while len(cases) < N:
        rows = [rng.sample(range(1, 10), 4) for _ in IDS]
        totals = list(map(sum, zip(*rows)))
        if totals.count(max(totals)) == 1 and len({r.index(max(r)) for r in rows}) >= 3:
            cases.append(dict(id=len(cases)+1, rows=rows, totals=totals,
                              answer=OPTIONS[totals.index(max(totals))]))
    return cases

def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf8')

def read(path):
    return json.loads(path.read_text(encoding='utf8'))

def table(path, rows):
    with path.open('w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def key():
    if os.getenv('OPENROUTER_API_KEY'):
        return os.environ['OPENROUTER_API_KEY']
    for path in [ROOT/'.env', ROOT.parent/'.env', Path.home()/'.env']:
        if path.exists():
            for line in path.read_text().splitlines():
                if line.startswith('OPENROUTER_API_KEY='):
                    return line.split('=',1)[1].strip().strip('"\'')
    raise RuntimeError('Задайте OPENROUTER_API_KEY')

def ask(i, prompt):
    body = dict(model=MODELS[i], temperature=0, max_tokens=180,
                messages=[dict(role='user',content=prompt)])
    if i == 0:
        body['reasoning'] = {'enabled':False}
    req = Request('https://openrouter.ai/api/v1/chat/completions', json.dumps(body).encode(),
                  {'Authorization':'Bearer '+key(), 'Content-Type':'application/json'})
    for attempt in range(3):
        start = time.perf_counter()
        try:
            with urlopen(req, timeout=60) as response:
                data = json.load(response)
            duration = time.perf_counter()-start
            msg = data['choices'][0]['message']['content'].strip()
            usage = data['usage']
            match = re.match(r'^[\s*#`]*(?:ответ\s*[:—-]?\s*)?([ABCDАВСД])\b', msg, re.I)
            vote = match[1].upper().translate(str.maketrans('АВСД','ABCD')) if match else '?'
            return dict(agent=i, model=data['model'], provider=data.get('provider'), vote=vote,
                        text=msg, seconds=round(duration,4), cost=usage['cost'],
                        tokens=usage['total_tokens'], attempts=attempt+1)
        except HTTPError as e:
            if e.code not in (408,429,500,502,503,504): raise
        except (OSError, KeyError, AttributeError, IndexError):
            pass
        time.sleep(2**attempt)
    raise RuntimeError(f'Нет ответа от {MODELS[i]}')

def prompt_for(t, i, packets=None):
    s = (f'Вы эксперт по критерию «{ROLES[i]}». Совет выбирает одну площадку для фестиваля. '
         f'Ваши баллы в порядке A B C D: {t["rows"][i]}. Больше — лучше. ')
    if packets is None:
        s += 'Предложите лидера по вашему критерию и обоснуйте оценками.'
    else:
        s += ('Второй тур. Ваша задача — выбрать максимум суммы по доступным критериям, '
              'включая свой, с равными весами. При равенстве выберите первую букву. '
              'Учитывайте каждую полученную строку один раз. Обсудите возражения, '
              'укажите суммы и кратко объясните согласие или смену позиции.\n')
        for p in packets:
            s += f'{ROLES[p["agent"]]} A B C D: {p["row"]}. Мнение: {p["text"]}\n'
    return s+'\nФормат: сначала одна латинская буква A, B, C или D, затем пробел и до 30 слов объяснения на русском. Без Markdown.'

def packet(t, msg):
    i = msg['agent']
    return dict(agent=i, row=t['rows'][i], text=msg['text'])

def peers(t, i, mode):
    others = [j for j in IDS if j != i]
    if mode == 'sparse':
        return random.Random(100*t['id']+i).sample(others, 2)
    return others

def execute(folder, jobs):
    """Одна запись на запрос. Продолжение прерванного опыта без повторной оплаты."""
    folder.mkdir(parents=True,exist_ok=True)
    def worker(job):
        name,i,prompt = job
        path = folder/(name+'.json')
        if path.exists():
            if read(path)['prompt'] != prompt:
                raise ValueError('Изменились условия. Используйте новую папку запуска.')
            return
        result = ask(i,prompt)
        write_json(path.with_suffix('.tmp'),dict(prompt=prompt,**result))
        path.with_suffix('.tmp').replace(path)
        print(name,result['vote'],flush=True)
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(worker,jobs))

def group(folder,t,mode):
    return [read(folder/f'{t["id"]:02}_{mode}_{i}.json') for i in IDS]

def collect(folder, cases, modes):
    execute(folder,[(f'{t["id"]:02}_initial_{i}',i,prompt_for(t,i)) for t in cases for i in IDS])
    jobs=[]
    for t in cases:
        first=group(folder,t,'initial')
        for mode in modes:
            for i in IDS:
                packets=[packet(t,first[j]) for j in peers(t,i,mode)]
                jobs.append((f'{t["id"]:02}_{mode}_{i}',i,prompt_for(t,i,packets)))
    execute(folder,jobs)

def decide(votes, offset=0):
    counts=Counter(x for x in votes if x in OPTIONS)
    if not counts:
        return '?'
    order=OPTIONS[offset%4:]+OPTIONS[:offset%4]
    return max(order,key=lambda x:counts[x])

def metrics(t, mode, first, second, final, messages):
    calls=first+second
    votes=''.join(m['vote'] for m in final)
    answer=decide(votes,t['id']-1)
    return dict(case=t['id'],mode=mode,truth=t['answer'],votes=votes,answer=answer,
                correct=int(answer==t['answer']),messages=messages,calls=len(calls),
                tokens=sum(m['tokens'] for m in calls),usd=round(sum(m['cost'] for m in calls),9),
                seconds=round(sum(m['seconds'] for m in calls),4),
                parallel=round(sum(max((m['seconds'] for m in g),default=0) for g in [first,second]),4))
