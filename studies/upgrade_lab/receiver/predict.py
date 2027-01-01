"""Portable numeric tree inference for finite features, without pickle or model execution."""
from math import exp,isfinite

def predict(model,features):
    if len(features)!=26 or not all(map(isfinite,features)):raise ValueError('Expected 26 finite values')
    raw=model['bias']
    for tree in model['trees']:
        node=tree[0]
        for _ in range(len(tree)):
            if len(node)==1:
                raw+=node[0]
                break
            col,bound,lo,hi=node
            node=tree[lo if features[col]<=bound else hi]
        else:raise ValueError('Invalid tree structure')
    return 1/(1+exp(-raw))
