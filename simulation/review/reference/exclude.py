"""Can the possible lateral coordinates exclude another vehicle? Integer micrometres."""
from position import agree,sign,POSITION_BOUND
ERR=1500000
SPACE=3600000
def target_interval(ys):
    known=[y for y in ys if y is not None]
    if not known:return None
    lo=max(known)-ERR
    hi=min(known)+ERR
    return (lo,hi) if lo<=hi else None
def excludes(bounds,ref_y,separation):
    if bounds is None or ref_y is None or separation is None or separation<=0:return False
    lo,hi=bounds
    if lo>hi:return False
    return max(ref_y+ERR-lo,hi-(ref_y-ERR))<separation
def vote(x,lat,i):
    signs=[];seen=False
    for j in range(i-3,i+1):
        if x[i].packet_x is not None and x[j].track_x is not None:
            if abs(x[i].packet_x-x[j].track_x)>POSITION_BOUND:continue
            if lat[i][1] is None or lat[j][0] is None:raise ValueError('paired coordinate availability required')
            if abs(lat[i][1]-lat[j][0])>POSITION_BOUND:continue
            seen=True
        signs.append(sign(x[j].local,x[j].radio,x[i].reference))
    return agree(signs) if seen else 0
def classify(journal,x,lat,separation):
    if len(x)!=8 or len(lat)!=8:raise ValueError('eight ticks required')
    if journal!='unknown':return (journal,)*3
    bounds=target_interval([a for a,b in lat])
    votes=[vote(x,lat,i) for i in range(3,8)]
    cert=[v for i,v in enumerate(votes,3) if excludes(bounds,lat[i][1],separation)]
    def decision(minimum):
        return 'shared' if any(votes.count(d)>=3 and cert.count(d)>=minimum for d in (-1,1)) else 'unknown'
    return decision(0),decision(1),decision(3)
def for_review(journal,x,lat,*,separation=None,independent=False,paired=False,fixed=False):
    """Reliable premises must be supplied by the caller. The default withholds extra speed claims."""
    if not (independent and paired and fixed and separation and separation>0):return journal
    return classify(journal,x,lat,separation)[1]
