"""Causal, receiver-local context. No simulator labels, scenario names, or sender IDs."""
import math
from dataclasses import dataclass
from enum import IntEnum

NS = 10**9
BASE = 0.9340061945816993
CARRY = 0.3709257730460682
NEAR_STOP = .2

class Action(IntEnum):
    ALLOW = 0
    REVIEW = 1
    QUARANTINE = 2


@dataclass(frozen=True, slots=True)
class Decision:
    action: Action
    reason: str
    age_ms: int | None


class Episode:
    """Use a given instance for one receiver. Only high scores can start or renew support."""
    def __init__(self, *, seconds=5, base=BASE, minimum=CARRY, hold=None):
        if not (0<seconds<=60 and 0<=minimum<=base<=1 and
                (hold is None or base<=hold<=1.01)):
            raise ValueError('Invalid decision parameters')
        self.horizon = int(seconds*NS)
        self.base,self.minimum,self.hold = base,minimum,hold
        self.state = {}
        self.last = -1
        self.sweep = 0

    def observe(self, alias, sent, received, speed, score):
        if not (math.isfinite(sent) and math.isfinite(received) and 0<=sent<=received
                and received>=self.last and math.isfinite(speed)
                and 0<=score<=1 and speed>=0):
            raise ValueError('Invalid score, speed or time order')
        self.last=received
        if received>=self.sweep:
            self.state={k:v for k,v in self.state.items() if received-v[2]<=self.horizon}
            self.sweep=received+NS
        previous=self.state.pop(alias,None)
        age=None
        if speed<NEAR_STOP:
            if previous is not None:
                prior_sent,prior_receive,anchor=previous
                if (20_000_000<=sent-prior_sent<=2_500_000_000 and
                    0<received-prior_receive<=2_500_000_000 and received-anchor<=self.horizon):
                    age=received-anchor
                    self.state[alias]=(sent,received,anchor)
            if score>=self.base:
                self.state[alias]=(sent,received,received)
        if self.hold is not None and score>=self.hold:
            return Decision(Action.QUARANTINE,'strict_current_score',None)
        if score>=self.base:
            return Decision(Action.REVIEW,'current_score',None)
        if age is not None and score>=self.minimum:
            return Decision(Action.REVIEW,'continuous_stop',age//1000000)
        return Decision(Action.ALLOW,'below_cutoff',None)


class DualWindow(Episode):
    """Exploratory receiver. Two prior high moving scores or one continuous stop."""
    def __init__(self, *, hold=None):
        super().__init__(seconds=15,hold=hold)
        self.moving={}

    def observe(self, alias, sent, received, speed, score):
        sweep=received>=self.sweep
        decision=super().observe(alias,sent,received,speed,score)
        if sweep:
            self.moving={k:v for k,v in self.moving.items() if received-v[1]<=2_500_000_000}
        prior=self.moving.pop(alias,None)
        if speed<NEAR_STOP:
            return decision
        recent=()
        if prior:
            prev,at,hits=prior
            if 20_000_000<=sent-prev<=2_500_000_000 and 0<received-at<=2_500_000_000:
                recent=tuple(t for t in hits if received-t<=5*NS)
        if score>=self.base:
            recent=recent[-1:]+(received,)
        if recent:
            self.moving[alias]=(sent,received,recent)
        if decision.action==Action.ALLOW and score>=self.minimum and len(recent)==2:
            return Decision(Action.REVIEW,'two_moving_scores',(received-recent[0])//1_000_000)
        return decision


class OnsetWindow(DualWindow):
    """Gate inherited stop reviews on a visible transition. Keep all instant alerts."""
    def __init__(self, *, hold=None):
        super().__init__(hold=hold)
        self.motion={}

    def observe(self, alias, sent, received, speed, score):
        sweep=received>=self.sweep
        d=super().observe(alias,sent,received,speed,score)
        if sweep:
            self.motion={k:v for k,v in self.motion.items() if received-v[1]<=2_500_000_000}
        prev=self.motion.get(alias)
        transition=False
        if prev is not None and speed<NEAR_STOP:
            ts,tr,v,sharp=prev
            span=(sent-ts)/NS
            if .02<=span<=2.5 and 0<received-tr<=2_500_000_000:
                transition=sharp if v<NEAR_STOP else v-speed>=max(1.,4*span)
        self.motion[alias]=(sent,received,speed,transition)
        if d.reason=='continuous_stop' and not transition:
            return Decision(Action.ALLOW,'no_observed_onset',None)
        return d
