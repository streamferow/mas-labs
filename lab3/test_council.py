"""Проверка исходных реплик и инвариантов на приложенной серии."""
import unittest
import main
from council import *

class TestCouncil(unittest.TestCase):
    def test_inputs(self):
        cases=tasks()
        self.assertEqual(cases,read(ROOT/'tasks.json'))
        for t in cases:
            self.assertEqual(t['totals'].count(max(t['totals'])),1)
            self.assertEqual(t['answer'],OPTIONS[t['totals'].index(max(t['totals']))])
            first=group(ROOT/'data',t,'initial')
            for i,m in enumerate(first):
                self.assertEqual(m['prompt'],prompt_for(t,i))
                self.assertEqual(m['model'],MODELS[i])
            for mode in MODES:
                for i,m in enumerate(group(ROOT/'data',t,mode)):
                    senders=peers(t,i,mode)
                    self.assertNotIn(i,senders)
                    self.assertEqual(len(set(senders)),2 if mode=='sparse' else 3)
                    self.assertEqual(m['prompt'],prompt_for(t,i,[packet(t,first[j]) for j in senders]))
        for file in (ROOT/'data').glob('*.json'):
            m=read(file)
            self.assertIn(m['vote'],list(OPTIONS))
            self.assertGreater(m['tokens'],0)
            self.assertGreaterEqual(m['cost'],0)

    def test_tie(self):
        self.assertEqual(decide('AABB',1),'B')
        self.assertEqual(decide('????'),'?')
        self.assertEqual(decide('BBBA',0),'B')

    def test_results(self):
        trace=read(ROOT/'trace.json')
        for r in trace:
            self.assertEqual(r['correct'],int(r['answer']==r['truth']))
        self.assertEqual(len(trace),3*N)
        for r in trace:
            seats=r['seats'].split()
            self.assertLessEqual(len(seats),2)
            self.assertEqual(len(seats),len(set(seats)))
            self.assertEqual(r['calls'],4+len(seats))
            if r['mode']!='fixed':
                self.assertLessEqual(max(r['assigned'])-min(r['assigned']),1)
        reviews=[dict(agent=i,vote='B') for i in (2,3)]
        self.assertEqual(main.resolve([dict(vote='A')]*4,reviews,0,True)[0],'B')
        self.assertEqual(main.resolve([dict(vote='A')]*4,reviews,0,False)[0],'A')
MODES=['full']
if __name__=='__main__':
    unittest.main()
