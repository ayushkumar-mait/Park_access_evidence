import numpy as np
CRITERIA=('population','deficit','feasibility','heat','connectivity')

def normalize(values):
    x=np.asarray(values,float)
    if not np.isfinite(x).all(): raise ValueError('Criteria contain missing or infinite values')
    if len(x)==0:return x
    lo,hi=x.min(),x.max()
    # No evidence of relative superiority when all values are identical.
    return (x-lo)/(hi-lo) if hi>lo else np.zeros_like(x)

def score(frame,weights):
    if set(weights)!=set(CRITERIA) or any(v<0 for v in weights.values()) or not np.isclose(sum(weights.values()),1):
        raise ValueError('All five nonnegative weights must sum to one')
    if not frame['physical_status'].eq('passed_mapped_constraints').all(): raise ValueError('Excluded candidates cannot be ranked')
    result=np.zeros(len(frame))
    for key in CRITERIA:
        x=np.asarray(frame[key],float)
        if not np.isfinite(x).all() or ((x<0)|(x>1)).any(): raise ValueError(f'{key} must be normalized 0–1')
        result+=weights[key]*x
    return result

def ahp(matrix):
    a=np.asarray(matrix,float)
    if a.ndim!=2 or a.shape[0]!=a.shape[1] or a.shape[0]<3 or (a<=0).any():raise ValueError('Positive square AHP matrix (n>=3) required')
    if not np.allclose(a*a.T,1) or not np.allclose(np.diag(a),1):raise ValueError('AHP matrix must be reciprocal')
    eigen,vec=np.linalg.eig(a);i=np.argmax(eigen.real);w=np.abs(vec[:,i].real);w/=w.sum()
    ri={3:.58,4:.90,5:1.12,6:1.24,7:1.32,8:1.41,9:1.45,10:1.49}
    if len(w) not in ri:raise ValueError('Supported AHP sizes 3–10')
    cr=float((eigen[i].real-len(w))/(len(w)-1)/ri[len(w)])
    return w,cr
