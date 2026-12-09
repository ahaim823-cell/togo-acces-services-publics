import pandas as pd, re
SPECIAL_PREF={'TOTOAL AVE':'AVE','DANYI':'DANYI'}   # coquille source ; préfecture à commune unique fusionnée
def parse2022(path='data/raw/observationdata-kwwolwb__1_.csv'):
    k=pd.read_csv(path); n=k['découpage-administratif'].tolist(); v=k.Value.tolist()
    REG={'SAVANES','KARA','CENTRALE','PLATEAUX','MARITIME','DAGL'}
    rows=[];reg=pref=com=None
    for i,(x,val) in enumerate(zip(n,v)):
        nxt=n[i+1] if i+1<len(n) else ''
        if x=='TOGO': continue
        if x in REG: reg=x; pref=com=None; rows.append(('region',x,None,None,val,reg)); continue
        if x in SPECIAL_PREF or nxt==x+' 1':
            pref=SPECIAL_PREF.get(x,x); com=None; rows.append(('prefecture',pref,pref,None,val,reg)); continue
        if pref and re.fullmatch(re.escape(pref)+r'\s?\d+(\+.*)?',x):
            com=x.replace('BINAH2','BINAH 2')
            if any(r[0]=='commune' and r[1]==com for r in rows): com=pref+' '+str(1+max(int(re.search(r'(\d+)',r[1]).group(1)) for r in rows if r[0]=='commune' and r[2]==pref))   # doublon de libellé dans la source
            rows.append(('commune',com,pref,com,val,reg)); continue
        rows.append(('canton',x,pref,com,val,reg))
    return pd.DataFrame(rows,columns=['niveau','nom','prefecture','commune','pop','region'])
if __name__=='__main__':
    d=parse2022(); print(d.niveau.value_counts().to_dict())
    P=d[d.niveau=='prefecture'].set_index('nom'); C=d[d.niveau=='commune']; K=d[d.niveau=='canton']
    sc=C.groupby('prefecture')['pop'].sum(); print('préf != somme communes:',[(p,int(P.loc[p,'pop']),int(sc.get(p,0))) for p in P.index if P.loc[p,'pop']!=sc.get(p,0)])
    sk=K.groupby('commune')['pop'].sum(); bc=[(r.nom,int(r.pop),int(sk.get(r.nom,0))) for r in C.itertuples() if r.pop!=sk.get(r.nom,0)]; print('communes != somme cantons:',len(bc),bc[:10])
    R=d[d.niveau=='region'].set_index('nom')['pop']; print({r:(int(R[r]),int(P[P.region==r]['pop'].sum())) for r in R.index}); print('TOGO 8095498 vs',int(R.sum()))
