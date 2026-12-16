"""R215–218. Three observers sharing one reversible tape and a fixed queue."""
from itertools import product
from functools import lru_cache
import json

from experiments.paths import DATA_DIR, TRIALS
from experiments.logic import fibonacci as fib
from experiments.observers import inheritance as h
from experiments.logic.tape_rules import splice

DATA = TRIALS / 'lineage_trials.json'
CATALOG = DATA_DIR / 'lineage_catalog.json'
POLICIES = ('trust','origin','always')
STEPS = 3*h.HALF
TICK = h.TICK
PLAN = 2*h.HALF+10
ANSWER = PLAN+4
REG = h.REG+(('post.',6),('third.',4),('thirdTry.',1),('last.',4))


def key(a,b,minus,change,audit,late,policy,damage):
    return h.word(a,b,minus,change,audit,late,POLICIES.index(policy),
                  2 if damage is None else damage)


def post_book():
    """Law, two parity bits, independent verification, damage upstream."""
    return {h.word(p,m,a,b,blind,active,broken):
            h.word(p,m,a,b,not blind or active,broken)
            for p,m,a,b,blind,active,broken in product(range(2),repeat=7)}


def choice_book():
    return {h.word(blind,verified,origin,always):
            h.word(blind and (always or (origin and not verified)))
            for blind,verified,origin,always in product(range(2),repeat=4)}


class Lineage(h.Inheritance):
    steps = STEPS
    reg = REG

    def extend(self,g,install):
        # A second pulse on the original control ring arrives one window later.
        offset = self.span-h.HALF*TICK
        self.late = (f'change.{offset-1}',f'change.{offset}')
        self.policy = {name:h.ring(g,name,TICK) for name in POLICIES[1:]}

        def post(d,t):
            ns,i = (('end.',0),('end.',1),('mail.',2),('mail.',3),
                    ('new.',0),('try.',0),('end.',3))[d]
            return h.rail(ns,i,t,self.span)

        install('post.',post_book(),35*TICK+410,post)

        def fresh(d,t):
            if d<2:
                return h.rail('post.',d+2,t)
            return self.banks[0][2](1,t-(36+d-2)*TICK)

        install('third.',h.fresh_book(),(PLAN-1)*TICK+310,fresh)

        def choice(d,t):
            if d==0:
                return h.rail('third.',0,t)
            if d==1:
                return h.rail('post.',4,t)
            return f'{POLICIES[d-1]}.{t%TICK}'

        install('thirdTry.',choice_book(),(PLAN-1)*TICK+500,choice,(0,))
        for step,phase in ((PLAN,24),(PLAN+6,29)):
            def actuator(lane,t):
                if lane=='probe':
                    return h.rail('thirdTry.',0,step*TICK+t,self.span)
                return f'0:{lane}.{t}'
            splice(g,actuator,f'poke{step}.',phase,'probe',(fib.A,fib.A+1),write=True)

        def judge(d,t):
            if d<4:
                return h.rail('third.',d,t)
            if d==4:
                return h.rail('thirdTry.',0,t,self.span)
            if d<7:
                return h.rail('post.',d-5,t)
            return self.banks[0][2](1,t-(PLAN+1+d-7)*TICK)

        install('last.',h.conclusion_book(),(ANSWER-1)*TICK+70,judge)

    def start(self,a,b,minus,change,audit,late,policy,damage=None,fault=None):
        if type(late) is not bool or policy not in POLICIES:
            raise ValueError('Проверьте режим третьего наблюдателя.')
        q = super().start(a,b,minus,change,audit,damage,fault)
        if late:
            q.append(self.late)
        if policy!='trust':
            q.append(self.policy[policy])
        return q


@lru_cache(maxsize=1)
def catalog():
    return json.loads(CATALOG.read_text(encoding='utf-8'))


def experiment(a,b,minus,change,audit,late,policy,damage=None,fault=None):
    """Replay a verified row. At most one read changes, never the chosen actions."""
    if (any(type(x) is not int or not 0<=x<4 for x in (a,b))
            or any(type(x) is not bool for x in (minus,change,audit,late))
            or policy not in POLICIES
            or damage is not None and (type(damage) is not int or damage not in (0,1))
            or fault is not None and (type(fault) is not int or not 0<=fault<72)):
        raise ValueError('Проверьте параметры цепочки.')
    path,words,record = catalog()[key(a,b,minus,change,audit,late,policy,damage)]
    if fault is not None:
        record = record[:fault]+str(1-int(record[fault]))+record[fault+1:]
    plan,old,mail,new,retry,answer,post,third,active,last = words
    return dict(a=a,b=b,minus=minus,change=change,audit=audit,late=late,policy=policy,
                damage=damage,fault=fault,high=record[:54],low=record[54:],
                tape=[(a,b)]+[(int(x),int(y)) for x,y in zip(path[::2],path[1::2])],
                answers=[old,answer[:2],last[:2]],probes=[plan[0]=='1',retry=='1',active=='1'],
                blind=[plan[0]=='1',new[0]=='1',third[0]=='1'],mail=mail,post=post,
                disagreement=last[2]=='1')
