"""Offline copy of the stop-and-start model from generate_drives.py."""
import random


def separate(seed):
    """Straight parallel point masses. Piecewise acceleration and full stops."""
    g=random.Random(f'vt-independent-stop-start/{seed}')
    x=[g.randint(0,12_000_000) for _ in range(2)]
    v=[g.randint(80_000,210_000)*100 for _ in range(2)]
    trace=[(0,v[0]/1e6,0.,v[1]/1e6,0.)]
    positions=[list(x)]
    desired=v.copy()
    end=[0,0]
    mode=[0,0]
    change=[0,0]
    for k in range(1,1201):
        values=[]
        for j in range(2):
            if k>end[j]:
                if mode[j]==0:
                    desired[j]=0
                    change[j]=g.randint(16000,39500)*10
                    # Ensure a complete stop and a variable hold.
                    end[j]=k+(v[j]+change[j]-1)//change[j]+g.randint(15,60)
                elif mode[j]==1:
                    desired[j]=g.randint(120000,275000)*100
                    change[j]=g.randint(13000,24500)*10
                    end[j]=k+g.randint(85,170)
                else:
                    desired[j]=g.randint(65000,185000)*100
                    change[j]=g.randint(8500,20500)*10
                    end[j]=k+g.randint(35,105)
                mode[j]=(mode[j]+1)%3
            delta=max(-change[j],min(change[j],desired[j]-v[j]))
            v[j]+=delta
            x[j]+=v[j]//10
            values.extend((v[j]/1e6,delta/1e5))
        trace.append((k,*values))
        positions.append(list(x))
    return trace,positions
