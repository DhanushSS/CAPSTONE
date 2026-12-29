"""Four virtual observers. Optional Ed25519 receipts, one vote per member per event.

This is an offline corroboration experiment. No agreement protocol, real identities,
keys on disk, networking, control outputs or changes to a gateway action.
"""
from collections import Counter
from dataclasses import dataclass, asdict
import secrets
from ..io import canonical
from ..policy import EVENT_MS, CUTOFF_MS
from .motion import MIN_RATE

SLOTS = ("A","B","C","D")
QUORUM = 3
CASES = ("clean","one_dissent","two_absent","duplicate","conflict","stale",
         "wrong_event","late","invalid","unregistered","two_dissent","three_copies")
VERSION = "vt-observation-1"


@dataclass(frozen=True)
class Envelope:
    member: str
    event: str
    axis: str
    epoch: str
    t: int
    supports: bool
    arrival: int
    signature: str

    def message(self):
        # Arrival is an observation of the simulator, not an assertion by the peer.
        return canonical([VERSION,self.member,self.event,self.axis,self.epoch,self.t,self.supports])


def validate_book(book):
    if not isinstance(book,dict) or set(book) != set(SLOTS):
        raise ValueError("need four registered members")
    values = [bytes.fromhex(v) for v in book.values()]
    if any(len(v)!=32 for v in values) or len(set(values))!=4:
        raise ValueError("need four distinct member keys")


def tally(book,epoch,event,axis,votes):
    """Batch resolution at the cutoff. No first-arrival advantage on contradictions."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    validate_book(book)
    lookup = {k:Ed25519PublicKey.from_public_bytes(bytes.fromhex(v)) for k,v in book.items()}
    unique = {}
    reasons = Counter()
    wire_size = 0
    for v in votes:
        wire_size += len(canonical(asdict(v)))
        if v.member not in lookup:
            reasons["unregistered"] += 1
            continue
        try:
            lookup[v.member].verify(bytes.fromhex(v.signature),v.message())
        except (ValueError,TypeError,InvalidSignature):
            reasons["invalid"] += 1
            continue
        if type(v.supports) is not bool or type(v.t) is not int or type(v.arrival) is not int:
            reasons["malformed"] += 1
        elif (v.epoch,v.event,v.axis)!=(epoch,event,axis):
            reasons["context"] += 1
        elif not EVENT_MS-30 <= v.t <= EVENT_MS:
            reasons["stale"] += 1
        elif not v.t <= v.arrival <= CUTOFF_MS:
            reasons["late"] += 1
        else:
            choices = unique.setdefault(v.member,set())
            if v.supports in choices:
                reasons["duplicate"] += 1
            choices.add(v.supports)
    admitted = {m:next(iter(s)) for m,s in sorted(unique.items()) if len(s)==1}
    conflicts = sorted(m for m,s in unique.items() if len(s)>1)
    if conflicts:
        reasons["conflict"] = 2*len(conflicts)
    yes = sum(admitted.values())
    no = len(admitted)-yes
    if yes>=QUORUM:
        verdict = "support"
    elif no>=QUORUM:
        verdict = "oppose"
    elif len(admitted)>=QUORUM:
        verdict = "split"
    else:
        verdict = "insufficient"
    assert len(admitted)+sum(reasons.values()) == len(votes)
    return dict(status=verdict, yes=yes, no=no, admitted=admitted, conflicts=conflicts,
                excluded=dict(reasons), envelopes=len(votes), json_bytes=wire_size)


class Observers:
    def __init__(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        self._members = {k:Ed25519PrivateKey.generate() for k in (*SLOTS,"guest")}
        self.book = {k:self._members[k].public_key().public_bytes_raw().hex() for k in SLOTS}
        self.epoch = secrets.token_hex(16)
        validate_book(self.book)

    def issue(self,member,event,axis,supports,*,t=1000,arrival=1018):
        from dataclasses import replace
        v = Envelope(member,event,axis,self.epoch,t,supports,arrival,"")
        return replace(v,signature=self._members[member].sign(v.message()).hex())

    def sample(self,event,axis,rates,condition):
        from dataclasses import replace
        if condition not in CASES or len(rates)!=4:
            raise ValueError("invalid observer trial")
        votes = []
        for m,rate in zip(SLOTS,rates,strict=True):
            say = rate >= MIN_RATE[axis]
            if condition=="two_absent" and m in ("C","D"):
                continue
            if condition=="three_copies" and m!="A":
                continue
            if m=="D" and condition in ("one_dissent","two_dissent"):
                say = not say
            if m=="C" and condition=="two_dissent":
                say = not say
            v = self.issue(m,event,axis,say)
            if m=="D":
                if condition=="conflict":
                    votes.append(self.issue(m,event,axis,not say))
                elif condition=="stale":
                    v = self.issue(m,event,axis,say,t=800)
                elif condition=="late":
                    v = self.issue(m,event,axis,say,arrival=1041)
                elif condition=="wrong_event":
                    v = self.issue(m,"other",axis,say)
                elif condition=="invalid":
                    v = replace(v,signature="")
                elif condition=="unregistered":
                    v = self.issue("guest",event,axis,say)
                elif condition=="duplicate":
                    votes.append(v)
            votes.extend([v]*3 if condition=="three_copies" else [v])
        return dict(condition=condition,envelopes=[asdict(v) for v in votes],
                    verdict=tally(self.book,self.epoch,event,axis,votes))
