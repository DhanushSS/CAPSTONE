"""Export plain numeric trees and cross-check their outputs with the fitted classifier."""
from pathlib import Path
import json,sys,inspect
import numpy as np
from prepare import fit,save,load_scene,SOURCES
from policy import BASE,CARRY
from predict import predict

def export(folder,out):
    score,cut,_,validation=fit(folder)
    assert cut==BASE
    classifier=inspect.getclosurevars(score).nonlocals['model']
    assert classifier.classes_.tolist()==[False,True]
    model={'schema':1,'input_count':26,'bias':float(classifier._baseline_prediction.item()),'trees':[]}
    for (item,) in classifier._predictors:
        tree=[]
        for row in item.nodes:
            assert not row['is_categorical']
            tree.append([float(row['value'])] if row['is_leaf'] else
              [int(row['feature_idx']),float(row['num_threshold']),int(row['left']),int(row['right'])])
        model['trees'].append(tree)
    body=json.dumps(model,separators=(',',':'),allow_nan=False)
    model=json.loads(body)
    n=0
    largest=0
    for src in SOURCES[:2]:
        for j,e in ((0,0),(.1,.1)):
            x,y,k,meta=load_scene(folder,src,'Test',j,25711,e)
            probs=score(x)
            copy=np.array([predict(model,row) for row in x.tolist()])
            largest=max(largest,float(np.max(abs(probs-copy))))
            assert largest<1e-12
            strict=json.loads((Path(__file__).parent/'results/cuts.json').read_text())['strict']
            for threshold in [BASE,CARRY,strict]:
                assert np.array_equal(copy>=threshold,probs>=threshold)
            n+=len(x)
    print('Matched every threshold decision on',n,'maximum absolute score difference',largest,flush=True)
    out.write_text(body+'\n')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    export(Path(sys.argv[1]),Path(sys.argv[2]))
