import unittest
from itertools import permutations, product

from experiments.machines import boolean_program as logic
from experiments.machines import clean_lab
from experiments.machines import clean_machine as cm
from experiments.machines import five_bits as five
from experiments.machines import five_frames
from experiments.machines import gap_machine as gap
from experiments.machines import move_code
from experiments.machines import phase_machine as phase
from experiments.machines import small_machine as small
from experiments.matter.formation import prepare
from experiments.matter.inverter import frames


class Formulas(unittest.TestCase):
    def test_expression(self):
        for text in ('A','!A','!!!B','A & B','A ^ A','!A & B ^ C | D',
                     '!(A | B) ^ (!C & D)','A & (!B | (C ^ D))'):
            tree = logic.parse(text)
            p = logic.compile_formula(text)
            names,t = logic.truth_table(tree)
            d,n = logic.dimensions(logic.binary_tree(tree))
            self.assertEqual(len(p),n)
            self.assertLessEqual(n,4**d)
            self.assertEqual(set(x.name for x in p),set(names))
            for x in p:
                self.assertTrue(logic.cycle5(cm.compose(logic.inverse(x.zero),x.one)))
            for i,bits in enumerate(product((0,1),repeat=len(names))):
                a = dict(zip(names,bits))
                expected = logic.TARGET if t[i]=='1' else cm.ID
                self.assertEqual(logic.evaluate(p,a),expected)
                self.assertEqual(logic.evaluate(logic.reverse(p),a),logic.inverse(expected))
            five.check_program(names,t,p)
        self.assertEqual(logic.truth_table(logic.parse('!A & B ^ C | D')),
                         logic.truth_table(logic.parse('(((!A) & B) ^ C) | D')))
        self.assertEqual(len(logic.commutators()),24)

    def test_vacancies(self):
        self.assertEqual(logic.limits()[-4:],(128,192,624,0))
        pairs = logic.codebook()
        self.assertEqual(len(pairs),2880)
        for (f,g),(s,t) in pairs.items():
            self.assertEqual(sum(a!=b for a,b in zip(s,t)),4)
            self.assertEqual((gap.table(s),gap.table(t)),(f,g))
        p = logic.compile_formula('!A')
        s,t = (logic.launch(p,{'A':v},'gaps') for v in (0,1))
        self.assertEqual(sum(a!=b for a,b in zip(s,t)),8)
        self.assertEqual(prepare(s),('',[len(s)//2-1]))
        self.assertEqual(prepare(t),('',[]))

    def test_raw_logical_program(self):
        program = logic.compile_formula('A & !B')
        for a,b in product((0,1),repeat=2):
            assignment = dict(A=a,B=b)
            row = logic.launch(program,assignment)
            self.assertEqual((len(row),row.count('1')),(1020,165))
            for h,F in enumerate(frames(row,len(row))):
                if h<len(row):
                    self.assertNotIn(-1,F)
            self.assertEqual(F,{-1:1} if a and not b else {})
            slots = phase.compile_program(f[:6] for f in logic.instructions(program,assignment))
            self.assertEqual(logic.launch(program,assignment,'phase'),phase.horizontal(slots,0)[0])
            self.assertEqual(phase.arrival(slots,0),len(slots)*78+int(a and not b))

    def test_single_read(self):
        for m in ['00000000','ffffffff','aaaaaaaa','12345678',*five.HARD]:
            t = five.from_hex(m)
            optimum,order = five.optimum('ABCDE',t)
            self.assertEqual(max(five.profile('ABCDE',t,order)),optimum)
            best = min(max(five.profile('ABCDE',t,p)) for p in permutations('ABCDE'))
            self.assertEqual(best,optimum)
            program = five.short('ABCDE',t)
            self.assertEqual(len(program),5+(optimum>7))
            levels = five.check_program('ABCDE',t,program)
            self.assertLessEqual(max(levels),7)
            if optimum<=7:
                self.assertEqual(max(levels),optimum)
            else:
                with self.assertRaises(ValueError):
                    five.once('ABCDE',t)
        self.assertEqual(len(set(five_frames.tables())),8064)

    def test_two_repeats(self):
        for m,width,count in zip((*five.HARD,five.RING),(5,4,5,5),(7,6,7,7)):
            t = five.from_hex(m)
            self.assertEqual(five.optimum('ABCDE',t)[0],8)
            a,b = five.repeat('ABCDE',t),five.four('ABCDE',t)
            self.assertEqual(max(five.check_program('ABCDE',t,a)),width)
            self.assertEqual(max(five.check_program('ABCDE',t,b)),4)
            self.assertEqual(len(b),count)
            for capacity,p in ((7,a),(5,a),(4,b)):
                template = five_frames.template(p,capacity)
                for x,bits in enumerate(product('01',repeat=5)):
                    assignment = dict(zip('ABCDE',bits))
                    row = five_frames.expand(template,assignment)
                    d = clean_lab.experiment(mode='five',mask=m,bits=''.join(bits),capacity=capacity)
                    self.assertEqual(d['seed'],row)
                    self.assertEqual(d['answer'],int(t[x]))
                    self.assertEqual(d['labels'],capacity)
                    self.assertTrue(all(step['state']<capacity for step in d['steps']))
                    if capacity<7:
                        self.assertEqual(len(d['steps']),len(p))

    def test_geometry(self):
        self.assertEqual(five.geometry(),((0,8,7),(8,0,1),(7,1,0)))
        for i,m in enumerate(five.HARD,1):
            self.assertEqual(five.extreme(five.from_hex(m)),i)
        self.assertEqual(five.extreme(five.from_hex('71234567')),0)

    def test_ring(self):
        for x,t in enumerate(five.from_hex(five.RING)):
            w = f'{x:05b}'
            self.assertEqual(str(five.ring(w)),t)
            self.assertEqual(five.ring(w),five.ring(w[1:]+w[:1]))
            self.assertEqual(five.ring(w),five.ring(w[::-1]))
        for m in (five.RING,five.HARD[0]):
            self.assertEqual(set(five.neighbors(m)),{7})
        for m in five.HARD[1:]:
            self.assertEqual(five.neighbors(m),tuple(7+(i==9) for i in range(32)))
        self.assertEqual(int(five.HARD[1],16)^int(five.HARD[2],16),1<<9)

    def test_invalid(self):
        for s in ('','X + Y','a','!!','B |','(A','A B','AA','A & | B',1,None):
            with self.assertRaises(ValueError):
                logic.parse(s)
        for s in ('','not hex!','1234567','1234567z',None):
            with self.assertRaises(ValueError):
                five.from_hex(s)
        with self.assertRaises(ValueError):
            logic.compile_tree('A',cm.ID)
        with self.assertRaises(ValueError):
            five.once('AB','0110','AA')
        with self.assertRaises(ValueError):
            five.four('AB','0110')
        for n in (6,3,True,'4'):
            with self.assertRaises(ValueError):
                clean_lab.experiment(mode='five',capacity=n)


class Sections(unittest.TestCase):
    def test_short_sections(self):
        self.assertEqual(small.certificate(),{2:(4,3,3),3:(27,8,8),4:(256,9,9),5:(3125,13,13)})
        for n in small.SHAPES:
            commands = [cm.ID[1:n]+'0','1'+'0'*(n-1)]
            for i in range(n):
                self.assertEqual(small.check(n,commands,i),int(i==n-1))
            self.assertEqual(small.check(n,commands[:1],n-2,False),n-1)
        with self.assertRaises(ValueError):
            small.horizontal(3,['333'])
        with self.assertRaises(ValueError):
            small.horizontal(2,['00'],2)

    def test_fixed_binary_flow(self):
        self.assertTrue(small.spatial_certificate())
        for letters in product(small.SPACE,repeat=3):
            for i in (0,1):
                row = small.spatial(letters,i)
                value = i
                for f in letters:
                    value = int(f[value])
                self.assertEqual((len(row),row.count('1')),(286,59))
                self.assertEqual(prepare(row),('',[142] if value else []))

    def test_packed(self):
        self.assertEqual(gap.widths(),((26,27,27,27),(26,27,27,27),(23,24,24,24)))
        for w in ('','00','210021021002','2002220','10210'):
            for i in (0,1,6):
                row,u,m = gap.packed(w,i)
                goal = cm.expected(row,u,m,int(gap.table(w)[i]))
                self.assertEqual(prepare(row),('',[(x-1+len(row))//2 for x in sorted(goal)]))

    def test_moving_a_command(self):
        self.assertEqual(move_code.certificate(),(6,10,6,9,5,4,13))
        choices = set()
        for modes in map(''.join,product('ST',repeat=3)):
            row,u,n = move_code.horizontal('102',modes,6)
            self.assertEqual((len(row),row.count('1')),(1504,262))
            goal = cm.expected(row,u,n,int(gap.table('102')[6]))
            self.assertEqual(prepare(row),('',[(x-1+len(row))//2 for x in sorted(goal)]))
            choices.add(row)
        # 0 has identical encodings in both modes.
        self.assertEqual(len(choices),4)
        with self.assertRaises(ValueError):
            move_code.horizontal('01','S')


if __name__ == '__main__':
    unittest.main()
