import unittest

from experiments.machines import clean_lab
from experiments.machines import clean_machine as cm
from experiments.machines import clean_readout as meter
from experiments.machines import compact_machine as compact
from experiments.machines import gap_machine as gap
from experiments.machines import spatial_machine as spatial
from experiments.machines.eraser import fire
from experiments.matter.formation import prepare
from experiments.matter.inverter import frames
from experiments.matter.m_counter import block


class Machine(unittest.TestCase):
    def test_exact_powers(self):
        self.assertEqual(cm.certificate(),(354,108702,823543))
        self.assertEqual(compact.certificate(),(2636,823543))
        self.assertTrue(spatial.local())
        self.assertEqual(spatial.powers('S')[-2:],[823509,823543])
        self.assertEqual(spatial.powers('T')[-2:],[823543,823543])

    def test_gap_code(self):
        self.assertEqual(gap.local()[0],(13,15,9,13,9,20,12))
        self.assertEqual(gap.powers()[-4:],[(823129,823519),(823519,823543),
                                            (823541,823543),(823543,823543)])
        self.assertEqual(gap.table('0'*7),cm.ID)
        self.assertEqual(gap.table('2'*12),cm.ID)
        self.assertEqual(gap.table('1111000201200001000'),'0000000')
        for f in ('3444446','6444443'):
            self.assertIsNone(gap.route(f,24))
            self.assertEqual(len(gap.route(f,None)),22)
            self.assertEqual(gap.table(gap.route(f)),f)
            self.assertEqual(gap.check_row(gap.route(f),3),4)

    def test_compositions(self):
        for f in ('0123456','5432106','1234560','1000000','3444446','1111111','0006146',
                  '0525156','1204311','1040666'):
            for engine,n in ((cm,3),(compact,2)):
                p = engine.route(f)
                self.assertEqual(len(p),n)
                current = cm.ID
                for c in p:
                    current = cm.compose(current,c)
                self.assertEqual(current,f)
            for mode in ('S','T'):
                self.assertEqual(len(spatial.path(f,mode)),18)
                self.assertEqual(spatial.trace([f],mode,0)[-1][1],int(f[0]))
            for i in range(7):
                self.assertEqual(gap.trace(gap.route(f),i)[-1][1],int(f[i]))
        self.assertEqual(cm.trace(['0006146','1040666'],3)[-1][1],6)

    def test_spatial_switch(self):
        functions = ['0246135','6543210']
        rows = []
        for modes in ('SS','ST','TS','TT'):
            row,u,n = spatial.horizontal(functions,modes,4)
            self.assertEqual((len(row),row.count('1'),u,n),(4832,982,1219,1197))
            self.assertEqual(spatial.trace(functions,modes,4)[-1][1],5)
            self.assertEqual(prepare(row),('',[u+n-9+i for i,b in enumerate(cm.REPLIES[5])
                                               if b=='1']))
            rows.append(row)
        self.assertEqual(len(set(rows)),4)
        self.assertEqual(spatial.check_row(functions,'TS',4),5)

    def test_one_pulse(self):
        for f,i in [('1000000',0),('1000000',6),('1111111',3),('0000000',4)]:
            for engine,L,w in ((cm,398,65),(compact,300,45)):
                seed,u,n = engine.horizontal([f],i,True)
                self.assertEqual((len(seed),seed.count('1')),(L,w))
                hits = []
                for h,F in enumerate(frames(seed,L)):
                    if -1 in F:
                        hits.append(h)
                self.assertEqual(hits,[L] if f[i]=='1' else [])
                self.assertEqual(F,{-1:1} if f[i]=='1' else {})
            self.assertEqual(cm.check_row([f],i,True),int(f[i]))
        self.assertEqual(gap.check_row(gap.route('1111111'),2,True),1)

    def test_readout(self):
        self.assertTrue(meter.certificate())
        self.assertEqual(meter.characterize(meter.CLEAR[3])[:3],(60,3,25))
        self.assertEqual(meter.characterize(meter.ADAPT[True])[:2],(54,3))
        self.assertEqual(meter.characterize(meter.QUIET[3])[:3],(81,3,17))
        for table in (meter.CLEAR,meter.QUIET,meter.DECIDE,meter.BEFORE):
            for query,taps in table.values():
                for state in cm.STATES:
                    x,y = fire(state,query)
                    z,w = block(state+'0'*len(query),query)
                    self.assertEqual((x,y),(z.rstrip('0'),w))

    def test_lab(self):
        for scheme in ('gaps','compact','S','T'):
            data = clean_lab.experiment(mode='table',scheme=scheme,initial=6,reader='adaptive')
            self.assertEqual(data['answer'],6)
            self.assertEqual(data['query'],meter.ADAPT[True][0])
        for options in ({'mode':'five'}, {'mode':'formula'}, {'mode':'gaps','reader':'quiet'},
                        {'mode':'table','scheme':'compact','reader':'four'},
                        {'mode':'table','scheme':'S','reader':'three'}):
            d = clean_lab.experiment(**options)
            seed = d['seed']
            actual = {s['h']:(2*(d['epoch']+s['u'])-s['h'],1 if s['state']==0 else 2)
                      for s in d['steps']}
            observed = []
            for h,F in enumerate(frames(seed,len(seed))):
                if h in actual:
                    x,c = actual[h]
                    self.assertEqual(F[x],c)
                if -1 in F:
                    observed.append(h)
            y = d['replies'][d['answer']]['output']
            self.assertEqual(observed,[len(seed)-2*(len(y)-1-j) for j,c in enumerate(y) if c=='1'])
            self.assertEqual(F,{h-len(seed)-1:1 for h in observed})

    def test_bounds(self):
        for f in ('','0'*6,'1234567','012345６',None,1,[]):
            for engine in (cm,compact,gap):
                with self.assertRaises(ValueError):
                    engine.route(f)
        for args in (dict(mode='other'),dict(initial=True),dict(initial=8),dict(holes=''),
                     dict(holes='1'*26),dict(holes='0123'),dict(reader='none'),
                     dict(mode='table',scheme='bad'),dict(mode='formula',formula='!F'),
                     dict(mode='formula',formula='A & (B'),dict(mode='five',mask='x'),
                     dict(mode='formula',formula='A & B & C & D',compiler='barrington')):
            with self.assertRaises(ValueError):
                clean_lab.experiment(**args)
        with self.assertRaises(ValueError):
            gap.route(cm.ID,26)
        with self.assertRaises(ValueError):
            spatial.path(cm.ID,[])


if __name__ == '__main__':
    unittest.main()
