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
        self.assertEqual(len(trace),10*N)
        for r in trace:
            if r['guard']:
                self.assertEqual(r['duplicate']+r['unsafe'],0)
                self.assertEqual(r['abstain'],int(r['scenario']=='outage'))
            if r['scenario']=='tamper' and r['guard']:
                self.assertEqual(r['changed'],0)
        for t in tasks():
            for guard in (False,True):
                main.replay(t,ROOT/'data','tamper',guard)
MODES=['full']
if __name__=='__main__':
    unittest.main()
